"""Shared entities for Drip Irrigation."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import DripIrrigationConfigEntry
from .const import DEFAULT_NAME, DOMAIN
from .controller import DripIrrigationController


class DripIrrigationEntity(Entity):
    """Base class for controller entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        entry: DripIrrigationConfigEntry,
        controller: DripIrrigationController,
        key: str,
    ) -> None:
        """Initialize an entity."""
        self.controller = controller
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title or DEFAULT_NAME,
            manufacturer="sysam68",
            model="Virtual drip irrigation controller",
            configuration_url="https://github.com/sysam68/ha-dripIrrigation",
        )

    async def async_added_to_hass(self) -> None:
        """Register for controller updates."""
        self.async_on_remove(
            self.controller.async_add_listener(self.async_write_ha_state)
        )
