import json
import time_services
from pathlib import Path
from urllib.request import urlopen
from datetime import datetime, timedelta
from decimal import Decimal
from app_config import APP_CONFIG

# Path
DATA_DIR = Path(__file__).resolve().parent / "data"
EXCHANGE_RATES_CACHE_FILE = DATA_DIR / "latest_exchange_rates.json"

# URL
EXCHANGE_RATE_URL = "https://cdn.moneyconvert.net/api/latest.json"

# Config
CACHE_MAX_AGE_MINUTES = APP_CONFIG["exchange_rate_cache_max_age_minutes"]
REQUEST_TIMEOUT_SECONDS = APP_CONFIG["http_request_timeout_seconds"]


def _load_latest_exchange_rates():
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            cached_rates = json.load(cache_file)
        fetched_at = datetime.fromisoformat(cached_rates["ts"])
        cache_age = time_services.get_current_utc() - fetched_at
        if timedelta(0) <= cache_age < timedelta(minutes=CACHE_MAX_AGE_MINUTES):
            return cached_rates["base"], {
                currency: Decimal(str(rate))
                for currency, rate in cached_rates["rates"].items()
            }

    with urlopen(EXCHANGE_RATE_URL, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        latest_rates = json.load(response)
    with EXCHANGE_RATES_CACHE_FILE.open("w", encoding="utf-8") as cache_file:
        json.dump(latest_rates, cache_file)
    return latest_rates["base"], {
        currency: Decimal(str(rate))
        for currency, rate in latest_rates["rates"].items()
    }


def get_exchange_rate(source_currency, target_currency):
    base_currency, rates = _load_latest_exchange_rates()
    if source_currency == target_currency:
        return Decimal("1")

    source_rate = (
        Decimal("1") if source_currency == base_currency else rates[source_currency]
    )
    target_rate = (
        Decimal("1") if target_currency == base_currency else rates[target_currency]
    )
    return target_rate / source_rate
