"""Tests for the Drip Irrigation config flow schema."""

from custom_components.drip_irrigation.config_flow import _schema
from custom_components.drip_irrigation.const import (
    CONF_PUMP_SWITCH,
    CONF_SOIL_SENSOR,
    CONF_WEATHER_ENTITY,
)


def test_config_schema_accepts_source_entities() -> None:
    """The setup schema accepts the required source entity domains."""
    values = {
        CONF_SOIL_SENSOR: "sensor.thirdreality_soil_moisture",
        CONF_PUMP_SWITCH: "switch.shellyoutdoorsg3_e4b063ffae7c",
        CONF_WEATHER_ENTITY: "weather.forecast_home",
    }
    assert _schema()(values) == values


def test_config_schema_allows_weather_to_be_omitted() -> None:
    """Weather is optional because temperature only adjusts learning."""
    values = {
        CONF_SOIL_SENSOR: "sensor.thirdreality_soil_moisture",
        CONF_PUMP_SWITCH: "switch.shellyoutdoorsg3_e4b063ffae7c",
    }
    validated = _schema()(values)
    assert CONF_WEATHER_ENTITY not in validated
