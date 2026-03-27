"""Unit tests for POST /playback/adjust — Requirements 7.2, 7.3

Task 8.2:
  - Test sync_offset_ms accumulates correctly across multiple calls
  - Test seek is called with the correct computed position
"""
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

ENV_VARS = {
    "SPOTIFY_CLIENT_ID": "test_id",
    "SPOTIFY_CLIENT_SECRET": "test_secret",
    "SPOTIFY_REDIRECT_URI": "http://localhost/callback",
}


@pytest.fixture()
def client():
    with patch.dict("os.environ", ENV_VARS):
        from main import app
        return TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    """Reset AppState between tests."""
    from state import app_state
    app_state.playback_position_ms = 0
    app_state.sync_offset_ms = 0
    app_state.device_id = "dev123"
    yield
    app_state.playback_position_ms = 0
    app_state.sync_offset_ms = 0
    app_state.device_id = None


def test_adjust_seek_called_with_correct_position(client):
    """seek() is called with playback_position_ms + offset_ms."""
    from state import app_state
    app_state.playback_position_ms = 10000

    mock_seek = AsyncMock()
    with (
        patch("spotify.playback.get_valid_token", new=AsyncMock(return_value="tok")),
        patch("spotify.playback.seek", mock_seek),
    ):
        resp = client.post("/playback/adjust", json={"offset_ms": 500})

    assert resp.status_code == 200
    body = resp.json()
    assert body["playback_position_ms"] == 10500
    mock_seek.assert_awaited_once_with(10500, "tok", "dev123")


def test_adjust_sync_offset_accumulates(client):
    """sync_offset_ms accumulates correctly across multiple /playback/adjust calls."""
    from state import app_state
    app_state.playback_position_ms = 0
    app_state.sync_offset_ms = 0

    mock_seek = AsyncMock()
    with (
        patch("spotify.playback.get_valid_token", new=AsyncMock(return_value="tok")),
        patch("spotify.playback.seek", mock_seek),
    ):
        resp1 = client.post("/playback/adjust", json={"offset_ms": 100})
        resp2 = client.post("/playback/adjust", json={"offset_ms": -500})
        resp3 = client.post("/playback/adjust", json={"offset_ms": 1000})

    assert resp1.json()["sync_offset_ms"] == 100
    assert resp2.json()["sync_offset_ms"] == -400
    assert resp3.json()["sync_offset_ms"] == 600
    assert resp3.json()["playback_position_ms"] == 600
