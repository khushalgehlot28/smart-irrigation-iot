"""Desktop simulator: one simulated day of sensor readings + decisions.

This is a SIMULATOR, not real hardware. It generates deterministic,
clearly-labelled sample data so the decision logic can be run and tested
without an ESP32, sensors, or a pump.

Run from the project root:
    python3 -m src.simulator
    python3 -m src.simulator --seed 7 --step-minutes 30
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow `python3 src/simulator.py`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from src.irrigation_logic import (IrrigationConfig, build_payload,
                                      estimate_water_usage_litres, should_water)
else:
    from .irrigation_logic import (IrrigationConfig, build_payload,
                                   estimate_water_usage_litres, should_water)


def simulate_day(seed=42, step_minutes=15, config=IrrigationConfig(),
                 start_moisture=26.0):
    """Simulate 24 hours. Returns (readings, summary).

    Soil dries faster when hot; watering raises moisture. Each step the
    shared decision logic sets the pump state for that step.
    """
    if step_minutes <= 0 or 1440 % step_minutes:
        raise ValueError("step_minutes must divide 1440")
    rng = random.Random(seed)
    moisture = float(start_moisture)
    pump_on = False
    runtime = 0.0          # continuous minutes in the current pump run
    total_runtime = 0.0
    cycles = 0
    readings = []

    for step in range(1440 // step_minutes):
        minute = step * step_minutes
        hour = minute // 60
        # Diurnal temperature curve peaking mid-afternoon, plus small noise.
        temperature = 28 + 7 * math.sin((hour - 9) / 24 * 2 * math.pi)
        temperature += rng.uniform(-0.8, 0.8)
        humidity = max(25.0, min(90.0, 68 - (temperature - 28) * 2.2
                                 + rng.uniform(-3, 3)))

        decision = should_water(moisture, temperature, hour,
                                pump_on=pump_on, runtime_minutes=runtime,
                                config=config)
        if decision.pump_on and not pump_on:
            cycles += 1
            runtime = 0.0
        pump_on = decision.pump_on

        timestamp = f"2026-01-01T{hour:02d}:{minute % 60:02d}:00"
        payload = build_payload("sim-esp32-01", moisture, temperature,
                                humidity, pump_on, timestamp)
        payload["reason"] = decision.reason
        readings.append(payload)

        # Advance soil moisture over this step.
        if pump_on:
            moisture += 0.7 * step_minutes
            runtime += step_minutes
            total_runtime += step_minutes
        else:
            runtime = 0.0
            drying = 0.015 + max(0.0, temperature - 28) * 0.004
            moisture -= drying * step_minutes
        moisture = max(5.0, min(95.0, moisture))

    moistures = [r["soil_moisture_pct"] for r in readings]
    summary = {
        "simulated": True,
        "seed": seed,
        "step_minutes": step_minutes,
        "readings": len(readings),
        "pump_cycles": cycles,
        "pump_runtime_minutes": total_runtime,
        "estimated_water_litres": estimate_water_usage_litres(total_runtime, config),
        "avg_moisture_pct": round(sum(moistures) / len(moistures), 2),
        "min_moisture_pct": round(min(moistures), 2),
        "max_moisture_pct": round(max(moistures), 2),
    }
    return readings, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--step-minutes", type=int, default=15)
    parser.add_argument("--json", action="store_true",
                        help="print readings + summary as JSON")
    args = parser.parse_args(argv)
    readings, summary = simulate_day(seed=args.seed, step_minutes=args.step_minutes)
    if args.json:
        print(json.dumps({"summary": summary, "readings": readings}, indent=2))
        return 0
    print("Smart Irrigation SIMULATOR (sample data, no real hardware)")
    for r in readings:
        print(f"{r['timestamp'][11:16]}  moisture={r['soil_moisture_pct']:5.1f}%  "
              f"temp={r['temperature_c']:4.1f}C  humidity={r['humidity_pct']:4.1f}%  "
              f"pump={'ON ' if r['pump_on'] else 'off'}  ({r['reason']})")
    print("\nSummary:", json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
