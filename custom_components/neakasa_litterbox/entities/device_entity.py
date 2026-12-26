"""Base entity of a litter box."""

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import ATTRIBUTION, DOMAIN, MANUFACTURER
from ..coordinators import NeakasaLitterBoxCoordinator, async_run_command

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping

    from ..models import NeakasaDeviceSnapshot, StatusValue


class NeakasaDeviceEntity(CoordinatorEntity[NeakasaLitterBoxCoordinator]):
    """Base entity of a litter box."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: NeakasaLitterBoxCoordinator, iot_id: str) -> None:
        """Bind the entity to a litter box."""
        super().__init__(coordinator)
        self._iot_id = iot_id
        self._device_name = coordinator.data.devices[iot_id].device.device_name

    @property
    def iot_id(self) -> str:
        """Return the id the cloud gave the litter box."""
        return self._iot_id

    @property
    def device_name(self) -> str:
        """Return the name the requests to the cloud use for the litter box."""
        return self._device_name

    @property
    def snapshot(self) -> NeakasaDeviceSnapshot | None:
        """Return the litter box, or ``None`` when the cloud left it out."""
        return self.coordinator.data.devices.get(self._iot_id)

    @property
    def available(self) -> bool:
        """Return whether the cloud answers and still reports the litter box."""
        return super().available and self.snapshot is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device of the litter box."""
        identifiers = {(DOMAIN, self._iot_id)}
        snapshot = self.snapshot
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

    async def async_change_status(
        self, command: Awaitable[None], changes: Mapping[str, StatusValue]
    ) -> None:
        """Send a command and show what it changes, which the push stream confirms."""
        await async_run_command(self.coordinator, command, polls=False)
        self.coordinator.async_update_status(self.device_name, changes)
