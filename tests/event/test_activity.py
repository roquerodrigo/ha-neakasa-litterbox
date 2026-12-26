from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_capture_events, async_mock_service

from ..cloud import DEVICE_NAME, DEVICES, IOT_ID, OFFLINE, record

README = Path("README.md").read_text(encoding="utf-8")
ACTIVITY = "event.neakasa_m1_activity"
CLEANING = {"type": 2, "cat_id": 0, "weight": 20, "unit": ""}
LEVELING = {"type": 3, "cat_id": 0, "weight": 0, "unit": ""}


def _record(record_id: int, end_time: int = 1_700_001_100, **changes) -> dict:
    return record(record_id, start_time=1_700_001_000, end_time=end_time, **changes)


@pytest.fixture
def poll_with(cloud, poll):
    async def _poll(*records: dict) -> None:
        cloud.records[DEVICE_NAME] = list(records)
        await poll()

    return _poll


def _fired(state_changes) -> list[str]:
    return [
        event.data["new_state"].attributes["event_type"]
        for event in state_changes
        if event.data["entity_id"] == ACTIVITY
    ]


async def test_the_first_setup_does_not_replay_the_history(hass, loaded_entry):
    state = hass.states.get(ACTIVITY)
    assert state.state == STATE_UNKNOWN
    assert state.attributes["event_type"] is None


async def test_a_visit_fires_with_the_time_it_happened(hass, poll_with):
    await poll_with(_record(2))
    attributes = hass.states.get(ACTIVITY).attributes
    assert attributes["event_type"] == "cat_visit"
    assert attributes["record_id"] == 2
    assert attributes["started_at"] == "2023-11-14T22:30:00+00:00"
    assert attributes["ended_at"] == "2023-11-14T22:31:40+00:00"
    assert attributes["duration_seconds"] == 100
    assert attributes["cat_id"] == 42
    assert attributes["cat_name"] == "Whiskers"
    assert attributes["weight"] == 4.1
    assert attributes["weight_unit"] == "kg"


@pytest.mark.parametrize(("cat_id", "shown"), [(0, None), (7, 7)])
async def test_a_cat_that_is_not_listed_has_no_name(hass, poll_with, cat_id, shown):
    await poll_with(_record(2, cat_id=cat_id))
    attributes = hass.states.get(ACTIVITY).attributes
    assert attributes["cat_id"] == shown
    assert attributes["cat_name"] is None


@pytest.mark.parametrize(
    ("changes", "event_type"),
    [(CLEANING, "cleaning_completed"), (LEVELING, "leveling_completed")],
)
async def test_a_cycle_of_the_box_has_no_cat(hass, poll_with, changes, event_type):
    await poll_with(_record(2, **changes))
    attributes = hass.states.get(ACTIVITY).attributes
    assert attributes["event_type"] == event_type
    assert attributes["duration_seconds"] == 100
    assert "cat_id" not in attributes
    assert "weight" not in attributes


async def test_each_record_fires_once_oldest_first(hass, poll_with):
    state_changes = async_capture_events(hass, EVENT_STATE_CHANGED)
    records = [_record(5, 1_700_002_000), _record(6, 1_700_001_500, **CLEANING)]
    await poll_with(*records)
    assert _fired(state_changes) == ["cleaning_completed", "cat_visit"]
    await poll_with(*records, _record(7))
    assert _fired(state_changes) == ["cleaning_completed", "cat_visit", "cat_visit"]


async def test_a_recovery_is_written_before_the_event(
    hass, cloud, poll, poll_with, freezer
):
    """Automations often leave out what comes from ``unavailable``."""
    cloud.fail(DEVICES, OFFLINE)
    await poll()
    freezer.tick(timedelta(minutes=10))
    await poll()
    assert hass.states.get(ACTIVITY).state == STATE_UNAVAILABLE
    cloud.recover()
    changes = async_capture_events(hass, EVENT_STATE_CHANGED)
    await poll_with(_record(2))
    states = [
        change.data["new_state"].attributes["event_type"]
        for change in changes
        if change.data["entity_id"] == ACTIVITY
    ]
    assert states == [None, "cat_visit"]


async def test_the_log_does_not_identify_the_litter_box(poll_with, caplog):
    await poll_with(_record(2))
    lines = [
        record.getMessage()
        for record in caplog.records
        if record.name == "custom_components.neakasa_litterbox"
    ]
    assert "New activity records: 1" in lines
    assert not [line for line in lines if IOT_ID in line]


async def test_a_reload_does_not_fire_again(hass, loaded_entry, poll_with):
    await poll_with(_record(2))
    triggered_at = hass.states.get(ACTIVITY).state
    await hass.config_entries.async_reload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(ACTIVITY)
    assert state.state == triggered_at
    assert state.attributes["record_id"] == 2


async def test_removing_the_entry_deletes_the_file(
    hass, hass_storage, loaded_entry, poll_with
):
    await poll_with(_record(2))
    key = f"neakasa_litterbox.{loaded_entry.entry_id}.activity_records"
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert key in hass_storage
    await hass.config_entries.async_remove(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


@pytest.fixture
async def notifications(hass, loaded_entry) -> list:
    """Run the first example automation of the README."""
    example = README.split("### Example automations")[1].split("```")[1]
    calls = async_mock_service(hass, "notify", "notify")
    automation = {"alias": "Example", **yaml.safe_load(example.removeprefix("yaml"))}
    # Home Assistant would copy its blueprints to the configuration folder.
    with patch(
        "homeassistant.components.blueprint.models.DomainBlueprints.async_populate"
    ):
        assert await async_setup_component(
            hass, "automation", {"automation": automation}
        )
    await hass.async_block_till_done()
    return calls


async def test_the_example_notifies_each_visit_once(poll_with, notifications):
    await poll_with(_record(2), _record(3))
    assert [call.data["message"].strip() for call in notifications] == [
        "Whiskers used the litter box (4.1 kg)."
    ] * 2


@pytest.mark.parametrize("new_records", [[], [_record(3)]])
async def test_the_example_is_quiet_about_a_recovery(
    cloud, poll, poll_with, notifications, new_records
):
    """An entity that is available again shows the last visit again."""
    await poll_with(_record(2))
    notifications.clear()
    cloud.fail(DEVICES, OFFLINE)
    await poll(2)
    cloud.recover()
    await poll_with(_record(2), *new_records)
    assert len(notifications) == len(new_records)


@pytest.mark.parametrize("new_records", [[], [_record(3), _record(4)]])
async def test_the_example_is_quiet_about_a_reload(
    hass, cloud, loaded_entry, poll_with, notifications, new_records
):
    await poll_with(_record(2))
    notifications.clear()
    cloud.records[DEVICE_NAME] = [_record(2), *new_records]
    await hass.config_entries.async_reload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert len(notifications) == len(new_records)
