"""Plant and dripper catalogs for Drip Irrigation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class PlantProfile:
    """Water requirements for a plant."""

    id: str
    common_name: dict[str, str]
    scientific_name: str
    category: str
    moisture_minimum: float
    moisture_ideal: float
    moisture_maximum: float
    water_coefficient: float
    heat_coefficient: float
    rain_coefficient: float

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlantProfile:
        """Create a profile from catalog or subentry data."""
        moisture = data["moisture"]
        return cls(
            id=data["id"],
            common_name=dict(data["common_name"]),
            scientific_name=data["scientific_name"],
            category=data["category"],
            moisture_minimum=float(moisture["minimum"]),
            moisture_ideal=float(moisture["ideal"]),
            moisture_maximum=float(moisture["maximum"]),
            water_coefficient=float(data["water_coefficient"]),
            heat_coefficient=float(data["heat_coefficient"]),
            rain_coefficient=float(data["rain_coefficient"]),
        )


@dataclass(frozen=True, slots=True)
class DripperProfile:
    """Nominal dripper characteristics."""

    id: str
    name: dict[str, str]
    reference: str
    product_url: str
    image_url: str
    flow_lph: float
    adjustable: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DripperProfile:
        """Create a profile from catalog data."""
        return cls(
            data["id"],
            dict(data["name"]),
            data["reference"],
            data["product_url"],
            data["image_url"],
            float(data["flow_lph"]),
            bool(data["adjustable"]),
        )


def _load(filename: str) -> list[dict[str, Any]]:
    path = Path(__file__).parent / "data" / filename
    return json.loads(path.read_text(encoding="utf-8"))["profiles"]


def load_plant_catalog() -> dict[str, PlantProfile]:
    """Load and index built-in plant profiles."""
    return {item.id: item for item in map(PlantProfile.from_dict, _load("plants.json"))}


def load_dripper_catalog() -> dict[str, DripperProfile]:
    """Load and index built-in dripper profiles."""
    return {
        item.id: item for item in map(DripperProfile.from_dict, _load("drippers.json"))
    }
