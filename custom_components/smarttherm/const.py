import hashlib

DOMAIN = "smarttherm"
MODE_DEMO = "demo"
MODE_CLOUD = "cloud_readonly"
SOURCE_LIST = "device_list"
API_ORIGIN = "https://www.ocstat-thermostat.com"
POLL_SECONDS = 60
MIN_TEMP = 5.0
MAX_TEMP = 35.0
STEP = 0.5


def cloud_unique_id(user_id, device_id):
    """Keep the original config-entry identifier across upgrades and reauthentication."""
    return hashlib.sha256(f"{user_id}:{device_id}".encode()).hexdigest()
