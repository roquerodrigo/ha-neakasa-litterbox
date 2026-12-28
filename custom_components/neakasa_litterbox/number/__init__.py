"""Number platform for neakasa_litterbox."""

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from ..entities import NeakasaEntityAdder
from .auto_clean_delay import NeakasaAutoCleanDelayNumber
from .auto_clean_interval import NeakasaAutoCleanIntervalNumber
from .calibrate_sand import NeakasaCalibrateSandNumber
from .cat_profile_weight import NeakasaCatProfileWeightNumber

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import NeakasaConfigEntry

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: NeakasaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the numbers of each litter box and cat, and of the ones to come."""
    NeakasaEntityAdder(
        entry,
        Platform.NUMBER,
        async_add_entities,
        device_entities=(
            NeakasaAutoCleanDelayNumber,
            NeakasaAutoCleanIntervalNumber,
            NeakasaCalibrateSandNumber,
        ),
        cat_entities=(NeakasaCatProfileWeightNumber,),
    ).async_start()
