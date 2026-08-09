"""Number entities for Drip Irrigation."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.const import (
    PERCENTAGE,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .entity import DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationNumberDescription(NumberEntityDescription):
    """Describe a controller number."""

    initial: float


DESCRIPTIONS = (
    DripIrrigationNumberDescription(
        key="low_moisture_threshold",
        translation_key="low_moisture_threshold",
        native_min_value=10,
        native_max_value=50,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=30,
    ),
    DripIrrigationNumberDescription(
        key="high_moisture_threshold",
        translation_key="high_moisture_threshold",
        native_min_value=30,
        native_max_value=80,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=50,
    ),
    DripIrrigationNumberDescription(
        key="flowerbox_volume",
        translation_key="flowerbox_volume",
        native_min_value=10,
        native_max_value=500,
        native_step=1,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        initial=116,
    ),
    DripIrrigationNumberDescription(
        key="dripper_flow_rate",
        translation_key="dripper_flow_rate",
        native_min_value=0.1,
        native_max_value=5,
        native_step=0.1,
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_HOUR,
        initial=2.5,
    ),
    DripIrrigationNumberDescription(
        key="drippers_per_flowerbox",
        translation_key="drippers_per_flowerbox",
        native_min_value=1,
        native_max_value=10,
        native_step=1,
        initial=3,
    ),
    DripIrrigationNumberDescription(
        key="water_capacity",
        translation_key="water_capacity",
        native_min_value=0,
        native_max_value=500,
        native_step=10,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        initial=200,
    ),
    DripIrrigationNumberDescription(
        key="water_remaining",
        translation_key="water_remaining",
        native_min_value=0,
        native_max_value=500,
        native_step=0.1,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        initial=200,
    ),
    DripIrrigationNumberDescription(
        key="refill_threshold",
        translation_key="refill_threshold",
        native_min_value=10,
        native_max_value=50,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=30,
    ),
    DripIrrigationNumberDescription(
        key="stop_threshold",
        translation_key="stop_threshold",
        native_min_value=5,
        native_max_value=30,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=10,
    ),
    DripIrrigationNumberDescription(
        key="flow_rate",
        translation_key="flow_rate",
        native_min_value=1,
        native_max_value=100,
        native_step=0.5,
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_HOUR,
        initial=32.5,
    ),
    DripIrrigationNumberDescription(
        key="learned_duration",
        translation_key="learned_duration",
        native_min_value=2,
        native_max_value=30,
        native_step=0.1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        initial=10,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up controller numbers."""
    async_add_entities(
        DripIrrigationNumber(entry, entry.runtime_data, description)
        for description in DESCRIPTIONS
    )


class DripIrrigationNumber(DripIrrigationEntity, NumberEntity):
    """Editable controller setting."""

    entity_description: DripIrrigationNumberDescription

    def __init__(self, entry, controller, description) -> None:
        """Initialize the number."""
        self.entity_description = description
        super().__init__(entry, controller, description.key)

    @property
    def native_value(self) -> float:
        """Return the current value."""
        return self.controller.values[self.entity_description.key]

    async def async_set_native_value(self, value: float) -> None:
        """Set a controller value."""
        self.controller.set_value(self.entity_description.key, value)
