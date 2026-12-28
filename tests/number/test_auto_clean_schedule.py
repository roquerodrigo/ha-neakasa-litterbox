import pytest
from homeassistant.exceptions import ServiceValidationError

from ..cloud import IOT_ID, STATUS, properties
from ..conftest import settle

DELAY = "number.neakasa_m1_delay_after_the_cat_leaves"
INTERVAL = "number.neakasa_m1_interval_between_cleanings"
SMART = 1
CYCLE = 2


@pytest.fixture
def in_mode(cloud, loaded_entry, poll):
    async def _in_mode(mode: int, active: int = 1) -> None:
        cloud.properties[IOT_ID] = properties(
            cleanCfg={"cleanType": mode, "cleanParam": 3, "active": active}
        )
        await poll()
        cloud.requests.clear()
        cloud.payloads.clear()

    return _in_mode


async def _set(hass, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )
    await settle()


@pytest.mark.parametrize("active", [0, 1])
@pytest.mark.parametrize(
    ("mode", "entity_id", "value"),
    [
        (SMART, DELAY, 1),
        (SMART, DELAY, 60),
        (CYCLE, INTERVAL, 1),
        (CYCLE, INTERVAL, 24),
    ],
)
async def test_the_whole_range_reaches_the_litter_box(
    hass, cloud, in_mode, mode, entity_id, value, active
):
    await in_mode(mode, active)

    await _set(hass, entity_id, value)

    assert cloud.requests == [STATUS, "set"]
    assert cloud.payloads[-1][1]["items"] == {
        "cleanCfg": {"cleanType": mode, "cleanParam": value, "active": active}
    }
    assert hass.states.get(entity_id).state == str(value)


@pytest.mark.parametrize(
    ("mode", "entity_id", "value"),
    [
        (SMART, DELAY, 0),
        (SMART, DELAY, 61),
        (CYCLE, INTERVAL, 0),
        (CYCLE, INTERVAL, 25),
    ],
)
async def test_a_value_out_of_range_is_refused_before_it_is_sent(
    hass, cloud, in_mode, mode, entity_id, value
):
    await in_mode(mode)

    with pytest.raises(ServiceValidationError):
        await _set(hass, entity_id, value)

    assert not cloud.requests


@pytest.mark.parametrize(
    ("mode", "available", "unavailable"),
    [(SMART, DELAY, INTERVAL), (CYCLE, INTERVAL, DELAY)],
)
async def test_only_the_setting_of_the_mode_is_available(
    hass, cloud, in_mode, mode, available, unavailable
):
    await in_mode(mode)

    assert hass.states.get(available).state == "3"
    assert hass.states.get(unavailable).state == "unavailable"

    await _set(hass, unavailable, 10)

    assert not cloud.requests
