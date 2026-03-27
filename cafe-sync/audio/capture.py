import io
import wave

import numpy as np
import sounddevice as sd

from state import log

SAMPLE_RATE = 44100
CHANNELS = 1


class AudioCaptureError(Exception):
    """Raised when the microphone is unavailable or access is denied."""


def record_snippet(duration_seconds: int) -> bytes:
    """Record audio from the default input device and return WAV bytes.

    Args:
        duration_seconds: How long to record.

    Returns:
        WAV-encoded audio as bytes.

    Raises:
        AudioCaptureError: If the microphone is unavailable or access is denied.
    """
    log("INFO", f"Snippet capture start: duration={duration_seconds}s")
    try:
        audio = sd.rec(
            int(duration_seconds * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
        )
        sd.wait()
    except sd.PortAudioError as exc:
        log("ERROR", f"AudioCaptureError: {exc}")
        raise AudioCaptureError(f"Microphone unavailable: {exc}") from exc

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)  # int16 = 2 bytes
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio.tobytes())

    wav_bytes = buf.getvalue()
    log("INFO", f"Snippet capture end: {len(wav_bytes)} bytes recorded")
    return wav_bytes
