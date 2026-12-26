"""Form schema of the credentials."""

import probatio
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import selector

from ..const import CONF_REGION, DEFAULT_REGION, REGIONS


def build_credentials_schema(
    default_username: str | None = None,
    default_region: str = DEFAULT_REGION,
) -> probatio.Schema:
    """Return the email, password and region form, optionally filled in."""
    return probatio.Schema(
        {
            probatio.Required(
                CONF_USERNAME,
                default=probatio.UNDEFINED
                if default_username is None
                else default_username,
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL),
            ),
            probatio.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD),
            ),
            probatio.Required(
                CONF_REGION,
                default=default_region,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(REGIONS),
                    translation_key=CONF_REGION,
                ),
            ),
        },
    )
