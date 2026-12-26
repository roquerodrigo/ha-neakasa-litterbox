"""Binary sensor platform for neakasa_litterbox."""

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from ..entities import NeakasaEntityAdder
from .bucket_full import NeakasaBucketFullBinarySensor
from .needs_cleaning import NeakasaNeedsCleaningBinarySensor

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
    """Set up the binary sensors of each litter box, and of the ones to come."""
    NeakasaEntityAdder(
        entry,
        Platform.BINARY_SENSOR,
        async_add_entities,
        device_entities=(
            NeakasaNeedsCleaningBinarySensor,
            NeakasaBucketFullBinarySensor,
        ),
    ).async_start()
