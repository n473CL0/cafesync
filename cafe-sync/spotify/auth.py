import base64
import json
import time
import urllib.parse
from pathlib import Path

import httpx
from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from config import load_config
from state import app_state, log

SPOTIFY_AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPES = "streaming user-read-playback-state user-modify-playback-state user-read-email user-read-private"

_TOKEN_FILE = Path(__file__).parent.parent / ".spotify_tokens.json"


def _save_tokens():
    """Persist tokens to disk so they survive server restarts."""
    try:
        _TOKEN_FILE.write_text(json.dumps({
            "access_token": app_state.access_token,
            "refresh_token": app_state.refresh_token,
            "token_expires_at": app_state.token_expires_at,
        }))
    except OSError:
        pass


def _load_tokens():
    """Load persisted tokens into app_state on startup."""
    try:
        data = json.loads(_TOKEN_FILE.read_text())
        app_state.access_token = data.get("access_token")
        app_state.refresh_token = data.get("refresh_token")
        app_state.token_expires_at = data.get("token_expires_at", 0)
    except (OSError, json.JSONDecodeError):
        pass


# Load tokens at import time (server startup)
_load_tokens()


class AuthError(Exception):
    """Raised when Spotify authentication or token refresh fails."""


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
async def login():
    """Redirect the user to Spotify's authorization page."""
    config = load_config()
    params = {
        "client_id": config.spotify_client_id,
        "response_type": "code",
        "redirect_uri": config.spotify_redirect_uri,
        "scope": SCOPES,
    }
    url = f"{SPOTIFY_AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"
    return RedirectResponse(url)


@router.get("/callback")
async def callback(code: str = None, error: str = None):
    """Exchange the authorization code for tokens and store them in AppState."""
    config = load_config()
    credentials = base64.b64encode(
        f"{config.spotify_client_id}:{config.spotify_client_secret}".encode()
    ).decode()

    async with httpx.AsyncClient() as client:
        response = await client.post(
            SPOTIFY_TOKEN_URL,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": config.spotify_redirect_uri,
            },
        )

    if response.status_code != 200:
        raise AuthError(f"Token exchange failed: {response.text}")

    data = response.json()
    app_state.access_token = data["access_token"]
    app_state.refresh_token = data.get("refresh_token")
    app_state.token_expires_at = time.time() + data["expires_in"] - 60
    log("INFO", "Spotify token obtained via authorization code exchange")
    _save_tokens()

    return RedirectResponse("/")


@router.get("/status")
async def status():
    """Return whether the user is connected to Spotify."""
    return {"connected": app_state.access_token is not None}


@router.get("/token")
async def token():
    """Return the current access token for the Spotify Web Playback SDK.

    Returns 401 if not authenticated.
    """
    if not app_state.access_token:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        t = await get_valid_token()
        return {"access_token": t}
    except AuthError as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail=str(e))


async def get_valid_token() -> str:
    """Return a valid access token, refreshing if expired.

    Raises AuthError if the token is missing or refresh fails.
    Clears session state on refresh failure.
    """
    if not app_state.access_token:
        raise AuthError("Not authenticated — no access token in session.")

    if time.time() < app_state.token_expires_at:
        return app_state.access_token

    # Token is expired — attempt refresh
    if not app_state.refresh_token:
        _clear_session()
        raise AuthError("Token expired and no refresh token available.")

    config = load_config()
    credentials = base64.b64encode(
        f"{config.spotify_client_id}:{config.spotify_client_secret}".encode()
    ).decode()

    async with httpx.AsyncClient() as client:
        response = await client.post(
            SPOTIFY_TOKEN_URL,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "refresh_token",
                "refresh_token": app_state.refresh_token,
            },
        )

    if response.status_code != 200:
        _clear_session()
        raise AuthError(f"Token refresh failed: {response.text}")

    data = response.json()
    app_state.access_token = data["access_token"]
    app_state.token_expires_at = time.time() + data["expires_in"] - 60
    # Spotify may return a new refresh token
    if "refresh_token" in data:
        app_state.refresh_token = data["refresh_token"]

    log("INFO", "Spotify access token refreshed successfully")
    _save_tokens()
    return app_state.access_token


def _clear_session():
    """Clear all auth tokens from AppState."""
    app_state.access_token = None
    app_state.refresh_token = None
    app_state.token_expires_at = 0
