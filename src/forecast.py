from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline


def forecast_next_month(df: pd.DataFrame, min_months: int = 3) -> dict | None:
    """Linear-regression forecast of the next month's total spend."""
    totals = df.groupby(df["expense_date"].dt.to_period("M"))["amount"].sum().sort_index()
    this_month = pd.Timestamp.today().to_period("M")
    totals = totals[totals.index < this_month]
    if len(totals) < min_months:
        return None

    # Preserve calendar gaps without inventing zero-spend months.
    X = (totals.index.asi8 - this_month.ordinal).reshape(-1, 1)
    model = LinearRegression().fit(X, totals.values)
    prediction = max(float(model.predict([[1]])[0]), 0.0)
    return {
        "history": totals,
        "prediction": prediction,
        "label": (this_month + 1).strftime("%Y-%m"),
        "slope": float(model.coef_[0]),
    }


def detect_anomalies(df: pd.DataFrame, min_rows: int = 20, contamination: float = 0.05):
    """Flag unusually large expenses (overall and relative to their category)."""
    if len(df) < min_rows:
        return None
    d = df.copy()
    grp = d.groupby("category")["amount"]
    std = grp.transform("std").replace(0, np.nan)
    z = ((d["amount"] - grp.transform("mean")) / std).fillna(0)
    X = np.column_stack([np.log1p(d["amount"]), z])
    d["flag"] = IsolationForest(contamination=contamination, random_state=42).fit_predict(X)
    return d[d["flag"] == -1].sort_values("amount", ascending=False)


def suggest_category(df: pd.DataFrame, text: str, min_rows: int = 15):
    """Suggest a category from past descriptions (TF-IDF + Naive Bayes)."""
    d = df[df["description"].str.strip() != ""]
    if not text.strip() or len(d) < min_rows or d["category"].nunique() < 2:
        return None
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b")
    if not d["description"].str.contains(r"\w").any():
        return None
    model = make_pipeline(vectorizer, MultinomialNB())
    model.fit(d["description"], d["category"])
    if not vectorizer.transform([text]).nnz:
        return None
    proba = model.predict_proba([text])[0]
    i = int(proba.argmax())
    return model.classes_[i], float(proba[i])
