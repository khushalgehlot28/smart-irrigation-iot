"""Placeholder configuration for the ESP32 firmware.

Replace every YOUR_* value on the device before deployment. Never commit
real Wi-Fi or MQTT credentials to version control.
"""

WIFI_SSID = "YOUR_WIFI_SSID"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"

MQTT_BROKER = "YOUR_MQTT_BROKER_HOST"   # e.g. a local Mosquitto host
MQTT_PORT = 1883
MQTT_USERNAME = "YOUR_MQTT_USERNAME"
MQTT_PASSWORD = "YOUR_MQTT_PASSWORD"
DEVICE_ID = "esp32-irrigation-01"
MQTT_TOPIC = "irrigation/" + DEVICE_ID + "/telemetry"

# GPIO pins (adjust to your wiring)
SOIL_MOISTURE_ADC_PIN = 34
DHT_PIN = 4
PUMP_RELAY_PIN = 26

# ADC calibration for a capacitive soil sensor: raw value in dry air / in water.
ADC_DRY = 3200
ADC_WET = 1200

# Decision thresholds (mirror src/irrigation_logic.py defaults)
MOISTURE_LOW = 30.0
MOISTURE_HIGH = 45.0
MAX_RUNTIME_MINUTES = 45
SCHEDULE_WINDOWS = ((6, 9), (17, 20))
READ_INTERVAL_SECONDS = 60
