"""Commands received from the Streamlit component."""
import io
import re
from datetime import date

import requests
import streamlit as st

from . import currency, services
from .boundary import InputError


@st.cache_data(ttl=3600, show_spinner=False, max_entries=64)
def cached_rates(base):
    return currency.fetch_rates(base)


def convert(source, target, amount):
    if not all(isinstance(code, str) and re.fullmatch("[A-Z]{3}", code) for code in (source, target)):
        raise InputError("Use three-letter currency codes, such as INR and USD.")
    amount = services.amount(amount, allow_zero=True)
    try:
        rate = 1 if source == target else cached_rates(source)[target]
    except KeyError:
        raise InputError("Unknown currency code.") from None
    except (requests.RequestException, RuntimeError, ValueError):
        raise InputError("Rates unavailable. Check your currency codes and connection.") from None
    return {"converted": f"{amount * rate:,.2f} {target}"}


def insights():
    from . import forecast

    df = services.get_expenses_df()
    result = forecast.forecast_next_month(df)
    if result:
        result["history"] = {str(k): v for k, v in result["history"].items()}
    unusual = forecast.detect_anomalies(df)
    return {"forecast": result, "unusual": None if unusual is None else unusual.id.tolist()}


def execute(request: dict) -> dict:
    action = request["action"]
    if action in ("add", "edit"):
        try:
            day = date.fromisoformat(request["date"])
        except (ValueError, TypeError):
            raise InputError("Enter a valid date.") from None
        fields = (day, request["amount"], request["category"],
                  request["description"], request["method"])
        if action == "edit":
            services.update_expense(int(request["id"]), *fields, revision=request.get("revision"))
            return {"message": "Expense updated"}
        services.add_expense(*fields)
        return {"message": "Expense added"}
    if action == "delete":
        services.delete_expense(int(request["id"]), revision=request.get("revision"))
        return {"message": "Expense deleted"}
    if action == "budget":
        services.set_budget(request["category"], request["limit"], previous=request.get("previous"))
        return {"message": "Budget saved" if float(request["limit"]) else "Budget removed"}
    if action == "import":
        count = services.import_csv(io.StringIO(request["csv"]))
        return {"message": f"Imported {count} expense{'s' if count != 1 else ''}"}
    if action == "suggest":
        from .forecast import suggest_category
        description = services.clean_text(request["description"], 200, "description", required=True)
        expenses = services.get_expenses_df()
        result = suggest_category(expenses, description)
        if not result:
            described = expenses[expenses.description.str.strip() != ""]
            if len(described) < 15 or described.category.nunique() < 2:
                raise InputError("Suggestions need 15 descriptions across at least two categories.")
            raise InputError("No matching description. Choose a category or try different wording.")
        return {"suggestion": result[0]}
    if action == "insights":
        return insights()
    if action == "convert":
        return convert(request["source"], request["target"], request["amount"])
    raise InputError("Unknown action. Refresh the app and try again.")
