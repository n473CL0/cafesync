"""Spotify track search with best-match heuristic.

Requirements: 4.1, 4.2, 4.4
"""
from difflib import SequenceMatcher

import httpx

from state import log

SPOTIFY_SEARCH_URL = "https://api.spotify.com/v1/search"
MIN_SCORE_THRESHOLD = 0.4


class TrackNotFoundError(Exception):
    """Raised when no candidate track exceeds the minimum match threshold."""


def _best_match(candidates: list[dict], title: str, artist: str) -> dict | None:
    """Return the candidate with the highest combined title+artist similarity score.

    Scores each candidate using SequenceMatcher on both title and artist fields,
    averages the two scores, and returns the best candidate only if its combined
    score exceeds MIN_SCORE_THRESHOLD. Returns None otherwise.
    """
    best_candidate = None
    best_score = -1.0

    for candidate in candidates:
        candidate_name = candidate.get("name", "")
        # Spotify tracks have a list of artists; use the first one for comparison
        candidate_artists = candidate.get("artists", [])
        candidate_artist = candidate_artists[0].get("name", "") if candidate_artists else ""

        title_score = SequenceMatcher(None, title.lower(), candidate_name.lower()).ratio()
        artist_score = SequenceMatcher(None, artist.lower(), candidate_artist.lower()).ratio()
        combined = (title_score + artist_score) / 2

        if combined > best_score:
            best_score = combined
            best_candidate = candidate

    if best_score >= MIN_SCORE_THRESHOLD and best_candidate is not None:
        return best_candidate
    return None


async def search_track(title: str, artist: str, token: str) -> dict:
    """Search Spotify for a track and return the best-matching result.

    Calls GET /v1/search with the title and artist, scores the top 10 results
    using the best-match heuristic, and returns the highest-scoring track dict
    containing: uri, name, artists, album, preview_url.

    Raises TrackNotFoundError if no candidate exceeds MIN_SCORE_THRESHOLD.
    """
    query = f"{title} {artist}"
    params = {"q": query, "type": "track", "limit": 10}
    headers = {"Authorization": f"Bearer {token}"}

    log("INFO", f"Spotify search query issued: '{query}'")
    async with httpx.AsyncClient() as client:
        response = await client.get(SPOTIFY_SEARCH_URL, params=params, headers=headers)

    response.raise_for_status()
    data = response.json()
    candidates = data.get("tracks", {}).get("items", [])

    match = _best_match(candidates, title, artist)
    if match is None:
        log("ERROR", f"Spotify search: no track found matching '{title}' by '{artist}'")
        raise TrackNotFoundError(f"No Spotify track found matching '{title}' by '{artist}'")

    selected_name = match.get("name", "")
    selected_artist = (match.get("artists") or [{}])[0].get("name", "")
    log("INFO", f"Selected Spotify track: '{selected_name}' by '{selected_artist}' (uri={match.get('uri')})")

    album = match.get("album") or {}
    images = album.get("images") or []
    album_art_url = images[0].get("url") if images else None
    artist_name = (match.get("artists") or [{}])[0].get("name", "")

    return {
        "uri": match.get("uri"),
        "title": match.get("name"),
        "artist": artist_name,
        "album_art_url": album_art_url,
        "preview_url": match.get("preview_url"),
    }
