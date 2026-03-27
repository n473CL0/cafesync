"""Unit tests for /listen/start error paths — Requirements 1.6, 2.6, 4.4

Task 8.1:
  - Test 503 returned when AudioCaptureError raised
  - Test 404 returned when recognition returns no match
  - Test 404 returned when Spotify search returns no result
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


# ---------------------------------------------------------------------------
# /listen/start — error paths
# ---------------------------------------------------------------------------

def test_listen_start_503_on_audio_capture_error(client):
    """503 is returned when the microphone is unavailable."""
    from audio.capture import AudioCaptureError

    with (
        patch("listen.get_valid_token", new=AsyncMock(return_value="tok")),
        patch("listen.record_snippet", side_effect=AudioCaptureError("mic unavailable")),
    ):
        resp = client.post("/listen/start")

    assert resp.status_code == 503
    body = resp.json()
    assert body["error"] == "audio_capture_failed"
    assert "mic unavailable" in body["detail"]


def test_listen_start_404_on_recognition_no_match(client):
    """404 is returned when the recognizer cannot identify the audio."""
    from recognizer.base import RecognitionError

    with (
        patch("listen.get_valid_token", new=AsyncMock(return_value="tok")),
        patch("listen.record_snippet", return_value=b"fake_wav"),
        patch("listen.recognizer.recognize", new=AsyncMock(side_effect=RecognitionError("no_match"))),
    ):
        resp = client.post("/listen/start")

    assert resp.status_code == 404
    body = resp.json()
    assert body["error"] == "no_match"


def test_listen_start_404_on_track_not_found(client):
    """404 is returned when Spotify search finds no matching track."""
    from spotify.search import TrackNotFoundError
    from recognizer.base import RecognitionResult

    fake_result: RecognitionResult = {
        "title": "Some Song",
        "artist": "Some Artist",
        "album": None,
        "confidence": None,
        "offset_ms": None,
        "metadata": {},
    }

    with (
        patch("listen.get_valid_token", new=AsyncMock(return_value="tok")),
        patch("listen.record_snippet", return_value=b"fake_wav"),
        patch("listen.recognizer.recognize", new=AsyncMock(return_value=fake_result)),
        patch("listen.search_track", new=AsyncMock(side_effect=TrackNotFoundError("not found"))),
    ):
        resp = client.post("/listen/start")

    assert resp.status_code == 404
    body = resp.json()
    assert body["error"] == "track_not_found"
