"""Shape of the cloud session persisted between runs."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..models import JsonObject


class NeakasaStoredSession(TypedDict):
    """Cloud session saved for the account and region that created it."""

    username: str
    region: str
    login: JsonObject
