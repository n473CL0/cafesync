"""Tests for audio/capture.py — Requirements 1.6"""
from unittest.mock import patch

import numpy as np
import pytest
import sounddevice as sd

from audio.capture import AudioCaptureError, record_snippet


def test_audio_capture_error_raised_on_port_audio_error():
    """AudioCaptureError is raised when sounddevice raises PortAudioError."""
    with patch("audio.capture.sd.rec", side_effect=sd.PortAudioError("no device")):
        with pytest.raises(AudioCaptureError):
            record_snippet(1)


def test_returned_bytes_are_valid_wav():
    """Returned bytes start with RIFF and contain WAVE magic bytes."""
    # Provide fake silent audio so no real mic is needed
    fake_audio = np.zeros((44100, 1), dtype="int16")
    with patch("audio.capture.sd.rec", return_value=fake_audio), \
         patch("audio.capture.sd.wait"):
        wav_bytes = record_snippet(1)

    assert wav_bytes[:4] == b"RIFF", "Expected RIFF header"
    assert wav_bytes[8:12] == b"WAVE", "Expected WAVE marker"
