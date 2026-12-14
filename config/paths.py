"""Application-wide paths and constants."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "BlackjackAssistant"
APP_TITLE = "Blackjack Assistant RADMIR RP"
APP_VERSION = "1.0.0"

DATA_ENV_OVERRIDE = "BLACKJACK_ASSISTANT_DATA_DIR"


def app_data_dir() -> Path:
    """``%LOCALAPPDATA%/BlackjackAssistant`` (overridable for tests/portable)."""
    override = os.environ.get(DATA_ENV_OVERRIDE)
    if override:
        path = Path(override).expanduser()
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        path = (Path(base) if base else Path.home() / "AppData" / "Local") / APP_NAME
    else:  # pragma: no cover - development fallback
        path = Path.home() / ".local" / "share" / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def database_path() -> Path:
    return app_data_dir() / "blackjack.db"


def logs_dir() -> Path:
    path = app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def export_dir() -> Path:
    path = app_data_dir() / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_root() -> Path:
    """Directory containing bundled read-only assets (source or PyInstaller)."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle)
    return Path(__file__).resolve().parent.parent


__all__ = [
    "APP_NAME",
    "APP_TITLE",
    "APP_VERSION",
    "app_data_dir",
    "settings_path",
    "database_path",
    "logs_dir",
    "export_dir",
    "resource_root",
]
