"""Localization coverage and runtime language switching."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from i18n import (
    DEFAULT_LANGUAGE,
    LOCALE_DIR,
    available_keys,
    language,
    nt,
    set_language,
    t,
)

ROOT = Path(__file__).resolve().parents[1]


def _catalog(code: str) -> dict:
    return json.loads((LOCALE_DIR / f"{code}.json").read_text(encoding="utf-8"))


def test_russian_is_the_default_language():
    assert DEFAULT_LANGUAGE == "ru"
    set_language("ru")
    assert language() == "ru"
    assert t("nav.table") == "Стол"


def test_catalogs_have_identical_keys_and_no_empty_values():
    ru = _catalog("ru")
    en = _catalog("en")
    assert set(ru) == set(en)
    assert len(ru) > 300
    for catalog in (ru, en):
        for key, value in catalog.items():
            if isinstance(value, dict):
                assert value, key
                assert all(isinstance(text, str) and text for text in value.values())
            else:
                assert isinstance(value, str) and value, key


def test_runtime_switch_and_plural_forms():
    set_language("en")
    assert t("nav.settings") == "Settings"
    assert nt("common.cards", 1) == "1 card"
    assert nt("common.cards", 3) == "3 cards"
    set_language("ru")
    assert t("nav.settings") == "Настройки"
    assert nt("common.cards", 1) == "1 карта"
    assert nt("common.cards", 3) == "3 карты"
    assert nt("common.cards", 5) == "5 карт"
    set_language("en")
    assert t("action.hit") == "HIT"
    assert t("action.stand") == "STAND"
    set_language("ru")
    assert t("action.hit") == "HIT"
    assert t("action.stand") == "STAND"


def test_every_literal_key_used_by_the_ui_exists():
    used: set[str] = set()
    keyed_calls = {
        "t",
        "nt",
        "localized_label",
        "localized_button",
        "localized_checkbox",
        "_bind_text",
        "_bind_tip",
        "_bind_placeholder",
        "_set_status",
    }
    for path in list((ROOT / "ui").glob("*.py")) + [ROOT / "main.py"]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else None
            if name is None and isinstance(func, ast.Attribute):
                name = func.attr
            if name not in keyed_calls or not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                used.add(first.value)
    missing = sorted(used - available_keys())
    assert not missing, missing


def test_technical_terms_stay_recognizable_in_russian():
    set_language("ru")
    for action in ("HIT", "STAND", "DOUBLE", "SPLIT"):
        assert t(f"action.{action.lower()}") == action
    assert "SPLIT" in t("rules.description", s17="S17", payout="3:2", double="вкл",
                        das="", splits=3, surrender="", peek="")
    assert "сдач" in t("action.desc.surrender", fraction=0.5).lower()
    set_language("ru")


def test_formatting_handles_unexpected_placeholders_gracefully():
    set_language("en")
    assert "{unknown}" in t("status.data", path="{unknown}")
    assert t("does.not.exist") == "does.not.exist"
    with pytest.raises(KeyError):
        _catalog("ru")["missing.key"]
