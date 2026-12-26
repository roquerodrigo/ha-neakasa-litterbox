"""Runtime data stored on the config entry."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..api import NeakasaApiClient
    from ..coordinators import NeakasaLitterBoxCoordinator
    from ..storage import NeakasaActivityRecordTracker


@dataclass(frozen=True, slots=True)
class NeakasaData:
    """What a loaded entry of Neakasa Litterbox holds."""

    client: NeakasaApiClient
    coordinator: NeakasaLitterBoxCoordinator
    activity_record_tracker: NeakasaActivityRecordTracker


type NeakasaConfigEntry = ConfigEntry[NeakasaData]
