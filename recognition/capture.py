"""Local screen capture through MSS.

Nothing in this module talks to the game process.  It only reads pixels from
the user-selected rectangle on the Windows desktop.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .regions import CaptureRegion


class CaptureUnavailable(RuntimeError):
    """Raised when MSS or the desktop capture backend is unavailable."""

    def __init__(self, message: str, code: str = "capture_failed") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class MonitorInfo:
    index: int
    region: CaptureRegion

    @property
    def label(self) -> str:
        return f"{self.region.width}×{self.region.height} @ {self.region.left},{self.region.top}"


def _load_mss():
    try:
        import mss  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on the machine
        raise CaptureUnavailable(str(exc), "mss_missing") from exc
    return mss


def list_monitors() -> list[MonitorInfo]:
    mss = _load_mss()
    try:
        with mss.mss() as sct:
            monitors = list(sct.monitors)
    except Exception as exc:  # pragma: no cover - desktop-dependent
        raise CaptureUnavailable(str(exc)) from exc
    result: list[MonitorInfo] = []
    for index, monitor in enumerate(monitors):
        try:
            region = CaptureRegion(
                int(monitor["left"]),
                int(monitor["top"]),
                int(monitor["width"]),
                int(monitor["height"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
        result.append(MonitorInfo(index=index, region=region))
    return result


def virtual_screen_region() -> CaptureRegion:
    monitors = list_monitors()
    if not monitors:
        raise CaptureUnavailable("No monitor reported by MSS", "capture_failed")
    return monitors[0].region


def capture_region(region: CaptureRegion | dict[str, Any]) -> np.ndarray:
    """Capture a rectangle and return a contiguous BGR ``uint8`` array."""
    if isinstance(region, dict):
        region = CaptureRegion.from_dict(region)  # type: ignore[assignment]
    if not isinstance(region, CaptureRegion):
        raise CaptureUnavailable("Invalid capture region", "region_required")
    mss = _load_mss()
    try:
        with mss.mss() as sct:
            shot = sct.grab(region.as_mss())
            frame = np.asarray(shot)
    except Exception as exc:  # pragma: no cover - desktop-dependent
        raise CaptureUnavailable(str(exc)) from exc
    if frame.ndim != 3 or frame.shape[2] < 3:
        raise CaptureUnavailable("Unexpected screenshot format")
    return np.ascontiguousarray(frame[:, :, :3])


def capture_fullscreen() -> np.ndarray:
    return capture_region(virtual_screen_region())


def capture_available() -> tuple[bool, str]:
    """Return ``(available, error_message)`` without opening a capture."""
    try:
        mss = _load_mss()
        with mss.mss():
            return True, ""
    except Exception as exc:  # pragma: no cover - desktop-dependent
        return False, str(exc)


__all__ = [
    "CaptureUnavailable",
    "MonitorInfo",
    "capture_available",
    "capture_fullscreen",
    "capture_region",
    "list_monitors",
    "virtual_screen_region",
]
