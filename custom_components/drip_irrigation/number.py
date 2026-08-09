"""Number entities for Drip Irrigation."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.const import PERCENTAGE, UnitOfVolume, UnitOfVolumeFlowRate
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .entity import DripIrrigationEntity


@dataclass(frozen=True, kw_only=True)
class DripIrrigationNumberDescription(NumberEntityDescription):
    """Describe a controller number."""

    initial: float


DESCRIPTIONS = (
    DripIrrigationNumberDescription(
        key="water_capacity",
        translation_key="water_capacity",
        icon="mdi:storage-tank",
        native_min_value=0,
        native_max_value=500,
        native_step=10,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        initial=200,
    ),
    DripIrrigationNumberDescription(
        key="water_remaining",
        translation_key="water_remaining",
        icon="mdi:cup-water",
        native_min_value=0,
        native_max_value=500,
        native_step=0.1,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        initial=200,
    ),
    DripIrrigationNumberDescription(
        key="refill_threshold",
        translation_key="refill_threshold",
        icon="mdi:water-plus-outline",
        native_min_value=10,
        native_max_value=50,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=30,
    ),
    DripIrrigationNumberDescription(
        key="stop_threshold",
        translation_key="stop_threshold",
        icon="mdi:water-off-outline",
        native_min_value=5,
        native_max_value=30,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        initial=10,
    ),
    DripIrrigationNumberDescription(
        key="flow_rate",
        translation_key="flow_rate",
        icon="mdi:pump",
        native_min_value=1,
        native_max_value=100,
        native_step=0.5,
        native_unit_of_measurement=UnitOfVolumeFlowRate.LITERS_PER_HOUR,
        initial=32.5,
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
