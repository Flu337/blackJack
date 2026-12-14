"""Load Qt's own translations so standard dialog buttons follow the UI language."""

from __future__ import annotations

from PySide6.QtCore import QLibraryInfo, QTranslator

_ACTIVE: QTranslator | None = None


def install_qt_translations(app, language: str) -> None:
    global _ACTIVE
    if app is None:
        return
    if _ACTIVE is not None:
        app.removeTranslator(_ACTIVE)
        _ACTIVE = None
    if language == "en":
        return
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    for name in (f"qtbase_{language}", f"qt_{language}"):
        translator = QTranslator(app)
        if translator.load(name, path):
            app.installTranslator(translator)
            _ACTIVE = translator
            return


__all__ = ["install_qt_translations"]
