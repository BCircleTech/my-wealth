import base64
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
AI_AGENT_CONFIG["system_prompt"] = base64.b64decode(
    AI_AGENT_CONFIG["system_prompt"]
).decode("utf-8")

APP_VERSION = VERSION_FILE.read_text(encoding="utf-8").strip()
GITHUB_REPO_URL = "https://github.com/BCircleTech/my-wealth"
GITHUB_RELEASE_URL = "https://github.com/BCircleTech/my-wealth/releases"
GITHUB_LICENSE_URL = "https://github.com/BCircleTech/my-wealth/blob/main/LICENSE"
GITHUB_ISSUES_URL = "https://github.com/BCircleTech/my-wealth/issues"


def _write_json(file_path: Path, config: dict) -> None:
    formatted_config = json.dumps(config, ensure_ascii=False, indent=4)
    file_path.write_text(f"{formatted_config}\n", encoding="utf-8")


def _write_ai_agent_config(config: dict) -> None:
    stored_config = config.copy()
    stored_config["system_prompt"] = base64.b64encode(
        config["system_prompt"].strip().encode("utf-8")
    ).decode("ascii")
    _write_json(AI_AGENT_FILE, stored_config)


def set_api_key(api_key: str) -> None:
    updated_config = AI_AGENT_CONFIG.copy()
    updated_config["litellm"] = {
        **AI_AGENT_CONFIG["litellm"],
        "api_key": api_key,
    }
    _write_ai_agent_config(updated_config)
    AI_AGENT_CONFIG["litellm"]["api_key"] = api_key


def set_model(model: str) -> None:
    updated_config = AI_AGENT_CONFIG.copy()
    updated_config["litellm"] = {
        **AI_AGENT_CONFIG["litellm"],
        "model": model,
    }
    _write_ai_agent_config(updated_config)
    AI_AGENT_CONFIG["litellm"]["model"] = model


def set_account_currencies(account_currencies: list[str]) -> None:
    updated_config = APP_CONFIG.copy()
    updated_config["account_currencies"] = account_currencies
    _write_json(CONFIG_FILE, updated_config)
    APP_CONFIG["account_currencies"][:] = account_currencies


def set_reporting_currencies(reporting_currencies: list[str]) -> None:
    updated_config = APP_CONFIG.copy()
    updated_config["reporting_currencies"] = reporting_currencies
    _write_json(CONFIG_FILE, updated_config)
    APP_CONFIG["reporting_currencies"][:] = reporting_currencies


def set_system_prompt(system_prompt: str) -> None:
    normalized_prompt = system_prompt.strip()
    updated_config = {
        **AI_AGENT_CONFIG,
        "system_prompt": normalized_prompt,
    }
    _write_ai_agent_config(updated_config)
    AI_AGENT_CONFIG["system_prompt"] = normalized_prompt
