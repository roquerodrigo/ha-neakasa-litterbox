"""Client of the Neakasa cloud, over the neakasa-litterbox-sdk."""

import asyncio
import contextlib
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING, Literal

from neakasa_litterbox_sdk import (
    ApiError,
    AuthenticationError,
    GatewayTimeoutError,
    NeakasaClient,
    NeakasaError,
    Region,
    SessionExpiredError,
    TransportError,
)

from .exceptions import (
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientDeviceBusyError,
    NeakasaApiClientError,
    NeakasaApiClientSessionRejectedError,
    NeakasaApiClientSignInFailedError,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator

    from neakasa_litterbox_sdk import (
        Cat,
        CleaningMode,
        Device,
        DeviceStatus,
        LoginResult,
        StatusStream,
        ToiletRecord,
    )

_REQUEST_TIMEOUT_SECONDS = 10.0

# The cloud does not read the status of a box in the middle of a cycle.
_DEVICE_BUSY_CODE = 29003

# The account also lists other Neakasa and Neabot products, such as robot
# vacuums, which the endpoints of the litter boxes refuse.
_LITTER_BOX_CATEGORY_KEY = "CatLitter"


class NeakasaApiClient:
    """
    Client of the Neakasa cloud.

    A session has two parts: the sign-in, which the requests about cats and visits
    use, and a token of the IoT gateway, which the others use. The SDK renews the
    token on its own when the gateway rejects it, and signs in again when that
    fails. Signing in drops the session of the mobile app, and the cloud can lock an
    account that does it too often. So the requests to the gateway take turns, for
    the second of two rejected ones to find the token already renewed, and after the
    credentials were refused the client sends nothing else: the same ones would be
    refused again.
    """

    def __init__(
        self,
        username: str,
        password: str,
        region: str,
        session_listener: Callable[[LoginResult | None], None] | None = None,
    ) -> None:
        """
        Build a client bound to ``region``.

        ``session_listener`` receives the session after every request, because the
        SDK can replace it in any of them.
        """
        try:
            sdk_region = Region[region.upper()]
        except KeyError as exception:
            msg = f"Unknown Neakasa region: {region}"
            raise NeakasaApiClientError(msg) from exception

        self._client = NeakasaClient(
            email=username,
            password=password,
            region=sdk_region,
            timeout=_REQUEST_TIMEOUT_SECONDS,
        )
        self._session_listener = session_listener
        self._session_lock = asyncio.Lock()
        self._sign_in_attempts = 0
        self._completed_session: LoginResult | None = None
        self._refusal: str | None = None

    @property
    def has_session(self) -> bool:
        """Whether there is a session to send requests with, valid or not."""
        session = self._client.login_result

        return session is not None and bool(session.iot_token)

    @property
    def sign_in_attempts(self) -> int:
        """
        A number that grows with every sign-in, by this client or by the SDK.

        It grows whether the sign-in worked or not.
        """
        return self._sign_in_attempts

    async def async_login(self, cached: LoginResult | None = None) -> None:
        """Resume the ``cached`` session, or sign in without one."""
        async with self._session_lock:
            self._raise_if_refused()
            if cached is None or not cached.iot_token:
                self._sign_in_attempts += 1

            try:
                with self._reporting_session():
                    await self._client.login(cached=cached)
            except AuthenticationError as exception:
                # The SDK keeps the session as soon as the credentials are accepted,
                # so with one the refusal is about the gateway.
                if self._client.login_result is None:
                    self._refusal = str(exception)
                    raise NeakasaApiClientAuthenticationError(
                        self._refusal
                    ) from exception

                raise NeakasaApiClientSignInFailedError(str(exception)) from exception
            except (NeakasaError, ValueError) as exception:
                raise _translated(exception) from exception

    async def async_sign_in_again(self) -> None:
        """
        Replace the session, or complete the one a failed sign-in left behind.

        The credentials were accepted for a session that only lacks the token of the
        gateway, so that is all it asks for, once.
        """
        session = self._client.login_result
        if self.has_session or session is self._completed_session:
            session = None

        self._completed_session = session
        await self.async_login(cached=session)

    @contextmanager
    def _reporting_session(self) -> Iterator[None]:
        """Report the session a request leaves behind, failed or not."""
        try:
            yield
        finally:
            if self._session_listener is not None:
                self._session_listener(self._client.login_result)

    @contextmanager
    def _requesting(self) -> Iterator[None]:
        """Translate the errors of a request and notice a sign-in of the SDK."""
        self._raise_if_refused()
        user_token = self._user_token
        try:
            with self._reporting_session():
                yield
        except (NeakasaError, ValueError) as exception:
            if not _failed_to_renew(exception):
                raise _translated(exception) from exception

            self._sign_in_attempts += 1
            if (
                isinstance(exception, AuthenticationError)
                and self._user_token == user_token
            ):
                self._refusal = str(exception)
                raise NeakasaApiClientAuthenticationError(self._refusal) from exception

            raise NeakasaApiClientSignInFailedError(str(exception)) from exception
        finally:
            if self._user_token != user_token:
                self._sign_in_attempts += 1

    def _raise_if_refused(self) -> None:
        """Refuse to go on with credentials the cloud refused."""
        if self._refusal is not None:
            raise NeakasaApiClientAuthenticationError(self._refusal)

    @asynccontextmanager
    async def _requesting_gateway(self) -> AsyncIterator[None]:
        """Send one request at a time, for the reasons in the docstring of the class."""
        async with self._session_lock:
            with self._requesting():
                yield

    @property
    def _user_token(self) -> str | None:
        """What changes with every sign-in, unlike the token of the gateway."""
        session = self._client.login_result

        return None if session is None else session.user_token

    async def async_close(self) -> None:
        """Close the connections."""
        with contextlib.suppress(NeakasaError):
            await self._client.close()

    async def async_list_devices(self) -> list[Device]:
        """Return every litter box bound to the authenticated account."""
        async with self._requesting_gateway():
            devices = await self._client.list_devices()

        return [
            device
            for device in devices
            if device.category_key == _LITTER_BOX_CATEGORY_KEY
        ]

    async def async_get_status(self, device_name: str) -> DeviceStatus:
        """Return the live status snapshot for a device."""
        async with self._requesting_gateway():
            return await self._client.get_status(device_name)

    async def async_list_cats(self, device_name: str) -> list[Cat]:
        """Return the cat profiles attached to a device."""
        with self._requesting():
            return await self._client.list_cats(device_name)

    async def async_set_cat_weight(
        self,
        device_name: str,
        cat_id: int,
        weight: float,
        *,
        unit: Literal["kg", "lb"],
        zone_seconds: int,
    ) -> None:
        """
        Save ``weight`` to a cat's profile, leaving its other fields intact.

        It takes its turn too, or it could find no session during a sign-in.
        """
        async with self._requesting_gateway():
            await self._client.set_cat_weight(
                device_name,
                cat_id,
                weight,
                unit=unit,
                zone_seconds=zone_seconds,
            )

    async def async_get_toilet_records(
        self,
        device_name: str,
        start_time: int,
        end_time: int,
    ) -> list[ToiletRecord]:
        """Return raw toilet records in the given epoch-seconds window."""
        with self._requesting():
            return await self._client.get_toilet_records(
                device_name, start_time, end_time
            )

    async def async_start_clean(self, device_name: str) -> None:
        """Trigger a manual clean cycle."""
        async with self._requesting_gateway():
            await self._client.start_clean(device_name)

    async def async_start_level(self, device_name: str) -> None:
        """Trigger a manual sand-level operation."""
        async with self._requesting_gateway():
            await self._client.start_level(device_name)

    async def async_calibrate_sand(self, device_name: str, percent: int) -> None:
        """Tell the box that its sand is at ``percent``, from 1 to 100."""
        async with self._requesting_gateway():
            await self._client.calibrate_sand(device_name, percent)

    async def async_set_auto_clean(self, device_name: str, *, enabled: bool) -> None:
        """Enable or disable automatic cleaning."""
        async with self._requesting_gateway():
            await self._client.set_auto_clean(device_name, enabled)

    async def async_set_cleaning_schedule(
        self, device_name: str, mode: CleaningMode, interval: int
    ) -> None:
        """Choose when the box cleans on its own, in the unit of the mode."""
        async with self._requesting_gateway():
            await self._client.set_cleaning_schedule(device_name, mode, interval)

    async def async_set_auto_level(self, device_name: str, *, enabled: bool) -> None:
        """Enable or disable automatic levelling."""
        async with self._requesting_gateway():
            await self._client.set_auto_level(device_name, enabled)

    async def async_set_silent_mode(self, device_name: str, *, enabled: bool) -> None:
        """Enable or disable silent mode."""
        async with self._requesting_gateway():
            await self._client.set_silent_mode(device_name, enabled)

    async def async_set_child_lock(self, device_name: str, *, enabled: bool) -> None:
        """Enable or disable the child lock."""
        async with self._requesting_gateway():
            await self._client.set_child_lock(device_name, enabled)

    def watch_status(self) -> StatusStream:
        """
        Return a new push stream of the current session.

        It does not reconnect by itself: ``run_forever`` raises on the first drop.
        """
        try:
            return self._client.watch_status(reconnect=None)
        except NeakasaError as exception:
            raise _translated(exception) from exception


def _failed_to_renew(exception: Exception) -> bool:
    """
    Tell whether the SDK failed while it renewed a rejected token.

    It renews inside the handler of the rejection, so Python links the two errors.
    An error that comes out of there means that the SDK also tried to sign in.
    """
    context = exception.__context__
    while context is not None:
        if isinstance(context, SessionExpiredError):
            return True

        context = context.__context__

    return False


def _translated(exception: NeakasaError | ValueError) -> NeakasaApiClientError:
    """Return the error of the integration for one of the SDK."""
    message = str(exception)
    if isinstance(exception, AuthenticationError):
        return NeakasaApiClientSessionRejectedError(message)

    if isinstance(exception, (TransportError, GatewayTimeoutError)):
        return NeakasaApiClientCommunicationError(message)

    if isinstance(exception, ApiError) and exception.code == _DEVICE_BUSY_CODE:
        return NeakasaApiClientDeviceBusyError(message)

    if isinstance(exception, ValueError):
        return NeakasaApiClientError(f"Failed to read the answer: {message}")

    return NeakasaApiClientError(message)
