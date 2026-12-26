"""Switch platform for neakasa_litterbox."""

from typing import TYPE_CHECKING

from homeassistant.const import Platform

from ..entities import NeakasaEntityAdder
from .auto_clean import NeakasaAutoCleanSwitch
from .auto_level import NeakasaAutoLevelSwitch
from .child_lock import NeakasaChildLockSwitch
from .silent_mode import NeakasaSilentModeSwitch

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
    """Set up the switches of each litter box, and of the ones to come."""
    NeakasaEntityAdder(
        entry,
        Platform.SWITCH,
        async_add_entities,
        device_entities=(
            NeakasaAutoCleanSwitch,
            NeakasaAutoLevelSwitch,
            NeakasaSilentModeSwitch,
            NeakasaChildLockSwitch,
        ),
    ).async_start()
