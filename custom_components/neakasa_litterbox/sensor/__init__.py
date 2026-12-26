"""Sensor platform for neakasa_litterbox."""

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from ..entities import NeakasaEntityAdder
from .cat_last_visit import NeakasaCatLastVisitSensor
from .cat_time_in_box_today import NeakasaCatTimeInBoxTodaySensor
from .cat_visits_today import NeakasaCatVisitsTodaySensor
from .cat_weight import NeakasaCatWeightSensor
from .last_visit import NeakasaLastVisitSensor
from .operating_state import NeakasaOperatingStateSensor
from .sand_percent import NeakasaSandPercentSensor
from .visits_today import NeakasaVisitsTodaySensor

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import NeakasaConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: NeakasaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of each litter box and cat, and of the ones to come."""
    NeakasaEntityAdder(
        entry,
        Platform.SENSOR,
        async_add_entities,
        device_entities=(
            NeakasaSandPercentSensor,
            NeakasaOperatingStateSensor,
            NeakasaVisitsTodaySensor,
            NeakasaLastVisitSensor,
        ),
        cat_entities=(
            NeakasaCatWeightSensor,
            NeakasaCatLastVisitSensor,
            NeakasaCatVisitsTodaySensor,
            NeakasaCatTimeInBoxTodaySensor,
        ),
    ).async_start()
