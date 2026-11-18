import csv
from pathlib import Path
import tempfile


INITIAL_VERSION = "1.0.6"


def migrate_wealth_data_from_v1_0_6(target_directory):
    category_columns = (
        "id",
        "name",
        "type",
        "include_in_statistics",
    )
    category_file = (
        Path(target_directory) / "data" / "wealth" / "categories.csv"
    )

    with category_file.open(
        encoding="utf-8", newline=""
    ) as category_source_file:
        category_reader = csv.DictReader(category_source_file)
        category_records = list(category_reader)

    temporary_file_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=category_file.parent,
            delete=False,
        ) as temporary_file:
            temporary_file_path = Path(temporary_file.name)
            category_writer = csv.DictWriter(
                temporary_file, fieldnames=category_columns
            )
            category_writer.writeheader()
            for category_record in category_records:
                while True:
                    statistics_choice = input(
                        f"类别 {category_record['id']}-{category_record['name']}:"
                        "是否计入收支统计? [Y/n] "
                    ).strip().lower()
                    if statistics_choice in ("", "y"):
                        include_in_statistics = "true"
                        break
                    if statistics_choice == "n":
                        include_in_statistics = "false"
                        break
                    print("输入无效")

                category_writer.writerow(
                    {
                        **category_record,
                        "include_in_statistics": include_in_statistics,
                    }
                )

        temporary_file_path.replace(category_file)
        temporary_file_path = None
    finally:
        if temporary_file_path is not None:
            temporary_file_path.unlink(missing_ok=True)


def migrate_wealth_data_from_v1_1_4(target_directory):
    category_columns = (
        "id",
        "name",
        "type",
        "include_in_statistics",
    )
    category_file = (
        Path(target_directory) / "data" / "wealth" / "categories.csv"
    )

    with category_file.open(
        encoding="utf-8", newline=""
    ) as category_source_file:
        category_reader = csv.DictReader(category_source_file)
        category_records = list(category_reader)

    temporary_file_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=category_file.parent,
            delete=False,
        ) as temporary_file:
            temporary_file_path = Path(temporary_file.name)
            category_writer = csv.DictWriter(
                temporary_file, fieldnames=category_columns
            )
            category_writer.writeheader()
            for category_record in category_records:
                while True:
                    statistics_choice = input(
                        f"类别 {category_record['id']}-{category_record['name']}:"
                        "请选择统计方式: 1 不计入统计; 2 计入收支统计; "
                        "3 计入盈亏统计 [1/2/3]: "
                    ).strip()
                    statistics_types = {
                        "1": "excluded",
                        "2": "non_investment",
                        "3": "investment",
                    }
                    if statistics_choice in statistics_types:
                        include_in_statistics = statistics_types[
                            statistics_choice
                        ]
                        break
                    print("输入无效, 请输入 1, 2 或 3")

                category_writer.writerow(
                    {
                        **category_record,
                        "include_in_statistics": include_in_statistics,
                    }
                )

        temporary_file_path.replace(category_file)
        temporary_file_path = None
    finally:
        if temporary_file_path is not None:
            temporary_file_path.unlink(missing_ok=True)


MIGRATION_STEPS = {
    "1.0.6": [migrate_wealth_data_from_v1_0_6],
    "1.1.4": [migrate_wealth_data_from_v1_1_4],
}


def migrate_data(target_directory):
    target_directory = Path(target_directory)
    version_file = target_directory / "VERSION"
    if version_file.exists():
        current_version = version_file.read_text(encoding="utf-8").strip()
    else:
        current_version = INITIAL_VERSION

    reached_current_version = False
    for source_version, migration_functions in MIGRATION_STEPS.items():
        if source_version == current_version:
            reached_current_version = True
        if not reached_current_version:
            continue
        for migration_function in migration_functions:
            migration_function(target_directory)
        print(f"版本 {source_version} 的阶梯升级已完成")
