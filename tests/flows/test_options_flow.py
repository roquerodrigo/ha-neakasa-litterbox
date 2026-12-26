from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from ..cloud import CONNECTIONS_PER_SETUP, POLL
from ..conftest import settle


async def test_the_form_starts_with_the_defaults(hass, loaded_entry):
    result = await hass.config_entries.options.async_init(loaded_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["data_schema"]({}) == {
        "scan_interval": 600,
        "statistics_lookback_days": 7,
    }


async def test_the_form_starts_with_what_was_saved(hass, config_entry, cloud):
    hass.config_entries.async_update_entry(
        config_entry, options={"scan_interval": 180.0, "statistics_lookback_days": 30.0}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["data_schema"]({}) == {
        "scan_interval": 180,
        "statistics_lookback_days": 30,
    }


async def test_new_options_reload_the_entry_once(hass, loaded_entry, cloud):
    flow = await hass.config_entries.options.async_init(loaded_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"scan_interval": 60.0, "statistics_lookback_days": 14.0}
    )
    await hass.async_block_till_done()
    await settle()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert cloud.counted() == POLL | CONNECTIONS_PER_SETUP
    assert loaded_entry.options == {"scan_interval": 60, "statistics_lookback_days": 14}
    assert loaded_entry.state is ConfigEntryState.LOADED
    coordinator = loaded_entry.runtime_data.coordinator
    assert coordinator.update_interval == timedelta(seconds=60)
    [*_, window] = [payload for name, payload in cloud.payloads if name == "records"]
    assert int(window["end_time"]) - int(window["start_time"]) == 14 * 86400


@pytest.mark.parametrize(
    "options",
    [
        {"scan_interval": 59},
        {"statistics_lookback_days": 0},
        {"statistics_lookback_days": 31},
    ],
)
async def test_values_out_of_range_are_refused(hass, loaded_entry, options):
    flow = await hass.config_entries.options.async_init(loaded_entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(flow["flow_id"], options)
