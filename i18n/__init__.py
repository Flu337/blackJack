"""Centralized Russian/English localization.

All user-visible strings live in ``i18n/locales/*.json``.  The UI asks for a
translation by key through :func:`t`; language changes take effect immediately
and are persisted by :class:`config.settings.AppSettings`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

SUPPORTED_LANGUAGES: tuple[str, ...] = ("ru", "en")
DEFAULT_LANGUAGE = "ru"
LANGUAGE_NAMES = {"ru": "Русский", "en": "English"}
LOCALE_DIR = Path(__file__).resolve().parent / "locales"


def _load_catalog(language: str) -> dict[str, Any]:
    path = LOCALE_DIR / f"{language}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


_CATALOGS: dict[str, dict[str, Any]] = {
    language: _load_catalog(language) for language in SUPPORTED_LANGUAGES
}


class Translator(QObject):
    language_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._language = DEFAULT_LANGUAGE

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        language = str(language or "").lower()
        if language not in SUPPORTED_LANGUAGES:
            language = DEFAULT_LANGUAGE
        if language == self._language:
            return
        self._language = language
        self.language_changed.emit(language)

    def catalog(self) -> dict[str, Any]:
        return _CATALOGS.get(self._language) or _CATALOGS.get(DEFAULT_LANGUAGE, {})

    def raw(self, key: str) -> Any:
        value = self.catalog().get(key)
        if value is None:
            value = _CATALOGS.get("en", {}).get(key)
        return value

    def t(self, key: str, **kwargs: Any) -> str:
        value = self.raw(key)
        if isinstance(value, dict):
            value = value.get("other") or value.get("one") or next(iter(value.values()), key)
        if not isinstance(value, str):
            return key
        if not kwargs:
            return value
        try:
            return value.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return value

    def nt(self, key: str, number: int, **kwargs: Any) -> str:
        value = self.raw(key)
        if isinstance(value, dict):
            form = _plural_form(self._language, int(number))
            text = value.get(form)
            if text is None:
                text = value.get("other") or value.get("many") or value.get("one")
            value = text if isinstance(text, str) else key
        if not isinstance(value, str):
            return key
        kwargs = {**kwargs, "n": int(number)}
        try:
            return value.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return value


def _plural_form(language: str, number: int) -> str:
    if language == "ru":
        if number % 10 == 1 and number % 100 != 11:
            return "one"
        if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14:
            return "few"
        return "many"
    return "one" if number == 1 else "other"


_TRANSLATOR = Translator()


def translator() -> Translator:
    return _TRANSLATOR


def language() -> str:
    return _TRANSLATOR.language


def set_language(language_code: str) -> None:
    _TRANSLATOR.set_language(language_code)


def language_name(language_code: str) -> str:
    return LANGUAGE_NAMES.get(language_code, LANGUAGE_NAMES[DEFAULT_LANGUAGE])


def t(key: str, **kwargs: Any) -> str:
    return _TRANSLATOR.t(key, **kwargs)


def nt(key: str, number: int, **kwargs: Any) -> str:
    return _TRANSLATOR.nt(key, number, **kwargs)


def available_keys() -> set[str]:
    return set(_CATALOGS.get("ru", {})) | set(_CATALOGS.get("en", {}))


__all__ = [
    "DEFAULT_LANGUAGE",
    "LANGUAGE_NAMES",
    "LOCALE_DIR",
    "SUPPORTED_LANGUAGES",
    "Translator",
    "available_keys",
    "language",
    "language_name",
    "nt",
    "set_language",
    "t",
    "translator",
]
