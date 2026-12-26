"""DataUpdateCoordinator for neakasa_litterbox."""

import asyncio
from typing import TYPE_CHECKING

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from ..api import (
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientDeviceBusyError,
    NeakasaApiClientError,
)
from ..const import DOMAIN, LOGGER
from ..models import NeakasaPayload
from ..statistics import build_snapshot

if TYPE_CHECKING:
    from datetime import timedelta

    from homeassistant.core import HomeAssistant
    from neakasa_litterbox_sdk import Device

    from ..api import NeakasaApiClient
    from ..models import NeakasaConfigEntry, NeakasaDeviceSnapshot


_TRANSIENT_RETRY_ATTEMPTS = 3
_TRANSIENT_RETRY_BASE_DELAY = 2.0


class NeakasaLitterBoxCoordinator(DataUpdateCoordinator[NeakasaPayload]):
    """Polls Neakasa devices and aggregates per-device snapshots."""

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

    async def _async_update_data(self) -> NeakasaPayload:
        """
        Fetch devices, status, cats and records in parallel per device.

        Transient transport errors (DNS hiccups, TLS handshake retries
        against the cloud, gateway timeouts) get one or two short retries
        instead of immediately marking entities unavailable until the next
        10-min scan window. Any auth-shaped rejection buys one silent sign-in:
        the cloud drops the session whenever the account signs in
        elsewhere (the mobile app, another client), and it also answers
        server-side failures such as code 1001 ("SystemError") with
        codes the SDK cannot tell apart from auth errors. Only a refused
        sign-in proves the stored credentials wrong and starts a reauth;
        a rejection that outlives a successful sign-in is a cloud fault.
        """
        client = self._client
        transport_failures = 0
        signed_in_again = False
        while True:
            try:
                devices = await client.async_list_devices()
                snapshots = await asyncio.gather(
                    *(self._fetch_device_snapshot(device) for device in devices),
                )
            except NeakasaApiClientAuthenticationError as exc:
                if signed_in_again:
                    raise UpdateFailed(str(exc)) from exc
                signed_in_again = True
                LOGGER.debug("Cloud rejected the session (%s); signing in again", exc)
                await self._async_sign_in_again()
                continue
            except NeakasaApiClientDeviceBusyError as exc:
                # Device is mid-cycle; the cloud refuses the readback. Keep
                # the last snapshot available — MQTT pushes overlay the live
                # operating_state — instead of flapping entities to
                # unavailable. First-ever poll has nothing to fall back on.
                if self.data is not None:
                    LOGGER.debug(
                        "Device busy mid-cycle; keeping last snapshot (%s)", exc
                    )
                    return self.data
                raise UpdateFailed(str(exc)) from exc
            except NeakasaApiClientCommunicationError as exc:
                transport_failures += 1
                if transport_failures >= _TRANSIENT_RETRY_ATTEMPTS:
                    raise UpdateFailed(str(exc)) from exc
                delay = _TRANSIENT_RETRY_BASE_DELAY * (2 ** (transport_failures - 1))
                LOGGER.debug(
                    "Transient comms error on attempt %d/%d (%s); retry in %.1fs",
                    transport_failures,
                    _TRANSIENT_RETRY_ATTEMPTS,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
                continue
            except NeakasaApiClientError as exc:
                raise UpdateFailed(str(exc)) from exc
            return NeakasaPayload(
                devices={snap.device.iot_id: snap for snap in snapshots},
            )

    async def _async_sign_in_again(self) -> None:
        """Re-establish the cloud session with the credentials on the entry."""
        client = self._client
        try:
            await client.async_login()
        except NeakasaApiClientAuthenticationError as exc:
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except NeakasaApiClientError as exc:
            raise UpdateFailed(str(exc)) from exc

    async def _fetch_device_snapshot(
        self,
        device: Device,
    ) -> NeakasaDeviceSnapshot:
        """Fetch status + cats + records for a single device in parallel."""
        client = self._client
        end_time = int(dt_util.utcnow().timestamp())
        start_time = end_time - int(self._statistics_lookback.total_seconds())

        status, cats, records = await asyncio.gather(
            client.async_get_status(device.device_name),
            client.async_list_cats(device.device_name),
            client.async_get_toilet_records(device.device_name, start_time, end_time),
        )

        return build_snapshot(device, status, cats, records)
