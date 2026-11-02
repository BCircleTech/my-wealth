from pathlib import Path
import shutil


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

    options_relative_path = Path("data/wealth/transaction_options.json")
    options_destination = DESTINATION / options_relative_path
    options_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_DIRECTORY / options_relative_path, options_destination)

    print(f"Deployment files copied to: {DESTINATION}")


def main():
    deploy()


if __name__ == "__main__":
    main()
