"""Unit tests for spotify/playback.py — Requirements 5.4, 5.5

Task 7.1:
  - Test seek calls correct Spotify API endpoint with position_ms and device_id
  - Test pause/resume call correct endpoints
  - Test PlaybackError raised on non-2xx response
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from spotify.playback import PlaybackError, pause, resume, seek


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_response(status_code: int, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    return resp


def _mock_client(response: MagicMock) -> AsyncMock:
    client = AsyncMock()
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    client.put = AsyncMock(return_value=response)
    return client


# ---------------------------------------------------------------------------
# seek
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_seek_calls_correct_endpoint():
    """seek() hits PUT /me/player/seek with position_ms and device_id params."""
    mock_client = _mock_client(_mock_response(204))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        await seek(42000, "tok", "dev123")

    mock_client.put.assert_called_once()
    call_args = mock_client.put.call_args
    assert call_args[0][0].endswith("/seek")
    assert call_args[1]["params"]["position_ms"] == 42000
    assert call_args[1]["params"]["device_id"] == "dev123"
    assert "Bearer tok" in call_args[1]["headers"]["Authorization"]


@pytest.mark.asyncio
async def test_seek_raises_playback_error_on_non_2xx():
    """seek() raises PlaybackError when Spotify returns a non-2xx status."""
    mock_client = _mock_client(_mock_response(403, "Forbidden"))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(PlaybackError):
            await seek(0, "tok", "dev123")


# ---------------------------------------------------------------------------
# pause
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_pause_calls_correct_endpoint():
    """pause() hits PUT /me/player/pause with device_id param."""
    mock_client = _mock_client(_mock_response(204))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        await pause("tok", "dev123")

    mock_client.put.assert_called_once()
    call_args = mock_client.put.call_args
    assert call_args[0][0].endswith("/pause")
    assert call_args[1]["params"]["device_id"] == "dev123"
    assert "Bearer tok" in call_args[1]["headers"]["Authorization"]


@pytest.mark.asyncio
async def test_pause_raises_playback_error_on_non_2xx():
    """pause() raises PlaybackError when Spotify returns a non-2xx status."""
    mock_client = _mock_client(_mock_response(500, "Internal Server Error"))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(PlaybackError):
            await pause("tok", "dev123")


# ---------------------------------------------------------------------------
# resume
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_resume_calls_correct_endpoint():
    """resume() hits PUT /me/player/play with device_id param."""
    mock_client = _mock_client(_mock_response(204))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        await resume("tok", "dev123")

    mock_client.put.assert_called_once()
    call_args = mock_client.put.call_args
    assert call_args[0][0].endswith("/play")
    assert call_args[1]["params"]["device_id"] == "dev123"
    assert "Bearer tok" in call_args[1]["headers"]["Authorization"]


@pytest.mark.asyncio
async def test_resume_raises_playback_error_on_non_2xx():
    """resume() raises PlaybackError when Spotify returns a non-2xx status."""
    mock_client = _mock_client(_mock_response(401, "Unauthorized"))

    with patch("spotify.playback.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(PlaybackError):
            await resume("tok", "dev123")
