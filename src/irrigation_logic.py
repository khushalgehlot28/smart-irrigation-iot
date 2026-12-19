"""Pure-Python irrigation decision logic.

This module has no hardware or network dependencies. The same rules are
mirrored in ``firmware/main.py`` for an ESP32 running MicroPython, and are
exercised directly by the simulator and the unit tests on a desktop.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IrrigationConfig:
    """Thresholds and safety limits for pump control.

    moisture_low:  start watering below this soil-moisture percentage.
    moisture_high: stop watering at/above this percentage (hysteresis band
                   between low and high prevents rapid pump cycling).
    max_runtime_minutes: hard safety cutoff for one continuous pump run.
    flow_rate_litres_per_minute: used only to estimate water usage.
    schedule_windows: (start_hour, end_hour) pairs, end exclusive, during
                      which watering is allowed.
    """

    moisture_low: float = 30.0
    moisture_high: float = 45.0
    max_runtime_minutes: float = 45.0
    flow_rate_litres_per_minute: float = 2.0
    schedule_windows: tuple = ((6, 9), (17, 20))

    def __post_init__(self):
        if not 0 <= self.moisture_low < self.moisture_high <= 100:
            raise ValueError("require 0 <= moisture_low < moisture_high <= 100")
        if self.max_runtime_minutes <= 0:
            raise ValueError("max_runtime_minutes must be positive")
        if self.flow_rate_litres_per_minute <= 0:
            raise ValueError("flow_rate_litres_per_minute must be positive")
        for start, end in self.schedule_windows:
            if not (0 <= start < end <= 24):
                raise ValueError(f"invalid schedule window: {(start, end)}")


@dataclass(frozen=True)
class Decision:
    pump_on: bool
    reason: str


def _validate_reading(moisture_pct, temperature_c, hour):
    if not 0 <= moisture_pct <= 100:
        raise ValueError(f"moisture_pct out of range 0-100: {moisture_pct}")
    if not -20 <= temperature_c <= 60:
        raise ValueError(f"temperature_c out of range -20..60: {temperature_c}")
    if not 0 <= hour <= 23:
        raise ValueError(f"hour out of range 0-23: {hour}")


def in_schedule(hour, config=IrrigationConfig()):
    """Return True if `hour` (0-23) falls in any watering window."""
    if not 0 <= hour <= 23:
        raise ValueError(f"hour out of range 0-23: {hour}")
    return any(start <= hour < end for start, end in config.schedule_windows)


def should_water(moisture_pct, temperature_c, hour, pump_on=False,
                 runtime_minutes=0.0, config=IrrigationConfig()):
    """Decide the pump state for one sensor reading.

    Rule order: input validation, safety max-runtime cutoff, moisture-high
    stop, schedule gate, moisture-low start, hysteresis hold.
    Returns a Decision(pump_on, reason).
    """
    _validate_reading(moisture_pct, temperature_c, hour)
    if runtime_minutes < 0:
        raise ValueError("runtime_minutes must be >= 0")

    if pump_on and runtime_minutes >= config.max_runtime_minutes:
        return Decision(False, "safety_max_runtime")
    if moisture_pct >= config.moisture_high:
        return Decision(False, "moisture_sufficient")
    if not in_schedule(hour, config):
        return Decision(False, "outside_schedule")
    if moisture_pct < config.moisture_low:
        return Decision(True, "moisture_below_low_threshold")
    if pump_on:
        # Inside the hysteresis band: keep watering until moisture_high.
        return Decision(True, "hysteresis_hold")
    return Decision(False, "moisture_in_band_pump_off")


def estimate_water_usage_litres(runtime_minutes, config=IrrigationConfig()):
    """Estimate litres delivered for a pump run at the configured flow."""
    if runtime_minutes < 0:
        raise ValueError("runtime_minutes must be >= 0")
    return round(runtime_minutes * config.flow_rate_litres_per_minute, 3)


def build_payload(device_id, moisture_pct, temperature_c, humidity_pct,
                  pump_on, timestamp):
    """Build an MQTT-style JSON-serialisable telemetry payload (a dict).

    No broker connection is made here; firmware publishes this dict as JSON
    to a topic such as ``irrigation/<device_id>/telemetry``.
    """
    if not device_id or not isinstance(device_id, str):
        raise ValueError("device_id must be a non-empty string")
    _validate_reading(moisture_pct, temperature_c, 0)
    if not 0 <= humidity_pct <= 100:
        raise ValueError(f"humidity_pct out of range 0-100: {humidity_pct}")
    return {
        "device_id": device_id,
        "timestamp": str(timestamp),
        "soil_moisture_pct": round(float(moisture_pct), 2),
        "temperature_c": round(float(temperature_c), 2),
        "humidity_pct": round(float(humidity_pct), 2),
        "pump_on": bool(pump_on),
    }
