import json
from pathlib import Path

import pytest

from config.settings import AppSettings, SettingsStore
from engine.cards import RANKS
from engine.profile import ProbabilityProfile
from engine.rules import Rules


def test_defaults():
    settings = AppSettings()
    assert settings.active_profile in settings.profiles
    assert settings.bet == 10.0
    assert settings.active().ten_probability() == pytest.approx(4 / 13)


def test_roundtrip(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    settings = AppSettings(
        rules=Rules(dealer_hits_soft_17=True, max_splits=2, surrender_allowed=False),
        bet=25.0,
        mc_samples=250_000,
        compact_opacity=0.8,
        always_on_top=False,
    )
    store.save(settings)
    loaded = store.load()
    assert loaded.rules.dealer_hits_soft_17
    assert loaded.rules.max_splits == 2
    assert loaded.rules.surrender_allowed is False
    assert loaded.bet == 25.0
    assert loaded.mc_samples == 250_000
    assert loaded.compact_opacity == 0.8
    assert loaded.always_on_top is False
    assert store.last_error is None


def test_custom_profile_roundtrip(tmp_path: Path):
    profile = ProbabilityProfile.uniform("Tens heavy")
    profile.weights["10"] = 3.0
    profile.weights["A"] = 0.5
    settings = AppSettings()
    settings.add_profile(profile)
    settings.set_active("Tens heavy")

    store = SettingsStore(tmp_path / "settings.json")
    store.save(settings)
    loaded = store.load()
    assert loaded.active_profile == "Tens heavy"
    assert loaded.active().weights["10"] == 3.0
    assert loaded.active().weights["A"] == 0.5
    assert loaded.active().ten_probability() > 4 / 13


def test_profile_management():
    settings = AppSettings()
    profile = ProbabilityProfile(name="Flat", weights={r: 1.0 for r in RANKS})
    settings.add_profile(profile)
    assert "Flat" in settings.profiles
    with pytest.raises(ValueError):
        settings.add_profile(profile)
    settings.set_active("Flat")
    assert settings.active().name == "Flat"
    settings.delete_profile("Flat")
    assert "Flat" not in settings.profiles
    assert settings.active_profile in settings.profiles
    with pytest.raises(ValueError):
        settings.delete_profile(settings.active_profile)


def test_corrupt_settings_falls_back(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text("{not valid json", encoding="utf-8")
    store = SettingsStore(path)
    loaded = store.load()
    assert loaded.bet == 10.0
    assert store.last_error is not None
    assert (tmp_path / "settings.corrupt.json").exists()


def test_rules_validation():
    with pytest.raises(ValueError):
        Rules(max_splits=-1).validate()
    with pytest.raises(ValueError):
        Rules(blackjack_payout=-2).validate()
    rules = Rules.from_dict({"dealer_hits_soft_17": True, "unknown": 1})
    assert rules.dealer_hits_soft_17 is True


def test_save_creates_parent(tmp_path: Path):
    target = tmp_path / "nested" / "dir" / "settings.json"
    store = SettingsStore(target)
    store.save(AppSettings())
    assert target.exists()
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["version"] == 2
    assert data["language"] == "ru"
    assert data["recognition_threshold"] == pytest.approx(0.55)


def test_language_and_recognition_roundtrip(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    settings = AppSettings(
        language="en",
        recognition_player_region={"left": 10, "top": 20, "width": 300, "height": 120},
        recognition_dealer_region={"left": 10, "top": 160, "width": 300, "height": 120},
        recognition_threshold=0.72,
        recognition_auto_scan=True,
        recognition_interval_ms=2000,
    )
    store.save(settings)
    loaded = store.load()
    assert loaded.language == "en"
    assert loaded.recognition_player_region == {
        "left": 10,
        "top": 20,
        "width": 300,
        "height": 120,
    }
    assert loaded.recognition_dealer_region["top"] == 160
    assert loaded.recognition_threshold == pytest.approx(0.72)
    assert loaded.recognition_auto_scan is True
    assert loaded.recognition_interval_ms == 2000


def test_unknown_language_and_bad_region_fall_back(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "language": "de",
                "recognition_player_region": {"left": 1, "width": 0},
                "recognition_threshold": 4.0,
                "recognition_interval_ms": 1,
            }
        ),
        encoding="utf-8",
    )
    loaded = SettingsStore(path).load()
    assert loaded.language == "ru"
    assert loaded.recognition_player_region is None
    assert loaded.recognition_threshold <= 0.99
    assert loaded.recognition_interval_ms >= 250
