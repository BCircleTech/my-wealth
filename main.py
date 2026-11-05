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
    statistics_currencies = wealth.get_statistics_supported_currencies()
    selected_currency = request.args.get(
        "currency", default=statistics_currencies[0]
    )

    return render_template(
        "wealth.html",
        asset_totals=wealth.get_converted_asset_totals(selected_currency),
        statistics_currencies=statistics_currencies,
        selected_currency=selected_currency,
    )


@app.get("/wealth/accounts")
def wealth_accounts_page():
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_accounts_page(page)
    return render_template(
        "wealth_accounts.html",
        **page_data,
        currencies=wealth.get_transaction_supported_currencies(),
    )


@app.get("/wealth/accounts/<int:account_id>")
def wealth_account_transactions_page(account_id):
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_account_transactions_page(account_id, page)
    if page_data is None:
        abort(404)
    return render_template(
        "wealth_account_transactions.html",
        **page_data,
        categories=wealth.get_category_options(),
    )


@app.get("/wealth/categories")
def wealth_categories_page():
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_categories_page(page)
    return render_template(
        "wealth_categories.html",
        **page_data,
        category_types=wealth.get_category_type_options(),
    )


@app.get("/wealth/transactions")
def wealth_transactions_page():
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_transactions_page(page)
    return render_template(
        "wealth_transactions.html",
        **page_data,
        categories=wealth.get_category_options(),
    )


# API routes.
@app.post("/api/wealth/accounts")
def api_add_wealth_account():
    data = request.get_json()
    account_id = wealth.add_account(
        account_name=data.get("account_name"),
        currency=data.get("currency"),
        institution=data.get("institution"),
        transaction_date=data.get("date"),
        balance=data.get("balance"),
    )
    last_page = (account_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="账户录入成功。",
        redirect_url=url_for("wealth_accounts_page", page=last_page),
    )


@app.post("/api/wealth/categories")
def api_add_wealth_category():
    data = request.get_json()
    category_id = wealth.add_category(
        name=data.get("name"),
        category_type=data.get("type"),
        include_in_statistics=data.get("include_in_statistics"),
    )
    last_page = (category_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="类别录入成功。",
        redirect_url=url_for("wealth_categories_page", page=last_page),
    )


@app.post("/api/wealth/categories/move")
def api_move_wealth_category():
    data = request.get_json()
    category_id = data.get("category_id")
    moved_category_id = wealth.move_category(category_id=category_id)
    page = (moved_category_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="类别排序已更新。",
        redirect_url=url_for("wealth_categories_page", page=page),
    )


@app.post("/api/wealth/accounts/move")
def api_move_wealth_account():
    data = request.get_json()
    account_id = data.get("account_id")
    moved_account_id = wealth.move_account(account_id=account_id)
    page = (moved_account_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="账户排序已更新。",
        redirect_url=url_for("wealth_accounts_page", page=page),
    )


@app.post("/api/wealth/transactions")
def api_add_wealth_transaction():
    data = request.get_json()
    try:
        transaction_id = wealth.add_transaction(
            amount=data.get("amount"),
            transaction_date=data.get("date"),
            category=data.get("category"),
            account=data.get("account"),
        )
    except ValueError as error:
        return jsonify(success=False, message=str(error)), 400

    last_page = (transaction_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="交易录入成功。",
        redirect_url=url_for("wealth_transactions_page", page=last_page),
    )


@app.post("/api/wealth/transactions/delete")
def api_delete_wealth_transaction():
    data = request.get_json()
    transaction_id = data.get("transaction_id")
    wealth.delete_transaction(transaction_id)
    return jsonify(
        success=True,
        message="交易删除成功。",
        redirect_url=url_for(
            "wealth_transactions_page",
            page=data.get("page"),
        ),
    )


if __name__ == "__main__":
    app.run(debug=True)
