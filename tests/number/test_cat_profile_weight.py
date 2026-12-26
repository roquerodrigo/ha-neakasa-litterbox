import pytest
from homeassistant.const import STATE_UNKNOWN, UnitOfMass
from homeassistant.helpers import entity_registry as er

from ..cloud import CAT_ID, DEVICE_NAME, cat

WEIGHT = "number.neakasa_m1_whiskers_weight"


async def _set_value(hass, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": WEIGHT, "value": value}, blocking=True
    )


def _saved(cloud) -> tuple[int, float, str]:
    [payload] = [payload for name, payload in cloud.payloads if name == "update cat"]
    return payload["id"], payload["weight"], payload["unit"]


@pytest.mark.parametrize(
    ("profile_unit", "unit"),
    [("lb", UnitOfMass.POUNDS), ("", UnitOfMass.KILOGRAMS)],
)
async def test_the_unit_follows_the_profile(
    hass, cloud, config_entry, profile_unit, unit
):
    cloud.cats[DEVICE_NAME] = [cat(unit=profile_unit)]
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(WEIGHT).attributes["unit_of_measurement"] == unit


async def test_a_profile_without_a_weight_is_unknown(hass, cloud, poll):
    cloud.cats[DEVICE_NAME] = [cat(weight=0)]
    await poll()
    assert hass.states.get(WEIGHT).state == STATE_UNKNOWN


async def test_a_new_weight_is_saved_to_the_profile(hass, cloud, loaded_entry):
    await _set_value(hass, 4.5)
    assert _saved(cloud) == (CAT_ID, 4.5, "kg")


async def test_a_weight_typed_in_another_unit_is_converted(hass, cloud, loaded_entry):
    er.async_get(hass).async_update_entity_options(
        WEIGHT, "number", {"unit_of_measurement": UnitOfMass.POUNDS}
    )
    await hass.async_block_till_done()
    await _set_value(hass, 10)
    assert _saved(cloud) == (CAT_ID, 4.54, "kg")
