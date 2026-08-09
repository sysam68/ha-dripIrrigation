"""Time entity for Drip Irrigation."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .entity import DripIrrigationEntity


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the scheduled start time."""
    async_add_entities((DripIrrigationStartTime(entry),))


class DripIrrigationStartTime(DripIrrigationEntity, TimeEntity):
    """Daily automatic start time."""

    entity_description = TimeEntityDescription(
        key="start_time",
        translation_key="start_time",
        entity_category=EntityCategory.CONFIG,
    )

    def __init__(self, entry: DripIrrigationConfigEntry) -> None:
        """Initialize the time entity."""
        super().__init__(entry, entry.runtime_data, self.entity_description.key)

    @property
    def native_value(self) -> time:
        """Return the scheduled start time."""
        return self.controller.start_time

    async def async_set_value(self, value: time) -> None:
        """Set the scheduled start time."""
        self.controller.set_start_time(value)
