"""Config flow for Drip Irrigation."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
)

from .const import (
    CONF_PUMP_SWITCH,
    CONF_SOIL_SENSOR,
    CONF_WEATHER_ENTITY,
    DEFAULT_NAME,
    DOMAIN,
)


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Build the configuration schema."""
    defaults = defaults or {}
    soil_key = (
        vol.Required(CONF_SOIL_SENSOR, default=defaults[CONF_SOIL_SENSOR])
        if defaults.get(CONF_SOIL_SENSOR)
        else vol.Required(CONF_SOIL_SENSOR)
    )
    pump_key = (
        vol.Required(CONF_PUMP_SWITCH, default=defaults[CONF_PUMP_SWITCH])
        if defaults.get(CONF_PUMP_SWITCH)
        else vol.Required(CONF_PUMP_SWITCH)
    )
    weather_key = (
        vol.Optional(CONF_WEATHER_ENTITY, default=defaults[CONF_WEATHER_ENTITY])
        if defaults.get(CONF_WEATHER_ENTITY)
        else vol.Optional(CONF_WEATHER_ENTITY)
    )
    return vol.Schema(
        {
            soil_key: EntitySelector(EntitySelectorConfig(domain="sensor")),
            pump_key: EntitySelector(EntitySelectorConfig(domain="switch")),
            weather_key: EntitySelector(EntitySelectorConfig(domain="weather")),
        }
    )


class DripIrrigationConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the Drip Irrigation configuration flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure the controller."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=DEFAULT_NAME, data=user_input)

        return self.async_show_form(step_id="user", data_schema=_schema())

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Reconfigure source entities."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure", data_schema=_schema(dict(entry.data))
        )
