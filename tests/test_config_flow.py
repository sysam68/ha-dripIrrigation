"""Tests for the Drip Irrigation config schemas."""

from types import SimpleNamespace

import voluptuous as vol

from custom_components.drip_irrigation.config_flow import (
    BedSubentryFlow,
    _bed_error,
    _main_schema,
)
from custom_components.drip_irrigation.const import (
    CONF_PUMP_SWITCH,
    CONF_RAIN_SENSOR,
    CONF_SENSOR_FALLBACK_HOURS,
    CONF_SOIL_SENSOR,
    CONF_TARGET_IDEAL,
    CONF_TARGET_MAXIMUM,
    CONF_TARGET_MINIMUM,
    CONF_WEATHER_ENTITY,
)


def test_main_schema_accepts_optional_weather_and_rain() -> None:
    """The controller accepts both optional environmental sources."""
    values = {
        CONF_PUMP_SWITCH: "switch.shellyoutdoorsg3_e4b063ffae7c",
        CONF_WEATHER_ENTITY: "weather.forecast_home",
        CONF_RAIN_SENSOR: "binary_sensor.rain_bird_controller_capteur_de_pluie",
    }
    validated = _main_schema()(values)
    assert validated[CONF_WEATHER_ENTITY] == values[CONF_WEATHER_ENTITY]
    assert validated[CONF_RAIN_SENSOR] == values[CONF_RAIN_SENSOR]
    assert validated["window_start"] == "05:00:00"
    assert validated[CONF_SENSOR_FALLBACK_HOURS] == 12


def test_main_schema_allows_environmental_sources_to_be_omitted() -> None:
    """Soil-based calculations continue without weather or rain entities."""
    validated = _main_schema()(
        {CONF_PUMP_SWITCH: "switch.shellyoutdoorsg3_e4b063ffae7c"}
    )
    assert CONF_WEATHER_ENTITY not in validated
    assert CONF_RAIN_SENSOR not in validated


def test_bed_override_requires_a_complete_ordered_range() -> None:
    """A bed override is either absent or a valid min/ideal/max triplet."""
    assert _bed_error({}) is None
    assert _bed_error({CONF_TARGET_MINIMUM: 30}) == "incomplete_moisture_range"
    assert (
        _bed_error(
            {
                CONF_TARGET_MINIMUM: 40,
                CONF_TARGET_IDEAL: 30,
                CONF_TARGET_MAXIMUM: 60,
            }
        )
        == "invalid_moisture_range"
    )


def test_bed_schema_allows_the_moisture_sensor_to_be_omitted() -> None:
    """A planting bed can intentionally operate in nominal sensorless mode."""
    flow = object.__new__(BedSubentryFlow)
    flow.hass = SimpleNamespace(config=SimpleNamespace(language="en"))
    flow._get_entry = lambda: SimpleNamespace(subentries={})
    markers = {
        marker.schema: marker
        for marker in flow._schema().schema
        if hasattr(marker, "schema")
    }
    assert isinstance(markers[CONF_SOIL_SENSOR], vol.Optional)
    assert (
        _bed_error(
            {
                CONF_TARGET_MINIMUM: 30,
                CONF_TARGET_IDEAL: 45,
                CONF_TARGET_MAXIMUM: 60,
            }
        )
        is None
    )
