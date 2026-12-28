"""Auto-clean mode select for a Neakasa litter box."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.entity import EntityCategory
from neakasa_litterbox_sdk import CleaningMode

from ..entities import NeakasaDeviceEntity

# The box keeps one interval, in the unit of the mode, so the one of the previous
# mode means something else in the new one.
_INITIAL_INTERVALS = {CleaningMode.SMART: 5, CleaningMode.CYCLE: 1}
_OPTIONS: list[str] = [mode.name.lower() for mode in _INITIAL_INTERVALS]


class NeakasaAutoCleanModeSelect(NeakasaDeviceEntity, SelectEntity):
    """Choose between cleaning after each visit and cleaning every few hours."""

    _attr_translation_key = "auto_clean_mode"
    _attr_icon = "mdi:calendar-clock"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = _OPTIONS

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_auto_clean_mode"

    @property
    def current_option(self) -> str | None:
        """Return the mode, or ``None`` for one that cannot be chosen."""
        snap = self.snapshot
        if snap is None or snap.status.cleaning_mode not in _INITIAL_INTERVALS:
            return None

        return snap.status.cleaning_mode.name.lower()

    async def async_select_option(self, option: str) -> None:
        """Change the mode, keeping the interval when it is already the chosen one."""
        if option == self.current_option:
            return

        mode = CleaningMode[option.upper()]
        interval = _INITIAL_INTERVALS[mode]
        client = self.coordinator.config_entry.runtime_data.client
        await self.async_change_status(
            client.async_set_cleaning_schedule(self.device_name, mode, interval),
            {"cleaning_mode": mode, "cleaning_interval": interval},
        )
