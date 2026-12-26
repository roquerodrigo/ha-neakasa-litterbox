"""
A Neakasa cloud that answers under the real SDK, in place of the network.

Only the two HTTP transports and the MQTT transport of the SDK are replaced, so a
test fails in the ways the SDK really does, and every request is counted.
"""

import asyncio
import base64
import json
from collections import Counter
from contextlib import contextmanager
from typing import TYPE_CHECKING
from unittest.mock import patch

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from neakasa_litterbox_sdk import NeakasaClient, TransportError
from neakasa_litterbox_sdk.aliyun.transport import AliyunTransport
from neakasa_litterbox_sdk.auth.transport import HttpTransport
from neakasa_litterbox_sdk.crypto import aes_encrypt_with_boot_key, md5_double_hex

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

USERNAME = "user@example.com"
PASSWORD = "test-password"
IOT_ID = "iot-id-1"
DEVICE_NAME = "dn-1"
CAT_ID = 42
CAT_NAME = "Whiskers"

LOGIN = "login"
DEVICES = "devices"
STATUS = "status"
CATS = "cats"
RECORDS = "records"
MQTT_CREDENTIALS = "mqtt credentials"
# What one poll of an account with a single litter box asks for.
POLL = Counter({DEVICES: 1, STATUS: 1, CATS: 1, RECORDS: 1})
# The handshake that exchanges a sign-in for the token of the gateway.
HANDSHAKE = Counter({"region": 1, "vid": 1, "sid": 1, "iot token": 1})
# What only a setup does, with the poll it starts with.
CONNECTIONS_PER_SETUP = {MQTT_CREDENTIALS: 1, "connect": 1, "bind": 1, "disconnect": 1}

SESSION_REJECTED = 1007
SYSTEM_ERROR = 1001
WRONG_PASSWORD = 10061
IOT_TOKEN_REJECTED = 401
DEVICE_BUSY = 29003
GATEWAY_TIMEOUT = 20056

OFFLINE = TransportError("Failed to reach the cloud: request timed out")

_AES_KEY = "0123456789abcdef"
_AES_IV = "fedcba9876543210"
_GATEWAY_PATHS = {
    "/living/account/region/get": "region",
    "/account/createSessionByAuthCode": "iot token",
    "/app/aepauth/handle": MQTT_CREDENTIALS,
    "/uc/listBindingByAccount": DEVICES,
    "/thing/properties/get": STATUS,
    "/thing/properties/set": "set",
    "/thing/service/invoke": "invoke",
}
_OPEN_ACCOUNT_PATHS = {
    "/api/prd/connect.json": "vid",
    "/api/prd/loginbyoauth.json": "sid",
}
_REST_PATHS = {
    "/catbox/cat/list": CATS,
    "/catbox/record": RECORDS,
    "/catbox/cat/update": "update cat",
}


def device(iot_id: str = IOT_ID, device_name: str = DEVICE_NAME, **changes) -> dict:
    """Return a litter box as the gateway lists it."""
    return {
        "iotId": iot_id,
        "productKey": "pk",
        "productName": "Neakasa_M1",
        "deviceName": device_name,
        "categoryKey": "CatLitter",
        "categoryName": "Litter Box",
        "netType": "wifi",
        "owned": 1,
        "status": 1,
        "bindTime": 0,
    } | changes


def cat(cat_id: int = CAT_ID, name: str = CAT_NAME, **changes) -> dict:
    """Return the profile of a cat."""
    return {
        "id": cat_id,
        "name": name,
        "weight": 4.2,
        "unit": "kg",
        "avatar": "https://photos.example.com/cat.png?signature=first",
        "birthday": "2020-01-01",
        "variety": 0,
        "gender": 0,
        "sterilization": 0,
        "enabled": 1,
        "path": "user/1/catbox/box/1.png",
    } | changes


def record(record_id: int = 1, **changes) -> dict:
    """Return one row of the activity history, a visit unless told otherwise."""
    return {
        "record_id": record_id,
        "type": 1,
        "cat_id": CAT_ID,
        "start_time": 1_700_000_500,
        "end_time": 1_700_000_600,
        "weight": 4.1,
        "unit": "kg",
        "way": 0,
    } | changes


def properties(**changes) -> dict:
    """Return the properties of an idle box, each as the gateway wraps it."""
    values = {
        "Sand": {"percent": 60},
        "catLeft": {"kitten": 0, "stayTime": 0, "needClean": 0},
        "room_of_bin": 0,
        "bucketStatus": 0,
        "latestAddSandTime": "2026-05-19 10:00:00",
        "cleanCfg": {"active": 1, "cleanType": 1, "cleanParam": 5},
        "autoLevel": 1,
        "silentMode": 0,
        "childLockOnOff": 0,
        "youngCatMode": 0,
        "actionLog": "idle",
        "NetWorkStatus": {
            "WiFi_Name": "home",
            "WiFi_RSSI": -50,
            "IP_Addr": "192.0.2.10",
            "MAC_Addr": "02:00:00:00:00:01",
        },
        "DeviceVer": {"FW_Version": "1.2.3", "HW_Version": "1.0"},
        "timestamp": 1_700_000_000,
    } | changes
    return {key: {"time": 0, "value": value} for key, value in values.items()}


class FakeCloud:
    """What the cloud answers, and what it was asked for."""

    def __init__(self) -> None:
        self.devices = [device()]
        self.cats = {DEVICE_NAME: [cat()]}
        self.records = {DEVICE_NAME: [record()]}
        self.properties = {IOT_ID: properties()}
        self.password = PASSWORD
        self.requests: list[str] = []
        self.payloads: list[tuple[str, dict]] = []
        self.connections: list[FakeMqttTransport] = []
        self.closed_clients = 0
        self.most_logins_at_once = 0
        self._logins_in_flight = 0
        self._issued = 0
        self._user_token = ""
        self._ali_token = ""
        self._iot_token = ""
        self._failures: dict[str, list[Exception | int]] = {}
        self._gates: dict[str, asyncio.Event] = {}
        self.asked: dict[str, asyncio.Event] = {}
        # What happens right after the first good answer to a request.
        self.gateway_answered: dict[str, Callable[[], None]] = {}

    @property
    def logins(self) -> int:
        return self.requests.count(LOGIN)

    @property
    def open_connections(self) -> list[FakeMqttTransport]:
        return [item for item in self.connections if item.is_open]

    def counted(self) -> Counter[str]:
        """Return the requests by name since the last call."""
        counts = Counter(self.requests)
        self.requests.clear()
        return counts

    def fail(self, name: str, failure: Exception | int, times: int = 1000) -> None:
        """Answer the next requests with an exception or an error code."""
        self._failures[name] = [failure] * times

    def recover(self) -> None:
        self._failures.clear()

    def hold(self, name: str) -> asyncio.Event:
        """Keep the requests waiting for an answer until the event is set."""
        self.asked[name] = asyncio.Event()
        self._gates[name] = asyncio.Event()
        return self._gates[name]

    def add_litter_box(self, iot_id: str, device_name: str, cats: list[dict]) -> None:
        """Pair another litter box with the account."""
        self.devices = [*self.devices, device(iot_id, device_name)]
        self.properties[iot_id] = properties()
        self.cats[device_name] = cats
        self.records[device_name] = []

    def resume(self, session: dict) -> None:
        """Accept a session issued before the test, as stored by the integration."""
        self._user_token = session["user_token"]
        self._ali_token = session["user_info"]["ali_authentication_token"]
        self._iot_token = session["iot_token"]

    def end_session(self) -> None:
        """Drop the session, as signing in on the mobile app does."""
        self._user_token = "ended"

    def expire_iot_token(self) -> None:
        self._iot_token = "expired"

    def expire_ali_token(self) -> None:
        self.expire_iot_token()
        self._ali_token = "expired"

    async def push(self, items: dict, device_name: str = DEVICE_NAME) -> None:
        """Send a property change through the open connection."""
        [connection] = self.open_connections
        await connection.receive(device_name, items)

    @contextmanager
    def online(self) -> Iterator[FakeCloud]:
        cloud = self

        async def signed_get_data_envelope(_transport, _url, params, **_options):
            return await cloud._login(params)

        async def authenticated_get(_transport, url, params, **options):
            return await cloud._rest(url, params, options["session_token"])

        async def authenticated_post(_transport, url, params, **options):
            return await cloud._rest(url, params, options["session_token"])

        async def call(_transport, path, *, payload, iot_token=None, **_options):
            return await cloud._gateway(_GATEWAY_PATHS[path], payload, iot_token)

        async def call_oa(_transport, path, *, body, **_options):
            return await cloud._open_account(_OPEN_ACCOUNT_PATHS[path], body)

        async def close(_client):
            cloud.closed_clients += 1

        with (
            patch.object(NeakasaClient, "close", close),
            patch.object(
                HttpTransport, "signed_get_data_envelope", signed_get_data_envelope
            ),
            patch.object(HttpTransport, "authenticated_get", authenticated_get),
            patch.object(HttpTransport, "authenticated_post", authenticated_post),
            patch.object(AliyunTransport, "call", call),
            patch.object(AliyunTransport, "call_oa", call_oa),
            patch(
                "neakasa_litterbox_sdk.status_stream.MqttTransport",
                lambda *args, **options: FakeMqttTransport(self, *args, **options),
            ),
        ):
            yield self

    async def request(self, name: str, payload: dict) -> int | None:
        """Count a request and return the error code to answer it with, if any."""
        self.requests.append(name)
        self.payloads.append((name, dict(payload)))
        await asyncio.sleep(0)
        if name in self._gates:
            self.asked[name].set()
            await self._gates[name].wait()
        failures = self._failures.get(name)
        if not failures:
            return None
        failure = failures.pop(0)
        if isinstance(failure, Exception):
            # A new one each time, since Python links each error to what it interrupts.
            raise type(failure)(*failure.args)
        return failure

    def _issue(self, kind: str) -> str:
        self._issued += 1
        return f"{kind}-{self._issued}"

    async def _login(self, params: dict) -> dict:
        self._logins_in_flight += 1
        self.most_logins_at_once = max(self.most_logins_at_once, self._logins_in_flight)
        try:
            code = await self.request(LOGIN, params)
        finally:
            self._logins_in_flight -= 1
        if code is None and params["password"] != md5_double_hex(self.password):
            code = WRONG_PASSWORD
        if code is not None:
            return {"code": code, "message": "refused"}
        self._user_token = self._issue("user")
        self._ali_token = self._issue("ali")
        return {
            "code": 0,
            "data": {
                "loginToken": aes_encrypt_with_boot_key(
                    f"{self._user_token}@1001@{_AES_KEY}@{_AES_IV}"
                ),
                "userInfo": {
                    "userId": 1001,
                    "userName": params["userName"],
                    "aliUserId": 1001,
                    "aliAuthenticationToken": self._ali_token,
                },
            },
        }

    async def _rest(self, url: str, params: dict, session_token: str) -> dict:
        [name] = [name for path, name in _REST_PATHS.items() if url.endswith(path)]
        code = await self.request(name, params)
        if code is None and _user_token(session_token) != self._user_token:
            code = SESSION_REJECTED
        if code is not None:
            return {"code": code, "message": "rejected"}
        if name == CATS:
            return {"code": 0, "data": self.cats[params["device_name"]]}
        if name == RECORDS:
            records = self.records[params["device_name"]]
            return {"code": 0, "data": {"record_list": records}}
        return {"code": 0, "data": None}

    async def _open_account(self, name: str, body: dict) -> dict:
        code = await self.request(name, body)
        if name == "vid":
            data = {"successful": "true", "vid": "vid"}
        else:
            is_known = (
                body["loginByOauthRequest"]["authCode"] == self._ali_token
                and code is None
            )
            data = {
                "successful": "true" if is_known else "false",
                "data": {"loginSuccessResult": {"sid": "sid"}},
            }
        return {"success": "true" if code is None else "false", "data": data}

    async def _gateway(self, name: str, payload: dict, iot_token: str | None) -> dict:
        code = await self.request(name, payload)
        if code is None and iot_token is not None and iot_token != self._iot_token:
            code = IOT_TOKEN_REJECTED
        if code is not None:
            return {"code": code, "message": "rejected"}
        data = self._gateway_data(name, payload)
        self.gateway_answered.pop(name, lambda: None)()
        return {"code": 200, "data": data}

    def _gateway_data(self, name: str, payload: dict) -> dict | None:
        if name == "region":
            return {
                "oaApiGatewayEndpoint": "oa.example.com",
                "apiGatewayEndpoint": "us-east-1.api-iot.aliyuncs.com",
            }
        if name == "iot token":
            self._iot_token = self._issue("iot")
            return {"iotToken": self._iot_token}
        if name == MQTT_CREDENTIALS:
            return {"productKey": "pk", "deviceName": "app", "deviceSecret": "secret"}
        if name == DEVICES:
            return {"data": self.devices}
        if name == STATUS:
            return self.properties[payload["iotId"]]
        return None

    def accepts(self, iot_token: str) -> bool:
        return iot_token == self._iot_token


class FakeMqttTransport:
    """One connection of the push stream."""

    topic_prefix = "/sys/pk/app"

    def __init__(
        self, cloud: FakeCloud, _credentials, on_message, *, on_connection_lost, **_
    ) -> None:
        self._cloud = cloud
        self._on_message = on_message
        self._on_connection_lost = on_connection_lost
        self.is_open = False
        self._is_known_open = False
        cloud.connections.append(self)

    async def connect(self) -> None:
        """
        Open the connection, even when nobody waits for it any more.

        The real one opens in a thread, and the SDK only keeps what it can close
        once this returns.
        """
        await asyncio.shield(asyncio.create_task(self._open()))
        self._is_known_open = True

    async def _open(self) -> None:
        await self._cloud.request("connect", {})
        self.is_open = True

    async def subscribe(self, topic: str, qos: int = 0) -> None:
        assert topic.startswith(self.topic_prefix)
        assert qos == 1

    async def bind_account(self, iot_token: str) -> None:
        await self._cloud.request("bind", {})
        if not self._cloud.accepts(iot_token):
            msg = "Failed to bind account: server returned code 2043"
            raise TransportError(msg)

    async def disconnect(self) -> None:
        await self._cloud.request("disconnect", {})
        if self._is_known_open:
            self.is_open = False

    def drop(self, error: Exception | None = None) -> None:
        """Lose the connection, as the broker does now and then."""
        self.is_open = False
        self._on_connection_lost(error or TransportError("Disconnected by the broker"))

    async def receive(self, device_name: str, items: dict) -> None:
        body = {
            "params": {
                "deviceName": device_name,
                "items": {key: {"value": value} for key, value in items.items()},
            }
        }
        await self._on_message(
            f"{self.topic_prefix}/app/down/thing/properties", json.dumps(body).encode()
        )


def _user_token(session_token: str) -> str:
    """Return the token of the user inside the encrypted header of a request."""
    decryptor = Cipher(
        algorithms.AES(_AES_KEY.encode()), modes.CBC(_AES_IV.encode())
    ).decryptor()
    plain = decryptor.update(base64.b64decode(session_token)) + decryptor.finalize()
    return plain.decode().split("@")[0]
