"""Visits-today sensor for a specific cat on a Neakasa litter box."""

from homeassistant.components.sensor import SensorEntity, SensorStateClass

from ..entities import NeakasaCatEntity


class NeakasaCatVisitsTodaySensor(NeakasaCatEntity, SensorEntity):
    """Number of visits this cat made since the start of the local day."""

    _attr_translation_key = "cat_visits_today"
    _attr_icon = "mdi:paw"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def unique_id(self) -> str:
        """Return the stable unique id."""
        return f"{self.iot_id}_cat_{self.cat_id}_visits_today"

    @property
    def native_value(self) -> int | None:
        """Return the visit count for this cat since midnight."""
        stats = self.stats
        return None if stats is None else stats.visits_today
