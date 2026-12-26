"""Diagnostics support for neakasa_litterbox."""

from dataclasses import asdict
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import JsonObject, NeakasaConfigEntry, NeakasaDiagnosticsPayload

TO_REDACT: frozenset[str] = frozenset(
    {CONF_PASSWORD, CONF_USERNAME, "device_name", "iot_id"}
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: NeakasaConfigEntry,
) -> NeakasaDiagnosticsPayload:
    """
    Return diagnostics without the entry title, which is the email.

    They are also asked for when the setup failed, and the runtime data only exists
    on a loaded entry.
    """
    devices: list[JsonObject] = []
    if entry.state is ConfigEntryState.LOADED:
        devices = [
            async_redact_data(asdict(snapshot.device), TO_REDACT)
            for snapshot in entry.runtime_data.coordinator.data.devices.values()
        ]
    return {
        "entry": {
            "version": entry.version,
            "domain": entry.domain,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "devices": devices,
    }
