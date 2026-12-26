"""Clean-now button for a Neakasa litter box."""

from homeassistant.components.button import ButtonEntity

from ..coordinators import async_run_command
from ..entities import NeakasaDeviceEntity


class NeakasaCleanNowButton(NeakasaDeviceEntity, ButtonEntity):
    """Trigger a manual clean cycle."""

    _attr_translation_key = "clean_now"
    _attr_icon = "mdi:broom"

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_clean_now"

    async def async_press(self) -> None:
        """Start a clean cycle."""
        client = self.coordinator.config_entry.runtime_data.client
        await async_run_command(
            self.coordinator, client.async_start_clean(self.device_name)
        )
