import json
from pathlib import Path
import sys

# Use the executable's directory in a frozen build, and the project directory
# when running from source. This keeps data paths independent of the current
# working directory.
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    VERSION_FILE = APP_DIR / "VERSION"
else:
    APP_DIR = Path(__file__).resolve().parent
    VERSION_FILE = APP_DIR.parent / "VERSION"

DATA_DIR = APP_DIR / "data"
CONFIG_FILE = DATA_DIR / "config.json"
AI_AGENT_FILE = DATA_DIR / "ai_agent.json"

with CONFIG_FILE.open(encoding="utf-8") as config_file:
    APP_CONFIG = json.load(config_file)

with AI_AGENT_FILE.open(encoding="utf-8") as ai_agent_file:
    AI_AGENT_CONFIG = json.load(ai_agent_file)

APP_VERSION = VERSION_FILE.read_text(encoding="utf-8").strip()
GITHUB_REPO_URL = "https://github.com/BCircleTech/my-wealth"
GITHUB_RELEASE_URL = "https://github.com/BCircleTech/my-wealth/releases"
GITHUB_LICENSE_URL = "https://github.com/BCircleTech/my-wealth/blob/main/LICENSE"
GITHUB_ISSUES_URL = "https://github.com/BCircleTech/my-wealth/issues"
