import wealth
import exchange_rates
import time_services
from json_config import config_json
import calendar
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP


def aggregate_statistics_by_account_currency_and_year(
    year: int,
) -> dict[str, dict] | None:
    current_datetime = time_services.get_current_utc()
    account_currencies = config_json.get("account_currencies")
    result = {
        currency: {
            **{f"{month}-month": None for month in range(1, 13)},
            "balance": Decimal("0.0000"),
        }
        for currency in account_currencies
    }

    for month in range(1, 13):
        if (year, month) > (current_datetime.year, current_datetime.month):
            continue

        start_datetime = datetime(year, month, 1, tzinfo=timezone.utc)
        end_datetime = datetime(
            year,
            month,
            calendar.monthrange(year, month)[1],
            23,
            59,
            59,
            999999,
            tzinfo=timezone.utc,
        )
        monthly_statistics = aggregate_statistics_by_account_currency_and_period(
            start_datetime,
            end_datetime,
        )
        if monthly_statistics is None:
            return None

        for currency in account_currencies:
            monthly_balance = monthly_statistics[currency]["balance"]
            result[currency][f"{month}-month"] = monthly_balance
            result[currency]["balance"] += monthly_balance

    return result


def aggregate_statistics_by_account_currency_and_period(
    start_datetime: datetime,
    end_datetime: datetime,
) -> dict[str, dict] | None:

    if (
        start_datetime.tzinfo is None or start_datetime.utcoffset() is None or
        end_datetime.tzinfo is None or end_datetime.utcoffset() is None
    ):
        return None
    if start_datetime > end_datetime:
        return None

    statistics_groups = config_json.get("statistics_groups")

    # 读取基础数据
    categories = wealth.categories_read()["data"]
    account_details = wealth.accounts_read()["data"]

    # category_id -> (statistics_group, amount_sign)
    category_attributes_by_id = {
        category["id"]: (
            category["statistics_group"],
            category["amount_sign"],
        )
        for category in categories
    }

    # 初始化返回数据
    result = {
        currency: {
            "start_balance": Decimal("0"),
            "end_balance": Decimal("0"),
            "balance": Decimal("0"),
            **{
                statistics_group: {
                    amount_sign: Decimal("0")
                    for amount_sign in wealth.AMOUNT_SIGNS
                }
                for statistics_group in statistics_groups
            },
        }
        for currency in config_json.get("account_currencies")
    }

    # 遍历所有账户
    for account_detail in account_details:
        account_id = account_detail["id"]
        currency = account_detail["currency_code"]

        transactions = wealth.accounts_transactions_read(account_id, reverse=False)["data"]

        # 开户记录: 第一条记录
        account_opening_balance = transactions[0]["balance_after_transaction"]

        # 初始化账户的期初、期末余额
        period_start_balance = account_opening_balance
        period_end_balance = account_opening_balance

        # 遍历账户交易记录(按时间升序排列)
        for transaction in transactions:
            transaction_datetime = transaction["transaction_datetime"]

            # 开始余额:
            # 严格小于开始时间的最后一条记录
            if transaction_datetime < start_datetime:
                period_start_balance = transaction["balance_after_transaction"]

            # 结束余额:
            # 小于或等于结束时间的最后一条记录
            if transaction_datetime <= end_datetime:
                period_end_balance = transaction["balance_after_transaction"]

            # 分类金额统计: 闭区间
            if start_datetime <= transaction_datetime <= end_datetime:
                transaction_amount = transaction["transaction_amount"]

                # 开户记录不参与交易金额统计
                if transaction_amount is None:
                    continue

                statistics_group, amount_sign = category_attributes_by_id[
                    transaction["category_id"]
                ]

                result[currency][statistics_group][amount_sign] += transaction_amount
                if not statistics_groups[statistics_group]["requires_related_transaction"]:
                    result[currency]["balance"] += transaction_amount

        # 累加账户余额
        result[currency]["start_balance"] += period_start_balance
        result[currency]["end_balance"] += period_end_balance

    for value in result.values():
        value["start_balance"] = value["start_balance"].quantize(
            Decimal("0.0001"),
            rounding=ROUND_HALF_UP
        )
        value["end_balance"] = value["end_balance"].quantize(
            Decimal("0.0001"),
            rounding=ROUND_HALF_UP
        )
        for statistics_group in statistics_groups:
            for amount_sign in wealth.AMOUNT_SIGNS:
                value[statistics_group][amount_sign] = (
                    value[statistics_group][amount_sign].quantize(
                        Decimal("0.0001"),
                        rounding=ROUND_HALF_UP
                    )
                )
        value["balance"] = value["balance"].quantize(
            Decimal("0.0001"),
            rounding=ROUND_HALF_UP
        )

    return result


def aggregate_total_assets_statistics_in_reporting_currency_and_period(
    reporting_currency: str,
    start_datetime: datetime,
    end_datetime: datetime,
) -> dict[str, dict] | None:
    statistics_groups = config_json.get("statistics_groups")

    if reporting_currency not in config_json.get("reporting_currencies"):
        return None

    currency_statistics = aggregate_statistics_by_account_currency_and_period(start_datetime, end_datetime)

    if currency_statistics is None:
        return None

    # 初始化返回数据
    result = {
        "start_balance": Decimal("0"),
        "end_balance": Decimal("0"),
        "balance": Decimal("0"),
        **{
            statistics_group: {
                amount_sign: Decimal("0")
                for amount_sign in wealth.AMOUNT_SIGNS
            }
            for statistics_group in statistics_groups
        },
    }

    for source_currency, currency_totals in currency_statistics.items():
        conversion_rate = exchange_rates.get_exchange_rate(source_currency, reporting_currency)
        for statistics_group in statistics_groups:
            for amount_sign in wealth.AMOUNT_SIGNS:
                result[statistics_group][amount_sign] += currency_totals[statistics_group][amount_sign] * conversion_rate

        # 累加账户余额
        result["start_balance"] += currency_totals["start_balance"] * conversion_rate
        result["end_balance"] += currency_totals["end_balance"] * conversion_rate
        result["balance"] += currency_totals["balance"] * conversion_rate

    result["start_balance"] = result["start_balance"].quantize(
        Decimal("0.0001"),
        rounding=ROUND_HALF_UP
    )
    result["end_balance"] = result["end_balance"].quantize(
        Decimal('0.0001'),
        rounding=ROUND_HALF_UP
    )
    result["balance"] = result["balance"].quantize(
        Decimal("0.0001"),
        rounding=ROUND_HALF_UP
    )
    for statistics_group in statistics_groups:
        for amount_sign in wealth.AMOUNT_SIGNS:
            result[statistics_group][amount_sign] = (
                result[statistics_group][amount_sign].quantize(
                    Decimal('0.0001'),
                    rounding=ROUND_HALF_UP
                )
            )

    return result
