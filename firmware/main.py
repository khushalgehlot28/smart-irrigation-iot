"""ESP32 MicroPython firmware for smart irrigation.

STATUS: written for ESP32 hardware running MicroPython. It was NOT tested
on a physical device in this repository's development environment; the
runnable, tested demo is the desktop simulator (`python3 -m src.simulator`),
which shares the same decision rules (src/irrigation_logic.py).

On the device: copy this file and config.py to the ESP32 (e.g. with
mpremote / Thonny), fill in config.py placeholders, and reset the board.
Sensor access is abstracted so the logic can be read and unit-checked
without hardware: the `machine` import is guarded.
"""
import json
import time

try:
    import machine  # MicroPython only
except ImportError:  # desktop: hardware classes raise if instantiated
    machine = None

try:
    import config
except ImportError:  # when imported as firmware.main on desktop
    from firmware import config


def adc_to_moisture_pct(raw, adc_dry, adc_wet):
    """Map a capacitive-sensor ADC reading to 0-100% (clamped)."""
    if adc_dry == adc_wet:
        raise ValueError("adc_dry and adc_wet must differ")
    pct = (adc_dry - raw) / (adc_dry - adc_wet) * 100.0
    return max(0.0, min(100.0, pct))


def decide(moisture_pct, hour, pump_on, runtime_minutes):
    """Threshold + hysteresis + schedule + safety cutoff (mirrors
    src/irrigation_logic.should_water). Returns (pump_on, reason)."""
    if pump_on and runtime_minutes >= config.MAX_RUNTIME_MINUTES:
        return False, "safety_max_runtime"
    if moisture_pct >= config.MOISTURE_HIGH:
        return False, "moisture_sufficient"
    if not any(start <= hour < end for start, end in config.SCHEDULE_WINDOWS):
        return False, "outside_schedule"
    if moisture_pct < config.MOISTURE_LOW:
        return True, "moisture_below_low_threshold"
    if pump_on:
        return True, "hysteresis_hold"
    return False, "moisture_in_band_pump_off"


def build_payload(moisture_pct, temperature_c, humidity_pct, pump_on, timestamp):
    """MQTT-style JSON telemetry payload (dict, ready for json.dumps)."""
    return {
        "device_id": config.DEVICE_ID,
        "timestamp": str(timestamp),
        "soil_moisture_pct": round(float(moisture_pct), 2),
        "temperature_c": round(float(temperature_c), 2),
        "humidity_pct": round(float(humidity_pct), 2),
        "pump_on": bool(pump_on),
    }


class SoilMoistureSensor:
    def __init__(self, pin):
        if machine is None:
            raise RuntimeError("machine module unavailable: not on ESP32")
        self._adc = machine.ADC(machine.Pin(pin))
        self._adc.atten(machine.ADC.ATTN_11DB)

    def read_pct(self):
        return adc_to_moisture_pct(self._adc.read(),
                                   config.ADC_DRY, config.ADC_WET)


class DHTSensor:
    """Temperature/humidity via a DHT22 (MicroPython `dht` module)."""

    def __init__(self, pin):
        if machine is None:
            raise RuntimeError("machine module unavailable: not on ESP32")
        import dht
        self._sensor = dht.DHT22(machine.Pin(pin))

    def read(self):
        self._sensor.measure()
        return self._sensor.temperature(), self._sensor.humidity()


class PumpController:
    def __init__(self, pin):
        if machine is None:
            raise RuntimeError("machine module unavailable: not on ESP32")
        self._relay = machine.Pin(pin, machine.Pin.OUT)
        self.on = False
        self.set(False)

    def set(self, on):
        self.on = bool(on)
        self._relay.value(1 if on else 0)


def publish(client, payload):
    """Publish JSON payload if an MQTT client exists, else print it."""
    message = json.dumps(payload)
    if client is None:
        print("MQTT (no client configured):", config.MQTT_TOPIC, message)
    else:
        client.publish(config.MQTT_TOPIC, message)


def main():
    if machine is None:
        raise RuntimeError("firmware main() requires ESP32/MicroPython; "
                           "run the desktop simulator instead")
    soil = SoilMoistureSensor(config.SOIL_MOISTURE_ADC_PIN)
    dht_sensor = DHTSensor(config.DHT_PIN)
    pump = PumpController(config.PUMP_RELAY_PIN)
    # MQTT client creation (umqtt.simple) and Wi-Fi join are intentionally
    # left to deployment: fill config.py, then connect here. Until then
    # publish() prints payloads to the serial console.
    client = None
    runtime_minutes = 0.0
    while True:
        try:
            moisture = soil.read_pct()
            temperature, humidity = dht_sensor.read()
            hour = time.localtime()[3]
            pump_on, reason = decide(moisture, hour, pump.on, runtime_minutes)
            if pump_on and not pump.on:
                runtime_minutes = 0.0
            pump.set(pump_on)
            publish(client, build_payload(moisture, temperature, humidity,
                                          pump_on, time.time()))
            print("decision:", pump_on, reason)
            if pump_on:
                runtime_minutes += config.READ_INTERVAL_SECONDS / 60.0
            else:
                runtime_minutes = 0.0
        except Exception as exc:  # never leave the pump running on error
            pump.set(False)
            runtime_minutes = 0.0
            print("error, pump forced off:", exc)
        time.sleep(config.READ_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
