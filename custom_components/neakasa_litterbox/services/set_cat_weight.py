"""Handler for the ``neakasa_litterbox.set_cat_weight`` action."""

from typing import TYPE_CHECKING, cast

import probatio
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service

from ..cats import CAT_WEIGHT_UNITS, async_save_cat_weight
from ..const import DOMAIN, MAX_CAT_WEIGHT, MIN_CAT_WEIGHT
from ..devices import cat_identifier

if TYPE_CHECKING:
    from homeassistant.helpers.device_registry import AnyDeviceEntry

    from ..cats import CatWeightUnit
    from ..models import NeakasaConfigEntry

SERVICE_SET_CAT_WEIGHT = "set_cat_weight"

ATTR_WEIGHT = "weight"
ATTR_UNIT = "unit"

SET_CAT_WEIGHT_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_DEVICE_ID): cv.string,
        probatio.Required(ATTR_WEIGHT): probatio.All(
            probatio.Coerce(float),
            probatio.Range(min=MIN_CAT_WEIGHT, max=MAX_CAT_WEIGHT),
        ),
        probatio.Required(ATTR_UNIT): probatio.In(CAT_WEIGHT_UNITS),
    }
)


def _find_cat(
    entry: NeakasaConfigEntry,
    device: AnyDeviceEntry,
) -> tuple[str, int]:
    """Return the name of the litter box and the id of the cat of a device."""
    identifiers = {
        identifier for domain, identifier in device.identifiers if domain == DOMAIN
    }
    for iot_id, snapshot in entry.runtime_data.coordinator.data.devices.items():
        for cat in snapshot.cats:
            if cat_identifier(iot_id, cat.id) in identifiers:
                return snapshot.device.device_name, cat.id
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="not_a_cat",
        translation_placeholders={
            "device_name": device.name_by_user or device.name or device.id
        },
    )


async def _async_set_cat_weight(call: ServiceCall) -> None:
    """Save a weight to the profile of the cat device the call names."""
    device, entry = service.async_get_device_and_config_entry(
        call.hass,
        DOMAIN,
        call.data[ATTR_DEVICE_ID],
    )
    entry = cast("NeakasaConfigEntry", entry)
    device_name, cat_id = _find_cat(entry, device)
    await async_save_cat_weight(
        entry,
        device_name,
        cat_id,
        call.data[ATTR_WEIGHT],
        cast("CatWeightUnit", call.data[ATTR_UNIT]),
    )


@callback
def async_register_set_cat_weight(hass: HomeAssistant) -> None:
    """Register the action, which outlives any single config entry."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CAT_WEIGHT,
        _async_set_cat_weight,
        schema=SET_CAT_WEIGHT_SCHEMA,
    )
