import json
import shutil
from pathlib import Path
import sys

KEYS = {
    "config.json": [
        "account_currencies",
        "reporting_currencies"
    ],
    "ai_agent.json": [
        {
            "litellm":
            [
                "api_key",
                "model"
            ]
        },
        "system_prompt"
    ]
}

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    VERSION_FILE = APP_DIR / "VERSION"
else:
    APP_DIR = Path(__file__).resolve().parent
    VERSION_FILE = APP_DIR.parent / "VERSION"

DATA_DIR = APP_DIR / "data"


def _migrate_keys(default_config: dict, current_config: dict, migration_keys: list) -> None:
    for migration_key in migration_keys:
        if isinstance(migration_key, str):
            if migration_key in current_config:
                default_config[migration_key] = current_config[migration_key]
            continue

        for parent_key, child_keys in migration_key.items():
            current_parent = current_config.get(parent_key)
            if not isinstance(current_parent, dict):
                continue

            _migrate_keys(default_config[parent_key], current_parent, child_keys)


def migrate_configs(data_dir: Path = DATA_DIR) -> None:
    for filename, migration_keys in KEYS.items():
        default_path = data_dir / f"{Path(filename).stem}.default.json"
        config_path = data_dir / filename

        with default_path.open(encoding="utf-8") as default_file:
            default_config = json.load(default_file)

        if config_path.exists():
            with config_path.open(encoding="utf-8") as config_file:
                current_config = json.load(config_file)

            _migrate_keys(default_config, current_config, migration_keys)

        formatted_config = json.dumps(default_config, ensure_ascii=False, indent=4)
        config_path.write_text(f"{formatted_config}\n", encoding="utf-8")


def migrate() -> None:
    migrate_configs()
    shutil.copyfile(VERSION_FILE, DATA_DIR / "VERSION")


if __name__ == "__main__":
    migrate()
