"""Identity of a litter box."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NeakasaDeviceInfo:
    """Identity of a litter box."""

    iot_id: str
    device_name: str
    product_name: str
    firmware_version: str
    hardware_version: str
