"""Switch entities for Drip Irrigation."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DripIrrigationConfigEntry
from .entity import DripIrrigationEntity


async def async_setup_entry(
    hass,
    entry: DripIrrigationConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up controller switches."""
    async_add_entities(
        (
            DripIrrigationAutomaticMode(entry),
            DripIrrigationManualCommand(entry),
        )
    )


class DripIrrigationAutomaticMode(DripIrrigationEntity, SwitchEntity):
    """Automatic irrigation mode."""

    entity_description = SwitchEntityDescription(
        key="automatic_mode",
        translation_key="automatic_mode",
        icon="mdi:calendar-sync",
        entity_category=EntityCategory.CONFIG,
    )

    def __init__(self, entry: DripIrrigationConfigEntry) -> None:
        """Initialize the switch."""
        super().__init__(entry, entry.runtime_data, self.entity_description.key)

    @property
    def is_on(self) -> bool:
        """Return whether automatic mode is enabled."""
        return self.controller.automatic_mode

    async def async_turn_on(self, **kwargs) -> None:
        """Enable automatic mode."""
        await self.controller.async_set_automatic_mode(True)

    async def async_turn_off(self, **kwargs) -> None:
        """Enable manual mode."""
        await self.controller.async_set_automatic_mode(False)


class DripIrrigationManualCommand(DripIrrigationEntity, SwitchEntity):
    """Manual pump command."""

    entity_description = SwitchEntityDescription(
        key="manual_command",
        translation_key="manual_command",
        icon="mdi:water-pump",
    )

    def __init__(self, entry: DripIrrigationConfigEntry) -> None:
        """Initialize the switch."""
        super().__init__(entry, entry.runtime_data, self.entity_description.key)

    @property
    def is_on(self) -> bool:
        """Return whether the configured pump is on in manual mode."""
        return not self.controller.automatic_mode and self.controller.pump_is_on

    async def async_turn_on(self, **kwargs) -> None:
        """Start manual irrigation."""
        if not self.controller.automatic_mode:
            await self.controller.async_start()

    async def async_turn_off(self, **kwargs) -> None:
        """Stop irrigation."""
        await self.controller.async_stop()
