"""Persistent application settings (JSON in %LOCALAPPDATA%)."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from engine.profile import ProbabilityProfile, default_profiles
from engine.rules import Rules

from .paths import settings_path

SETTINGS_VERSION = 3


def _region(value: Any) -> dict[str, int] | None:
    if not isinstance(value, dict):
        return None
    try:
        region = {
            "left": int(value["left"]),
            "top": int(value["top"]),
            "width": int(value["width"]),
            "height": int(value["height"]),
        }
    except (KeyError, TypeError, ValueError):
        return None
    if region["width"] <= 0 or region["height"] <= 0:
        return None
    return region


def _relative_region(value: Any) -> dict[str, float] | None:
    """Offline-test regions are stored relative to the imported image."""
    if not isinstance(value, dict):
        return None
    try:
        region = {
            "x": float(value["x"]),
            "y": float(value["y"]),
            "width": float(value["width"]),
            "height": float(value["height"]),
        }
    except (KeyError, TypeError, ValueError):
        return None
    if not all(0.0 <= region[key] <= 1.0 for key in ("x", "y", "width", "height")):
        return None
    if region["width"] <= 0 or region["height"] <= 0:
        return None
    if region["x"] + region["width"] > 1.001 or region["y"] + region["height"] > 1.001:
        return None
    return region


@dataclass
class AppSettings:
    rules: Rules = field(default_factory=Rules)
    profiles: dict[str, ProbabilityProfile] = field(default_factory=default_profiles)
    active_profile: str = "Default (uniform 1/13)"
    bet: float = 10.0
    mc_samples: int = 50_000
    always_on_top: bool = True
    compact_opacity: float = 0.92
    minimize_to_tray: bool = True
    show_compact_on_start: bool = False
    last_page: str = "table"
    language: str = "ru"

    # Stage 2 local screen recognition.  Regions are physical screen pixels.
    recognition_player_region: dict[str, int] | None = None
    recognition_dealer_region: dict[str, int] | None = None
    recognition_threshold: float = 0.55
    recognition_auto_scan: bool = False
    recognition_interval_ms: int = 1500

    # Stage 3 offline screenshot tester.  Regions are fractions of the image.
    test_player_region: dict[str, float] | None = None
    test_dealer_region: dict[str, float] | None = None

    # ------------------------------------------------------------------
    def active(self) -> ProbabilityProfile:
        if self.active_profile not in self.profiles:
            self.profiles[self.active_profile] = ProbabilityProfile.uniform(self.active_profile)
        return self.profiles[self.active_profile]

    def set_active(self, name: str) -> None:
        if name not in self.profiles:
            raise KeyError(f"Unknown profile: {name}")
        self.active_profile = name

    def add_profile(self, profile: ProbabilityProfile, *, overwrite: bool = False) -> None:
        if profile.name in self.profiles and not overwrite:
            raise ValueError(f"A profile named {profile.name!r} already exists")
        self.profiles[profile.name] = profile

    def delete_profile(self, name: str) -> None:
        if name not in self.profiles:
            return
        if len(self.profiles) <= 1:
            raise ValueError("At least one probability profile must remain")
        del self.profiles[name]
        if self.active_profile == name:
            self.active_profile = next(iter(self.profiles))

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": SETTINGS_VERSION,
            "rules": self.rules.to_dict(),
            "profiles": {name: p.to_dict() for name, p in self.profiles.items()},
            "active_profile": self.active_profile,
            "bet": self.bet,
            "mc_samples": self.mc_samples,
            "always_on_top": self.always_on_top,
            "compact_opacity": self.compact_opacity,
            "minimize_to_tray": self.minimize_to_tray,
            "show_compact_on_start": self.show_compact_on_start,
            "last_page": self.last_page,
            "language": self.language,
            "recognition_player_region": self.recognition_player_region,
            "recognition_dealer_region": self.recognition_dealer_region,
            "recognition_threshold": self.recognition_threshold,
            "recognition_auto_scan": self.recognition_auto_scan,
            "recognition_interval_ms": self.recognition_interval_ms,
            "test_player_region": self.test_player_region,
            "test_dealer_region": self.test_dealer_region,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppSettings":
        profiles: dict[str, ProbabilityProfile] = {}
        raw_profiles = data.get("profiles") or {}
        for name, payload in raw_profiles.items():
            try:
                profile = ProbabilityProfile.from_dict(payload)
                profile.name = str(name)
                profiles[profile.name] = profile
            except (ValueError, TypeError):
                continue
        if not profiles:
            profiles = default_profiles()

        settings = cls(
            rules=Rules.from_dict(data.get("rules") or {}),
            profiles=profiles,
            active_profile=str(data.get("active_profile") or next(iter(profiles))),
            bet=float(data.get("bet", 10.0)),
            mc_samples=int(data.get("mc_samples", 50_000)),
            always_on_top=bool(data.get("always_on_top", True)),
            compact_opacity=float(data.get("compact_opacity", 0.92)),
            minimize_to_tray=bool(data.get("minimize_to_tray", True)),
            show_compact_on_start=bool(data.get("show_compact_on_start", False)),
            last_page=str(data.get("last_page", "table")),
            language=str(data.get("language") or "ru"),
            recognition_player_region=_region(data.get("recognition_player_region")),
            recognition_dealer_region=_region(data.get("recognition_dealer_region")),
            recognition_threshold=float(data.get("recognition_threshold", 0.55)),
            recognition_auto_scan=bool(data.get("recognition_auto_scan", False)),
            recognition_interval_ms=int(data.get("recognition_interval_ms", 1500)),
            test_player_region=_relative_region(data.get("test_player_region")),
            test_dealer_region=_relative_region(data.get("test_dealer_region")),
        )
        if settings.active_profile not in settings.profiles:
            settings.active_profile = next(iter(settings.profiles))
        if settings.bet <= 0:
            settings.bet = 10.0
        if settings.language not in ("ru", "en"):
            settings.language = "ru"
        settings.compact_opacity = min(1.0, max(0.3, settings.compact_opacity))
        settings.recognition_threshold = min(
            0.99, max(0.2, settings.recognition_threshold)
        )
        settings.recognition_interval_ms = min(
            10_000, max(250, settings.recognition_interval_ms)
        )
        return settings


class SettingsStore:
    """Load/save settings with corruption tolerance and atomic writes."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else settings_path()
        self.last_error: str | None = None
        self.last_error_detail: str | None = None

    def load(self) -> AppSettings:
        self.last_error = None
        self.last_error_detail = None
        if not self.path.exists():
            return AppSettings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Settings root is not an object")
            return AppSettings.from_dict(data)
        except (OSError, ValueError, TypeError) as exc:
            self.last_error = f"Could not read settings ({exc}); defaults restored."
            self.last_error_detail = str(exc)
            try:
                if self.path.exists():
                    backup = self.path.with_suffix(".corrupt.json")
                    shutil.copy2(self.path, backup)
            except OSError:
                pass
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings.to_dict(), indent=2, ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        finally:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except OSError:
                pass


__all__ = ["AppSettings", "SettingsStore", "SETTINGS_VERSION"]
