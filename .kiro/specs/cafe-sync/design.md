# Design Document — Cafe Sync

## Overview

Cafe Sync is a single-machine prototype. A Python FastAPI backend handles all business logic and serves a static HTML/JS/CSS frontend. The frontend uses the Spotify Web Playback SDK for in-browser audio playback. All state is in-memory on the backend; there is no database.

---

## Architecture

```
Browser (Frontend)
  ├── index.html / style.css / app.js
  ├── Spotify Web Playback SDK  ← controls audio output
  └── polls /logs, calls REST endpoints on Backend

FastAPI Backend
  ├── main.py              ← route registration, app factory
  ├── config.py            ← env var loading + validation
  ├── audio/capture.py     ← sounddevice microphone recording
  ├── recognizer/
  │   ├── base.py          ← abstract Recognizer interface
  │   └── shazamio_recognizer.py
  ├── spotify/
  │   ├── auth.py          ← OAuth 2.0 Authorization Code flow
  │   ├── search.py        ← track search + best-match heuristic
  │   └── playback.py      ← seek / pause / resume helpers
  └── state.py             ← single in-memory AppState object
```

---

## Component Design

### config.py

Loads and validates environment variables at startup. Raises a descriptive `RuntimeError` (logged before exit) if any required variable is missing.

```python
@dataclass
class Config:
    spotify_client_id: str
    spotify_client_secret: str
    spotify_redirect_uri: str
    audio_record_duration: int = 8   # seconds, default per spec
    recognizer_type: str = "shazamio"
    # recognizer-specific extras loaded as dict
```

### state.py

Single `AppState` instance imported by all route modules. Holds:

```python
@dataclass
class AppState:
    status: str = "idle"           # Status enum values
    access_token: str | None = None
    refresh_token: str | None = None
    token_expires_at: float = 0    # unix timestamp
    current_track_uri: str | None = None
    current_track_info: dict | None = None
    position_estimate: dict | None = None  # {ms, confidence, automatic}
    sync_offset_ms: int = 0
    playback_position_ms: int = 0
    logs: list[dict] = field(default_factory=list)  # capped at 500 entries
```

A module-level `app_state = AppState()` is the single source of truth.

### audio/capture.py

Uses `sounddevice` to record from the default input device.

```python
def record_snippet(duration_seconds: int) -> bytes:
    """Records PCM audio, returns WAV bytes."""
```

Raises `AudioCaptureError` if the device is unavailable.

### recognizer/base.py

```python
class RecognitionResult(TypedDict):
    title: str
    artist: str
    album: str | None
    confidence: float | None
    offset_ms: int | None      # position hint from recognizer
    metadata: dict

class Recognizer(ABC):
    @abstractmethod
    async def recognize(self, audio_bytes: bytes) -> RecognitionResult: ...
```

### recognizer/shazamio_recognizer.py

Wraps `shazamio.Shazam`. Extracts `offset_ms` from the shazamio response's `timeskew` / `offset` fields where available.

### spotify/auth.py

Implements the Authorization Code flow:
- `GET /auth/login` → redirects to Spotify authorize URL with `code` scope set (`streaming user-read-playback-state user-modify-playback-state user-read-email user-read-private`)
- `GET /auth/callback` → exchanges code for tokens, stores in `AppState`, redirects to `/`; accepts optional `error` param from Spotify (e.g. when user denies authorization)
- `async def get_valid_token()` → checks expiry, refreshes if needed, raises `AuthError` on failure

### spotify/search.py

```python
async def search_track(title: str, artist: str, token: str) -> dict:
    """Calls Spotify search API, returns best-match track object."""
```

Best-match heuristic: score candidates by normalized title + artist string similarity (using `difflib.SequenceMatcher`), return highest scorer above a minimum threshold.

### spotify/playback.py

Thin helpers that call the Spotify Web API (not the SDK — the SDK runs in the browser):
- `async def seek(position_ms: int, token: str, device_id: str)` → `PUT /me/player/seek`
- `async def pause(token: str, device_id: str)` → `PUT /me/player/pause`
- `async def resume(token: str, device_id: str)` → `PUT /me/player/play`

The `device_id` is the Web Playback SDK device ID sent from the frontend after SDK initialization.

### Position Estimation (in main.py route, logic in recognizer module)

Priority order:
1. If `RecognitionResult.offset_ms` is set → use it, confidence = `"high"`
2. Else if Spotify preview URL available → download preview, cross-correlate with snippet using `numpy`/`scipy.signal.correlate`, derive offset; confidence = `"medium"` or `"low"` based on correlation peak strength
3. Else → `position_ms = 0`, confidence = `"fallback"`, `automatic = False`

### Logging

A `log(severity, message)` helper appends to `AppState.logs` (capped at 500) and also calls Python's `logging` module for console output. Each entry: `{timestamp, severity, message}`.

---

## API Routes

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Serve `index.html` |
| GET | `/auth/login` | Redirect to Spotify OAuth |
| GET | `/auth/callback` | Handle OAuth callback |
| GET | `/auth/status` | Return `{connected: bool}` |
| POST | `/listen/start` | Capture snippet + recognize + estimate position |
| POST | `/listen/stop` | Abort in-progress capture |
| POST | `/listen/redetect` | Re-capture + refine position estimate |
| GET | `/track` | Return current track info + position estimate |
| POST | `/playback/seek` | `{position_ms}` → seek via Spotify API |
| POST | `/playback/pause` | Pause via Spotify API |
| POST | `/playback/resume` | Resume via Spotify API |
| POST | `/playback/adjust` | `{offset_ms}` → apply sync adjustment |
| POST | `/playback/device` | `{device_id}` → register SDK device ID |
| GET | `/logs` | Return recent log entries |

All endpoints return JSON. Errors use a consistent shape: `{error: str, detail: str}`.

---

## Frontend Design (app.js)

### Initialization sequence
1. Page load → call `GET /auth/status`
2. If disconnected → show only Spotify login button, hide all other controls
3. If connected → initialize Spotify Web Playback SDK with token from `GET /auth/token`
4. On SDK `ready` event → `POST /playback/device` with `device_id`

### State machine (mirrors backend Status)
The frontend reflects `AppState.status` polled via `GET /track` every 1 second during active states. UI sections are shown/hidden based on status:

| Status | Visible controls |
|--------|-----------------|
| `idle` | Start Listening |
| `listening` | Stop Listening, spinner |
| `identifying` | Spinner |
| `matched` | Track card, playback controls |
| `playback_started` | Track card, sync controls, Re-detect |
| `sync_adjustment_active` | All playback + sync controls |
| `error` | Error message + retry action |

### Sync adjustment flow
- User presses an offset button → `POST /playback/adjust {offset_ms}` → backend seeks and updates `sync_offset_ms`
- Frontend calls `player.seek(position_ms)` on the SDK after backend confirms

### Re-detect flow
- `POST /listen/redetect` → backend returns `{position_estimate, diff_ms}`
- If `|diff_ms| > 0`: show dismissible toast "audio appears ahead by ~N ms, applying in 3s"
- After 3s (or immediately if no diff): `POST /playback/seek` with new position

### Debug Panel
Polls `GET /logs?since=<last_timestamp>` every 2 seconds, appends new entries to a `<pre>` element, auto-scrolls to bottom.

---

## Data Flow — Happy Path

```
User clicks "Start Listening"
  → POST /listen/start
  → audio/capture.py records snippet (WAV bytes)
  → recognizer.recognize(wav_bytes) → RecognitionResult
  → spotify/search.py finds best track → track URI + preview URL
  → position estimation → Position_Estimate
  → AppState updated: status=matched, current_track_uri, position_estimate
  → Frontend polls /track, displays track card
  → User clicks Play
  → Frontend SDK player.load(track_uri) + player.seek(position_ms)
  → POST /playback/device already registered device_id
  → AppState: status=playback_started
  → User presses +100ms
  → POST /playback/adjust {offset_ms: 100}
  → Backend: new_pos = playback_position_ms + 100, sync_offset_ms += 100
  → POST /playback/seek {position_ms: new_pos}
  → Frontend SDK player.seek(new_pos)
```

---

## Error Handling

| Scenario | Backend response | Frontend action |
|----------|-----------------|-----------------|
| Mic unavailable | 503 `{error: "audio_capture_failed"}` | Status → error, show message |
| Recognition no match | 404 `{error: "no_match"}` | Status → error, offer retry |
| Spotify search no result | 404 `{error: "track_not_found"}` | Status → error, show message |
| Token expired, refresh fails | 401 `{error: "auth_expired"}` | Show reconnect prompt |
| SDK not ready | — | Disable playback controls, show "SDK not ready" |

---

## Key Dependencies

```
fastapi
uvicorn[standard]
python-dotenv
sounddevice
numpy
scipy
shazamio
httpx          # async HTTP for Spotify API calls
```
