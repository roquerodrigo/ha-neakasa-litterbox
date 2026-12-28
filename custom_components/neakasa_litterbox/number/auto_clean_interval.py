"""Auto-clean interval number entity for a Neakasa litter box."""

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.helpers.entity import EntityCategory
from neakasa_litterbox_sdk import CleaningMode

from ..entities import NeakasaDeviceEntity


class NeakasaAutoCleanIntervalNumber(NeakasaDeviceEntity, NumberEntity):
    """Hours between two cleanings, in the cycle mode."""

    _attr_translation_key = "auto_clean_interval"
    _attr_icon = "mdi:timer-refresh-outline"
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_native_min_value = 1
    _attr_native_max_value = 24
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_auto_clean_interval"

    @property
    def available(self) -> bool:
        """Return whether the box is in the mode that has this setting."""
        snap = self.snapshot

        return (
            super().available
            and snap is not None
            and snap.status.cleaning_mode is CleaningMode.CYCLE
        )

    @property
    def native_value(self) -> int | None:
        """Return the hours between two cleanings."""
        snap = self.snapshot

        return None if snap is None else snap.status.cleaning_interval

    async def async_set_native_value(self, value: float) -> None:
        """Send the new interval."""
        client = self.coordinator.config_entry.runtime_data.client
        interval = int(value)
        await self.async_change_status(
            client.async_set_cleaning_schedule(
                self.device_name, CleaningMode.CYCLE, interval
            ),
            {"cleaning_interval": interval},
        )
