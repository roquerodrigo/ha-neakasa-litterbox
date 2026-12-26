import pytest
from homeassistant.exceptions import ServiceValidationError

SAND = "number.neakasa_m1_sand_calibration"


async def _calibrate(hass, percent: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": SAND, "value": percent}, blocking=True
    )


@pytest.mark.parametrize("percent", [1, 50, 100])
async def test_the_whole_range_reaches_the_litter_box(
    hass, cloud, loaded_entry, percent
):
    await _calibrate(hass, percent)
    [payload] = [payload for name, payload in cloud.payloads if name == "invoke"]
    assert payload["args"] == {"percent": percent}


async def test_zero_is_refused_before_it_is_sent(hass, cloud, loaded_entry):
    with pytest.raises(ServiceValidationError):
        await _calibrate(hass, 0)
    assert not cloud.requests


async def test_every_percentage_can_be_chosen(hass, loaded_entry):
    """A slider counts its steps from the minimum: 1, 11, ..., 91 with steps of 10."""
    attributes = hass.states.get(SAND).attributes
    assert (attributes["min"], attributes["max"], attributes["step"]) == (1, 100, 1)
