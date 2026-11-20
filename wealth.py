import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.request import urlopen
import pandas as pd
from csvdb import create_csvdb, CSVDB

# Path
DATA_DIRECTORY = Path(__file__).resolve().parent / "data"
ACCOUNTS_DIRECTORY = DATA_DIRECTORY / "accounts"
ACCOUNTS_FILE = DATA_DIRECTORY / "accounts.csv"
CATEGORIES_FILE = DATA_DIRECTORY / "categories.csv"
CONFIG_FILE = DATA_DIRECTORY / "config.json"
EXCHANGE_RATES_CACHE_FILE = DATA_DIRECTORY / "latest_exchange_rates.json"

# CSV headers
ACCOUNT_COLUMNS = ("name-string", "currency-string", "institution-string")
CATEGORY_COLUMNS = ("name-string", "type-string", "statistics-string")
ACCOUNT_TRANSACTION_COLUMNS = ("amount-money", "datetime-datetime", "category-int", "balance-money")

# Options
CATEGORY_NEGATIVE = "-"
CATEGORY_POSITIVE = "+"
CATEGORY_TYPES = (
    CATEGORY_NEGATIVE,
    CATEGORY_POSITIVE
)
CATEGORY_STATISTICS_EXCLUDED = "excluded"
CATEGORY_STATISTICS_NON_INVESTMENT = "non_investment"
CATEGORY_STATISTICS_INVESTMENT = "investment"
CATEGORY_STATISTICS_TYPES = (
    CATEGORY_STATISTICS_EXCLUDED,
    CATEGORY_STATISTICS_NON_INVESTMENT,
    CATEGORY_STATISTICS_INVESTMENT,
)


# Read config

def _get_config_values(config_key):
    with CONFIG_FILE.open(encoding="utf-8") as config_file:
        return json.load(config_file)[config_key]


TRANSACTION_SUPPORTED_CURRENCIES = _get_config_values("transaction_supported_currencies")
STATISTICS_SUPPORTED_CURRENCIES = _get_config_values("statistics_supported_currencies")
PAGE_SIZE = _get_config_values("page_size")
EXCHANGE_RATES_CACHE_MAX_AGE = timedelta(minutes=_get_config_values("exchange_rates_cache_max_age_min"))
EXCHANGE_RATES_TIMEOUT = _get_config_values("exchange_rates_timeout_s")

# Get exchange rates


def _read_latest_exchange_rates():
    if EXCHANGE_RATES_CACHE_FILE.exists():
        with EXCHANGE_RATES_CACHE_FILE.open(encoding="utf-8") as cache_file:
            cached_rates = json.load(cache_file)
        fetched_at = datetime.fromisoformat(cached_rates["ts"])
        cache_age = datetime.now(timezone.utc) - fetched_at.astimezone(timezone.utc)
        if timedelta(0) <= cache_age < EXCHANGE_RATES_CACHE_MAX_AGE:
            return cached_rates["base"], {
                currency: Decimal(str(rate))
                for currency, rate in cached_rates["rates"].items()
            }

    url = "https://cdn.moneyconvert.net/api/latest.json"
    with urlopen(url, timeout=EXCHANGE_RATES_TIMEOUT) as response:
        latest_rates = json.load(response)
    EXCHANGE_RATES_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with EXCHANGE_RATES_CACHE_FILE.open("w", encoding="utf-8") as cache_file:
        json.dump(latest_rates, cache_file)
    return latest_rates["base"], {
        currency: Decimal(str(rate))
        for currency, rate in latest_rates["rates"].items()
    }


def _get_exchange_rate(source_currency, target_currency):
    base_currency, rates = _read_latest_exchange_rates()
    if source_currency == target_currency:
        return Decimal("1")

    source_rate = (
        Decimal("1") if source_currency == base_currency else rates[source_currency]
    )
    target_rate = (
        Decimal("1") if target_currency == base_currency else rates[target_currency]
    )
    return target_rate / source_rate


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
for account in ACCOUNTS_DB.read_multiple()["data"]:
    ACCOUNT_TRANSACTIONS_DBS[account["id"]] = CSVDB(ACCOUNTS_DIRECTORY / f"{account['id']}.csv")

# API

# Categories


def read_categories(page_number: int | None = None) -> dict:
    return CATEGORIES_DB.read_multiple(page_number, PAGE_SIZE)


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
        return category_id

    for account in ACCOUNTS_DB.read_multiple()["data"]:
        account_transactions_db = ACCOUNT_TRANSACTIONS_DBS[account["id"]]
        account_transactions = account_transactions_db.read_multiple(
            None, None,
            {
                "category": lambda v: v == category_id or v == category_id - 1
            })["data"]
        for record in account_transactions:
            record["category"] = category_id - 1 if record["category"] == category_id else category_id
            account_transactions_db.update(record["id"], record)

    return category_id - 1

# Accounts


def read_accounts(page_number: int = None) -> dict:
    accounts = ACCOUNTS_DB.read_multiple(page_number, PAGE_SIZE)
    for account in accounts["data"]:
        account_transactions = ACCOUNT_TRANSACTIONS_DBS[account["id"]]
        account["balance"] = account_transactions.read(len(account_transactions))["balance"]
    return accounts


def create_account(account_name: str,
                   account_currency: str,
                   account_institution: str,
                   opening_datetime: datetime,
                   opening_balance: Decimal) -> int:
    account_id = ACCOUNTS_DB.create({
        "name": account_name,
        "currency": account_currency,
        "institution": account_institution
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
                   account_institution: str) -> int | None:
    account = ACCOUNTS_DB.read(account_id)
    if account is None:
        return None
    account["name"] = account_name
    account["currency"] = account_currency
    account["institution"] = account_institution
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
                              page_number: int = None) -> dict | None:
    if not ACCOUNTS_DB.exists(account_id):
        return None
    account_transactions = ACCOUNT_TRANSACTIONS_DBS[account_id].read_multiple(page_number, PAGE_SIZE)
    account_transactions['account_id'] = account_id
    return account_transactions


def delete_account_transaction(account_id: int,
                               transaction_id: int) -> bool:
    if not ACCOUNTS_DB.exists(account_id):
        return False
    if transaction_id == 1 or not ACCOUNT_TRANSACTIONS_DBS[account_id].delete(transaction_id):
        return False
    account_transactions = ACCOUNT_TRANSACTIONS_DBS[account_id].read_multiple()["data"]
    balance = None
    for account_transaction in account_transactions:
        if account_transaction["amount"] is None:
            balance = account_transaction["balance"]
        else:
            balance += account_transaction["amount"]
            account_transaction["balance"] = balance
            ACCOUNT_TRANSACTIONS_DBS[account_id].update(account_transaction["id"], account_transaction)
    return True


def _validate_transaction(
        transaction_datetime: datetime,
        account_id: int | None,
        amount: Decimal | None,
        category_id: int | None) -> bool:
    if (account_id is None or amount is None or category_id is None):
        return False
    if not ACCOUNTS_DB.exists(account_id) or not CATEGORIES_DB.exists(category_id):
        return False
    if amount <= Decimal("0"):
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
    pass


def create_account_transaction(
        transaction_datetime: datetime,
        main_account_id: int,
        main_amount: Decimal,
        main_category_id: int,
        related_account_id: int | None = None,
        related_amount: Decimal | None = None,
        related_category_id: int | None = None) -> tuple[int | None, int | None]:
    main_transaction_id = None
    related_transaction_id = None

    if (_validate_transaction(transaction_datetime,
                              main_account_id,
                              main_amount,
                              main_category_id)):
        main_categories = CATEGORIES_DB.read(main_category_id)
        if (main_categories["statistics"] != CATEGORY_STATISTICS_EXCLUDED):
            main_transaction_id = _create_account_transaction(transaction_datetime,
                                                              main_account_id,
                                                              main_amount,
                                                              main_category_id)
        elif (_validate_transaction(transaction_datetime,
                                    related_account_id,
                                    related_amount,
                                    related_category_id)):
            related_categories = CATEGORIES_DB.read(related_category_id)
            if (related_categories["statistics"] == CATEGORY_STATISTICS_EXCLUDED):
                if (main_categories["type"] != related_categories["type"]
                        and main_account_id != related_account_id):
                    main_transaction_id = _create_account_transaction(transaction_datetime,
                                                                      main_account_id,
                                                                      main_amount,
                                                                      main_category_id)
                    related_transaction_id = _create_account_transaction(transaction_datetime,
                                                                         related_account_id,
                                                                         related_amount,
                                                                         related_category_id)

    return main_transaction_id, related_transaction_id


# def _add_transaction(amount, transaction_date, category, account_id):
#     parsed_transaction_date = pd.to_datetime(
#         transaction_date, format="%Y-%m-%d"
#     )
#     category_id = str(category)
#     category_type_by_id = {
#         str(category_record["id"]): category_record["type"]
#         for category_record in get_category_options()
#     }
#     if category_type_by_id[category_id] == "-":
#         amount = -Decimal(str(amount))

#     transaction_table = pd.read_csv(
#         TRANSACTIONS_FILE,
#         dtype={"id": str, "amount": str, "category": str, "account": str},
#     )
#     account_id = str(account_id)
#     account_ledger_file = ACCOUNTS_DIRECTORY / f"{account_id}.csv"
#     account_ledger = pd.read_csv(
#         account_ledger_file,
#         dtype={
#             "id": str,
#             "amount": str,
#             "category": str,
#             "balance": str,
#         },
#     )
#     account_start_date = pd.to_datetime(
#         account_ledger.iloc[0]["date"], format="%Y-%m-%d"
#     )
#     if parsed_transaction_date < account_start_date:
#         raise ValueError("新录入日期不能早于该账户的第一条记录日期。")

#     formatted_amount = _format_money(amount)
#     new_transaction_record = pd.DataFrame(
#         [
#             {
#                 "id": "",
#                 "amount": formatted_amount,
#                 "date": transaction_date,
#                 "category": category_id,
#                 "account": account_id,
#             }
#         ],
#         columns=TRANSACTION_COLUMNS,
#     )
#     new_ledger_entry = pd.DataFrame(
#         [
#             {
#                 "id": "",
#                 "amount": formatted_amount,
#                 "date": transaction_date,
#                 "category": category_id,
#                 "balance": "",
#             }
#         ],
#         columns=ACCOUNT_TRANSACTION_COLUMNS,
#     )

#     transaction_table["_is_new_transaction"] = False
#     new_transaction_record["_is_new_transaction"] = True
#     transaction_table = pd.concat(
#         [transaction_table, new_transaction_record], ignore_index=True
#     )
#     transaction_table["_sort_date"] = pd.to_datetime(
#         transaction_table["date"], format="%Y-%m-%d"
#     )
#     transaction_table = transaction_table.sort_values(
#         "_sort_date", kind="stable"
#     ).reset_index(drop=True)
#     transaction_id = int(
#         transaction_table.index[transaction_table["_is_new_transaction"]][0]
#     ) + 1
#     transaction_table["id"] = [
#         str(transaction_index)
#         for transaction_index in range(1, len(transaction_table) + 1)
#     ]
#     transaction_table = transaction_table.loc[:, TRANSACTION_COLUMNS]

#     account_ledger["_is_new_transaction"] = False
#     new_ledger_entry["_is_new_transaction"] = True
#     account_ledger = pd.concat(
#         [account_ledger, new_ledger_entry], ignore_index=True
#     )
#     account_ledger["_sort_date"] = pd.to_datetime(
#         account_ledger["date"], format="%Y-%m-%d"
#     )
#     account_ledger = account_ledger.sort_values(
#         "_sort_date", kind="stable"
#     ).reset_index(drop=True)
#     account_ledger["id"] = [
#         str(transaction_index)
#         for transaction_index in range(1, len(account_ledger) + 1)
#     ]
#     running_balance = Decimal(account_ledger.iloc[0]["balance"])
#     for transaction_index in range(1, len(account_ledger)):
#         running_balance += Decimal(
#             account_ledger.iloc[transaction_index]["amount"]
#         )
#         account_ledger.at[transaction_index, "balance"] = _format_money(
#             running_balance
#         )
#     account_ledger = account_ledger.loc[
#         :, ACCOUNT_TRANSACTION_COLUMNS
#     ]

#     transaction_table.to_csv(TRANSACTIONS_FILE, index=False)
#     account_ledger.to_csv(account_ledger_file, index=False)

#     return transaction_id


# def _get_asset_totals():
#     account_table = pd.read_csv(ACCOUNTS_FILE, dtype={"id": str})
#     currency_totals = {
#         currency: {
#             "total": Decimal("0.00"),
#             "opening_balance": Decimal("0.00"),
#             "monthly_income": Decimal("0.00"),
#             "monthly_expense": Decimal("0.00"),
#             "monthly_profit": Decimal("0.00"),
#             "monthly_loss": Decimal("0.00"),
#         }
#         for currency in get_transaction_supported_currencies()
#     }
#     month_start_date = datetime.now().date().replace(day=1)
#     category_records = pd.read_csv(
#         CATEGORIES_FILE, dtype={"id": str}
#     ).to_dict(orient="records")
#     statistics_categories_by_id = {
#         category_record["id"]: category_record
#         for category_record in category_records
#         if category_record["include_in_statistics"]
#         in (
#             CATEGORY_STATISTICS_NON_INVESTMENT,
#             CATEGORY_STATISTICS_INVESTMENT,
#         )
#     }

#     for account_record in account_table.to_dict(orient="records"):
#         currency = account_record["currency"]
#         account_ledger = pd.read_csv(
#             ACCOUNTS_DIRECTORY / f"{account_record['id']}.csv",
#             dtype={
#                 "id": str,
#                 "amount": str,
#                 "category": str,
#                 "balance": str,
#             },
#         )
#         latest_balance = Decimal(str(account_ledger.iloc[-1]["balance"]))
#         transaction_dates = pd.to_datetime(account_ledger["date"])
#         before_month_start = transaction_dates < pd.Timestamp(month_start_date)
#         if before_month_start.any():
#             latest_pre_month_index = (
#                 transaction_dates[before_month_start].iloc[::-1].idxmax()
#             )
#             opening_balance = Decimal(
#                 str(account_ledger.loc[latest_pre_month_index, "balance"])
#             )
#         else:
#             opening_balance = Decimal(
#                 str(account_ledger.iloc[0]["balance"])
#             )
#         currency_totals[currency]["total"] += latest_balance
#         currency_totals[currency]["opening_balance"] += opening_balance
#         monthly_transactions = account_ledger.loc[
#             transaction_dates >= pd.Timestamp(month_start_date),
#             ["amount", "category"],
#         ]
#         for monthly_transaction in monthly_transactions.to_dict(orient="records"):
#             category_record = statistics_categories_by_id.get(
#                 monthly_transaction["category"]
#             )
#             if category_record is None:
#                 continue
#             transaction_amount = abs(Decimal(str(monthly_transaction["amount"])))
#             if category_record["type"] == "+":
#                 statistics_column = (
#                     "monthly_income"
#                     if category_record["include_in_statistics"]
#                     == CATEGORY_STATISTICS_NON_INVESTMENT
#                     else "monthly_profit"
#                 )
#             elif category_record["type"] == "-":
#                 statistics_column = (
#                     "monthly_expense"
#                     if category_record["include_in_statistics"]
#                     == CATEGORY_STATISTICS_NON_INVESTMENT
#                     else "monthly_loss"
#                 )
#             else:
#                 continue
#             currency_totals[currency][statistics_column] += transaction_amount

#     return [
#         {
#             "currency": currency,
#             "total": totals_by_currency["total"],
#             "opening_balance": totals_by_currency["opening_balance"],
#             "monthly_income": totals_by_currency["monthly_income"],
#             "monthly_expense": totals_by_currency["monthly_expense"],
#             "monthly_profit": totals_by_currency["monthly_profit"],
#             "monthly_loss": totals_by_currency["monthly_loss"],
#         }
#         for currency, totals_by_currency in currency_totals.items()
#     ]


# def get_converted_asset_totals(target_currency):
#     asset_totals = _get_asset_totals()
#     try:
#         converted_asset_totals = []
#         for asset_total in asset_totals:
#             source_currency = asset_total["currency"]
#             total = asset_total["total"]
#             exchange_rate = _get_exchange_rate(
#                 source_currency, target_currency
#             )
#             converted_total = (total * exchange_rate).quantize(
#                 MONEY_PRECISION, rounding=ROUND_HALF_UP
#             )
#             converted_monthly_income = (
#                 asset_total["monthly_income"] * exchange_rate
#             ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
#             converted_monthly_expense = (
#                 asset_total["monthly_expense"] * exchange_rate
#             ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
#             converted_monthly_profit = (
#                 asset_total["monthly_profit"] * exchange_rate
#             ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
#             converted_monthly_loss = (
#                 asset_total["monthly_loss"] * exchange_rate
#             ).quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)
#             converted_asset_totals.append(
#                 {
#                     "currency": source_currency,
#                     "total": total,
#                     "monthly_income": asset_total["monthly_income"],
#                     "monthly_expense": asset_total["monthly_expense"],
#                     "monthly_profit": asset_total["monthly_profit"],
#                     "monthly_loss": asset_total["monthly_loss"],
#                     "converted_total": converted_total,
#                     "converted_monthly_income": converted_monthly_income,
#                     "converted_monthly_expense": converted_monthly_expense,
#                     "converted_monthly_profit": converted_monthly_profit,
#                     "converted_monthly_loss": converted_monthly_loss,
#                     "rate": exchange_rate,
#                 }
#             )
#         return converted_asset_totals
#     except Exception:
#         return [
#             {
#                 "currency": asset_total["currency"],
#                 "total": asset_total["total"],
#                 "monthly_income": asset_total["monthly_income"],
#                 "monthly_expense": asset_total["monthly_expense"],
#                 "monthly_profit": asset_total["monthly_profit"],
#                 "monthly_loss": asset_total["monthly_loss"],
#                 "converted_total": None,
#                 "converted_monthly_income": None,
#                 "converted_monthly_expense": None,
#                 "converted_monthly_profit": None,
#                 "converted_monthly_loss": None,
#                 "rate": None,
#             }
#             for asset_total in asset_totals
#         ]
