"""Drip Irrigation integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .controller import DripIrrigationController

type DripIrrigationConfigEntry = ConfigEntry[DripIrrigationController]


async def async_setup_entry(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> bool:
    """Set up Drip Irrigation from a config entry."""
    controller = DripIrrigationController(hass, entry)
    await controller.async_setup()
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> bool:
    """Unload a config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_shutdown()
    return True
