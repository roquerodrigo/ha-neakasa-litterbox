"""Payload of the diagnostics dump."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..json_types import JsonObject
    from .diagnostics_entry import NeakasaDiagnosticsEntry


class NeakasaDiagnosticsPayload(TypedDict):
    """Payload of the diagnostics dump."""

    entry: NeakasaDiagnosticsEntry
    devices: list[JsonObject]
