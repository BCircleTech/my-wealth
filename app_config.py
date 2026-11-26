import json
from pathlib import Path

# Path
DATA_DIR = Path(__file__).resolve().parent / "data"
CONFIG_FILE = DATA_DIR / "config.json"

with CONFIG_FILE.open(encoding="utf-8") as config_file:
    APP_CONFIG = json.load(config_file)
