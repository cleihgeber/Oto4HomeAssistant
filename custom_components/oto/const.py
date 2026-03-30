"""Constants for the OtO Sprinkler integration."""

DOMAIN = "oto"

# Configuration keys
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_DEVICE_SERIAL = "device_serial"

# API
API_BASE_URL = "https://api.otolawn.com/v1"
API_TIMEOUT = 30

# Data update interval (seconds)
DEFAULT_SCAN_INTERVAL = 30

# Default watering duration (seconds)
DEFAULT_WATERING_DURATION = 600  # 10 minutes

# Attributes
ATTR_DURATION = "duration"
ATTR_ZONE_ID = "zone_id"
ATTR_DEVICE_SERIAL = "device_serial"
ATTR_BATTERY_LEVEL = "battery_level"
ATTR_WATER_USAGE = "water_usage"
ATTR_NEXT_RUN = "next_run"
ATTR_LAST_RUN = "last_run"
ATTR_FIRMWARE_VERSION = "firmware_version"
ATTR_SIGNAL_STRENGTH = "signal_strength"

# Platforms
PLATFORMS = ["switch", "sensor"]

# Services
SERVICE_START_ZONE = "start_zone"
SERVICE_STOP_ZONE = "stop_zone"
SERVICE_STOP_ALL = "stop_all"
