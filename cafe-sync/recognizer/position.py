"""Position estimation logic — Requirements 6.1, 6.2, 6.3, 6.4, 6.5

Priority order:
1. RecognitionResult.offset_ms present → confidence "high", automatic True
2. track_info["preview_url"] present → cross-correlate with snippet → confidence "medium"/"low"
3. Fallback → ms=0, confidence "fallback", automatic False
"""
import io

import httpx
import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate


async def estimate_position(
    recognition_result: dict,  # RecognitionResult TypedDict
    track_info: dict,          # track dict from search_track (has preview_url)
    snippet_bytes: bytes,      # WAV bytes of the captured snippet
) -> dict:                     # returns {ms, confidence, automatic}
    """Estimate playback position using the priority order defined in the design doc."""

    # Priority 1: use offset_ms from recognizer if available
    offset_ms = recognition_result.get("offset_ms")
    if offset_ms is not None:
        return {"ms": offset_ms, "confidence": "high", "automatic": True}

    # Priority 2: cross-correlate snippet against Spotify preview
    preview_url = track_info.get("preview_url")
    if preview_url is not None:
        result = await _correlate_with_preview(preview_url, snippet_bytes)
        if result is not None:
            return result

    # Priority 3: fallback
    return {"ms": 0, "confidence": "fallback", "automatic": False}


async def _correlate_with_preview(preview_url: str, snippet_bytes: bytes) -> dict | None:
    """Download preview and cross-correlate with snippet to estimate offset.

    Returns a position dict on success, or None to signal fallback.
    """
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(preview_url)
            response.raise_for_status()
            preview_bytes = response.content

        snippet_audio, snippet_sr = _decode_wav(snippet_bytes)
        preview_audio, preview_sr = _decode_audio(preview_bytes, snippet_sr)

        # Resample preview to snippet sample rate if needed
        if preview_sr != snippet_sr:
            from scipy.signal import resample_poly
            import math
            gcd = math.gcd(snippet_sr, preview_sr)
            up = snippet_sr // gcd
            down = preview_sr // gcd
            preview_audio = resample_poly(preview_audio, up, down)

        correlation = correlate(preview_audio, snippet_audio, mode="full")
        peak_idx = int(np.argmax(np.abs(correlation)))
        peak_value = float(np.abs(correlation[peak_idx]))

        norm_preview = float(np.linalg.norm(preview_audio))
        norm_snippet = float(np.linalg.norm(snippet_audio))
        peak_ratio = peak_value / (norm_preview * norm_snippet + 1e-9)

        # Lag in samples: positive lag means snippet starts that many samples into preview
        lag_samples = peak_idx - (len(snippet_audio) - 1)
        offset_ms = max(0, int(lag_samples * 1000 / snippet_sr))

        confidence = "medium" if peak_ratio >= 0.3 else "low"
        return {"ms": offset_ms, "confidence": confidence, "automatic": True}

    except Exception:
        return None


def _decode_wav(wav_bytes: bytes) -> tuple[np.ndarray, int]:
    """Decode WAV bytes to mono float32 array and sample rate."""
    sample_rate, data = wavfile.read(io.BytesIO(wav_bytes))
    audio = _to_mono_float32(data)
    return audio, sample_rate


def _decode_audio(audio_bytes: bytes, fallback_sr: int) -> tuple[np.ndarray, int]:
    """Attempt to decode audio bytes (WAV or MP3) to mono float32.

    Tries WAV first, then falls back to a simple raw interpretation.
    Raises on failure so the caller can fall through to fallback.
    """
    # Try WAV first
    try:
        return _decode_wav(audio_bytes)
    except Exception:
        pass

    # Try MP3 via pydub if available
    try:
        from pydub import AudioSegment  # type: ignore
        segment = AudioSegment.from_file(io.BytesIO(audio_bytes), format="mp3")
        segment = segment.set_channels(1).set_frame_rate(fallback_sr)
        samples = np.array(segment.get_array_of_samples(), dtype=np.float32)
        samples /= np.iinfo(segment.array_type).max + 1e-9
        return samples, fallback_sr
    except Exception:
        pass

    raise ValueError("Could not decode preview audio")


def _to_mono_float32(data: np.ndarray) -> np.ndarray:
    """Convert audio data to mono float32 in range [-1, 1]."""
    if data.ndim > 1:
        data = data.mean(axis=1)
    data = data.astype(np.float32)
    max_val = np.iinfo(np.int16).max if data.max() > 1.0 else 1.0
    return data / (max_val + 1e-9)
