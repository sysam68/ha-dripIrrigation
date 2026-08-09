"""Tests for irrigation catalogs and calculations."""

from datetime import UTC, datetime, time
from types import SimpleNamespace

from custom_components.drip_irrigation.catalog import (
    PlantProfile,
    configured_drippers,
    installed_dripper_flow,
    load_dripper_catalog,
    load_plant_catalog,
)
from custom_components.drip_irrigation.const import (
    CONF_CUSTOM_FLOW,
    CONF_DRIPPER_COUNT,
    CONF_DRIPPER_PROFILE,
    CONF_DRIPPERS,
)
from custom_components.drip_irrigation.controller import DripIrrigationController
from custom_components.drip_irrigation.model import (
    calculate_bed_demand,
    next_irrigation_slot,
    water_percentage,
    weighted_global_duration,
)


def test_water_percentage_is_clamped() -> None:
    """Reservoir percentage stays within physical bounds."""
    assert water_percentage(100, 200) == 50
    assert water_percentage(300, 200) == 100
    assert water_percentage(-1, 200) == 0
    assert water_percentage(100, 0) == 0


def test_total_network_flow_sums_installed_bed_flow() -> None:
    """Shared-network flow is calculated from all installed bed drippers."""
    controller = object.__new__(DripIrrigationController)
    controller.beds = {
        "one": SimpleNamespace(installed_flow_lph=6),
        "two": SimpleNamespace(installed_flow_lph=9),
    }
    assert controller.total_network_flow == 15


def test_mixed_dripper_rows_calculate_installed_flow() -> None:
    """Each dripper type contributes its own quantity and configured unit flow."""
    data = {
        CONF_DRIPPERS: [
            {
                CONF_DRIPPER_PROFILE: "gardena_inline_2",
                CONF_DRIPPER_COUNT: 3,
                CONF_CUSTOM_FLOW: 8,
            },
            {
                CONF_DRIPPER_PROFILE: "gardena_adjustable_inline_1_8",
                CONF_DRIPPER_COUNT: 2,
                CONF_CUSTOM_FLOW: 4.5,
            },
            {
                CONF_DRIPPER_PROFILE: "gardena_small_area_spray",
                CONF_DRIPPER_COUNT: 1,
                CONF_CUSTOM_FLOW: 7,
            },
        ]
    }
    assert installed_dripper_flow(data) == 40


def test_legacy_single_dripper_configuration_is_normalized() -> None:
    """Existing beds remain usable before their version-three migration."""
    rows = configured_drippers(
        {
            CONF_DRIPPER_PROFILE: "fixed_4",
            CONF_DRIPPER_COUNT: 3,
        }
    )
    assert rows == [
        {
            CONF_DRIPPER_PROFILE: "gardena_adjustable_inline_1_8",
            CONF_DRIPPER_COUNT: 3,
            CONF_CUSTOM_FLOW: 4,
        }
    ]
    assert installed_dripper_flow({CONF_DRIPPERS: rows}) == 12


def test_next_irrigation_slot_uses_five_minute_window_slots() -> None:
    """Scheduling rounds forward and waits for the configured watering window."""
    assert next_irrigation_slot(
        datetime(2026, 8, 9, 6, 2, 30, tzinfo=UTC), time(5), time(8)
    ) == datetime(2026, 8, 9, 6, 5, tzinfo=UTC)
    assert next_irrigation_slot(
        datetime(2026, 8, 9, 9, 0, tzinfo=UTC), time(5), time(8)
    ) == datetime(2026, 8, 10, 5, 0, tzinfo=UTC)


def test_next_irrigation_slot_supports_overnight_windows() -> None:
    """A watering window may cross midnight."""
    assert next_irrigation_slot(
        datetime(2026, 8, 9, 23, 2, tzinfo=UTC), time(22), time(2)
    ) == datetime(2026, 8, 9, 23, 5, tzinfo=UTC)


def test_catalogs_have_unique_valid_profiles() -> None:
    """Built-in catalog identifiers and horticultural ranges are valid."""
    plants = load_plant_catalog()
    drippers = load_dripper_catalog()
    assert len(plants) == 10
    assert "camellia_japonica" in plants
    assert set(drippers) == {
        "gardena_inline_2",
        "gardena_adjustable_inline_1_8",
        "gardena_small_area_spray",
    }
    assert drippers["gardena_inline_2"].flow_lph == 2
    assert not drippers["gardena_inline_2"].adjustable
    assert drippers["gardena_adjustable_inline_1_8"].adjustable
    assert drippers["gardena_small_area_spray"].flow_lph == 0
    assert all(
        profile.product_url.startswith("https://www.gardena.com/")
        for profile in drippers.values()
    )
    assert all(
        profile.image_url.startswith("https://media.husqvarnagroup.com/")
        for profile in drippers.values()
    )
    assert all(
        plant.moisture_minimum < plant.moisture_ideal < plant.moisture_maximum
        for plant in plants.values()
    )


def test_bed_demand_intersects_ranges_and_calculates_flow() -> None:
    """Compatible plants share an intersection and installed dripper flow."""
    plants = load_plant_catalog()
    selected = [plants["laurus_nobilis"], plants["viburnum_tinus"]]
    demand = calculate_bed_demand(
        moisture=20,
        plants=selected,
        substrate_volume_l=20,
        retention_coefficient=0.5,
        dripper_flow_lph=2,
        dripper_count=3,
        priority=1,
        temperature=40,
    )
    assert demand.compatible
    assert demand.target_minimum == max(item.moisture_minimum for item in selected)
    assert demand.target_maximum == min(item.moisture_maximum for item in selected)
    assert demand.flow_lph == 6
    assert 0 < demand.duration_minutes <= 30


def test_nominal_demand_uses_the_shared_minimum_target() -> None:
    """Sensorless demand assumes moisture at the common minimum target."""
    plants = load_plant_catalog()
    selected = [plants["phillyrea_angustifolia"], plants["laurus_nobilis"]]
    demand = calculate_bed_demand(
        moisture=None,
        plants=selected,
        substrate_volume_l=100,
        retention_coefficient=0.5,
        dripper_flow_lph=10,
        dripper_count=1,
        priority=1,
        use_nominal_moisture=True,
    )
    assert demand.compatible
    assert demand.target_minimum == 25
    assert demand.target_ideal == 35
    assert demand.deficit == 10
    assert demand.water_liters == 3.5
    assert demand.duration_minutes == 21


def _profile(
    profile_id: str, minimum: float, ideal: float, maximum: float
) -> PlantProfile:
    return PlantProfile(
        profile_id,
        {"fr": profile_id},
        profile_id,
        "test",
        minimum,
        ideal,
        maximum,
        1,
        1,
        1,
    )


def test_incompatible_plants_are_excluded() -> None:
    """Disjoint plant ranges make a bed ineligible for automation."""
    demand = calculate_bed_demand(
        moisture=20,
        plants=[_profile("dry", 10, 20, 30), _profile("wet", 50, 60, 70)],
        substrate_volume_l=50,
        retention_coefficient=0.5,
        dripper_flow_lph=2,
        dripper_count=2,
        priority=1,
    )
    assert not demand.compatible
    assert weighted_global_duration([demand]) == 0


def test_compatible_plants_remain_compatible_without_moisture_or_flow() -> None:
    """Sensor or irrigation availability does not change plant compatibility."""
    plants = load_plant_catalog()
    selected = [
        plants["phillyrea_angustifolia"],
        plants["ligustrum_japonicum_texanum"],
    ]

    unavailable_sensor = calculate_bed_demand(
        moisture=None,
        plants=selected,
        substrate_volume_l=50,
        retention_coefficient=0.5,
        dripper_flow_lph=2,
        dripper_count=2,
        priority=1,
    )
    unavailable_flow = calculate_bed_demand(
        moisture=30,
        plants=selected,
        substrate_volume_l=50,
        retention_coefficient=0.5,
        dripper_flow_lph=0,
        dripper_count=2,
        priority=1,
    )

    assert unavailable_sensor.compatible
    assert unavailable_sensor.status == "unavailable"
    assert unavailable_flow.compatible
    assert unavailable_flow.status == "unavailable"
    assert unavailable_sensor.target_minimum == 28
    assert unavailable_sensor.target_ideal == 36
    assert unavailable_sensor.target_maximum == 50


def test_weighted_compromise_favors_priority_and_is_bounded() -> None:
    """The shared duration is weighted by normalized deficit and priority."""
    plant = _profile("plant", 30, 50, 70)
    low = calculate_bed_demand(
        moisture=40,
        plants=[plant],
        substrate_volume_l=20,
        retention_coefficient=0.5,
        dripper_flow_lph=4,
        dripper_count=2,
        priority=0.5,
    )
    high = calculate_bed_demand(
        moisture=20,
        plants=[plant],
        substrate_volume_l=300,
        retention_coefficient=1,
        dripper_flow_lph=1,
        dripper_count=1,
        priority=2,
    )
    duration = weighted_global_duration([low, high])
    assert low.duration_minutes < duration <= high.duration_minutes
    assert duration <= 30


def test_temperature_adjustment_is_bounded_to_twenty_percent() -> None:
    """Extreme temperatures cannot change demand by more than ±20 percent."""
    plant = _profile("plant", 30, 50, 70)

    def liters(temperature: float) -> float:
        return calculate_bed_demand(
            moisture=40,
            plants=[plant],
            substrate_volume_l=100,
            retention_coefficient=0.5,
            dripper_flow_lph=8,
            dripper_count=4,
            priority=1,
            temperature=temperature,
        ).water_liters

    baseline = liters(20)
    assert liters(100) == round(baseline * 1.2, 2)
    assert liters(-100) == round(baseline * 0.8, 2)
