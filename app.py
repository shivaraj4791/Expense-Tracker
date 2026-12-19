"""Streamlit entry point for the expense tracker."""
import logging
from datetime import date
from pathlib import Path

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from src import config, services
from src.actions import execute
from src.boundary import RequestGuard, local_access
from src.database import init_db

UI = Path(__file__).parent / "ui"
st.set_page_config(page_title="Expense Tracker", page_icon=":material/account_balance_wallet:", layout="wide")


@st.cache_resource(show_spinner=False)
def setup():
    init_db()
    return True


# Register once per script run. Only static, local UI assets are executable.
tracker = st.components.v2.component(
    "expense_tracker",
    html='<div id="tracker"><p role="status">Loading expenses…</p></div>',
    css=(UI / "styles.css").read_text(encoding="utf-8"),
    js="\n".join((UI / name).read_text(encoding="utf-8") for name in
                 ("shared.js", "charts.js", "views.js", "forms.js", "controller.js")),
)


def allowed():
    return local_access(st.get_option("server.address"), st.context.headers.get("Host"))


def on_request():
    if allowed():
        st.session_state.reply = st.session_state.guard.handle(st.session_state.tracker.request, execute)


def main():
    if not allowed():
        st.error("This single-user ledger requires a local server. Open it on 127.0.0.1.")
        return
    if "guard" not in st.session_state:
        st.session_state.guard = RequestGuard()
    try:
        setup()
        df = services.get_expenses_df(with_revisions=True)
        budgets = services.get_budgets()
    except (SQLAlchemyError, ValueError, OverflowError) as exc:
        logging.error("Failed to load expense database (%s)", type(exc).__name__)
        st.error("Could not load your expenses. Check the database connection.")
        if st.button("Try again"):
            st.rerun()
        return
    df["expense_date"] = df["expense_date"].dt.strftime("%Y-%m-%d")
    data = {
        "rows": df.to_dict("records"),
        "budgets": budgets,
        "categories": list(dict.fromkeys([*config.CATEGORIES, *budgets, *df.category])),
        "methods": list(dict.fromkeys([*config.PAYMENT_METHODS, *df.payment_method])),
        "today": date.today().isoformat(),
        "symbol": config.CURRENCY_SYMBOL,
        "currency": config.CURRENCY,
        "csvBytes": config.MAX_CSV_BYTES,
        "csvRows": config.MAX_CSV_ROWS,
        "reply": st.session_state.pop("reply", None),
    }
    st.html("""<style>
        [data-testid="stHeader"], [data-testid="stBottom"] {display:none}
        [data-testid="stMainBlockContainer"] {max-width:none;padding:0}
        [data-testid="stVerticalBlock"] {gap:0}
    </style>""")
    tracker(key="tracker", data=data, on_request_change=on_request)


main()
