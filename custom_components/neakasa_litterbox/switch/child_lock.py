"""Child-lock switch for a Neakasa litter box."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.entity import EntityCategory

from ..entities import NeakasaDeviceEntity


class NeakasaChildLockSwitch(NeakasaDeviceEntity, SwitchEntity):
    """Lock the on-device controls to prevent accidental input."""

    _attr_translation_key = "child_lock"
    _attr_icon = "mdi:lock"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_child_lock"

    @property
    def is_on(self) -> bool | None:
        """Return ``True`` if the child lock is engaged."""
        snap = self.snapshot
        return None if snap is None else snap.status.child_lock

    async def async_turn_on(self, **_kwargs: object) -> None:
        """Engage the child lock."""
        await self._async_set(enabled=True)

    async def async_turn_off(self, **_kwargs: object) -> None:
        """Release the child lock."""
        await self._async_set(enabled=False)

    async def _async_set(self, *, enabled: bool) -> None:
        """Send the new state and show it."""
        client = self.coordinator.config_entry.runtime_data.client
        await self.async_change_status(
            client.async_set_child_lock(self.device_name, enabled=enabled),
            {"child_lock": enabled},
        )
