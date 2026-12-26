"""Auto-level switch for a Neakasa litter box."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.entity import EntityCategory

from ..entities import NeakasaDeviceEntity


class NeakasaAutoLevelSwitch(NeakasaDeviceEntity, SwitchEntity):
    """Toggle the automatic sand-levelling cycle."""

    _attr_translation_key = "auto_level"
    _attr_icon = "mdi:layers"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_auto_level"

    @property
    def is_on(self) -> bool | None:
        """Return ``True`` if auto-level is enabled."""
        snap = self.snapshot
        return None if snap is None else snap.status.auto_level

    async def async_turn_on(self, **_kwargs: object) -> None:
        """Enable auto-level."""
        await self._async_set(enabled=True)

    async def async_turn_off(self, **_kwargs: object) -> None:
        """Disable auto-level."""
        await self._async_set(enabled=False)

    async def _async_set(self, *, enabled: bool) -> None:
        """Send the new state and show it."""
        client = self.coordinator.config_entry.runtime_data.client
        await self.async_change_status(
            client.async_set_auto_level(self.device_name, enabled=enabled),
            {"auto_level": enabled},
        )
