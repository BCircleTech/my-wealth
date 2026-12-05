import json
import time_services
from urllib.request import urlopen
from datetime import datetime, timedelta
from decimal import Decimal
from json_config import config_json, DATA_DIR

# Path
EXCHANGE_RATES_CACHE_FILE = DATA_DIR / "latest_exchange_rates.json"

# URL
EXCHANGE_RATE_URL = "https://cdn.moneyconvert.net/api/latest.json"

# Config


def _load_latest_exchange_rates():
    cache_max_age_minutes = config_json.get(
        "exchange_rate_cache_max_age_minutes"
    )
    request_timeout_seconds = config_json.get(
        "http_request_timeout_seconds"
    )
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            cached_rates = json.load(cache_file)
        fetched_at = datetime.fromisoformat(cached_rates["ts"])
        cache_age = time_services.get_current_utc() - fetched_at
        if timedelta(0) <= cache_age < timedelta(minutes=cache_max_age_minutes):
            return cached_rates["base"], {
                currency: Decimal(str(rate))
                for currency, rate in cached_rates["rates"].items()
            }

    with urlopen(EXCHANGE_RATE_URL, timeout=request_timeout_seconds) as response:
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
