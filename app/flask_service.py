import wealth
import analytics
import exchange_rates
import time_services
import ai_agent
from json_config import (
    config_json,
    ai_agent_json,
    APP_VERSION,
    GITHUB_REPO_URL,
    GITHUB_RELEASE_URL,
    GITHUB_LICENSE_URL,
    GITHUB_ISSUES_URL,
)
from zoneinfo import ZoneInfo
from datetime import datetime
from decimal import Decimal
from flask import Flask, jsonify, request, render_template, Response
from flask.json.provider import DefaultJSONProvider
from threading import Lock
import json
from queue import Empty


class CustomJSONProvider(DefaultJSONProvider):

    sort_keys = False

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
_api_request_lock = Lock()


def _requires_api_request_lock():
    return (
        request.path.startswith("/api/")
        and request.path != "/api/ai-agent/conversations/event"
    )


@app.before_request
def lock_api_request():
    if _requires_api_request_lock():
        _api_request_lock.acquire()


@app.teardown_request
def unlock_api_request(error=None):
    if _requires_api_request_lock():
        _api_request_lock.release()


# Web


@app.get("/")
def index_page():
    return render_template("index.html")


@app.get("/categories")
def categories_page():
    return render_template("categories.html")


@app.get("/categories/details")
def categories_details_page():
    return render_template("categories_details.html")


@app.get("/accounts")
def accounts_page():
    return render_template("accounts.html")


@app.get("/accounts/details")
def accounts_details_page():
    return render_template("accounts_details.html")


@app.get("/transactions")
def transactions_page():
    return render_template("transactions.html")


@app.get("/ai-agent")
def ai_agent_page():
    return render_template("ai_agent.html")


@app.get("/settings")
def settings_page():
    return render_template("settings.html")


# Options


@app.get("/api/version")
def api_version():
    return jsonify(
        success=True,
        data={"app-version": APP_VERSION,
              "github-repo-url": GITHUB_REPO_URL,
              "github-release-url": GITHUB_RELEASE_URL,
              "github-license-url": GITHUB_LICENSE_URL,
              "github-issues-url": GITHUB_ISSUES_URL,
              },
    )


@app.get("/api/options/page-size")
def api_options_page_size():
    return jsonify(
        success=True,
        data=config_json.get("page_size"),
    )


@app.get("/api/options/amount-signs")
def api_options_amount_signs():
    return jsonify(
        success=True,
        data=wealth.amount_signs(),
    )


@app.get("/api/options/amount-sign-labels")
def api_options_amount_sign_labels():
    return jsonify(
        success=True,
        data=config_json.get("amount_sign_labels"),
    )


@app.get("/api/options/statistics-groups")
def api_options_statistics_groups():
    return jsonify(
        success=True,
        data=config_json.get("statistics_groups"),
    )


@app.get("/api/options/account-currencies")
def api_options_account_currencies():
    return jsonify(
        success=True,
        data=config_json.get("account_currencies"),
    )


@app.get("/api/options/reporting-currencies")
def api_options_reporting_currencies():
    return jsonify(
        success=True,
        data=config_json.get("reporting_currencies"),
    )


@app.get("/api/options/time-zones")
def api_options_time_zones():
    return jsonify(
        success=True,
        data=time_services.get_time_zones(),
    )


@app.get("/api/options/exchange-rate")
def api_options_exchange_rate():
    source_currency = request.args.get("source_currency")
    target_currency = request.args.get("target_currency")
    return jsonify(
        success=True,
        data=exchange_rates.get_exchange_rate(source_currency, target_currency)
    )


@app.get("/api/options/ai-roles")
def api_options_ai_roles():
    return jsonify(
        success=True,
        data=ai_agent_json.get("roles"),
    )


@app.get("/api/settings/ai-agent/api-key")
def api_settings_ai_agent_api_key_read():
    return jsonify(
        success=True,
        data=ai_agent_json.get("litellm/api_key"),
    )


@app.get("/api/settings/ai-agent/model")
def api_settings_ai_agent_model_read():
    return jsonify(
        success=True,
        data=ai_agent_json.get("litellm/model"),
    )


@app.get("/api/settings/ai-agent/system-prompt")
def api_settings_ai_agent_system_prompt_read():
    return jsonify(
        success=True,
        data=ai_agent_json.get(
            "system_prompt",
            asBase64=True,
        ),
    )


# Settings


@app.post("/api/options/account-currencies")
def api_settings_account_currencies_write():
    request_data = request.get_json()
    account_currencies = request_data.get("account_currencies")
    config_json.set(
        "account_currencies",
        account_currencies,
    )
    return jsonify(success=True, data=account_currencies)


@app.post("/api/options/reporting-currencies")
def api_settings_reporting_currencies_write():
    request_data = request.get_json()
    reporting_currencies = request_data.get("reporting_currencies")
    config_json.set(
        "reporting_currencies",
        reporting_currencies,
    )
    return jsonify(success=True, data=reporting_currencies)


@app.post("/api/settings/ai-agent/api-key")
def api_settings_ai_agent_api_key_write():
    request_data = request.get_json()
    api_key = request_data.get("api_key")
    ai_agent_json.set("litellm/api_key", api_key)
    return jsonify(success=True, data=api_key)


@app.post("/api/settings/ai-agent/model")
def api_settings_ai_agent_model_write():
    request_data = request.get_json()
    model = request_data.get("model")
    ai_agent_json.set("litellm/model", model)
    return jsonify(success=True, data=model)


@app.post("/api/settings/ai-agent/system-prompt")
def api_settings_ai_agent_system_prompt_write():
    request_data = request.get_json()
    system_prompt = request_data.get("system_prompt")
    ai_agent_json.set(
        "system_prompt",
        system_prompt.strip(),
        asBase64=True,
    )
    return jsonify(success=True, data=system_prompt.strip())


# API routes.


# Categories


@app.post("/api/categories/read")
def api_categories_read():
    request_data = request.get_json() if request.content_length else None
    categories = wealth.categories_read(
        page_num=request_data.get("page_num", 1) if request_data is not None else None
    )
    return jsonify(
        success=True,
        data=categories,
    )


@app.post("/api/categories/details/read")
def api_categories_details_read():
    request_data = request.get_json()
    categories_details = wealth.categories_details_read(
        category_id=request_data.get("category_id")
    )
    if categories_details is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=categories_details,
    )


@app.post("/api/categories/create")
def api_categories_create():
    request_data = request.get_json()
    category_id = wealth.categories_create(
        category_name=request_data.get("category_name"),
        amount_sign=request_data.get("amount_sign"),
        statistics_group=request_data.get("statistics_group"),
        related_category_id=request_data.get("related_category_id"),
    )
    if category_id is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=category_id,
    )


@app.post("/api/categories/update")
def api_categories_update():
    request_data = request.get_json()
    category_id = wealth.categories_update(
        category_id=request_data.get("category_id"),
        category_name=request_data.get("category_name"),
        statistics_group=request_data.get("statistics_group"),
        related_category_id=request_data.get("related_category_id"),
    )
    if category_id is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=category_id,
    )


@app.post("/api/categories/move-up")
def api_categories_move_up():
    request_data = request.get_json()
    category_id = wealth.categories_move_up(
        category_id=request_data.get("category_id")
    )
    if category_id is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=category_id,
    )


# Accounts


@app.post("/api/accounts/read")
def api_accounts_read():
    request_data = request.get_json() if request.content_length else None
    accounts = wealth.accounts_read(
        page_num=request_data.get("page_num", 1) if request_data is not None else None
    )
    return jsonify(
        success=True,
        data=accounts,
    )


@app.post("/api/accounts/details/read")
def api_accounts_details_read():
    request_data = request.get_json()
    account_details = wealth.accounts_details_read(
        account_id=request_data.get("account_id")
    )
    if account_details is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=account_details,
    )


@app.post("/api/accounts/create")
def api_accounts_create():
    request_data = request.get_json()
    account_id = wealth.accounts_create(
        account_name=request_data.get("account_name"),
        currency_code=request_data.get("currency_code"),
        financial_institution=request_data.get("financial_institution"),
        time_zone=ZoneInfo(
            request_data.get("time_zone")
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
        )

    return jsonify(
        success=True,
        data=account_id,
    )


@app.post("/api/accounts/update")
def api_accounts_update():
    request_data = request.get_json()
    account_id = wealth.accounts_update(
        account_id=request_data.get("account_id"),
        account_name=request_data.get("account_name"),
        financial_institution=request_data.get("financial_institution"),
        time_zone=ZoneInfo(
            request_data.get("time_zone")
        ),
    )
    if account_id is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=account_id,
    )


@app.post("/api/accounts/move-up")
def api_accounts_move_up():
    request_data = request.get_json()
    account_id = wealth.accounts_move_up(
        account_id=request_data.get("account_id")
    )
    if account_id is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=account_id,
    )


# Account transactions


@app.post("/api/accounts/transactions/read")
def api_accounts_transactions_read():
    request_data = request.get_json()
    account_transactions = wealth.accounts_transactions_read(
        account_id=request_data.get("account_id"),
        page_num=request_data.get("page_num", 1),
        reverse=True,
    )
    if account_transactions is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=account_transactions,
    )


@app.post("/api/accounts/transactions/delete")
def api_accounts_transactions_delete():
    request_data = request.get_json()
    deleted_transaction = wealth.accounts_transactions_delete(
        account_id=request_data.get("account_id"),
        transaction_id=request_data.get("transaction_id"),
    )
    if deleted_transaction is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=deleted_transaction,
    )


@app.post("/api/accounts/transactions/create")
def api_accounts_transactions_create():
    request_data = request.get_json()

    transaction = (
        wealth.accounts_transactions_create(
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

    if transaction is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=transaction,
    )


@app.post("/api/accounts/transactions/read-all")
def api_accounts_transactions_read_all():
    request_data = request.get_json()
    account_transactions = wealth.accounts_transactions_read_all(
        page_num=request_data.get("page_num", 1)
    )
    return jsonify(
        success=True,
        data=account_transactions,
    )


# Analytics

@app.post("/api/analytics/statistics-by-account-currency-and-period")
def api_analytics_statistics_by_account_currency_and_period():
    request_data = request.get_json()
    result = analytics.aggregate_statistics_by_account_currency_and_period(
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
        )

    return jsonify(
        success=True,
        data=result,
    )


@app.post("/api/analytics/statistics-by-account-currency-and-year")
def api_analytics_statistics_by_account_currency_and_year():
    request_data = request.get_json()
    result = analytics.aggregate_statistics_by_account_currency_and_year(
        year=int(request_data.get("year"))
    )
    if result is None:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=result,
    )


@app.post("/api/analytics/total-assets-statistics-in-reporting-currency-and-period")
def api_analytics_total_assets_statistics_in_reporting_currency_and_period():
    request_data = request.get_json()
    result = analytics.aggregate_total_assets_statistics_in_reporting_currency_and_period(
        reporting_currency=request_data.get("reporting_currency"),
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
        )

    return jsonify(
        success=True,
        data=result,
    )

# AI agent


@app.post("/api/ai-agent/conversations/submit-message")
def api_ai_agent_submit_message():
    request_data = request.get_json()
    success = ai_agent.submit_message(
        conversation_id=request_data.get("conversation_id"),
        content=request_data.get("content")
    )
    if not success:
        return jsonify(
            success=False,
        )

    return jsonify(
        success=True,
        data=None,
    )


@app.post("/api/ai-agent/conversations/read")
def api_ai_agent_read_conversations():
    conversations = ai_agent.read_conversation_list()
    return jsonify(
        success=True,
        data=conversations,
    )


@app.post("/api/ai-agent/conversations/history/read")
def api_ai_agent_read_conversation_history():
    request_data = request.get_json()
    conversation_lines = ai_agent.read_conversation_history(
        conversation_id=request_data.get("conversation_id")
    )
    if conversation_lines is None:
        return jsonify(
            success=False,
        )
    return jsonify(
        success=True,
        data=conversation_lines,
    )


@app.get("/api/ai-agent/conversations/event")
def api_ai_agent_conversations_event():
    def generate():
        event_queue = ai_agent.subscribe_to_events()
        print(f"AI事件已订阅{event_queue}")
        try:
            yield ": connected\n\n"

            while True:
                try:
                    event = event_queue.get(timeout=15)

                    event_data = json.dumps(
                        event,
                        ensure_ascii=False,
                    )

                    yield f"data: {event_data}\n\n"

                except Empty:
                    yield ": keep-alive\n\n"
        finally:
            print(f"AI事件已退订{event_queue}")
            ai_agent.unsubscribe_from_events(event_queue)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


if __name__ == "__main__":
    app.run(debug=True)
