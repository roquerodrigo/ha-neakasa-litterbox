"""Options flow for neakasa_litterbox."""

from typing import TYPE_CHECKING, cast

import probatio
from homeassistant.config_entries import ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.helpers import selector

from ..const import (
    CONF_STATISTICS_LOOKBACK_DAYS,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DEFAULT_STATISTICS_LOOKBACK_DAYS,
    MAX_STATISTICS_LOOKBACK_DAYS,
    MIN_SCAN_INTERVAL_SECONDS,
    MIN_STATISTICS_LOOKBACK_DAYS,
)

if TYPE_CHECKING:
    from ..models import NeakasaOptionsData


class NeakasaOptionsFlow(OptionsFlowWithReload):
    """Edit the options and reload the entry when they change."""

    async def async_step_init(
        self,
        user_input: NeakasaOptionsData | None = None,
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options = cast("NeakasaOptionsData", self.config_entry.options)
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_SCAN_INTERVAL,
                        default=options.get(
                            "scan_interval", DEFAULT_SCAN_INTERVAL_SECONDS
                        ),
                    ): probatio.All(
                        selector.NumberSelector(
                            selector.NumberSelectorConfig(
                                min=MIN_SCAN_INTERVAL_SECONDS,
                                step=10,
                                unit_of_measurement="s",
                                mode=selector.NumberSelectorMode.BOX,
                            ),
                        ),
                        probatio.Coerce(int),
                    ),
                    probatio.Optional(
                        CONF_STATISTICS_LOOKBACK_DAYS,
                        default=options.get(
                            "statistics_lookback_days",
                            DEFAULT_STATISTICS_LOOKBACK_DAYS,
                        ),
                    ): probatio.All(
                        selector.NumberSelector(
                            selector.NumberSelectorConfig(
                                min=MIN_STATISTICS_LOOKBACK_DAYS,
                                max=MAX_STATISTICS_LOOKBACK_DAYS,
                                step=1,
                                unit_of_measurement="d",
                                mode=selector.NumberSelectorMode.BOX,
                            ),
                        ),
                        probatio.Coerce(int),
                    ),
                },
            ),
        )
