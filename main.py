from pathlib import Path
from flask import Flask, jsonify, render_template, request, send_file, url_for
import wealth

app = Flask(__name__)
wealth.initialize()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/wealth")
def wealth_page():
    return render_template("wealth.html")


@app.get("/wealth/transactions")
def wealth_transactions_page():
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_transactions(page)
    return render_template("wealth_transactions.html", **page_data)


@app.get("/wealth/accounts")
def wealth_accounts_page():
    page = request.args.get("page", default=1, type=int)
    page_data = wealth.get_accounts(page)
    return render_template("wealth_accounts.html", **page_data)


@app.get("/wealth/transactions/new")
def wealth_transaction_new_page():
    return render_template(
        "wealth_transaction_new.html",
        categories=wealth.get_categories(),
        accounts=wealth.get_transaction_accounts(),
    )


@app.get("/wealth/accounts/new")
def wealth_account_new_page():
    return render_template(
        "wealth_account_new.html",
        currencies=wealth.get_currencies(),
    )


@app.post("/api/wealth/transactions")
def api_add_wealth_transaction():
    transaction_id = wealth.add_transaction(
        amount=request.form.get("amount"),
        transaction_date=request.form.get("date"),
        category=request.form.get("category"),
        account=request.form.get("account"),
    )
    last_page = (transaction_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="交易录入成功。",
        redirect_url=url_for("wealth_transactions_page", page=last_page),
    )


@app.post("/api/wealth/accounts")
def api_add_wealth_account():
    account_id = wealth.add_wealth_account(
        account_name=request.form.get("account_name"),
        currency=request.form.get("currency"),
        institution=request.form.get("institution"),
        transaction_date=request.form.get("date"),
        balance=request.form.get("balance"),
    )
    last_page = (account_id - 1) // wealth.PAGE_SIZE + 1
    return jsonify(
        success=True,
        message="账户录入成功。",
        redirect_url=url_for("wealth_accounts_page", page=last_page),
    )


@app.get("/favicon.ico")
def favicon():
    return send_file(
        Path(app.root_path) / "data" / "favicon.png",
        mimetype="image/png",
    )


if __name__ == "__main__":
    app.run(debug=True)
