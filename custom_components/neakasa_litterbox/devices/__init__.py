"""Devices of the litter boxes and of their cats."""

from .identifiers import cat_identifier, live_identifiers
from .stale_cat_devices import async_remove_stale_cat_devices

__all__ = ["async_remove_stale_cat_devices", "cat_identifier", "live_identifiers"]
