from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pandas as pd
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from . import config
from .boundary import InputError
from .database import Budget, Expense, SessionLocal, engine

COLUMNS = ["id", "expense_date", "amount", "category", "description", "payment_method"]


def amount(value, *, allow_zero=False) -> float:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise InputError("Enter a valid amount.")
    text = str(value).strip()
    if len(text) > 32 or not re.fullmatch(r"[+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text):
        raise InputError("Enter a non-negative decimal amount.")
    try:
        number = Decimal(text)
        if number > Decimal("999999999999.99") or number != number.quantize(Decimal("0.01")):
            raise InputError("Use up to 12 digits and two decimal places.")
    except InvalidOperation:
        raise InputError("Enter a valid amount.") from None
    if not allow_zero and not number:
        raise InputError("Enter an amount above zero.")
    return float(number)


def clean_text(value, limit, label, *, required=False):
    if not isinstance(value, str) or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]", value):
        raise InputError(f"Invalid {label}.")
    text = value.strip()
    if (required and not text) or len(text) > limit:
        raise InputError(f"Enter a {label} of up to {limit} characters.")
    return text


def _fields(expense_date, value, category, description, payment_method):
    if type(expense_date) is not date or not 1678 <= expense_date.year <= 2261:
        raise InputError("Enter a valid date between 1678 and 2261.")
    return dict(expense_date=expense_date, amount=amount(value),
                category=clean_text(category, 50, "category", required=True),
                description=clean_text(description, 200, "description"),
                payment_method=clean_text(payment_method, 30, "payment method") or "UPI")


def add_expense(expense_date, amount, category, description="", payment_method="UPI") -> None:
    fields = _fields(expense_date, amount, category, description, payment_method)
    with SessionLocal.begin() as s:
        s.add(Expense(**fields))


def _revision(row):
    """Version marker for stale forms, never an access credential."""
    fields = [row.id, str(row.expense_date), row.amount, row.category, row.description,
              row.payment_method, row.created_at.isoformat(timespec="microseconds")]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def _write_expense(expense_id, statement, revision):
    with SessionLocal.begin() as session:
        row = session.get(Expense, expense_id)
        if row is None:
            raise InputError("Expense already removed.")
        if revision is not None and revision != _revision(row):
            raise InputError("This expense changed. Reload before editing it again.")
        # Match the original values atomically, including creation time in case of ID reuse.
        conditions = [getattr(Expense, name) == getattr(row, name)
                      for name in [*COLUMNS, "created_at"]]
        result = session.execute(statement.where(*conditions).execution_options(synchronize_session=False))
        if result.rowcount != 1:
            raise InputError("This expense changed. Reload before editing it again.")


def update_expense(expense_id, expense_date, amount, category, description, payment_method,
                   *, revision=None) -> None:
    fields = _fields(expense_date, amount, category, description, payment_method)
    _write_expense(expense_id, update(Expense).values(**fields), revision)


def delete_expense(expense_id, *, revision=None) -> None:
    _write_expense(expense_id, delete(Expense), revision)


def get_expenses_df(*, with_revisions=False) -> pd.DataFrame:
    columns = [getattr(Expense, name) for name in COLUMNS]
    if with_revisions:
        columns.append(Expense.created_at)
    stmt = select(*columns).order_by(Expense.expense_date.desc(), Expense.id.desc())
    df = pd.read_sql(stmt, engine)
    if with_revisions:
        df["revision"] = [_revision(row) for row in df.itertuples()]
        df.drop(columns="created_at", inplace=True)
    df["expense_date"] = pd.to_datetime(df["expense_date"])
    df["amount"] = pd.to_numeric(df["amount"])
    df["description"] = df["description"].fillna("")
    return df


def get_budgets() -> dict[str, float]:
    with SessionLocal() as s:
        return {b.category: b.monthly_limit for b in s.scalars(select(Budget))}


def set_budget(category: str, limit: float, *, previous=None) -> None:
    limit = amount(limit, allow_zero=True)
    category = clean_text(category, 50, "category", required=True)
    conflict = "This budget changed. Reload before editing it again."
    try:
        with SessionLocal.begin() as session:
            if previous is None:
                current = session.get(Budget, category)
                previous = current.monthly_limit if current else 0
            expected = amount(previous, allow_zero=True)
            if not expected:
                if limit:
                    session.add(Budget(category=category, monthly_limit=limit))
                elif session.get(Budget, category):
                    raise InputError(conflict)
                return
            statement = update(Budget).values(monthly_limit=limit) if limit else delete(Budget)
            result = session.execute(statement.where(
                Budget.category == category, Budget.monthly_limit == expected))
            if result.rowcount != 1:
                raise InputError(conflict)
    except IntegrityError:
        raise InputError(conflict) from None


def _csv_date(value: str) -> date:
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            pass
    raise InputError("Use YYYY-MM-DD or DD/MM/YYYY for dates.")


def import_csv(file) -> int:
    """Read a bounded UTF-8 stream, validate every record, then commit once."""
    raw = file.read(config.MAX_CSV_BYTES + 1)
    try:
        if isinstance(raw, bytes):
            if len(raw) > config.MAX_CSV_BYTES:
                raise InputError("CSV files must be 1 MiB or smaller.")
            raw = raw.decode("utf-8-sig")
        if len(raw.encode("utf-8")) > config.MAX_CSV_BYTES:
            raise InputError("CSV files must be 1 MiB or smaller.")
    except UnicodeError:
        raise InputError("Choose a UTF-8 CSV file.") from None
    if "\x00" in raw:
        raise InputError("CSV files cannot contain null bytes.")
    reader = csv.reader(io.StringIO(raw.removeprefix("\ufeff"), newline=""), strict=True)
    entries = []
    try:
        headers = [name.strip().lower() for name in next(reader, [])]
        if len(headers) > 32 or len(set(headers)) != len(headers) or "" in headers:
            raise InputError("Use up to 32 unique, named CSV columns.")
        missing = {"date", "amount", "category"} - set(headers)
        if missing:
            raise InputError(f"CSV is missing columns: {', '.join(sorted(missing))}")
        for i, values in enumerate(reader, start=2):
            if not values:
                continue
            if len(entries) >= config.MAX_CSV_ROWS:
                raise InputError(f"Import at most {config.MAX_CSV_ROWS:,} expenses at once.")
            if len(values) != len(headers):
                raise InputError(f"Row {i} has the wrong number of columns.")
            row = dict(zip(headers, values))
            try:
                fields = _fields(_csv_date(row["date"]), row["amount"], row["category"],
                                 row.get("description", ""), row.get("payment_method", ""))
            except InputError as exc:
                raise InputError(f"Row {i}: {exc} No expenses were imported.") from exc
            entries.append(Expense(**fields))
    except csv.Error:
        raise InputError("Check CSV quoting and field sizes. No expenses were imported.") from None
    if not entries:
        raise InputError("The file contains no expenses.")
    with SessionLocal.begin() as session:
        session.add_all(entries)
    return len(entries)
