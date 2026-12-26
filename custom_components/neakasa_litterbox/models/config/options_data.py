"""Options persisted on the config entry."""

from typing import TypedDict


class NeakasaOptionsData(TypedDict, total=False):
    """Options persisted on the config entry."""

    scan_interval: int
    statistics_lookback_days: int
