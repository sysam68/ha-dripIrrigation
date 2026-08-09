"""Tests for local rain interpretation."""

from homeassistant.core import State

from custom_components.drip_irrigation.controller import DripIrrigationController


def _controller(threshold: float = 0.1) -> DripIrrigationController:
    controller = object.__new__(DripIrrigationController)
    controller.rain_threshold = threshold
    return controller


def test_binary_rain_sensor() -> None:
    """A binary sensor reports rain only when on."""
    controller = _controller()
    assert controller._state_is_rain(State("binary_sensor.rain", "on"))
    assert not controller._state_is_rain(State("binary_sensor.rain", "off"))
    assert not controller._state_is_rain(State("binary_sensor.rain", "unavailable"))


def test_numeric_rain_sensor_threshold() -> None:
    """A quantitative sensor must exceed the configured millimetres/hour."""
    controller = _controller()
    assert controller._state_is_rain(State("sensor.rain_rate", "0.2"))
    assert not controller._state_is_rain(State("sensor.rain_rate", "0.1"))
    assert not controller._state_is_rain(State("sensor.rain_rate", "unknown"))
