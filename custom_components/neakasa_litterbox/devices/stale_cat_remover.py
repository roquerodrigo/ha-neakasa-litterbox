"""Removal of the devices of the cats the cloud stopped listing."""

from typing import TYPE_CHECKING

from homeassistant.helpers import device_registry as dr

from ..const import DOMAIN, LOGGER, STALE_CAT_POLLS
from .identifiers import cat_identifier

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import NeakasaConfigEntry, NeakasaPayload


class NeakasaStaleCatRemover:
    """
    Remove the device of a cat once its litter box has not listed it for a while.

    A cat deleted in the mobile app leaves the list, but the cloud can also answer
    with an empty or partial one, and removing the device takes the entities away from
    the dashboards and the automations. So a cat has to be missing from the answers
    to more than ``STALE_CAT_POLLS`` polls in a row. A poll that failed does not
    count, and a restart starts again.

    A litter box that is not reported keeps its cats, until the user deletes it.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: NeakasaConfigEntry,
    ) -> None:
        """Take the entry whose devices are watched."""
        self._hass = hass
        self._config_entry = config_entry
        self._missing_polls: dict[str, int] = {}

    def async_remove_missing(self, payload: NeakasaPayload) -> None:
        """Take in an answer and remove the cats missing for too long."""
        registry = dr.async_get(self._hass)
        for iot_id, snapshot in payload.devices.items():
            litter_box = registry.async_get_device_by_identifier(
                (DOMAIN, iot_id), self._config_entry.entry_id
            )
            if litter_box is None:
                continue
            listed = {(DOMAIN, cat_identifier(iot_id, cat.id)) for cat in snapshot.cats}
            for device in dr.async_entries_for_parent_device(registry, litter_box.id):
                if device.identifiers & listed:
                    self._missing_polls.pop(device.id, None)
                    continue
                missing = self._missing_polls.get(device.id, 0) + 1
                self._missing_polls[device.id] = missing
                if missing > STALE_CAT_POLLS:
                    LOGGER.info("Removing the device of a cat that is no longer listed")
                    registry.async_remove_device(device.id)
                    del self._missing_polls[device.id]
