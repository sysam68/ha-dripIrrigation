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
from .entity import DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a controller binary sensor."""

    value_fn: Callable[[DripIrrigationController], bool]


DESCRIPTIONS = (
    DripIrrigationBinarySensorDescription(
        key="pump_active",
        translation_key="pump_active",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda controller: controller.pump_is_on,
    ),
    DripIrrigationBinarySensorDescription(
        key="low_water_alert",
        translation_key="low_water_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda controller: controller.low_water_alert,
    ),
    DripIrrigationBinarySensorDescription(
        key="irrigation_locked",
        translation_key="irrigation_locked",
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
        DripIrrigationBinarySensor(entry, entry.runtime_data, description)
        for description in DESCRIPTIONS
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
