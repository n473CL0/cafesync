"""Unit tests for logging — Requirements 10.3, 10.4

Tests:
  - AppState.logs never exceeds 500 entries (log cap)
  - GET /logs?since=<timestamp> returns only entries after the given timestamp
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from state import app_state, log, _LOG_CAP

ENV_VARS = {
    "SPOTIFY_CLIENT_ID": "test_id",
    "SPOTIFY_CLIENT_SECRET": "test_secret",
    "SPOTIFY_REDIRECT_URI": "http://localhost/callback",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _reset_logs():
    """Clear app_state.logs between tests."""
    app_state.logs.clear()


# ---------------------------------------------------------------------------
# Log cap tests — Requirement 10.3
# ---------------------------------------------------------------------------

class TestLogCap:
    def setup_method(self):
        _reset_logs()

    def test_logs_do_not_exceed_cap(self):
        """Adding more than 500 entries keeps the list at exactly 500."""
        for i in range(_LOG_CAP + 50):
            log("INFO", f"message {i}")
        assert len(app_state.logs) == _LOG_CAP

    def test_logs_retain_most_recent_entries(self):
        """When capped, the most recent entries are kept (oldest are dropped)."""
        for i in range(_LOG_CAP + 10):
            log("INFO", f"message {i}")
        assert app_state.logs[-1]["message"] == f"message {_LOG_CAP + 9}"

    def test_logs_below_cap_are_not_truncated(self):
        """Adding fewer than 500 entries keeps all of them."""
        for i in range(100):
            log("INFO", f"msg {i}")
        assert len(app_state.logs) == 100

    def test_log_entry_structure(self):
        """Each log entry has timestamp, severity, and message fields."""
        log("WARNING", "test message")
        entry = app_state.logs[-1]
        assert "timestamp" in entry
        assert "severity" in entry
        assert "message" in entry
        assert entry["severity"] == "WARNING"
        assert entry["message"] == "test message"

    def test_cap_is_enforced_incrementally(self):
        """Cap is enforced on every call, not just in bulk."""
        for i in range(_LOG_CAP):
            log("INFO", f"msg {i}")
        assert len(app_state.logs) == _LOG_CAP
        log("INFO", "one more")
        assert len(app_state.logs) == _LOG_CAP


# ---------------------------------------------------------------------------
# GET /logs endpoint tests — Requirement 10.4
# ---------------------------------------------------------------------------

@pytest.fixture()
def client():
    with patch.dict("os.environ", ENV_VARS):
        from main import app
        return TestClient(app)


@pytest.fixture(autouse=True)
def clear_logs():
    _reset_logs()
    yield
    _reset_logs()


def test_get_logs_returns_all_entries(client):
    """GET /logs with no since param returns all log entries."""
    log("INFO", "entry one")
    log("INFO", "entry two")
    response = client.get("/logs")
    assert response.status_code == 200
    data = response.json()
    assert len(data["logs"]) == 2


def test_get_logs_since_filters_older_entries(client):
    """GET /logs?since=<ts> returns only entries with timestamp > since."""
    import time
    import urllib.parse
    log("INFO", "before")
    cutoff = app_state.logs[-1]["timestamp"]
    time.sleep(0.001)  # ensure strictly later timestamp
    log("INFO", "after")

    response = client.get(f"/logs?since={urllib.parse.quote(cutoff)}")
    assert response.status_code == 200
    messages = [e["message"] for e in response.json()["logs"]]
    assert "after" in messages
    assert "before" not in messages


def test_get_logs_since_excludes_equal_timestamp(client):
    """since filter is strictly greater-than (entries at exactly since are excluded)."""
    import urllib.parse
    log("INFO", "exact")
    cutoff = app_state.logs[-1]["timestamp"]

    response = client.get(f"/logs?since={urllib.parse.quote(cutoff)}")
    assert response.status_code == 200
    messages = [e["message"] for e in response.json()["logs"]]
    assert "exact" not in messages


def test_get_logs_since_empty_result(client):
    """GET /logs?since=<future> returns empty list when no entries are newer."""
    import urllib.parse
    log("INFO", "old entry")
    future_ts = "9999-12-31T23:59:59.999999+00:00"
    response = client.get(f"/logs?since={urllib.parse.quote(future_ts)}")
    assert response.status_code == 200
    assert response.json()["logs"] == []


def test_get_logs_no_entries(client):
    """GET /logs returns empty list when there are no log entries."""
    response = client.get("/logs")
    assert response.status_code == 200
    assert response.json()["logs"] == []
