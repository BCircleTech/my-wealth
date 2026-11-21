import json
import gtime
from pathlib import Path
from urllib.request import urlopen
from datetime import datetime, timedelta
from decimal import Decimal
from appconfig import APPCONFIG

# Path
DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
EXCHANGE_RATES_CACHE_FILE = DATA_DIRECTORY / "latest_fxrates.json"

# URL
FXRATE_URL = "https://cdn.moneyconvert.net/api/latest.json"

# Config
URL_MAX_AGE = APPCONFIG["url_max_age_min"]
URL_TIMEOUT = APPCONFIG["url_timeout_s"]


def _read_latest_exchange_rates():
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            cached_rates = json.load(cache_file)
        fetched_at = datetime.fromisoformat(cached_rates["ts"])
        cache_age = gtime.get_utc() - fetched_at
        if timedelta(0) <= cache_age < timedelta(minutes=URL_MAX_AGE):
            return cached_rates["base"], {
                currency: Decimal(str(rate))
                for currency, rate in cached_rates["rates"].items()
            }

    with urlopen(FXRATE_URL, timeout=URL_TIMEOUT) as response:
        latest_rates = json.load(response)
    with EXCHANGE_RATES_CACHE_FILE.open("w", encoding="utf-8") as cache_file:
        json.dump(latest_rates, cache_file)
    return latest_rates["base"], {
        currency: Decimal(str(rate))
        for currency, rate in latest_rates["rates"].items()
    }


def get_fxrate(source_currency, target_currency):
    base_currency, rates = _read_latest_exchange_rates()
    if source_currency == target_currency:
        return Decimal("1")

    source_rate = (
        Decimal("1") if source_currency == base_currency else rates[source_currency]
    )
    target_rate = (
        Decimal("1") if target_currency == base_currency else rates[target_currency]
    )
    return target_rate / source_rate
