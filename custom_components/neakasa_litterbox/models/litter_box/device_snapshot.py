"""Everything known about one litter box."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from neakasa_litterbox_sdk import Cat, DeviceStatus, ToiletRecord

    from .cat_stats import NeakasaCatStats
    from .device_info import NeakasaDeviceInfo


@dataclass(frozen=True, slots=True)
class NeakasaDeviceSnapshot:
    """Everything known about one litter box and its cats."""

    device: NeakasaDeviceInfo
    status: DeviceStatus
    cats: tuple[Cat, ...]
    visits_today: int
    last_visit_at: int | None
    last_clean_at: int | None = None
    cat_stats: Mapping[int, NeakasaCatStats] = field(default_factory=dict)
    activity_records: tuple[ToiletRecord, ...] = ()
