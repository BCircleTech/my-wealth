import wealth
import analytics
import fxrate
from zoneinfo import ZoneInfo, available_timezones
from datetime import datetime
from decimal import Decimal
from flask import Flask, jsonify, request, render_template
from flask.json.provider import DefaultJSONProvider


class CustomJSONProvider(DefaultJSONProvider):

    @staticmethod
    def default(value):
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, ZoneInfo):
            return str(value)
        return DefaultJSONProvider.default(value)


app = Flask(__name__)
app.json = CustomJSONProvider(app)


# Web


@app.get("/")
def index_page():
    return render_template("index.html")


@app.get("/categories")
def categories_page():
    return render_template("categories.html")


@app.get("/accounts")
def accounts_page():
    return render_template("accounts.html")


@app.get("/accounts/details")
def accounts_details():
    return render_template("accounts_details.html")


@app.get("/transactions")
def transactions_page():
    return render_template("transactions.html")


# Options


@app.get("/api/options/category_types")
def api_options_category_types():
    return jsonify(
        success=True,
        data=wealth.CATEGORY_TYPES,
    )


@app.get("/api/options/category_statistics")
def api_options_category_statistics():
    return jsonify(
        success=True,
        data=wealth.CATEGORY_STATISTICS,
    )


@app.get("/api/options/account_supported_currencies")
def api_options_account_supported_currencies():
    return jsonify(
        success=True,
        data=wealth.ACCOUNT_SUPPORTED_CURRENCIES,
    )


@app.get("/api/options/statistics_supported_currencies")
def api_options_statistics_supported_currencies():
    return jsonify(
        success=True,
        data=wealth.STATISTICS_SUPPORTED_CURRENCIES,
    )


@app.get("/api/options/iana_timezones")
def api_options_iana_timezones():
    return jsonify(
        success=True,
        data=sorted(available_timezones()),
    )


@app.get("/api/options/fxrate")
def api_options_fxrate():
    source_currency = request.args.get("source_currency")
    target_currency = request.args.get("target_currency")
    return jsonify(
        success=True,
        data=fxrate.get_fxrate(source_currency, target_currency)
    )


# API routes.


# Categories


@app.post("/api/categories/read")
def api_categories_read():
    request_data = request.get_json() if request.content_length else None
    categories = wealth.read_categories(
        page_num=request_data.get("page_num", 1) if request_data is not None else None
    )
    return jsonify(
        success=True,
        data=categories,
    )


@app.post("/api/categories/create")
def api_categories_create():
    request_data = request.get_json()
    category_id = wealth.create_category(
        category_name=request_data.get("category_name"),
        category_type=request_data.get("category_type"),
        category_statistics=request_data.get("category_statistics"),
    )
    return jsonify(
        success=True,
        data=category_id,
    )


@app.post("/api/categories/update")
def api_categories_update():
    request_data = request.get_json()
    category_id = wealth.update_category(
        category_id=request_data.get("category_id"),
        category_name=request_data.get("category_name"),
        category_statistics=request_data.get("category_statistics"),
    )
    if category_id is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=category_id,
    )


@app.post("/api/categories/moveup")
def api_categories_moveup():
    request_data = request.get_json()
    category_id = wealth.move_up_category(
        category_id=request_data.get("category_id")
    )
    if category_id is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=category_id,
    )


# Accounts


@app.post("/api/accounts/read")
def api_accounts_read():
    request_data = request.get_json() if request.content_length else None
    accounts = wealth.read_accounts(
        page_num=request_data.get("page_num", 1) if request_data is not None else None
    )
    return jsonify(
        success=True,
        data=accounts,
    )


@app.post("/api/accounts/details/read")
def api_accounts_details_read():
    request_data = request.get_json()
    account_details = wealth.read_account_details(
        account_id=request_data.get("account_id")
    )
    if account_details is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=account_details,
    )


@app.post("/api/accounts/create")
def api_accounts_create():
    request_data = request.get_json()
    account_id = wealth.create_account(
        account_name=request_data.get("account_name"),
        account_currency=request_data.get("account_currency"),
        account_institution=request_data.get("account_institution"),
        account_timezone=ZoneInfo(
            request_data.get("account_timezone")
        ),
        opening_datetime=datetime.fromisoformat(
            request_data.get("opening_datetime")
        ),
        opening_datetime_fold=request_data.get("opening_datetime_fold"),
        opening_balance=Decimal(
            request_data.get("opening_balance")
        ),
    )
    if account_id is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=account_id,
    )


@app.post("/api/accounts/update")
def api_accounts_update():
    request_data = request.get_json()
    account_id = wealth.update_account(
        account_id=request_data.get("account_id"),
        account_name=request_data.get("account_name"),
        account_currency=request_data.get("account_currency"),
        account_institution=request_data.get("account_institution"),
        account_timezone=ZoneInfo(
            request_data.get("account_timezone")
        ),
    )
    if account_id is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=account_id,
    )


@app.post("/api/accounts/moveup")
def api_accounts_moveup():
    request_data = request.get_json()
    account_id = wealth.move_up_account(
        account_id=request_data.get("account_id")
    )
    if account_id is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=account_id,
    )


# Account transactions


@app.post("/api/accounts/transactions/read")
def api_accounts_transactions_read():
    request_data = request.get_json()
    account_transactions = wealth.read_account_transactions(
        account_id=request_data.get("account_id"),
        page_num=request_data.get("page_num", 1),
    )
    if account_transactions is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=account_transactions,
    )


@app.post("/api/accounts/transactions/delete")
def api_accounts_transactions_delete():
    request_data = request.get_json()
    deleted_transaction = wealth.delete_account_transaction(
        account_id=request_data.get("account_id"),
        transaction_id=request_data.get("transaction_id"),
    )
    if deleted_transaction is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=deleted_transaction,
    )


@app.post("/api/accounts/transactions/create")
def api_accounts_transactions_create():
    request_data = request.get_json()

    transaction = (
        wealth.create_account_transaction(
            transaction_datetime=datetime.fromisoformat(
                request_data.get("transaction_datetime")
            ),
            transaction_datetime_fold=request_data.get("transaction_datetime_fold"),
            main_account_id=request_data.get("main_account_id"),
            main_amount=Decimal(
                request_data.get("main_amount")
            ),
            main_category_id=request_data.get("main_category_id"),
            related_account_id=request_data.get("related_account_id"),
            related_amount=(Decimal(
                request_data.get("related_amount")
            ) if request_data.get("related_amount") is not None else None),
            related_category_id=request_data.get("related_category_id"),
        )
    )

    if transaction["main_transaction"]["transaction_id"] is None and transaction["related_transaction"]["transaction_id"] is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=transaction,
    )


@app.post("/api/accounts/transactions/read_all")
def api_accounts_transactions_read_all():
    request_data = request.get_json()
    account_transactions = wealth.read_all_account_transactions(
        page_num=request_data.get("page_num", 1)
    )
    return jsonify(
        success=True,
        data=account_transactions,
    )


# Analytics

@app.post("/api/analytics/currency_statistics_and_type_with_period")
def api_analytics_currency_statistics_and_type_with_period():
    request_data = request.get_json()
    result = analytics.currency_statistics_and_type_with_period(
        start_datetime=datetime.fromisoformat(
            request_data.get("start_datetime")
        ),
        end_datetime=datetime.fromisoformat(
            request_data.get("end_datetime")
        )
    )
    if result is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=result,
    )


@app.post("/api/analytics/total_assets_statistics_and_type_with_period")
def api_analytics_total_assets_statistics_and_type_with_period():
    request_data = request.get_json()
    result = analytics.total_assets_statistics_and_type_with_period(
        currency=request_data.get("currency"),
        start_datetime=datetime.fromisoformat(
            request_data.get("start_datetime")
        ),
        end_datetime=datetime.fromisoformat(
            request_data.get("end_datetime")
        )
    )
    if result is None:
        return jsonify(
            success=False,
        ), 400

    return jsonify(
        success=True,
        data=result,
    )


if __name__ == "__main__":
    app.run(debug=True)
