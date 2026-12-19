"""Run with python -m unittest discover -s tests. No live DB or network needed."""
import unittest
from datetime import date
from io import StringIO
from unittest.mock import patch

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src import actions, forecast, services
from src.database import Base


class ExpenseTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.enterContext(patch.multiple(services, engine=engine, SessionLocal=sessionmaker(engine)))

    def test_crud(self):
        fields = dict(date="2025-03-01", amount="3.45", description=" test [ ",
                      category="Food", method="Cash")
        actions.execute(dict(action="add", **fields))
        row = services.get_expenses_df().iloc[0]
        self.assertEqual(row.description, "test [")
        fields["amount"] = "2.05"
        actions.execute(dict(action="edit", id=row.id, **fields))
        self.assertEqual(services.get_expenses_df().iloc[0].amount, 2.05)
        actions.execute(dict(action="delete", id=row.id))
        self.assertTrue(services.get_expenses_df().empty)
        with self.assertRaises(ValueError):
            services.delete_expense(row.id)

    def test_bad_amounts(self):
        for value in ("nan", "inf", -1, 0, 0.001, "abc"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                services.add_expense(date.today(), value, "Food")

    def test_csv_dates_and_empty_fields(self):
        csv = StringIO("date,amount,category,description,payment_method\n"
                       "2024-03-01,10.10,Custom,,\n01/03/2024,2,Food,NA,Cash")
        self.assertEqual(services.import_csv(csv), 2)
        df = services.get_expenses_df()
        self.assertEqual(df.expense_date.dt.date.tolist(), [date(2024, 3, 1)] * 2)
        self.assertEqual(df.description.tolist(), ["NA", ""])
        self.assertEqual(df.category.tolist(), ["Food", "Custom"])
        self.assertEqual(df.payment_method.tolist(), ["Cash", "UPI"])

    def test_bad_csv_is_atomic(self):
        for invalid in ("2025-02-29,10,Food", "2025-02-28,inf,Rent", "2025-01-01,1, "):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Row 3"):
                services.import_csv(StringIO("date,amount,category\n2025-01-01,4,Food\n"+invalid))
            self.assertTrue(services.get_expenses_df().empty)

    def test_budgets(self):
        services.set_budget("Food", 200)
        with self.assertRaises(ValueError):
            services.set_budget("Food", -1)
        self.assertEqual(services.get_budgets(), {"Food": 200})
        services.set_budget("Food", 0)
        self.assertEqual(services.get_budgets(), {})

    def test_empty_insights(self):
        self.assertEqual(actions.insights(), {"forecast": None, "unusual": None})

    def test_suggestion_explains_missing_history_and_unknown_terms(self):
        request = dict(action="suggest", description="flights")
        with self.assertRaisesRegex(ValueError, "15 descriptions"):
            actions.execute(request)
        for _ in range(8):
            services.add_expense(date.today(), 2, "Food", "tea")
            services.add_expense(date.today(), 2, "Transport", "bus")
        with self.assertRaisesRegex(ValueError, "No matching description"):
            actions.execute(request)


class InsightTests(unittest.TestCase):
    def test_next_month_excludes_partial_and_future_and_respects_gaps(self):
        now = pd.Timestamp.today().to_period("M")
        frame = pd.DataFrame({
            "expense_date": [(now+i).start_time for i in (-5, -2, -1, 0, 1)],
            "amount": [50, 80, 90, 999, 999],
        })
        self.assertIsNone(forecast.forecast_next_month(frame.iloc[1:]))
        result = forecast.forecast_next_month(frame)
        self.assertEqual(result["label"], str(now+1))
        self.assertEqual(len(result["history"]), 3)
        self.assertAlmostEqual(result["prediction"], 110)

    def test_no_text_match(self):
        frame = pd.DataFrame({"description": ["?", "!"]*8, "category": ["Food", "Rent"]*8})
        self.assertIsNone(forecast.suggest_category(frame, "tea"))
        frame["description"] = ["tea", "house"]*8
        self.assertIsNone(forecast.suggest_category(frame, "tickets"))
        self.assertEqual(forecast.suggest_category(frame, "tea")[0], "Food")

    @patch("src.actions.cached_rates", return_value={"USD": 0.5})
    def test_currency_codes(self, rates):
        self.assertEqual(actions.convert("INR", "USD", 10)["converted"], "5.00 USD")
        with self.assertRaises(ValueError):
            actions.convert("INR", "XYZ", 10)
        with self.assertRaises(ValueError):
            actions.convert("invalid", "USD", 10)
        self.assertEqual(rates.call_count, 2)
