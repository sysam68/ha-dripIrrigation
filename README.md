# Drip Irrigation for Home Assistant

`ha-dripIrrigation` is a custom Home Assistant integration that turns one pump
switch and optional soil-moisture sensors into a multi-bed drip-irrigation
controller.

The original use case uses:

- ThirdReality Smart Soil Moisture Sensor Gen2;
- Shelly Outdoor Plug S Gen3;
- an optional Home Assistant weather entity;
- an optional local rain sensor, binary or quantitative.

The physical entities remain owned by their native integrations. All settings,
commands, calculated sensors, safety status, and daily counters are grouped
under the virtual **Drip irrigation** hub. Each planting bed is represented by
a child device without modifying the physical ThirdReality, Rain Bird, Shelly,
or weather devices.

## Installation

### Manual

Copy `custom_components/drip_irrigation` into the `custom_components` directory
of your Home Assistant configuration, restart Home Assistant, then select:

**Settings → Devices & services → Add integration → Drip Irrigation**

Choose the pump switch and optional weather/rain entities. Then open the
integration and add one or more **Planting bed** subentries. A moisture sensor
is optional and may be shared by several beds.

### HACS custom repository

HACS requires a public GitHub repository. After making this repository public,
add it as an **Integration** custom repository in HACS, install it, restart Home
Assistant, and use the same configuration flow.

## Behavior

- Built-in catalog of ten plants and the actual GARDENA equipment: 2 L/h inline
  drip head (13317-20), adjustable 1–8 L/h inline drip head (13314-20), and
  small-area spray nozzle (13316-20).
- The spray nozzle's flow is user-configured because GARDENA specifies its
  adjustable Ø 10–40 cm coverage but does not publish a nominal flow rate.

| Equipment | Official product image | Flow |
| --- | --- | --- |
| [GARDENA Inline Drip Head 13317-20](https://www.gardena.com/int/products/watering/micro-drip-system/inline-drip-head/970629401.html) | <img src="https://media.husqvarnagroup.com/image/XA-280087.png" alt="GARDENA Inline Drip Head 2 L/h" width="140"> | 2 L/h |
| [GARDENA Adjustable Inline Drip Head 13314-20](https://www.gardena.com/int/products/watering/micro-drip-system/adjustable-inline-drip-head/970629001.html) | <img src="https://media.husqvarnagroup.com/image/PK-801248.png" alt="GARDENA Adjustable Inline Drip Head 1–8 L/h" width="140"> | 1–8 L/h |
| [GARDENA Small Area Spray Nozzle 13316-20](https://www.gardena.com/int/products/watering/micro-drip-system/small-area-spray-nozzle/970629301.html) | <img src="https://media.husqvarnagroup.com/image/IP-644157.png" alt="GARDENA Small Area Spray Nozzle" width="140"> | User-measured |

Product images are loaded from GARDENA's official media host and are not
redistributed by this repository.
- Per-bed substrate volume, retention, dripper count, priority, plants, and
  optional target overrides.
- Plant target intersection; incompatible beds are excluded from automation.
- Per-bed deficit, required volume, installed flow, recommended duration, and
  watering-status sensors.
- Sensorless beds use a nominal deficit from the shared minimum plant target.
  A configured sensor that remains unavailable uses the same fallback after a
  persistent configurable delay of 12 hours by default.
- A per-bed moisture-source sensor distinguishes measured, nominal, fallback,
  and unavailable operation without presenting estimated moisture as a physical
  reading.
- A weighted shared-circuit duration capped at 30 minutes, with under-watering
  and over-watering risk indicators for each bed.
- Automatic cycles evaluated every five minutes in the configurable 05:00–08:00
  window, with a configurable minimum interval (12 hours by default).
- Local rain immediately stops an automatic cycle and starts a persistent
  cooldown when rain ends. Forecast rain over the next 12 hours can also block
  automatic watering.
- Manual command and one-minute testing remain available while rain inhibition
  is visible on the controller.
- Virtual reservoir tracking based on configured pump flow.
- Refill warning and hard stop thresholds.
- Daily water, duration, and cycle counters reset at midnight.
- Persistent controller settings and counters.

## Known limitations

- Water consumption and reservoir level are estimates derived from pump flow;
  they are not physical meter readings.
- Home Assistant must be running for scheduling, timing, and safety logic.
- One controller instance and one shared pump circuit are supported. A reserved
  per-bed valve entity can be recorded but is not controlled in this version.
- Configured soil sensors must expose numeric percentage states. Invalid or
  unavailable states start the configured fallback delay.
- A custom plant profile referenced by a bed is restored if removal is
  attempted. Reconfigure the bed first when the profile must be deleted.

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
