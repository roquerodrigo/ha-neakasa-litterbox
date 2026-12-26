"""Auto-clean switch for a Neakasa litter box."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.entity import EntityCategory

from ..entities import NeakasaDeviceEntity


class NeakasaAutoCleanSwitch(NeakasaDeviceEntity, SwitchEntity):
    """Toggle the scheduled automatic clean cycle."""

    _attr_translation_key = "auto_clean"
    _attr_icon = "mdi:broom"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_auto_clean"

    @property
    def is_on(self) -> bool | None:
        """Return ``True`` if auto-clean is enabled."""
        snap = self.snapshot
        return None if snap is None else snap.status.cleaning_enabled

    async def async_turn_on(self, **_kwargs: object) -> None:
        """Enable auto-clean."""
        await self._async_set(enabled=True)

    async def async_turn_off(self, **_kwargs: object) -> None:
        """Disable auto-clean."""
        await self._async_set(enabled=False)

    async def _async_set(self, *, enabled: bool) -> None:
        """Send the new state and show it."""
        client = self.coordinator.config_entry.runtime_data.client
        await self.async_change_status(
            client.async_set_auto_clean(self.device_name, enabled=enabled),
            {"cleaning_enabled": enabled},
        )
