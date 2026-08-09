"""Runtime controller for multi-bed Drip Irrigation."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_TEMPERATURE, STATE_ON
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .catalog import PlantProfile, installed_dripper_flow, load_plant_catalog
from .const import (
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
    CONF_WEATHER_ENTITY,
    CONF_WINDOW_END,
    CONF_WINDOW_START,
    DEFAULTS,
    DOMAIN,
    SUBENTRY_BED,
    SUBENTRY_PLANT_PROFILE,
)
from .model import (
    BedDemand,
    calculate_bed_demand,
    clamp,
    next_irrigation_slot,
    water_percentage,
    weighted_global_duration,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class BedRuntime:
    """Runtime representation of a bed subentry."""

    subentry: ConfigSubentry
    plants: list[PlantProfile]
    installed_flow_lph: float

    @property
    def id(self) -> str:
        return self.subentry.subentry_id

    @property
    def data(self):
        return self.subentry.data


class DripIrrigationController:
    """Coordinate source entities and virtual irrigation devices."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass, self.entry = hass, entry
        self.pump_switch = entry.data[CONF_PUMP_SWITCH]
        self.weather_entity = entry.data.get(CONF_WEATHER_ENTITY) or None
        self.rain_sensor = entry.data.get(CONF_RAIN_SENSOR) or None
        self.window_start = self._parse_time(entry.data.get(CONF_WINDOW_START), time(5))
        self.window_end = self._parse_time(entry.data.get(CONF_WINDOW_END), time(8))
        self.minimum_interval = timedelta(
            hours=float(entry.data.get(CONF_MINIMUM_INTERVAL_HOURS, 12))
        )
        self.rain_threshold = float(entry.data.get(CONF_LOCAL_RAIN_THRESHOLD, 0.1))
        self.forecast_threshold = float(entry.data.get(CONF_FORECAST_RAIN_THRESHOLD, 5))
        self.rain_cooldown = timedelta(
            hours=float(entry.data.get(CONF_RAIN_COOLDOWN_HOURS, 12))
        )
        self.sensor_fallback_delay = timedelta(
            hours=float(entry.data.get(CONF_SENSOR_FALLBACK_HOURS, 12))
        )
        self.values = dict(DEFAULTS)
        self.automatic_mode, self.unlocked, self.low_water_alert = True, True, False
        self._automatic_cycle = False
        self._timed_cycle = False
        self._listeners: set[Callable[[], None]] = set()
        self._unsubscribers: list[Callable[[], None]] = []
        self._last_rain_end: datetime | None = None
        self._last_cycle: datetime | None = None
        self._forecast_rain = 0.0
        self._forecast_updated: datetime | None = None
        self._moisture_unavailable_since: dict[str, datetime] = {}
        self._store: Store[dict[str, Any]] = Store(
            hass, 2, f"{DOMAIN}.{entry.entry_id}"
        )
        self._custom_plant_subentries = {
            subentry.unique_id or subentry.subentry_id: subentry
            for subentry in entry.subentries.values()
            if subentry.subentry_type == SUBENTRY_PLANT_PROFILE
        }
        self.plants = self._load_plants()
        self.beds = self._load_beds()
        self.parent_device_id: str | None = None

    @staticmethod
    def _parse_time(raw: Any, fallback: time) -> time:
        if isinstance(raw, time):
            return raw
        return dt_util.parse_time(str(raw)) or fallback

    def _load_plants(self) -> dict[str, PlantProfile]:
        plants = load_plant_catalog()
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_PLANT_PROFILE:
                continue
            data = subentry.data
            uid = subentry.unique_id or subentry.subentry_id
            plants[uid] = PlantProfile.from_dict(
                {
                    "id": uid,
                    "common_name": {"fr": data["name_fr"], "en": data["name_fr"]},
                    "scientific_name": data["scientific_name"],
                    "category": data["category"],
                    "moisture": {
                        "minimum": data["minimum"],
                        "ideal": data["ideal"],
                        "maximum": data["maximum"],
                    },
                    "water_coefficient": data["water_coefficient"],
                    "heat_coefficient": data["heat_coefficient"],
                    "rain_coefficient": data["rain_coefficient"],
                }
            )
        return plants

    def _load_beds(self) -> dict[str, BedRuntime]:
        beds = {}
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_BED:
                continue
            data = subentry.data
            plant_profiles = [
                self.plants[item]
                for item in data.get(CONF_PLANTS, [])
                if item in self.plants
            ]
            beds[subentry.subentry_id] = BedRuntime(
                subentry, plant_profiles, installed_dripper_flow(dict(data))
            )
        return beds

    async def async_setup(self) -> None:
        device = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.entry.entry_id,
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=self.entry.title,
            manufacturer="sysam68",
            model="Virtual drip irrigation controller",
        )
        self.parent_device_id = device.id
        if stored := await self._store.async_load():
            self.values.update(stored.get("values", {}))
            self.values.pop("flow_rate", None)
            self.automatic_mode = stored.get("automatic_mode", True)
            self.unlocked = stored.get("unlocked", True)
            self._last_rain_end = self._parse_datetime(stored.get("last_rain_end"))
            self._last_cycle = self._parse_datetime(stored.get("last_cycle"))
            self._restore_moisture_unavailable_since(stored)
        unavailable_changed = False
        for bed in self.beds.values():
            sensor = bed.data.get(CONF_SOIL_SENSOR)
            if not sensor:
                continue
            if self._moisture_from_state(self.hass.states.get(sensor)) is not None:
                unavailable_changed |= (
                    self._moisture_unavailable_since.pop(bed.id, None) is not None
                )
            elif bed.id not in self._moisture_unavailable_since:
                self._moisture_unavailable_since[bed.id] = dt_util.utcnow()
                unavailable_changed = True
        self._unsubscribers.append(
            async_track_state_change_event(
                self.hass, self._source_entities(), self._async_source_changed
            )
        )
        self._unsubscribers.append(
            async_track_time_interval(
                self.hass, self._async_minute_tick, timedelta(minutes=1)
            )
        )
        self._evaluate_water_safety()
        if unavailable_changed:
            self._save_later()

    @staticmethod
    def _parse_datetime(value: str | None) -> datetime | None:
        return dt_util.parse_datetime(value) if value else None

    def _restore_moisture_unavailable_since(self, stored: dict[str, Any]) -> None:
        """Restore persisted sensor outage timestamps for existing beds."""
        self._moisture_unavailable_since = {
            bed_id: parsed
            for bed_id, value in stored.get("moisture_unavailable_since", {}).items()
            if (parsed := self._parse_datetime(value)) is not None
            and bed_id in self.beds
        }

    def _source_entities(self) -> list[str]:
        """Return physical entities observed by the controller."""
        entities = {
            self.pump_switch,
            *(
                sensor
                for bed in self.beds.values()
                if (sensor := bed.data.get(CONF_SOIL_SENSOR))
            ),
        }
        if self.rain_sensor:
            entities.add(self.rain_sensor)
        return list(entities)

    async def async_shutdown(self) -> None:
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        await self._store.async_save(self._storage_data())

    @callback
    def restore_used_plant_profiles(self) -> bool:
        """Restore a custom profile if HA removed it while a bed still uses it."""
        existing = {
            subentry.unique_id or subentry.subentry_id
            for subentry in self.entry.subentries.values()
            if subentry.subentry_type == SUBENTRY_PLANT_PROFILE
        }
        referenced = {
            plant_id
            for subentry in self.entry.subentries.values()
            if subentry.subentry_type == SUBENTRY_BED
            for plant_id in subentry.data.get(CONF_PLANTS, [])
        }
        missing = (referenced & self._custom_plant_subentries.keys()) - existing
        for profile_id in missing:
            self.hass.config_entries.async_add_subentry(
                self.entry, self._custom_plant_subentries[profile_id]
            )
            _LOGGER.warning(
                "Restored custom plant profile %s because a bed still uses it",
                profile_id,
            )
        return bool(missing)

    @callback
    def async_add_listener(self, listener):
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _notify(self) -> None:
        for listener in self._listeners:
            listener()

    def _storage_data(self) -> dict[str, Any]:
        return {
            "values": self.values,
            "automatic_mode": self.automatic_mode,
            "unlocked": self.unlocked,
            "last_rain_end": self._last_rain_end.isoformat()
            if self._last_rain_end
            else None,
            "last_cycle": self._last_cycle.isoformat() if self._last_cycle else None,
            "moisture_unavailable_since": {
                bed_id: value.isoformat()
                for bed_id, value in self._moisture_unavailable_since.items()
            },
        }

    def _save_later(self) -> None:
        self._store.async_delay_save(self._storage_data, 10)

    async def _async_source_changed(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if entity_id == self.rain_sensor:
            was_raining = self._state_is_rain(old)
            is_raining = self._state_is_rain(new)
            if is_raining and self._automatic_cycle:
                await self.async_stop()
            if was_raining and not is_raining:
                self._last_rain_end = dt_util.utcnow()
                self._save_later()
        unavailable_changed = False
        for bed in self.beds.values():
            if bed.data.get(CONF_SOIL_SENSOR) != entity_id:
                continue
            if self._moisture_from_state(new) is not None:
                unavailable_changed |= (
                    self._moisture_unavailable_since.pop(bed.id, None) is not None
                )
            elif bed.id not in self._moisture_unavailable_since:
                self._moisture_unavailable_since[bed.id] = dt_util.utcnow()
                unavailable_changed = True
        if unavailable_changed:
            self._save_later()
        self._notify()

    def _state_is_rain(self, state) -> bool:
        if state is None or state.state in {"unknown", "unavailable", "off"}:
            return False
        if state.domain == "binary_sensor":
            return state.state == STATE_ON
        try:
            return float(state.state) > self.rain_threshold
        except ValueError:
            return False

    @property
    def local_rain(self) -> bool:
        return bool(
            self.rain_sensor
            and self._state_is_rain(self.hass.states.get(self.rain_sensor))
        )

    @property
    def rain_blocked(self) -> bool:
        if self.local_rain or self._forecast_rain >= self.forecast_threshold:
            return True
        return bool(
            self._last_rain_end
            and dt_util.utcnow() - self._last_rain_end < self.rain_cooldown
        )

    def next_irrigation(self) -> tuple[datetime | None, str]:
        """Return the next estimated automatic cycle and its scheduling status."""
        if self.pump_is_on:
            return None, "irrigation_active"
        if not self.automatic_mode:
            return None, "automatic_mode_off"
        if not self.unlocked:
            return None, "reservoir_low"
        pump = self.hass.states.get(self.pump_switch)
        if pump is None or pump.state in {"unknown", "unavailable"}:
            return None, "pump_unavailable"
        if self.local_rain:
            return None, "local_rain"
        if self._forecast_rain >= self.forecast_threshold:
            return None, "forecast_rain"

        demands = [self.bed_demand(bed) for bed in self.beds.values()]
        if self.global_duration <= 0:
            if any(item.status == "unavailable" for item in demands):
                return None, "data_unavailable"
            if demands and all(not item.compatible for item in demands):
                return None, "incompatible_plants"
            return None, "no_water_needed"

        now = dt_util.utcnow()
        earliest = now
        reason = "scheduled"
        if self._last_cycle and self._last_cycle + self.minimum_interval > earliest:
            earliest = self._last_cycle + self.minimum_interval
            reason = "minimum_interval"
        if self._last_rain_end and self._last_rain_end + self.rain_cooldown > earliest:
            earliest = self._last_rain_end + self.rain_cooldown
            reason = "rain_cooldown"

        local_earliest = dt_util.as_local(earliest)
        slot = next_irrigation_slot(local_earliest, self.window_start, self.window_end)
        if reason == "scheduled" and slot - local_earliest >= timedelta(minutes=5):
            reason = "outside_window"
        return dt_util.as_utc(slot), reason

    @property
    def pump_is_on(self) -> bool:
        return self.hass.states.is_state(self.pump_switch, STATE_ON)

    @property
    def total_network_flow(self) -> float:
        """Return the installed flow of all beds on the shared circuit."""
        return round(
            sum(bed.installed_flow_lph for bed in self.beds.values()),
            2,
        )

    @property
    def external_temperature(self) -> float | None:
        state = (
            self.hass.states.get(self.weather_entity) if self.weather_entity else None
        )
        try:
            return float(state.attributes.get(ATTR_TEMPERATURE)) if state else None
        except TypeError, ValueError:
            return None

    def bed_moisture(self, bed: BedRuntime) -> float | None:
        sensor = bed.data.get(CONF_SOIL_SENSOR)
        return (
            self._moisture_from_state(self.hass.states.get(sensor)) if sensor else None
        )

    @staticmethod
    def _moisture_from_state(state) -> float | None:
        """Return a finite percentage from a moisture sensor state."""
        try:
            value = (
                float(state.state)
                if state and state.state not in {"unknown", "unavailable"}
                else None
            )
            return (
                clamp(value, 0, 100)
                if value is not None and math.isfinite(value)
                else None
            )
        except TypeError, ValueError:
            return None

    def bed_moisture_source(self, bed: BedRuntime) -> str:
        """Return whether demand uses measured, nominal, or fallback moisture."""
        sensor = bed.data.get(CONF_SOIL_SENSOR)
        if not sensor:
            return "nominal"
        if self.bed_moisture(bed) is not None:
            return "measured"
        unavailable_since = self._moisture_unavailable_since.get(bed.id)
        if unavailable_since is None:
            self._moisture_unavailable_since[bed.id] = dt_util.utcnow()
            self._save_later()
            return "unavailable"
        if dt_util.utcnow() - unavailable_since >= self.sensor_fallback_delay:
            return "fallback"
        return "unavailable"

    def bed_demand(self, bed: BedRuntime) -> BedDemand:
        data = bed.data
        override = None
        if all(
            key in data
            for key in (CONF_TARGET_MINIMUM, CONF_TARGET_IDEAL, CONF_TARGET_MAXIMUM)
        ):
            override = (
                float(data[CONF_TARGET_MINIMUM]),
                float(data[CONF_TARGET_IDEAL]),
                float(data[CONF_TARGET_MAXIMUM]),
            )
        moisture_source = self.bed_moisture_source(bed)
        return calculate_bed_demand(
            moisture=self.bed_moisture(bed),
            plants=bed.plants,
            substrate_volume_l=float(data[CONF_SUBSTRATE_VOLUME]),
            retention_coefficient=float(data[CONF_RETENTION]),
            dripper_flow_lph=bed.installed_flow_lph,
            dripper_count=1,
            priority=float(data[CONF_PRIORITY]),
            temperature=self.external_temperature,
            target_override=override,
            use_nominal_moisture=moisture_source in {"nominal", "fallback"},
        )

    @property
    def global_duration(self) -> float:
        return weighted_global_duration(
            [self.bed_demand(bed) for bed in self.beds.values()]
        )

    def bed_under_served(self, bed: BedRuntime) -> bool:
        """Return whether the shared-circuit compromise is too short for a bed."""
        demand = self.bed_demand(bed)
        return bool(
            demand.compatible
            and demand.duration_minutes > 0
            and self.global_duration + 0.5 < demand.duration_minutes
        )

    def bed_overwatering_risk(self, bed: BedRuntime) -> bool:
        """Return whether the shared-circuit compromise is too long for a bed."""
        demand = self.bed_demand(bed)
        return bool(
            demand.compatible
            and demand.duration_minutes > 0
            and self.global_duration > demand.duration_minutes + 0.5
        )

    @property
    def water_remaining_percentage(self) -> float:
        return water_percentage(
            self.values["water_remaining"], self.values["water_capacity"]
        )

    def set_value(self, key: str, value: float) -> None:
        self.values[key] = value
        self._evaluate_water_safety()
        self._save_later()
        self._notify()

    async def async_set_automatic_mode(self, enabled: bool) -> None:
        self.automatic_mode = enabled
        if not enabled and self._automatic_cycle:
            await self.async_stop()
        self._save_later()
        self._notify()

    async def async_start(
        self, duration: int | None = None, *, automatic: bool = False
    ) -> bool:
        state = self.hass.states.get(self.pump_switch)
        if (
            not self.unlocked
            or state is None
            or state.state in {"unknown", "unavailable"}
        ):
            return False
        self._automatic_cycle = automatic
        self._timed_cycle = duration is not None
        requested = float(duration or 0)
        self.values["required_duration"] = self.values["remaining_duration"] = requested
        await self.hass.services.async_call(
            "switch", "turn_on", {"entity_id": self.pump_switch}, blocking=True
        )
        self.values["daily_cycle_count"] += 1
        if self._automatic_cycle:
            self._last_cycle = dt_util.utcnow()
        self._save_later()
        self._notify()
        return True

    async def async_stop(self) -> None:
        if self.hass.states.get(self.pump_switch):
            await self.hass.services.async_call(
                "switch", "turn_off", {"entity_id": self.pump_switch}, blocking=True
            )
        self._automatic_cycle = False
        self._timed_cycle = False
        self.values["remaining_duration"] = 0
        self._save_later()
        self._notify()

    async def async_run_automatic_cycle(self) -> bool:
        now = dt_util.as_local(dt_util.utcnow())
        if not (
            self.window_start <= now.time().replace(tzinfo=None) <= self.window_end
        ):
            return False
        if not self.automatic_mode or not self.unlocked or self.rain_blocked:
            return False
        if (
            self._last_cycle
            and dt_util.utcnow() - self._last_cycle < self.minimum_interval
        ):
            return False
        duration = math.ceil(self.global_duration)
        return duration > 0 and await self.async_start(duration, automatic=True)

    async def async_test_cycle(self) -> bool:
        return await self.async_start(1)

    def reset_water_level(self) -> None:
        self.values["water_remaining"] = self.values["water_capacity"]
        self.unlocked = True
        self.low_water_alert = False
        self._save_later()
        self._notify()

    def reset_daily_counters(self) -> None:
        for key in (
            "daily_water_consumption",
            "daily_effective_duration",
            "daily_cycle_count",
        ):
            self.values[key] = 0
        self._save_later()
        self._notify()

    async def _update_forecast(self) -> None:
        if not self.weather_entity:
            self._forecast_rain = 0
            return
        try:
            response = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": self.weather_entity, "type": "hourly"},
                blocking=True,
                return_response=True,
            )
            forecasts = (
                (response or {}).get(self.weather_entity, {}).get("forecast", [])[:12]
            )
            self._forecast_rain = sum(
                float(item.get("precipitation") or 0) for item in forecasts
            )
            self._forecast_updated = dt_util.utcnow()
        except Exception:  # noqa: BLE001 - HA service failure must not block irrigation
            self._forecast_rain = 0
            self._forecast_updated = dt_util.utcnow()
            _LOGGER.warning("Unable to retrieve weather forecast", exc_info=True)

    def _evaluate_water_safety(self) -> None:
        percentage = self.water_remaining_percentage
        self.low_water_alert = percentage <= self.values["refill_threshold"]
        was_unlocked = self.unlocked
        self.unlocked = percentage > self.values["stop_threshold"]
        if was_unlocked and not self.unlocked and self.pump_is_on:
            self.hass.async_create_task(self.async_stop())

    async def _async_minute_tick(self, now) -> None:
        local = dt_util.as_local(now)
        if local.hour == 0 and local.minute == 0:
            self.reset_daily_counters()
        if local.minute % 5 == 0:
            if (
                not self._forecast_updated
                or dt_util.utcnow() - self._forecast_updated >= timedelta(hours=1)
            ):
                await self._update_forecast()
            await self.async_run_automatic_cycle()
            self._notify()
        if not self.pump_is_on:
            return
        consumption = self.total_network_flow / 60
        self.values["daily_water_consumption"] += consumption
        self.values["water_remaining"] = max(
            0, self.values["water_remaining"] - consumption
        )
        self.values["daily_effective_duration"] += 1
        if self._timed_cycle:
            self.values["remaining_duration"] = max(
                0, self.values["remaining_duration"] - 1
            )
        self._evaluate_water_safety()
        if self._timed_cycle and self.values["remaining_duration"] <= 0:
            await self.async_stop()
            return
        self._save_later()
        self._notify()
