"""Credentials persisted on the config entry."""

from typing import TypedDict


class NeakasaConfigData(TypedDict):
    """Credentials persisted on the config entry."""

    username: str
    password: str
    region: str
