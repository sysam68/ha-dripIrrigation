"""Drip Irrigation integration."""

from __future__ import annotations

from types import MappingProxyType

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, PLATFORMS
from .controller import DripIrrigationController

type DripIrrigationConfigEntry = ConfigEntry[DripIrrigationController]


async def async_setup_entry(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> bool:
    """Set up Drip Irrigation from a config entry."""
    controller = DripIrrigationController(hass, entry)
    await controller.async_setup()
    entry.runtime_data = controller
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    _remove_legacy_editable_entities(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_legacy_editable_entities(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> None:
    """Remove obsolete editable entities replaced by read-only sensors."""
    registry = er.async_get(hass)
    for key in ("water_remaining", "flow_rate"):
        if entity_id := registry.async_get_entity_id(
            "number", DOMAIN, f"{entry.entry_id}_{key}"
        ):
            registry.async_remove(entity_id)


async def _async_entry_updated(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> None:
    """Reload changes and restore custom plants that are still referenced."""
    if entry.runtime_data.restore_used_plant_profiles():
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant, entry: DripIrrigationConfigEntry
) -> bool:
    """Unload a config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_shutdown()
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate the original single-bed configuration to a bed subentry."""
    if entry.version >= 3:
        return True
    from .catalog import configured_drippers
    from .const import (
        CONF_CUSTOM_FLOW,
        CONF_DRIPPER_COUNT,
        CONF_DRIPPER_PROFILE,
        CONF_DRIPPERS,
        CONF_FORECAST_RAIN_THRESHOLD,
        CONF_LOCAL_RAIN_THRESHOLD,
        CONF_MINIMUM_INTERVAL_HOURS,
        CONF_PLANTS,
        CONF_PRIORITY,
        CONF_RAIN_COOLDOWN_HOURS,
        CONF_RETENTION,
        CONF_SOIL_SENSOR,
        CONF_SUBSTRATE_VOLUME,
        CONF_WINDOW_END,
        CONF_WINDOW_START,
        SUBENTRY_BED,
    )

    data = dict(entry.data)
    if entry.version < 2 and (soil_sensor := data.pop(CONF_SOIL_SENSOR, None)):
        subentry = ConfigSubentry(
            subentry_type=SUBENTRY_BED,
            unique_id="legacy_main_bed",
            title="Bac principal",
            data=MappingProxyType(
                {
                    "name": "Bac principal",
                    CONF_SOIL_SENSOR: soil_sensor,
                    CONF_PLANTS: ["euonymus_japonicus"],
                    CONF_SUBSTRATE_VOLUME: 116,
                    CONF_RETENTION: 0.5,
                    CONF_DRIPPER_PROFILE: "gardena_inline_2",
                    CONF_DRIPPER_COUNT: 3,
                    CONF_PRIORITY: 1.0,
                }
            ),
        )
        hass.config_entries.async_add_subentry(entry, subentry)
    if entry.version < 2:
        data.update(
            {
                CONF_WINDOW_START: "05:00:00",
                CONF_WINDOW_END: "08:00:00",
                CONF_MINIMUM_INTERVAL_HOURS: 12,
                CONF_FORECAST_RAIN_THRESHOLD: 5,
                CONF_LOCAL_RAIN_THRESHOLD: 0.1,
                CONF_RAIN_COOLDOWN_HOURS: 12,
            }
        )

    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_BED or CONF_DRIPPERS in subentry.data:
            continue
        bed_data = dict(subentry.data)
        bed_data[CONF_DRIPPERS] = configured_drippers(bed_data)
        for key in (CONF_DRIPPER_PROFILE, CONF_DRIPPER_COUNT, CONF_CUSTOM_FLOW):
            bed_data.pop(key, None)
        hass.config_entries.async_update_subentry(entry, subentry, data=bed_data)

    hass.config_entries.async_update_entry(entry, data=data, version=3)
    return True
