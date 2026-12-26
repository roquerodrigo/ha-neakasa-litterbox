import pytest

from ..cloud import CATS, DEVICES, RECORDS, STATUS

POLLED = [DEVICES, STATUS, CATS, RECORDS]
SAND = "number.neakasa_m1_sand_calibration"
SWITCHES = [
    "switch.neakasa_m1_auto_clean",
    "switch.neakasa_m1_auto_level",
    "switch.neakasa_m1_child_lock",
    "switch.neakasa_m1_silent_mode",
]
BUTTONS = ["button.neakasa_m1_clean_now", "button.neakasa_m1_level_now"]


async def _call(hass, action: str, entity_id: str, **data) -> None:
    await hass.services.async_call(
        *action.split("."), {"entity_id": entity_id, **data}, blocking=True
    )


@pytest.mark.parametrize("entity_id", SWITCHES)
@pytest.mark.parametrize("state", ["on", "off"])
async def test_a_switch_shows_its_new_state_without_a_poll(
    hass, cloud, loaded_entry, entity_id, state
):
    await _call(hass, f"switch.turn_{state}", entity_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == state
    assert not set(cloud.requests) & {DEVICES, CATS, RECORDS}


async def test_a_calibration_shows_its_new_value_without_a_poll(
    hass, cloud, loaded_entry
):
    await _call(hass, "number.set_value", SAND, value=80)
    await hass.async_block_till_done()
    assert hass.states.get(SAND).state == "80"
    assert hass.states.get("sensor.neakasa_m1_sand_level").state == "80"
    assert cloud.requests == ["invoke"]


@pytest.mark.parametrize("entity_id", BUTTONS)
async def test_a_button_polls_once_after_its_command(
    hass, cloud, loaded_entry, entity_id
):
    await _call(hass, "button.press", entity_id)
    await hass.async_block_till_done()
    assert cloud.requests == ["invoke", *POLLED]
