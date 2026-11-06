from datetime import datetime
from pathlib import Path
import shutil

import migration


SOURCE_DIRECTORY = Path(__file__).resolve().parent
DESTINATION = Path(r"C:\Program Files\PersonalCentre")


def deploy():
    DESTINATION.mkdir(parents=True, exist_ok=True)

    for file_name in ("main.py", "wealth.py"):
        shutil.copy2(SOURCE_DIRECTORY / file_name, DESTINATION / file_name)

    for directory_name in ("static", "templates"):
        shutil.copytree(
            SOURCE_DIRECTORY / directory_name,
            DESTINATION / directory_name,
            dirs_exist_ok=True,
        )

    data_directory = DESTINATION / "data"
    if data_directory.exists():
        backup_directory = DESTINATION / "data_backup"
        backup_directory.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        shutil.copytree(data_directory, backup_directory / timestamp)

    config_relative_path = Path("data/wealth/wealth_config.json")
    config_destination = DESTINATION / config_relative_path
    config_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_DIRECTORY / config_relative_path, config_destination)

    migration.migrate_data(DESTINATION)
    shutil.copy2(SOURCE_DIRECTORY / "VERSION", DESTINATION / "VERSION")

    print(f"Deployment files copied to: {DESTINATION}")


def main():
    deploy()


if __name__ == "__main__":
    main()
