"""
How often a poll signs in.

The cloud can lock an account that signs in too often, and each sign-in ends the
session of the mobile app.
"""

from collections import Counter
from datetime import timedelta
from itertools import combinations

import pytest
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    UpdateFailed,
    UpdateFailedUnreachable,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.neakasa_litterbox.api import (
    NeakasaApiClient,
    NeakasaApiClientAuthenticationError,
)
from custom_components.neakasa_litterbox.const import DOMAIN
from custom_components.neakasa_litterbox.coordinators import (
    NeakasaLitterBoxCoordinator,
)

from ..cloud import (
    CATS,
    DEVICE_BUSY,
    DEVICES,
    HANDSHAKE,
    IOT_TOKEN_REJECTED,
    LOGIN,
    OFFLINE,
    PASSWORD,
    POLL,
    RECORDS,
    SESSION_REJECTED,
    STATUS,
    SYSTEM_ERROR,
    USERNAME,
    WRONG_PASSWORD,
    FakeCloud,
    cat,
)

SCAN_INTERVAL = timedelta(minutes=10)
FAULTS = [
    *((name, OFFLINE) for name in (LOGIN, DEVICES, STATUS, CATS, RECORDS)),
    *((name, OFFLINE) for name in HANDSHAKE),
    *((name, 500) for name in HANDSHAKE),
    *((name, IOT_TOKEN_REJECTED) for name in (DEVICES, STATUS)),
    *((name, SESSION_REJECTED) for name in (CATS, RECORDS)),
    *((name, SYSTEM_ERROR) for name in (LOGIN, CATS, RECORDS)),
    (LOGIN, WRONG_PASSWORD),
    (STATUS, DEVICE_BUSY),
]
SESSIONS = {
    "valid": lambda _cloud: None,
    "ended": FakeCloud.end_session,
    "gateway token expired": FakeCloud.expire_iot_token,
    "all tokens expired": FakeCloud.expire_ali_token,
}


async def _build(hass) -> NeakasaLitterBoxCoordinator:
    """Return a coordinator that resumes a session, built outside of a setup."""
    sessions = []
    await NeakasaApiClient(
        USERNAME, PASSWORD, "us", session_listener=sessions.append
    ).async_login()
    client = NeakasaApiClient(USERNAME, PASSWORD, "us")
    await client.async_login(cached=sessions[-1])
    entry = MockConfigEntry(domain=DOMAIN)
    coordinator = NeakasaLitterBoxCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
        scan_interval=SCAN_INTERVAL,
        statistics_lookback=timedelta(days=7),
    )
    assert coordinator.config_entry is entry
    return coordinator


@pytest.fixture
async def coordinator(hass, cloud) -> NeakasaLitterBoxCoordinator:
    cloud.add_litter_box("iot-id-2", "dn-2", [cat(43, "Luna")])
    coordinator = await _build(hass)
    cloud.counted()
    return coordinator


async def _poll(coordinator) -> type[Exception] | None:
    try:
        coordinator.data = await coordinator._async_update_data()
    except (UpdateFailed, ConfigEntryAuthFailed) as exception:
        return type(exception)
    return None


@pytest.mark.parametrize("session", SESSIONS)
async def test_no_lasting_fault_makes_a_poll_sign_in_twice(
    hass, cloud, freezer, session
):
    """Try every pair of faults, for as long as three polls."""
    cloud.add_litter_box("iot-id-2", "dn-2", [cat(43, "Luna")])
    for faults in combinations(FAULTS, 2):
        cloud.recover()
        coordinator = await _build(hass)
        cloud.most_logins_at_once = 0
        SESSIONS[session](cloud)
        for fault in faults:
            cloud.fail(*fault)
        for _ in range(3):
            cloud.counted()
            await _poll(coordinator)
            assert cloud.counted()[LOGIN] <= 1, faults
            freezer.tick(SCAN_INTERVAL)
        assert cloud.most_logins_at_once <= 1


async def test_a_healthy_poll_only_reads(cloud, coordinator):
    assert await _poll(coordinator) is None
    # Two litter boxes, and one list of them.
    assert cloud.counted() == POLL + POLL - Counter([DEVICES])


@pytest.mark.parametrize(
    ("session", "signs_in"),
    [("ended", 1), ("gateway token expired", 0), ("all tokens expired", 1)],
)
async def test_an_expired_session_recovers_within_the_poll(
    cloud, coordinator, session, signs_in
):
    SESSIONS[session](cloud)
    assert await _poll(coordinator) is None
    assert cloud.logins == signs_in


async def test_a_session_replaced_in_the_middle_of_a_poll(cloud, coordinator):
    """The gateway signs in for the status, and the cats are then rejected."""
    cloud.gateway_answered = {DEVICES: cloud.expire_ali_token}
    assert await _poll(coordinator) is None
    assert cloud.logins == 1


async def test_a_failed_sign_in_comes_before_a_rejected_request(cloud, coordinator):
    """The status fails with a sign-in of the SDK, and the cats are rejected."""
    cloud.fail(STATUS, IOT_TOKEN_REJECTED)
    cloud.fail("vid", OFFLINE)
    cloud.fail(LOGIN, OFFLINE)
    cloud.fail(CATS, SESSION_REJECTED)
    assert await _poll(coordinator) is UpdateFailed
    assert cloud.logins == 1


async def test_a_blip_after_a_sign_in_waits_for_the_next_poll(cloud, coordinator):
    """Another try could make the SDK sign in again."""
    cloud.expire_ali_token()
    cloud.fail(CATS, OFFLINE, times=1)
    assert await _poll(coordinator) is UpdateFailedUnreachable
    counts = cloud.counted()
    assert (counts[LOGIN], counts[CATS]) == (1, 1)


async def test_a_refused_sign_in_is_never_repeated(
    hass, cloud, loaded_entry, poll, freezer
):
    cloud.password = "changed"
    cloud.end_session()
    await poll()
    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert cloud.counted()[LOGIN] == 1
    freezer.tick(SCAN_INTERVAL * 10)
    await poll()
    assert not cloud.counted()
    assert len(hass.config_entries.flow.async_progress()) == 1


@pytest.mark.parametrize("refused_by", ["poll", "command"])
async def test_commands_do_not_repeat_refused_credentials(
    hass, cloud, loaded_entry, poll, refused_by
):
    """The session of the entry is dead, and each one would sign in to replace it."""
    client = loaded_entry.runtime_data.client
    cloud.password = "changed"
    cloud.expire_ali_token()
    if refused_by == "poll":
        await poll()
    commands = [
        lambda: client.async_start_clean("dn-1"),
        lambda: client.async_set_child_lock("dn-1", enabled=True),
        lambda: client.async_set_cat_weight("dn-1", 42, 4.8, unit="kg", zone_seconds=0),
        client.async_login,
    ]
    for command in commands:
        with pytest.raises(NeakasaApiClientAuthenticationError, match="code 10061"):
            await command()
    assert cloud.logins == 1


async def test_the_sdk_refused_is_not_followed_by_another_sign_in(cloud, coordinator):
    cloud.password = "changed"
    cloud.expire_ali_token()
    assert await _poll(coordinator) is ConfigEntryAuthFailed
    assert cloud.logins == 1


async def test_credentials_that_were_accepted_never_open_a_reauth(cloud, coordinator):
    """The gateway refuses the handshake of a sign-in that worked."""
    cloud.end_session()
    cloud.fail("sid", 500)
    assert await _poll(coordinator) is UpdateFailed
    assert cloud.logins == 1


async def test_a_sign_in_that_did_not_help_makes_the_other_polls_wait(
    cloud, coordinator, freezer
):
    cloud.fail(CATS, SYSTEM_ERROR)
    assert await _poll(coordinator) is UpdateFailed
    assert cloud.counted()[LOGIN] == 1
    freezer.tick(SCAN_INTERVAL / 2 - timedelta(seconds=1))
    assert await _poll(coordinator) is UpdateFailed
    assert not cloud.counted()
    # Home Assistant rounds the interval of the scheduled polls down.
    freezer.tick(SCAN_INTERVAL / 2)
    cloud.recover()
    assert await _poll(coordinator) is None
    assert cloud.logins == 0


@pytest.mark.parametrize(
    ("request_name", "logins"), [(LOGIN, 1), ("vid", 0), ("iot token", 0)]
)
async def test_the_poll_after_a_failed_sign_in_recovers(
    cloud, coordinator, freezer, request_name, logins
):
    """A sign-in that only lacks the token of the gateway is not repeated."""
    cloud.end_session()
    cloud.fail(request_name, OFFLINE)
    await _poll(coordinator)
    assert cloud.counted()[LOGIN] == 1
    cloud.recover()
    freezer.tick(SCAN_INTERVAL)
    assert await _poll(coordinator) is None
    assert cloud.counted()[LOGIN] == logins


async def test_a_sign_in_that_cannot_be_completed_is_replaced(
    cloud, coordinator, freezer
):
    cloud.end_session()
    cloud.fail("sid", 500)
    logins = []
    for _ in range(3):
        await _poll(coordinator)
        logins.append(cloud.counted()[LOGIN])
        freezer.tick(SCAN_INTERVAL)
    assert logins == [1, 0, 1]
