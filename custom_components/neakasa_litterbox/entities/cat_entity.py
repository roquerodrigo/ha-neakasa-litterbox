"""Base entity of a cat."""

from typing import TYPE_CHECKING

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import ChildDeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import ATTRIBUTION, DOMAIN
from ..coordinators import NeakasaLitterBoxCoordinator
from ..devices import cat_identifier, litter_box_device_info

if TYPE_CHECKING:
    from neakasa_litterbox_sdk import Cat

    from ..models import NeakasaCatStats, NeakasaDeviceSnapshot


class NeakasaCatEntity(CoordinatorEntity[NeakasaLitterBoxCoordinator]):
    """Base entity of a cat, on the device nested under its litter box."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NeakasaLitterBoxCoordinator,
        iot_id: str,
        cat_id: int,
    ) -> None:
        """Bind the entity to a cat of a litter box."""
        super().__init__(coordinator)
        self._iot_id = iot_id
        self._cat_id = cat_id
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
    def cat_id(self) -> int:
        """Return the id the cloud gave the cat."""
        return self._cat_id

    @property
    def snapshot(self) -> NeakasaDeviceSnapshot | None:
        """Return the litter box, or ``None`` when the cloud left it out."""
        return self.coordinator.data.devices.get(self._iot_id)

    @property
    def cat(self) -> Cat | None:
        """Return the profile of the cat, or ``None`` when the cloud left it out."""
        snapshot = self.snapshot
        if snapshot is None:
            return None

        return next((cat for cat in snapshot.cats if cat.id == self._cat_id), None)

    @property
    def stats(self) -> NeakasaCatStats | None:
        """Return the totals of the visits of the cat."""
        snapshot = self.snapshot

        return None if snapshot is None else snapshot.cat_stats.get(self._cat_id)

    @property
    def available(self) -> bool:
        """Return whether the cloud answers and still lists the cat."""
        return super().available and self.cat is not None

    @property
    def device_info(self) -> ChildDeviceInfo:
        """
        Return this cat as a child device of its litter box.

        Platforms are forwarded concurrently and a child device needs its parent
        registered first, so the litter box is created here if none of its own
        entities got to it yet. It goes with its name, or Home Assistant would build the
        entity ids from the title of the entry, which is the email of the account.
        """
        cat = self.cat
        litter_box = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.coordinator.config_entry.entry_id,
            **litter_box_device_info(self._iot_id, self.snapshot).as_dict(),
        )

        return ChildDeviceInfo(
            identifiers={(DOMAIN, cat_identifier(self._iot_id, self._cat_id))},
            parent_device_id=litter_box.id,
            name=cat.name if cat is not None else str(self._cat_id),
        )
