"""Binary sensor entities for Drip Irrigation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .controller import DripIrrigationController
from .entity import DripIrrigationBedEntity, DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a controller binary sensor."""

    value_fn: Callable[[DripIrrigationController], bool]


DESCRIPTIONS = (
    DripIrrigationBinarySensorDescription(
        key="pump_active",
        translation_key="pump_active",
        icon="mdi:water-pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda controller: controller.pump_is_on,
    ),
    DripIrrigationBinarySensorDescription(
        key="local_rain",
        translation_key="local_rain",
        icon="mdi:weather-rainy",
        device_class=BinarySensorDeviceClass.MOISTURE,
        value_fn=lambda controller: controller.local_rain,
    ),
    DripIrrigationBinarySensorDescription(
        key="rain_blocked",
        translation_key="rain_blocked",
        icon="mdi:weather-pouring",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda controller: controller.rain_blocked,
    ),
    DripIrrigationBinarySensorDescription(
        key="low_water_alert",
        translation_key="low_water_alert",
        icon="mdi:cup-water",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda controller: controller.low_water_alert,
    ),
    DripIrrigationBinarySensorDescription(
        key="irrigation_locked",
        translation_key="irrigation_locked",
        icon="mdi:lock-alert-outline",
        device_class=BinarySensorDeviceClass.LOCK,
        value_fn=lambda controller: not controller.unlocked,
    ),
)


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up controller binary sensors."""
    async_add_entities(
        [
            DripIrrigationBinarySensor(entry, entry.runtime_data, description)
            for description in DESCRIPTIONS
        ]
        + [
            entity_type(entry, entry.runtime_data, bed)
            for bed in entry.runtime_data.beds.values()
            for entity_type in (
                DripIrrigationBedCompatibility,
                DripIrrigationBedUnderServed,
                DripIrrigationBedOverwateringRisk,
            )
        ]
    )


class DripIrrigationBinarySensor(DripIrrigationEntity, BinarySensorEntity):
    """Controller binary sensor."""

    entity_description: DripIrrigationBinarySensorDescription

    def __init__(self, entry, controller, description) -> None:
        """Initialize the sensor."""
        self.entity_description = description
        super().__init__(entry, controller, description.key)

    @property
    def is_on(self) -> bool:
        """Return the current state."""
        return self.entity_description.value_fn(self.controller)


class DripIrrigationBedCompatibility(DripIrrigationBedEntity, BinarySensorEntity):
    """Report incompatible plant moisture ranges."""

    _attr_translation_key = "bed_incompatible"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:sprout-off-outline"

    def __init__(self, entry, controller, bed) -> None:
        super().__init__(entry, controller, bed, "incompatible")

    @property
    def is_on(self) -> bool:
        return not self.controller.bed_demand(self.bed).compatible


class DripIrrigationBedUnderServed(DripIrrigationBedEntity, BinarySensorEntity):
    """Report a bed underserved by the shared-circuit compromise."""

    _attr_translation_key = "bed_under_served"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:water-minus-outline"

    def __init__(self, entry, controller, bed) -> None:
        super().__init__(entry, controller, bed, "under_served")

    @property
    def is_on(self) -> bool:
        return self.controller.bed_under_served(self.bed)


class DripIrrigationBedOverwateringRisk(DripIrrigationBedEntity, BinarySensorEntity):
    """Report a bed at risk of overwatering from the global duration."""

    _attr_translation_key = "bed_overwatering_risk"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:water-plus-outline"

    def __init__(self, entry, controller, bed) -> None:
        super().__init__(entry, controller, bed, "overwatering_risk")

    @property
    def is_on(self) -> bool:
        return self.controller.bed_overwatering_risk(self.bed)
