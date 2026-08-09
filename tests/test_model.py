"""Tests for irrigation calculations."""

from custom_components.drip_irrigation.model import learned_duration, water_percentage


def test_water_percentage_is_clamped() -> None:
    """Reservoir percentage stays within physical bounds."""
    assert water_percentage(100, 200) == 50
    assert water_percentage(300, 200) == 100
    assert water_percentage(-1, 200) == 0
    assert water_percentage(100, 0) == 0


def test_learned_duration_preserves_small_changes() -> None:
    """Changes below the learning threshold are ignored."""
    assert learned_duration(2, 20, 30, 30, 50, 116, 32.5) == 2


def test_learned_duration_is_bounded() -> None:
    """Adaptive duration remains within ESPHome bounds."""
    assert learned_duration(2, -20, 100, 30, 50, 116, 32.5) == 2
    assert learned_duration(30, 100, 0, 50, 80, 500, 1) == 30
