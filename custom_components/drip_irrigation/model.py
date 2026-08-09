"""Pure calculations for Drip Irrigation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta

from .catalog import PlantProfile


@dataclass(frozen=True, slots=True)
class BedDemand:
    """Calculated water demand for one planting bed."""

    compatible: bool
    target_minimum: float
    target_ideal: float
    target_maximum: float
    deficit: float
    normalized_deficit: float
    flow_lph: float
    water_liters: float
    duration_minutes: float
    weight: float
    status: str


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a value to an inclusive range."""
    return max(minimum, min(value, maximum))


def water_percentage(remaining: float, capacity: float) -> float:
    """Return the reservoir percentage."""
    if capacity <= 0:
        return 0.0
    return round(clamp(remaining / capacity * 100.0, 0.0, 100.0), 1)


def next_irrigation_slot(
    earliest: datetime, window_start: time, window_end: time
) -> datetime:
    """Return the first five-minute evaluation slot inside the watering window."""
    candidate = earliest.replace(second=0, microsecond=0)
    remainder = candidate.minute % 5
    if remainder or candidate < earliest:
        candidate += timedelta(minutes=5 - remainder if remainder else 5)
    for _ in range(24 * 12 + 1):
        current = candidate.time().replace(tzinfo=None)
        inside = (
            window_start <= current <= window_end
            if window_start <= window_end
            else current >= window_start or current <= window_end
        )
        if inside:
            return candidate
        candidate += timedelta(minutes=5)
    return candidate


def learned_duration(
    previous: float,
    temperature: float,
    moisture: float,
    low_threshold: float,
    high_threshold: float,
    flowerbox_volume: float,
    flow_rate: float,
) -> float:
    """Transpose the adaptive duration calculation from the ESPHome firmware."""
    moisture_factor = 0.0
    if moisture < low_threshold:
        moisture_factor = (low_threshold - moisture) ** 0.7 * 0.05
    elif moisture > high_threshold:
        moisture_factor = -5.0

    water_needed = flowerbox_volume * (low_threshold - moisture) / 100.0
    irrigation_time_needed = water_needed / flow_rate if flow_rate > 0 else 0.0
    irrigation_time_needed = min(irrigation_time_needed, 30.0)
    candidate = 0.8 * previous + 0.2 * (
        temperature * 0.1 + moisture_factor + irrigation_time_needed
    )
    candidate = clamp(candidate, 2.0, 30.0)
    return round(candidate if abs(candidate - previous) > 0.5 else previous, 1)


def calculate_bed_demand(
    *,
    moisture: float | None,
    plants: list[PlantProfile],
    substrate_volume_l: float,
    retention_coefficient: float,
    dripper_flow_lph: float,
    dripper_count: int,
    priority: float,
    temperature: float | None = None,
    target_override: tuple[float, float, float] | None = None,
    use_nominal_moisture: bool = False,
) -> BedDemand:
    """Calculate compatible targets and water demand for a bed."""
    if not plants:
        return BedDemand(False, 0, 0, 0, 0, 0, 0, 0, 0, 0, "unavailable")
    if target_override:
        minimum, ideal, maximum = target_override
    else:
        minimum = max(plant.moisture_minimum for plant in plants)
        maximum = min(plant.moisture_maximum for plant in plants)
        ideals = [plant.moisture_ideal for plant in plants]
        ideal = clamp(sum(ideals) / len(ideals), minimum, maximum)
    compatible = minimum < ideal < maximum
    flow = max(0.0, dripper_flow_lph * dripper_count)
    if not compatible:
        return BedDemand(
            False, minimum, ideal, maximum, 0, 0, flow, 0, 0, 0, "incompatible"
        )
    if moisture is None and use_nominal_moisture:
        moisture = minimum
    if moisture is None or flow <= 0:
        return BedDemand(
            True, minimum, ideal, maximum, 0, 0, flow, 0, 0, 0, "unavailable"
        )
    deficit = max(0.0, ideal - moisture)
    normalized = clamp(deficit / max(ideal - minimum, 1.0), 0.0, 2.0)
    water_coefficient = max(plant.water_coefficient for plant in plants)
    heat_coefficient = sum(plant.heat_coefficient for plant in plants) / len(plants)
    temperature_factor = 1.0
    if temperature is not None:
        temperature_factor = clamp(
            1.0 + (temperature - 20.0) * 0.01 * heat_coefficient, 0.8, 1.2
        )
    water_liters = substrate_volume_l * retention_coefficient * deficit / 100.0
    water_liters *= water_coefficient * temperature_factor
    duration = clamp(water_liters / flow * 60.0, 0.0, 30.0)
    status = "wet" if moisture >= maximum else "ok" if moisture >= minimum else "dry"
    return BedDemand(
        True,
        minimum,
        ideal,
        maximum,
        round(deficit, 1),
        round(normalized, 3),
        round(flow, 2),
        round(water_liters, 2),
        round(duration, 1),
        round(normalized * clamp(priority, 0.5, 2.0), 3),
        status,
    )


def weighted_global_duration(demands: list[BedDemand]) -> float:
    """Return the weighted compromise duration for all requesting beds."""
    active = [
        item
        for item in demands
        if item.compatible and item.weight > 0 and item.duration_minutes > 0
    ]
    total_weight = sum(item.weight for item in active)
    if total_weight <= 0:
        return 0.0
    return round(
        clamp(
            sum(item.duration_minutes * item.weight for item in active) / total_weight,
            0.0,
            30.0,
        ),
        1,
    )
