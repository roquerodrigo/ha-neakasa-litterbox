from custom_components.neakasa_litterbox.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_diagnostics_show_the_region_and_the_firmware(hass, loaded_entry):
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics["entry"]["data"] == {
        "username": "**REDACTED**",
        "password": "**REDACTED**",
        "region": "us",
    }
    [litter_box] = diagnostics["devices"]
    assert litter_box["firmware_version"] == "1.2.3"
