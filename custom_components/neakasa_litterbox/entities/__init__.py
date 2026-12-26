"""Base entities for neakasa_litterbox."""

from .cat_entity import NeakasaCatEntity
from .device_entity import NeakasaDeviceEntity
from .entity_adder import NeakasaEntityAdder

__all__ = ["NeakasaCatEntity", "NeakasaDeviceEntity", "NeakasaEntityAdder"]
