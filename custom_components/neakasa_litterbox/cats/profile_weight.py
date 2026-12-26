"""The weight saved in a cat's profile, which the litter box uses to tell cats apart."""

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from ..api import NeakasaApiClientError
from ..const import DOMAIN

if TYPE_CHECKING:
    from neakasa_litterbox_sdk import Cat

    from ..models import NeakasaConfigEntry, NeakasaDeviceSnapshot
    from .weight_unit import CatWeightUnit


def _utc_offset_seconds() -> int:
    """Return the offset of Home Assistant's time zone from UTC, in seconds."""
    return int((dt_util.now().utcoffset() or timedelta()).total_seconds())


async def async_save_cat_weight(
    entry: NeakasaConfigEntry,
    snapshot: NeakasaDeviceSnapshot,
    cat: Cat,
    weight: float,
    unit: CatWeightUnit,
) -> None:
    """Save ``weight`` to the cat's profile, then read the profile back."""
    try:
        await entry.runtime_data.client.async_set_cat_weight(
            snapshot.device.device_name,
            cat.id,
            weight,
            unit=unit,
            zone_seconds=_utc_offset_seconds(),
        )
    except NeakasaApiClientError as exc:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="set_cat_weight_failed",
            translation_placeholders={"cat_name": cat.name, "error": str(exc)},
        ) from exc
    await entry.runtime_data.coordinator.async_request_refresh()
