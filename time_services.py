import json
from app_config import APP_CONFIG
from urllib.request import urlopen
from datetime import datetime
from zoneinfo import available_timezones

# URL
CURRENT_UTC_URL = "https://utctime.app/api/now"

# Config
REQUEST_TIMEOUT_SECONDS = APP_CONFIG["http_request_timeout_seconds"]


def get_current_utc():
    with urlopen(CURRENT_UTC_URL, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return datetime.fromisoformat(json.load(response)["utc_iso"])


def get_time_zones():
    return sorted(available_timezones())
