"""shazamio-backed Recognizer implementation — Requirements 2.2, 2.3, 2.4"""
from shazamio import Shazam

from recognizer.base import RecognitionError, RecognitionResult, Recognizer
from state import log


class ShazamioRecognizer(Recognizer):
    def __init__(self) -> None:
        self._shazam = Shazam()

    async def recognize(self, audio_bytes: bytes) -> RecognitionResult:
        log("INFO", "Recognition attempt start")
        result = await self._shazam.recognize(audio_bytes)

        if not result or "track" not in result:
            log("ERROR", "Recognition error: no_match")
            raise RecognitionError("no_match")

        log("INFO", f"Recognition_Result received: {result.get('track', {}).get('title', '')} by {result.get('track', {}).get('subtitle', '')}")

        track = result["track"]
        title: str = track.get("title", "")
        artist: str = track.get("subtitle", "")

        # Album — look in sections[0].metadata for type=="album"
        album: str | None = None
        sections = track.get("sections", [])
        if sections:
            for entry in sections[0].get("metadata", []):
                if entry.get("title", "").lower() == "album":
                    album = entry.get("text")
                    break

        # offset_ms — shazamio returns offset in seconds inside matches[0]
        offset_ms: int | None = None
        matches = result.get("matches", [])
        if matches:
            raw_offset = matches[0].get("offset")
            if raw_offset is not None:
                offset_ms = int(float(raw_offset) * 1000)

        return RecognitionResult(
            title=title,
            artist=artist,
            album=album,
            confidence=None,
            offset_ms=offset_ms,
            metadata=result,
        )
