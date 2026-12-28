from datetime import timedelta
from importlib import import_module
from itertools import pairwise
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, mock_device_registry

from custom_components.neakasa_litterbox import (
    PLATFORMS,
    async_remove_config_entry_device,
)
from custom_components.neakasa_litterbox.const import (
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
)

from .cloud import (
    CATS,
    DEVICE_BUSY,
    DEVICES,
    HANDSHAKE,
    IOT_ID,
    LOGIN,
    OFFLINE,
    POLL,
    STATUS,
    cat,
    device,
)
from .conftest import CREDENTIALS

CAT_IDENTIFIER = (DOMAIN, f"{IOT_ID}-cat-42")


def _litter_box_device(hass, entry, iot_id: str = IOT_ID):
    return dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, iot_id), entry.entry_id
    )


def _cat_device(hass, entry, identifier=CAT_IDENTIFIER):
    return dr.async_get(hass).async_get_child_device_by_identifier(
        identifier, entry.entry_id
    )


async def test_setup_signs_in_once_and_polls_once(hass, config_entry, cloud):
    await hass.config_entries.async_setup(config_entry.entry_id)

    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    counts = cloud.counted()
    assert counts[LOGIN] == 1
    assert {name: counts[name] for name in HANDSHAKE} == HANDSHAKE
    assert {name: counts[name] for name in POLL} == POLL


async def test_a_reload_resumes_the_session(hass, loaded_entry, cloud):
    await hass.config_entries.async_reload(loaded_entry.entry_id)

    await hass.async_block_till_done()

    assert loaded_entry.state is ConfigEntryState.LOADED
    counts = cloud.counted()
    assert not counts.keys() & {LOGIN, *HANDSHAKE}
    assert {name: counts[name] for name in POLL} == POLL


async def test_the_session_of_another_account_is_not_resumed(hass, loaded_entry, cloud):
    hass.config_entries.async_update_entry(
        loaded_entry, data=CREDENTIALS | {"username": "other@example.com"}
    )

    await hass.config_entries.async_reload(loaded_entry.entry_id)

    assert cloud.logins == 1


async def test_removing_the_entry_deletes_the_session(hass, hass_storage, loaded_entry):
    key = f"{DOMAIN}.{loaded_entry.entry_id}.session"

    await hass.config_entries.async_unload(loaded_entry.entry_id)

    assert key in hass_storage

    await hass.config_entries.async_remove(loaded_entry.entry_id)

    await hass.async_block_till_done()

    assert key not in hass_storage


async def test_unload(hass, loaded_entry, cloud):
    assert cloud.open_connections
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)

    await hass.async_block_till_done()

    assert loaded_entry.state is ConfigEntryState.NOT_LOADED
    assert {state.state for state in hass.states.async_all()} == {STATE_UNAVAILABLE}
    assert not cloud.open_connections


async def test_polling_interval_defaults_to_ten_minutes(loaded_entry):
    assert DEFAULT_SCAN_INTERVAL_SECONDS == 600
    coordinator = loaded_entry.runtime_data.coordinator
    assert coordinator.update_interval == timedelta(minutes=10)


@pytest.mark.parametrize("request_name", [LOGIN, CATS])
async def test_setup_is_retried_when_the_cloud_is_unreachable(
    hass, config_entry, cloud, request_name
):
    cloud.fail(request_name, OFFLINE)

    await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert not hasattr(config_entry, "runtime_data")

    cloud.recover()

    await hass.config_entries.async_reload(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.LOADED


async def test_setup_starts_reauth_when_the_password_is_wrong(
    hass, config_entry, cloud
):
    cloud.password = "changed"
    await hass.config_entries.async_setup(config_entry.entry_id)

    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert cloud.logins == 1


@pytest.mark.parametrize("platform", PLATFORMS)
def test_only_the_platforms_with_commands_take_turns(platform):
    module = import_module(f"custom_components.neakasa_litterbox.{platform}")

    has_commands = platform in {
        Platform.BUTTON,
        Platform.NUMBER,
        Platform.SELECT,
        Platform.SWITCH,
    }

    assert has_commands == module.PARALLEL_UPDATES


async def test_a_cat_is_nested_under_its_litter_box(hass, loaded_entry):
    litter_box = _litter_box_device(hass, loaded_entry)

    cat_device = _cat_device(hass, loaded_entry)

    assert litter_box.name == "Neakasa M1"
    assert cat_device.parent_device_id == litter_box.id


async def test_a_cat_that_registers_its_litter_box_first_names_it(
    hass, config_entry, cloud
):
    """The platforms load in any order, and the photo is the only entity of its own."""
    with patch(f"custom_components.{DOMAIN}.PLATFORMS", (Platform.IMAGE,)):
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        litter_box = _litter_box_device(hass, config_entry)
        assert (
            litter_box.name,
            litter_box.manufacturer,
            litter_box.model,
            litter_box.sw_version,
            litter_box.hw_version,
        ) == ("Neakasa M1", "Neakasa", "Neakasa M1", "1.2.3", "1.0")
        assert hass.states.async_entity_ids() == ["image.neakasa_m1_whiskers_photo"]

        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_a_cat_registered_as_a_full_device_keeps_its_customizations(
    hass, config_entry, cloud
):
    litter_box = dr.DeviceEntry(
        config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, IOT_ID)}
    )
    cat_device = dr.DeviceEntry(
        config_entry_id=config_entry.entry_id,
        identifiers={CAT_IDENTIFIER},
        name_by_user="Renamed",
        via_device_id=litter_box.id,
    )
    mock_device_registry(hass, {litter_box.id: litter_box, cat_device.id: cat_device})
    entities = er.async_get(hass)
    weight = entities.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{IOT_ID}_cat_42_weight",
        config_entry=config_entry,
        device_id=cat_device.id,
    )

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    converted = _cat_device(hass, config_entry)

    assert converted.id == cat_device.id
    assert converted.parent_device_id == litter_box.id
    assert converted.name_by_user == "Renamed"
    assert entities.async_get(weight.entity_id).device_id == cat_device.id


async def test_a_new_litter_box_appears_without_a_reload(
    hass, loaded_entry, cloud, poll
):
    before = len(hass.states.async_all())
    cloud.add_litter_box("iot-id-2", "dn-2", [cat(43, "Luna")])

    await poll()

    litter_box = _litter_box_device(hass, loaded_entry, "iot-id-2")
    new_cat = _cat_device(hass, loaded_entry, (DOMAIN, "iot-id-2-cat-43"))

    assert new_cat.parent_device_id == litter_box.id
    assert len(hass.states.async_all()) == 2 * before


async def test_other_products_of_the_account_are_left_out(hass, config_entry, cloud):
    cloud.devices.append(device("iot-id-9", "dn-9", categoryKey="RobotCleaner"))

    await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.LOADED
    assert _litter_box_device(hass, config_entry, "iot-id-9") is None


async def test_a_reported_device_cannot_be_deleted(hass, loaded_entry):
    for reported in (
        _litter_box_device(hass, loaded_entry),
        _cat_device(hass, loaded_entry),
    ):
        assert not await async_remove_config_entry_device(hass, loaded_entry, reported)


async def test_a_device_that_is_left_out_can_be_deleted(
    hass, loaded_entry, cloud, poll
):
    litter_box = _litter_box_device(hass, loaded_entry)
    cat_device = _cat_device(hass, loaded_entry)
    cloud.devices = []

    await poll()

    assert await async_remove_config_entry_device(hass, loaded_entry, litter_box)
    assert await async_remove_config_entry_device(hass, loaded_entry, cat_device)


async def test_any_device_of_an_unloaded_entry_can_be_deleted(hass, loaded_entry):
    litter_box = _litter_box_device(hass, loaded_entry)

    await hass.config_entries.async_unload(loaded_entry.entry_id)

    assert await async_remove_config_entry_device(hass, loaded_entry, litter_box)


async def test_an_entry_that_never_loaded_can_be_removed(hass, cloud):
    entry = MockConfigEntry(domain=DOMAIN, data=CREDENTIALS, unique_id="other")
    entry.add_to_hass(hass)

    await hass.config_entries.async_remove(entry.entry_id)

    assert not hass.config_entries.async_entries(DOMAIN)


async def _pauses(hass, entry, pass_time, cloud, minutes: int) -> list[int]:
    """Return the minutes in which the setup signed in."""
    await hass.config_entries.async_setup(entry.entry_id)
    signed_in_at = [0] * cloud.counted()[LOGIN]
    for minute in range(1, minutes + 1):
        await pass_time(timedelta(minutes=1))
        signed_in_at += [minute] * cloud.counted()[LOGIN]

    return signed_in_at


@pytest.mark.parametrize(
    ("request_name", "failure"),
    [("sid", 500), (LOGIN, OFFLINE), (CATS, 1001), (CATS, 1007), (DEVICES, 401)],
)
async def test_a_setup_that_signed_in_waits_longer_each_time(
    hass, config_entry, cloud, pass_time, request_name, failure
):
    cloud.fail(request_name, failure)

    signed_in_at = await _pauses(hass, config_entry, pass_time, cloud, 200)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    waits = [after - before for before, after in pairwise(signed_in_at)]
    # The timer of a retry has a fraction of a second on top.
    assert [round(wait, -1) for wait in waits] == [10, 20, 40, 60, 60]

    cloud.recover()

    for _ in range(61):
        await pass_time(timedelta(minutes=1))

    assert config_entry.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(config_entry.entry_id)

    cloud.fail(request_name, failure)
    cloud.end_session()
    hass.config_entries.async_update_entry(
        config_entry, data=CREDENTIALS | {"region": "eu"}
    )
    cloud.counted()

    assert (await _pauses(hass, config_entry, pass_time, cloud, 12))[-1] in (10, 11)


async def test_the_pause_of_a_setup_is_never_shorter_than_the_interval(
    hass, config_entry, cloud, pass_time
):
    hass.config_entries.async_update_entry(
        config_entry, options={"scan_interval": 7200}
    )
    cloud.fail(CATS, 1001)

    signed_in_at = await _pauses(hass, config_entry, pass_time, cloud, 130)

    assert len(signed_in_at) == 2
    assert signed_in_at[-1] >= 120


async def test_a_setup_that_did_not_sign_in_is_retried_soon(
    hass, loaded_entry, cloud, pass_time
):
    cloud.fail(DEVICES, OFFLINE)

    await hass.config_entries.async_reload(loaded_entry.entry_id)

    assert loaded_entry.state is ConfigEntryState.SETUP_RETRY

    cloud.recover()

    await pass_time(timedelta(seconds=6))

    assert loaded_entry.state is ConfigEntryState.LOADED
    assert cloud.logins == 0


async def test_a_setup_during_a_cycle_waits_for_it(
    hass, loaded_entry, cloud, pass_time
):
    """There is nothing to show until the litter box tells its status."""
    cloud.fail(STATUS, DEVICE_BUSY)

    await hass.config_entries.async_reload(loaded_entry.entry_id)

    assert loaded_entry.state is ConfigEntryState.SETUP_RETRY

    cloud.recover()

    await pass_time(timedelta(seconds=6))

    assert loaded_entry.state is ConfigEntryState.LOADED


async def test_unloading_leaves_no_listener(hass, loaded_entry):
    coordinator = loaded_entry.runtime_data.coordinator

    assert coordinator._listeners

    await hass.config_entries.async_unload(loaded_entry.entry_id)

    assert not coordinator._listeners
