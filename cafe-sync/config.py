import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    spotify_client_id: str
    spotify_client_secret: str
    spotify_redirect_uri: str
    audio_record_duration: int = 8
    recognizer_type: str = "shazamio"


def load_config() -> Config:
    """Load configuration from environment variables.

    Raises RuntimeError if any required Spotify variable is missing.
    """
    missing = []

    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")
    redirect_uri = os.getenv("SPOTIFY_REDIRECT_URI")

    if not client_id:
        missing.append("SPOTIFY_CLIENT_ID")
    if not client_secret:
        missing.append("SPOTIFY_CLIENT_SECRET")
    if not redirect_uri:
        missing.append("SPOTIFY_REDIRECT_URI")

    if missing:
        raise RuntimeError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Copy .env.example to .env and fill in the values before starting the server."
        )

    duration_raw = os.getenv("AUDIO_RECORD_DURATION")
    audio_record_duration = int(duration_raw) if duration_raw else 8

    recognizer_type = os.getenv("RECOGNIZER_TYPE", "shazamio")

    return Config(
        spotify_client_id=client_id,
        spotify_client_secret=client_secret,
        spotify_redirect_uri=redirect_uri,
        audio_record_duration=audio_record_duration,
        recognizer_type=recognizer_type,
    )
