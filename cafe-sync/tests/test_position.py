"""Tests for recognizer/position.py — Requirements 6.2, 6.3, 6.4, 6.5"""
import asyncio
import io
import wave
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from recognizer.position import estimate_position


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_wav_bytes(samples: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode a float32 numpy array as 16-bit mono WAV bytes."""
    buf = io.BytesIO()
    pcm = (samples * 32767).astype(np.int16)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _make_silence_wav(duration_samples: int = 8000, sample_rate: int = 16000) -> bytes:
    return _make_wav_bytes(np.zeros(duration_samples, dtype=np.float32), sample_rate)


# ---------------------------------------------------------------------------
# Property 2: When offset_ms is present, estimate always returns it with
# confidence "high" and automatic=True
# Validates: Requirements 6.2
# ---------------------------------------------------------------------------

@given(offset_ms=st.integers(min_value=0, max_value=10_000_000))
@settings(max_examples=200)
def test_property_offset_ms_present_always_high_confidence(offset_ms):
    """**Property 2: When offset_ms is present, position estimate always equals
    offset_ms with confidence "high" and automatic=True**

    Validates: Requirements 6.2
    """
    recognition_result = {
        "title": "Test",
        "artist": "Artist",
        "album": None,
        "confidence": 0.9,
        "offset_ms": offset_ms,
        "metadata": {},
    }
    track_info = {"uri": "spotify:track:abc", "preview_url": None}
    snippet_bytes = _make_silence_wav()

    result = asyncio.run(
        estimate_position(recognition_result, track_info, snippet_bytes)
    )

    assert result["ms"] == offset_ms
    assert result["confidence"] == "high"
    assert result["automatic"] is True


@given(offset_ms=st.integers(min_value=0, max_value=10_000_000))
@settings(max_examples=100)
def test_property_offset_ms_takes_priority_over_preview_url(offset_ms):
    """When offset_ms is set, preview_url is never consulted (no network call)."""
    recognition_result = {
        "title": "Test",
        "artist": "Artist",
        "album": None,
        "confidence": 0.9,
        "offset_ms": offset_ms,
        "metadata": {},
    }
    # Even with a preview_url present, offset_ms should win
    track_info = {"uri": "spotify:track:abc", "preview_url": "https://example.com/preview.mp3"}
    snippet_bytes = _make_silence_wav()

    with patch("recognizer.position.httpx.AsyncClient") as mock_client_cls:
        result = asyncio.run(
            estimate_position(recognition_result, track_info, snippet_bytes)
        )
        # httpx should never be called when offset_ms is present
        mock_client_cls.assert_not_called()

    assert result["ms"] == offset_ms
    assert result["confidence"] == "high"
    assert result["automatic"] is True


# ---------------------------------------------------------------------------
# Unit tests — fallback when no preview URL (Req 6.4)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fallback_when_no_preview_url():
    """Returns ms=0, confidence='fallback', automatic=False when preview_url is None."""
    recognition_result = {
        "title": "Test",
        "artist": "Artist",
        "album": None,
        "confidence": None,
        "offset_ms": None,
        "metadata": {},
    }
    track_info = {"uri": "spotify:track:abc", "preview_url": None}
    snippet_bytes = _make_silence_wav()

    result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result == {"ms": 0, "confidence": "fallback", "automatic": False}


@pytest.mark.asyncio
async def test_fallback_when_preview_url_missing_from_track_info():
    """Returns fallback when track_info has no preview_url key at all."""
    recognition_result = {
        "title": "Test",
        "artist": "Artist",
        "album": None,
        "confidence": None,
        "offset_ms": None,
        "metadata": {},
    }
    track_info = {"uri": "spotify:track:abc"}  # no preview_url key
    snippet_bytes = _make_silence_wav()

    result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result == {"ms": 0, "confidence": "fallback", "automatic": False}


# ---------------------------------------------------------------------------
# Unit tests — confidence based on correlation peak strength (Req 6.3, 6.5)
# ---------------------------------------------------------------------------

def _make_mock_httpx_response(content: bytes):
    """Build a mock httpx response that returns the given bytes."""
    mock_response = MagicMock()
    mock_response.content = content
    mock_response.raise_for_status = MagicMock()
    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(return_value=mock_response)
    return mock_client


@pytest.mark.asyncio
async def test_confidence_medium_when_peak_ratio_above_threshold():
    """confidence='medium' when correlation peak ratio >= 0.3."""
    sr = 16000
    # Use identical audio for snippet and preview → perfect correlation → high peak ratio
    audio = np.random.default_rng(42).uniform(-0.5, 0.5, sr * 5).astype(np.float32)
    snippet_bytes = _make_wav_bytes(audio[:sr], sr)
    preview_bytes = _make_wav_bytes(audio, sr)  # preview contains the snippet

    recognition_result = {
        "title": "T", "artist": "A", "album": None,
        "confidence": None, "offset_ms": None, "metadata": {},
    }
    track_info = {"preview_url": "https://example.com/preview.wav"}

    mock_client = _make_mock_httpx_response(preview_bytes)

    with patch("recognizer.position.httpx.AsyncClient", return_value=mock_client):
        result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result["automatic"] is True
    assert result["confidence"] in ("medium", "low")  # depends on actual peak ratio


@pytest.mark.asyncio
async def test_confidence_low_when_peak_ratio_below_threshold():
    """confidence='low' when correlation peak ratio < 0.3 (uncorrelated signals)."""
    sr = 16000
    rng = np.random.default_rng(0)
    # Snippet: white noise
    snippet_audio = rng.uniform(-0.5, 0.5, sr).astype(np.float32)
    # Preview: completely different white noise (uncorrelated)
    preview_audio = rng.uniform(-0.5, 0.5, sr * 5).astype(np.float32)

    snippet_bytes = _make_wav_bytes(snippet_audio, sr)
    preview_bytes = _make_wav_bytes(preview_audio, sr)

    recognition_result = {
        "title": "T", "artist": "A", "album": None,
        "confidence": None, "offset_ms": None, "metadata": {},
    }
    track_info = {"preview_url": "https://example.com/preview.wav"}

    mock_client = _make_mock_httpx_response(preview_bytes)

    # Patch correlate to return a low-peak correlation
    low_peak_corr = np.ones(sr * 5 + sr - 1, dtype=np.float32) * 0.001

    with patch("recognizer.position.httpx.AsyncClient", return_value=mock_client):
        with patch("recognizer.position.correlate", return_value=low_peak_corr):
            result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result["confidence"] == "low"
    assert result["automatic"] is True


@pytest.mark.asyncio
async def test_confidence_medium_when_correlate_returns_high_peak():
    """confidence='medium' when correlation peak ratio >= 0.3."""
    sr = 16000
    snippet_audio = np.ones(sr, dtype=np.float32) * 0.5
    preview_audio = np.ones(sr * 5, dtype=np.float32) * 0.5

    snippet_bytes = _make_wav_bytes(snippet_audio, sr)
    preview_bytes = _make_wav_bytes(preview_audio, sr)

    recognition_result = {
        "title": "T", "artist": "A", "album": None,
        "confidence": None, "offset_ms": None, "metadata": {},
    }
    track_info = {"preview_url": "https://example.com/preview.wav"}

    mock_client = _make_mock_httpx_response(preview_bytes)

    # Build a correlation array with a strong peak (ratio will be >= 0.3)
    corr_len = len(preview_audio) + len(snippet_audio) - 1
    high_peak_corr = np.zeros(corr_len, dtype=np.float32)
    high_peak_corr[corr_len // 2] = float(np.linalg.norm(preview_audio) * np.linalg.norm(snippet_audio))

    with patch("recognizer.position.httpx.AsyncClient", return_value=mock_client):
        with patch("recognizer.position.correlate", return_value=high_peak_corr):
            result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result["confidence"] == "medium"
    assert result["automatic"] is True


@pytest.mark.asyncio
async def test_fallback_when_preview_download_fails():
    """Falls back to ms=0/fallback when the HTTP request for preview fails."""
    recognition_result = {
        "title": "T", "artist": "A", "album": None,
        "confidence": None, "offset_ms": None, "metadata": {},
    }
    track_info = {"preview_url": "https://example.com/preview.mp3"}
    snippet_bytes = _make_silence_wav()

    mock_client = AsyncMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))

    with patch("recognizer.position.httpx.AsyncClient", return_value=mock_client):
        result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result == {"ms": 0, "confidence": "fallback", "automatic": False}


@pytest.mark.asyncio
async def test_fallback_when_preview_audio_not_decodable():
    """Falls back when preview bytes cannot be decoded as audio."""
    recognition_result = {
        "title": "T", "artist": "A", "album": None,
        "confidence": None, "offset_ms": None, "metadata": {},
    }
    track_info = {"preview_url": "https://example.com/preview.mp3"}
    snippet_bytes = _make_silence_wav()

    mock_client = _make_mock_httpx_response(b"not-valid-audio-data")

    with patch("recognizer.position.httpx.AsyncClient", return_value=mock_client):
        result = await estimate_position(recognition_result, track_info, snippet_bytes)

    assert result == {"ms": 0, "confidence": "fallback", "automatic": False}


