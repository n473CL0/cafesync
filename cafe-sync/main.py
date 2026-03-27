from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.routing import APIRouter
from fastapi.staticfiles import StaticFiles

from config import load_config
from listen import router as listen_router
from spotify.auth import router as auth_router
from spotify.playback import router as playback_router
from state import app_state

# Validate config at startup — raises RuntimeError with descriptive message if vars missing
config = load_config()

app = FastAPI(title="Cafe Sync")

# Mount static frontend assets
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

track_router = APIRouter(prefix="/track", tags=["track"])
logs_router = APIRouter(prefix="/logs", tags=["logs"])

app.include_router(auth_router)
app.include_router(listen_router)
app.include_router(playback_router)


# ---------------------------------------------------------------------------
# Track route
# ---------------------------------------------------------------------------

@track_router.get("")
async def get_track():
    """Return current track info and position estimate from AppState."""
    return {
        "status": app_state.status,
        "track": app_state.current_track_info,
        "position_estimate": app_state.position_estimate,
    }


# ---------------------------------------------------------------------------
# Logs route
# ---------------------------------------------------------------------------

@logs_router.get("")
async def get_logs(since: Optional[str] = Query(default=None)):
    """Return log entries, optionally filtered to those after `since` (ISO timestamp)."""
    entries = app_state.logs
    if since:
        entries = [e for e in entries if e["timestamp"] > since]
    return {"logs": entries}


app.include_router(track_router)
app.include_router(logs_router)


# ---------------------------------------------------------------------------
# Root — serve the SPA
# ---------------------------------------------------------------------------

@app.get("/")
async def index():
    return FileResponse(str(static_dir / "index.html"))
