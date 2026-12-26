"""Units of weight, as the Neakasa cloud and Home Assistant write them."""

from typing import Literal

from homeassistant.const import UnitOfMass

type CatWeightUnit = Literal["kg", "lb"]

CAT_WEIGHT_UNITS: tuple[CatWeightUnit, ...] = ("kg", "lb")

_WEIGHT_UNIT_ALIASES = {
    "kg": UnitOfMass.KILOGRAMS,
    "lb": UnitOfMass.POUNDS,
    "lbs": UnitOfMass.POUNDS,
}


def normalize_weight_unit(unit: str | None) -> str | None:
    """Return the Home Assistant mass unit for a Neakasa unit string."""
    if not unit:
        return None
    return _WEIGHT_UNIT_ALIASES.get(unit.strip().casefold())


def cat_weight_unit(unit: str) -> CatWeightUnit:
    """Return the Neakasa unit for a Home Assistant mass unit."""
    return "lb" if unit == UnitOfMass.POUNDS else "kg"
