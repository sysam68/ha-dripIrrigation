"""Tests for optional moisture sensors and delayed nominal fallback."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from homeassistant.core import Event
from homeassistant.util import dt as dt_util

from custom_components.drip_irrigation.catalog import load_plant_catalog
from custom_components.drip_irrigation.const import (
    CONF_PRIORITY,
    CONF_RETENTION,
    CONF_SOIL_SENSOR,
    CONF_SUBSTRATE_VOLUME,
)
from custom_components.drip_irrigation.controller import DripIrrigationController


class _States:
    def __init__(self, states=None) -> None:
        self._states = states or {}

    def get(self, entity_id):
        return self._states.get(entity_id)


def _controller(states=None) -> DripIrrigationController:
    controller = object.__new__(DripIrrigationController)
    controller.hass = SimpleNamespace(states=_States(states))
    controller.sensor_fallback_delay = timedelta(hours=12)
    controller._moisture_unavailable_since = {}
    controller._listeners = set()
    controller._save_later = lambda: None
    controller.rain_sensor = None
    return controller


def test_sensorless_bed_immediately_uses_nominal_source() -> None:
    """No configured sensor means intentional nominal operation."""
    controller = _controller()
    bed = SimpleNamespace(id="bed", data={})
    assert controller.bed_moisture(bed) is None
    assert controller.bed_moisture_source(bed) == "nominal"


def test_unavailable_sensor_uses_fallback_only_after_twelve_hours() -> None:
    """A configured sensor gets a persisted grace period before fallback."""
    sensor = "sensor.bed_moisture"
    controller = _controller({sensor: SimpleNamespace(state="unavailable")})
    bed = SimpleNamespace(id="bed", data={CONF_SOIL_SENSOR: sensor})
    controller._moisture_unavailable_since[bed.id] = dt_util.utcnow()
    assert controller.bed_moisture_source(bed) == "unavailable"

    controller._moisture_unavailable_since[bed.id] -= timedelta(hours=12, seconds=1)
    assert controller.bed_moisture_source(bed) == "fallback"


def test_fallback_changes_an_unavailable_bed_into_nominal_demand() -> None:
    """The bed becomes eligible for automation only after the grace period."""
    sensor = "sensor.bed_moisture"
    controller = _controller({sensor: SimpleNamespace(state="unavailable")})
    controller.weather_entity = None
    bed = SimpleNamespace(
        id="bed",
        data={
            CONF_SOIL_SENSOR: sensor,
            CONF_SUBSTRATE_VOLUME: 100,
            CONF_RETENTION: 0.5,
            CONF_PRIORITY: 1,
        },
        plants=[load_plant_catalog()["laurus_nobilis"]],
        installed_flow_lph=10,
    )
    controller._moisture_unavailable_since[bed.id] = dt_util.utcnow()
    assert controller.bed_demand(bed).duration_minutes == 0

    controller._moisture_unavailable_since[bed.id] -= timedelta(hours=13)
    assert controller.bed_demand(bed).duration_minutes > 0


@pytest.mark.asyncio
async def test_valid_sensor_state_clears_the_unavailable_timer() -> None:
    """A recovered sensor immediately returns to measured operation."""
    sensor = "sensor.bed_moisture"
    controller = _controller({sensor: SimpleNamespace(state="42")})
    bed = SimpleNamespace(id="bed", data={CONF_SOIL_SENSOR: sensor})
    controller.beds = {bed.id: bed}
    controller._moisture_unavailable_since[bed.id] = dt_util.utcnow()

    await controller._async_source_changed(
        Event(
            "state_changed",
            {
                "entity_id": sensor,
                "old_state": SimpleNamespace(state="unavailable"),
                "new_state": SimpleNamespace(state="42"),
            },
        )
    )

    assert bed.id not in controller._moisture_unavailable_since
    assert controller.bed_moisture_source(bed) == "measured"


def test_unavailable_timestamps_are_serialized_for_restart() -> None:
    """Fallback grace-period timestamps are included in persistent storage."""
    controller = _controller()
    started = dt_util.utcnow() - timedelta(hours=2)
    controller._moisture_unavailable_since = {"bed": started}
    controller.values = {}
    controller.automatic_mode = True
    controller.unlocked = True
    controller._last_rain_end = None
    controller._last_cycle = None

    assert controller._storage_data()["moisture_unavailable_since"] == {
        "bed": started.isoformat()
    }

    restored = _controller()
    restored.beds = {"bed": SimpleNamespace()}
    restored._restore_moisture_unavailable_since(controller._storage_data())
    assert restored._moisture_unavailable_since == {"bed": started}


def test_sensorless_beds_are_not_added_to_state_tracking() -> None:
    """Only configured physical source entities are subscribed."""
    controller = _controller()
    controller.pump_switch = "switch.pump"
    controller.rain_sensor = "binary_sensor.rain"
    controller.beds = {
        "sensorless": SimpleNamespace(data={}),
        "measured": SimpleNamespace(data={CONF_SOIL_SENSOR: "sensor.bed_moisture"}),
    }
    assert set(controller._source_entities()) == {
        "switch.pump",
        "binary_sensor.rain",
        "sensor.bed_moisture",
    }
