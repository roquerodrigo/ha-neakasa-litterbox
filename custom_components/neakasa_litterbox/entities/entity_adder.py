"""Creation of the entities of the litter boxes and cats a poll brings."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from ..const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.const import Platform
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import NeakasaConfigEntry
    from .cat_entity import NeakasaCatEntity
    from .device_entity import NeakasaDeviceEntity


class NeakasaEntityAdder:
    """
    Add the entities of a litter box or a cat when the cloud starts to list it.

    The entities of one that is left out of an answer stay, so its return adds
    nothing. When its device was removed in the meantime, the entities went with
    it: only the entity registry knows, so it is asked every time one returns.
    """

    def __init__(
        self,
        entry: NeakasaConfigEntry,
        platform: Platform,
        async_add_entities: AddConfigEntryEntitiesCallback,
        *,
        device_entities: tuple[type[NeakasaDeviceEntity], ...] = (),
        cat_entities: tuple[type[NeakasaCatEntity], ...] = (),
    ) -> None:
        """Take the entities one platform has for each litter box and cat."""
        self._entry = entry
        self._coordinator = entry.runtime_data.coordinator
        self._platform = platform
        self._async_add_entities = async_add_entities
        self._device_entities = device_entities
        self._cat_entities = cat_entities
        self._registry = er.async_get(self._coordinator.hass)
        self._listed_devices: frozenset[str] = frozenset()
        self._listed_cats: frozenset[tuple[str, int]] = frozenset()
        self._added_unique_ids: set[str] = set()

    @callback
    def async_start(self) -> None:
        """Add what is listed now, and from now on what each poll brings."""
        self._async_add()
        self._entry.async_on_unload(
            self._coordinator.async_add_listener(self._async_add)
        )

    @callback
    def _async_add(self) -> None:
        """Add what is missing for the litter boxes and cats that appeared."""
        snapshots = self._coordinator.data.devices
        devices = frozenset(snapshots)
        cats = frozenset(
            (iot_id, cat.id)
            for iot_id, snapshot in snapshots.items()
            for cat in snapshot.cats
        )
        entities: list[NeakasaDeviceEntity | NeakasaCatEntity] = [
            entity_class(self._coordinator, iot_id)
            for iot_id in sorted(devices - self._listed_devices)
            for entity_class in self._device_entities
        ]
        entities += [
            entity_class(self._coordinator, iot_id, cat_id)
            for iot_id, cat_id in sorted(cats - self._listed_cats)
            for entity_class in self._cat_entities
        ]
        self._listed_devices = devices
        self._listed_cats = cats
        missing = [entity for entity in entities if not self._exists(entity)]
        self._added_unique_ids.update(str(entity.unique_id) for entity in missing)
        if missing:
            self._async_add_entities(missing)

    def _exists(self, entity: NeakasaDeviceEntity | NeakasaCatEntity) -> bool:
        """Tell whether this platform added the entity and nobody removed it."""
        unique_id = str(entity.unique_id)
        return unique_id in self._added_unique_ids and (
            self._registry.async_get_entity_id(self._platform, DOMAIN, unique_id)
            is not None
        )
