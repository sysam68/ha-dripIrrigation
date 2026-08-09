"""Pure calculations for Drip Irrigation."""

from __future__ import annotations


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a value to an inclusive range."""
    return max(minimum, min(value, maximum))


def water_percentage(remaining: float, capacity: float) -> float:
    """Return the reservoir percentage."""
    if capacity <= 0:
        return 0.0
    return round(clamp(remaining / capacity * 100.0, 0.0, 100.0), 1)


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
