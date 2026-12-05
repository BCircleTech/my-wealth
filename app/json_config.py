import base64
import json
from pathlib import Path
from copy import deepcopy
from threading import RLock
import sys

# Use the executable's directory in a frozen build, and the project directory
# when running from source. This keeps data paths independent of the current
# working directory.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    APP_VERSION = (APP_DIR / "VERSION").read_text(encoding="utf-8").strip()
else:
    APP_DIR = Path(__file__).resolve().parent
    APP_VERSION = (APP_DIR.parent / "VERSION").read_text(encoding="utf-8").strip()
DATA_DIR = APP_DIR / "data"

GITHUB_REPO_URL = "https://github.com/BCircleTech/my-wealth"
GITHUB_RELEASE_URL = "https://github.com/BCircleTech/my-wealth/releases"
GITHUB_LICENSE_URL = "https://github.com/BCircleTech/my-wealth/blob/main/LICENSE"
GITHUB_ISSUES_URL = "https://github.com/BCircleTech/my-wealth/issues"


def _synchronized(method):
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


class JsonConfig:

    def __init__(self, path: Path):
        self._lock = RLock()
        self.path = path

        with self.path.open("r", encoding="utf-8-sig", newline="") as file_handle:
            self.data = json.load(file_handle)

    def _save(self) -> None:
        formatted_config = json.dumps(
            self.data,
            ensure_ascii=False,
            indent=4
        )
        self.path.write_text(formatted_config, encoding="utf-8")

    @_synchronized
    def get(self, key, asBase64=False):
        value = self.data

        for part in key.split("/"):
            value = value[part]

        value = deepcopy(value)

        if asBase64:
            value = base64.b64decode(value, validate=True).decode("utf-8")

        return value

    @_synchronized
    def set(self, key, value, asBase64=False):
        keys = key.split("/")
        data = self.data

        for part in keys[:-1]:
            data = data[part]

        if asBase64:
            value = base64.b64encode(value.encode("utf-8")).decode("ascii")

        data[keys[-1]] = value
        self._save()


config_json = JsonConfig(DATA_DIR / "config.json")
ai_agent_json = JsonConfig(DATA_DIR / "ai_agent.json")
