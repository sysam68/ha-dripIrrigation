# Drip Irrigation for Home Assistant

`ha-dripIrrigation` is a custom Home Assistant integration that turns an
existing soil-moisture sensor and pump switch into one logical drip-irrigation
controller device.

The original use case uses:

- ThirdReality Smart Soil Moisture Sensor Gen2;
- Shelly Outdoor Plug S Gen3;
- an optional Home Assistant weather entity.

The physical entities remain owned by their native integrations. All settings,
commands, calculated sensors, safety status, and daily counters are grouped
under the virtual **Drip irrigation** device.

## Installation

### Manual

Copy `custom_components/drip_irrigation` into the `custom_components` directory
of your Home Assistant configuration, restart Home Assistant, then select:

**Settings → Devices & services → Add integration → Drip Irrigation**

Choose the soil-moisture sensor, pump switch, and optional weather entity.

### HACS custom repository

HACS requires a public GitHub repository. After making this repository public,
add it as an **Integration** custom repository in HACS, install it, restart Home
Assistant, and use the same configuration flow.

## Behavior

- Automatic and manual modes.
- Configurable daily start time.
- Adaptive duration recalculated every four hours.
- Automatic cycle skipped when soil moisture is unavailable or above the high
  threshold.
- Virtual reservoir tracking based on configured pump flow.
- Refill warning and hard stop thresholds.
- One-minute test cycle.
- Daily water, duration, and cycle counters reset at midnight.
- Persistent controller settings and counters.

## Known limitations

- Water consumption and reservoir level are estimates derived from pump flow;
  they are not physical meter readings.
- Home Assistant must be running for scheduling, timing, and safety logic.
- One controller instance is supported in version 0.1.0.
- The source sensor must expose a numeric percentage state.

## Migration reference

The previous Home Assistant YAML implementation is retained under
`migration/yaml`. Disable that package after installing and validating this
integration to prevent duplicate controls.

## Development

```bash
uv sync --python 3.14
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
