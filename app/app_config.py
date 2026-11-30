import json
from pathlib import Path
import sys

# Use the executable's directory in a frozen build, and the project directory
# when running from source. This keeps data paths independent of the current
# working directory.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

DATA_DIR = APP_DIR / "data"
CONFIG_FILE = DATA_DIR / "config.json"

with CONFIG_FILE.open(encoding="utf-8") as config_file:
    APP_CONFIG = json.load(config_file)
