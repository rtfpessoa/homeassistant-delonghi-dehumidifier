"""Record unrecognized device states once, without exposing cloud content."""

import logging
from unittest.mock import AsyncMock

import pytest

from custom_components.delonghi_dehumidifier_api.client import APIClient
from custom_components.delonghi_dehumidifier_api.status_report import REPORT_LIMIT

KNOWN = {
    "device_status": 1,
    "alarm_state": 0,
    "filter_status": 1,
    "heat_exchanger_temp": -30,
}


@pytest.fixture
def poll(caplog):
    """Read successive cloud snapshots through one real client."""
    client = APIClient(None, "en", "test@example.com", "password")
    client.device_dsn = "secret-dsn"
    caplog.set_level(logging.WARNING, logger=client.__module__.rpartition(".")[0])

    async def read(*removed, **changes):
        values = {k: v for k, v in (KNOWN | changes).items() if k not in removed}
        client.get_request = AsyncMock(
            return_value=[
                {"property": {"name": name, "value": value}}
                for name, value in values.items()
            ]
        )
        client.invalidate_properties()
        await client.get_properties()
        return caplog.messages

    return read


async def test_known_values_are_not_reported(poll):
    """Every value with an established meaning stays quiet."""
    await poll()
    await poll(device_status="2", filter_status=2.0, alarm_state=3)
    await poll(alarm_state=4)
    assert await poll(device_status=2) == []


async def test_unrecognized_value_is_reported_once_with_context(poll):
    """A repeated state logs once; a different value logs separately."""
    await poll(alarm_state=7)
    (message,) = await poll(alarm_state=7, heat_exchanger_temp=20)
    assert message == (
        "Unrecognized DeLonghi alarm_state: 7 (device_status=1, alarm_state=7, "
        "filter_status=1, heat_exchanger_temp=-30)"
    )
    await poll()
    assert len(await poll(alarm_state=7)) == 1
    assert len(await poll(alarm_state=8)) == 2


@pytest.mark.parametrize("name", ["device_status", "alarm_state", "filter_status"])
@pytest.mark.parametrize(
    ("value", "label"),
    [
        (9, "9"),
        (None, "null"),
        ("secret-text", "non-integer"),
        ({"secret": "secret-text"}, "non-integer"),
        (True, "non-integer"),
        (2**31, "out of range"),
    ],
)
async def test_values_are_reported_without_their_content(poll, name, value, label):
    """Only bounded integers and fixed categories reach the log."""
    (message,) = await poll(**{name: value})
    assert message.startswith(f"Unrecognized DeLonghi {name}: {label} (")
    assert "secret" not in message
    assert str(2**31) not in message


async def test_property_is_missing_only_after_it_was_seen(poll):
    """A model without a property is normal; one that stops sending it is not."""
    assert await poll("filter_status") == []
    await poll()
    (message,) = await poll("filter_status")
    assert message.startswith("Unrecognized DeLonghi filter_status: missing (")


async def test_reports_are_bounded(poll):
    """A changing number cannot flood the log."""
    for value in range(10, 10 + REPORT_LIMIT + 5):
        messages = await poll(filter_status=value)
    assert len(messages) == REPORT_LIMIT
