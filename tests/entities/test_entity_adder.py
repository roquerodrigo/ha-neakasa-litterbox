from homeassistant.helpers import device_registry as dr

from ..cloud import DEVICE_NAME, cat, device


async def test_a_new_cat_gets_its_entities_without_a_reload(hass, cloud, poll):
    before = len(hass.states.async_all())
    cloud.cats[DEVICE_NAME] = [cat(), cat(43, "Luna")]
    await poll()
    assert len(hass.states.async_all()) == before + 6
    assert hass.states.get("number.neakasa_m1_luna_weight").state == "4.2"


async def test_a_litter_box_that_returns_is_not_added_twice(hass, cloud, poll, caplog):
    before = {state.entity_id for state in hass.states.async_all()}
    cloud.devices = []
    await poll()
    cloud.devices = [device()]
    await poll()
    assert {state.entity_id for state in hass.states.async_all()} == before
    assert hass.states.get("sensor.neakasa_m1_sand_level").state == "60"
    assert "does not generate unique IDs" not in caplog.text


async def test_a_litter_box_deleted_and_paired_again_comes_back(
    hass, cloud, loaded_entry, poll
):
    before = {state.entity_id for state in hass.states.async_all()}
    cloud.devices = []
    await poll()
    registry = dr.async_get(hass)
    for entry in dr.async_entries_for_config_entry(registry, loaded_entry.entry_id):
        registry.async_remove_device(entry.id)
    await hass.async_block_till_done()
    assert not hass.states.async_all()
    cloud.devices = [device()]
    await poll()
    assert {state.entity_id for state in hass.states.async_all()} == before
