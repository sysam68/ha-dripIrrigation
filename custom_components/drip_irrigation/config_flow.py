"""Config and subentry flows for Drip Irrigation."""

from __future__ import annotations

from typing import Any, override
from uuid import uuid4

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TimeSelector,
)

from .catalog import configured_drippers, load_dripper_catalog, load_plant_catalog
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
    CONF_PUMP_SWITCH,
    CONF_RAIN_COOLDOWN_HOURS,
    CONF_RAIN_SENSOR,
    CONF_RETENTION,
    CONF_SENSOR_FALLBACK_HOURS,
    CONF_SOIL_SENSOR,
    CONF_SUBSTRATE_VOLUME,
    CONF_TARGET_IDEAL,
    CONF_TARGET_MAXIMUM,
    CONF_TARGET_MINIMUM,
    CONF_USE_SOIL_SENSOR,
    CONF_VALVE_ENTITY,
    CONF_WEATHER_ENTITY,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULT_NAME,
    DOMAIN,
    SUBENTRY_BED,
    SUBENTRY_PLANT_PROFILE,
)


def _main_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}

    def optional_entity(key: str, domains: list[str]):
        marker = (
            vol.Optional(key, default=defaults[key])
            if defaults.get(key)
            else vol.Optional(key)
        )
        return marker, EntitySelector(EntitySelectorConfig(domain=domains))

    schema: dict[Any, Any] = {
        vol.Required(
            CONF_PUMP_SWITCH,
            default=defaults.get(
                CONF_PUMP_SWITCH, "switch.shellyoutdoorsg3_e4b063ffae7c"
            ),
        ): EntitySelector(EntitySelectorConfig(domain="switch")),
        vol.Required(
            CONF_WINDOW_START, default=defaults.get(CONF_WINDOW_START, "05:00:00")
        ): TimeSelector(),
        vol.Required(
            CONF_WINDOW_END, default=defaults.get(CONF_WINDOW_END, "08:00:00")
        ): TimeSelector(),
        vol.Required(
            CONF_MINIMUM_INTERVAL_HOURS,
            default=defaults.get(CONF_MINIMUM_INTERVAL_HOURS, 12),
        ): NumberSelector(NumberSelectorConfig(min=1, max=72, step=1)),
        vol.Required(
            CONF_FORECAST_RAIN_THRESHOLD,
            default=defaults.get(CONF_FORECAST_RAIN_THRESHOLD, 5.0),
        ): NumberSelector(NumberSelectorConfig(min=0, max=50, step=0.5)),
        vol.Required(
            CONF_LOCAL_RAIN_THRESHOLD,
            default=defaults.get(CONF_LOCAL_RAIN_THRESHOLD, 0.1),
        ): NumberSelector(NumberSelectorConfig(min=0, max=50, step=0.1)),
        vol.Required(
            CONF_RAIN_COOLDOWN_HOURS, default=defaults.get(CONF_RAIN_COOLDOWN_HOURS, 12)
        ): NumberSelector(NumberSelectorConfig(min=0, max=72, step=1)),
        vol.Required(
            CONF_SENSOR_FALLBACK_HOURS,
            default=defaults.get(CONF_SENSOR_FALLBACK_HOURS, 12),
        ): NumberSelector(NumberSelectorConfig(min=1, max=72, step=1)),
    }
    schema.update(
        [
            optional_entity(CONF_WEATHER_ENTITY, ["weather"]),
            optional_entity(CONF_RAIN_SENSOR, ["binary_sensor", "sensor"]),
        ]
    )
    return vol.Schema(schema)


class DripIrrigationConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle controller setup."""

    VERSION = 3

    async def async_step_user(self, user_input=None) -> FlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=DEFAULT_NAME, data=user_input)
        return self.async_show_form(step_id="user", data_schema=_main_schema())

    async def async_step_reconfigure(self, user_input=None) -> FlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure", data_schema=_main_schema(dict(entry.data))
        )

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {
            SUBENTRY_BED: BedSubentryFlow,
            SUBENTRY_PLANT_PROFILE: PlantSubentryFlow,
        }


class BedSubentryFlow(ConfigSubentryFlow):
    """Add and edit planting beds."""

    def _schema(self, defaults: dict[str, Any] | None = None) -> vol.Schema:
        defaults = defaults or {}

        def optional_number(key: str):
            return (
                vol.Optional(key, default=defaults[key])
                if defaults.get(key) is not None
                else vol.Optional(key)
            )

        soil_marker = (
            vol.Optional(CONF_SOIL_SENSOR, default=defaults[CONF_SOIL_SENSOR])
            if defaults.get(CONF_SOIL_SENSOR)
            else vol.Optional(CONF_SOIL_SENSOR)
        )
        valve_marker = (
            vol.Optional(CONF_VALVE_ENTITY, default=defaults[CONF_VALVE_ENTITY])
            if defaults.get(CONF_VALVE_ENTITY)
            else vol.Optional(CONF_VALVE_ENTITY)
        )
        entry = self._get_entry()
        plants = load_plant_catalog()
        for subentry in entry.subentries.values():
            if subentry.subentry_type == SUBENTRY_PLANT_PROFILE:
                plants[subentry.unique_id or subentry.subentry_id] = None
        plant_options = [
            {
                "value": key,
                "label": value.common_name.get("fr", key)
                if value
                else next(
                    (
                        item.title
                        for item in entry.subentries.values()
                        if item.unique_id == key
                    ),
                    key,
                ),
            }
            for key, value in plants.items()
        ]
        return vol.Schema(
            {
                vol.Required(
                    "name", default=defaults.get("name", "Bac")
                ): TextSelector(),
                vol.Required(
                    CONF_USE_SOIL_SENSOR,
                    default=defaults.get(
                        CONF_USE_SOIL_SENSOR, bool(defaults.get(CONF_SOIL_SENSOR))
                    ),
                ): BooleanSelector(),
                soil_marker: EntitySelector(EntitySelectorConfig(domain="sensor")),
                vol.Required(
                    CONF_PLANTS, default=defaults.get(CONF_PLANTS, [])
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=plant_options, multiple=True, sort=True
                    )
                ),
                vol.Required(
                    CONF_SUBSTRATE_VOLUME,
                    default=defaults.get(CONF_SUBSTRATE_VOLUME, 50),
                ): NumberSelector(NumberSelectorConfig(min=1, max=1000, step=1)),
                vol.Required(
                    CONF_RETENTION, default=defaults.get(CONF_RETENTION, 0.5)
                ): NumberSelector(NumberSelectorConfig(min=0.1, max=1.5, step=0.1)),
                vol.Required(
                    CONF_PRIORITY, default=defaults.get(CONF_PRIORITY, 1.0)
                ): NumberSelector(NumberSelectorConfig(min=0.5, max=2, step=0.1)),
                optional_number(CONF_TARGET_MINIMUM): NumberSelector(
                    NumberSelectorConfig(min=0, max=100, step=1)
                ),
                optional_number(CONF_TARGET_IDEAL): NumberSelector(
                    NumberSelectorConfig(min=0, max=100, step=1)
                ),
                optional_number(CONF_TARGET_MAXIMUM): NumberSelector(
                    NumberSelectorConfig(min=0, max=100, step=1)
                ),
                valve_marker: EntitySelector(
                    EntitySelectorConfig(domain=["switch", "valve"])
                ),
            }
        )

    def _dripper_schema(
        self, defaults: dict[str, Any] | None = None, *, has_more: bool = False
    ) -> vol.Schema:
        """Build one repeatable dripper-row form."""
        defaults = defaults or {}
        language = self.hass.config.language
        options = [
            {
                "value": profile.id,
                "label": profile.name.get(language, profile.name["en"]),
            }
            for profile in load_dripper_catalog().values()
        ]
        return vol.Schema(
            {
                vol.Required(
                    CONF_DRIPPER_PROFILE,
                    default=defaults.get(CONF_DRIPPER_PROFILE, "gardena_inline_2"),
                ): SelectSelector(SelectSelectorConfig(options=options)),
                vol.Required(
                    CONF_DRIPPER_COUNT, default=defaults.get(CONF_DRIPPER_COUNT, 2)
                ): NumberSelector(NumberSelectorConfig(min=1, max=50, step=1)),
                vol.Required(
                    CONF_CUSTOM_FLOW, default=defaults.get(CONF_CUSTOM_FLOW, 2.0)
                ): NumberSelector(NumberSelectorConfig(min=0.1, max=40, step=0.1)),
                vol.Required("add_another", default=has_more): BooleanSelector(),
            }
        )

    def _start_dripper_rows(
        self, bed_data: dict[str, Any], existing: list[dict[str, Any]]
    ) -> None:
        """Prepare the repeatable dripper step."""
        self._bed_data = dict(bed_data)
        self._existing_drippers = existing
        self._new_drippers: list[dict[str, Any]] = []
        self._dripper_index = 0

    async def async_step_dripper(self, user_input=None) -> SubentryFlowResult:
        """Add one dripper type and optionally continue the list."""
        if user_input is not None:
            row = dict(user_input)
            add_another = bool(row.pop("add_another"))
            self._new_drippers.append(row)
            self._dripper_index += 1
            if add_another:
                return await self.async_step_dripper()

            data = dict(self._bed_data)
            for key in (CONF_DRIPPER_PROFILE, CONF_DRIPPER_COUNT, CONF_CUSTOM_FLOW):
                data.pop(key, None)
            data[CONF_DRIPPERS] = self._new_drippers
            if hasattr(self, "_target_subentry"):
                entry = self._get_entry()
                return self.async_update_and_abort(
                    entry,
                    self._target_subentry,
                    title=data["name"],
                    data=data,
                )
            uid = uuid4().hex
            return self.async_create_entry(title=data["name"], unique_id=uid, data=data)

        defaults = (
            self._existing_drippers[self._dripper_index]
            if self._dripper_index < len(self._existing_drippers)
            else None
        )
        return self.async_show_form(
            step_id="dripper",
            data_schema=self._dripper_schema(
                defaults,
                has_more=self._dripper_index + 1 < len(self._existing_drippers),
            ),
        )

    async def async_step_user(self, user_input=None) -> SubentryFlowResult:
        if user_input is not None:
            user_input = _normalize_bed_input(user_input)
            if error := _bed_error(user_input):
                return self.async_show_form(
                    step_id="user",
                    data_schema=self._schema(user_input),
                    errors={"base": error},
                )
            self._start_dripper_rows(user_input, [])
            return await self.async_step_dripper()
        return self.async_show_form(step_id="user", data_schema=self._schema())

    async def async_step_reconfigure(self, user_input=None) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            user_input = _normalize_bed_input(user_input)
            if error := _bed_error(user_input):
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=self._schema(user_input),
                    errors={"base": error},
                )
            self._target_subentry = subentry
            self._start_dripper_rows(
                user_input, configured_drippers(dict(subentry.data))
            )
            return await self.async_step_dripper()
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._schema(dict(subentry.data))
        )


def _bed_error(data: dict[str, Any]) -> str | None:
    """Validate optional moisture target overrides."""
    if data.get(CONF_USE_SOIL_SENSOR) and not data.get(CONF_SOIL_SENSOR):
        return "moisture_sensor_required"
    keys = (CONF_TARGET_MINIMUM, CONF_TARGET_IDEAL, CONF_TARGET_MAXIMUM)
    values = [data.get(key) for key in keys]
    configured = [value is not None for value in values]
    if any(configured) and not all(configured):
        return "incomplete_moisture_range"
    if all(configured) and not values[0] < values[1] < values[2]:
        return "invalid_moisture_range"
    return None


def _normalize_bed_input(data: dict[str, Any]) -> dict[str, Any]:
    """Remove a previously configured sensor when sensor use is disabled."""
    normalized = dict(data)
    if not normalized.get(CONF_USE_SOIL_SENSOR, bool(normalized.get(CONF_SOIL_SENSOR))):
        normalized.pop(CONF_SOIL_SENSOR, None)
    return normalized


class PlantSubentryFlow(ConfigSubentryFlow):
    """Add and edit custom plant profiles."""

    def _schema(self, defaults=None) -> vol.Schema:
        defaults = defaults or {}
        return vol.Schema(
            {
                vol.Required(
                    "name_fr", default=defaults.get("name_fr", "")
                ): TextSelector(),
                vol.Required(
                    "scientific_name", default=defaults.get("scientific_name", "")
                ): TextSelector(),
                vol.Required(
                    "category", default=defaults.get("category", "shrub")
                ): TextSelector(),
                vol.Required(
                    "minimum", default=defaults.get("minimum", 30)
                ): NumberSelector(NumberSelectorConfig(min=0, max=100, step=1)),
                vol.Required(
                    "ideal", default=defaults.get("ideal", 45)
                ): NumberSelector(NumberSelectorConfig(min=0, max=100, step=1)),
                vol.Required(
                    "maximum", default=defaults.get("maximum", 65)
                ): NumberSelector(NumberSelectorConfig(min=0, max=100, step=1)),
                vol.Required(
                    "water_coefficient", default=defaults.get("water_coefficient", 1)
                ): NumberSelector(NumberSelectorConfig(min=0.1, max=2, step=0.1)),
                vol.Required(
                    "heat_coefficient", default=defaults.get("heat_coefficient", 1)
                ): NumberSelector(NumberSelectorConfig(min=0.1, max=2, step=0.1)),
                vol.Required(
                    "rain_coefficient", default=defaults.get("rain_coefficient", 1)
                ): NumberSelector(NumberSelectorConfig(min=0.1, max=2, step=0.1)),
            }
        )

    async def async_step_user(self, user_input=None) -> SubentryFlowResult:
        if user_input is not None:
            if not user_input["minimum"] < user_input["ideal"] < user_input["maximum"]:
                return self.async_show_form(
                    step_id="user",
                    data_schema=self._schema(user_input),
                    errors={"base": "invalid_moisture_range"},
                )
            uid = f"custom_{uuid4().hex}"
            return self.async_create_entry(
                title=user_input["name_fr"], unique_id=uid, data=user_input
            )
        return self.async_show_form(step_id="user", data_schema=self._schema())

    async def async_step_reconfigure(self, user_input=None) -> SubentryFlowResult:
        entry, subentry = self._get_entry(), self._get_reconfigure_subentry()
        if user_input is not None:
            return self.async_update_and_abort(
                entry, subentry, title=user_input["name_fr"], data=user_input
            )
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._schema(dict(subentry.data))
        )
