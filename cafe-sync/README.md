# Cafe Sync

Hear venue music in sync through your headphones. The app listens to ambient audio via your laptop microphone, identifies the song with Shazam, loads it in Spotify, seeks to the right position, and lets you fine-tune sync in millisecond increments.

Requires **Spotify Premium**.

## Prerequisites

- Python 3.11+
- A microphone connected to your laptop
- A [Spotify Developer app](https://developer.spotify.com/dashboard) with the redirect URI `http://localhost:8000/auth/callback` added to the allowlist

## Setup

```bash
cd cafe-sync

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and fill in SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
```

## Run

```bash
uvicorn main:app --reload
```

> **Note:** Spotify tokens are persisted locally to `.spotify_tokens.json` after login and after each token refresh, so you won't need to re-authenticate on every server restart.

Open [http://localhost:8000](http://localhost:8000) in your browser.

## Usage

1. Click **Connect Spotify** and log in
2. Click **Start Listening** — the app records ~8 seconds of ambient audio
3. Once a track is identified, playback starts automatically at the estimated position
4. Use the **±100 / ±500 / ±1000 ms** buttons to fine-tune sync
5. Click **Re-detect** at any time to re-capture audio and refine the position estimate

## Run Tests

```bash
cd cafe-sync
pytest
```

## Configuration

All settings are in `.env` (see `.env.example`):

| Variable | Required | Default | Description |
|---|---|---|---|
| `SPOTIFY_CLIENT_ID` | yes | — | Spotify app client ID |
| `SPOTIFY_CLIENT_SECRET` | yes | — | Spotify app client secret |
| `SPOTIFY_REDIRECT_URI` | yes | — | Must match Spotify dashboard setting |
| `AUDIO_RECORD_DURATION` | no | `8` | Snippet length in seconds (5–10) |
| `RECOGNIZER_TYPE` | no | `shazamio` | Recognition backend |
