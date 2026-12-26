"""Attributes of an activity event."""

from typing import NotRequired, TypedDict


class NeakasaActivityEventAttributes(TypedDict):
    """Attributes of an activity event; the cat fields only describe visits."""

    record_id: int
    started_at: str
    ended_at: str
    duration_seconds: int
    cat_id: NotRequired[int | None]
    cat_name: NotRequired[str | None]
    weight: NotRequired[float]
    weight_unit: NotRequired[str]
