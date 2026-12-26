import asyncio
from collections import Counter
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE
from neakasa_litterbox_sdk import StatusStream
from pytest_homeassistant.common import async_capture_events

from ..cloud import (
    CATS,
    DEVICES,
    LOGIN,
    MQTT_CREDENTIALS,
    OFFLINE,
    POLL,
    RECORDS,
    STATUS,
)
from ..conftest import settle

SAND = "sensor.neakasa_m1_sand_level"
SILENT_MODE = "switch.neakasa_m1_silent_mode"
MEASURED_WEIGHT = "sensor.neakasa_m1_whiskers_measured_weight"
CONNECTION = Counter([MQTT_CREDENTIALS, "connect", "bind"])
SECOND = timedelta(seconds=1)
MINUTE = timedelta(minutes=1)
# Long enough for any connection to be tried again.
LONGEST_PAUSE = timedelta(seconds=121)


async def _drop(cloud) -> None:
    """Lose the connection and let the supervisor notice it."""
    [connection] = cloud.open_connections
    connection.drop()
    await settle()


def _state(hass, entity_id: str) -> str:
    return hass.states.get(entity_id).state


async def test_a_push_is_shown_at_once(hass, cloud, loaded_entry):
    await cloud.push({"Sand": {"percent": 25}, "silentMode": 1, "newField": 7})
    assert _state(hass, SAND) == "25"
    assert _state(hass, SILENT_MODE) == "on"
    assert not cloud.requests


@pytest.mark.parametrize(
    ("items", "device_name"),
    [({"newField": 7}, "dn-1"), ({"Sand": {"percent": 25}}, "dn-9")],
)
async def test_a_push_about_something_unknown_is_ignored(
    hass, cloud, loaded_entry, items, device_name
):
    coordinator = loaded_entry.runtime_data.coordinator
    before = coordinator.data
    await cloud.push(items, device_name)
    assert coordinator.data is before


async def test_pushes_do_not_put_off_the_next_poll(
    hass, cloud, loaded_entry, pass_time
):
    """The cats and the visits only come from the poll."""
    cloud.records["dn-1"] = []
    for percent in range(1, 10):
        await pass_time(MINUTE)
        await cloud.push({"Sand": {"percent": percent}})
    assert not cloud.requests
    assert _state(hass, MEASURED_WEIGHT) == "4.1"
    await pass_time(MINUTE + SECOND)
    assert cloud.counted() == POLL
    assert _state(hass, MEASURED_WEIGHT) == "unknown"
    await pass_time(MINUTE * 9)
    assert not cloud.requests
    await pass_time(MINUTE + SECOND)
    assert cloud.counted() == POLL


@pytest.mark.parametrize("held", [DEVICES, STATUS, RECORDS])
async def test_a_poll_in_progress_keeps_what_was_pushed_meanwhile(
    hass, cloud, loaded_entry, held
):
    gate = cloud.hold(held)
    poll = asyncio.create_task(loaded_entry.runtime_data.coordinator.async_refresh())
    await cloud.asked[held].wait()
    await cloud.push({"Sand": {"percent": 25}})
    gate.set()
    await poll
    # A poll that brings back what there was before it notifies nobody, and the old
    # value only shows with the next change.
    await cloud.push({"silentMode": 1})
    assert _state(hass, SAND) == "25"


async def test_a_poll_replaces_what_was_pushed_before_it(hass, cloud, poll):
    await cloud.push({"Sand": {"percent": 25}})
    await poll()
    assert _state(hass, SAND) == "60"


async def test_a_failed_poll_keeps_what_was_pushed_meanwhile(hass, cloud, loaded_entry):
    gate = cloud.hold(RECORDS)
    cloud.fail(RECORDS, 500)
    poll = asyncio.create_task(loaded_entry.runtime_data.coordinator.async_refresh())
    await cloud.asked[RECORDS].wait()
    await cloud.push({"Sand": {"percent": 25}})
    gate.set()
    await poll
    assert _state(hass, SAND) == "25"


async def test_a_push_does_not_hide_that_the_polls_fail(
    hass, cloud, loaded_entry, pass_time
):
    """The entities would come and go with every push until the polls work."""
    sand = async_capture_events(hass, EVENT_STATE_CHANGED)
    cloud.fail(DEVICES, OFFLINE)
    for percent in range(1, 9):
        await pass_time(MINUTE * 13)
        await cloud.push({"Sand": {"percent": percent}})
    states = [
        change.data["new_state"].state
        for change in sand
        if change.data["entity_id"] == SAND
    ]
    assert states == ["1", STATE_UNAVAILABLE]
    assert not loaded_entry.runtime_data.coordinator.last_update_success


async def test_a_push_during_a_poll_that_fails_leaves_the_entities_unavailable(
    hass, cloud, loaded_entry, poll
):
    cloud.fail(DEVICES, 500)
    await poll(2)
    gate = cloud.hold(DEVICES)
    failing = asyncio.create_task(loaded_entry.runtime_data.coordinator.async_refresh())
    await cloud.asked[DEVICES].wait()
    await cloud.push({"Sand": {"percent": 25}})
    gate.set()
    await failing
    assert _state(hass, SAND) == STATE_UNAVAILABLE


async def test_the_first_connection_does_not_poll(cloud, config_entry, hass):
    await hass.config_entries.async_setup(config_entry.entry_id)
    await settle()
    counts = cloud.counted()
    assert {name: counts[name] for name in POLL} == POLL
    assert {name: counts[name] for name in CONNECTION} == CONNECTION


async def test_the_setup_does_not_wait_for_the_stream(cloud, config_entry, hass):
    gate = cloud.hold("connect")
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.LOADED
    assert not cloud.open_connections
    gate.set()
    await settle()
    assert cloud.open_connections


async def test_a_dropped_connection_is_closed_and_opened_again(
    cloud, loaded_entry, pass_time
):
    [connection] = cloud.open_connections
    await _drop(cloud)
    assert cloud.counted() == Counter(["disconnect"])
    await pass_time(SECOND * 2)
    assert cloud.counted() == CONNECTION
    [reconnected] = cloud.open_connections
    assert reconnected is not connection


async def test_a_new_connection_uses_the_current_session(
    cloud, loaded_entry, pass_time, poll
):
    """The SDK, left to reconnect, would insist on the session of the first stream."""
    cloud.expire_iot_token()
    await poll()
    await _drop(cloud)
    await pass_time(SECOND * 2)
    assert cloud.open_connections


def _fail_once(statement):
    """Make one statement of the supervisor fail once."""
    raised = False
    original = getattr(StatusStream, statement)

    def fail_once(stream, *arguments, **options):
        nonlocal raised
        if not raised:
            raised = True
            msg = "unexpected"
            raise RuntimeError(msg)
        return original(stream, *arguments, **options)

    return patch.object(StatusStream, statement, fail_once)


@pytest.mark.parametrize(
    "statement", ["__init__", "on_change", "start", "run_forever", "stop"]
)
async def test_no_failure_ends_the_supervisor(
    hass, cloud, loaded_entry, pass_time, caplog, statement
):
    with _fail_once(statement):
        await _drop(cloud)
        for _ in range(3):
            await pass_time(LONGEST_PAUSE)
    await cloud.push({"Sand": {"percent": 25}})
    assert _state(hass, SAND) == "25"
    assert "Push stream lost" in caplog.text


async def test_a_client_without_a_session_does_not_end_the_supervisor(
    hass, cloud, loaded_entry, pass_time, poll
):
    """The SDK refuses to build a stream after a sign-in that failed."""
    cloud.end_session()
    cloud.fail(LOGIN, OFFLINE)
    await poll()
    await _drop(cloud)
    await pass_time(SECOND * 2)
    assert not cloud.open_connections
    cloud.recover()
    await pass_time(MINUTE * 10)
    await pass_time(LONGEST_PAUSE)
    assert cloud.open_connections


async def test_the_pause_grows_up_to_two_minutes(cloud, loaded_entry, pass_time):
    cloud.fail(MQTT_CREDENTIALS, OFFLINE)
    await _drop(cloud)
    attempts = []
    for second in range(1, 370):
        await pass_time(SECOND)
        if cloud.counted()[MQTT_CREDENTIALS]:
            attempts.append(second)
    pauses = [
        after - before for before, after in zip([0, *attempts], attempts, strict=False)
    ]
    assert pauses == [1, 2, 4, 8, 16, 32, 64, 120, 120]


@pytest.mark.parametrize(
    ("uptime", "is_open_at_once"), [(SECOND * 10, True), (SECOND * 9, False)]
)
async def test_a_stable_connection_starts_the_pauses_again(
    cloud, loaded_entry, pass_time, uptime, is_open_at_once
):
    for pause in (1, 2, 4):
        await _drop(cloud)
        await pass_time(SECOND * pause)
    await pass_time(uptime)
    await _drop(cloud)
    await pass_time(SECOND)
    assert bool(cloud.open_connections) is is_open_at_once


@pytest.mark.parametrize(("failures", "polls"), [(2, 0), (5, 1)])
async def test_only_a_long_outage_polls_when_the_stream_is_back(
    cloud, loaded_entry, pass_time, failures, polls
):
    """After 7 and 63 seconds."""
    cloud.fail(MQTT_CREDENTIALS, OFFLINE, times=failures)
    await _drop(cloud)
    for _ in range(70):
        await pass_time(SECOND)
    assert cloud.open_connections
    assert cloud.counted()[DEVICES] == polls


async def test_an_outage_is_logged_once(cloud, loaded_entry, pass_time, caplog):
    cloud.fail(MQTT_CREDENTIALS, OFFLINE, times=4)
    await _drop(cloud)
    for _ in range(40):
        await pass_time(SECOND)
    lines = [
        (record.levelname, record.getMessage())
        for record in caplog.records
        if "Push stream" in record.getMessage() and record.levelname != "DEBUG"
    ]
    assert [level for level, _message in lines] == ["WARNING", "INFO"]
    assert "Disconnected by the broker" in lines[0][1]


async def test_unloading_closes_the_stream(hass, cloud, loaded_entry):
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert not cloud.open_connections
    assert not loaded_entry._background_tasks


@pytest.mark.parametrize("step", [MQTT_CREDENTIALS, "connect", "bind"])
async def test_unloading_during_a_connection_leaves_nothing_open(
    hass, cloud, config_entry, step
):
    """The broker is reached in a thread, which nothing interrupts."""
    gate = cloud.hold(step)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await cloud.asked[step].wait()
    await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert not config_entry._background_tasks
    gate.set()
    await settle()
    assert cloud.connections
    assert not cloud.open_connections


async def test_unloading_during_a_pause_never_connects_again(
    hass, cloud, loaded_entry, pass_time
):
    await _drop(cloud)
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    cloud.counted()
    await pass_time(LONGEST_PAUSE)
    assert not cloud.requests


async def test_a_setup_that_fails_leaves_no_stream(hass, cloud, config_entry):
    cloud.fail(CATS, OFFLINE)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await settle()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert not cloud.connections
