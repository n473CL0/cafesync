"""Spotify playback helpers — seek, pause, resume via Spotify Web API.

Routes:
  POST /playback/device  — register SDK device_id in AppState
  POST /playback/seek    — seek to position_ms
  POST /playback/pause   — pause playback
  POST /playback/resume  — resume playback
"""
import httpx
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from spotify.auth import AuthError, get_valid_token
from state import app_state, log

SPOTIFY_BASE = "https://api.spotify.com/v1/me/player"


class PlaybackError(Exception):
    """Raised when a Spotify playback API call returns a non-2xx status."""


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

async def seek(position_ms: int, token: str, device_id: str) -> None:
    """PUT /me/player/seek — seek to position_ms on device_id."""
    log("INFO", f"Seek: position_ms={position_ms}, device_id={device_id}")
    async with httpx.AsyncClient() as client:
        response = await client.put(
            f"{SPOTIFY_BASE}/seek",
            params={"position_ms": position_ms, "device_id": device_id},
            headers={"Authorization": f"Bearer {token}"},
        )
    if not (200 <= response.status_code < 300):
        log("ERROR", f"Seek failed: {response.status_code} {response.text}")
        raise PlaybackError(f"seek failed: {response.status_code} {response.text}")


async def pause(token: str, device_id: str) -> None:
    """PUT /me/player/pause — pause playback on device_id."""
    log("INFO", f"Pause: device_id={device_id}")
    async with httpx.AsyncClient() as client:
        response = await client.put(
            f"{SPOTIFY_BASE}/pause",
            params={"device_id": device_id},
            headers={"Authorization": f"Bearer {token}"},
        )
    if not (200 <= response.status_code < 300):
        log("ERROR", f"Pause failed: {response.status_code} {response.text}")
        raise PlaybackError(f"pause failed: {response.status_code} {response.text}")


async def play_track(uri: str, position_ms: int, token: str, device_id: str) -> None:
    """PUT /me/player/play — load a specific track URI and seek to position_ms."""
    log("INFO", f"Play track: uri={uri}, position_ms={position_ms}, device_id={device_id}")
    async with httpx.AsyncClient() as client:
        response = await client.put(
            f"{SPOTIFY_BASE}/play",
            params={"device_id": device_id},
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"uris": [uri], "position_ms": position_ms},
        )
    if not (200 <= response.status_code < 300):
        log("ERROR", f"Play track failed: {response.status_code} {response.text}")
        raise PlaybackError(f"play_track failed: {response.status_code} {response.text}")


async def resume(token: str, device_id: str) -> None:
    """PUT /me/player/play — resume playback on device_id."""
    log("INFO", f"Resume: device_id={device_id}")
    async with httpx.AsyncClient() as client:
        response = await client.put(
            f"{SPOTIFY_BASE}/play",
            params={"device_id": device_id},
            headers={"Authorization": f"Bearer {token}"},
        )
    if not (200 <= response.status_code < 300):
        log("ERROR", f"Resume failed: {response.status_code} {response.text}")
        raise PlaybackError(f"resume failed: {response.status_code} {response.text}")


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class DeviceBody(BaseModel):
    device_id: str


class PlayBody(BaseModel):
    uri: str
    position_ms: int


class SeekBody(BaseModel):
    position_ms: int


class AdjustBody(BaseModel):
    offset_ms: int


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/playback", tags=["playback"])


@router.post("/device")
async def register_device(body: DeviceBody):
    """Store the Spotify Web Playback SDK device_id in AppState."""
    app_state.device_id = body.device_id
    return {"ok": True}


@router.post("/play")
async def play_route(body: PlayBody):
    """Load a track URI and start playback at position_ms."""
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on play: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    device_id = app_state.device_id or ""
    try:
        await play_track(body.uri, body.position_ms, token, device_id)
    except PlaybackError as exc:
        log("ERROR", f"Playback error on play: {exc}")
        return JSONResponse(status_code=503, content={"error": "playback_error", "detail": str(exc)})

    app_state.playback_position_ms = body.position_ms
    app_state.status = "playback_started"
    return {"ok": True}


@router.post("/seek")
async def seek_route(body: SeekBody):
    """Seek to position_ms on the registered device."""
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on seek: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    device_id = app_state.device_id or ""
    try:
        await seek(body.position_ms, token, device_id)
    except PlaybackError as exc:
        log("ERROR", f"Playback error on seek: {exc}")
        return JSONResponse(status_code=503, content={"error": "playback_error", "detail": str(exc)})

    app_state.playback_position_ms = body.position_ms
    return {"ok": True}


@router.post("/pause")
async def pause_route():
    """Pause playback on the registered device."""
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on pause: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    device_id = app_state.device_id or ""
    try:
        await pause(token, device_id)
    except PlaybackError as exc:
        log("ERROR", f"Playback error on pause: {exc}")
        return JSONResponse(status_code=503, content={"error": "playback_error", "detail": str(exc)})

    return {"ok": True}


@router.post("/resume")
async def resume_route():
    """Resume playback on the registered device."""
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on resume: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    device_id = app_state.device_id or ""
    try:
        await resume(token, device_id)
    except PlaybackError as exc:
        log("ERROR", f"Playback error on resume: {exc}")
        return JSONResponse(status_code=503, content={"error": "playback_error", "detail": str(exc)})

    return {"ok": True}


@router.post("/adjust")
async def adjust_route(body: AdjustBody):
    """Apply a sync offset: seek to new position and accumulate sync_offset_ms."""
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on adjust: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    new_pos = app_state.playback_position_ms + body.offset_ms
    app_state.sync_offset_ms += body.offset_ms
    app_state.playback_position_ms = new_pos
    log("INFO", f"Manual Sync_Offset change: offset_ms={body.offset_ms}, new sync_offset_ms={app_state.sync_offset_ms}, seeking to {new_pos}ms")

    device_id = app_state.device_id or ""
    try:
        await seek(new_pos, token, device_id)
    except PlaybackError as exc:
        log("ERROR", f"Playback error on adjust/seek: {exc}")
        return JSONResponse(status_code=503, content={"error": "playback_error", "detail": str(exc)})

    return {
        "playback_position_ms": new_pos,
        "sync_offset_ms": app_state.sync_offset_ms,
    }
