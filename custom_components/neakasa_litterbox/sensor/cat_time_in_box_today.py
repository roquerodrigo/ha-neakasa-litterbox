"""Daily visit-duration sensor for a cat on a Neakasa litter box."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime

from ..entities import NeakasaCatEntity


class NeakasaCatTimeInBoxTodaySensor(NeakasaCatEntity, SensorEntity):
    """Total recorded visit duration for this cat during the local day."""

    _attr_translation_key = "cat_time_in_box_today"
    _attr_icon = "mdi:timer-outline"
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 1
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_cat_{self.cat_id}_time_in_box_today"

    @property
    def native_value(self) -> int | None:
        """Return today's completed visit duration in seconds."""
        stats = self.stats
        return None if stats is None else stats.time_in_box_today_seconds
