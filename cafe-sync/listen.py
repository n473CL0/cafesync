"""Listen routes — Requirements 1.1, 1.2, 1.4, 1.5, 2.5, 2.6, 4.3, 5.3, 6.6, 7.2, 7.3, 8.1, 8.2, 8.3, 8.5

Routes:
  POST /listen/start    — capture → recognize → search → estimate → update AppState
  POST /listen/stop     — reset status to idle
  POST /listen/redetect — re-capture + re-estimate, return diff_ms
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from audio.capture import AudioCaptureError, record_snippet
from config import load_config
from recognizer.base import RecognitionError
from recognizer.shazamio_recognizer import ShazamioRecognizer
from recognizer.position import estimate_position
from spotify.auth import AuthError, get_valid_token
from spotify.search import TrackNotFoundError, search_track
from state import app_state, log

# ---------------------------------------------------------------------------
# Recognizer singleton — instantiated based on config
# ---------------------------------------------------------------------------

_config = load_config()

if _config.recognizer_type == "shazamio":
    recognizer = ShazamioRecognizer()
else:
    recognizer = ShazamioRecognizer()

# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

router = APIRouter(prefix="/listen", tags=["listen"])


@router.post("/start")
async def listen_start():
    """Capture a snippet, identify the track, estimate position, update AppState."""
    # Auth
    try:
        token = await get_valid_token()
    except AuthError as exc:
        log("ERROR", f"Auth error on listen/start: {exc}")
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    # Step 1: record
    app_state.status = "listening"
    try:
        wav_bytes = record_snippet(_config.audio_record_duration)
    except AudioCaptureError as exc:
        log("ERROR", f"Audio capture failed: {exc}")
        return JSONResponse(status_code=503, content={"error": "audio_capture_failed", "detail": str(exc)})

    # Step 2: recognize
    app_state.status = "identifying"
    try:
        recognition_result = await recognizer.recognize(wav_bytes)
    except RecognitionError as exc:
        app_state.status = "error"
        log("ERROR", f"Recognition failed: {exc}")
        return JSONResponse(status_code=404, content={"error": "no_match", "detail": str(exc)})

    # Step 3: search Spotify
    try:
        track_info = await search_track(recognition_result["title"], recognition_result["artist"], token)
    except TrackNotFoundError as exc:
        app_state.status = "error"
        log("ERROR", f"Spotify track not found: {exc}")
        return JSONResponse(status_code=404, content={"error": "track_not_found", "detail": str(exc)})

    # Step 4: estimate position
    position_estimate = await estimate_position(recognition_result, track_info, wav_bytes)

    # Step 5: update state
    app_state.status = "matched"
    app_state.current_track_uri = track_info.get("uri")
    app_state.current_track_info = track_info
    app_state.position_estimate = position_estimate
    log("INFO", f"Playback start time: position_estimate={position_estimate.get('ms')}ms, confidence={position_estimate.get('confidence')}")

    return {
        "status": "matched",
        "track": track_info,
        "position_estimate": position_estimate,
    }


@router.post("/stop")
async def listen_stop():
    """Reset status to idle."""
    app_state.status = "idle"
    return {"ok": True}


@router.post("/redetect")
async def listen_redetect():
    """Re-capture and re-estimate position using the existing track info."""
    # Auth
    try:
        token = await get_valid_token()  # noqa: F841 — kept for consistency / future use
    except AuthError as exc:
        return JSONResponse(status_code=401, content={"error": "auth_error", "detail": str(exc)})

    # Capture new snippet
    try:
        wav_bytes = record_snippet(_config.audio_record_duration)
    except AudioCaptureError as exc:
        return JSONResponse(status_code=503, content={"error": "audio_capture_failed", "detail": str(exc)})

    # Re-recognize
    try:
        recognition_result = await recognizer.recognize(wav_bytes)
    except RecognitionError as exc:
        return JSONResponse(status_code=404, content={"error": "no_match", "detail": str(exc)})

    # Re-estimate using existing track info (no new search)
    track_info = app_state.current_track_info or {}
    new_estimate = await estimate_position(recognition_result, track_info, wav_bytes)

    # Compute diff
    new_position_ms = new_estimate.get("ms", 0)
    diff_ms = new_position_ms - app_state.playback_position_ms

    # Update state
    app_state.position_estimate = new_estimate

    return {"position_estimate": new_estimate, "diff_ms": diff_ms}
