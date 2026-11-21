import json
from pathlib import Path

# Path
DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
CONFIG_FILE = DATA_DIRECTORY / "config.json"

with CONFIG_FILE.open(encoding="utf-8") as config_file:
    APPCONFIG = json.load(config_file)
