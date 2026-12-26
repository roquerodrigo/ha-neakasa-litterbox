from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.neakasa_litterbox.const import DOMAIN

from .cloud import PASSWORD, USERNAME, FakeCloud

if TYPE_CHECKING:
    from collections.abc import Generator

CREDENTIALS = {"username": USERNAME, "password": PASSWORD, "region": "us"}
UNIQUE_ID = "user_example_com"


@pytest.fixture(autouse=True)
def fail_on_deprecated_usage(caplog) -> Generator:
    yield
    assert not [
        record.getMessage()
        for phase in ("setup", "call")
        for record in caplog.get_records(phase)
        if record.name == "homeassistant.helpers.frame"
    ]


@pytest.fixture(autouse=True)
def retry_at_once() -> Generator:
    with patch(
        "custom_components.neakasa_litterbox.coordinators.litter_box_coordinator"
        "._TRANSIENT_RETRY_BASE_DELAY",
        0,
    ):
        yield


@pytest.fixture
def cloud() -> Generator[FakeCloud]:
    with FakeCloud().online() as fake_cloud:
        yield fake_cloud


@pytest.fixture
def config_entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=USERNAME,
        data=CREDENTIALS,
        unique_id=UNIQUE_ID,
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded_entry(hass, config_entry, cloud) -> MockConfigEntry:
    """Set the entry up; the requests of the setup are not counted afterwards."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    cloud.counted()
    return config_entry


@pytest.fixture
def poll(hass, loaded_entry):
    async def _poll(times: int = 1) -> None:
        for _ in range(times):
            await loaded_entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()

    return _poll


@pytest.fixture
def local_day(freezer, verify_cleanup):
    timezone = dt_util.get_time_zone("Europe/Lisbon")
    dt_util.set_default_time_zone(timezone)
    freezer.move_to(datetime(2026, 10, 24, 12, tzinfo=UTC))
    yield int(dt_util.start_of_local_day().timestamp())
    dt_util.set_default_time_zone(UTC)
