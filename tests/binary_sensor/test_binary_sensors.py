import pytest

from ..cloud import DEVICE_NAME, IOT_ID, properties, record

NEEDS_CLEANING = "binary_sensor.neakasa_m1_needs_cleaning"
BUCKET_FULL = "binary_sensor.neakasa_m1_waste_bucket_full"
VISIT_AT = 1_700_000_500


@pytest.mark.parametrize(("room_of_bin", "state"), [(1, "on"), (0, "off")])
async def test_waste_bucket(hass, cloud, poll, room_of_bin, state):
    cloud.properties[IOT_ID] = properties(room_of_bin=room_of_bin)
    await poll()
    assert hass.states.get(BUCKET_FULL).state == state


@pytest.mark.parametrize(
    ("asks_for_cleaning", "cleaned_at", "state"),
    [
        (0, None, "off"),
        (0, VISIT_AT - 100, "off"),
        (1, None, "on"),
        (1, VISIT_AT - 100, "on"),
        (1, VISIT_AT, "off"),
        (1, VISIT_AT + 100, "off"),
    ],
)
async def test_a_cleaning_after_the_last_visit_clears_the_alert(
    hass, cloud, poll, asks_for_cleaning, cleaned_at, state
):
    """The box only takes its own flag back when the next cat leaves."""
    cloud.properties[IOT_ID] = properties(
        catLeft={"kitten": 0, "stayTime": 0, "needClean": asks_for_cleaning}
    )
    cloud.records[DEVICE_NAME] = [record(start_time=VISIT_AT, end_time=VISIT_AT + 10)]
    if cleaned_at is not None:
        cloud.records[DEVICE_NAME].append(
            record(2, type=2, start_time=cleaned_at - 50, end_time=cleaned_at)
        )
    await poll()
    assert hass.states.get(NEEDS_CLEANING).state == state
