"""Base entity of a litter box."""

import dataclasses
from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import ATTRIBUTION, DOMAIN, MANUFACTURER
from ..coordinators import NeakasaLitterBoxCoordinator
from ..models import NeakasaPayload

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ..models import NeakasaDeviceSnapshot


class NeakasaDeviceEntity(CoordinatorEntity[NeakasaLitterBoxCoordinator]):
    """Base entity of a litter box."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: NeakasaLitterBoxCoordinator, iot_id: str) -> None:
        """Bind the entity to a litter box."""
        super().__init__(coordinator)
        self._iot_id = iot_id

    @property
    def iot_id(self) -> str:
        """Return the id the cloud gave the litter box."""
        return self._iot_id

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

    def apply_optimistic_status(self, changes: Mapping[str, bool | int | str]) -> None:
        """Show what a command changed before the litter box confirms it."""
        snapshot = self.snapshot
        if snapshot is None:
            return
        # mypy cannot see that the keys are fields of the status.
        status = dataclasses.replace(snapshot.status, **changes)  # type: ignore[arg-type]
        self.coordinator.async_set_updated_data(
            NeakasaPayload(
                devices={
                    **self.coordinator.data.devices,
                    self._iot_id: dataclasses.replace(snapshot, status=status),
                }
            )
        )
