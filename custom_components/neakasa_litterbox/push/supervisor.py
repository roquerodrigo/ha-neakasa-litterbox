"""Supervisor of the stream that brings what the litter boxes change."""

import asyncio
from dataclasses import fields
from typing import TYPE_CHECKING

from homeassistant.core import callback
from neakasa_litterbox_sdk import DeviceStatus

from ..const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from neakasa_litterbox_sdk import StatusStream, StatusUpdate

    from ..api import NeakasaApiClient
    from ..coordinators import NeakasaLitterBoxCoordinator
    from ..models import NeakasaConfigEntry

_STATUS_FIELDS = frozenset(field.name for field in fields(DeviceStatus))

_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 120.0
# A connection that lasted this long was good, and the next one follows its loss at
# once. One the broker refuses or drops right away makes the pauses grow.
_STABLE_UPTIME_SECONDS = 10.0
# What a shorter outage hid waits for the next scheduled poll. A connection that
# drops all the time would otherwise poll the cloud all the time.
_LONG_OUTAGE_SECONDS = 30.0


class NeakasaPushSupervisor:
    """
    Keep one push stream open, and nobody else reconnects it.

    The SDK can reconnect by itself, but with the session it had when the stream was
    built, which may be long gone. It is told not to, so each connection starts from
    a new stream with the current session.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: NeakasaConfigEntry,
        client: NeakasaApiClient,
        coordinator: NeakasaLitterBoxCoordinator,
    ) -> None:
        """Take the client to connect with and the coordinator to report to."""
        self._hass = hass
        self._config_entry = config_entry
        self._client = client
        self._coordinator = coordinator
        self._disconnected_at = 0.0
        self._connected_at: float | None = None
        self._is_reported_lost = False

    @callback
    def async_start(self) -> None:
        """
        Open the stream in the background.

        It takes over a second and nothing in the setup needs it. Unloading the entry
        cancels the task and waits for the stream to close.
        """
        self._config_entry.async_create_background_task(
            self._hass,
            self._async_supervise(),
            name=f"{DOMAIN} push supervisor",
        )

    async def _async_supervise(self) -> None:
        """Open the stream again, waiting longer each time, whatever ended it."""
        backoff = _INITIAL_BACKOFF_SECONDS
        self._disconnected_at = self._hass.loop.time()
        while True:
            self._connected_at = None
            try:
                await self._async_stream()
                reason = "the stream ended"
            # Anything that got out of here would end the stream for good.
            except Exception as exception:  # noqa: BLE001
                reason = str(exception) or type(exception).__name__
                LOGGER.debug("Push stream failed", exc_info=True)
            if self._was_stable():
                backoff = _INITIAL_BACKOFF_SECONDS
            if not self._is_reported_lost:
                self._is_reported_lost = True
                LOGGER.warning(
                    "Push stream lost, relying on polling until it is back: %s", reason
                )
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, _MAX_BACKOFF_SECONDS)

    def _was_stable(self) -> bool:
        """Note when a connection ended and tell whether it had lasted."""
        if self._connected_at is None:
            return False
        self._disconnected_at = self._hass.loop.time()
        return self._disconnected_at - self._connected_at >= _STABLE_UPTIME_SECONDS

    async def _async_stream(self) -> None:
        """Hold one stream until it ends or fails."""
        stream = self._client.watch_status()
        stream.on_change(self._handle_change)
        await self._async_open(stream)
        try:
            self._connected_at = self._hass.loop.time()
            outage = self._connected_at - self._disconnected_at
            if self._is_reported_lost:
                self._is_reported_lost = False
                LOGGER.info("Push stream back after %.0f s", outage)
            if outage >= _LONG_OUTAGE_SECONDS:
                self._config_entry.async_create_background_task(
                    self._hass,
                    self._coordinator.async_request_refresh(),
                    name=f"{DOMAIN} refresh after a push outage",
                )
            await stream.run_forever()
        finally:
            await stream.stop()

    async def _async_open(self, stream: StatusStream) -> None:
        """
        Open a stream, and close it if the entry unloads meanwhile.

        A connection to the broker cannot be interrupted: it opens in a thread, and
        the SDK forgets the ones it did not wait for, which then stay open for good.
        So it goes on without the entry until there is something to close.
        """
        opening = self._hass.async_create_background_task(
            stream.start(), name=f"{DOMAIN} push connection"
        )
        try:
            await asyncio.shield(opening)
        except asyncio.CancelledError:
            self._hass.async_create_background_task(
                _async_close_once_open(stream, opening),
                name=f"{DOMAIN} end of a push connection",
            )
            raise

    @callback
    def _handle_change(self, update: StatusUpdate) -> None:
        """Hand what changed to the coordinator, without the fields nobody knows."""
        changes = {
            key: value
            for key, value in update.changes.items()
            if key in _STATUS_FIELDS and isinstance(value, (bool, int, str))
        }
        if changes:
            self._coordinator.async_update_status(update.device_name, changes)


async def _async_close_once_open(
    stream: StatusStream, opening: asyncio.Task[None]
) -> None:
    """Wait for a connection nobody wants any more and close it."""
    await asyncio.wait({opening})
    await stream.stop()
