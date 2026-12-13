"""Platform for sensor integration."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Coroutine
from datetime import timedelta
from enum import Enum
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DeLonghiDehumidifierConfigEntry
from .client import (
    STATUS_ALARM,
    APIClient,
    FilterStatus,
    Mode,
    OffOnStatus,
    Status,
)
from .const import DOMAIN
from .entity import AuthAvailabilityEntity
from .utils import fetch_device_info

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(minutes=1)
# Sensor polls share the same in-flight property request.
PARALLEL_UPDATES = 0


def get_temperature_celsius(
    get_current_value: Callable[[], Coroutine[Any, Any, int | None]],
) -> Callable[[], Coroutine[Any, Any, float | None]]:
    """Convert the API's tenths of a degree Celsius to degrees Celsius."""

    async def wrapper() -> float | None:
        value = await get_current_value()
        return None if value is None else value / 10

    return wrapper


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: DeLonghiDehumidifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up current environment dehumidifier entity."""

    client = config_entry.runtime_data
    device_info = await fetch_device_info(client)
    device_dsn = await client.get_first_device()
    async_add_entities(
        [
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Current Humidity",
                client.get_current_humidity,
                SensorDeviceClass.HUMIDITY,
                state_class=SensorStateClass.MEASUREMENT,
                unit_of_measurement=PERCENTAGE,
                entity_category=None,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Target Humidity",
                client.get_humidity_setpoint,
                SensorDeviceClass.HUMIDITY,
                state_class=SensorStateClass.MEASUREMENT,
                unit_of_measurement=PERCENTAGE,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Current Speed Raw",
                client.get_current_speed,
                None,
                state_class=SensorStateClass.MEASUREMENT,
                enabled_default=False,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Filter Status",
                get_and_extract_enum_name(client.get_filter_status),
                SensorDeviceClass.ENUM,
                options=[status.name for status in FilterStatus],
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Room Temperature",
                get_temperature_celsius(client.get_room_temp),
                SensorDeviceClass.TEMPERATURE,
                state_class=SensorStateClass.MEASUREMENT,
                unit_of_measurement=UnitOfTemperature.CELSIUS,
                entity_category=None,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Heat Exchanger Temperature",
                get_temperature_celsius(client.get_heat_exchanger_temp),
                SensorDeviceClass.TEMPERATURE,
                state_class=SensorStateClass.MEASUREMENT,
                unit_of_measurement=UnitOfTemperature.CELSIUS,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Device Mode",
                get_and_extract_enum_name(client.get_device_mode),
                SensorDeviceClass.ENUM,
                options=[mode.name for mode in Mode],
                enabled_default=False,
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Device Status",
                client.get_device_status_label,
                SensorDeviceClass.ENUM,
                options=[*(status.name for status in Status), STATUS_ALARM],
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Eco Mode",
                get_and_extract_enum_name(client.get_eco),
                SensorDeviceClass.ENUM,
                options=[status.name for status in OffOnStatus],
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Swing Mode",
                get_and_extract_enum_name(client.get_swing),
                SensorDeviceClass.ENUM,
                options=[status.name for status in OffOnStatus],
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Filter Change Alarm",
                get_and_extract_enum_name(client.get_filter_change_alarm),
                SensorDeviceClass.ENUM,
                options=[status.name for status in OffOnStatus],
            ),
            GenericSensor(
                device_dsn,
                device_info,
                client,
                "Filter Life",
                get_filter_life_days(client.get_filter_life),
                SensorDeviceClass.DURATION,
                state_class=SensorStateClass.MEASUREMENT,
                unit_of_measurement=UnitOfTime.DAYS,
                display_precision=0,
            ),
        ]
    )


def get_and_extract_enum_name(
    get_current_value: Callable[[], Coroutine[Any, Any, Enum | None]],
) -> Callable[[], Coroutine[Any, Any, str | None]]:
    """Wrap a Callable that returns an Awaitable[Enum], and returns a Callable returning an Awaitable[str] with the enum name."""

    async def wrapper() -> str | None:
        mode = await get_current_value()
        return mode.name if mode is not None else None

    return wrapper


class GenericSensor(AuthAvailabilityEntity, SensorEntity):
    """Current environment humidity sensor."""

    _attr_should_poll = True
    _attr_has_entity_name = True

    def __init__(
        self,
        device_dsn: str,
        device_info: DeviceInfo,
        client: APIClient,
        type_name: str,
        get_value: Callable[[], Coroutine[Any, Any, int | float | str | None]],
        device_class: SensorDeviceClass | None,
        state_class: SensorStateClass | None = None,
        unit_of_measurement: str | None = None,
        options: list[str] | None = None,
        entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC,
        *,
        enabled_default: bool = True,
        display_precision: int | None = None,
    ) -> None:
        """Initialize."""
        self.client = client
        self._attr_unique_id = (
            f"{DOMAIN}_{device_dsn}_{re.sub(r'\s+', '_', type_name.lower())}_sensor"
        )
        self._attr_translation_key = re.sub(r"\s+", "_", type_name.lower())
        self._attr_device_info = device_info
        self._get_value = get_value
        self._attr_device_class = device_class
        self._attr_entity_category = entity_category
        self._attr_entity_registry_enabled_default = enabled_default
        self._attr_state_class = state_class
        self._attr_native_unit_of_measurement = unit_of_measurement
        self._attr_suggested_display_precision = display_precision
        self._attr_options = options
        self._poll_generation = 0
        self._completed_poll_generation = 0
        _LOGGER.debug("Initialized sensor")

    async def async_added_to_hass(self) -> None:
        """Call when the entity is added to Home Assistant."""
        await super().async_added_to_hass()
        await self.async_update()

    async def _async_update(self, *, after_action: bool) -> None:
        """Update the sensor's state.

        This method fetches the current humidity from the client and updates the
        sensor's native value with the retrieved humidity. It also logs the current
        humidity value for debugging purposes.

        Returns:
            None

        """
        self._poll_generation += 1
        generation = self._poll_generation
        try:
            value = await self._get_value()
        except Exception as err:  # noqa: BLE001
            self._poll_failed(generation, err, _LOGGER)
            return
        if not self._accept_poll(generation):
            return
        self._attr_native_value = value
        self._attr_available = True
        _LOGGER.debug("Updated sensor")


def get_filter_life_days(
    get_current_value: Callable[[], Coroutine[Any, Any, int | None]],
) -> Callable[[], Coroutine[Any, Any, float | None]]:
    """Convert the API's filter-life duration from minutes to days."""

    async def wrapper() -> float | None:
        minutes = await get_current_value()
        return None if minutes is None else minutes / (24 * 60)

    return wrapper
