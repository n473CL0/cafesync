# Requirements Document

## Introduction

Cafe Sync is a local desktop/laptop prototype application that helps a user hear venue music more clearly through headphones. The app listens to ambient audio from the laptop microphone, identifies the currently playing song, loads it in Spotify, seeks to approximately the correct playback position, and lets the user fine-tune synchronization in millisecond increments.

The system is a rapid prototype optimized for local use. It is composed of a Python backend (FastAPI) and a browser-based frontend (HTML/CSS/JavaScript) using the Spotify Web Playback SDK.

## Glossary

- **App**: The Cafe Sync application as a whole.
- **Backend**: The Python FastAPI server that handles audio capture, song recognition, Spotify auth/search, and state management.
- **Frontend**: The local browser-based UI served by the Backend.
- **Microphone**: The default system microphone on the user's laptop.
- **Snippet**: A short audio recording (5–10 seconds) captured from the Microphone.
- **Recognizer**: The pluggable software component that identifies a song from a Snippet.
- **Recognition_Result**: The structured output of the Recognizer, containing title, artist, album, confidence score, and metadata.
- **Spotify_Client**: The Spotify Web Playback SDK instance running in the Frontend.
- **Playback_Position**: The current position within a Spotify track, expressed in milliseconds.
- **Sync_Offset**: The cumulative user-applied adjustment to Playback_Position, expressed in milliseconds.
- **Position_Estimate**: The Backend's best estimate of where the venue audio is within the track, expressed in milliseconds, along with a confidence level and whether it is automatic or fallback.
- **Status**: The current operational state of the App, one of: idle, listening, identifying, matched, playback_started, sync_adjustment_active, error.
- **Debug_Panel**: A scrolling log panel in the Frontend that displays diagnostic messages.
- **Config**: Application configuration loaded from environment variables.

---

## Requirements

### Requirement 1: Audio Capture

**User Story:** As a user, I want the app to capture audio from my laptop microphone, so that it can identify the song currently playing in the venue.

#### Acceptance Criteria

1. THE Backend SHALL expose a "Start Listening" action that begins capturing audio from the default system Microphone.
2. THE Backend SHALL expose a "Stop Listening" action that halts audio capture.
3. WHEN audio capture begins, THE Backend SHALL record a Snippet of configurable duration between 5 and 10 seconds.
4. WHEN audio capture is active, THE Frontend SHALL display the Status as "listening".
5. WHEN audio capture completes and recognition begins, THE Frontend SHALL display the Status as "identifying".
6. IF the Microphone is unavailable or access is denied, THEN THE Backend SHALL return an error response and THE Frontend SHALL display the Status as "error" with an actionable message.

---

### Requirement 2: Song Recognition

**User Story:** As a user, I want the app to identify the song playing in the venue from the captured audio, so that I can load the same track in Spotify.

#### Acceptance Criteria

1. THE Recognizer SHALL implement a common interface that accepts a Snippet and returns a Recognition_Result containing: title, artist, album (if available), confidence score (if available), and metadata useful for Spotify search.
2. THE Backend SHALL use shazamio as the default concrete Recognizer implementation.
3. WHERE an alternative recognizer is configured, THE Backend SHALL use the configured Recognizer in place of the default without requiring code changes outside of configuration.
4. WHEN a Snippet is processed, THE Recognizer SHALL return a Recognition_Result or a structured error if recognition fails.
5. WHEN recognition succeeds, THE Frontend SHALL display the Status as "matched" and show the Recognition_Result.
6. IF recognition fails or returns no match, THEN THE Backend SHALL return a structured error and THE Frontend SHALL display the Status as "error" with an actionable message.

---

### Requirement 3: Spotify Authentication

**User Story:** As a user, I want to log in with my own Spotify account, so that the app can control playback on my behalf.

#### Acceptance Criteria

1. THE Backend SHALL implement the Spotify OAuth 2.0 Authorization Code flow using the configured Spotify client ID and redirect URI from Config.
2. WHEN the user initiates Spotify login, THE Backend SHALL redirect the user's browser to the Spotify authorization page.
3. WHEN Spotify redirects back with an authorization code, THE Backend SHALL exchange it for an access token and store it in server-side session state.
4. THE Frontend SHALL display the Spotify connection status as connected or disconnected.
5. IF the Spotify access token is expired, THEN THE Backend SHALL attempt to refresh it using the stored refresh token before making further Spotify API calls.
6. IF token refresh fails, THEN THE Backend SHALL clear the session and THE Frontend SHALL display the Spotify connection status as disconnected with an actionable message.
7. THE Backend SHALL store Spotify tokens in server-side in-memory state only; tokens are not persisted to disk and will be lost on server restart, requiring the user to re-authenticate.

---

### Requirement 4: Spotify Track Search

**User Story:** As a user, I want the app to find the recognized song on Spotify, so that I can play it through my account.

#### Acceptance Criteria

1. WHEN a Recognition_Result is available, THE Backend SHALL search the Spotify catalog using the title and artist from the Recognition_Result.
2. THE Backend SHALL select the best matching track from search results using a heuristic based on title and artist similarity.
3. THE Frontend SHALL display the search results and the selected track, including track title, artist, and album art where available.
4. IF no matching track is found on Spotify, THEN THE Backend SHALL return a structured error and THE Frontend SHALL display the Status as "error" with an actionable message.

---

### Requirement 5: Spotify Playback Control

**User Story:** As a user, I want the app to start playing the identified track on Spotify and control playback, so that I can hear the song through my headphones.

#### Acceptance Criteria

1. THE Spotify_Client SHALL require a Spotify Premium account to enable playback control via the Web Playback SDK.
2. WHEN a track is selected, THE Backend SHALL provide the Spotify track URI to the Frontend; THE Frontend's Spotify_Client (Web Playback SDK) SHALL initiate playback using that URI.
3. WHEN playback starts, THE Frontend SHALL display the Status as "playback_started".
4. THE Backend SHALL expose a seek endpoint that accepts a Playback_Position in milliseconds; THE Frontend SHALL call this endpoint and then instruct the Spotify_Client to seek to the specified position via the Web Playback SDK.
5. THE Backend SHALL expose pause and resume endpoints; THE Frontend SHALL call these endpoints and relay the commands to the Spotify_Client via the Web Playback SDK.
6. WHEN playback is active, THE Frontend SHALL display the current Playback_Position in milliseconds.

---

### Requirement 6: Rough Playback Position Estimation

**User Story:** As a user, I want the app to estimate where in the track the venue is currently playing, so that my headphone audio starts roughly in sync without manual effort.

#### Acceptance Criteria

1. THE Backend SHALL compute a Position_Estimate after a Recognition_Result is obtained, before starting playback.
2. WHEN the Recognizer metadata contains an offset value, THE Backend SHALL use that offset as the Position_Estimate with automatic confidence.
3. WHEN no offset is available from the Recognizer but a Spotify 30-second preview URL is available for the matched track, THE Backend SHALL estimate the Position_Estimate by aligning the captured Snippet against that preview as a reference segment using a best-effort audio correlation heuristic.
4. IF neither offset metadata nor a usable reference segment is available, THEN THE Backend SHALL set the Position_Estimate to zero milliseconds with fallback confidence.
5. THE Position_Estimate SHALL include: estimated position in milliseconds, confidence level (high, medium, low, or fallback), and a flag indicating whether the estimate is automatic or fallback.
6. WHEN playback begins, THE Backend SHALL seek to the Playback_Position indicated by the Position_Estimate.
7. THE Frontend SHALL display the Position_Estimate including its confidence level and automatic/fallback status.

---

### Requirement 7: Sync Adjustment

**User Story:** As a user, I want to fine-tune the playback position in small increments, so that I can align the Spotify audio precisely with the venue audio I hear.

#### Acceptance Criteria

1. THE Frontend SHALL provide sync adjustment buttons for the following offsets: -1000ms, -500ms, -100ms, +100ms, +500ms, +1000ms.
2. WHEN a sync adjustment button is pressed, THE Backend SHALL apply the selected offset to the current Playback_Position and seek to the resulting position.
3. THE Backend SHALL accumulate all applied adjustments into the Sync_Offset.
4. THE Frontend SHALL display the current Sync_Offset in milliseconds at all times during sync_adjustment_active Status.
5. WHEN sync adjustment is active, THE Frontend SHALL display the Status as "sync_adjustment_active".

---

### Requirement 8: Sync Refinement (Re-detect)

**User Story:** As a user, I want to re-capture audio and refine the sync estimate without restarting the full flow, so that I can improve alignment after initial playback starts.

#### Acceptance Criteria

1. THE Frontend SHALL provide a "Re-detect" or "Refine Sync" action that is available while a track is playing.
2. WHEN the Re-detect action is triggered, THE Backend SHALL capture a new Snippet and attempt to compute an improved Position_Estimate without changing the currently selected Spotify track.
3. WHEN a refined Position_Estimate is computed, THE Backend SHALL seek to the updated Playback_Position and update the displayed Position_Estimate.
4. WHERE the refined estimate indicates a difference from the current Playback_Position, THE Frontend SHALL display a hint such as "audio appears ahead by ~N ms" and automatically apply the adjustment after a 3-second delay; the user may dismiss the hint to cancel the adjustment before it is applied.
5. IF re-detection fails to produce a usable estimate, THEN THE Backend SHALL retain the current Playback_Position and THE Frontend SHALL display an informational message without changing Status.

---

### Requirement 9: User Interface

**User Story:** As a user, I want a minimal, clear UI, so that I can operate the app without confusion.

#### Acceptance Criteria

1. THE Frontend SHALL display a main title and a short description of the App.
2. WHEN the user has not yet authenticated with Spotify, THE Frontend SHALL display only the Spotify login control and a prompt instructing the user to connect their Spotify account; all other controls SHALL be disabled or hidden until authentication is complete.
3. THE Frontend SHALL include a microphone/listening panel with Start Listening and Stop Listening controls.
4. THE Frontend SHALL include a current Status indicator that reflects the current Status at all times.
5. THE Frontend SHALL include a recognized song information card showing: title, artist, album art (if available), and confidence score.
6. THE Frontend SHALL include a Spotify connection status indicator and a login control.
7. THE Frontend SHALL include playback controls: play, pause, and resume.
8. THE Frontend SHALL include sync adjustment controls as specified in Requirement 7.
9. THE Frontend SHALL display: current Playback_Position in milliseconds, current Sync_Offset in milliseconds, and the Position_Estimate confidence and mode (automatic or fallback).
10. THE Frontend SHALL include a Debug_Panel that displays a scrolling log of diagnostic messages.
11. IF an error occurs, THEN THE Frontend SHALL display the error state with an actionable message that describes a corrective action.

---

### Requirement 10: Logging and Diagnostics

**User Story:** As a developer, I want comprehensive logs of all key events, so that I can diagnose issues during prototype use.

#### Acceptance Criteria

1. THE Backend SHALL log the following events: Snippet capture start and end, recognition attempt start, Recognition_Result received, Spotify search query issued, selected Spotify track, playback start time, seek timestamps, manual Sync_Offset changes, and all errors.
2. THE Backend SHALL write log output to the console.
3. THE Backend SHALL expose a log endpoint that the Frontend can poll to retrieve recent log entries for display in the Debug_Panel.
4. WHEN a log entry is created, THE Backend SHALL include a timestamp, severity level, and message.

---

### Requirement 11: Configuration

**User Story:** As a developer, I want all secrets and tunable parameters to be managed via environment variables, so that the app is easy to configure locally without modifying code.

#### Acceptance Criteria

1. THE Config SHALL load the following values from environment variables: Spotify client ID, Spotify client secret, Spotify redirect URI, audio recording duration (seconds), and any recognizer-specific API keys or settings.
2. THE Backend SHALL refuse to start if required Config values (Spotify client ID, Spotify client secret, Spotify redirect URI) are absent, and SHALL log a descriptive error message.
3. THE App repository SHALL include a `.env.example` file listing all supported environment variables with placeholder values and inline comments.
4. THE Config SHALL apply a default audio recording duration of 8 seconds when the environment variable is not set.
