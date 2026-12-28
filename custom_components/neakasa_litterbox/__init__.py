"""Neakasa Litterbox integration for Home Assistant."""

from datetime import timedelta
from typing import TYPE_CHECKING, cast

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv

from .api import (
    NeakasaApiClient,
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientError,
)
from .const import (
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DEFAULT_STATISTICS_LOOKBACK_DAYS,
    DOMAIN,
)
from .coordinators import (
    NeakasaLitterBoxCoordinator,
    async_forget_failed_sign_ins,
    async_pause_after_sign_in,
)
from .devices import live_identifiers
from .models import NeakasaData
from .push import NeakasaPushSupervisor
from .services import async_register_set_cat_weight
from .storage import NeakasaActivityRecordTracker, NeakasaSessionStore

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry
    from homeassistant.helpers.typing import ConfigType

    from .models import (
        NeakasaConfigData,
        NeakasaConfigEntry,
        NeakasaOptionsData,
    )

PLATFORMS: tuple[Platform, ...] = (
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001 -- part of the signature Home Assistant calls
    """Register the service actions, which outlive any single config entry."""
    async_register_set_cat_weight(hass)

    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NeakasaConfigEntry,
) -> bool:
    """Set up a Neakasa account from a config entry."""
    config = cast("NeakasaConfigData", entry.data)
    options = cast("NeakasaOptionsData", entry.options)
    session_store = NeakasaSessionStore(
        hass,
        entry.entry_id,
        username=config["username"],
        region=config["region"],
    )
    client = NeakasaApiClient(
        username=config["username"],
        password=config["password"],
        region=config["region"],
        session_listener=session_store.async_schedule_save,
    )
    # Before anything is awaited, since a setup that fails later is not unloaded, but
    # these are still called.
    entry.async_on_unload(client.async_close)
    entry.async_on_unload(session_store.async_save)
    activity_record_tracker = NeakasaActivityRecordTracker(hass, entry.entry_id)
    await activity_record_tracker.async_load()
    scan_interval = options.get("scan_interval", DEFAULT_SCAN_INTERVAL_SECONDS)
    coordinator = NeakasaLitterBoxCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
        scan_interval=timedelta(seconds=scan_interval),
        statistics_lookback=timedelta(
            days=options.get(
                "statistics_lookback_days", DEFAULT_STATISTICS_LOOKBACK_DAYS
            ),
        ),
    )
    try:
        await _async_login(client, session_store)
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady as exception:
        if client.sign_in_attempts:
            exception.retry_after = async_pause_after_sign_in(
                hass, entry.entry_id, scan_interval
            )

        raise

    async_forget_failed_sign_ins(hass, entry.entry_id)
    entry.runtime_data = NeakasaData(
        client=client,
        coordinator=coordinator,
        activity_record_tracker=activity_record_tracker,
    )

    NeakasaPushSupervisor(
        hass=hass,
        config_entry=entry,
        client=client,
        coordinator=coordinator,
    ).async_start()
    entry.async_on_unload(activity_record_tracker.async_save)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def _async_login(
    client: NeakasaApiClient, session_store: NeakasaSessionStore
) -> None:
    """Resume the stored session, or sign in without one."""
    try:
        await client.async_login(cached=await session_store.async_load())
    except NeakasaApiClientAuthenticationError as exception:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="invalid_auth",
        ) from exception
    except NeakasaApiClientError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="sign_in_failed",
            translation_placeholders={"error": str(exception)},
        ) from exception


async def async_unload_entry(
    hass: HomeAssistant,
    entry: NeakasaConfigEntry,
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(
    hass: HomeAssistant,
    entry: NeakasaConfigEntry,
) -> None:
    """Delete what the integration stored for an entry being removed."""
    config = cast("NeakasaConfigData", entry.data)
    async_forget_failed_sign_ins(hass, entry.entry_id)
    await NeakasaActivityRecordTracker(hass, entry.entry_id).async_remove()
    await NeakasaSessionStore(
        hass,
        entry.entry_id,
        username=config["username"],
        region=config["region"],
    ).async_remove()


async def async_remove_config_entry_device(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: NeakasaConfigEntry,
    device_entry: AnyDeviceEntry,
) -> bool:
    """
    Let the user delete a litter box or a cat the cloud no longer reports.

    A litter box unpaired from the account keeps its device, and its cats, until
    someone removes it. An entry that is not loaded cannot tell what is reported,
    and a device that still is comes back when it loads.
    """
    if entry.state is not ConfigEntryState.LOADED:
        return True

    live = live_identifiers(entry.runtime_data.coordinator.data)

    return not any(
        identifier in live
        for domain, identifier in device_entry.identifiers
        if domain == DOMAIN
    )
