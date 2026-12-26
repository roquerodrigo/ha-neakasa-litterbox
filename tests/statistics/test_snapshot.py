from datetime import UTC, datetime

import pytest
from homeassistant.util import dt as dt_util
from neakasa_litterbox_sdk import Cat, Device, DeviceStatus, ToiletRecord

from custom_components.neakasa_litterbox.models import NeakasaDeviceInfo
from custom_components.neakasa_litterbox.statistics import build_snapshot

from ..cloud import CAT_ID, DEVICE_NAME, IOT_ID, cat, device, properties, record

CLEANING = {"type": 2, "cat_id": 0, "weight": 20, "unit": ""}


def _snapshot(*records: dict, cats: tuple[dict, ...] = (cat(),)):
    return build_snapshot(
        Device.from_json(device()),
        DeviceStatus.from_response(properties()),
        [Cat.from_json(item) for item in cats],
        [ToiletRecord.from_json(item) for item in records],
    )


def _visit(start: int, end: int, record_id: int = 1, **changes) -> dict:
    return record(record_id, start_time=start, end_time=end, **changes)


def test_the_identity_of_the_litter_box():
    assert _snapshot().device == NeakasaDeviceInfo(
        iot_id=IOT_ID,
        device_name=DEVICE_NAME,
        product_name="Neakasa M1",
        firmware_version="1.2.3",
        hardware_version="1.0",
    )


def test_visits_of_today_leave_out_the_other_days_and_the_cleanings(local_day):
    snapshot = _snapshot(
        _visit(local_day - 500, local_day - 400, 1),
        _visit(local_day, local_day + 45, 2, weight=3.5),
        record(3, start_time=local_day + 60, end_time=local_day + 90, **CLEANING),
    )
    assert snapshot.visits_today == 1
    assert snapshot.last_visit_at == local_day
    assert snapshot.last_clean_at == local_day + 90
    stats = snapshot.cat_stats[CAT_ID]
    assert stats.visits_today == 1
    assert stats.last_visit_at == local_day
    assert stats.last_visit_weight == 3.5
    assert stats.last_visit_weight_unit == "kg"


def test_without_records_only_the_counts_are_known(local_day):
    snapshot = _snapshot()
    assert snapshot.visits_today == 0
    assert snapshot.last_visit_at is None
    assert snapshot.last_clean_at is None
    stats = snapshot.cat_stats[CAT_ID]
    assert stats.last_visit_at is None
    assert stats.last_visit_weight is None
    assert stats.last_visit_weight_unit is None
    assert stats.visits_today == 0
    assert stats.time_in_box_today_seconds == 0


def test_a_record_listed_twice_counts_once_with_its_last_values(local_day):
    snapshot = _snapshot(
        _visit(local_day + 60, local_day + 105, 1),
        _visit(local_day + 60, local_day + 105, 2),
        _visit(local_day + 60, local_day + 105, 2, weight=4.7, unit="lb"),
        record(3, start_time=local_day + 200, end_time=local_day + 230, **CLEANING),
        record(3, start_time=local_day + 200, end_time=local_day + 260, **CLEANING),
        _visit(local_day + 70, local_day + 105, 1, weight=4.9),
    )
    assert snapshot.visits_today == 2
    assert snapshot.last_clean_at == local_day + 260
    assert snapshot.cat_stats[CAT_ID].last_visit_weight == 4.9


def test_time_in_box_sums_only_the_visits_of_the_cat(local_day):
    snapshot = _snapshot(
        _visit(local_day + 60, local_day + 105, 1),
        _visit(local_day + 120, local_day + 150, 2),
        _visit(local_day + 60, local_day + 105, 3, cat_id=43),
        record(4, start_time=local_day, end_time=local_day + 45, **CLEANING),
        cats=(cat(), cat(43, "Other cat")),
    )
    assert snapshot.cat_stats[CAT_ID].time_in_box_today_seconds == 75
    assert snapshot.cat_stats[43].time_in_box_today_seconds == 45


@pytest.mark.parametrize(
    ("start_offset", "end_offset", "expected"),
    [
        (-50, 20, 20),
        (-50, 0, 0),
        (-100, -50, 0),
        (10, 10, 0),
        (20, 10, 0),
        (10, 0, 0),
        (10, 100_000, 0),
    ],
)
def test_time_in_box_starts_at_midnight_and_ignores_impossible_visits(
    local_day, start_offset, end_offset, expected
):
    snapshot = _snapshot(_visit(local_day + start_offset, local_day + end_offset))
    assert snapshot.cat_stats[CAT_ID].time_in_box_today_seconds == expected


def test_time_in_box_starts_again_on_the_next_day(local_day, freezer):
    visit = _visit(local_day + 60, local_day + 105)
    assert _snapshot(visit).cat_stats[CAT_ID].time_in_box_today_seconds == 45
    freezer.move_to(datetime(2026, 10, 25, 12, tzinfo=UTC))
    assert _snapshot(visit).cat_stats[CAT_ID].time_in_box_today_seconds == 0


@pytest.mark.parametrize(
    "day",
    [datetime(2026, 3, 29, 12, tzinfo=UTC), datetime(2026, 10, 25, 12, tzinfo=UTC)],
)
def test_time_in_box_follows_local_midnight_when_the_clock_changes(
    local_day, freezer, day
):
    freezer.move_to(day)
    midnight = int(dt_util.start_of_local_day().timestamp())
    snapshot = _snapshot(_visit(midnight - 50, midnight + 20))
    assert snapshot.cat_stats[CAT_ID].time_in_box_today_seconds == 20
