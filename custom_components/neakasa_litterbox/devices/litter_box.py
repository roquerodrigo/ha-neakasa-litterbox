"""Device registry entry of a litter box."""

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo

from ..const import DOMAIN, MANUFACTURER

if TYPE_CHECKING:
    from ..models import NeakasaDeviceSnapshot


def litter_box_device_info(
    iot_id: str, snapshot: NeakasaDeviceSnapshot | None
) -> DeviceInfo:
    """Return the device of a litter box, bare when the cloud left the box out."""
    identifiers = {(DOMAIN, iot_id)}
    if snapshot is None:
        return DeviceInfo(identifiers=identifiers)

    return DeviceInfo(
        identifiers=identifiers,
        name=snapshot.device.product_name,
        manufacturer=MANUFACTURER,
        model=snapshot.device.product_name,
        sw_version=snapshot.device.firmware_version,
        hw_version=snapshot.device.hardware_version,
    )
