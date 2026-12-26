"""Models of the litter boxes and their cats."""

from .cat_stats import NeakasaCatStats
from .device_info import NeakasaDeviceInfo
from .device_snapshot import NeakasaDeviceSnapshot
from .payload import NeakasaPayload
from .status_value import StatusValue

__all__ = [
    "NeakasaCatStats",
    "NeakasaDeviceInfo",
    "NeakasaDeviceSnapshot",
    "NeakasaPayload",
    "StatusValue",
]
