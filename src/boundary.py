"""Local access policy and server-side controls for Streamlit component events."""
import logging
import re
from collections import deque
from threading import Lock
from time import monotonic

from .config import MAX_CSV_BYTES


class InputError(ValueError):
    """Only fixed, user-safe validation messages may cross the UI boundary."""


def local_access(address, host):
    """Reject accidental network binds and unrecognized browser hosts.

    The Host check is defense in depth. Neither check authenticates a local user.
    """
    return address in {"127.0.0.1", "::1", "localhost"} and bool(
        re.fullmatch(r"(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]{1,5})?", host or "", re.I)
    )


_FIELDS = {
    "add": {"date", "amount", "category", "description", "method"},
    "edit": {"id", "date", "amount", "category", "description", "method", "revision"},
    "delete": {"id", "revision"},
    "budget": {"category", "limit", "previous"},
    "import": {"csv", "extension"},
    "suggest": {"description"},
    "convert": {"source", "target", "amount"},
    "insights": set(),
}
_WRITES = {"add", "edit", "delete", "budget", "import"}
_COSTLY = {"import", "suggest", "insights", "convert"}


def validate_event(event):
    action = event.get("action")
    if not isinstance(action, str) or action not in _FIELDS:
        raise InputError("Unknown action. Refresh the app.")
    if event.keys() != _FIELDS[action] | {"token", "action"}:
        raise InputError("Unexpected form fields. Refresh the app.")
    for key in _FIELDS[action]:
        value = event[key]
        if not isinstance(value, str) or len(value) > (MAX_CSV_BYTES if key == "csv" else 200):
            raise InputError("Invalid form value.")
    if action in ("edit", "delete"):
        if not re.fullmatch(r"[1-9][0-9]{0,15}", event["id"]) or int(event["id"]) > 2**53-1:
            raise InputError("Invalid expense ID.")
        if not re.fullmatch("[0-9a-f]{64}", event["revision"]):
            raise InputError("Refresh the expense before saving.")
    if action == "import" and event["extension"] != "csv":
        raise InputError("Choose a .csv file.")
    return action


class RequestGuard:
    """Bounded per-session replay and work controls. No ledger data is cached."""

    def __init__(self):
        self.recent = {}
        self.calls = deque()
        self.expensive = deque()
        self._busy = Lock()

    def _admit(self, action):
        now = monotonic()
        for times in (self.calls, self.expensive):
            while times and times[0] <= now - 60:
                times.popleft()
        if len(self.calls) >= 90 or (action in _COSTLY and len(self.expensive) >= 20):
            raise InputError("Too many requests. Wait a minute and try again.")
        self.calls.append(now)
        if action in _COSTLY:
            self.expensive.append(now)

    def handle(self, event, execute):
        token = event.get("token") if isinstance(event, dict) else None
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
            return {"error": "Invalid request. Refresh the app."}
        if not self._busy.acquire(blocking=False):
            return {"token": token, "error": "A request is still in progress. Please wait."}
        try:
            action = validate_event(event)
            if token in self.recent:
                raise InputError("Request already saved. Check your records.")
            self._admit(action)
            reply = execute(event)
            if action in _WRITES:
                self.recent[token] = None
                if len(self.recent) > 128:
                    self.recent.pop(next(iter(self.recent)))
        except InputError as exc:
            reply = {"error": str(exc)}
        except Exception as exc:
            # Database/driver and parser exceptions can contain financial details.
            logging.error("Expense request failed (%s)", type(exc).__name__)
            reply = {"error": "Could not complete this request. Check your records before retrying."}
        finally:
            self._busy.release()
        return {"token": token, **reply}
