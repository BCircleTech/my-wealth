import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import pandas as pd


DATA_DIRECTORY = Path("data")
WEALTH_DIRECTORY = DATA_DIRECTORY / "wealth"
ACCOUNTS_DIRECTORY = WEALTH_DIRECTORY / "accounts"
TRANSACTION_OPTIONS_FILE = WEALTH_DIRECTORY / "transaction_options.json"
TRANSACTIONS_FILE = WEALTH_DIRECTORY / "transactions.csv"
ACCOUNTS_FILE = WEALTH_DIRECTORY / "accounts.csv"
CATEGORIES_FILE = WEALTH_DIRECTORY / "categories.csv"
PAGE_SIZE = 20
TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "account")
ACCOUNT_COLUMNS = ("id", "account_name", "currency", "institution")
ACCOUNT_TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "balance")
CATEGORY_COLUMNS = ("id", "name", "type")
CATEGORY_TYPES = ("-", "+")
MONEY_PRECISION = Decimal("0.01")


# Internal functions.
def _format_money(value):
    rounded_value = Decimal(str(value)).quantize(
        MONEY_PRECISION, rounding=ROUND_HALF_UP
    )
    return f"{rounded_value:.2f}"


def _next_id(records):
    return max((int(record_id) for record_id in records["id"]), default=0) + 1


def _check_date_order(new_date, records):
    if records.empty:
        return

    last_record_date = pd.to_datetime(
        records.iloc[-1]["date"], format="%Y-%m-%d"
    )
    new_date = pd.to_datetime(new_date, format="%Y-%m-%d")
    if new_date < last_record_date:
        raise ValueError(
            f"新录入日期不能早于最后一条记录日期。"
        )


def _get_option_values(option_type):
    with TRANSACTION_OPTIONS_FILE.open(encoding="utf-8") as options_file:
        return json.load(options_file)[option_type]


def initialize_wealth_data():
    ACCOUNTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    if not TRANSACTIONS_FILE.exists():
        pd.DataFrame(columns=TRANSACTION_COLUMNS).to_csv(TRANSACTIONS_FILE, index=False)
    if not ACCOUNTS_FILE.exists():
        pd.DataFrame(columns=ACCOUNT_COLUMNS).to_csv(ACCOUNTS_FILE, index=False)
    if not CATEGORIES_FILE.exists():
        pd.DataFrame(columns=CATEGORY_COLUMNS).to_csv(CATEGORIES_FILE, index=False)


def get_currency_options():
    return _get_option_values("currencies")


def get_category_type_options():
    return CATEGORY_TYPES


def get_transaction_account_options():
    return pd.read_csv(ACCOUNTS_FILE, dtype={"id": str}).to_dict(
        orient="records"
    )


def get_category_options():
    return pd.read_csv(CATEGORIES_FILE, dtype={"id": str}).to_dict(
        orient="records"
    )


def _add_category_displays(transactions):
    categories = get_category_options()
    category_displays = {
        str(category["id"]): f'{category["type"]}-{category["name"]}'
        for category in categories
    }
    for transaction in transactions:
        category_id = str(transaction["category"])
        transaction["category_display"] = category_displays.get(
            category_id, category_id
        )
    return transactions


# Functions for rendering web pages.
def get_accounts_page(page):
    accounts = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    total_pages = (len(accounts) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE
    account_records = accounts.iloc[start : start + PAGE_SIZE].to_dict(
        orient="records"
    )
    for account in account_records:
        account_transactions = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account['id']}.csv",
            dtype={"id": str, "category": str},
        )
        account["balance"] = account_transactions.iloc[-1]["balance"]

    return {
        "accounts": account_records,
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_account_transactions_page(account_id, page):
    try:
        account_transactions = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account_id}.csv",
            dtype={"id": str, "category": str},
        ).fillna("")
    except FileNotFoundError:
        return None

    total_pages = (len(account_transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    transactions = account_transactions.iloc[
        start : start + PAGE_SIZE
    ].to_dict(orient="records")

    return {
        "account_id": account_id,
        "transactions": _add_category_displays(transactions),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_categories_page(page):
    categories = pd.read_csv(CATEGORIES_FILE, dtype={"id": str})
    total_pages = (len(categories) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    return {
        "categories": categories.iloc[start : start + PAGE_SIZE].to_dict(
            orient="records"
        ),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_transactions_page(page):
    transactions = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={"id": str, "category": str, "account": str},
    )
    total_pages = (len(transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    transactions = transactions.iloc[start : start + PAGE_SIZE].to_dict(
        orient="records"
    )

    return {
        "transactions": _add_category_displays(transactions),
        "accounts": get_transaction_account_options(),
        "current_page": current_page,
        "total_pages": total_pages,
    }


# Functions called by API routes.
def add_account(account_name, currency, institution, transaction_date, balance):
    accounts = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    next_id = _next_id(accounts)
    new_account = pd.DataFrame(
        [
            {
                "id": str(next_id),
                "account_name": account_name,
                "currency": currency,
                "institution": institution,
            }
        ],
        columns=ACCOUNT_COLUMNS,
    )
    pd.concat([accounts, new_account], ignore_index=True).to_csv(
        ACCOUNTS_FILE, index=False
    )
    initial_transaction = pd.DataFrame(
        [
            {
                "id": "1",
                "amount": "",
                "date": transaction_date,
                "category": "",
                "balance": _format_money(balance),
            }
        ],
        columns=ACCOUNT_TRANSACTION_COLUMNS,
    )
    initial_transaction.to_csv(
        ACCOUNTS_DIRECTORY / f"{next_id}.csv", index=False
    )

    return next_id


def add_category(name, category_type):
    categories = pd.read_csv(CATEGORIES_FILE, dtype={"id": str})
    next_id = _next_id(categories)
    new_category = pd.DataFrame(
        [{"id": str(next_id), "name": name, "type": category_type}],
        columns=CATEGORY_COLUMNS,
    )
    pd.concat([categories, new_category], ignore_index=True).to_csv(
        CATEGORIES_FILE, index=False
    )
    return next_id


def add_transaction(amount, transaction_date, category, account):
    transactions = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={"id": str, "amount": str, "category": str, "account": str},
    )
    next_id = _next_id(transactions)
    category_id = str(category)
    account_id = str(account)
    account_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
    account_transactions = pd.read_csv(
        account_file,
        dtype={
            "id": str,
            "amount": str,
            "category": str,
            "balance": str,
        },
    )
    _check_date_order(transaction_date, transactions)
    _check_date_order(transaction_date, account_transactions)
    account_transaction_id = _next_id(account_transactions)
    formatted_amount = _format_money(amount)
    new_balance = _format_money(
        Decimal(account_transactions.iloc[-1]["balance"])
        + Decimal(formatted_amount)
    )
    new_transaction = pd.DataFrame(
        [
            {
                "id": str(next_id),
                "amount": formatted_amount,
                "date": transaction_date,
                "category": category_id,
                "account": account_id,
            }
        ],
        columns=TRANSACTION_COLUMNS,
    )
    new_account_transaction = pd.DataFrame(
        [
            {
                "id": str(account_transaction_id),
                "amount": formatted_amount,
                "date": transaction_date,
                "category": category_id,
                "balance": new_balance,
            }
        ],
        columns=ACCOUNT_TRANSACTION_COLUMNS,
    )
    pd.concat([transactions, new_transaction], ignore_index=True).to_csv(
        TRANSACTIONS_FILE, index=False
    )
    pd.concat(
        [account_transactions, new_account_transaction], ignore_index=True
    ).to_csv(account_file, index=False)

    return next_id
