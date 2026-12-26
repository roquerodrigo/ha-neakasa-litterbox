import probatio
import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service import async_get_all_descriptions

from custom_components.neakasa_litterbox.const import DOMAIN

from ..cloud import CAT_ID, DEVICE_NAME, IOT_ID


@pytest.fixture
def device_ids(hass, loaded_entry) -> dict[str, str]:
    registry = dr.async_get(hass)
    entry_id = loaded_entry.entry_id
    return {
        "cat": registry.async_get_child_device_by_identifier(
            (DOMAIN, f"{IOT_ID}-cat-{CAT_ID}"), entry_id
        ).id,
        "litter box": registry.async_get_device_by_identifier(
            (DOMAIN, IOT_ID), entry_id
        ).id,
    }


async def _call(hass, device_id: str, weight: float = 4.8, unit: str = "kg") -> None:
    await hass.services.async_call(
        DOMAIN,
        "set_cat_weight",
        {"device_id": device_id, "weight": weight, "unit": unit},
        blocking=True,
    )


@pytest.mark.parametrize(
    ("weight", "unit"), [(4.8, "kg"), (10.6, "lb"), (0.1, "kg"), (100, "lb")]
)
async def test_saves_the_weight_and_reads_the_profile_back(
    hass, local_day, cloud, device_ids, weight, unit
):
    await _call(hass, device_ids["cat"], weight, unit)
    [payload] = [payload for name, payload in cloud.payloads if name == "update cat"]
    # The offset of Lisbon in the summer.
    assert payload["zone"] == 3600
    assert (payload["device_name"], payload["id"]) == (DEVICE_NAME, CAT_ID)
    assert (payload["weight"], payload["unit"]) == (weight, unit)
    assert cloud.requests == ["update cat", "devices", "status", "cats", "records"]


async def test_refuses_a_litter_box(hass, cloud, device_ids):
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, device_ids["litter box"])
    assert raised.value.translation_key == "not_a_cat"
    assert raised.value.translation_placeholders == {"device_name": "Neakasa M1"}
    assert not cloud.requests


async def test_refuses_a_cat_the_cloud_no_longer_reports(hass, cloud, device_ids, poll):
    cloud.devices = []
    await poll()
    cloud.counted()
    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, device_ids["cat"])
    assert raised.value.translation_key == "not_a_cat"
    assert not cloud.requests


@pytest.mark.parametrize(
    ("weight", "unit"), [(0.09, "kg"), (100.1, "lb"), (-1.5, "kg"), (4.8, "g")]
)
async def test_refuses_an_impossible_weight(hass, cloud, device_ids, weight, unit):
    with pytest.raises(probatio.Invalid):
        await _call(hass, device_ids["cat"], weight, unit)
    assert not cloud.requests


async def test_the_action_outlives_the_entry(hass, loaded_entry, device_ids):
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await _call(hass, device_ids["cat"])


async def test_the_selector_the_action_and_the_entity_have_the_same_limits(
    hass, loaded_entry
):
    descriptions = await async_get_all_descriptions(hass)
    selector = descriptions[DOMAIN]["set_cat_weight"]["fields"]["weight"]["selector"]
    entity = hass.states.get("number.neakasa_m1_whiskers_weight")
    assert (selector["number"]["min"], selector["number"]["max"]) == (0.1, 100)
    assert (entity.attributes["min"], entity.attributes["max"]) == (0.1, 100)
