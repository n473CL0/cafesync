# Implementation Plan: Cafe Sync

## Overview

Incremental build-out of the Python FastAPI backend and plain HTML/JS/CSS frontend. Each task wires into the previous one so there is no orphaned code. Tests are co-located with the feature they cover.

## Tasks

- [x] 1. Project scaffold and configuration
  - Create `cafe-sync/` directory structure matching the spec (all empty `__init__.py` files, `requirements.txt`, `.env.example`)
  - Implement `config.py`: load env vars into `Config` dataclass, raise `RuntimeError` with descriptive message if required Spotify vars are missing
  - Implement `state.py`: define `AppState` dataclass with all fields; expose module-level `app_state` singleton
  - Create `main.py`: FastAPI app factory, mount `static/` as `StaticFiles`, register placeholder routers
  - _Requirements: 11.1, 11.2, 11.3, 11.4_

  - [x] 1.1 Write unit tests for Config validation
    - Test missing required vars raise `RuntimeError` with descriptive message
    - Test default `audio_record_duration` of 8 seconds applied when env var absent
    - _Requirements: 11.2, 11.4_

- [x] 2. Audio capture
  - Implement `audio/capture.py`: `record_snippet(duration_seconds) -> bytes` using `sounddevice`, returns WAV bytes
  - Define `AudioCaptureError` and raise it when the device is unavailable
  - _Requirements: 1.1, 1.2, 1.3, 1.6_

  - [x] 2.1 Write unit tests for audio capture
    - Test `AudioCaptureError` raised when sounddevice raises `PortAudioError`
    - Test returned bytes are valid WAV (check header magic bytes)
    - _Requirements: 1.6_

- [x] 3. Recognizer interface and shazamio implementation
  - Implement `recognizer/base.py`: `RecognitionResult` TypedDict and abstract `Recognizer` class
  - Implement `recognizer/shazamio_recognizer.py`: wrap `shazamio.Shazam`, extract `offset_ms` from response fields, return `RecognitionResult`
  - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 3.1 Write unit tests for shazamio recognizer
    - Test `RecognitionResult` fields populated correctly from a mocked shazamio response
    - Test structured error returned when shazamio returns no match
    - _Requirements: 2.1, 2.4_

- [x] 4. Spotify authentication
  - Implement `spotify/auth.py`: `GET /auth/login` redirect, `GET /auth/callback` token exchange, `get_valid_token()` with refresh logic
  - Store tokens in `AppState`; clear session and surface `AuthError` on refresh failure
  - Register auth router in `main.py`
  - _Requirements: 3.1, 3.2, 3.3, 3.5, 3.6, 3.7_

  - [x] 4.1 Write unit tests for auth token refresh
    - Test `get_valid_token()` refreshes when token is expired
    - Test `AuthError` raised and session cleared when refresh request fails
    - _Requirements: 3.5, 3.6_

- [x] 5. Spotify track search
  - Implement `spotify/search.py`: `search_track(title, artist, token) -> dict` calling Spotify search API via `httpx`
  - Implement best-match heuristic using `difflib.SequenceMatcher`; return highest scorer above minimum threshold
  - _Requirements: 4.1, 4.2, 4.4_

  - [x] 5.1 Write property test for search best-match heuristic
    - **Property 1: Best-match score is always the highest among candidates**
    - **Validates: Requirements 4.2**

  - [x] 5.2 Write unit tests for search_track
    - Test correct candidate selected when title/artist match closely
    - Test structured error returned when no candidate exceeds threshold
    - _Requirements: 4.2, 4.4_

- [x] 6. Position estimation
  - Implement position estimation logic (in `main.py` route, helpers in recognizer module):
    1. Use `RecognitionResult.offset_ms` if present → confidence `"high"`
    2. Else download Spotify preview URL and cross-correlate with snippet using `numpy`/`scipy.signal.correlate` → confidence `"medium"` or `"low"`
    3. Else `position_ms = 0`, confidence `"fallback"`, `automatic = False`
  - Populate `AppState.position_estimate` with `{ms, confidence, automatic}`
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 6.1 Write property test for position estimation priority
    - **Property 2: When offset_ms is present, position estimate always equals offset_ms with confidence "high"**
    - **Validates: Requirements 6.2**

  - [x] 6.2 Write unit tests for cross-correlation fallback
    - Test fallback to `position_ms = 0` when no preview URL available
    - Test confidence level assigned based on correlation peak strength
    - _Requirements: 6.3, 6.4, 6.5_

- [x] 7. Spotify playback helpers and device registration
  - Implement `spotify/playback.py`: `seek`, `pause`, `resume` async helpers calling Spotify Web API via `httpx`
  - Register `POST /playback/device` route in `main.py` to store `device_id` in `AppState`
  - Register `POST /playback/seek`, `POST /playback/pause`, `POST /playback/resume` routes
  - _Requirements: 5.2, 5.4, 5.5_

  - [x] 7.1 Write unit tests for playback helpers
    - Test `seek` calls correct Spotify API endpoint with `position_ms` and `device_id`
    - Test `pause`/`resume` call correct endpoints
    - _Requirements: 5.4, 5.5_

- [x] 8. Listen routes and sync adjustment
  - Implement `POST /listen/start`: capture snippet → recognize → search → estimate position → update `AppState`; update `status` through `listening → identifying → matched`
  - Implement `POST /listen/stop`: abort in-progress capture, reset status
  - Implement `POST /listen/redetect`: re-capture + re-estimate without changing track; return `{position_estimate, diff_ms}`
  - Implement `POST /playback/adjust`: apply `offset_ms` to `playback_position_ms`, accumulate into `sync_offset_ms`, call `seek`
  - Implement `GET /track`: return current track info + position estimate from `AppState`
  - Implement `GET /auth/status`: return `{connected: bool}`
  - _Requirements: 1.1, 1.2, 1.4, 1.5, 2.5, 2.6, 4.3, 5.3, 6.6, 7.2, 7.3, 8.1, 8.2, 8.3, 8.5_

  - [x] 8.1 Write unit tests for /listen/start error paths
    - Test 503 returned when `AudioCaptureError` raised
    - Test 404 returned when recognition returns no match
    - Test 404 returned when Spotify search returns no result
    - _Requirements: 1.6, 2.6, 4.4_

  - [x] 8.2 Write unit tests for /playback/adjust
    - Test `sync_offset_ms` accumulates correctly across multiple calls
    - Test seek is called with the correct computed position
    - _Requirements: 7.2, 7.3_

- [x] 9. Logging and /logs endpoint
  - Implement `log(severity, message)` helper in `state.py`: append to `AppState.logs` (cap at 500), call Python `logging` module
  - Each entry: `{timestamp, severity, message}`
  - Instrument all key events listed in Requirement 10.1 with `log()` calls across all modules
  - Implement `GET /logs` route (with optional `since` query param) in `main.py`
  - _Requirements: 10.1, 10.2, 10.3, 10.4_

  - [x] 9.1 Write unit tests for log capping
    - Test that `AppState.logs` never exceeds 500 entries
    - Test `GET /logs?since=<timestamp>` returns only entries after the given timestamp
    - _Requirements: 10.3, 10.4_

- [x] 10. Checkpoint — backend complete
  - Ensure all tests pass: `pytest`
  - Verify `uvicorn main:app --reload` starts without errors given a valid `.env`
  - Ask the user if any questions arise before proceeding to the frontend.

- [x] 11. Frontend — base HTML structure and auth flow
  - Create `static/index.html`: title, description, Spotify login button, status indicator, all UI sections (hidden by default)
  - Create `static/style.css`: minimal styles for all sections and states
  - Create `static/app.js` skeleton: on page load call `GET /auth/status`; if disconnected show only login button; if connected initialize Spotify Web Playback SDK with token from `GET /auth/token`
  - On SDK `ready` event: `POST /playback/device` with `device_id`
  - _Requirements: 9.1, 9.2, 9.6, 3.4_

- [x] 12. Frontend — listening, recognition, and track display
  - Wire "Start Listening" button → `POST /listen/start`; show spinner, update status to `listening` then `identifying`
  - Wire "Stop Listening" button → `POST /listen/stop`
  - Poll `GET /track` every 1 second during active states; on `matched` status show track card (title, artist, album art, confidence)
  - Display `Position_Estimate` confidence and automatic/fallback mode
  - _Requirements: 1.4, 1.5, 2.5, 4.3, 6.7, 9.3, 9.4, 9.5_

- [x] 13. Frontend — playback controls and sync adjustment
  - Wire play button → `player.load(track_uri)` + `player.seek(position_ms)` via SDK; `POST /playback/device` already registered
  - Wire pause/resume buttons → `POST /playback/pause` / `POST /playback/resume`, relay to SDK
  - Render sync adjustment buttons: -1000ms, -500ms, -100ms, +100ms, +500ms, +1000ms
  - On adjustment button press → `POST /playback/adjust {offset_ms}` → on success call `player.seek(new_position_ms)` via SDK
  - Display current `playback_position_ms` and `sync_offset_ms`
  - _Requirements: 5.2, 5.3, 5.4, 5.5, 5.6, 7.1, 7.2, 7.4, 7.5, 9.7, 9.8, 9.9_

- [x] 14. Frontend — re-detect flow and error handling
  - Wire "Re-detect" button → `POST /listen/redetect`; on response show dismissible toast "audio appears ahead by ~N ms, applying in 3s" if `|diff_ms| > 0`; after 3s (or immediately if no diff) call `POST /playback/seek`; allow dismiss to cancel
  - Display error state with actionable message for all error scenarios (mic unavailable, no match, track not found, auth expired, SDK not ready)
  - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 9.11, 1.6, 2.6, 3.6, 4.4, 5.1_

- [x] 15. Frontend — Debug Panel
  - Add `<pre>` Debug Panel to `index.html`
  - In `app.js`: poll `GET /logs?since=<last_timestamp>` every 2 seconds; append new entries; auto-scroll to bottom
  - _Requirements: 9.10, 10.3_

- [x] 16. Final checkpoint — full integration
  - Ensure all tests pass: `pytest`
  - Manually verify happy path end-to-end: auth → listen → match → playback → sync adjust → re-detect
  - Ask the user if any questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation before moving to the next layer
- Property tests validate universal correctness properties; unit tests cover specific examples and edge cases
