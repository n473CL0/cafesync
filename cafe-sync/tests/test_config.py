"""Unit tests for config.py — Requirements 11.2, 11.4"""
import pytest
from unittest.mock import patch


def _load_with_env(env: dict):
    """Helper: call load_config() with a controlled environment."""
    import importlib
    import config as cfg_module

    with patch.dict("os.environ", env, clear=True):
        # Re-run load_config (not module-level load_dotenv) with patched env
        return cfg_module.load_config()


def test_missing_all_required_vars_raises():
    """RuntimeError raised when all three required Spotify vars are absent."""
    with patch.dict("os.environ", {}, clear=True):
        import config
        with pytest.raises(RuntimeError) as exc_info:
            config.load_config()
    msg = str(exc_info.value)
    assert "SPOTIFY_CLIENT_ID" in msg
    assert "SPOTIFY_CLIENT_SECRET" in msg
    assert "SPOTIFY_REDIRECT_URI" in msg


def test_missing_client_id_raises():
    """RuntimeError raised when SPOTIFY_CLIENT_ID is absent."""
    env = {
        "SPOTIFY_CLIENT_SECRET": "secret",
        "SPOTIFY_REDIRECT_URI": "http://localhost:8000/auth/callback",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        with pytest.raises(RuntimeError) as exc_info:
            config.load_config()
    assert "SPOTIFY_CLIENT_ID" in str(exc_info.value)


def test_missing_client_secret_raises():
    """RuntimeError raised when SPOTIFY_CLIENT_SECRET is absent."""
    env = {
        "SPOTIFY_CLIENT_ID": "id",
        "SPOTIFY_REDIRECT_URI": "http://localhost:8000/auth/callback",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        with pytest.raises(RuntimeError) as exc_info:
            config.load_config()
    assert "SPOTIFY_CLIENT_SECRET" in str(exc_info.value)


def test_missing_redirect_uri_raises():
    """RuntimeError raised when SPOTIFY_REDIRECT_URI is absent."""
    env = {
        "SPOTIFY_CLIENT_ID": "id",
        "SPOTIFY_CLIENT_SECRET": "secret",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        with pytest.raises(RuntimeError) as exc_info:
            config.load_config()
    assert "SPOTIFY_REDIRECT_URI" in str(exc_info.value)


def test_error_message_is_descriptive():
    """RuntimeError message mentions .env.example to guide the user."""
    import config
    with patch.dict("os.environ", {}, clear=True):
        with pytest.raises(RuntimeError) as exc_info:
            config.load_config()
    assert ".env" in str(exc_info.value)


def test_default_audio_record_duration():
    """audio_record_duration defaults to 8 when env var is absent (Requirement 11.4)."""
    env = {
        "SPOTIFY_CLIENT_ID": "id",
        "SPOTIFY_CLIENT_SECRET": "secret",
        "SPOTIFY_REDIRECT_URI": "http://localhost:8000/auth/callback",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        cfg = config.load_config()
    assert cfg.audio_record_duration == 8


def test_custom_audio_record_duration():
    """audio_record_duration uses the env var value when set."""
    env = {
        "SPOTIFY_CLIENT_ID": "id",
        "SPOTIFY_CLIENT_SECRET": "secret",
        "SPOTIFY_REDIRECT_URI": "http://localhost:8000/auth/callback",
        "AUDIO_RECORD_DURATION": "5",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        cfg = config.load_config()
    assert cfg.audio_record_duration == 5


def test_all_required_vars_present_returns_config():
    """Config object returned with correct values when all required vars are set."""
    env = {
        "SPOTIFY_CLIENT_ID": "my_id",
        "SPOTIFY_CLIENT_SECRET": "my_secret",
        "SPOTIFY_REDIRECT_URI": "http://localhost:8000/auth/callback",
    }
    import config
    with patch.dict("os.environ", env, clear=True):
        cfg = config.load_config()
    assert cfg.spotify_client_id == "my_id"
    assert cfg.spotify_client_secret == "my_secret"
    assert cfg.spotify_redirect_uri == "http://localhost:8000/auth/callback"
