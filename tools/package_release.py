"""Package the current release archives and checksums.

Run after build_installer.bat:
    .venv\\Scripts\\python.exe tools\\package_release.py
"""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
VERSION = "1.0.1"

SOURCE_FILES = (
    "main.py",
    "requirements.txt",
    "README.md",
    "PROJECT_STATUS.md",
    ".gitignore",
    "BlackjackAssistant.spec",
    "BlackjackAssistantOnedir.spec",
    "build.bat",
    "build_installer.bat",
)
SOURCE_DIRS = (
    "assets",
    "config",
    "database",
    "docs",
    "engine",
    "i18n",
    "installer",
    "recognition",
    "tests",
    "tools",
    "ui",
    ".github",
)
EXCLUDED_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "build",
    "dist",
    "shots",
    "exports",
    "logs",
}
EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".db",
    ".db-journal",
    ".db-wal",
    ".db-shm",
    ".sqlite",
    ".sqlite3",
    ".log",
}
EXCLUDED_NAMES = {"settings.json", "Thumbs.db", "Desktop.ini", ".DS_Store"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def wanted(path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in path.parts):
        return False
    if path.name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    return path.is_file()


def build_source_zip() -> Path:
    target = DIST / "BlackjackAssistant-Source.zip"
    entries: list[Path] = []
    for name in SOURCE_FILES:
        path = ROOT / name
        if path.exists():
            entries.append(path)
    for directory in SOURCE_DIRS:
        base = ROOT / directory
        if not base.exists():
            raise SystemExit(f"Missing source directory: {base}")
        entries.extend(path for path in base.rglob("*") if wanted(path))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(set(entries)):
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr(
            "VERSION.txt",
            f"Blackjack Assistant RADMIR RP {VERSION}\n"
            "Windows 10/11 x64 source archive\n",
        )
    return target


def build_onedir_zip() -> Path:
    source = DIST / "BlackjackAssistantOnedir"
    exe = source / "BlackjackAssistantOnedir.exe"
    if not exe.exists():
        raise SystemExit(f"One-folder build is missing: {exe}")
    target = DIST / "BlackjackAssistant-Windows-x64.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(source)
            if relative == Path("BlackjackAssistantOnedir.exe"):
                arcname = Path("BlackjackAssistant") / "BlackjackAssistant.exe"
            else:
                arcname = Path("BlackjackAssistant") / relative
            archive.write(path, arcname.as_posix())
        archive.writestr(
            "BlackjackAssistant/README.md",
            (ROOT / "README.md").read_text(encoding="utf-8"),
        )
    return target


def write_checksums() -> Path:
    names = (
        "BlackjackAssistant.exe",
        "BlackjackAssistant-Setup.exe",
        "BlackjackAssistant-Windows-x64.zip",
        "BlackjackAssistant-Source.zip",
    )
    lines = [f"Blackjack Assistant RADMIR RP {VERSION}", ""]
    for name in names:
        path = DIST / name
        if not path.exists():
            raise SystemExit(f"Release artifact missing: {path}")
        lines.append(f"{sha256(path)}  {name}  {path.stat().st_size} bytes")
    target = DIST / "RELEASE_CHECKSUMS.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def main() -> int:
    if not DIST.exists():
        raise SystemExit("dist directory does not exist; run build_installer.bat first")
    onedir = build_onedir_zip()
    source = build_source_zip()
    checksums = write_checksums()
    print(f"Wrote {onedir}")
    print(f"Wrote {source}")
    print(f"Wrote {checksums}")
    for path in (onedir, source):
        print(f"{path.name}: {path.stat().st_size} bytes sha256={sha256(path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
