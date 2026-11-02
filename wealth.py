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
PAGE_SIZE = 20
TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "account")
ACCOUNT_COLUMNS = ("id", "account_name", "currency", "institution")
ACCOUNT_TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "balance")
MONEY_PRECISION = Decimal("0.01")


def _format_money(value):
    rounded_value = Decimal(str(value)).quantize(
        MONEY_PRECISION, rounding=ROUND_HALF_UP
    )
    return f"{rounded_value:.2f}"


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


def initialize():
    ACCOUNTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    if not TRANSACTIONS_FILE.exists():
        pd.DataFrame(columns=TRANSACTION_COLUMNS).to_csv(TRANSACTIONS_FILE, index=False)
    if not ACCOUNTS_FILE.exists():
        pd.DataFrame(columns=ACCOUNT_COLUMNS).to_csv(ACCOUNTS_FILE, index=False)


def get_currencies():
    return _get_transaction_options("currencies")


def get_categories():
    return _get_transaction_options("categories")


def get_transaction_accounts():
    return pd.read_csv(ACCOUNTS_FILE).to_dict(orient="records")


def _get_transaction_options(option_type):
    with TRANSACTION_OPTIONS_FILE.open(encoding="utf-8") as options_file:
        return json.load(options_file)[option_type]


def get_transactions(page):
    transactions = pd.read_csv(TRANSACTIONS_FILE)
    total_pages = (len(transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    return {
        "transactions": transactions.iloc[start : start + PAGE_SIZE].to_dict(
            orient="records"
        ),
        "accounts": get_transaction_accounts(),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_accounts(page):
    accounts = pd.read_csv(ACCOUNTS_FILE)
    total_pages = (len(accounts) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE
    account_records = accounts.iloc[start : start + PAGE_SIZE].to_dict(
        orient="records"
    )
    for account in account_records:
        account_transactions = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account['id']}.csv"
        )
        account["balance"] = account_transactions.iloc[-1]["balance"]

    return {
        "accounts": account_records,
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_account_transactions(account_id, page):
    try:
        account_transactions = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account_id}.csv"
        ).fillna("")
    except FileNotFoundError:
        return None

    total_pages = (len(account_transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    return {
        "account_id": account_id,
        "transactions": account_transactions.iloc[
            start : start + PAGE_SIZE
        ].to_dict(orient="records"),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def add_transaction(amount, transaction_date, category, account):
    transactions = pd.read_csv(TRANSACTIONS_FILE, dtype={"amount": str})
    next_id = int(transactions["id"].max()) + 1 if not transactions.empty else 1
    account_file = ACCOUNTS_DIRECTORY / f"{account}.csv"
    account_transactions = pd.read_csv(
        account_file, dtype={"amount": str, "balance": str}
    )
    _check_date_order(transaction_date, transactions)
    _check_date_order(transaction_date, account_transactions)
    account_transaction_id = int(account_transactions["id"].max()) + 1
    formatted_amount = _format_money(amount)
    new_balance = _format_money(
        Decimal(account_transactions.iloc[-1]["balance"])
        + Decimal(formatted_amount)
    )
    new_transaction = pd.DataFrame(
        [
            {
                "id": next_id,
                "amount": formatted_amount,
                "date": transaction_date,
                "category": category,
                "account": account,
            }
        ],
        columns=TRANSACTION_COLUMNS,
    )
    new_account_transaction = pd.DataFrame(
        [
            {
                "id": account_transaction_id,
                "amount": formatted_amount,
                "date": transaction_date,
                "category": category,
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


def add_wealth_account(account_name, currency, institution, transaction_date, balance):
    accounts = pd.read_csv(ACCOUNTS_FILE)
    next_id = int(accounts["id"].max()) + 1 if not accounts.empty else 1
    new_account = pd.DataFrame(
        [
            {
                "id": next_id,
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
                "id": 1,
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
