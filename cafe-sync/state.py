import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

_LOG_CAP = 500


@dataclass
class AppState:
    status: str = "idle"
    access_token: str | None = None
    refresh_token: str | None = None
    token_expires_at: float = 0
    current_track_uri: str | None = None
    current_track_info: dict | None = None
    position_estimate: dict | None = None  # {ms, confidence, automatic}
    sync_offset_ms: int = 0
    playback_position_ms: int = 0
    device_id: str | None = None
    logs: list[dict] = field(default_factory=list)  # capped at 500 entries


# Module-level singleton — imported by all route modules
app_state = AppState()

_logger = logging.getLogger(__name__)


def log(severity: str, message: str) -> None:
    """Append a log entry to app_state.logs (capped at _LOG_CAP) and emit to Python logging.

    Args:
        severity: Log level string, e.g. "INFO", "WARNING", "ERROR".
        message:  Human-readable log message.
    """
    entry: dict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "message": message,
    }
    app_state.logs.append(entry)
    if len(app_state.logs) > _LOG_CAP:
        app_state.logs = app_state.logs[-_LOG_CAP:]

    level = getattr(logging, severity.upper(), logging.INFO)
    _logger.log(level, message)
