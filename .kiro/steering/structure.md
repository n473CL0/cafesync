# Project Structure

Cafe Sync is a single-repo project with a Python backend and a static frontend served by FastAPI.

```
cafe-sync/
├── main.py                  # FastAPI app entry point, route registration
├── config.py                # Env var loading and validation
├── requirements.txt
├── .env.example             # All supported env vars with placeholder values
├── .env                     # Local secrets (never committed)
│
├── recognizer/
│   ├── base.py              # Abstract Recognizer interface
│   └── shazamio_recognizer.py  # Default concrete implementation
│
├── spotify/
│   ├── auth.py              # OAuth 2.0 Authorization Code flow
│   ├── search.py            # Track search and best-match heuristic
│   └── playback.py          # Seek, pause, resume endpoints
│
├── audio/
│   └── capture.py           # Microphone snippet recording
│
├── static/                  # Frontend (served by FastAPI)
│   ├── index.html
│   ├── app.js               # Spotify Web Playback SDK + UI logic
│   └── style.css
│
└── tests/
    └── ...                  # pytest test files
```

## Key Conventions

- The `Recognizer` interface lives in `recognizer/base.py` — all concrete recognizers implement it. Swapping recognizers requires only a config change.
- Routes are thin — business logic lives in the relevant module (`audio/`, `spotify/`, `recognizer/`), not in `main.py`.
- The frontend is plain HTML/JS with no build step. Keep it simple.
- All state (auth tokens, current track, sync offset) is held server-side in FastAPI session/in-memory state — this is a local prototype, not a distributed system.
- Log entries always include timestamp, severity, and message. The backend exposes a `/logs` endpoint for the frontend Debug Panel to poll.
