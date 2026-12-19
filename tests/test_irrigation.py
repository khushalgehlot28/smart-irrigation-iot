import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.irrigation_logic import (IrrigationConfig, build_payload,
                                  estimate_water_usage_litres, in_schedule,
                                  should_water)
from src.simulator import simulate_day
from firmware.main import adc_to_moisture_pct, decide


class TestDecisionLogic(unittest.TestCase):
    def test_starts_below_low_threshold_in_schedule(self):
        d = should_water(20, 30, hour=7)
        self.assertTrue(d.pump_on)
        self.assertEqual(d.reason, "moisture_below_low_threshold")

    def test_does_not_start_in_hysteresis_band(self):
        d = should_water(38, 30, hour=7, pump_on=False)
        self.assertFalse(d.pump_on)

    def test_hysteresis_holds_until_high_threshold(self):
        d = should_water(38, 30, hour=7, pump_on=True, runtime_minutes=5)
        self.assertTrue(d.pump_on)
        self.assertEqual(d.reason, "hysteresis_hold")
        d = should_water(45, 30, hour=7, pump_on=True, runtime_minutes=5)
        self.assertFalse(d.pump_on)
        self.assertEqual(d.reason, "moisture_sufficient")

    def test_safety_max_runtime_cutoff(self):
        d = should_water(10, 30, hour=7, pump_on=True, runtime_minutes=45)
        self.assertFalse(d.pump_on)
        self.assertEqual(d.reason, "safety_max_runtime")

    def test_outside_schedule_never_starts(self):
        for hour in (0, 12, 23):
            self.assertFalse(should_water(10, 30, hour=hour).pump_on)
        self.assertTrue(in_schedule(6))
        self.assertTrue(in_schedule(19))
        self.assertFalse(in_schedule(9))

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            should_water(101, 30, hour=7)
        with self.assertRaises(ValueError):
            should_water(20, 30, hour=24)
        with self.assertRaises(ValueError):
            IrrigationConfig(moisture_low=50, moisture_high=40)

    def test_water_usage_estimate(self):
        self.assertEqual(estimate_water_usage_litres(10), 20.0)
        with self.assertRaises(ValueError):
            estimate_water_usage_litres(-1)


class TestPayloadAndFirmwareHelpers(unittest.TestCase):
    def test_payload_format_is_json_serialisable(self):
        payload = build_payload("dev-1", 25.5, 31.2, 55, True,
                                "2026-01-01T07:00:00")
        parsed = json.loads(json.dumps(payload))
        self.assertEqual(parsed["device_id"], "dev-1")
        self.assertEqual(parsed["soil_moisture_pct"], 25.5)
        self.assertIs(parsed["pump_on"], True)
        with self.assertRaises(ValueError):
            build_payload("", 25, 30, 50, False, "t")
        with self.assertRaises(ValueError):
            build_payload("dev-1", 25, 30, 150, False, "t")

    def test_firmware_decide_mirrors_logic(self):
        self.assertEqual(decide(20, 7, False, 0)[0], True)
        self.assertEqual(decide(38, 7, True, 5)[1], "hysteresis_hold")
        self.assertEqual(decide(10, 7, True, 45)[1], "safety_max_runtime")

    def test_adc_conversion_clamps(self):
        self.assertEqual(adc_to_moisture_pct(3200, 3200, 1200), 0.0)
        self.assertEqual(adc_to_moisture_pct(1200, 3200, 1200), 100.0)
        self.assertEqual(adc_to_moisture_pct(9999, 3200, 1200), 0.0)


class TestSimulator(unittest.TestCase):
    def test_simulator_day_sane_totals(self):
        readings, summary = simulate_day(seed=42, step_minutes=15)
        self.assertEqual(len(readings), 96)
        self.assertTrue(summary["simulated"])
        self.assertGreaterEqual(summary["pump_cycles"], 1)
        self.assertGreater(summary["estimated_water_litres"], 0)
        self.assertLessEqual(summary["pump_runtime_minutes"], 1440)
        for r in readings:
            self.assertTrue(0 <= r["soil_moisture_pct"] <= 100)

    def test_simulator_is_deterministic(self):
        self.assertEqual(simulate_day(seed=3)[1], simulate_day(seed=3)[1])


if __name__ == "__main__":
    unittest.main()
