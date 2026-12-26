"""Coordinator that polls the litter boxes of an account."""

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)
from homeassistant.util import dt as dt_util

from ..api import (
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientDeviceBusyError,
    NeakasaApiClientError,
    NeakasaApiClientSessionRejectedError,
    NeakasaApiClientSignInFailedError,
)
from ..const import DOMAIN, LOGGER
from ..devices import NeakasaStaleCatRemover
from ..models import NeakasaPayload
from ..statistics import build_snapshot

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import timedelta

    from homeassistant.core import HomeAssistant
    from neakasa_litterbox_sdk import Device

    from ..api import NeakasaApiClient
    from ..models import NeakasaConfigEntry, NeakasaDeviceSnapshot, StatusValue

_TRANSIENT_RETRY_ATTEMPTS = 3
_TRANSIENT_RETRY_BASE_DELAY = 2.0


class NeakasaLitterBoxCoordinator(DataUpdateCoordinator["NeakasaPayload"]):
    """
    Poll the litter boxes, their cats and their activity history.

    The cloud can lock an account that signs in too often, so a poll signs in at most
    once, and after a sign-in that did not help only the scheduled polls try again.
    """

    config_entry: NeakasaConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: NeakasaConfigEntry,
        client: NeakasaApiClient,
        scan_interval: timedelta,
        statistics_lookback: timedelta,
    ) -> None:
        """Initialize the coordinator with the options of the entry."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=scan_interval,
            always_update=False,
        )
        self._client = client
        self._statistics_lookback = statistics_lookback
        # Shorter than the interval, which Home Assistant rounds down.
        self._sign_in_pause = scan_interval.total_seconds() / 2
        self._failures_in_a_row = 0
        self._paused_until = 0.0
        self._last_failure: NeakasaApiClientError | None = None
        self._stale_cat_remover = NeakasaStaleCatRemover(hass, config_entry)
        # What each litter box reported since the last poll began.
        self._newer_status: dict[str, dict[str, StatusValue]] = {}

    @callback
    def async_update_status(
        self, device_name: str, changes: Mapping[str, StatusValue]
    ) -> None:
        """
        Show what a litter box reported, or was told, without waiting for a poll.

        ``async_set_updated_data`` would do it too, but it starts the interval again:
        a box that reports often would put off the next poll forever, and the cats and
        their visits only come from there. It would also mark the last poll as good,
        which a push says nothing about.
        """
        for iot_id, snapshot in self.data.devices.items():
            if snapshot.device.device_name != device_name:
                continue
            self._newer_status.setdefault(device_name, {}).update(changes)
            self.data = replace(
                self.data,
                devices={
                    **self.data.devices,
                    iot_id: _with_status(snapshot, changes),
                },
            )
            self.async_update_listeners()
            return

    async def _async_update_data(self) -> NeakasaPayload:
        """Fetch everything, tolerating a single failure."""
        now = self.hass.loop.time()
        if self._last_failure is not None and now < self._paused_until:
            return self._last_known_or_raise(self._last_failure)
        self._newer_status = {}
        sign_in_attempts = self._client.sign_in_attempts
        try:
            payload = await self._async_fetch_signing_in_once(sign_in_attempts)
        except NeakasaApiClientError as exception:
            if self._client.sign_in_attempts != sign_in_attempts:
                self._paused_until = now + self._sign_in_pause
            self._last_failure = exception
            self._failures_in_a_row += 1
            return self._last_known_or_raise(exception)
        self._failures_in_a_row = 0
        self._last_failure = None
        return payload

    async def _async_fetch_signing_in_once(
        self, sign_in_attempts: int
    ) -> NeakasaPayload:
        """
        Fetch the litter boxes, retrying what a retry can fix.

        A rejected session is replaced and the fetch repeated, once, and only when the
        SDK did not just replace it on its own. A session that a failed sign-in left
        unusable is replaced first. A network failure is tried again a few times, but
        not after a sign-in, since the SDK could need another one.
        """
        # The setup of the entry has just signed in, when there was no stored session.
        may_sign_in = self.data_or_none is not None or sign_in_attempts == 0
        was_rejected = False
        network_failures = 0
        if not self._client.has_session:
            await self._client.async_sign_in_again()
        while True:
            try:
                return await self._async_fetch()
            except NeakasaApiClientSessionRejectedError as exception:
                if was_rejected:
                    raise
                was_rejected = True
                LOGGER.debug("The cloud rejected the session: %s", exception)
                if may_sign_in and self._client.sign_in_attempts == sign_in_attempts:
                    await self._client.async_sign_in_again()
            except NeakasaApiClientCommunicationError as exception:
                network_failures += 1
                if (
                    network_failures == _TRANSIENT_RETRY_ATTEMPTS
                    or self._client.sign_in_attempts != sign_in_attempts
                ):
                    raise
                delay = _TRANSIENT_RETRY_BASE_DELAY * 2 ** (network_failures - 1)
                LOGGER.debug("Trying again in %.0f s: %s", delay, exception)
                await asyncio.sleep(delay)

    async def _async_fetch(self) -> NeakasaPayload:
        """
        Fetch the litter boxes, one after the other.

        Two requests to the gateway that failed at the same time would make the SDK
        sign in twice.
        """
        try:
            snapshots = {
                device.iot_id: await self._async_fetch_device(device)
                for device in await self._client.async_list_devices()
            }
        except NeakasaApiClientDeviceBusyError as exception:
            last_known: NeakasaPayload | None = self.data
            if last_known is None:
                raise
            LOGGER.debug("Serving the last known data during a cycle: %s", exception)
            return last_known
        payload = NeakasaPayload(
            devices={
                iot_id: _with_status(
                    snapshot, self._newer_status.get(snapshot.device.device_name, {})
                )
                for iot_id, snapshot in snapshots.items()
            }
        )
        self._stale_cat_remover.async_remove_missing(payload)
        return payload

    async def _async_fetch_device(self, device: Device) -> NeakasaDeviceSnapshot:
        """
        Fetch the status, the cats and the activity history of a litter box.

        A failure waits for the other requests: one still in flight while the session
        is replaced would be rejected too, and could sign in again.
        """
        end_time = int(dt_util.utcnow().timestamp())
        start_time = end_time - int(self._statistics_lookback.total_seconds())
        status, cats, records = await asyncio.gather(
            self._client.async_get_status(device.device_name),
            self._client.async_list_cats(device.device_name),
            self._client.async_get_toilet_records(
                device.device_name, start_time, end_time
            ),
            return_exceptions=True,
        )
        if (
            isinstance(status, BaseException)
            or isinstance(cats, BaseException)
            or isinstance(records, BaseException)
        ):
            raise _worst_failure(
                [
                    result
                    for result in (status, cats, records)
                    if isinstance(result, BaseException)
                ]
            )
        return build_snapshot(device, status, cats, records)

    def _last_known_or_raise(self, exception: NeakasaApiClientError) -> NeakasaPayload:
        """
        Serve the last known data after a single failure.

        It is usually a blip, and raising at once would make every entity unavailable
        until the next poll. Before the first good poll there is nothing to serve, and
        refused credentials need the user at once.
        """
        if isinstance(exception, NeakasaApiClientAuthenticationError):
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="invalid_auth",
            ) from exception
        last_known: NeakasaPayload | None = self.data
        if last_known is not None and self._failures_in_a_row == 1:
            LOGGER.debug("Serving the last known data: %s", exception)
            return last_known
        # An unreachable cloud is logged as information, anything else as an error.
        failure = (
            UpdateFailedUnreachable
            if isinstance(exception, NeakasaApiClientCommunicationError)
            else UpdateFailed
        )
        raise failure(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception


def _with_status(
    snapshot: NeakasaDeviceSnapshot, changes: Mapping[str, StatusValue]
) -> NeakasaDeviceSnapshot:
    """Return a snapshot with fields of its status changed."""
    # mypy cannot see that the keys are fields of the status.
    return replace(snapshot, status=replace(snapshot.status, **changes))  # type: ignore[arg-type]


def _worst_failure(failures: list[BaseException]) -> BaseException:
    """
    Return the failure of simultaneous requests that says the most.

    A sign-in that already failed comes before a rejected session, which would lead
    to another one, and both before anything else.
    """
    for kind in (
        NeakasaApiClientAuthenticationError,
        NeakasaApiClientSignInFailedError,
        NeakasaApiClientSessionRejectedError,
    ):
        for failure in failures:
            if isinstance(failure, kind):
                return failure
    return failures[0]
