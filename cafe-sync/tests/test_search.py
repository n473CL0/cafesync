"""Tests for spotify/search.py — Requirements 4.1, 4.2, 4.4

Includes:
  - Property test (Task 5.1): best-match score is always the highest among candidates
  - Unit tests (Task 5.2): correct candidate selection and TrackNotFoundError
"""
from difflib import SequenceMatcher
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from spotify.search import MIN_SCORE_THRESHOLD, TrackNotFoundError, _best_match, search_track


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_candidate(name: str, artist_name: str) -> dict:
    """Build a minimal Spotify-shaped track dict (raw Spotify API shape used internally by _best_match)."""
    return {
        "uri": f"spotify:track:{name}",
        "name": name,
        "artists": [{"name": artist_name}],
        "album": {"name": "Test Album", "images": []},
        "preview_url": None,
    }


def _score(title: str, artist: str, candidate: dict) -> float:
    candidate_name = candidate.get("name", "")
    candidate_artists = candidate.get("artists", [])
    candidate_artist = candidate_artists[0].get("name", "") if candidate_artists else ""
    title_score = SequenceMatcher(None, title.lower(), candidate_name.lower()).ratio()
    artist_score = SequenceMatcher(None, artist.lower(), candidate_artist.lower()).ratio()
    return (title_score + artist_score) / 2


# ---------------------------------------------------------------------------
# Task 5.1 — Property test: best-match score is always the highest
# Validates: Requirements 4.2
# ---------------------------------------------------------------------------

# Strategy: generate a non-empty list of (name, artist) pairs as candidates
_track_text = st.text(min_size=1, max_size=30, alphabet=st.characters(whitelist_categories=("L", "N", "Zs")))
_candidate_strategy = st.lists(
    st.tuples(_track_text, _track_text),
    min_size=1,
    max_size=15,
)


@given(
    title=_track_text,
    artist=_track_text,
    raw_candidates=_candidate_strategy,
)
@settings(max_examples=200)
def test_best_match_returns_highest_scoring_candidate(title, artist, raw_candidates):
    """**Property 1: Best-match score is always the highest among candidates**

    Validates: Requirements 4.2

    For any list of candidates, _best_match either returns None (all below threshold)
    or returns the candidate whose combined score is strictly the highest.
    """
    candidates = [_make_candidate(name, art) for name, art in raw_candidates]
    result = _best_match(candidates, title, artist)

    if result is None:
        # All candidates must be below the threshold
        for c in candidates:
            assert _score(title, artist, c) < MIN_SCORE_THRESHOLD
    else:
        result_score = _score(title, artist, result)
        # The returned candidate's score must be >= threshold
        assert result_score >= MIN_SCORE_THRESHOLD
        # No other candidate may have a strictly higher score
        for c in candidates:
            assert _score(title, artist, c) <= result_score


# ---------------------------------------------------------------------------
# Task 5.2 — Unit tests for search_track
# Requirements: 4.2, 4.4
# ---------------------------------------------------------------------------

def _make_search_response(items: list[dict]) -> MagicMock:
    """Build a mock httpx response for a Spotify search result."""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"tracks": {"items": items}}
    mock_resp.raise_for_status = MagicMock()
    return mock_resp


def _make_mock_client(response: MagicMock) -> AsyncMock:
    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=response)
    return mock_client


@pytest.mark.asyncio
async def test_search_track_returns_best_matching_candidate():
    """Correct candidate is selected when title/artist match closely (Req 4.2)."""
    candidates = [
        _make_candidate("Bohemian Rhapsody", "Queen"),
        _make_candidate("We Will Rock You", "Queen"),
        _make_candidate("Stairway to Heaven", "Led Zeppelin"),
    ]
    mock_resp = _make_search_response(candidates)
    mock_client = _make_mock_client(mock_resp)

    with patch("spotify.search.httpx.AsyncClient", return_value=mock_client):
        result = await search_track("Bohemian Rhapsody", "Queen", "fake_token")

    assert result["title"] == "Bohemian Rhapsody"
    assert result["artist"] == "Queen"
    assert result["uri"] == "spotify:track:Bohemian Rhapsody"


@pytest.mark.asyncio
async def test_search_track_raises_when_no_candidate_exceeds_threshold():
    """TrackNotFoundError raised when no candidate exceeds MIN_SCORE_THRESHOLD (Req 4.4)."""
    # Candidates that are completely unrelated to the query
    candidates = [
        _make_candidate("zzzzzzzzz", "xxxxxxxxx"),
        _make_candidate("aaaaaaaaa", "bbbbbbbbb"),
    ]
    mock_resp = _make_search_response(candidates)
    mock_client = _make_mock_client(mock_resp)

    with patch("spotify.search.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(TrackNotFoundError):
            await search_track("Bohemian Rhapsody", "Queen", "fake_token")


@pytest.mark.asyncio
async def test_search_track_raises_when_results_empty():
    """TrackNotFoundError raised when Spotify returns an empty items list (Req 4.4)."""
    mock_resp = _make_search_response([])
    mock_client = _make_mock_client(mock_resp)

    with patch("spotify.search.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(TrackNotFoundError):
            await search_track("Any Song", "Any Artist", "fake_token")


@pytest.mark.asyncio
async def test_search_track_result_contains_expected_fields():
    """Returned dict contains uri, name, artists, album, preview_url."""
    candidates = [_make_candidate("Shape of You", "Ed Sheeran")]
    candidates[0]["preview_url"] = "https://preview.example.com/track"
    candidates[0]["album"] = {"name": "Divide", "images": [{"url": "https://img.example.com/art.jpg"}]}
    mock_resp = _make_search_response(candidates)
    mock_client = _make_mock_client(mock_resp)

    with patch("spotify.search.httpx.AsyncClient", return_value=mock_client):
        result = await search_track("Shape of You", "Ed Sheeran", "fake_token")

    assert "uri" in result
    assert "title" in result
    assert "artist" in result
    assert "album_art_url" in result
    assert "preview_url" in result
    assert result["preview_url"] == "https://preview.example.com/track"
