"""Latest measured weight for a cat from the most recent litter box visit."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfMass

from ..cats import normalize_weight_unit
from ..entities import NeakasaCatEntity


class NeakasaCatWeightSensor(NeakasaCatEntity, SensorEntity):
    """Weight measured by the device on this cat's most recent visit."""

    _attr_translation_key = "cat_weight"
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_cat_{self.cat_id}_weight"

    @property
    def native_unit_of_measurement(self) -> str:
        """Return the latest visit unit, falling back to the profile then kg."""
        stats = self.stats
        cat = self.cat
        return (
            (stats and normalize_weight_unit(stats.last_visit_weight_unit))
            or (cat and normalize_weight_unit(cat.unit))
            or UnitOfMass.KILOGRAMS
        )

    @property
    def native_value(self) -> float | None:
        """Return the weight from this cat's latest visit, or ``None``."""
        stats = self.stats
        return None if stats is None else stats.last_visit_weight
