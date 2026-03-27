# Tech Stack

## Backend
- **Language**: Python
- **Framework**: FastAPI
- **Audio capture**: system microphone (default device)
- **Song recognition**: shazamio (pluggable — swap via config without code changes)
- **Spotify integration**: Spotify OAuth 2.0 Authorization Code flow + Spotify Web API
- **Config**: environment variables via `.env` file (see `.env.example`)

## Frontend
- **Stack**: Plain HTML / CSS / JavaScript (no build step, served by FastAPI)
- **Spotify playback**: Spotify Web Playback SDK (requires Spotify Premium)

## Configuration
All secrets and tunable values are loaded from environment variables:
- `SPOTIFY_CLIENT_ID`
- `SPOTIFY_CLIENT_SECRET`
- `SPOTIFY_REDIRECT_URI`
- `AUDIO_RECORD_DURATION` (default: 8 seconds)
- Any recognizer-specific API keys

The backend refuses to start if required Spotify vars are missing.

## Common Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and fill in env vars
cp .env.example .env

# Run the backend (dev)
uvicorn main:app --reload

# Run tests
pytest
```
