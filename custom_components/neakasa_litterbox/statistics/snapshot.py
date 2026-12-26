"""Snapshot of a litter box, with the totals of its activity history."""

from collections import defaultdict
from typing import TYPE_CHECKING

from homeassistant.util import dt as dt_util
from neakasa_litterbox_sdk import RecordType

from ..models import NeakasaCatStats, NeakasaDeviceInfo, NeakasaDeviceSnapshot

if TYPE_CHECKING:
    from neakasa_litterbox_sdk import Cat, Device, DeviceStatus, ToiletRecord


def build_snapshot(
    device: Device,
    status: DeviceStatus,
    cats: list[Cat],
    records: list[ToiletRecord],
) -> NeakasaDeviceSnapshot:
    """Return what is known about a litter box, with the totals of its visits."""
    records = list({record.record_id: record for record in records}.values())
    visit_records = [r for r in records if r.record_type == RecordType.CAT_VISIT]
    clean_records = [r for r in records if r.record_type == RecordType.CLEAN_CYCLE]
    today_start = int(dt_util.start_of_local_day().timestamp())

    todays_visits = [r for r in visit_records if r.start_time >= today_start]
    visits_today = len(todays_visits)
    last_visit_at = max((r.start_time for r in visit_records), default=None)
    last_clean_at = max((r.end_time for r in clean_records), default=None)

    by_cat: dict[int, list[ToiletRecord]] = defaultdict(list)
    for record in visit_records:
        by_cat[record.cat_id].append(record)

    cat_stats: dict[int, NeakasaCatStats] = {}
    for cat in cats:
        cat_records = by_cat.get(cat.id, [])
        todays = [r for r in cat_records if r.start_time >= today_start]
        latest = max(cat_records, key=lambda r: r.start_time, default=None)
        cat_stats[cat.id] = NeakasaCatStats(
            last_visit_at=latest.start_time if latest is not None else None,
            last_visit_weight=latest.weight if latest is not None else None,
            last_visit_weight_unit=latest.unit if latest is not None else None,
            visits_today=len(todays),
            time_in_box_today_seconds=_time_in_box_today_seconds(
                cat_records, today_start
            ),
        )

    info = NeakasaDeviceInfo(
        iot_id=device.iot_id,
        device_name=device.device_name,
        # The cloud writes the model with underscores (``Neakasa_M1``).
        product_name=device.product_name.replace("_", " "),
        firmware_version=status.firmware_version,
        hardware_version=status.hardware_version,
    )
    return NeakasaDeviceSnapshot(
        device=info,
        status=status,
        cats=tuple(cats),
        visits_today=visits_today,
        last_visit_at=last_visit_at,
        last_clean_at=last_clean_at,
        cat_stats=cat_stats,
        activity_records=tuple(records),
    )


def _time_in_box_today_seconds(records: list[ToiletRecord], today_start: int) -> int:
    """Sum completed visits, counting only their overlap with the local day."""
    now = int(dt_util.utcnow().timestamp())
    return sum(
        max(0, record.end_time - max(record.start_time, today_start))
        for record in records
        if record.end_time <= now
    )
