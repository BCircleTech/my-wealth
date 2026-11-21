import json
from appconfig import APPCONFIG
from urllib.request import urlopen
from datetime import datetime

# URL
UTC_URL = "https://utctime.app/api/now"

# Config
URL_TIMEOUT = APPCONFIG["url_timeout_s"]


def get_utc():
    with urlopen(UTC_URL, timeout=URL_TIMEOUT) as response:
        return datetime.fromisoformat(json.load(response)["utc_iso"])
