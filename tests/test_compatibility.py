"""
Contract with the installations that already exist.

Nothing here can change without a migration: these are identifiers stored in the
registries, data stored in the entry and in the storage files, and states,
attributes and actions used by automations.
"""

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_get_all_descriptions
from pytest_homeassistant.common import MockConfigEntry

from custom_components.neakasa_litterbox.const import DOMAIN

from .cloud import IOT_ID, PASSWORD, USERNAME, FakeCloud, record

ENTRY_ID = "01JNEAKASALITTERBOX0000001"
ENTRY_DATA = {"username": USERNAME, "password": PASSWORD, "region": "us"}
# The number selectors of the options form used to store floats.
ENTRY_OPTIONS = {"scan_interval": 300.0, "statistics_lookback_days": 14.0}
ATTRIBUTION = "Data provided by the Neakasa cloud"
CAT_IDENTIFIER = f"{IOT_ID}-cat-42"
SESSION_KEY = f"neakasa_litterbox.{ENTRY_ID}.session"
RECORDS_KEY = f"neakasa_litterbox.{ENTRY_ID}.activity_records"

ENTITIES = {
    ("binary_sensor.neakasa_m1_needs_cleaning", "needs_cleaning", "needs_cleaning"),
    ("binary_sensor.neakasa_m1_waste_bucket_full", "bucket_full", "bucket_full"),
    ("button.neakasa_m1_clean_now", "clean_now", "clean_now"),
    ("button.neakasa_m1_level_now", "level_now", "level_now"),
    ("event.neakasa_m1_activity", "activity", "activity"),
    ("image.neakasa_m1_whiskers_photo", "cat_42_photo", "cat_photo"),
    (
        "number.neakasa_m1_delay_after_the_cat_leaves",
        "auto_clean_delay",
        "auto_clean_delay",
    ),
    (
        "number.neakasa_m1_interval_between_cleanings",
        "auto_clean_interval",
        "auto_clean_interval",
    ),
    ("number.neakasa_m1_sand_calibration", "calibrate_sand", "calibrate_sand"),
    (
        "number.neakasa_m1_whiskers_weight",
        "cat_42_profile_weight",
        "cat_profile_weight",
    ),
    ("select.neakasa_m1_auto_clean_mode", "auto_clean_mode", "auto_clean_mode"),
    ("sensor.neakasa_m1_last_visit", "last_visit", "last_visit"),
    ("sensor.neakasa_m1_sand_level", "sand_percent", "sand_percent"),
    ("sensor.neakasa_m1_status", "operating_state", "operating_state"),
    ("sensor.neakasa_m1_visits_today", "visits_today", "visits_today"),
    ("sensor.neakasa_m1_whiskers_last_visit", "cat_42_last_visit", "cat_last_visit"),
    ("sensor.neakasa_m1_whiskers_measured_weight", "cat_42_weight", "cat_weight"),
    (
        "sensor.neakasa_m1_whiskers_time_in_box_today",
        "cat_42_time_in_box_today",
        "cat_time_in_box_today",
    ),
    (
        "sensor.neakasa_m1_whiskers_visits_today",
        "cat_42_visits_today",
        "cat_visits_today",
    ),
    ("switch.neakasa_m1_auto_clean", "auto_clean", "auto_clean"),
    ("switch.neakasa_m1_auto_level", "auto_level", "auto_level"),
    ("switch.neakasa_m1_child_lock", "child_lock", "child_lock"),
    ("switch.neakasa_m1_silent_mode", "silent_mode", "silent_mode"),
}

STATES = {
    "binary_sensor.neakasa_m1_needs_cleaning": ("off", {"device_class": "problem"}),
    "binary_sensor.neakasa_m1_waste_bucket_full": ("off", {"device_class": "problem"}),
    "button.neakasa_m1_clean_now": ("unknown", {"icon": "mdi:broom"}),
    "button.neakasa_m1_level_now": ("unknown", {"icon": "mdi:layers"}),
    "event.neakasa_m1_activity": (
        "2023-11-14T23:00:00.000+00:00",
        {
            "icon": "mdi:history",
            "event_types": ["cat_visit", "cleaning_completed", "leveling_completed"],
            "event_type": "cat_visit",
            "record_id": 2,
            "started_at": "2023-11-14T22:30:00+00:00",
            "ended_at": "2023-11-14T22:31:00+00:00",
            "duration_seconds": 60,
            "cat_id": 42,
            "cat_name": "Whiskers",
            "weight": 4.3,
            "weight_unit": "kg",
        },
    ),
    "image.neakasa_m1_whiskers_photo": ("2023-11-14T23:00:00+00:00", {}),
    "number.neakasa_m1_delay_after_the_cat_leaves": (
        "5",
        {
            "device_class": "duration",
            "icon": "mdi:timer-sand",
            "min": 1,
            "max": 60,
            "step": 1,
            "mode": "slider",
            "unit_of_measurement": "min",
        },
    ),
    "number.neakasa_m1_interval_between_cleanings": (
        "unavailable",
        {"device_class": "duration", "icon": "mdi:timer-refresh-outline"},
    ),
    # The minimum and the step are left out, since the litter box never took a 0.
    "number.neakasa_m1_sand_calibration": (
        "60",
        {
            "icon": "mdi:tune-variant",
            "max": 100,
            "mode": "slider",
            "unit_of_measurement": "%",
        },
    ),
    "number.neakasa_m1_whiskers_weight": (
        "4.2",
        {
            "device_class": "weight",
            "min": 0.1,
            "max": 100,
            "step": 0.1,
            "mode": "box",
            "unit_of_measurement": "kg",
        },
    ),
    "select.neakasa_m1_auto_clean_mode": (
        "smart",
        {"icon": "mdi:calendar-clock", "options": ["smart", "cycle"]},
    ),
    "sensor.neakasa_m1_last_visit": (
        "2023-11-14T22:30:00+00:00",
        {"device_class": "timestamp"},
    ),
    "sensor.neakasa_m1_sand_level": (
        "60",
        {
            "icon": "mdi:countertop",
            "state_class": "measurement",
            "unit_of_measurement": "%",
        },
    ),
    "sensor.neakasa_m1_status": (
        "idle",
        {
            "device_class": "enum",
            "options": [
                "idle",
                "restoring",
                "cleaning",
                "leveling",
                "cat_appears",
                "cleaning_interrupted",
            ],
        },
    ),
    "sensor.neakasa_m1_visits_today": (
        "2",
        {"icon": "mdi:cat", "state_class": "measurement"},
    ),
    "sensor.neakasa_m1_whiskers_last_visit": (
        "2023-11-14T22:30:00+00:00",
        {"device_class": "timestamp"},
    ),
    "sensor.neakasa_m1_whiskers_measured_weight": (
        "4.3",
        {
            "device_class": "weight",
            "state_class": "measurement",
            "unit_of_measurement": "kg",
        },
    ),
    "sensor.neakasa_m1_whiskers_time_in_box_today": (
        "2.66666666666667",
        {
            "device_class": "duration",
            "icon": "mdi:timer-outline",
            "state_class": "total_increasing",
            "unit_of_measurement": "min",
        },
    ),
    "sensor.neakasa_m1_whiskers_visits_today": (
        "2",
        {"icon": "mdi:paw", "state_class": "measurement"},
    ),
    "switch.neakasa_m1_auto_clean": ("on", {"icon": "mdi:broom"}),
    "switch.neakasa_m1_auto_level": ("on", {"icon": "mdi:layers"}),
    "switch.neakasa_m1_child_lock": ("off", {"icon": "mdi:lock"}),
    "switch.neakasa_m1_silent_mode": ("off", {"icon": "mdi:volume-mute"}),
}


@pytest.fixture
def stored_session(hass_storage):
    """Leave the files an earlier version wrote, with a session still valid."""
    session = {
        "user_id": "1001",
        "user_token": "stored-user-token",
        "aes_key": "0123456789abcdef",
        "aes_iv": "fedcba9876543210",
        "user_info": {
            "user_id": 1001,
            "user_name": USERNAME,
            "ali_user_id": 1001,
            "ali_authentication_token": "stored-ali-token",
        },
        "issued_at": 1_699_900_000.0,
        "iot_token": "stored-iot-token",
        "iot_host": "us-east-1.api-iot.aliyuncs.com",
        "iot_oa_host": "oa.example.com",
    }
    for key, data in {
        SESSION_KEY: {"username": USERNAME, "region": "us", "login": session},
        # Reported up to record 1 of the visits.
        RECORDS_KEY: {IOT_ID: {"1": 1}},
    }.items():
        hass_storage[key] = {
            "version": 1,
            "minor_version": 1,
            "key": key,
            "data": data,
        }

    return session


@pytest.fixture
async def existing_entry(hass, stored_session, freezer):
    freezer.move_to("2023-11-14 23:00:00+00:00")
    cloud = FakeCloud()
    cloud.resume(stored_session)
    cloud.records["dn-1"] = [
        record(1),
        record(
            2, start_time=1_700_001_000, end_time=1_700_001_060, weight=4.3, unit="kg"
        ),
    ]
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        title=USERNAME,
        data=ENTRY_DATA,
        options=ENTRY_OPTIONS,
        unique_id="user_example_com",
        version=1,
    )
    entry.add_to_hass(hass)
    with cloud.online():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert cloud.logins == 0
        yield entry
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_the_entry_still_loads(existing_entry):
    assert existing_entry.state is ConfigEntryState.LOADED
    assert existing_entry.version == 1
    assert existing_entry.unique_id == "user_example_com"
    assert existing_entry.title == USERNAME
    assert existing_entry.data == ENTRY_DATA
    assert existing_entry.options == ENTRY_OPTIONS
    coordinator = existing_entry.runtime_data.coordinator
    assert coordinator.update_interval.total_seconds() == 300


async def test_entities_keep_their_identity(hass, existing_entry):
    assert {
        (entity.entity_id, entity.unique_id, entity.translation_key)
        for entity in er.async_entries_for_config_entry(er.async_get(hass), ENTRY_ID)
    } == {(entity_id, f"{IOT_ID}_{key}", name) for entity_id, key, name in ENTITIES}


async def test_devices_keep_their_identity(hass, existing_entry):
    registry = dr.async_get(hass)

    litter_box = registry.async_get_device_by_identifier((DOMAIN, IOT_ID), ENTRY_ID)

    assert (
        litter_box.name,
        litter_box.manufacturer,
        litter_box.model,
        litter_box.sw_version,
        litter_box.hw_version,
    ) == ("Neakasa M1", "Neakasa", "Neakasa M1", "1.2.3", "1.0")
    cat = registry.async_get_child_device_by_identifier(
        (DOMAIN, CAT_IDENTIFIER), ENTRY_ID
    )
    assert cat.name == "Whiskers"
    assert cat.parent_device_id == litter_box.id


@pytest.mark.parametrize("entity_id", sorted(STATES))
async def test_state_and_attributes(hass, existing_entry, entity_id):
    value, attributes = STATES[entity_id]

    state = hass.states.get(entity_id)

    assert state.state == value
    expected = {"attribution": ATTRIBUTION, "icon": None} | attributes
    assert {name: state.attributes.get(name) for name in expected} == expected


def test_every_entity_has_its_state_pinned():
    assert {entity_id for entity_id, *_ in ENTITIES} == set(STATES)


async def test_the_action_keeps_its_fields(hass, existing_entry):
    descriptions = await async_get_all_descriptions(hass)

    [(name, action)] = descriptions[DOMAIN].items()
    assert name == "set_cat_weight"
    assert set(action["fields"]) == {"device_id", "weight", "unit"}


async def test_the_stored_files_stay_readable(
    hass, hass_storage, existing_entry, stored_session
):
    await hass.config_entries.async_unload(ENTRY_ID)

    assert hass_storage[SESSION_KEY]["version"] == 1
    assert hass_storage[SESSION_KEY]["data"] == {
        "username": USERNAME,
        "region": "us",
        "login": stored_session,
    }
    assert hass_storage[RECORDS_KEY]["version"] == 1
    assert hass_storage[RECORDS_KEY]["data"] == {IOT_ID: {"1": 2}}
