from flask import Flask, abort, jsonify, render_template, request, url_for
import wealth

app = Flask(__name__)
wealth.initialize_wealth_data()


# Page routes.
@app.get("/")
def index():
    return render_template("index.html")


@app.get("/wealth")
def wealth_page():
    supported_statistics_currencies = (
        wealth.get_statistics_supported_currencies()
    )
    selected_currency = request.args.get(
        "currency", default=supported_statistics_currencies[0]
    )

    return render_template(
        "wealth.html",
        asset_totals=wealth.get_converted_asset_totals(selected_currency),
        supported_statistics_currencies=supported_statistics_currencies,
        selected_currency=selected_currency,
    )


@app.get("/wealth/accounts")
def wealth_accounts_page():
    page_number = request.args.get("page", default=1, type=int)
    page_data = wealth.get_accounts_page(page_number)
    return render_template(
        "wealth_accounts.html",
        **page_data,
        currencies=wealth.get_transaction_supported_currencies(),
    )


@app.get("/wealth/accounts/<int:account_id>")
def wealth_account_transactions_page(account_id):
    page_number = request.args.get("page", default=1, type=int)
    page_data = wealth.get_account_transactions_page(account_id, page_number)
    if page_data is None:
        abort(404)
    return render_template(
        "wealth_account_transactions.html",
        **page_data,
        categories=wealth.get_category_options(),
        accounts=wealth.get_transaction_account_options(),
        currencies=wealth.get_transaction_supported_currencies(),
    )


@app.get("/wealth/categories")
def wealth_categories_page():
    page_number = request.args.get("page", default=1, type=int)
    page_data = wealth.get_categories_page(page_number)
    return render_template(
        "wealth_categories.html",
        **page_data,
        category_types=wealth.get_category_type_options(),
    )


@app.get("/wealth/transactions")
def wealth_transactions_page():
    page_number = request.args.get("page", default=1, type=int)
    page_data = wealth.get_transactions_page(page_number)
    return render_template(
        "wealth_transactions.html",
        **page_data,
        categories=wealth.get_category_options(),
    )


# API routes.
@app.post("/api/wealth/accounts")
def api_add_wealth_account():
    request_data = request.get_json()
    account_id = wealth.add_account(
        account_name=request_data.get("account_name"),
        currency=request_data.get("currency"),
        institution=request_data.get("institution"),
        transaction_date=request_data.get("date"),
        opening_balance=request_data.get("balance"),
    )
    last_page = (account_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="账户录入成功。",
        redirect_url=url_for("wealth_accounts_page", page=last_page),
    )


@app.post("/api/wealth/accounts/update")
def api_update_wealth_account():
    request_data = request.get_json()
    account_id = wealth.update_account(
        account_id=request_data.get("account_id"),
        account_name=request_data.get("account_name"),
        currency=request_data.get("currency"),
        institution=request_data.get("institution"),
    )
    return jsonify(
        success=True,
        message="账户信息修改成功。",
        redirect_url=url_for(
            "wealth_account_transactions_page", account_id=account_id
        ),
    )


@app.post("/api/wealth/categories")
def api_add_wealth_category():
    request_data = request.get_json()
    category_id = wealth.add_category(
        name=request_data.get("name"),
        category_type=request_data.get("type"),
        include_in_statistics=request_data.get("include_in_statistics"),
    )
    last_page = (category_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="类别录入成功。",
        redirect_url=url_for("wealth_categories_page", page=last_page),
    )


@app.post("/api/wealth/categories/move")
def api_move_wealth_category():
    request_data = request.get_json()
    category_id = request_data.get("category_id")
    moved_category_id = wealth.move_category(category_id=category_id)
    page = (moved_category_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="类别排序已更新。",
        redirect_url=url_for("wealth_categories_page", page=page),
    )


@app.post("/api/wealth/accounts/move")
def api_move_wealth_account():
    request_data = request.get_json()
    account_id = request_data.get("account_id")
    moved_account_id = wealth.move_account(account_id=account_id)
    page = (moved_account_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="账户排序已更新。",
        redirect_url=url_for("wealth_accounts_page", page=page),
    )


@app.post("/api/wealth/transactions")
def api_add_wealth_transaction():
    request_data = request.get_json()
    try:
        wealth.add_transaction(
            amount=request_data.get("amount"),
            transaction_date=request_data.get("date"),
            category=request_data.get("category"),
            account_id=request_data.get("account"),
            related_amount=request_data.get("related_amount"),
            related_category=request_data.get("related_category"),
            related_account=request_data.get("related_account"),
        )
    except ValueError as validation_error:
        return jsonify(success=False, message=str(validation_error)), 400

    return jsonify(
        success=True,
        message="交易录入成功。",
        redirect_url=url_for("wealth_transactions_page"),
    )


@app.post("/api/wealth/transactions/delete")
def api_delete_wealth_transaction():
    request_data = request.get_json()
    transaction_id = request_data.get("transaction_id")
    wealth.delete_transaction(transaction_id)
    return jsonify(
        success=True,
        message="交易删除成功。",
        redirect_url=url_for(
            "wealth_transactions_page",
            page=request_data.get("page"),
        ),
    )


if __name__ == "__main__":
    app.run(debug=True)
