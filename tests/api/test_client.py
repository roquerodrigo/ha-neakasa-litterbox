import pytest
from neakasa_litterbox_sdk import OperatingState

from custom_components.neakasa_litterbox.api import (
    NeakasaApiClient,
    NeakasaApiClientError,
)

from ..cloud import CAT_ID, DEVICE_NAME, IOT_ID, PASSWORD, USERNAME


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
