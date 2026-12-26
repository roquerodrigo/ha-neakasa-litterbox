import json

from custom_components.neakasa_litterbox.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .cloud import CAT_NAME, DEVICE_NAME, DEVICES, IOT_ID, OFFLINE, PASSWORD, cat
from .conftest import USERNAME


async def test_diagnostics_hold_no_identifier(hass, cloud, loaded_entry):
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics["entry"]["data"]["region"] == "us"
    assert diagnostics["devices"] == [
        {
            "iot_id": "**REDACTED**",
            "device_name": "**REDACTED**",
            "product_name": "Neakasa M1",
            "firmware_version": "1.2.3",
            "hardware_version": "1.0",
        }
    ]
    dump = json.dumps(diagnostics)
    identifiers = [USERNAME, PASSWORD, IOT_ID, DEVICE_NAME, CAT_NAME, cat()["avatar"]]
    # The Wi-Fi the litter box reports, which no entity shows.
    identifiers += ["home", "192.0.2.10", "02:00:00:00:00:01"]
    assert not [identifier for identifier in identifiers if identifier in dump]


async def test_diagnostics_of_an_entry_that_failed_to_load(hass, cloud, config_entry):
    cloud.fail(DEVICES, OFFLINE)
    await hass.config_entries.async_setup(config_entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["entry"]["data"]["region"] == "us"
    assert diagnostics["devices"] == []


async def test_diagnostics_of_an_unloaded_entry(hass, loaded_entry):
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics["devices"] == []
