"""Constants for the Drip Irrigation integration."""

from __future__ import annotations

from datetime import time
from typing import Final

DOMAIN: Final = "drip_irrigation"
PLATFORMS: Final = ["binary_sensor", "button", "number", "sensor", "switch"]

CONF_SOIL_SENSOR: Final = "soil_sensor"
CONF_USE_SOIL_SENSOR: Final = "use_soil_sensor"
CONF_PUMP_SWITCH: Final = "pump_switch"
CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_RAIN_SENSOR: Final = "rain_sensor"
CONF_WINDOW_START: Final = "window_start"
CONF_WINDOW_END: Final = "window_end"
CONF_MINIMUM_INTERVAL_HOURS: Final = "minimum_interval_hours"
CONF_FORECAST_RAIN_THRESHOLD: Final = "forecast_rain_threshold"
CONF_LOCAL_RAIN_THRESHOLD: Final = "local_rain_threshold"
CONF_RAIN_COOLDOWN_HOURS: Final = "rain_cooldown_hours"
CONF_SENSOR_FALLBACK_HOURS: Final = "sensor_fallback_hours"

SUBENTRY_BED: Final = "bed"
SUBENTRY_PLANT_PROFILE: Final = "plant_profile"
CONF_PLANTS: Final = "plants"
CONF_SUBSTRATE_VOLUME: Final = "substrate_volume_l"
CONF_RETENTION: Final = "retention_coefficient"
CONF_DRIPPER_PROFILE: Final = "dripper_profile"
CONF_DRIPPER_COUNT: Final = "dripper_count"
CONF_CUSTOM_FLOW: Final = "custom_flow_lph"
CONF_DRIPPERS: Final = "drippers"
CONF_PRIORITY: Final = "priority"
CONF_VALVE_ENTITY: Final = "valve_entity"
CONF_TARGET_MINIMUM: Final = "target_minimum"
CONF_TARGET_IDEAL: Final = "target_ideal"
CONF_TARGET_MAXIMUM: Final = "target_maximum"

DEFAULT_NAME: Final = "Drip irrigation"
DEFAULT_START_TIME: Final = time(6, 30)
DEFAULT_WINDOW_START: Final = time(5, 0)
DEFAULT_WINDOW_END: Final = time(8, 0)

DEFAULTS: Final[dict[str, float]] = {
    "low_moisture_threshold": 30.0,
    "high_moisture_threshold": 50.0,
    "flowerbox_volume": 116.0,
    "dripper_flow_rate": 2.5,
    "drippers_per_flowerbox": 3.0,
    "water_capacity": 200.0,
    "water_remaining": 200.0,
    "refill_threshold": 30.0,
    "stop_threshold": 10.0,
    "learned_duration": 10.0,
    "required_duration": 0.0,
    "remaining_duration": 0.0,
    "daily_water_consumption": 0.0,
    "daily_effective_duration": 0.0,
    "daily_cycle_count": 0.0,
}
