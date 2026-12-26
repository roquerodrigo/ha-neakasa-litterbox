"""Level-now button for a Neakasa litter box."""

from homeassistant.components.button import ButtonEntity

from ..coordinators import async_run_command
from ..entities import NeakasaDeviceEntity


class NeakasaLevelNowButton(NeakasaDeviceEntity, ButtonEntity):
    """Trigger a manual sand-levelling cycle."""

    _attr_translation_key = "level_now"
    _attr_icon = "mdi:layers"

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_level_now"

    async def async_press(self) -> None:
        """Start a sand-levelling cycle."""
        client = self.coordinator.config_entry.runtime_data.client
        await async_run_command(
            self.coordinator, client.async_start_level(self.device_name)
        )
