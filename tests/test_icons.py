"""Tests for explicit Material Design icons."""

from pathlib import Path

from homeassistant.helpers.entity import EntityCategory

from custom_components.drip_irrigation.binary_sensor import (
    DESCRIPTIONS as BINARY_SENSOR_DESCRIPTIONS,
)
from custom_components.drip_irrigation.button import DESCRIPTIONS as BUTTON_DESCRIPTIONS
from custom_components.drip_irrigation.number import DESCRIPTIONS as NUMBER_DESCRIPTIONS
from custom_components.drip_irrigation.sensor import (
    BED_SENSOR_ICONS,
    BED_SENSOR_KEYS,
)
from custom_components.drip_irrigation.sensor import (
    DESCRIPTIONS as SENSOR_DESCRIPTIONS,
)
from custom_components.drip_irrigation.switch import (
    DripIrrigationAutomaticMode,
    DripIrrigationManualCommand,
)


def test_all_controller_entities_define_mdi_icons() -> None:
    """Controller entities do not fall back to generic domain icons."""
    descriptions = (
        *BINARY_SENSOR_DESCRIPTIONS,
        *BUTTON_DESCRIPTIONS,
        *NUMBER_DESCRIPTIONS,
        *SENSOR_DESCRIPTIONS,
        DripIrrigationAutomaticMode.entity_description,
        DripIrrigationManualCommand.entity_description,
    )
    assert all(description.icon.startswith("mdi:") for description in descriptions)


def test_all_bed_sensors_define_mdi_icons() -> None:
    """Every calculated bed sensor has a dedicated icon."""
    assert set(BED_SENSOR_ICONS) == set(BED_SENSOR_KEYS)
    assert all(icon.startswith("mdi:") for icon in BED_SENSOR_ICONS.values())


def test_water_remaining_is_exposed_as_read_only_sensor() -> None:
    """Water remaining must not be exposed as an editable number."""
    assert "water_remaining" not in {
        description.key for description in NUMBER_DESCRIPTIONS
    }
    assert "water_remaining" in {description.key for description in SENSOR_DESCRIPTIONS}


def test_controller_settings_use_home_assistant_entity_groups() -> None:
    """Editable controller settings are grouped as configuration entities."""
    descriptions = {description.key: description for description in NUMBER_DESCRIPTIONS}
    assert set(descriptions) == {
        "water_capacity",
        "refill_threshold",
        "stop_threshold",
    }
    assert all(
        description.entity_category is EntityCategory.CONFIG
        for description in descriptions.values()
    )


def test_operational_switches_are_grouped_with_controls() -> None:
    """Automatic and manual modes stay in the main Home Assistant controls."""
    assert DripIrrigationAutomaticMode.entity_description.entity_category is None
    assert DripIrrigationManualCommand.entity_description.entity_category is None


def test_total_network_flow_is_exposed_as_read_only_sensor() -> None:
    """Calculated network flow must not be editable."""
    assert "flow_rate" not in {description.key for description in NUMBER_DESCRIPTIONS}
    assert "flow_rate" in {description.key for description in SENSOR_DESCRIPTIONS}


def test_hacs_and_integration_brand_icons_match() -> None:
    """HACS and the installed integration use the same brand icon."""
    root = Path(__file__).parents[1]
    assert (root / "brand/icon.png").read_bytes() == (
        root / "custom_components/drip_irrigation/brand/icon.png"
    ).read_bytes()
