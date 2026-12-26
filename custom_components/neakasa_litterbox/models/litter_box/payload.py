"""The litter boxes of an account."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .device_snapshot import NeakasaDeviceSnapshot


@dataclass(frozen=True, slots=True)
class NeakasaPayload:
    """The litter boxes of an account, by ``iot_id``."""

    devices: Mapping[str, NeakasaDeviceSnapshot]
