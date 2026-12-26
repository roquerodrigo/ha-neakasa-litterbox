"""Diagnostics support for neakasa_litterbox."""

from dataclasses import asdict
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import NeakasaConfigEntry, NeakasaDiagnosticsPayload

TO_REDACT: frozenset[str] = frozenset({CONF_PASSWORD, CONF_USERNAME})


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: NeakasaConfigEntry,
) -> NeakasaDiagnosticsPayload:
    """Return diagnostics for a config entry."""
    return {
        "entry": {
            "title": entry.title,
            "version": entry.version,
            "domain": entry.domain,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "devices": [
            asdict(snapshot.device)
            for snapshot in entry.runtime_data.coordinator.data.devices.values()
        ],
    }
