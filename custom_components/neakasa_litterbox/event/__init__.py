"""Event platform for neakasa_litterbox."""

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from ..entities import NeakasaEntityAdder
from .activity import NeakasaActivityEvent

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
    """Set up the activity of each litter box, and of the ones to come."""
    NeakasaEntityAdder(
        entry,
        Platform.EVENT,
        async_add_entities,
        device_entities=(NeakasaActivityEvent,),
    ).async_start()
