from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from pathlib import Path
from csvdb import create_csvdb, CSVDB
from appconfig import APPCONFIG

# Path
DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
ACCOUNTS_DIRECTORY = DATA_DIRECTORY / "accounts"
ACCOUNTS_FILE = DATA_DIRECTORY / "accounts.csv"
CATEGORIES_FILE = DATA_DIRECTORY / "categories.csv"

# CSV headers
ACCOUNT_COLUMNS = ("name-string", "currency-string", "institution-string", "timezone-timezone")
CATEGORY_COLUMNS = ("name-string", "type-string", "statistics-string")
ACCOUNT_TRANSACTION_COLUMNS = ("amount-money", "datetime-datetime", "category-int", "balance-money")

# Options
CATEGORY_TYPES_NEGATIVE = "-"
CATEGORY_TYPES_POSITIVE = "+"
CATEGORY_TYPES = (
    CATEGORY_TYPES_NEGATIVE,
    CATEGORY_TYPES_POSITIVE
)
CATEGORY_STATISTICS_EXCLUDED = "excluded"
CATEGORY_STATISTICS_NON_INVESTMENT = "non_investment"
CATEGORY_STATISTICS_INVESTMENT = "investment"
CATEGORY_STATISTICS = (
    CATEGORY_STATISTICS_EXCLUDED,
    CATEGORY_STATISTICS_NON_INVESTMENT,
    CATEGORY_STATISTICS_INVESTMENT,
)

# Read config
PAGE_SIZE = APPCONFIG["page_size"]
TRANSACTION_SUPPORTED_CURRENCIES = APPCONFIG["transaction_supported_currencies"]
STATISTICS_SUPPORTED_CURRENCIES = APPCONFIG["statistics_supported_currencies"]

# Initialize data
ACCOUNTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
if not ACCOUNTS_FILE.exists():
    create_csvdb(ACCOUNTS_FILE, ACCOUNT_COLUMNS)
if not CATEGORIES_FILE.exists():
    create_csvdb(CATEGORIES_FILE, CATEGORY_COLUMNS)

# CSVDB
ACCOUNTS_DB = CSVDB(ACCOUNTS_FILE)
CATEGORIES_DB = CSVDB(CATEGORIES_FILE)
ACCOUNT_TRANSACTIONS_DBS = {}
for account_id in [account["id"] for account in ACCOUNTS_DB.read_multiple()["data"]]:
    ACCOUNT_TRANSACTIONS_DBS[account_id] = CSVDB(ACCOUNTS_DIRECTORY / f"{account_id}.csv")

# API

# Categories


def read_categories(page_num: int | None = None) -> dict:
    return CATEGORIES_DB.read_multiple(page_num, PAGE_SIZE)


def create_category(category_name: str,
                    category_type: str,
                    category_statistics: str) -> int:
    return CATEGORIES_DB.create({
        "name": category_name,
        "type": category_type,
        "statistics": category_statistics
    })


def update_category(category_id: int,
                    category_name: str,
                    category_statistics: str) -> int | None:
    category = CATEGORIES_DB.read(category_id)
    if category is None:
        return None
    category["name"] = category_name
    category["statistics"] = category_statistics
    CATEGORIES_DB.update(category_id, category)
    return category_id


def move_up_category(category_id: int) -> int | None:
    if not CATEGORIES_DB.move_up(category_id):
        return None

    for account in ACCOUNTS_DB.read_multiple()["data"]:
        account_transactions_db = ACCOUNT_TRANSACTIONS_DBS[account["id"]]
        account_transactions = account_transactions_db.read_multiple(
            filters={
                "category": lambda v: v == category_id or v == category_id - 1
            })["data"]
        for record in account_transactions:
            record["category"] = category_id - 1 if record["category"] == category_id else category_id
            account_transactions_db.update(record["id"], record)

    return category_id - 1

# Accounts


def read_accounts(page_num: int | None = None) -> dict:
    accounts = ACCOUNTS_DB.read_multiple(page_num, PAGE_SIZE)
    for account in accounts["data"]:
        account_transactions = ACCOUNT_TRANSACTIONS_DBS[account["id"]]
        account["balance"] = account_transactions.read(len(account_transactions))["balance"]
    return accounts


def read_account_details(account_id: int) -> dict:
    return ACCOUNTS_DB.read(account_id)


def create_account(account_name: str,
                   account_currency: str,
                   account_institution: str,
                   account_timezone: ZoneInfo,
                   opening_datetime: datetime,
                   opening_datetime_fold: bool,
                   opening_balance: Decimal) -> int | None:
    opening_datetime = opening_datetime.replace(tzinfo=account_timezone, fold=opening_datetime_fold)
    account_id = ACCOUNTS_DB.create({
        "name": account_name,
        "currency": account_currency,
        "institution": account_institution,
        "timezone": account_timezone
    })
    create_csvdb(ACCOUNTS_DIRECTORY / f"{account_id}.csv", ACCOUNT_TRANSACTION_COLUMNS)
    ACCOUNT_TRANSACTIONS_DBS[account_id] = CSVDB(ACCOUNTS_DIRECTORY / f"{account_id}.csv")
    ACCOUNT_TRANSACTIONS_DBS[account_id].create({
        "datetime": opening_datetime,
        "balance": opening_balance
    })
    return account_id


def update_account(account_id: int,
                   account_name: str,
                   account_currency: str,
                   account_institution: str,
                   account_timezone: ZoneInfo) -> int | None:
    account = ACCOUNTS_DB.read(account_id)
    if account is None:
        return None
    account["name"] = account_name
    account["currency"] = account_currency
    account["institution"] = account_institution
    account["timezone"] = account_timezone
    ACCOUNTS_DB.update(account_id, account)
    return account_id


def move_up_account(account_id: int) -> int | None:
    if not ACCOUNTS_DB.move_up(account_id):
        return None

    account_ledger_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
    previous_account_ledger_file = ACCOUNTS_DIRECTORY / f"{account_id - 1}.csv"
    temporary_ledger_file = ACCOUNTS_DIRECTORY / "temp.csv"

    account_ledger_file.replace(temporary_ledger_file)
    previous_account_ledger_file.replace(account_ledger_file)
    temporary_ledger_file.replace(previous_account_ledger_file)

    ACCOUNT_TRANSACTIONS_DBS[account_id] = CSVDB(account_ledger_file)
    ACCOUNT_TRANSACTIONS_DBS[account_id - 1] = CSVDB(previous_account_ledger_file)
    return account_id - 1

# Account_transactions


def read_account_transactions(account_id: int,
                              page_num: int | None = None) -> dict | None:
    if not ACCOUNTS_DB.exists(account_id):
        return None
    account_transactions = ACCOUNT_TRANSACTIONS_DBS[account_id].read_multiple(page_num, PAGE_SIZE, reverse=True)
    account_transactions['account_id'] = account_id
    return account_transactions


def _update_account_transaction_balance(account_id: int) -> None:
    account_transactions = ACCOUNT_TRANSACTIONS_DBS[account_id].read_multiple()["data"]
    balance = None
    for account_transaction in account_transactions:
        if account_transaction["id"] == 1:
            balance = account_transaction["balance"]
        else:
            balance += account_transaction["amount"]
            account_transaction["balance"] = balance
            ACCOUNT_TRANSACTIONS_DBS[account_id].update(account_transaction["id"], account_transaction)


def delete_account_transaction(account_id: int,
                               transaction_id: int) -> bool:
    if not ACCOUNTS_DB.exists(account_id):
        return None
    if transaction_id == 1 or not ACCOUNT_TRANSACTIONS_DBS[account_id].delete(transaction_id):
        return None
    _update_account_transaction_balance(account_id)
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
    if not ACCOUNTS_DB.exists(account_id) or not CATEGORIES_DB.exists(category_id):
        return False
    if amount <= Decimal("0"):
        return False
    if transaction_datetime.tzinfo is None or transaction_datetime.utcoffset() is None:
        return False
    opening_datetime = ACCOUNT_TRANSACTIONS_DBS[account_id].read(1)["datetime"]
    if transaction_datetime <= opening_datetime:
        return False
    return True


def _create_account_transaction(
        transaction_datetime: datetime,
        account_id: int,
        amount: Decimal,
        category_id: int) -> int:
    category = CATEGORIES_DB.read(category_id)
    signed_amount = amount if category["type"] == CATEGORY_TYPES_POSITIVE else -amount

    account_transactions_db = ACCOUNT_TRANSACTIONS_DBS[account_id]
    insert_id = None
    for account_transaction in account_transactions_db.read_multiple()["data"]:
        if account_transaction["datetime"] > transaction_datetime:
            insert_id = account_transaction["id"]
            break

    transaction = {
        "amount": signed_amount,
        "datetime": transaction_datetime,
        "category": category_id
    }
    if insert_id is None:
        transaction_id = account_transactions_db.create(transaction)
    else:
        transaction_id = account_transactions_db.insert(insert_id, transaction)
    _update_account_transaction_balance(account_id)
    return transaction_id


def create_account_transaction(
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

    if not ACCOUNTS_DB.exists(main_account_id):
        return None, None
    transaction_datetime = transaction_datetime.replace(tzinfo=ACCOUNTS_DB.read(main_account_id)["timezone"],
                                                        fold=transaction_datetime_fold)

    if _validate_transaction(transaction_datetime,
                             main_account_id,
                             main_amount,
                             main_category_id):
        main_categories = CATEGORIES_DB.read(main_category_id)
        if main_categories["statistics"] != CATEGORY_STATISTICS_EXCLUDED:
            main_transaction_id = _create_account_transaction(transaction_datetime,
                                                              main_account_id,
                                                              main_amount,
                                                              main_category_id)
        elif _validate_transaction(transaction_datetime,
                                   related_account_id,
                                   related_amount,
                                   related_category_id):
            related_categories = CATEGORIES_DB.read(related_category_id)
            if related_categories["statistics"] == CATEGORY_STATISTICS_EXCLUDED:
                if main_categories["type"] != related_categories["type"] and main_account_id != related_account_id:
                    main_transaction_id = _create_account_transaction(transaction_datetime,
                                                                      main_account_id,
                                                                      main_amount,
                                                                      main_category_id)
                    related_transaction_id = _create_account_transaction(transaction_datetime,
                                                                         related_account_id,
                                                                         related_amount,
                                                                         related_category_id)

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


def read_all_account_transactions(page_num: int | None = None) -> dict:
    all_account_transactions = []
    for account_id in ACCOUNT_TRANSACTIONS_DBS:
        all_account_transactions.extend([
            {
                **{k: v for k, v in transaction.items() if k != "id"},
                "account": account_id,
                "transaction": transaction["id"]
            }
            for transaction in ACCOUNT_TRANSACTIONS_DBS[account_id].read_multiple()["data"]
            if transaction["id"] != 1
        ])

    all_account_transactions = sorted(
        all_account_transactions,
        key=lambda transaction: transaction['datetime'],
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
