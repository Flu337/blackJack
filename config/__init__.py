"""Configuration package."""

from .paths import (
    APP_NAME,
    APP_TITLE,
    APP_VERSION,
    app_data_dir,
    database_path,
    export_dir,
    settings_path,
)
from .settings import AppSettings, SettingsStore

__all__ = [
    "APP_NAME",
    "APP_TITLE",
    "APP_VERSION",
    "app_data_dir",
    "database_path",
    "export_dir",
    "settings_path",
    "AppSettings",
    "SettingsStore",
]
