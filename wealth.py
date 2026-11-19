import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen
import pandas as pd


DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
ACCOUNTS_DIRECTORY = DATA_DIRECTORY / "accounts"
WEALTH_CONFIG_FILE = DATA_DIRECTORY / "config.json"
TRANSACTIONS_FILE = DATA_DIRECTORY / "transactions.csv"
ACCOUNTS_FILE = DATA_DIRECTORY / "accounts.csv"
CATEGORIES_FILE = DATA_DIRECTORY / "categories.csv"
EXCHANGE_RATES_CACHE_FILE = DATA_DIRECTORY / "latest_exchange_rates.json"

TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "account")
ACCOUNT_COLUMNS = ("id", "account_name", "currency", "institution")
ACCOUNT_TRANSACTION_COLUMNS = ("id", "amount", "date", "category", "balance")
CATEGORY_COLUMNS = ("id", "name", "type", "include_in_statistics")
CATEGORY_TYPES = ("-", "+")
CATEGORY_STATISTICS_EXCLUDED = "excluded"
CATEGORY_STATISTICS_NON_INVESTMENT = "non_investment"
CATEGORY_STATISTICS_INVESTMENT = "investment"
CATEGORY_STATISTICS_TYPES = (
    CATEGORY_STATISTICS_EXCLUDED,
    CATEGORY_STATISTICS_NON_INVESTMENT,
    CATEGORY_STATISTICS_INVESTMENT,
)
MONEY_PRECISION = Decimal("0.01")
EXCHANGE_RATE_TIMEOUT = 5
EXCHANGE_RATES_CACHE_MAX_AGE = timedelta(minutes=10)


def _get_config_values(config_key):
    with WEALTH_CONFIG_FILE.open(encoding="utf-8") as config_file:
        return json.load(config_file)[config_key]


TRANSACTION_SUPPORTED_CURRENCIES = _get_config_values("transaction_supported_currencies")
STATISTICS_SUPPORTED_CURRENCIES = _get_config_values("statistics_supported_currencies")
PAGE_SIZE = _get_config_values("page_size")

# Internal functions.


def _format_money(value):
    rounded_value = Decimal(str(value)).quantize(
        MONEY_PRECISION, rounding=ROUND_HALF_UP
    )
    return f"{rounded_value:.2f}"


def _next_id(data_frame):
    return max((int(record_id) for record_id in data_frame["id"]), default=0) + 1


def _get_latest_exchange_rates():
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            cached_rates = json.load(cache_file)
        fetched_at = datetime.fromisoformat(
            cached_rates["ts"].replace("Z", "+00:00")
        )
        cache_age = datetime.now(timezone.utc) - fetched_at.astimezone(timezone.utc)
        if timedelta(0) <= cache_age < EXCHANGE_RATES_CACHE_MAX_AGE:
            return

    url = "https://cdn.moneyconvert.net/api/latest.json"
    with urlopen(url, timeout=EXCHANGE_RATE_TIMEOUT) as response:
        latest_rates = json.load(response)
    EXCHANGE_RATES_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with EXCHANGE_RATES_CACHE_FILE.open("w", encoding="utf-8") as cache_file:
        json.dump(latest_rates, cache_file)


def _read_latest_exchange_rates():
    _get_latest_exchange_rates()
    with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
        latest_rates = json.load(cache_file)
    return latest_rates["base"], {
        currency: Decimal(str(rate))
        for currency, rate in latest_rates["rates"].items()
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
    return TRANSACTION_SUPPORTED_CURRENCIES


def get_statistics_supported_currencies():
    return STATISTICS_SUPPORTED_CURRENCIES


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
def get_accounts_page(page_number):
    account_table = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    total_pages = (len(account_table) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page_number, 1), max(total_pages, 1))
    start_index = (current_page - 1) * PAGE_SIZE
    account_records = account_table.iloc[
        start_index: start_index + PAGE_SIZE
    ].to_dict(
        orient="records"
    )
    for account_record in account_records:
        account_ledger = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account_record['id']}.csv",
            dtype={"id": str, "category": str},
        )
        account_record["balance"] = account_ledger.iloc[-1]["balance"]

    return {
        "accounts": account_records,
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_account_transactions_page(account_id, page_number):
    try:
        account_ledger = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account_id}.csv",
            dtype={"id": str, "category": str},
        ).fillna("")
    except FileNotFoundError:
        return None

    account_ledger = account_ledger.sort_values(
        "id", ascending=False, kind="stable", key=pd.to_numeric
    ).reset_index(drop=True)
    total_pages = (len(account_ledger) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page_number, 1), max(total_pages, 1))
    start_index = (current_page - 1) * PAGE_SIZE

    transactions = account_ledger.iloc[
        start_index: start_index + PAGE_SIZE
    ].to_dict(orient="records")

    return {
        "account_id": account_id,
        "transactions": transactions,
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_categories_page(page_number):
    category_table = pd.read_csv(CATEGORIES_FILE, dtype={"id": str})
    total_pages = (len(category_table) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page_number, 1), max(total_pages, 1))
    start_index = (current_page - 1) * PAGE_SIZE

    return {
        "categories": category_table.iloc[
            start_index: start_index + PAGE_SIZE
        ].to_dict(orient="records"),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def get_transactions_page(page_number):
    transaction_table = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={"id": str, "category": str, "account": str},
    ).sort_values(
        "id", ascending=False, kind="stable", key=pd.to_numeric
    ).reset_index(drop=True)
    total_pages = (len(transaction_table) + PAGE_SIZE - 1) // PAGE_SIZE
    current_page = min(max(page_number, 1), max(total_pages, 1))
    start_index = (current_page - 1) * PAGE_SIZE

    transaction_records = transaction_table.iloc[
        start_index: start_index + PAGE_SIZE
    ].to_dict(
        orient="records"
    )

    return {
        "transactions": transaction_records,
        "accounts": get_transaction_account_options(),
        "current_page": current_page,
        "total_pages": total_pages,
    }


def _get_asset_totals():
    account_table = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    currency_totals = {
        currency: {
            "total": Decimal("0.00"),
            "opening_balance": Decimal("0.00"),
            "monthly_income": Decimal("0.00"),
            "monthly_expense": Decimal("0.00"),
            "monthly_profit": Decimal("0.00"),
            "monthly_loss": Decimal("0.00"),
        }
        for currency in get_transaction_supported_currencies()
    }
    month_start_date = datetime.now().date().replace(day=1)
    category_records = pd.read_csv(
        CATEGORIES_FILE, dtype={"id": str}
    ).to_dict(orient="records")
    statistics_categories_by_id = {
        category_record["id"]: category_record
        for category_record in category_records
        if category_record["include_in_statistics"]
        in (
            CATEGORY_STATISTICS_NON_INVESTMENT,
            CATEGORY_STATISTICS_INVESTMENT,
        )
    }

    for account_record in account_table.to_dict(orient="records"):
        currency = account_record["currency"]
        account_ledger = pd.read_csv(
            ACCOUNTS_DIRECTORY / f"{account_record['id']}.csv",
            dtype={
                "id": str,
                "amount": str,
                "category": str,
                "balance": str,
            },
        )
        latest_balance = Decimal(str(account_ledger.iloc[-1]["balance"]))
        transaction_dates = pd.to_datetime(account_ledger["date"])
        before_month_start = transaction_dates < pd.Timestamp(month_start_date)
        if before_month_start.any():
            latest_pre_month_index = (
                transaction_dates[before_month_start].iloc[::-1].idxmax()
            )
            opening_balance = Decimal(
                str(account_ledger.loc[latest_pre_month_index, "balance"])
            )
        else:
            opening_balance = Decimal(
                str(account_ledger.iloc[0]["balance"])
            )
        currency_totals[currency]["total"] += latest_balance
        currency_totals[currency]["opening_balance"] += opening_balance
        monthly_transactions = account_ledger.loc[
            transaction_dates >= pd.Timestamp(month_start_date),
            ["amount", "category"],
        ]
        for monthly_transaction in monthly_transactions.to_dict(orient="records"):
            category_record = statistics_categories_by_id.get(
                monthly_transaction["category"]
            )
            if category_record is None:
                continue
            transaction_amount = abs(Decimal(str(monthly_transaction["amount"])))
            if category_record["type"] == "+":
                statistics_column = (
                    "monthly_income"
                    if category_record["include_in_statistics"]
                    == CATEGORY_STATISTICS_NON_INVESTMENT
                    else "monthly_profit"
                )
            elif category_record["type"] == "-":
                statistics_column = (
                    "monthly_expense"
                    if category_record["include_in_statistics"]
                    == CATEGORY_STATISTICS_NON_INVESTMENT
                    else "monthly_loss"
                )
            else:
                continue
            currency_totals[currency][statistics_column] += transaction_amount

    return [
        {
            "currency": currency,
            "total": totals_by_currency["total"],
            "opening_balance": totals_by_currency["opening_balance"],
            "monthly_income": totals_by_currency["monthly_income"],
            "monthly_expense": totals_by_currency["monthly_expense"],
            "monthly_profit": totals_by_currency["monthly_profit"],
            "monthly_loss": totals_by_currency["monthly_loss"],
        }
        for currency, totals_by_currency in currency_totals.items()
    ]


def get_converted_asset_totals(target_currency):
    asset_totals = _get_asset_totals()
    try:
        latest_rates = _read_latest_exchange_rates()
        converted_asset_totals = []
        for asset_total in asset_totals:
            source_currency = asset_total["currency"]
            total = asset_total["total"]
            exchange_rate = _get_exchange_rate(
                source_currency, target_currency, *latest_rates
            )
            converted_total = (total * exchange_rate).quantize(
                MONEY_PRECISION, rounding=ROUND_HALF_UP
            )
            converted_monthly_income = (
                asset_total["monthly_income"] * exchange_rate
            ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
            converted_monthly_expense = (
                asset_total["monthly_expense"] * exchange_rate
            ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
            converted_monthly_profit = (
                asset_total["monthly_profit"] * exchange_rate
            ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
            converted_monthly_loss = (
                asset_total["monthly_loss"] * exchange_rate
            ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
            converted_asset_totals.append(
                {
                    "currency": source_currency,
                    "total": total,
                    "monthly_income": asset_total["monthly_income"],
                    "monthly_expense": asset_total["monthly_expense"],
                    "monthly_profit": asset_total["monthly_profit"],
                    "monthly_loss": asset_total["monthly_loss"],
                    "converted_total": converted_total,
                    "converted_monthly_income": converted_monthly_income,
                    "converted_monthly_expense": converted_monthly_expense,
                    "converted_monthly_profit": converted_monthly_profit,
                    "converted_monthly_loss": converted_monthly_loss,
                    "rate": exchange_rate,
                }
            )
        return converted_asset_totals
    except Exception:
        return [
            {
                "currency": asset_total["currency"],
                "total": asset_total["total"],
                "monthly_income": asset_total["monthly_income"],
                "monthly_expense": asset_total["monthly_expense"],
                "monthly_profit": asset_total["monthly_profit"],
                "monthly_loss": asset_total["monthly_loss"],
                "converted_total": None,
                "converted_monthly_income": None,
                "converted_monthly_expense": None,
                "converted_monthly_profit": None,
                "converted_monthly_loss": None,
                "rate": None,
            }
            for asset_total in asset_totals
        ]


# Functions called by API routes.
def add_account(
    account_name, currency, institution, transaction_date, opening_balance
):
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
                "balance": _format_money(opening_balance),
            }
        ],
        columns=ACCOUNT_TRANSACTION_COLUMNS,
    )
    initial_transaction.to_csv(
        ACCOUNTS_DIRECTORY / f"{next_id}.csv", index=False
    )

    return next_id


def update_account(account_id, account_name, currency, institution):
    accounts = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    account_mask = accounts["id"] == str(account_id)
    accounts.loc[account_mask, ["account_name", "currency", "institution"]] = [
        account_name,
        currency,
        institution,
    ]
    accounts.to_csv(ACCOUNTS_FILE, index=False)
    return account_id


def add_category(name, category_type, statistics_type):
    categories = pd.read_csv(CATEGORIES_FILE, dtype={"id": str})
    next_id = _next_id(categories)
    new_category = pd.DataFrame(
        [
            {
                "id": str(next_id),
                "name": name,
                "type": category_type,
                "include_in_statistics": statistics_type,
            }
        ],
        columns=CATEGORY_COLUMNS,
    )
    pd.concat([categories, new_category], ignore_index=True).to_csv(
        CATEGORIES_FILE, index=False
    )
    return next_id


def move_category(category_id):
    category_table = pd.read_csv(CATEGORIES_FILE, dtype={"id": str})
    category_id = str(category_id)
    previous_category_id = str(int(category_id) - 1)
    category_id_mapping = {
        category_id: previous_category_id,
        previous_category_id: category_id,
    }
    category_table["id"] = category_table["id"].replace(category_id_mapping)
    category_table = category_table.sort_values(
        "id", key=lambda ids: ids.astype(int)
    )

    files_with_category_references = [TRANSACTIONS_FILE]
    account_ids = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})["id"]
    files_with_category_references.extend(
        ACCOUNTS_DIRECTORY / f"{account_id}.csv" for account_id in account_ids
    )
    for reference_file in files_with_category_references:
        reference_table = pd.read_csv(reference_file, dtype={"category": str})
        reference_table["category"] = reference_table["category"].replace(
            category_id_mapping
        )
        reference_table.to_csv(reference_file, index=False)

    category_table.to_csv(CATEGORIES_FILE, index=False)
    return int(previous_category_id)


def move_account(account_id):
    account_table = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
    account_id = str(account_id)
    previous_account_id = str(int(account_id) - 1)
    account_id_mapping = {
        account_id: previous_account_id,
        previous_account_id: account_id,
    }
    account_table["id"] = account_table["id"].replace(account_id_mapping)
    account_table = account_table.sort_values(
        "id", key=lambda ids: ids.astype(int)
    )

    transaction_table = pd.read_csv(
        TRANSACTIONS_FILE, dtype={"id": str, "category": str, "account": str}
    )
    transaction_table["account"] = transaction_table["account"].replace(
        account_id_mapping
    )

    account_ledger_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
    previous_account_ledger_file = (
        ACCOUNTS_DIRECTORY / f"{previous_account_id}.csv"
    )
    temporary_ledger_file = ACCOUNTS_DIRECTORY / "temp.csv"
    account_ledger_file.replace(temporary_ledger_file)
    previous_account_ledger_file.replace(account_ledger_file)
    temporary_ledger_file.replace(previous_account_ledger_file)

    account_table.to_csv(ACCOUNTS_FILE, index=False)
    transaction_table.to_csv(TRANSACTIONS_FILE, index=False)
    return int(previous_account_id)


def _add_transaction(amount, transaction_date, category, account_id):
    parsed_transaction_date = pd.to_datetime(
        transaction_date, format="%Y-%m-%d"
    )
    category_id = str(category)
    category_type_by_id = {
        str(category_record["id"]): category_record["type"]
        for category_record in get_category_options()
    }
    if category_type_by_id[category_id] == "-":
        amount = -Decimal(str(amount))

    transaction_table = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={"id": str, "amount": str, "category": str, "account": str},
    )
    account_id = str(account_id)
    account_ledger_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
    account_ledger = pd.read_csv(
        account_ledger_file,
        dtype={
            "id": str,
            "amount": str,
            "category": str,
            "balance": str,
        },
    )
    account_start_date = pd.to_datetime(
        account_ledger.iloc[0]["date"], format="%Y-%m-%d"
    )
    if parsed_transaction_date < account_start_date:
        raise ValueError("新录入日期不能早于该账户的第一条记录日期。")

    formatted_amount = _format_money(amount)
    new_transaction_record = pd.DataFrame(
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
    new_ledger_entry = pd.DataFrame(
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

    transaction_table["_is_new_transaction"] = False
    new_transaction_record["_is_new_transaction"] = True
    transaction_table = pd.concat(
        [transaction_table, new_transaction_record], ignore_index=True
    )
    transaction_table["_sort_date"] = pd.to_datetime(
        transaction_table["date"], format="%Y-%m-%d"
    )
    transaction_table = transaction_table.sort_values(
        "_sort_date", kind="stable"
    ).reset_index(drop=True)
    transaction_id = int(
        transaction_table.index[transaction_table["_is_new_transaction"]][0]
    ) + 1
    transaction_table["id"] = [
        str(transaction_index)
        for transaction_index in range(1, len(transaction_table) + 1)
    ]
    transaction_table = transaction_table.loc[:, TRANSACTION_COLUMNS]

    account_ledger["_is_new_transaction"] = False
    new_ledger_entry["_is_new_transaction"] = True
    account_ledger = pd.concat(
        [account_ledger, new_ledger_entry], ignore_index=True
    )
    account_ledger["_sort_date"] = pd.to_datetime(
        account_ledger["date"], format="%Y-%m-%d"
    )
    account_ledger = account_ledger.sort_values(
        "_sort_date", kind="stable"
    ).reset_index(drop=True)
    account_ledger["id"] = [
        str(transaction_index)
        for transaction_index in range(1, len(account_ledger) + 1)
    ]
    running_balance = Decimal(account_ledger.iloc[0]["balance"])
    for transaction_index in range(1, len(account_ledger)):
        running_balance += Decimal(
            account_ledger.iloc[transaction_index]["amount"]
        )
        account_ledger.at[transaction_index, "balance"] = _format_money(
            running_balance
        )
    account_ledger = account_ledger.loc[
        :, ACCOUNT_TRANSACTION_COLUMNS
    ]

    transaction_table.to_csv(TRANSACTIONS_FILE, index=False)
    account_ledger.to_csv(account_ledger_file, index=False)

    return transaction_id


def add_transaction(
    amount,
    transaction_date,
    category,
    account_id,
    related_amount=None,
    related_category=None,
    related_account=None,
):
    categories_by_id = {
        str(category_record["id"]): category_record
        for category_record in get_category_options()
    }
    category_record = categories_by_id[str(category)]

    if (
        category_record["include_in_statistics"]
        != CATEGORY_STATISTICS_EXCLUDED
    ):
        return _add_transaction(
            amount, transaction_date, category, account_id
        )

    related_category_record = categories_by_id[str(related_category)]
    if (
        related_category_record["include_in_statistics"]
        != CATEGORY_STATISTICS_EXCLUDED
    ):
        raise ValueError("关联类别必须是不计入。")

    transaction_id = _add_transaction(
        amount,
        transaction_date,
        category,
        account_id,
    )
    _add_transaction(
        related_amount,
        transaction_date,
        related_category,
        related_account,
    )
    return transaction_id


def delete_transaction(transaction_id):
    transaction_table = pd.read_csv(
        TRANSACTIONS_FILE,
        dtype={
            "id": str,
            "amount": str,
            "date": str,
            "category": str,
            "account": str,
        },
    )
    transaction_record = transaction_table.loc[
        transaction_table["id"] == str(transaction_id)
    ].iloc[0]
    account_ledger_file = (
        ACCOUNTS_DIRECTORY / f"{transaction_record['account']}.csv"
    )
    account_ledger = pd.read_csv(
        account_ledger_file,
        dtype={
            "id": str,
            "amount": str,
            "date": str,
            "category": str,
            "balance": str,
        },
    )

    ledger_entry_index = account_ledger.index[
        (account_ledger["amount"] == transaction_record["amount"])
        & (account_ledger["date"] == transaction_record["date"])
        & (account_ledger["category"] == transaction_record["category"])
    ][0]
    account_ledger = account_ledger.drop(
        ledger_entry_index
    ).reset_index(drop=True)
    account_ledger["id"] = [
        str(transaction_index)
        for transaction_index in range(1, len(account_ledger) + 1)
    ]
    running_balance = Decimal(account_ledger.iloc[0]["balance"])
    for transaction_index in range(1, len(account_ledger)):
        running_balance += Decimal(
            account_ledger.iloc[transaction_index]["amount"]
        )
        account_ledger.at[transaction_index, "balance"] = _format_money(
            running_balance
        )

    transaction_table = transaction_table.loc[
        transaction_table["id"] != str(transaction_id)
    ].reset_index(drop=True)
    transaction_table["id"] = [
        str(transaction_index)
        for transaction_index in range(1, len(transaction_table) + 1)
    ]
    transaction_table.to_csv(TRANSACTIONS_FILE, index=False)
    account_ledger.to_csv(account_ledger_file, index=False)
