"""Sensor entities for Drip Irrigation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature, UnitOfTime, UnitOfVolume
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .controller import DripIrrigationController
from .entity import DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationSensorDescription(SensorEntityDescription):
    """Describe a controller sensor."""

    value_fn: Callable[[DripIrrigationController], float | None]


DESCRIPTIONS = (
    DripIrrigationSensorDescription(
        key="soil_moisture",
        translation_key="soil_moisture",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.MOISTURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.soil_moisture,
    ),
    DripIrrigationSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.external_temperature,
    ),
    DripIrrigationSensorDescription(
        key="water_remaining_percentage",
        translation_key="water_remaining_percentage",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.water_remaining_percentage,
    ),
    DripIrrigationSensorDescription(
        key="required_duration",
        translation_key="required_duration",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        value_fn=lambda controller: controller.values["required_duration"],
    ),
    DripIrrigationSensorDescription(
        key="remaining_duration",
        translation_key="remaining_duration",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        value_fn=lambda controller: controller.values["remaining_duration"],
    ),
    DripIrrigationSensorDescription(
        key="daily_water_consumption",
        translation_key="daily_water_consumption",
        native_unit_of_measurement=UnitOfVolume.LITERS,
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda controller: round(
            controller.values["daily_water_consumption"], 2
        ),
    ),
    DripIrrigationSensorDescription(
        key="daily_effective_duration",
        translation_key="daily_effective_duration",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda controller: controller.values["daily_effective_duration"],
    ),
    DripIrrigationSensorDescription(
        key="daily_cycle_count",
        translation_key="daily_cycle_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda controller: controller.values["daily_cycle_count"],
    ),
)


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up controller sensors."""
    async_add_entities(
        DripIrrigationSensor(entry, entry.runtime_data, description)
        for description in DESCRIPTIONS
    )


class DripIrrigationSensor(DripIrrigationEntity, SensorEntity):
    """Controller sensor."""

    entity_description: DripIrrigationSensorDescription

    def __init__(self, entry, controller, description) -> None:
        """Initialize the sensor."""
        self.entity_description = description
        super().__init__(entry, controller, description.key)

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        return self.entity_description.value_fn(self.controller)
