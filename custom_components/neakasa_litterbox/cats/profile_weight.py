"""The weight in the profile of a cat, which the box uses to tell cats apart."""

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.util import dt as dt_util

from ..coordinators import async_run_command

if TYPE_CHECKING:
    from ..models import NeakasaConfigEntry
    from .weight_unit import CatWeightUnit


async def async_save_cat_weight(
    entry: NeakasaConfigEntry,
    device_name: str,
    cat_id: int,
    weight: float,
    unit: CatWeightUnit,
) -> None:
    """Save a weight to the profile of a cat, then read the profile back."""
    utc_offset = dt_util.now().utcoffset() or timedelta()
    await async_run_command(
        entry.runtime_data.coordinator,
        entry.runtime_data.client.async_set_cat_weight(
            device_name,
            cat_id,
            weight,
            unit=unit,
            zone_seconds=int(utc_offset.total_seconds()),
        ),
    )
