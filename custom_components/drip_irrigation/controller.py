"""Runtime controller for Drip Irrigation."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, STATE_ON
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_PUMP_SWITCH,
    CONF_SOIL_SENSOR,
    CONF_WEATHER_ENTITY,
    DEFAULT_START_TIME,
    DEFAULTS,
    DOMAIN,
)
from .model import clamp, learned_duration, water_percentage

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1


class DripIrrigationController:
    """Coordinate source entities and the virtual irrigation device."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the controller."""
        self.hass = hass
        self.entry = entry
        self.soil_sensor = entry.data[CONF_SOIL_SENSOR]
        self.pump_switch = entry.data[CONF_PUMP_SWITCH]
        self.weather_entity = entry.data.get(CONF_WEATHER_ENTITY) or None
        self.values = dict(DEFAULTS)
        self.automatic_mode = True
        self.unlocked = True
        self.low_water_alert = False
        self.start_time = DEFAULT_START_TIME
        self._automatic_cycle = False
        self._listeners: set[Callable[[], None]] = set()
        self._unsubscribers: list[Callable[[], None]] = []
        self._last_scheduled_date = None
        self._last_learning_key: tuple[int, int, int] | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

    async def async_setup(self) -> None:
        """Restore state and register listeners."""
        if stored := await self._store.async_load():
            self.values.update(stored.get("values", {}))
            self.automatic_mode = stored.get("automatic_mode", True)
            self.unlocked = stored.get("unlocked", True)
            if raw_time := stored.get("start_time"):
                self.start_time = dt_util.parse_time(raw_time) or DEFAULT_START_TIME

        self._unsubscribers.append(
            async_track_state_change_event(
                self.hass,
                [self.soil_sensor, self.pump_switch],
                self._async_source_changed,
            )
        )
        self._unsubscribers.append(
            async_track_time_interval(
                self.hass, self._async_minute_tick, timedelta(minutes=1)
            )
        )
        self._evaluate_water_safety()

    async def async_shutdown(self) -> None:
        """Stop listeners and persist state."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        await self._store.async_save(self._storage_data())

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Add an entity update listener."""
        self._listeners.add(listener)

        @callback
        def remove_listener() -> None:
            self._listeners.discard(listener)

        return remove_listener

    @callback
    def _notify(self) -> None:
        for listener in self._listeners:
            listener()

    @callback
    def _save_later(self) -> None:
        self._store.async_delay_save(self._storage_data, 10)

    def _storage_data(self) -> dict[str, Any]:
        return {
            "values": self.values,
            "automatic_mode": self.automatic_mode,
            "unlocked": self.unlocked,
            "start_time": self.start_time.isoformat(),
        }

    @callback
    def _async_source_changed(self, event: Event) -> None:
        self._notify()

    @property
    def pump_is_on(self) -> bool:
        """Return whether the configured Shelly switch is on."""
        return self.hass.states.is_state(self.pump_switch, STATE_ON)

    @property
    def soil_moisture(self) -> float | None:
        """Return current soil moisture."""
        state = self.hass.states.get(self.soil_sensor)
        if state is None or state.state in {"unknown", "unavailable"}:
            return None
        try:
            return clamp(float(state.state), 0.0, 100.0)
        except ValueError:
            return None

    @property
    def external_temperature(self) -> float | None:
        """Return current external temperature."""
        if not self.weather_entity:
            return None
        state = self.hass.states.get(self.weather_entity)
        if state is None:
            return None
        value = state.attributes.get(ATTR_TEMPERATURE)
        try:
            return float(value)
        except TypeError, ValueError:
            return None

    @property
    def water_remaining_percentage(self) -> float:
        """Return current reservoir percentage."""
        return water_percentage(
            self.values["water_remaining"], self.values["water_capacity"]
        )

    def set_value(self, key: str, value: float) -> None:
        """Update a controller setting."""
        self.values[key] = value
        if key in {
            "water_remaining",
            "water_capacity",
            "refill_threshold",
            "stop_threshold",
        }:
            self._evaluate_water_safety()
        self._save_later()
        self._notify()

    def set_start_time(self, value) -> None:
        """Update scheduled start time."""
        self.start_time = value
        self._save_later()
        self._notify()

    async def async_set_automatic_mode(self, enabled: bool) -> None:
        """Change operating mode, stopping manual irrigation when enabling auto."""
        self.automatic_mode = enabled
        if enabled:
            await self.async_stop()
        self._save_later()
        self._notify()

    async def async_start(self, duration: int | None = None) -> bool:
        """Start an irrigation cycle."""
        pump_state = self.hass.states.get(self.pump_switch)
        if (
            not self.unlocked
            or pump_state is None
            or pump_state.state in {"unknown", "unavailable"}
        ):
            return False
        if self.pump_is_on:
            return True

        self._automatic_cycle = duration is not None
        requested = float(duration or 0)
        self.values["required_duration"] = requested
        self.values["remaining_duration"] = requested
        await self.hass.services.async_call(
            "switch", "turn_on", {"entity_id": self.pump_switch}, blocking=True
        )
        self.values["daily_cycle_count"] += 1
        self._save_later()
        self._notify()
        return True

    async def async_stop(self) -> None:
        """Stop irrigation and clear the active duration."""
        if self.hass.states.get(self.pump_switch) is not None:
            await self.hass.services.async_call(
                "switch", "turn_off", {"entity_id": self.pump_switch}, blocking=True
            )
        self._automatic_cycle = False
        self.values["remaining_duration"] = 0.0
        self._save_later()
        self._notify()

    async def async_run_automatic_cycle(self) -> bool:
        """Start the computed automatic cycle when conditions allow it."""
        moisture = self.soil_moisture
        if (
            not self.automatic_mode
            or not self.unlocked
            or moisture is None
            or moisture >= self.values["high_moisture_threshold"]
        ):
            return False
        duration = math.ceil(self.values["learned_duration"])
        return await self.async_start(duration)

    async def async_test_cycle(self) -> bool:
        """Start a one-minute test cycle."""
        return await self.async_start(1)

    def reset_water_level(self) -> None:
        """Mark the reservoir as full and unlock irrigation."""
        self.values["water_remaining"] = self.values["water_capacity"]
        self.unlocked = True
        self.low_water_alert = False
        self._save_later()
        self._notify()

    def reset_daily_counters(self) -> None:
        """Reset daily usage metrics."""
        for key in (
            "daily_water_consumption",
            "daily_effective_duration",
            "daily_cycle_count",
        ):
            self.values[key] = 0.0
        self._save_later()
        self._notify()

    def update_learned_duration(self) -> None:
        """Update adaptive duration from source measurements."""
        moisture = self.soil_moisture
        if moisture is None:
            return
        self.values["learned_duration"] = learned_duration(
            previous=self.values["learned_duration"],
            temperature=self.external_temperature or 0.0,
            moisture=moisture,
            low_threshold=self.values["low_moisture_threshold"],
            high_threshold=self.values["high_moisture_threshold"],
            flowerbox_volume=self.values["flowerbox_volume"],
            flow_rate=self.values["flow_rate"],
        )
        self._save_later()
        self._notify()

    @callback
    def _evaluate_water_safety(self) -> None:
        percentage = self.water_remaining_percentage
        self.low_water_alert = percentage <= self.values["refill_threshold"]
        was_unlocked = self.unlocked
        self.unlocked = percentage > self.values["stop_threshold"]
        if was_unlocked and not self.unlocked and self.pump_is_on:
            self.hass.async_create_task(self.async_stop())

    async def _async_minute_tick(self, now) -> None:
        """Update metrics, safety, learning, reset, and schedule once per minute."""
        local_now = dt_util.as_local(now)
        if local_now.hour == 0 and local_now.minute == 0:
            self.reset_daily_counters()

        learning_key = (local_now.toordinal(), local_now.hour, local_now.minute)
        if local_now.hour % 4 == 0 and local_now.minute == 0:
            if self._last_learning_key != learning_key:
                self._last_learning_key = learning_key
                self.update_learned_duration()

        if (
            local_now.time().hour == self.start_time.hour
            and local_now.time().minute == self.start_time.minute
            and self._last_scheduled_date != local_now.date()
        ):
            self._last_scheduled_date = local_now.date()
            await self.async_run_automatic_cycle()

        if not self.pump_is_on:
            return

        consumption = self.values["flow_rate"] / 60.0
        self.values["daily_water_consumption"] += consumption
        self.values["water_remaining"] = max(
            0.0, self.values["water_remaining"] - consumption
        )
        self.values["daily_effective_duration"] += 1
        if self._automatic_cycle:
            self.values["remaining_duration"] = max(
                0.0, self.values["remaining_duration"] - 1
            )
        self._evaluate_water_safety()
        if self._automatic_cycle and self.values["remaining_duration"] <= 0:
            await self.async_stop()
            return
        self._save_later()
        self._notify()
