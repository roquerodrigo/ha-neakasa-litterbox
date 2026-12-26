"""Pause before the setup of an entry signs in again."""

from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.util.hass_dict import HassKey

from ..const import DEFAULT_SCAN_INTERVAL_SECONDS, DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_MAX_PAUSE_SECONDS = 3600

# How many setups in a row signed in and failed, by entry id. Each retry builds a new
# client, so nothing of the entry can hold the count.
_FAILED_SIGN_INS: HassKey[dict[str, int]] = HassKey(f"{DOMAIN}_failed_sign_ins")


@callback
def async_pause_after_sign_in(
    hass: HomeAssistant, entry_id: str, scan_interval: float
) -> float:
    """
    Return the seconds to wait after a setup that signed in and failed.

    Home Assistant starts retrying after five seconds, which would sign in a dozen
    times in the first hour. The pause starts at the polling interval, ten minutes at
    least, and doubles up to an hour.
    """
    failures = hass.data.setdefault(_FAILED_SIGN_INS, {})
    count = failures[entry_id] = failures.get(entry_id, 0) + 1
    shortest = max(scan_interval, DEFAULT_SCAN_INTERVAL_SECONDS)
    return max(shortest, min(shortest * 2 ** (count - 1), _MAX_PAUSE_SECONDS))


@callback
def async_forget_failed_sign_ins(hass: HomeAssistant, entry_id: str) -> None:
    """Start the count of an entry again."""
    hass.data.get(_FAILED_SIGN_INS, {}).pop(entry_id, None)
