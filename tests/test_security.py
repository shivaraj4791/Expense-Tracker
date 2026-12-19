"""Defensive regression checks on in-memory data and mock transports only."""
import io
import json
import unittest
from datetime import date
from unittest.mock import Mock, patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src import actions, config, currency, services
from src.boundary import InputError, RequestGuard, local_access
from src.database import Base


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", hide_parameters=True)
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.enterContext(patch.multiple(services, engine=engine, SessionLocal=sessionmaker(engine)))
        self.guard = RequestGuard()
        self.add = dict(action="add", token="a"*32, amount="1.25", date="2025-01-01",
                        description="Synthetic entry", method="Cash", category="Food")

    def dispatch(self, event):
        return self.guard.handle(event, actions.execute)

    def test_local_only_policy(self):
        for address, host in [("127.0.0.1", "localhost:8501"), ("::1", "[::1]:8501")]:
            self.assertTrue(local_access(address, host))
        for address, host in [(None, "localhost"), ("0.0.0.0", "localhost"),
                              ("127.0.0.1", None), ("127.0.0.1", "example.invalid")]:
            self.assertFalse(local_access(address, host))

    def test_bad_event_shapes_do_not_dispatch(self):
        handler = Mock()
        for event in [None, [], {}, dict(self.add, token=1), dict(self.add, extra="extra"),
                      dict(self.add, action=[]), dict(self.add, amount=True),
                      dict(self.add, description="x"*201), dict(action="delete", token="b"*32, id="1"),
                      dict(action="delete", token="b"*32, id="0", revision="0"*64),
                      dict(action="import", token="b"*32, csv="", extension="txt")]:
            self.assertIn("error", self.guard.handle(event, handler))
        handler.assert_not_called()

    def test_invalid_date_and_exception_do_not_echo_data(self):
        marker = "synthetic-private-content"
        self.assertNotIn(marker, str(self.dispatch(dict(self.add, date=marker))))
        with self.assertLogs(level="ERROR") as logs:
            result = self.guard.handle(self.add, Mock(side_effect=ValueError(marker)))
        self.assertIn("error", result)
        self.assertNotIn(marker, str(result)+str(logs.output))

    def test_same_event_commits_once(self):
        self.assertIn("message", self.dispatch(self.add))
        self.assertIn("error", self.dispatch(self.add))
        self.assertEqual(len(services.get_expenses_df()), 1)

    def test_overlapping_request_does_not_dispatch_twice(self):
        def while_saving(event):
            retry = self.dispatch(event)
            self.assertIn("in progress", retry["error"])
            return actions.execute(event)

        self.assertIn("message", self.guard.handle(self.add, while_saving))
        self.assertEqual(len(services.get_expenses_df()), 1)

    def test_budget_conflict_does_not_replace_or_delete_limit(self):
        event = dict(action="budget", token="b"*32, category="Food", limit="100", previous="0")
        self.assertIn("message", self.dispatch(event))
        stale = RequestGuard()
        for previous in ("0", "50"):
            for new_limit in ("0", "200"):
                result = stale.handle(dict(event, previous=previous, limit=new_limit), actions.execute)
                self.assertIn("changed", result["error"])
        self.assertEqual(services.get_budgets(), {"Food": 100})
        result = self.dispatch(dict(event, token="c"*32, previous="100", limit="150"))
        self.assertIn("message", result)
        self.assertEqual(services.get_budgets(), {"Food": 150})

    def test_stale_edit_and_delete_preserve_newer_row(self):
        self.dispatch(self.add)
        row = services.get_expenses_df(with_revisions=True).iloc[0]
        edit = dict(self.add, action="edit", id=str(row.id), revision=row.revision, amount="8.10",
                    token="b"*32)
        self.assertIn("message", self.dispatch(edit))
        other = RequestGuard()
        stale = dict(edit, token="c"*32, amount="2.25")
        self.assertIn("error", other.handle(stale, actions.execute))
        delete = dict(action="delete", id=str(row.id), revision=row.revision, token="d"*32)
        self.assertIn("error", other.handle(delete, actions.execute))
        self.assertEqual(services.get_expenses_df().iloc[0].amount, 8.10)

    def test_expensive_request_budget_recovers(self):
        handler = Mock(return_value={"converted": "test"})
        event = dict(action="convert", source="INR", target="USD", amount="1", token="e"*32)
        with patch("src.boundary.monotonic", return_value=1):
            for _ in range(20):
                self.assertNotIn("error", self.guard.handle(event, handler))
            self.assertIn("error", self.guard.handle(event, handler))
        self.assertEqual(handler.call_count, 20)
        with patch("src.boundary.monotonic", return_value=62):
            self.assertNotIn("error", self.guard.handle(event, handler))

    def test_exact_amount_and_text_checks(self):
        for value in [True, False, "1.00000000000000001", "1e400", "nan", "1_000", "-0.1"]:
            with self.assertRaises(InputError):
                services.add_expense(date.today(), value, "Food")
        self.assertIn("error", self.dispatch(dict(self.add, category="Food\x00")))
        self.assertTrue(services.get_expenses_df().empty)

    def test_csv_structural_and_encoding_errors_are_atomic(self):
        header = "date,amount,category\n"
        row = "2025-01-01,1,Food\n"
        for text in ("date,amount, Amount ,category\n2025-01-01,1,2,Food",
                     header+row+"2025-01-02,1,Food,extra",
                     header+row+'2025-01-02,2,"Food',
                     header+row+"2025-01-02,1,Food\x00",
                     header+row*(config.MAX_CSV_ROWS+1),
                     header+row+" " * config.MAX_CSV_BYTES,
                     header+row+"é" * (config.MAX_CSV_BYTES//2)):
            with self.assertRaises(InputError):
                services.import_csv(io.StringIO(text))
        with self.assertRaises(InputError):
            services.import_csv(io.BytesIO(b"\xff\xfe"))
        self.assertTrue(services.get_expenses_df().empty)

    def test_csv_replay_and_quoted_description(self):
        event = dict(action="import", token="f"*32, extension="csv",
                     csv='date,amount,category,description\n2024-03-01,1,Food,"tea, snack"')
        self.assertIn("message", self.dispatch(event))
        self.assertIn("error", self.dispatch(event))
        self.assertEqual(services.get_expenses_df().description.tolist(), ["tea, snack"])


@patch.object(config, "EXCHANGE_API_URL", "https://rates.invalid/latest")
class ExchangeTests(unittest.TestCase):
    @patch("src.currency.requests.get")
    def test_mock_exchange_contract(self, get):
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [b'{"result":"success","rates":{"USD":2.5}}']
        self.assertEqual(currency.fetch_rates("INR"), {"USD": 2.5})
        get.assert_called_once_with("https://rates.invalid/latest/INR", stream=True,
                                    timeout=8, allow_redirects=False)
        response.status_code = 302
        with self.assertRaises(RuntimeError):
            currency.fetch_rates("INR")

    @patch("src.currency.requests.get")
    def test_invalid_rate_bodies(self, get):
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        bodies = [b"x"*(currency.MAX_RATE_BYTES+1), b"invalid", b"[]"]
        for bad in (True, "1", -1, 0, float("inf")):
            bodies.append(json.dumps(dict(result="success", rates={"USD": bad})).encode())
        for body in bodies:
            response.iter_content.return_value = [body]
            with self.assertRaises(ValueError):
                currency.fetch_rates("INR")

    @patch("src.currency.requests.get")
    def test_only_configured_https_origin(self, get):
        with patch.object(config, "EXCHANGE_API_URL", "http://rates.invalid"):
            with self.assertRaises(ValueError):
                currency.fetch_rates("INR")
        with self.assertRaises(ValueError):
            currency.fetch_rates("invalid")
        get.assert_not_called()
