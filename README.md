# Smart Irrigation IoT (ESP32 + Simulator)

Threshold-based smart irrigation: soil-moisture and temperature/humidity
sensing, hysteresis pump control with a safety max-runtime cutoff, scheduled
watering windows, MQTT-style JSON telemetry, a desktop simulator, and a
static dashboard demo.

> **Simulator vs. real hardware — read this first**
> - `firmware/` is MicroPython code written for an **ESP32** with a capacitive
>   soil-moisture sensor, a DHT22, and a relay-driven pump. It was **not
>   tested on a physical device** in this repo's development environment.
> - The **runnable, tested demo** is the desktop simulator
>   (`python3 -m src.simulator`) and `dashboard/index.html`, which use
>   clearly-labelled simulated sample data. No real sensors, pump, Wi-Fi, or
>   MQTT broker are contacted by the simulator or dashboard.

## Problem statement

Manual watering wastes water and is easy to forget or overdo. This project
automates the decision: water only when soil moisture drops below a low
threshold, stop at a higher threshold (hysteresis, so the pump does not
rapidly cycle), only during morning/evening schedule windows, and never for
longer than a hard safety limit in one continuous run.

## Key features

- Pure-Python decision logic (`src/irrigation_logic.py`): low/high moisture
  thresholds with hysteresis, schedule windows (06:00–09:00, 17:00–20:00),
  45-minute safety max-runtime cutoff, input validation, water-usage
  estimation, MQTT-style JSON payload builder.
- ESP32 MicroPython firmware (`firmware/main.py`): sensor abstraction
  (ADC soil sensor with dry/wet calibration, DHT22), pump relay control,
  same decision rules, payload publishing (prints to serial until an MQTT
  client is wired up in deployment), pump forced off on any error.
- Deterministic desktop simulator (`src/simulator.py`): generates a full day
  of sensor readings (15-minute steps) and pump decisions with a summary
  (cycles, runtime, estimated litres). Same seed → same output.
- Static dashboard (`dashboard/index.html`): responsive page with summary
  cards, an SVG moisture chart with threshold lines and pump-on markers, a
  time scrubber, and an hourly table — driven by embedded simulated data.
- Unit tests for thresholds/hysteresis, safety cutoff, schedule gate,
  payload format, firmware helper functions, and simulator sanity.

## Tech stack

- Python 3.12 standard library only (simulator, logic, tests)
- MicroPython on ESP32 (firmware; `machine`, `dht` modules on-device)
- Vanilla HTML/CSS/JavaScript + inline SVG (dashboard, no build step)
- MQTT-style JSON payloads (topic `irrigation/<device_id>/telemetry`)

## Installation

No dependencies to install. You need Python 3.10+ for the simulator/tests:

```bash
git clone <this-repo-url>
cd smart-irrigation-iot
python3 --version
```

`requirements.txt` is intentionally empty of packages (stdlib only).

## Setup / run

```bash
# Run the simulator (one simulated day, seed 42)
python3 -m src.simulator
python3 -m src.simulator --seed 7 --step-minutes 30
python3 -m src.simulator --json > data/sample_day.json   # regenerate sample data

# Run the tests
python3 -m unittest discover -s tests -v

# View the dashboard demo (no server needed)
# open dashboard/index.html in a browser, or:
python3 -m http.server 8000   # then visit http://localhost:8000/dashboard/
```

### Deploying the firmware (untested on hardware here)

1. Flash MicroPython to an ESP32.
2. Edit `firmware/config.py`: replace every `YOUR_*` placeholder (Wi-Fi,
   MQTT broker/credentials), set GPIO pins and ADC dry/wet calibration.
   **Never commit real credentials.**
3. Copy `firmware/main.py` and `firmware/config.py` to the device
   (e.g. `mpremote cp firmware/main.py :main.py`).
4. Wire the soil sensor, DHT22, and relay as per the pin constants; reset
   the board. Until an MQTT client is connected in `main()`, telemetry
   payloads are printed to the serial console.

## Folder structure

```
smart-irrigation-iot/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt          # stdlib only — no packages
├── firmware/
│   ├── main.py               # ESP32 MicroPython firmware (hardware)
│   └── config.py             # placeholder settings — no real credentials
├── src/
│   ├── irrigation_logic.py   # shared pure-Python decision logic
│   └── simulator.py          # desktop simulator (runnable demo)
├── dashboard/
│   └── index.html            # static dashboard, embedded simulated data
├── data/
│   └── sample_day.json       # simulator output, seed 42 (sample data)
└── tests/
    └── test_irrigation.py
```

## API / payload documentation

There is no HTTP API. The device telemetry contract is the MQTT-style JSON
payload built by `build_payload()`:

```json
{
  "device_id": "sim-esp32-01",
  "timestamp": "2026-01-01T06:00:00",
  "soil_moisture_pct": 20.6,
  "temperature_c": 23.8,
  "humidity_pct": 76.3,
  "pump_on": true
}
```

Published to topic `irrigation/<device_id>/telemetry` on a real deployment.
Decision reasons returned by `should_water()`: `moisture_below_low_threshold`,
`hysteresis_hold`, `moisture_sufficient`, `moisture_in_band_pump_off`,
`outside_schedule`, `safety_max_runtime`.

## Database schema

No database. The simulator emits JSON readings (`data/sample_day.json`:
`summary` + `readings[]`, each reading as in the payload above plus a
`reason` field). A production deployment would store payloads in a
time-series database keyed by `(device_id, timestamp)`.

## Demo note

No screenshots are faked: open `dashboard/index.html` for the runnable demo.
Sample day (seed 42): 96 readings, 2 pump cycles, 75 pump-minutes,
≈150 litres estimated, average moisture 38.49%.

## Future improvements

- Test on physical ESP32 hardware; calibrate ADC thresholds per soil/sensor.
- Wire up Wi-Fi + `umqtt.simple` publishing and remote pump commands.
- Weather-forecast-aware skipping (rain expected → delay watering).
- Multiple zones/valves, per-zone thresholds, leak/flow anomaly detection.
- Persist telemetry and chart history in the dashboard from a real backend.

## License

MIT — see [LICENSE](LICENSE). Copyright 2026 Khushal Gehlot.
