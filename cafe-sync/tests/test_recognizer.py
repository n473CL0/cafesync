"""Tests for recognizer/base.py and recognizer/shazamio_recognizer.py — Requirements 2.1, 2.4"""
from unittest.mock import AsyncMock, patch

import pytest

from recognizer.base import RecognitionError, RecognitionResult, Recognizer
from recognizer.shazamio_recognizer import ShazamioRecognizer


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

FULL_SHAZAMIO_RESPONSE = {
    "matches": [{"offset": 42.5}],
    "track": {
        "title": "Bohemian Rhapsody",
        "subtitle": "Queen",
        "sections": [
            {
                "metadata": [
                    {"title": "Album", "text": "A Night at the Opera"},
                    {"title": "Released", "text": "1975"},
                ]
            }
        ],
    },
}

NO_ALBUM_RESPONSE = {
    "matches": [{"offset": 10.0}],
    "track": {
        "title": "Some Song",
        "subtitle": "Some Artist",
        "sections": [],
    },
}

NO_OFFSET_RESPONSE = {
    "matches": [],
    "track": {
        "title": "No Offset Song",
        "subtitle": "Artist",
        "sections": [],
    },
}


# ---------------------------------------------------------------------------
# RecognitionResult TypedDict — structural tests (Req 2.1)
# ---------------------------------------------------------------------------

def test_recognition_result_fields():
    """RecognitionResult TypedDict accepts all required fields."""
    result: RecognitionResult = {
        "title": "Test",
        "artist": "Artist",
        "album": None,
        "confidence": 0.9,
        "offset_ms": 1000,
        "metadata": {},
    }
    assert result["title"] == "Test"
    assert result["artist"] == "Artist"
    assert result["album"] is None
    assert result["confidence"] == 0.9
    assert result["offset_ms"] == 1000
    assert result["metadata"] == {}


# ---------------------------------------------------------------------------
# Abstract Recognizer — interface contract
# ---------------------------------------------------------------------------

def test_recognizer_is_abstract():
    """Recognizer cannot be instantiated directly."""
    with pytest.raises(TypeError):
        Recognizer()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# ShazamioRecognizer — happy path (Req 2.1, 2.2)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_recognize_populates_title_and_artist():
    """Title and artist are extracted from shazamio track fields."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=FULL_SHAZAMIO_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["title"] == "Bohemian Rhapsody"
    assert result["artist"] == "Queen"


@pytest.mark.asyncio
async def test_recognize_extracts_album_from_metadata():
    """Album is extracted from sections[0].metadata where title=='Album'."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=FULL_SHAZAMIO_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["album"] == "A Night at the Opera"


@pytest.mark.asyncio
async def test_recognize_converts_offset_to_ms():
    """offset_ms is offset (seconds) * 1000, rounded to int."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=FULL_SHAZAMIO_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["offset_ms"] == 42500


@pytest.mark.asyncio
async def test_recognize_album_none_when_no_sections():
    """album is None when sections list is empty."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=NO_ALBUM_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["album"] is None


@pytest.mark.asyncio
async def test_recognize_offset_ms_none_when_no_matches():
    """offset_ms is None when matches list is empty."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=NO_OFFSET_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["offset_ms"] is None


@pytest.mark.asyncio
async def test_recognize_metadata_contains_raw_response():
    """metadata field holds the full raw shazamio response."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value=FULL_SHAZAMIO_RESPONSE)):
        result = await recognizer.recognize(b"fake-audio")

    assert result["metadata"] is FULL_SHAZAMIO_RESPONSE


# ---------------------------------------------------------------------------
# ShazamioRecognizer — no-match / error cases (Req 2.4)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_recognize_raises_recognition_error_on_empty_result():
    """RecognitionError raised when shazamio returns an empty dict."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value={})):
        with pytest.raises(RecognitionError):
            await recognizer.recognize(b"fake-audio")


@pytest.mark.asyncio
async def test_recognize_raises_recognition_error_on_no_track_key():
    """RecognitionError raised when shazamio response has no 'track' key."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value={"matches": []})):
        with pytest.raises(RecognitionError):
            await recognizer.recognize(b"fake-audio")


@pytest.mark.asyncio
async def test_recognition_error_message_is_no_match():
    """RecognitionError carries 'no_match' as its message."""
    recognizer = ShazamioRecognizer()
    with patch.object(recognizer._shazam, "recognize", new=AsyncMock(return_value={})):
        with pytest.raises(RecognitionError, match="no_match"):
            await recognizer.recognize(b"fake-audio")
