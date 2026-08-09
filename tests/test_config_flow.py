"""Tests for the Drip Irrigation config schemas."""

from custom_components.drip_irrigation.config_flow import _bed_error, _main_schema
from custom_components.drip_irrigation.const import (
    CONF_PUMP_SWITCH,
    CONF_RAIN_SENSOR,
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
