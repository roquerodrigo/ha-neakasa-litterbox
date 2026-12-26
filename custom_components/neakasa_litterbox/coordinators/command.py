"""Send a command to the cloud on behalf of an entity or an action."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError

from ..api import (
    NeakasaApiClientCommunicationError,
    NeakasaApiClientError,
    NeakasaApiClientSessionRejectedError,
)
from ..const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from .litter_box_coordinator import NeakasaLitterBoxCoordinator


async def async_run_command(
    coordinator: NeakasaLitterBoxCoordinator,
    command: Awaitable[None],
    *,
    polls: bool = True,
) -> None:
    """
    Await a command and poll, translating a failure of the client.

    ``polls`` is for a command whose effect is already known: for a moment the cloud
    still answers with the previous value, and a poll would bring it back.

    After a failure it only polls, in the background, when that can help: the command
    may have arrived, or a new session is needed. A cloud that refused the command is
    not asked anything else.
    """
    try:
        await command
    except BaseException as exception:
        if not isinstance(exception, NeakasaApiClientError) or isinstance(
            exception,
            (NeakasaApiClientCommunicationError, NeakasaApiClientSessionRejectedError),
        ):
            coordinator.config_entry.async_create_background_task(
                coordinator.hass,
                coordinator.async_request_refresh(),
                name=f"{DOMAIN} refresh after a failed command",
            )
        if not isinstance(exception, NeakasaApiClientError):
            raise
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception
    if polls:
        await coordinator.async_request_refresh()
