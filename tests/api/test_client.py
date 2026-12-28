import asyncio
from unittest.mock import patch

import aiohttp
import pytest
from neakasa_litterbox_sdk import CleaningMode, OperatingState

from custom_components.neakasa_litterbox.api import (
    NeakasaApiClient,
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientDeviceBusyError,
    NeakasaApiClientError,
    NeakasaApiClientSessionRejectedError,
    NeakasaApiClientSignInFailedError,
)

from ..cloud import (
    CAT_ID,
    CATS,
    DEVICE_BUSY,
    DEVICE_NAME,
    GATEWAY_TIMEOUT,
    IOT_ID,
    LOGIN,
    OFFLINE,
    PASSWORD,
    SESSION_REJECTED,
    STATUS,
    SYSTEM_ERROR,
    USERNAME,
    WRONG_PASSWORD,
    FakeCloud,
)


@pytest.fixture
def sessions() -> list:
    return []


@pytest.fixture
def client(cloud, sessions) -> NeakasaApiClient:
    return NeakasaApiClient(USERNAME, PASSWORD, "us", session_listener=sessions.append)


@pytest.fixture
async def signed_in(client, cloud, sessions) -> NeakasaApiClient:
    await client.async_login()
    await client.async_list_devices()
    cloud.counted()
    cloud.payloads.clear()
    sessions.clear()

    return client


def test_an_unknown_region_is_refused():
    with pytest.raises(NeakasaApiClientError, match="Unknown Neakasa region: zz"):
        NeakasaApiClient(USERNAME, PASSWORD, "zz")


async def test_a_request_gives_up_after_ten_seconds():
    client = NeakasaApiClient(USERNAME, PASSWORD, "us")

    with patch("aiohttp.ClientSession") as session:
        session.return_value.get.side_effect = aiohttp.ClientError("closed")
        with pytest.raises(NeakasaApiClientCommunicationError):
            await client.async_login()

    assert session.call_args.kwargs["timeout"].total == 10


async def test_a_session_is_resumed_without_any_request(client, cloud, sessions):
    await client.async_login()
    [session] = sessions
    cloud.counted()
    resumed = NeakasaApiClient(USERNAME, PASSWORD, "us")

    await resumed.async_login(cached=session)

    assert not cloud.counted()
    assert await resumed.async_list_devices()


async def test_reads(signed_in):
    [device] = await signed_in.async_list_devices()

    assert (device.iot_id, device.device_name) == (IOT_ID, DEVICE_NAME)

    status = await signed_in.async_get_status(DEVICE_NAME)

    assert status.operating_state is OperatingState.IDLE

    [cat] = await signed_in.async_list_cats(DEVICE_NAME)

    assert cat.id == CAT_ID

    [record] = await signed_in.async_get_toilet_records(DEVICE_NAME, 0, 1)

    assert record.record_id == 1


@pytest.mark.parametrize(
    ("method", "arguments", "options", "sent"),
    [
        (
            "async_start_clean",
            (),
            {},
            {"identifier": "cleanNow", "args": {"bStartClean": 1}},
        ),
        (
            "async_start_level",
            (),
            {},
            {"identifier": "sandLeveling", "args": {"bStartLeveling": 1}},
        ),
        (
            "async_calibrate_sand",
            (55,),
            {},
            {"identifier": "sandAdj", "args": {"percent": 55}},
        ),
        (
            "async_set_auto_clean",
            (),
            {"enabled": False},
            {"items": {"cleanCfg": {"cleanType": 1, "cleanParam": 5, "active": 0}}},
        ),
        (
            "async_set_cleaning_schedule",
            (CleaningMode.CYCLE, 6),
            {},
            {"items": {"cleanCfg": {"cleanType": 2, "cleanParam": 6, "active": 1}}},
        ),
        ("async_set_auto_level", (), {"enabled": True}, {"items": {"autoLevel": 1}}),
        ("async_set_silent_mode", (), {"enabled": True}, {"items": {"silentMode": 1}}),
        (
            "async_set_child_lock",
            (),
            {"enabled": False},
            {"items": {"childLockOnOff": 0}},
        ),
    ],
)
async def test_commands(signed_in, cloud, method, arguments, options, sent):
    await getattr(signed_in, method)(DEVICE_NAME, *arguments, **options)

    _name, payload = cloud.payloads[-1]
    assert payload == {"iotId": IOT_ID} | sent


async def test_every_call_reports_the_session_it_leaves(signed_in, cloud, sessions):
    await signed_in.async_list_devices()
    cloud.expire_iot_token()

    await signed_in.async_list_devices()

    before, after = sessions
    assert before.iot_token != after.iot_token


@pytest.mark.parametrize(
    ("failure", "error", "message"),
    [
        (OFFLINE, NeakasaApiClientCommunicationError, "request timed out"),
        (GATEWAY_TIMEOUT, NeakasaApiClientCommunicationError, "code 20056"),
        (DEVICE_BUSY, NeakasaApiClientDeviceBusyError, "code 29003"),
        (500, NeakasaApiClientError, "code 500"),
        # What the SDK lets out when the answer is a web page.
        (ValueError("Expecting value"), NeakasaApiClientError, "read the answer: Exp"),
    ],
)
async def test_errors_of_the_gateway(signed_in, cloud, failure, error, message):
    cloud.fail(STATUS, failure)

    with pytest.raises(NeakasaApiClientError, match=message) as raised:
        await signed_in.async_get_status(DEVICE_NAME)

    assert type(raised.value) is error


@pytest.mark.parametrize("code", [SESSION_REJECTED, SYSTEM_ERROR, WRONG_PASSWORD])
async def test_a_rejected_request_says_nothing_of_the_password(signed_in, cloud, code):
    cloud.fail(CATS, code)

    with pytest.raises(NeakasaApiClientSessionRejectedError, match=str(code)):
        await signed_in.async_list_cats(DEVICE_NAME)

    assert cloud.logins == 0


@pytest.mark.parametrize(
    ("name", "failure", "error"),
    [
        (LOGIN, WRONG_PASSWORD, NeakasaApiClientAuthenticationError),
        (LOGIN, OFFLINE, NeakasaApiClientCommunicationError),
        (LOGIN, ValueError("Expecting value"), NeakasaApiClientError),
        ("sid", 500, NeakasaApiClientSignInFailedError),
        ("vid", OFFLINE, NeakasaApiClientCommunicationError),
    ],
)
async def test_errors_of_a_sign_in(client, cloud, sessions, name, failure, error):
    cloud.fail(name, failure)

    with pytest.raises(error) as raised:
        await client.async_login()

    assert type(raised.value) is error
    assert not client.has_session
    assert len(sessions) == 1


@pytest.mark.parametrize(
    ("name", "failure", "error"),
    [
        (LOGIN, WRONG_PASSWORD, NeakasaApiClientAuthenticationError),
        (LOGIN, OFFLINE, NeakasaApiClientSignInFailedError),
        ("sid", 500, NeakasaApiClientSignInFailedError),
        ("vid", OFFLINE, NeakasaApiClientSignInFailedError),
    ],
)
async def test_errors_of_a_sign_in_by_the_sdk(signed_in, cloud, name, failure, error):
    """The SDK signs in on its own when it cannot renew the token of the gateway."""
    attempts = signed_in.sign_in_attempts
    cloud.expire_ali_token()
    cloud.fail(name, failure)

    with pytest.raises(error) as raised:
        await signed_in.async_get_status(DEVICE_NAME)

    assert type(raised.value) is error
    assert cloud.logins == 1
    assert signed_in.sign_in_attempts != attempts


async def test_only_a_sign_in_counts_as_an_attempt(signed_in, cloud):
    attempts = signed_in.sign_in_attempts
    cloud.expire_iot_token()

    await signed_in.async_list_devices()

    assert signed_in.sign_in_attempts == attempts

    cloud.expire_ali_token()

    await signed_in.async_list_devices()

    assert signed_in.sign_in_attempts != attempts


@pytest.mark.parametrize(
    ("expire", "logins"),
    [(FakeCloud.expire_iot_token, 0), (FakeCloud.expire_ali_token, 1)],
)
async def test_requests_rejected_at_the_same_time_renew_the_session_once(
    signed_in, cloud, expire, logins
):
    expire(cloud)

    await asyncio.gather(
        signed_in.async_get_status(DEVICE_NAME),
        signed_in.async_start_clean(DEVICE_NAME),
        signed_in.async_set_child_lock(DEVICE_NAME, enabled=True),
    )

    assert cloud.requests.count("iot token") == 1
    assert cloud.logins == logins


async def test_a_weight_waits_for_a_sign_in(signed_in, cloud):
    gate = cloud.hold(LOGIN)
    sign_in = asyncio.create_task(signed_in.async_sign_in_again())
    await cloud.asked[LOGIN].wait()
    save = asyncio.create_task(
        signed_in.async_set_cat_weight(
            DEVICE_NAME, CAT_ID, 4.8, unit="kg", zone_seconds=0
        )
    )
    await asyncio.sleep(0)
    gate.set()

    await asyncio.gather(sign_in, save)

    assert cloud.requests[-1] == "update cat"
