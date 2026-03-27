# Cafe Sync — Product Overview

Cafe Sync is a local desktop/laptop prototype app that helps a user hear venue music more clearly through headphones.

## Core Flow

1. User clicks "Start Listening" — the app captures a short audio snippet from the laptop microphone
2. The snippet is sent to a song recognizer (default: shazamio) to identify the track
3. The identified track is searched on Spotify and loaded via the Spotify Web Playback SDK
4. Playback seeks to the estimated position in the track (based on recognizer metadata or audio alignment)
5. The user fine-tunes sync in millisecond increments via adjustment buttons
6. A "Re-detect" action allows re-capturing audio to refine sync without restarting the full flow

## Key Concepts

- **Snippet**: 5–10 second audio recording from the system microphone
- **Recognizer**: Pluggable component that identifies a song from a snippet (default: shazamio)
- **Position_Estimate**: Best-guess playback position in ms, with confidence level (high/medium/low/fallback)
- **Sync_Offset**: Cumulative user-applied ms adjustment to playback position
- **Status**: App state — idle, listening, identifying, matched, playback_started, sync_adjustment_active, error

## Constraints

- Local prototype only — not designed for multi-user or cloud deployment
- Requires Spotify Premium for Web Playback SDK control
- All secrets and config via environment variables (never hardcoded)
