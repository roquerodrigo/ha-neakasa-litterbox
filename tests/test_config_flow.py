import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

from custom_components.neakasa_litterbox.const import DOMAIN

from .cloud import (
    CONNECTIONS_PER_SETUP,
    LOGIN,
    OFFLINE,
    SYSTEM_ERROR,
    WRONG_PASSWORD,
)
from .conftest import CREDENTIALS, UNIQUE_ID, settle

NEW_CREDENTIALS = CREDENTIALS | {"password": "new-test-password", "region": "eu"}
OTHER_ACCOUNT = CREDENTIALS | {"username": "other@example.com"}
STARTS = pytest.mark.parametrize(
    ("start", "reason"),
    [
        ("start_reauth_flow", "reauth_successful"),
        ("start_reconfigure_flow", "reconfigure_successful"),
    ],
)
ERRORS = pytest.mark.parametrize(
    ("request_name", "failure", "error"),
    [
        (LOGIN, WRONG_PASSWORD, "auth"),
        (LOGIN, SYSTEM_ERROR, "auth"),
        (LOGIN, OFFLINE, "connection"),
        ("vid", OFFLINE, "connection"),
        # The credentials were accepted, and the gateway refused the rest.
        ("sid", 500, "connection"),
        (LOGIN, ValueError("Expecting value"), "unknown"),
    ],
)


async def _start_user_flow(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def _submit(hass, flow, user_input):
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], user_input)
    await hass.async_block_till_done()
    await settle()
    return result


async def test_user_creates_the_entry(hass, cloud):
    flow = await _start_user_flow(hass)
    assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "user")
    result = await _submit(hass, flow, CREDENTIALS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == CREDENTIALS["username"]
    assert result["data"] == CREDENTIALS
    assert result["result"].unique_id == UNIQUE_ID
    assert result["result"].state is ConfigEntryState.LOADED


@ERRORS
async def test_user_recovers_from_an_error(hass, cloud, request_name, failure, error):
    flow = await _start_user_flow(hass)
    cloud.fail(request_name, failure)
    result = await _submit(hass, flow, CREDENTIALS)
    assert result["errors"] == {"base": error}
    assert cloud.logins == 1
    assert cloud.closed_clients == 1
    cloud.recover()
    result = await _submit(hass, flow, CREDENTIALS)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_a_configured_account_is_refused_without_a_sign_in(
    hass, cloud, loaded_entry
):
    """Signing in would end the session of the loaded entry."""
    result = await _submit(hass, await _start_user_flow(hass), CREDENTIALS)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert not cloud.requests


@STARTS
async def test_another_account_is_refused_without_a_sign_in(
    hass, cloud, loaded_entry, start, reason
):
    flow = await getattr(loaded_entry, start)(hass)
    result = await _submit(hass, flow, OTHER_ACCOUNT)
    assert result["reason"] == "unique_id_mismatch"
    assert loaded_entry.data == CREDENTIALS
    assert not cloud.requests


@STARTS
async def test_new_credentials_reload_a_loaded_entry_once(
    hass, cloud, loaded_entry, start, reason
):
    flow = await getattr(loaded_entry, start)(hass)
    cloud.password = NEW_CREDENTIALS["password"]
    result = await _submit(hass, flow, NEW_CREDENTIALS)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    assert loaded_entry.data == NEW_CREDENTIALS
    assert loaded_entry.state is ConfigEntryState.LOADED
    counts = cloud.counted()
    assert {name: counts[name] for name in CONNECTIONS_PER_SETUP} == (
        CONNECTIONS_PER_SETUP
    )
    # One to test the credentials, and one for the setup.
    assert counts[LOGIN] == 2


@STARTS
@ERRORS
async def test_new_credentials_recover_from_an_error(
    hass, cloud, loaded_entry, start, reason, request_name, failure, error
):
    flow = await getattr(loaded_entry, start)(hass)
    cloud.fail(request_name, failure)
    result = await _submit(hass, flow, CREDENTIALS)
    assert result["errors"] == {"base": error}
    cloud.recover()
    result = await _submit(hass, flow, CREDENTIALS)
    assert result["reason"] == reason


async def test_the_integration_can_be_set_up_without_entries(hass):
    assert await async_setup_component(hass, DOMAIN, {})
