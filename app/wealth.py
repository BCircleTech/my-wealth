from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
from csv_database import create_csv_database, CsvDatabase
from app_config import APP_CONFIG, DATA_DIR
import time_services

# Path
ACCOUNTS_DIR = DATA_DIR / "accounts"
ACCOUNTS_FILE = DATA_DIR / "accounts.csv"
CATEGORIES_FILE = DATA_DIR / "categories.csv"

# CSV headers
ACCOUNT_COLUMNS = (
    "account_name-string",
    "currency_code-string",
    "financial_institution-string",
    "time_zone-timezone",
)


CATEGORY_COLUMNS = (
    "category_name-string",
    "amount_sign-string",
    "statistics_group-string",
    "related_category_id-int",
)
ACCOUNT_TRANSACTION_COLUMNS = (
    "transaction_amount-money",
    "transaction_datetime-datetime",
    "category_id-int",
    "balance_after_transaction-money",
    "related_account_id-int",
    "related_transaction_id-int",
)

# Options
AMOUNT_SIGN_NEGATIVE = "-"
AMOUNT_SIGN_POSITIVE = "+"
AMOUNT_SIGNS = (
    AMOUNT_SIGN_NEGATIVE,
    AMOUNT_SIGN_POSITIVE,
)

# Read config
PAGE_SIZE = APP_CONFIG["page_size"]
ACCOUNT_CURRENCIES = APP_CONFIG["account_currencies"]
REPORTING_CURRENCIES = APP_CONFIG["reporting_currencies"]
STATISTICS_GROUPS = APP_CONFIG["statistics_groups"]
AMOUNT_SIGN_LABELS = APP_CONFIG["amount_sign_labels"]


def amount_signs() -> tuple[str, ...]:
    return AMOUNT_SIGNS


def amount_sign_labels() -> dict[str, str]:
    return AMOUNT_SIGN_LABELS


def statistics_groups() -> dict:
    return STATISTICS_GROUPS


def account_currencies() -> list[str]:
    return ACCOUNT_CURRENCIES


def reporting_currencies() -> list[str]:
    return REPORTING_CURRENCIES


def page_size() -> int:
    return PAGE_SIZE


# Initialize data
ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)
if not ACCOUNTS_FILE.exists():
    create_csv_database(ACCOUNTS_FILE, ACCOUNT_COLUMNS)
if not CATEGORIES_FILE.exists():
    create_csv_database(CATEGORIES_FILE, CATEGORY_COLUMNS)

# CSV databases
_accounts_db = CsvDatabase(ACCOUNTS_FILE)
_categories_db = CsvDatabase(CATEGORIES_FILE)
_account_transactions_dbs = {}
for account_id in [account["id"] for account in _accounts_db.read_multiple()["data"]]:
    _account_transactions_dbs[account_id] = CsvDatabase(ACCOUNTS_DIR / f"{account_id}.csv")

# API

# Categories


def categories_read(page_num: int | None = None) -> dict:
    return _categories_db.read_multiple(page_num, PAGE_SIZE)


def categories_details_read(category_id: int) -> dict:
    return _categories_db.read(category_id)


def _validate_category(
        amount_sign: str,
        statistics_group: str,
        related_category_id: int | None) -> bool:
    if amount_sign not in AMOUNT_SIGNS or statistics_group not in STATISTICS_GROUPS:
        return False
    if related_category_id is None:
        return True
    if not _categories_db.exists(related_category_id):
        return False
    related_category = _categories_db.read(related_category_id)
    if statistics_group != related_category["statistics_group"]:
        return False
    if not STATISTICS_GROUPS[statistics_group]["requires_related_transaction"]:
        return False
    if amount_sign == related_category["amount_sign"]:
        return False
    return True


def categories_create(category_name: str,
                      amount_sign: str,
                      statistics_group: str,
                      related_category_id: int | None) -> int | None:
    if not _validate_category(amount_sign, statistics_group, related_category_id):
        return None

    category_id = _categories_db.create({
        "category_name": category_name,
        "amount_sign": amount_sign,
        "statistics_group": statistics_group,
        "related_category_id": None,
    })
    _set_category_relation(category_id, related_category_id)
    return category_id


def categories_update(category_id: int,
                      category_name: str,
                      statistics_group: str,
                      related_category_id: int | None) -> int | None:
    category = _categories_db.read(category_id)
    if category is None:
        return None
    if related_category_id == category_id:
        return None
    if not _validate_category(category["amount_sign"], statistics_group, related_category_id):
        return None
    category["category_name"] = category_name
    category["statistics_group"] = statistics_group
    _categories_db.update(category_id, category)
    _set_category_relation(category_id, related_category_id)
    return category_id


def _set_category_relation(category_id: int,
                           related_category_id: int | None) -> None:
    category = _categories_db.read(category_id)
    main_previous_related_category_id = category["related_category_id"]

    if main_previous_related_category_id == related_category_id:
        return

    if main_previous_related_category_id is not None:
        _disconnect_category_relation(category_id, main_previous_related_category_id)

    if related_category_id is None:
        return

    related_category = _categories_db.read(related_category_id)
    target_previous_related_category_id = related_category["related_category_id"]
    if target_previous_related_category_id is not None:
        _disconnect_category_relation(related_category_id, target_previous_related_category_id)

    _connect_category_relation(category_id, related_category_id)


def _connect_category_relation(category_id: int, related_category_id: int) -> None:
    category = _categories_db.read(category_id)
    category["related_category_id"] = related_category_id
    _categories_db.update(category_id, category)

    related_category = _categories_db.read(related_category_id)
    related_category["related_category_id"] = category_id
    _categories_db.update(related_category_id, related_category)


def _disconnect_category_relation(category_id: int, related_category_id: int) -> None:
    category = _categories_db.read(category_id)
    category["related_category_id"] = None
    _categories_db.update(category_id, category)

    related_category = _categories_db.read(related_category_id)
    related_category["related_category_id"] = None
    _categories_db.update(related_category_id, related_category)


def categories_move_up(category_id: int) -> int | None:
    if not _categories_db.move_up(category_id):
        return None

    for category in _categories_db.read_multiple()["data"]:
        if category["related_category_id"] == category_id:
            category["related_category_id"] = category_id - 1
        elif category["related_category_id"] == category_id - 1:
            category["related_category_id"] = category_id
        _categories_db.update(category["id"], category)

    for account in _accounts_db.read_multiple()["data"]:
        account_transactions_db = _account_transactions_dbs[account["id"]]
        account_transactions = account_transactions_db.read_multiple(
            filters={
                "category_id": lambda value: value == category_id or value == category_id - 1
            })["data"]
        for record in account_transactions:
            record["category_id"] = category_id - 1 if record["category_id"] == category_id else category_id
            account_transactions_db.update(record["id"], record)

    return category_id - 1

# Accounts


def accounts_read(page_num: int | None = None) -> dict:
    accounts = _accounts_db.read_multiple(page_num, PAGE_SIZE)
    for account in accounts["data"]:
        account_transactions = _account_transactions_dbs[account["id"]]
        account["current_balance"] = account_transactions.read(len(account_transactions))["balance_after_transaction"]
    return accounts


def accounts_details_read(account_id: int) -> dict:
    return _accounts_db.read(account_id)


def _local_datetime_in_time_zone(
    local_datetime: datetime,
    time_zone: ZoneInfo,
    fold: bool,
) -> datetime | None:
    localized_datetime = local_datetime.replace(tzinfo=time_zone, fold=fold)
    # A UTC round trip reveals local wall times skipped by a DST transition.
    round_trip_datetime = localized_datetime.astimezone(timezone.utc).astimezone(time_zone)
    if round_trip_datetime.replace(tzinfo=None) != local_datetime.replace(tzinfo=None):
        return None
    return localized_datetime


def accounts_create(account_name: str,
                    currency_code: str,
                    financial_institution: str,
                    time_zone: ZoneInfo,
                    opening_datetime: datetime,
                    opening_datetime_fold: bool,
                    opening_balance: Decimal) -> int | None:
    if not currency_code in ACCOUNT_CURRENCIES:
        return None
    opening_datetime = _local_datetime_in_time_zone(
        opening_datetime,
        time_zone,
        opening_datetime_fold,
    )
    if opening_datetime is None or opening_datetime > time_services.get_current_utc():
        return None

    account_id = _accounts_db.create({
        "account_name": account_name,
        "currency_code": currency_code,
        "financial_institution": financial_institution,
        "time_zone": time_zone,
    })
    create_csv_database(ACCOUNTS_DIR / f"{account_id}.csv", ACCOUNT_TRANSACTION_COLUMNS)
    _account_transactions_dbs[account_id] = CsvDatabase(ACCOUNTS_DIR / f"{account_id}.csv")
    _account_transactions_dbs[account_id].create({
        "transaction_datetime": opening_datetime,
        "balance_after_transaction": opening_balance,
    })
    return account_id


def accounts_update(account_id: int,
                    account_name: str,
                    financial_institution: str,
                    time_zone: ZoneInfo) -> int | None:
    account = _accounts_db.read(account_id)
    if account is None:
        return None
    account["account_name"] = account_name
    account["financial_institution"] = financial_institution
    account["time_zone"] = time_zone
    _accounts_db.update(account_id, account)
    return account_id


def accounts_move_up(account_id: int) -> int | None:
    if not _accounts_db.move_up(account_id):
        return None

    account_transactions_file = ACCOUNTS_DIR / f"{account_id}.csv"
    previous_account_transactions_file = ACCOUNTS_DIR / f"{account_id - 1}.csv"
    temporary_transactions_file = ACCOUNTS_DIR / "temp.csv"

    account_transactions_file.replace(temporary_transactions_file)
    previous_account_transactions_file.replace(account_transactions_file)
    temporary_transactions_file.replace(previous_account_transactions_file)

    _account_transactions_dbs[account_id] = CsvDatabase(account_transactions_file)
    _account_transactions_dbs[account_id - 1] = CsvDatabase(previous_account_transactions_file)

    for account_transactions_db in _account_transactions_dbs.values():
        transactions = account_transactions_db.read_multiple()["data"]
        for transaction in transactions:
            if transaction["related_account_id"] == account_id:
                transaction["related_account_id"] = account_id - 1
                account_transactions_db.update(transaction["id"], transaction)
            elif transaction["related_account_id"] == account_id - 1:
                transaction["related_account_id"] = account_id
                account_transactions_db.update(transaction["id"], transaction)

    return account_id - 1

# Account_transactions


def accounts_transactions_read(account_id: int,
                               page_num: int | None = None,
                               reverse: bool = False) -> dict | None:
    if not _accounts_db.exists(account_id):
        return None
    account_transactions = _account_transactions_dbs[account_id].read_multiple(
        page_num, PAGE_SIZE, reverse=reverse
    )
    account_transactions["account_id"] = account_id
    return account_transactions


def _update_account_transaction_balance(account_id: int) -> None:
    account_transactions = _account_transactions_dbs[account_id].read_multiple()["data"]
    balance = None
    for account_transaction in account_transactions:
        if account_transaction["id"] == 1:
            balance = account_transaction["balance_after_transaction"]
        else:
            balance += account_transaction["transaction_amount"]
            account_transaction["balance_after_transaction"] = balance
            _account_transactions_dbs[account_id].update(account_transaction["id"], account_transaction)


def _shift_related_transaction_ids(account_id: int, first_transaction_id: int, shift: int) -> None:
    for account_transactions_db in _account_transactions_dbs.values():
        transactions = account_transactions_db.read_multiple(
            filters={"related_account_id": lambda value: value == account_id}
        )["data"]
        for transaction in transactions:
            related_transaction_id = transaction["related_transaction_id"]
            if related_transaction_id is not None and related_transaction_id >= first_transaction_id:
                transaction["related_transaction_id"] = related_transaction_id + shift
                account_transactions_db.update(transaction["id"], transaction)


def accounts_transactions_delete(account_id: int,
                                 transaction_id: int) -> bool:
    if not _accounts_db.exists(account_id):
        return None
    if transaction_id == 1:
        return None
    transaction = _account_transactions_dbs[account_id].read(transaction_id)
    if transaction is None:
        return None

    related_account_id = transaction["related_account_id"]
    related_transaction_id = transaction["related_transaction_id"]

    if not _account_transactions_dbs[account_id].delete(transaction_id):
        return None
    _shift_related_transaction_ids(account_id, transaction_id + 1, -1)
    _update_account_transaction_balance(account_id)

    if related_account_id is not None and related_transaction_id is not None:
        _account_transactions_dbs[related_account_id].delete(related_transaction_id)
        _shift_related_transaction_ids(related_account_id, related_transaction_id + 1, -1)
        _update_account_transaction_balance(related_account_id)

    return {
        "account_id": account_id,
        "transaction_id": transaction_id
    }


def _validate_transaction(
        transaction_datetime: datetime,
        account_id: int | None,
        amount: Decimal | None,
        category_id: int | None) -> bool:
    if account_id is None or amount is None or category_id is None:
        return False
    if not _accounts_db.exists(account_id) or not _categories_db.exists(category_id):
        return False
    if amount <= Decimal("0"):
        return False
    if transaction_datetime.tzinfo is None or transaction_datetime.utcoffset() is None:
        return False
    opening_datetime = _account_transactions_dbs[account_id].read(1)["transaction_datetime"]
    if transaction_datetime <= opening_datetime:
        return False
    return True


def _validate_related_transaction(
        main_account_id: int,
        main_amount: Decimal,
        main_category_id: int,
        related_account_id: int | None,
        related_amount: Decimal | None,
        related_category_id: int | None) -> bool:
    if main_account_id == related_account_id:
        return False

    main_category = _categories_db.read(main_category_id)
    related_category = _categories_db.read(related_category_id)
    main_statistics_group = main_category["statistics_group"]
    related_statistics_group = related_category["statistics_group"]
    if main_statistics_group != related_statistics_group:
        return False
    if not STATISTICS_GROUPS[main_statistics_group]["requires_related_transaction"]:
        return False
    if main_category["amount_sign"] == related_category["amount_sign"]:
        return False

    # Any configured category pairing must be reciprocal and match this transaction.
    if (main_category["related_category_id"] is not None or
            related_category["related_category_id"] is not None):
        if (main_category["related_category_id"] != related_category_id or
                related_category["related_category_id"] != main_category_id):
            return False

    statistics_group = STATISTICS_GROUPS[main_statistics_group]
    main_currency = _accounts_db.read(main_account_id)["currency_code"]
    related_currency = _accounts_db.read(related_account_id)["currency_code"]
    if statistics_group["requires_related_currency"]:
        if main_currency == related_currency:
            return False
    else:
        if main_currency != related_currency or main_amount != related_amount:
            return False

    return True


def _create_account_transaction(
        transaction_datetime: datetime,
        account_id: int,
        amount: Decimal,
        category_id: int) -> int:
    category = _categories_db.read(category_id)
    categorized_amount = amount if category["amount_sign"] == AMOUNT_SIGN_POSITIVE else -amount

    account_transactions_db = _account_transactions_dbs[account_id]
    insert_id = None
    for account_transaction in account_transactions_db.read_multiple()["data"]:
        if account_transaction["transaction_datetime"] > transaction_datetime:
            insert_id = account_transaction["id"]
            break

    transaction = {
        "transaction_amount": categorized_amount,
        "transaction_datetime": transaction_datetime,
        "category_id": category_id,
    }
    if insert_id is None:
        transaction_id = account_transactions_db.create(transaction)
    else:
        transaction_id = account_transactions_db.insert(insert_id, transaction)
        _shift_related_transaction_ids(account_id, insert_id, 1)
    _update_account_transaction_balance(account_id)
    return transaction_id


def accounts_transactions_create(
        transaction_datetime: datetime,
        transaction_datetime_fold: bool,
        main_account_id: int,
        main_amount: Decimal,
        main_category_id: int,
        related_account_id: int | None = None,
        related_amount: Decimal | None = None,
        related_category_id: int | None = None) -> dict:
    main_transaction_id = None
    related_transaction_id = None

    if not _accounts_db.exists(main_account_id):
        return None
    transaction_datetime = _local_datetime_in_time_zone(
        transaction_datetime,
        _accounts_db.read(main_account_id)["time_zone"],
        transaction_datetime_fold,
    )
    if transaction_datetime is None or transaction_datetime > time_services.get_current_utc():
        return None

    if not _validate_transaction(transaction_datetime,
                                 main_account_id,
                                 main_amount,
                                 main_category_id):
        return None

    main_category = _categories_db.read(main_category_id)
    requires_related_transaction = STATISTICS_GROUPS[main_category["statistics_group"]]["requires_related_transaction"]
    if requires_related_transaction:
        if not _validate_transaction(transaction_datetime,
                                     related_account_id,
                                     related_amount,
                                     related_category_id):
            return None
        if not _validate_related_transaction(main_account_id,
                                             main_amount,
                                             main_category_id,
                                             related_account_id,
                                             related_amount,
                                             related_category_id):
            return None

    if requires_related_transaction:
        main_transaction_id = _create_account_transaction(transaction_datetime,
                                                          main_account_id,
                                                          main_amount,
                                                          main_category_id)
        related_transaction_id = _create_account_transaction(transaction_datetime,
                                                             related_account_id,
                                                             related_amount,
                                                             related_category_id)
        main_transaction = _account_transactions_dbs[main_account_id].read(main_transaction_id)
        related_transaction = _account_transactions_dbs[related_account_id].read(related_transaction_id)
        main_transaction["related_account_id"] = related_account_id
        main_transaction["related_transaction_id"] = related_transaction_id
        related_transaction["related_account_id"] = main_account_id
        related_transaction["related_transaction_id"] = main_transaction_id
        _account_transactions_dbs[main_account_id].update(main_transaction_id, main_transaction)
        _account_transactions_dbs[related_account_id].update(related_transaction_id, related_transaction)
    else:
        main_transaction_id = _create_account_transaction(transaction_datetime,
                                                          main_account_id,
                                                          main_amount,
                                                          main_category_id)

    return {
        "main_transaction":
        {
            "account_id": main_account_id,
            "transaction_id": main_transaction_id
        },
        "related_transaction":
        {
            "account_id": related_account_id,
            "transaction_id": related_transaction_id
        }
    }


def accounts_transactions_read_all(page_num: int | None = None) -> dict:
    all_account_transactions = []
    for account_id in _account_transactions_dbs:
        all_account_transactions.extend([
            {
                **{k: v for k, v in transaction.items() if k != "id"},
                "account_id": account_id,
                "transaction_id": transaction["id"]
            }
            for transaction in _account_transactions_dbs[account_id].read_multiple()["data"]
            if transaction["id"] != 1
        ])

    all_account_transactions = sorted(
        all_account_transactions,
        key=lambda transaction: transaction["transaction_datetime"],
        reverse=True
    )

    if page_num is None:
        return {
            'page_num': None,
            'page_size': None,
            'total_pages': None,
            'data': all_account_transactions
        }

    page_size = max(PAGE_SIZE, 1)
    total_pages = (len(all_account_transactions) + page_size - 1) // page_size
    page_num = min(max(page_num, 1), max(total_pages, 1))

    start = (page_num - 1) * page_size
    end = start + page_size

    return {
        'page_num': page_num,
        'page_size': page_size,
        'total_pages': total_pages,
        'data': all_account_transactions[start:end]
    }
