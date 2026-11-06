import csv
from pathlib import Path
import tempfile


INITIAL_VERSION = "1.0.6"


def migrate_wealth_data_from_v1_0_6(target_directory):
    target_columns = (
        "id",
        "name",
        "type",
        "include_in_statistics",
    )
    categories_file = (
        Path(target_directory) / "data" / "wealth" / "categories.csv"
    )

    with categories_file.open(encoding="utf-8", newline="") as source_file:
        reader = csv.DictReader(source_file)
        categories = list(reader)

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=categories_file.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            writer = csv.DictWriter(
                temporary_file, fieldnames=target_columns
            )
            writer.writeheader()
            for category in categories:
                while True:
                    answer = input(
                        f"类别 {category['id']}-{category['name']}:"
                        "是否计入收支统计？[Y/n] "
                    ).strip().lower()
                    if answer in ("", "y"):
                        include_in_statistics = "true"
                        break
                    if answer == "n":
                        include_in_statistics = "false"
                        break
                    print("输入无效")

                writer.writerow(
                    {
                        **category,
                        "include_in_statistics": include_in_statistics,
                    }
                )

        temporary_path.replace(categories_file)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


MIGRATION_STEPS = {
    "1.0.6": [migrate_wealth_data_from_v1_0_6],
}


def migrate_data(target_directory):
    target_directory = Path(target_directory)
    version_file = target_directory / "VERSION"
    if version_file.exists():
        current_version = version_file.read_text(encoding="utf-8").strip()
    else:
        current_version = INITIAL_VERSION


    reached_current_version = False
    for source_version, migrations in MIGRATION_STEPS.items():
        if source_version == current_version:
            reached_current_version = True
        if not reached_current_version:
            continue
        for migration in migrations:
            migration(target_directory)
        print(f"版本 {source_version} 的阶梯升级已完成")
