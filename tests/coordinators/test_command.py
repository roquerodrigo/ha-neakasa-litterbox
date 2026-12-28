import asyncio
from collections import Counter
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr

from custom_components.neakasa_litterbox.const import DOMAIN

from ..cloud import (
    CATS,
    DEVICE_BUSY,
    DEVICES,
    IOT_ID,
    IOT_TOKEN_REJECTED,
    LOGIN,
    OFFLINE,
    POLL,
    RECORDS,
    STATUS,
    WRONG_PASSWORD,
    properties,
)
from ..conftest import settle

POLLED = [DEVICES, STATUS, CATS, RECORDS]
SAND = "number.neakasa_m1_sand_calibration"
WEIGHT = "number.neakasa_m1_whiskers_weight"
CLEAN_NOW = "button.neakasa_m1_clean_now"
CHILD_LOCK = "switch.neakasa_m1_child_lock"
SWITCHES = [
    "switch.neakasa_m1_auto_clean",
    "switch.neakasa_m1_auto_level",
    CHILD_LOCK,
    "switch.neakasa_m1_silent_mode",
]
DELAY = "number.neakasa_m1_delay_after_the_cat_leaves"
MODE = "select.neakasa_m1_auto_clean_mode"
BUTTONS = [CLEAN_NOW, "button.neakasa_m1_level_now"]
COMMANDS = [
    *(
        (f"switch.turn_{state}", switch, {})
        for switch in SWITCHES
        for state in ("on", "off")
    ),
    *(("button.press", button, {}) for button in BUTTONS),
    ("number.set_value", SAND, {"value": 80}),
    ("number.set_value", DELAY, {"value": 10}),
    ("select.select_option", MODE, {"option": "cycle"}),
    ("number.set_value", WEIGHT, {"value": 5}),
]


async def _call(hass, action: str, entity_id: str, data: dict | None = None) -> None:
    await hass.services.async_call(
        *action.split("."), {"entity_id": entity_id, **(data or {})}, blocking=True
    )


@pytest.fixture
def refuse(cloud):
    def _refuse(failure: Exception | int) -> None:
        for name in ("set", "invoke", "update cat"):
            cloud.fail(name, failure)

    return _refuse


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: " ".join(command[:2]))
async def test_every_command_fails_with_a_translated_error(
    hass, loaded_entry, refuse, command
):
    refuse(OFFLINE)

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, *command)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "command_failed"
    assert "request timed out" in raised.value.translation_placeholders["error"]


async def test_the_action_fails_with_a_translated_error(hass, loaded_entry, refuse):
    refuse(OFFLINE)
    cat = dr.async_get(hass).async_get_child_device_by_identifier(
        (DOMAIN, f"{IOT_ID}-cat-42"), loaded_entry.entry_id
    )

    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            DOMAIN,
            "set_cat_weight",
            {"device_id": cat.id, "weight": 4.8, "unit": "kg"},
            blocking=True,
        )

    assert raised.value.translation_key == "command_failed"


@pytest.mark.parametrize("entity_id", SWITCHES)
@pytest.mark.parametrize("state", ["on", "off"])
async def test_a_switch_shows_its_new_state_without_a_poll(
    hass, cloud, loaded_entry, entity_id, state
):
    """The cloud still answers with the previous state for a moment."""
    await _call(hass, f"switch.turn_{state}", entity_id)
    await settle()

    assert hass.states.get(entity_id).state == state
    # Reading the schedule comes before writing it.
    assert cloud.counted() <= Counter([STATUS, "set"])


async def test_a_calibration_shows_its_new_value_without_a_poll(
    hass, cloud, loaded_entry
):
    await _call(hass, "number.set_value", SAND, {"value": 80})
    await settle()

    assert hass.states.get(SAND).state == "80"
    assert hass.states.get("sensor.neakasa_m1_sand_level").state == "80"
    assert cloud.requests == ["invoke"]


@pytest.mark.parametrize("entity_id", BUTTONS)
async def test_a_button_polls_once_after_its_command(
    hass, cloud, loaded_entry, entity_id
):
    await _call(hass, "button.press", entity_id)

    assert cloud.requests == ["invoke", *POLLED]


async def test_repeated_commands_share_a_poll(hass, cloud, loaded_entry, pass_time):
    for _ in range(5):
        await _call(hass, "button.press", CLEAN_NOW)

    assert cloud.counted() == POLL | {"invoke": 5}

    await pass_time(timedelta(seconds=11))

    assert cloud.counted() == POLL


async def test_a_command_whose_answer_was_lost_is_checked(
    hass, cloud, loaded_entry, refuse
):
    """It may have reached the litter box. The person does not wait for the poll."""
    refuse(OFFLINE)
    cloud.properties[IOT_ID] = properties(childLockOnOff=1)
    gate = cloud.hold(DEVICES)

    with pytest.raises(HomeAssistantError):
        await _call(hass, "switch.turn_on", CHILD_LOCK)

    gate.set()
    await settle()

    assert cloud.requests == ["set", *POLLED]
    assert hass.states.get(CHILD_LOCK).state == "on"


async def test_a_cancelled_command_is_checked(hass, cloud, loaded_entry):
    cloud.hold("set")
    call = asyncio.create_task(_call(hass, "switch.turn_on", CHILD_LOCK))
    await cloud.asked["set"].wait()
    call.cancel()

    await asyncio.gather(call, return_exceptions=True)

    assert call.cancelled()

    await settle()

    assert cloud.requests == ["set", *POLLED]


@pytest.mark.parametrize("failure", [DEVICE_BUSY, 500])
async def test_a_command_the_cloud_refused_asks_for_nothing_else(
    hass, cloud, loaded_entry, refuse, failure
):
    refuse(failure)

    with pytest.raises(HomeAssistantError):
        await _call(hass, "button.press", CLEAN_NOW)

    await settle()

    assert cloud.requests == ["invoke"]


async def test_a_weight_refused_for_the_session_works_the_next_time(
    hass, cloud, loaded_entry
):
    """Signing in on the mobile app ends the session."""
    cloud.end_session()

    with pytest.raises(HomeAssistantError):
        await _call(hass, "number.set_value", WEIGHT, {"value": 5})

    await settle()

    assert cloud.counted()[LOGIN] == 1

    await _call(hass, "number.set_value", WEIGHT, {"value": 5})

    assert cloud.counted()[LOGIN] == 0


async def test_failed_commands_never_add_sign_ins(
    hass, cloud, loaded_entry, refuse, pass_time
):
    """The poll after the first one signs in, and it does not help."""
    refuse(OFFLINE)
    cloud.fail(CATS, 1001)

    for _ in range(10):
        with pytest.raises(HomeAssistantError):
            await _call(hass, "button.press", CLEAN_NOW)

        await pass_time(timedelta(seconds=20))

    assert cloud.logins == 1


async def test_a_sign_in_refused_during_a_command_is_not_repeated_by_a_poll(
    hass, cloud, loaded_entry
):
    cloud.expire_ali_token()
    cloud.fail(LOGIN, WRONG_PASSWORD)

    with pytest.raises(HomeAssistantError):
        await _call(hass, "button.press", CLEAN_NOW)

    await settle()

    assert cloud.logins == 1
    assert DEVICES not in cloud.requests


async def test_a_command_renews_an_expired_token(hass, cloud, loaded_entry):
    cloud.fail("set", IOT_TOKEN_REJECTED, times=1)

    await _call(hass, "switch.turn_on", CHILD_LOCK)

    assert hass.states.get(CHILD_LOCK).state == "on"
    assert cloud.logins == 0


async def test_the_poll_after_a_failure_ends_with_the_entry(
    hass, cloud, loaded_entry, refuse
):
    refuse(OFFLINE)
    cloud.hold(DEVICES)

    with pytest.raises(HomeAssistantError):
        await _call(hass, "button.press", CLEAN_NOW)

    await cloud.asked[DEVICES].wait()

    await hass.config_entries.async_unload(loaded_entry.entry_id)

    assert not loaded_entry._background_tasks
