"""Locations that differ between a source checkout and a frozen (PyInstaller) build."""

import os
import shutil
import sys
from pathlib import Path

# Finder-launched macOS apps get a minimal PATH (/usr/bin:/bin:...), so Homebrew tools are not found by name.
EXTRA_TOOL_DIRS = ("/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin")


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """Directory that holds read-only backend resources (alembic/, alembic.ini).

    Source checkout: apps/backend. PyInstaller: sys._MEIPASS (data files are unpacked/located there).
    """
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def resolve_tool(name: str, configured: str | None = None) -> str:
    """Resolve ffmpeg/ffprobe. An explicit path (LACS_FFMPEG_PATH=/abs/ffmpeg) is used as given.

    Order for a bare name: PATH, next to the frozen executable (bundled sidecar), common Homebrew dirs.
    Falls back to the bare name so the adapter reports a clear "not found" error.
    """
    candidate = configured or name
    if os.sep in candidate:
        return candidate
    found = shutil.which(candidate)
    if found:
        return found
    dirs = [Path(sys.executable).parent] if is_frozen() else []
    dirs += [Path(d) for d in EXTRA_TOOL_DIRS]
    for d in dirs:
        p = d / candidate
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return candidate
