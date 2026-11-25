import wealth
import fxrate
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP


def currency_statistics_and_type_with_period(
    start_datetime: datetime,
    end_datetime: datetime,
) -> dict[str, dict] | None:

    if start_datetime > end_datetime:
        return None

    # 读取基础数据
    categories = wealth.read_categories()["data"]
    accounts = wealth.read_accounts()["data"]

    # category_id -> (statistics, type)
    category_map = {
        category["id"]: (
            category["statistics"],
            category["type"],
        )
        for category in categories
    }

    # 初始化返回数据
    result = {
        currency: {
            "start_balance": Decimal("0"),
            "end_balance": Decimal("0"),
            **{
                category_statistics: {
                    category_type: Decimal("0")
                    for category_type in wealth.CATEGORY_TYPES
                }
                for category_statistics in wealth.CATEGORY_STATISTICS
            },
        }
        for currency in wealth.ACCOUNT_SUPPORTED_CURRENCIES
    }

    # 遍历所有账户
    for account in accounts:
        account_id = account["id"]
        currency = account["currency"]

        records = wealth.read_account_transactions(account_id)["data"]

        # 开户记录：第一条记录
        opening_balance = records[0]["balance"]

        # 初始化账户的期初、期末余额
        start_balance = opening_balance
        end_balance = opening_balance

        # 遍历账户交易记录（已经按时间升序排列）
        for record in records:
            record_datetime = record["datetime"]

            # 开始余额：
            # 严格小于开始时间的最后一条记录
            if record_datetime < start_datetime:
                start_balance = record["balance"]

            # 结束余额：
            # 小于或等于结束时间的最后一条记录
            if record_datetime <= end_datetime:
                end_balance = record["balance"]

            # 分类金额统计：闭区间
            if start_datetime <= record_datetime <= end_datetime:
                amount = record["amount"]

                # 开户记录不参与交易金额统计
                if amount is None:
                    continue

                category_statistics, category_type = category_map[
                    record["category"]
                ]

                result[currency][category_statistics][category_type] += amount

        # 累加账户余额
        result[currency]["start_balance"] += start_balance
        result[currency]["end_balance"] += end_balance

    for value in result.values():
        value["start_balance"] = value["start_balance"].quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
        value["end_balance"] = value["end_balance"].quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )
        for category_statistics in wealth.CATEGORY_STATISTICS:
            for category_type in wealth.CATEGORY_TYPES:
                value[category_statistics][category_type] = (
                    value[category_statistics][category_type].quantize(
                        Decimal("0.01"),
                        rounding=ROUND_HALF_UP
                    )
                )

    return result


def total_assets_statistics_and_type_with_period(
    currency: str,
    start_datetime: datetime,
    end_datetime: datetime,
) -> dict[str, dict] | None:
    accounts = currency_statistics_and_type_with_period(start_datetime, end_datetime)

    if accounts is None:
        return None

    # 初始化返回数据
    result = {
        "start_balance": Decimal("0"),
        "end_balance": Decimal("0"),
        **{
            category_statistics: {
                category_type: Decimal("0")
                for category_type in wealth.CATEGORY_TYPES
            }
            for category_statistics in wealth.CATEGORY_STATISTICS
        },
    }

    for key, value in accounts.items():
        rate = fxrate.get_fxrate(key, currency)
        for category_statistics in wealth.CATEGORY_STATISTICS:
            for category_type in wealth.CATEGORY_TYPES:
                result[category_statistics][category_type] += value[category_statistics][category_type] * rate

        # 累加账户余额
        result["start_balance"] += value["start_balance"] * rate
        result["end_balance"] += value["end_balance"] * rate

    result["start_balance"] = result["start_balance"].quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )
    result["end_balance"] = result["end_balance"].quantize(
        Decimal('0.01'),
        rounding=ROUND_HALF_UP
    )
    for category_statistics in wealth.CATEGORY_STATISTICS:
        for category_type in wealth.CATEGORY_TYPES:
            result[category_statistics][category_type] = (
                result[category_statistics][category_type].quantize(
                    Decimal('0.01'),
                    rounding=ROUND_HALF_UP
                )
            )

    return result
