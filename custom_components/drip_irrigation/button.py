"""Button entities for Drip Irrigation."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .entity import DripIrrigationEntity

DESCRIPTIONS = (
    ButtonEntityDescription(
        key="test_cycle", translation_key="test_cycle", icon="mdi:timer-play-outline"
    ),
    ButtonEntityDescription(
        key="reset_water_level",
        translation_key="reset_water_level",
        icon="mdi:water-sync",
    ),
    ButtonEntityDescription(
        key="reset_daily_counters",
        translation_key="reset_daily_counters",
        icon="mdi:counter",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up controller buttons."""
    async_add_entities(
        DripIrrigationButton(entry, description) for description in DESCRIPTIONS
    )


class DripIrrigationButton(DripIrrigationEntity, ButtonEntity):
    """Controller command button."""

    def __init__(self, entry, description) -> None:
        """Initialize the button."""
        self.entity_description = description
        super().__init__(entry, entry.runtime_data, description.key)

    async def async_press(self) -> None:
        """Execute the selected command."""
        match self.entity_description.key:
            case "test_cycle":
                await self.controller.async_test_cycle()
            case "reset_water_level":
                self.controller.reset_water_level()
            case "reset_daily_counters":
                self.controller.reset_daily_counters()
