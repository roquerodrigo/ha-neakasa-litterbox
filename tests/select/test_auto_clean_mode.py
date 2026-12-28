import pytest
from homeassistant.exceptions import HomeAssistantError

from ..cloud import IOT_ID, OFFLINE, STATUS, properties
from ..conftest import settle

MODE = "select.neakasa_m1_auto_clean_mode"
DELAY = "number.neakasa_m1_delay_after_the_cat_leaves"
INTERVAL = "number.neakasa_m1_interval_between_cleanings"


async def _select(hass, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": MODE, "option": option}, blocking=True
    )
    await settle()


def _states(hass) -> tuple[str, str, str]:
    return tuple(hass.states.get(entity).state for entity in (MODE, DELAY, INTERVAL))


def _schedule(mode: int, interval: int, active: int = 1) -> dict:
    return {"cleanType": mode, "cleanParam": interval, "active": active}


@pytest.mark.parametrize(
    ("schedule", "option", "sent", "states"),
    [
        (_schedule(1, 60), "cycle", _schedule(2, 1), ("cycle", "unavailable", "1")),
        (_schedule(2, 24), "smart", _schedule(1, 5), ("smart", "5", "unavailable")),
        # Changing the mode never turns the automatic cleaning on.
        (
            _schedule(1, 60, active=0),
            "cycle",
            _schedule(2, 1, active=0),
            ("cycle", "unavailable", "1"),
        ),
        (_schedule(0, 0), "smart", _schedule(1, 5), ("smart", "5", "unavailable")),
    ],
)
async def test_a_new_mode_starts_at_its_initial_interval(
    hass, cloud, loaded_entry, poll, schedule, option, sent, states
):
    cloud.properties[IOT_ID] = properties(cleanCfg=schedule)
    await poll()
    cloud.requests.clear()
    cloud.payloads.clear()

    await _select(hass, option)

    assert cloud.requests == [STATUS, "set"]
    assert cloud.payloads[-1][1]["items"] == {"cleanCfg": sent}
    assert _states(hass) == states


async def test_choosing_the_current_mode_keeps_its_interval(hass, cloud, loaded_entry):
    await _select(hass, "smart")

    assert not cloud.requests
    assert _states(hass) == ("smart", "5", "unavailable")


async def test_a_change_made_in_the_app_shows_up(hass, cloud, loaded_entry):
    await cloud.push({"cleanCfg": _schedule(2, 12)})
    await settle()

    assert _states(hass) == ("cycle", "unavailable", "12")


@pytest.mark.parametrize("schedule", [_schedule(0, 0), _schedule(9, 5), {"active": 1}])
async def test_a_mode_nobody_can_choose_is_unknown(
    hass, cloud, loaded_entry, poll, schedule
):
    cloud.properties[IOT_ID] = properties(cleanCfg=schedule)

    await poll()

    assert _states(hass) == ("unknown", "unavailable", "unavailable")


async def test_a_refused_mode_keeps_the_previous_one(hass, cloud, loaded_entry):
    cloud.fail("set", OFFLINE)

    with pytest.raises(HomeAssistantError):
        await _select(hass, "cycle")

    assert _states(hass) == ("smart", "5", "unavailable")
