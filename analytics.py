import wealth
from datetime import datetime
from decimal import Decimal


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

    return result
