import asyncio
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.const import STATE_UNAVAILABLE

from custom_components.neakasa_litterbox.coordinators import litter_box_coordinator

from ..cloud import (
    DEVICE_BUSY,
    DEVICES,
    GATEWAY_TIMEOUT,
    IOT_ID,
    OFFLINE,
    POLL,
    RECORDS,
    STATUS,
    properties,
)
from ..conftest import settle

# Read before the tests set it to 0.
RETRY_BASE_DELAY = litter_box_coordinator._TRANSIENT_RETRY_BASE_DELAY
INTERVAL = timedelta(minutes=10)
SAND = "sensor.neakasa_m1_sand_level"


@pytest.fixture
def sand_after(hass, freezer, poll):
    async def _sand_after(delay: timedelta) -> str:
        freezer.tick(delay)
        await poll()
        return hass.states.get(SAND).state

    return _sand_after


async def test_the_entry_polls_on_its_interval(cloud, loaded_entry, pass_time):
    await pass_time(timedelta(minutes=9, seconds=58))
    assert not cloud.counted()
    await pass_time(timedelta(seconds=3))
    assert cloud.counted() == POLL


async def test_a_single_failure_keeps_the_last_values(cloud, sand_after):
    cloud.fail(DEVICES, OFFLINE)
    assert await sand_after(INTERVAL) == "60"
    assert await sand_after(INTERVAL) == STATE_UNAVAILABLE
    assert await sand_after(INTERVAL) == STATE_UNAVAILABLE
    cloud.recover()
    assert await sand_after(INTERVAL) == "60"
    cloud.fail(DEVICES, OFFLINE)
    assert await sand_after(INTERVAL) == "60"


@pytest.mark.parametrize(("failure", "level"), [(OFFLINE, "INFO"), (500, "ERROR")])
async def test_an_unreachable_cloud_is_not_logged_as_an_error(
    cloud, sand_after, caplog, failure, level
):
    cloud.fail(DEVICES, failure)
    for _ in range(3):
        await sand_after(INTERVAL)
    [record] = [
        record
        for record in caplog.records
        if record.name.startswith("custom_components")
        and "Failed to" in record.getMessage()
        and record.levelname != "DEBUG"
    ]
    assert record.levelname == level


@pytest.mark.parametrize("failure", [OFFLINE, GATEWAY_TIMEOUT])
@pytest.mark.parametrize("name", [DEVICES, STATUS])
async def test_a_blip_of_the_network_is_retried_within_the_poll(
    cloud, sand_after, name, failure
):
    cloud.properties[IOT_ID] = properties(Sand={"percent": 30})
    cloud.fail(name, failure, times=2)
    assert await sand_after(timedelta(0)) == "30"
    assert cloud.counted()[DEVICES] == 3


async def test_the_retries_wait_two_and_four_seconds(cloud, loaded_entry, pass_time):
    cloud.fail(DEVICES, OFFLINE)
    with patch.object(
        litter_box_coordinator, "_TRANSIENT_RETRY_BASE_DELAY", RETRY_BASE_DELAY
    ):
        poll = asyncio.create_task(
            loaded_entry.runtime_data.coordinator.async_refresh()
        )
        await settle()
        asked_at = [0] * cloud.counted()[DEVICES]
        for second in range(1, 8):
            await pass_time(timedelta(seconds=1))
            asked_at += [second] * cloud.counted()[DEVICES]
        assert poll.done()
    assert asked_at == [0, 2, 6]


async def test_a_poll_without_news_writes_no_state(loaded_entry, poll):
    calls = []
    coordinator = loaded_entry.runtime_data.coordinator
    coordinator.async_add_listener(lambda: calls.append(None))
    await poll(2)
    assert not calls


async def test_the_retries_within_a_poll_are_limited(cloud, sand_after):
    cloud.fail(DEVICES, OFFLINE)
    await sand_after(timedelta(0))
    assert cloud.counted() == {DEVICES: 3}


async def test_any_other_error_waits_for_the_next_poll(cloud, sand_after):
    cloud.fail(RECORDS, ValueError("Expecting value: line 1 column 1 (char 0)"))
    assert await sand_after(INTERVAL) == "60"
    assert cloud.counted() == POLL


async def test_a_box_in_a_cycle_keeps_its_last_values(cloud, sand_after):
    cloud.fail(STATUS, DEVICE_BUSY)
    for _ in range(3):
        assert await sand_after(INTERVAL) == "60"


async def test_an_empty_answer_is_not_a_failure(hass, cloud, poll):
    cloud.cats["dn-1"] = []
    cloud.records["dn-1"] = []
    await poll()
    assert hass.states.get(SAND).state == "60"
    assert cloud.counted() == POLL
