"""Show a dehumidifier stopped by its alarm as on, through real entities."""

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN

from tests import test_switch_refresh
from tests.test_poll_availability import entity_id, update

device = test_switch_refresh.device
_MISSING = object()


@pytest.mark.parametrize(
    ("status", "alarm", "model", "humidifier_state", "status_state"),
    [
        # An alarm hides the ordinary status, whichever form the cloud uses.
        (5, 3, "DDSX220", "on", "ALARM"),
        (None, 3, "DDSX220", "on", "ALARM"),
        (_MISSING, 3, "DDSX220", "on", "ALARM"),
        # A recognized status always wins.
        (1, 3, "DDSX220", "on", "ON"),
        (2, 3, "DDSX220", "off", "OFF"),
        # Nothing else explains an unrecognized status.
        (5, 0, "DDSX220", STATE_UNKNOWN, STATE_UNKNOWN),
        (5, 7, "DDSX220", STATE_UNKNOWN, STATE_UNKNOWN),
        (5, "3", "DDSX220", STATE_UNKNOWN, STATE_UNKNOWN),
        (5, _MISSING, "DDSX220", STATE_UNKNOWN, STATE_UNKNOWN),
        (5, 3, "OTHER", STATE_UNKNOWN, STATE_UNKNOWN),
        # Invalid data is not a state, even during an alarm.
        (1.5, 3, "DDSX220", STATE_UNAVAILABLE, STATE_UNAVAILABLE),
    ],
)
async def test_status_during_alarm(
    hass, device, status, alarm, model, humidifier_state, status_state
):
    """Only the observed alarm on the observed model explains a lost status."""
    entry, properties, *_ = device
    for name, value in (
        ("device_status", status),
        ("alarm_state", alarm),
        ("appliance_model", model),
    ):
        properties.pop(name, None)
        if value is not _MISSING:
            properties[name] = value
    humidifier = entity_id(hass, "humidifier", "dehumidifier")
    sensor = entity_id(hass, "sensor", "device_status_sensor")

    await update(hass, entry, humidifier, sensor)

    assert hass.states.get(humidifier).state == humidifier_state
    assert hass.states.get(sensor).state == status_state


async def test_status_recovers_after_alarm(hass, device):
    """The alarm state ends with the alarm."""
    entry, properties, *_ = device
    humidifier = entity_id(hass, "humidifier", "dehumidifier")
    sensor = entity_id(hass, "sensor", "device_status_sensor")
    properties.update(appliance_model="DDSX220", device_status=5, alarm_state=3)
    await update(hass, entry, humidifier, sensor)
    assert hass.states.get(sensor).state == "ALARM"
    assert hass.states.get(sensor).attributes["options"] == ["ON", "OFF", "ALARM"]

    properties.update(device_status=2, alarm_state=0)
    await update(hass, entry, humidifier, sensor)
    assert hass.states.get(humidifier).state == "off"
    assert hass.states.get(sensor).state == "OFF"
