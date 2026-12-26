import json
from pathlib import Path

import pytest
from homeassistant.const import STATE_UNKNOWN
from neakasa_litterbox_sdk import OperatingState

from ..cloud import DEVICE_NAME, IOT_ID, cat, properties, record

MEASURED_WEIGHT = "sensor.neakasa_m1_whiskers_measured_weight"
STATUS = "sensor.neakasa_m1_status"
ENGLISH = json.loads(
    Path("custom_components/neakasa_litterbox/translations/en.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize(
    "state", [state for state in OperatingState if state is not OperatingState.UNKNOWN]
)
async def test_every_state_of_the_sdk_is_a_translated_option(hass, cloud, poll, state):
    cloud.properties[IOT_ID] = properties(bucketStatus=state.value)
    await poll()
    shown = hass.states.get(STATUS)
    assert shown.state == state.name.lower()
    assert shown.state in shown.attributes["options"]
    assert shown.state in ENGLISH["entity"]["sensor"]["operating_state"]["state"]


async def test_a_state_the_sdk_does_not_know_is_unknown(hass, cloud, poll):
    cloud.properties[IOT_ID] = properties(bucketStatus=77)
    await poll()
    assert hass.states.get(STATUS).state == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("visit_unit", "profile_unit", "unit"),
    [
        ("lbs", "kg", "lb"),
        ("", "lb", "lb"),
        ("", "", "kg"),
        ("stone", "kg", "kg"),
    ],
)
async def test_measured_weight_uses_the_unit_of_the_visit_then_of_the_profile(
    hass, cloud, config_entry, visit_unit, profile_unit, unit
):
    cloud.records[DEVICE_NAME] = [record(unit=visit_unit)]
    cloud.cats[DEVICE_NAME] = [cat(unit=profile_unit)]
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(MEASURED_WEIGHT)
    assert state.attributes["unit_of_measurement"] == unit


async def test_a_cat_without_visits(hass, cloud, poll):
    cloud.records[DEVICE_NAME] = []
    await poll()
    assert hass.states.get(MEASURED_WEIGHT).state == STATE_UNKNOWN
    for name in ("last_visit", "whiskers_last_visit"):
        assert hass.states.get(f"sensor.neakasa_m1_{name}").state == STATE_UNKNOWN
    for name in ("visits_today", "whiskers_visits_today", "whiskers_time_in_box_today"):
        assert float(hass.states.get(f"sensor.neakasa_m1_{name}").state) == 0
