"""Root conftest — stubs optional heavy dependencies so tests can import main.py
without requiring shazamio (or other optional packages) to be installed.
"""
import sys
import types
from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# Stub shazamio so recognizer/shazamio_recognizer.py can be imported in tests
# ---------------------------------------------------------------------------

if "shazamio" not in sys.modules:
    shazamio_stub = types.ModuleType("shazamio")
    shazamio_stub.Shazam = MagicMock  # type: ignore[attr-defined]
    sys.modules["shazamio"] = shazamio_stub
