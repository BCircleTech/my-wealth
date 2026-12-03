import json
import threading
import time
from app_config import APP_CONFIG
from urllib.request import urlopen
from datetime import datetime, timedelta, timezone
from zoneinfo import available_timezones

# URL
CURRENT_UTC_URL = "https://utctime.app/api/now"

# Config
REQUEST_TIMEOUT_SECONDS = APP_CONFIG["http_request_timeout_seconds"]
UTC_SYNC_INTERVAL_SECONDS = max(
    1, int(APP_CONFIG["utc_time_sync_interval_minutes"] * 60)
)

_offset_lock = threading.Lock()
_sync_lock = threading.Lock()

_utc_offset = timedelta(0)
_sync_thread = None
_sync_stop_event = threading.Event()


def get_current_utc():
    with _offset_lock:
        offset = _utc_offset
    return datetime.now(timezone.utc) + offset


def _sync_utc_offset():
    local_before = datetime.now(timezone.utc)
    monotonic_before = time.monotonic()
    with urlopen(CURRENT_UTC_URL, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        online_utc = datetime.fromisoformat(
            json.load(response)["utc_iso"].replace("Z", "+00:00")
        )
    monotonic_after = time.monotonic()

    # Estimate local time at the midpoint of the request to reduce network-latency bias.
    local_at_midpoint = local_before + timedelta(
        seconds=(monotonic_after - monotonic_before) / 2
    )
    offset = online_utc - local_at_midpoint
    with _offset_lock:
        global _utc_offset
        _utc_offset = offset


def _utc_sync_worker():
    print("时间同步线程已开启...")
    while not _sync_stop_event.is_set():
        try:
            _sync_utc_offset()
            print("时间已同步...")
        except Exception as error:
            # Keep the last known offset if the online time service is unavailable.
            print(f"时间同步异常: {error}")

        if _sync_stop_event.wait(UTC_SYNC_INTERVAL_SECONDS):
            break

    print("时间同步线程已停止...")


def start_utc_sync():
    global _sync_thread

    with _sync_lock:
        if _sync_thread is not None and _sync_thread.is_alive():
            return

        _sync_stop_event.clear()

        _sync_thread = threading.Thread(
            target=_utc_sync_worker,
            name="utc-time-sync",
            daemon=True
        )
        _sync_thread.start()


def stop_utc_sync():
    with _sync_lock:
        if _sync_thread is None or not _sync_thread.is_alive():
            return

        _sync_stop_event.set()
        _sync_thread.join()


def get_time_zones():
    return sorted(available_timezones())
