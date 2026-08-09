"""Constants for the Drip Irrigation integration."""

from __future__ import annotations

from datetime import time
from typing import Final

DOMAIN: Final = "drip_irrigation"
PLATFORMS: Final = ["binary_sensor", "button", "number", "sensor", "switch", "time"]

CONF_SOIL_SENSOR: Final = "soil_sensor"
CONF_PUMP_SWITCH: Final = "pump_switch"
CONF_WEATHER_ENTITY: Final = "weather_entity"

DEFAULT_NAME: Final = "Drip irrigation"
DEFAULT_START_TIME: Final = time(6, 30)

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
    "flow_rate": 32.5,
    "learned_duration": 10.0,
    "required_duration": 0.0,
    "remaining_duration": 0.0,
    "daily_water_consumption": 0.0,
    "daily_effective_duration": 0.0,
    "daily_cycle_count": 0.0,
}
