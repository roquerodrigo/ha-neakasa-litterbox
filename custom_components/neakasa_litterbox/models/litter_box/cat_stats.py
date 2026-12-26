"""Totals of the visits of one cat."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NeakasaCatStats:
    """Totals of the visits one cat made within the lookback window."""

    last_visit_at: int | None
    last_visit_weight: float | None
    last_visit_weight_unit: str | None
    visits_today: int
    time_in_box_today_seconds: int
