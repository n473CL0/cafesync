"""Unit tests for spotify/auth.py — token refresh logic (Task 4.1).

Requirements: 3.5, 3.6
"""
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from spotify.auth import AuthError, _clear_session, get_valid_token
from state import app_state
from config import Config

# Fake config used in tests that trigger token refresh (avoids needing real env vars)
_FAKE_CONFIG = Config(
    spotify_client_id="test_client_id",
    spotify_client_secret="test_client_secret",
    spotify_redirect_uri="http://localhost/callback",
)


def _reset_state():
    app_state.access_token = None
    app_state.refresh_token = None
    app_state.token_expires_at = 0


# ---------------------------------------------------------------------------
# get_valid_token — no token
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_get_valid_token_raises_when_no_token():
    _reset_state()
    with pytest.raises(AuthError, match="Not authenticated"):
        await get_valid_token()


# ---------------------------------------------------------------------------
# get_valid_token — token still valid (not expired)
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_get_valid_token_returns_token_when_not_expired():
    app_state.access_token = "valid_token"
    app_state.refresh_token = "refresh_token"
    app_state.token_expires_at = time.time() + 3600  # expires in 1 hour

    token = await get_valid_token()
    assert token == "valid_token"

    _reset_state()


# ---------------------------------------------------------------------------
# get_valid_token — token expired, refresh succeeds
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_get_valid_token_refreshes_expired_token():
    app_state.access_token = "old_token"
    app_state.refresh_token = "my_refresh_token"
    app_state.token_expires_at = time.time() - 10  # already expired

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": "new_token",
        "expires_in": 3600,
    }

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = AsyncMock(return_value=mock_response)

    with patch("spotify.auth.load_config", return_value=_FAKE_CONFIG), \
         patch("spotify.auth.httpx.AsyncClient", return_value=mock_client):
        token = await get_valid_token()

    assert token == "new_token"
    assert app_state.access_token == "new_token"
    assert app_state.token_expires_at > time.time()

    _reset_state()


# ---------------------------------------------------------------------------
# get_valid_token — token expired, refresh fails → AuthError + session cleared
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_get_valid_token_raises_auth_error_and_clears_session_on_refresh_failure():
    app_state.access_token = "old_token"
    app_state.refresh_token = "bad_refresh_token"
    app_state.token_expires_at = time.time() - 10  # expired

    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = "invalid_grant"

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = AsyncMock(return_value=mock_response)

    with patch("spotify.auth.load_config", return_value=_FAKE_CONFIG), \
         patch("spotify.auth.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(AuthError, match="Token refresh failed"):
            await get_valid_token()

    # Session must be cleared after failure (Requirement 3.6)
    assert app_state.access_token is None
    assert app_state.refresh_token is None
    assert app_state.token_expires_at == 0

    _reset_state()


# ---------------------------------------------------------------------------
# get_valid_token — expired but no refresh token → AuthError + session cleared
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_get_valid_token_raises_when_no_refresh_token():
    app_state.access_token = "old_token"
    app_state.refresh_token = None
    app_state.token_expires_at = time.time() - 10  # expired

    with pytest.raises(AuthError, match="no refresh token"):
        await get_valid_token()

    assert app_state.access_token is None

    _reset_state()
