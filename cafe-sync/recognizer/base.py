"""Abstract Recognizer interface — Requirements 2.1, 2.3"""
from abc import ABC, abstractmethod
from typing import TypedDict


class RecognitionResult(TypedDict):
    title: str
    artist: str
    album: str | None
    confidence: float | None
    offset_ms: int | None  # position hint from recognizer
    metadata: dict


class RecognitionError(Exception):
    """Raised when a recognizer cannot identify the audio."""


class Recognizer(ABC):
    @abstractmethod
    async def recognize(self, audio_bytes: bytes) -> RecognitionResult: ...
