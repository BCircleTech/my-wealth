import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen
import pandas as pd


DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
WEALTH_DIRECTORY = DATA_DIRECTORY / "wealth"
ACCOUNTS_DIRECTORY = WEALTH_DIRECTORY / "accounts"
WEALTH_CONFIG_FILE = WEALTH_DIRECTORY / "wealth_config.json"
TRANSACTIONS_FILE = WEALTH_DIRECTORY / "transactions.csv"
ACCOUNTS_FILE = WEALTH_DIRECTORY / "accounts.csv"
CATEGORIES_FILE = WEALTH_DIRECTORY / "categories.csv"
EXCHANGE_RATES_CACHE_FILE = WEALTH_DIRECTORY / "latest_exchange_rates.json"
PAGE_SIZE = 20
TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "account")
ACCOUNT_COLUMNS = ("id", "account_name", "currency", "institution")
ACCOUNT_TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "balance")
CATEGORY_COLUMNS = ("id", "name", "type", "include_in_statistics")
CATEGORY_TYPES = ("-", "+")
MONEY_PRECISION = Decimal("0.01")
EXCHANGE_RATE_TIMEOUT = 5
EXCHANGE_RATES_CACHE_MAX_AGE = timedelta(minutes=10)


# Internal functions.
def _format_money(value):
    rounded_value = Decimal(str(value)).quantize(
        MONEY_PRECISION, rounding=ROUND_HALF_UP
    )
    return f"{rounded_value:.2f}"


def _next_id(records):
    return max((int(record_id) for record_id in records["id"]), default=0) + 1


def _get_config_values(config_key):
    with WEALTH_CONFIG_FILE.open(encoding="utf-8") as config_file:
        return json.load(config_file)[config_key]


def _get_latest_exchange_rates():
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            data = json.load(cache_file)
        fetched_at = datetime.fromisoformat(data["ts"].replace("Z", "+00:00"))
        cache_age = datetime.now(timezone.utc) - fetched_at.astimezone(timezone.utc)
        if timedelta(0) <= cache_age < EXCHANGE_RATES_CACHE_MAX_AGE:
            return

    url = "https://cdn.moneyconvert.net/api/latest.json"
    with urlopen(url, timeout=EXCHANGE_RATE_TIMEOUT) as response:
        data = json.load(response)
    EXCHANGE_RATES_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with EXCHANGE_RATES_CACHE_FILE.open("w", encoding="utf-8") as cache_file:
        json.dump(data, cache_file)


def _read_latest_exchange_rates():
    _get_latest_exchange_rates()
    with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
        data = json.load(cache_file)
    return data["base"], {
        currency: Decimal(str(rate))
        for currency, rate in data["rates"].items()
    }


def _get_exchange_rate(source_currency, target_currency, base_currency, rates):
    if source_currency == target_currency:
        return Decimal("1")

    source_rate = (
        Decimal("1") if source_currency == base_currency else rates[source_currency]
    )
    target_rate = (
        Decimal("1") if target_currency == base_currency else rates[target_currency]
    )
    return target_rate / source_rate


def initialize_wealth_data():
    ACCOUNTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    if not TRANSACTIONS_FILE.exists():
        pd.DataFrame(columns=TRANSACTION_COLUMNS).to_csv(TRANSACTIONS_FILE, index=False)
    if not ACCOUNTS_FILE.exists():
        pd.DataFrame(columns=ACCOUNT_COLUMNS).to_csv(ACCOUNTS_FILE, index=False)
    if not CATEGORIES_FILE.exists():
        pd.DataFrame(columns=CATEGORY_COLUMNS).to_csv(CATEGORIES_FILE, index=False)


def get_transaction_supported_currencies():
    return _get_config_values("transaction_supported_currencies")


def get_statistics_supported_currencies():
    return _get_config_values("statistics_supported_currencies")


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

    account_transactions = account_transactions.sort_values(
        "id", ascending=False, kind="stable", key=pd.to_numeric
    ).reset_index(drop=True)
    total_pages = (len(account_transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    transactions = account_transactions.iloc[
        start : start + PAGE_SIZE
    ].to_dict(orient="records")

    return {
        "account_id": account_id,
        "transactions": transactions,
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_categories_page(page):
    categories = pd.read_csv(
        CATEGORIES_FILE, dtype={"id": str, "include_in_statistics": str}
    )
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
    ).sort_values(
        "id", ascending=False, kind="stable", key=pd.to_numeric
    ).reset_index(drop=True)
    total_pages = (len(transactions) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page, 1), max(total_pages, 1))
    start = (current_page - 1) * PAGE_SIZE

    transactions = transactions.iloc[start : start + PAGE_SIZE].to_dict(
        orient="records"
    )

    return {
        "transactions": transactions,
        "accounts": get_transaction_account_options(),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def _get_asset_totals():
    accounts = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    totals = {
        currency: {
            "total": Decimal("0.00"),
            "month_start_total": Decimal("0.00"),
        }
        for currency in get_transaction_supported_currencies()
    }
    month_start = datetime.now().date().replace(day=1)

    for account in accounts.to_dict(orient="records"):
        currency = account["currency"]
        account_transactions = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account['id']}.csv",
            dtype={"id": str, "category": str},
        )
        balance = Decimal(str(account_transactions.iloc[-1]["balance"]))
        transaction_dates = pd.to_datetime(account_transactions["date"])
        prior_mask = transaction_dates < pd.Timestamp(month_start)
        if prior_mask.any():
            latest_prior_index = transaction_dates[prior_mask].iloc[::-1].idxmax()
            month_start_balance = Decimal(
                str(account_transactions.loc[latest_prior_index, "balance"])
            )
        else:
            month_start_balance = Decimal(
                str(account_transactions.iloc[0]["balance"])
            )
        totals[currency]["total"] += balance
        totals[currency]["month_start_total"] += month_start_balance

    return [
        {
            "currency": currency,
            "total": values["total"],
            "month_start_total": values["month_start_total"],
        }
        for currency, values in totals.items()
    ]


def get_converted_asset_totals(equivalent_currency):
    asset_totals = _get_asset_totals()
    latest_rates = _read_latest_exchange_rates()
    converted_asset_totals = []
    for item in asset_totals:
        currency = item["currency"]
        total = item["total"]
        monthly_change = total - item["month_start_total"]
        rate = _get_exchange_rate(currency, equivalent_currency, *latest_rates)
        converted_total = (total * rate).quantize(
            MONEY_PRECISION, rounding=ROUND_HALF_UP
        )
        converted_monthly_change = (monthly_change * rate).quantize(
            MONEY_PRECISION, rounding=ROUND_HALF_UP
        )
        converted_asset_totals.append(
            {
                "currency": currency,
                "total": total,
                "monthly_change": monthly_change,
                "converted_total": converted_total,
                "converted_monthly_change": converted_monthly_change,
                "rate": rate,
            }
        )
    return converted_asset_totals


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


def add_category(name, category_type, include_in_statistics):
    categories = pd.read_csv(
        CATEGORIES_FILE, dtype={"id": str, "include_in_statistics": str}
    )
    next_id = _next_id(categories)
    new_category = pd.DataFrame(
        [
            {
                "id": str(next_id),
                "name": name,
                "type": category_type,
                "include_in_statistics": include_in_statistics,
            }
        ],
        columns=CATEGORY_COLUMNS,
    )
    pd.concat([categories, new_category], ignore_index=True).to_csv(
        CATEGORIES_FILE, index=False
    )
    return next_id


def move_category(category_id):
    categories = pd.read_csv(
        CATEGORIES_FILE, dtype={"id": str, "include_in_statistics": str}
    )
    category_id = str(category_id)
    adjacent_category_id = str(int(category_id) - 1)
    category_id_swap = {
        category_id: adjacent_category_id,
        adjacent_category_id: category_id,
    }
    categories["id"] = categories["id"].replace(category_id_swap)
    categories = categories.sort_values(
        "id", key=lambda ids: ids.astype(int)
    )

    reference_files = [TRANSACTIONS_FILE]
    account_ids = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})["id"]
    reference_files.extend(
        ACCOUNTS_DIRECTORY / f"{account_id}.csv" for account_id in account_ids
    )
    for csv_file in reference_files:
        references = pd.read_csv(csv_file, dtype={"category": str})
        references["category"] = references["category"].replace(
            category_id_swap
        )
        references.to_csv(csv_file, index=False)

    categories.to_csv(CATEGORIES_FILE, index=False)
    return int(adjacent_category_id)


def move_account(account_id):
    accounts = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    account_id = str(account_id)
    adjacent_account_id = str(int(account_id) - 1)
    account_id_swap = {
        account_id: adjacent_account_id,
        adjacent_account_id: account_id,
    }
    accounts["id"] = accounts["id"].replace(account_id_swap)
    accounts = accounts.sort_values("id", key=lambda ids: ids.astype(int))

    transactions = pd.read_csv(
        TRANSACTIONS_FILE, dtype={"id": str, "category": str, "account": str}
    )
    transactions["account"] = transactions["account"].replace(account_id_swap)

    account_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
    adjacent_account_file = ACCOUNTS_DIRECTORY / f"{adjacent_account_id}.csv"
    temporary_file = ACCOUNTS_DIRECTORY / "temp.csv"
    account_file.replace(temporary_file)
    adjacent_account_file.replace(account_file)
    temporary_file.replace(adjacent_account_file)

    accounts.to_csv(ACCOUNTS_FILE, index=False)
    transactions.to_csv(TRANSACTIONS_FILE, index=False)
    return int(adjacent_account_id)


def add_transaction(amount, transaction_date, category, account):
    new_date = pd.to_datetime(transaction_date, format="%Y-%m-%d")
    category_id = str(category)
    category_types = {
        str(category_option["id"]): category_option["type"]
        for category_option in get_category_options()
    }
    if category_types[category_id] == "-":
        amount = -Decimal(str(amount))

    transactions = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={"id": str, "amount": str, "category": str, "account": str},
    )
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
    first_account_date = pd.to_datetime(
        account_transactions.iloc[0]["date"], format="%Y-%m-%d"
    )
    if new_date < first_account_date:
        raise ValueError("新录入日期不能早于该账户的第一条记录日期。")

    formatted_amount = _format_money(amount)
    new_transaction = pd.DataFrame(
        [
            {
                "id": "",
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
                "id": "",
                "amount": formatted_amount,
                "date": transaction_date,
                "category": category_id,
                "balance": "",
            }
        ],
        columns=ACCOUNT_TRANSACTION_COLUMNS,
    )

    transactions["_is_new"] = False
    new_transaction["_is_new"] = True
    transactions = pd.concat(
        [transactions, new_transaction], ignore_index=True
    )
    transactions["_sort_date"] = pd.to_datetime(
        transactions["date"], format="%Y-%m-%d"
    )
    transactions = transactions.sort_values(
        "_sort_date", kind="stable"
    ).reset_index(drop=True)
    transaction_id = int(transactions.index[transactions["_is_new"]][0]) + 1
    transactions["id"] = [
        str(index) for index in range(1, len(transactions) + 1)
    ]
    transactions = transactions.loc[:, TRANSACTION_COLUMNS]

    account_transactions["_is_new"] = False
    new_account_transaction["_is_new"] = True
    account_transactions = pd.concat(
        [account_transactions, new_account_transaction], ignore_index=True
    )
    account_transactions["_sort_date"] = pd.to_datetime(
        account_transactions["date"], format="%Y-%m-%d"
    )
    account_transactions = account_transactions.sort_values(
        "_sort_date", kind="stable"
    ).reset_index(drop=True)
    account_transactions["id"] = [
        str(index) for index in range(1, len(account_transactions) + 1)
    ]
    balance = Decimal(account_transactions.iloc[0]["balance"])
    for index in range(1, len(account_transactions)):
        balance += Decimal(account_transactions.iloc[index]["amount"])
        account_transactions.at[index, "balance"] = _format_money(balance)
    account_transactions = account_transactions.loc[
        :, ACCOUNT_TRANSACTION_COLUMNS
    ]

    transactions.to_csv(TRANSACTIONS_FILE, index=False)
    account_transactions.to_csv(account_file, index=False)

    return transaction_id


def delete_transaction(transaction_id):
    transactions = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={
            "id": str,
            "amount": str,
            "date": str,
            "category": str,
            "account": str,
        },
    )
    transaction = transactions.loc[transactions["id"] == str(transaction_id)].iloc[0]
    account_file = ACCOUNTS_DIRECTORY / f"{transaction['account']}.csv"
    account_transactions = pd.read_csv(
        account_file,
        dtype={
            "id": str,
            "amount": str,
            "date": str,
            "category": str,
            "balance": str,
        },
    )

    account_transaction_index = account_transactions.index[
        (account_transactions["amount"] == transaction["amount"])
        & (account_transactions["date"] == transaction["date"])
        & (account_transactions["category"] == transaction["category"])
    ][0]
    account_transactions = account_transactions.drop(
        account_transaction_index
    ).reset_index(drop=True)
    account_transactions["id"] = [
        str(index) for index in range(1, len(account_transactions) + 1)
    ]
    balance = Decimal(account_transactions.iloc[0]["balance"])
    for index in range(1, len(account_transactions)):
        balance += Decimal(account_transactions.iloc[index]["amount"])
        account_transactions.at[index, "balance"] = _format_money(balance)

    transactions = transactions.loc[
        transactions["id"] != str(transaction_id)
    ].reset_index(drop=True)
    transactions["id"] = [
        str(index) for index in range(1, len(transactions) + 1)
    ]
    transactions.to_csv(TRANSACTIONS_FILE, index=False)
    account_transactions.to_csv(account_file, index=False)
