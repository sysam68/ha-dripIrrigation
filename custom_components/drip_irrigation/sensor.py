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
from homeassistant.const import (
    PERCENTAGE,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .controller import DripIrrigationController
from .entity import DripIrrigationBedEntity, DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationSensorDescription(SensorEntityDescription):
    """Describe a controller sensor."""

    value_fn: Callable[[DripIrrigationController], object]


DESCRIPTIONS = (
    DripIrrigationSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        icon="mdi:thermometer",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.external_temperature,
    ),
    DripIrrigationSensorDescription(
        key="global_duration",
        translation_key="global_duration",
        icon="mdi:timer-sand",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        value_fn=lambda controller: controller.global_duration,
    ),
    DripIrrigationSensorDescription(
        key="next_irrigation",
        translation_key="next_irrigation",
        icon="mdi:calendar-clock",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda controller: controller.next_irrigation()[0],
    ),
    DripIrrigationSensorDescription(
        key="next_irrigation_reason",
        translation_key="next_irrigation_reason",
        icon="mdi:calendar-question",
        device_class=SensorDeviceClass.ENUM,
        options=(
            "scheduled",
            "outside_window",
            "minimum_interval",
            "rain_cooldown",
            "automatic_mode_off",
            "reservoir_low",
            "pump_unavailable",
            "local_rain",
            "forecast_rain",
            "data_unavailable",
            "incompatible_plants",
            "no_water_needed",
            "irrigation_active",
        ),
        value_fn=lambda controller: controller.next_irrigation()[1],
    ),
    DripIrrigationSensorDescription(
        key="water_remaining",
        translation_key="water_remaining",
        icon="mdi:cup-water",
        native_unit_of_measurement=UnitOfVolume.LITERS,
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: round(controller.values["water_remaining"], 2),
    ),
    DripIrrigationSensorDescription(
        key="flow_rate",
        translation_key="flow_rate",
        icon="mdi:pipe-valve",
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_HOUR,
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.total_network_flow,
    ),
    DripIrrigationSensorDescription(
        key="water_remaining_percentage",
        translation_key="water_remaining_percentage",
        icon="mdi:water-percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda controller: controller.water_remaining_percentage,
    ),
    DripIrrigationSensorDescription(
        key="required_duration",
        translation_key="required_duration",
        icon="mdi:timer-outline",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        value_fn=lambda controller: controller.values["required_duration"],
    ),
    DripIrrigationSensorDescription(
        key="remaining_duration",
        translation_key="remaining_duration",
        icon="mdi:timer-sand",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        value_fn=lambda controller: controller.values["remaining_duration"],
    ),
    DripIrrigationSensorDescription(
        key="daily_water_consumption",
        translation_key="daily_water_consumption",
        icon="mdi:water",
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
        icon="mdi:clock-check-outline",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda controller: controller.values["daily_effective_duration"],
    ),
    DripIrrigationSensorDescription(
        key="daily_cycle_count",
        translation_key="daily_cycle_count",
        icon="mdi:counter",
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
        [
            DripIrrigationSensor(entry, entry.runtime_data, description)
            for description in DESCRIPTIONS
        ]
        + [
            DripIrrigationBedSensor(entry, entry.runtime_data, bed, key)
            for bed in entry.runtime_data.beds.values()
            for key in BED_SENSOR_KEYS
        ]
    )


class DripIrrigationSensor(DripIrrigationEntity, SensorEntity):
    """Controller sensor."""

    entity_description: DripIrrigationSensorDescription

    def __init__(self, entry, controller, description) -> None:
        """Initialize the sensor."""
        self.entity_description = description
        super().__init__(entry, controller, description.key)

    @property
    def native_value(self) -> object:
        """Return the current value."""
        return self.entity_description.value_fn(self.controller)


BED_SENSOR_KEYS = (
    "soil_moisture",
    "moisture_source",
    "target_minimum",
    "target_ideal",
    "target_maximum",
    "deficit",
    "flow",
    "water_required",
    "duration",
    "status",
)

BED_SENSOR_ICONS = {
    "soil_moisture": "mdi:water-percent",
    "moisture_source": "mdi:water-sync",
    "target_minimum": "mdi:water-minus-outline",
    "target_ideal": "mdi:water-check-outline",
    "target_maximum": "mdi:water-plus-outline",
    "deficit": "mdi:water-alert-outline",
    "flow": "mdi:water-pump",
    "water_required": "mdi:cup-water",
    "duration": "mdi:timer-outline",
    "status": "mdi:sprout",
}


class DripIrrigationBedSensor(DripIrrigationBedEntity, SensorEntity):
    """Calculated sensor for one planting bed."""

    def __init__(self, entry, controller, bed, key: str) -> None:
        super().__init__(entry, controller, bed, key)
        self._key = key
        self._attr_translation_key = f"bed_{key}"
        self._attr_icon = BED_SENSOR_ICONS[key]
        if key in {
            "soil_moisture",
            "target_minimum",
            "target_ideal",
            "target_maximum",
            "deficit",
        }:
            self._attr_native_unit_of_measurement = PERCENTAGE
        elif key == "moisture_source":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = (
                "measured",
                "nominal",
                "fallback",
                "unavailable",
            )
        elif key == "flow":
            self._attr_native_unit_of_measurement = "L/h"
        elif key == "water_required":
            self._attr_native_unit_of_measurement = UnitOfVolume.LITERS
        elif key == "duration":
            self._attr_native_unit_of_measurement = UnitOfTime.MINUTES

    @property
    def native_value(self):
        demand = self.controller.bed_demand(self.bed)
        return {
            "soil_moisture": self.controller.bed_moisture(self.bed),
            "moisture_source": self.controller.bed_moisture_source(self.bed),
            "target_minimum": demand.target_minimum,
            "target_ideal": demand.target_ideal,
            "target_maximum": demand.target_maximum,
            "deficit": demand.deficit,
            "flow": demand.flow_lph,
            "water_required": demand.water_liters,
            "duration": demand.duration_minutes,
            "status": demand.status,
        }[self._key]
