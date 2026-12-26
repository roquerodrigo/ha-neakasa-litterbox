from datetime import timedelta

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import async_capture_events

from custom_components.neakasa_litterbox.const import (
    DOMAIN,
    MIN_SCAN_INTERVAL_SECONDS,
    STALE_CAT_POLLS,
)

from ..cloud import CATS, DEVICE_NAME, DEVICES, IOT_ID, OFFLINE, cat

INTERVAL = timedelta(minutes=10)
ENTITIES_OF_A_CAT = 6


@pytest.fixture
def cat_device(hass, config_entry):
    def _cat_device(cat_id: int = 42):
        return dr.async_get(hass).async_get_child_device_by_identifier(
            (DOMAIN, f"{IOT_ID}-cat-{cat_id}"), config_entry.entry_id
        )

    return _cat_device


@pytest.fixture
def removals(hass, loaded_entry):
    """
    Collect the removals of devices.

    Home Assistant gives a device that returns its name and area back, so the
    device at the end does not tell whether it was gone in between.
    """
    changes = async_capture_events(hass, dr.EVENT_DEVICE_REGISTRY_UPDATED)

    def _removals() -> list:
        return [change for change in changes if change.data["action"] == "remove"]

    return _removals


@pytest.fixture
def polls(freezer, poll):
    async def _polls(times: int) -> None:
        for _ in range(times):
            freezer.tick(INTERVAL)
            await poll()

    return _polls


def _cat_entities(hass, entry) -> list:
    return [
        entity
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if "_cat_42_" in entity.unique_id
    ]


async def test_a_cat_missing_from_an_answer_or_two_keeps_its_device(
    hass, cloud, loaded_entry, removals, polls
):
    cloud.cats[DEVICE_NAME] = [cat(43, "Luna")]
    await polls(2)
    entities = _cat_entities(hass, loaded_entry)
    assert len(entities) == ENTITIES_OF_A_CAT
    assert {hass.states.get(entity.entity_id).state for entity in entities} == {
        STATE_UNAVAILABLE
    }
    cloud.cats[DEVICE_NAME] = [cat()]
    await polls(1)
    assert hass.states.get("number.neakasa_m1_whiskers_weight").state == "4.2"
    assert not removals()


async def test_a_deleted_cat_is_removed_with_its_entities(
    hass, cloud, loaded_entry, cat_device, polls
):
    assert STALE_CAT_POLLS * MIN_SCAN_INTERVAL_SECONDS == 3600
    assert len(_cat_entities(hass, loaded_entry)) == ENTITIES_OF_A_CAT
    cloud.cats[DEVICE_NAME] = []
    await polls(60)
    assert cat_device() is not None
    await polls(1)
    assert cat_device() is None
    assert not _cat_entities(hass, loaded_entry)


async def test_a_cat_that_returns_starts_again(cloud, removals, polls):
    for _ in range(3):
        cloud.cats[DEVICE_NAME] = []
        await polls(40)
        cloud.cats[DEVICE_NAME] = [cat()]
        await polls(1)
    assert not removals()


async def test_a_failed_poll_does_not_count(cloud, removals, polls):
    cloud.cats[DEVICE_NAME] = []
    await polls(1)
    cloud.fail(DEVICES, OFFLINE)
    await polls(80)
    cloud.recover()
    await polls(1)
    assert not removals()


async def test_a_restart_does_not_remove_a_missing_cat(
    hass, cloud, loaded_entry, removals
):
    cloud.cats[DEVICE_NAME] = []
    await hass.config_entries.async_reload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert not removals()


async def test_a_cat_that_was_removed_gets_all_of_its_entities_back(
    hass, cloud, loaded_entry, cat_device, polls, caplog
):
    cloud.cats[DEVICE_NAME] = []
    await polls(61)
    cloud.cats[DEVICE_NAME] = [cat()]
    await polls(1)
    assert cat_device() is not None
    assert len(_cat_entities(hass, loaded_entry)) == ENTITIES_OF_A_CAT
    assert hass.states.get("number.neakasa_m1_whiskers_weight").state == "4.2"
    assert "does not generate unique IDs" not in caplog.text


async def test_the_cats_of_a_litter_box_that_is_left_out_stay(cloud, cat_device, polls):
    cloud.devices = []
    await polls(70)
    assert cat_device() is not None


async def test_the_log_does_not_name_the_cat(cloud, polls, caplog):
    cloud.cats[DEVICE_NAME] = []
    await polls(61)
    lines = [
        record.getMessage()
        for record in caplog.records
        if record.name == "custom_components.neakasa_litterbox"
    ]
    assert any("Removing the device" in line for line in lines)
    assert not [line for line in lines if "Whiskers" in line or IOT_ID in line]


async def test_the_user_can_delete_a_missing_cat_at_once(
    hass, cloud, loaded_entry, cat_device, polls
):
    from custom_components.neakasa_litterbox import async_remove_config_entry_device

    cloud.cats[DEVICE_NAME] = []
    await polls(1)
    assert await async_remove_config_entry_device(hass, loaded_entry, cat_device())
    assert CATS in cloud.requests
