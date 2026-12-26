"""Config flow for neakasa_litterbox."""

from typing import TYPE_CHECKING, cast

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import callback
from homeassistant.util import slugify

from .api import (
    NeakasaApiClient,
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientError,
    NeakasaApiClientSignInFailedError,
)
from .const import DEFAULT_REGION, DOMAIN, LOGGER
from .flows import NeakasaOptionsFlow, build_credentials_schema

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .models import NeakasaConfigData, NeakasaConfigEntry


class NeakasaFlowHandler(ConfigFlow, domain=DOMAIN):
    """
    Config flow for Neakasa Litterbox.

    Testing the credentials signs in, which ends the session of a loaded entry and
    of the mobile app, so what can be refused without it is refused before.
    """

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: NeakasaConfigEntry,  # noqa: ARG004 -- part of the signature Home Assistant calls
    ) -> NeakasaOptionsFlow:
        """Return the options flow handler."""
        return NeakasaOptionsFlow()

    # Home Assistant declares ``dict[str, Any] | None`` for the input of the
    # steps; the narrower type is what the form schema guarantees.
    async def async_step_user(  # type: ignore[override]
        self,
        user_input: NeakasaConfigData | None = None,
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(slugify(user_input["username"]))
            self._abort_if_unique_id_configured()
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_create_entry(
                    title=user_input["username"],
                    data=user_input,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=build_credentials_schema(
                default_username=user_input["username"] if user_input else None,
                default_region=user_input["region"] if user_input else DEFAULT_REGION,
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self,
        entry_data: Mapping[str, str],  # noqa: ARG002 -- part of the signature Home Assistant calls
    ) -> ConfigFlowResult:
        """Start reauthentication after the cloud refused the credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input: NeakasaConfigData | None = None,
    ) -> ConfigFlowResult:
        """Ask for new credentials of the same account."""
        return await self._async_update_credentials(
            "reauth_confirm", self._get_reauth_entry(), user_input
        )

    async def async_step_reconfigure(
        self,
        user_input: NeakasaConfigData | None = None,
    ) -> ConfigFlowResult:
        """Edit the credentials of an existing entry."""
        return await self._async_update_credentials(
            "reconfigure", self._get_reconfigure_entry(), user_input
        )

    async def _async_update_credentials(
        self,
        step_id: str,
        entry: NeakasaConfigEntry,
        user_input: NeakasaConfigData | None,
    ) -> ConfigFlowResult:
        """Show the credentials form and update the entry once they work."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(slugify(user_input["username"]))
            self._abort_if_unique_id_mismatch()
            errors = await self._async_validate(user_input)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=user_input,
                )
        config = cast("NeakasaConfigData", entry.data)
        return self.async_show_form(
            step_id=step_id,
            data_schema=build_credentials_schema(
                default_username=config["username"],
                default_region=config["region"],
            ),
            errors=errors,
        )

    async def _async_validate(self, user_input: NeakasaConfigData) -> dict[str, str]:
        """Test the credentials and return the form errors, empty on success."""
        client = NeakasaApiClient(
            username=user_input["username"],
            password=user_input["password"],
            region=user_input["region"],
        )
        try:
            await client.async_login()
        except NeakasaApiClientAuthenticationError as exception:
            LOGGER.debug("Credentials refused: %s", exception)
            return {"base": "auth"}
        except (
            NeakasaApiClientCommunicationError,
            NeakasaApiClientSignInFailedError,
        ) as exception:
            LOGGER.debug("Cloud unreachable: %s", exception)
            return {"base": "connection"}
        except NeakasaApiClientError:
            LOGGER.exception("Failed to validate credentials")
            return {"base": "unknown"}
        finally:
            await client.async_close()
        return {}
