"""Blackjack Assistant RADMIR RP - application entry point.

Version 1.0.1: manual card entry, live and offline local card recognition
(OpenCV + MSS), exact EV engine, interactive SPLIT/DOUBLE play, Monte Carlo,
SQLite history and a Russian/English interface.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
import tempfile
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

APP_ID = "BlackjackAssistant.RADMIR.RP.1"

# The self-test runs headless so it can be executed in CI or from a packaged EXE.
if "--selftest" in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if "--smoke-offscreen" in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _set_windows_app_id() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def _log_path() -> Path:
    from config.paths import logs_dir

    return logs_dir() / "app.log"


def _configure_logging() -> logging.Logger:
    logger = logging.getLogger("blackjack_assistant")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger
    try:
        handler = RotatingFileHandler(
            _log_path(), maxBytes=512_000, backupCount=3, encoding="utf-8"
        )
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logger.addHandler(handler)
    return logger


def _asset_path(name: str) -> Path:
    return ROOT / "assets" / name


def _make_qicon():
    from PySide6.QtGui import QIcon

    from ui.icon import make_icon

    icon_file = _asset_path("app.ico")
    if icon_file.exists():
        icon = QIcon(str(icon_file))
        if not icon.isNull():
            return icon
    return make_icon()


def _install_excepthook(logger: logging.Logger) -> None:
    def hook(exc_type, exc, tb):
        logger.error(
            "Unhandled exception:\n%s",
            "".join(traceback.format_exception(exc_type, exc, tb)),
        )
        try:
            from PySide6.QtWidgets import QMessageBox

            from i18n import t

            QMessageBox.critical(
                None,
                t("error.title"),
                f"{exc_type.__name__}: {exc}\n\n"
                + t("error.details", path=_log_path()),
            )
        except Exception:
            pass

    sys.excepthook = hook


def _run_selftest(app, logger: logging.Logger) -> int:
    """Headless verification that the packaged bundle can import and start."""
    import shutil

    temp_dir = Path(tempfile.mkdtemp(prefix="blackjack-selftest-"))
    os.environ["BLACKJACK_ASSISTANT_DATA_DIR"] = str(temp_dir)
    checks: list[str] = []
    try:
        from engine.analysis import analyze, settled_result
        from engine.cards import Card
        from engine.profile import ProbabilityProfile
        from engine.rules import Rules
        from engine.simulator import MonteCarloSimulator

        rules = Rules()
        profile = ProbabilityProfile()
        analysis = analyze(
            [Card("10"), Card("Q")], [Card("6")], rules, profile
        )
        assert analysis.recommended == "STAND", analysis.recommended
        assert settled_result([Card("10"), Card("9")], [Card("10"), Card("8")], rules) == (
            "win",
            1.0,
        )
        sim = MonteCarloSimulator(rules, profile)
        sim_analysis = analyze(
            [Card("10"), Card("7")], [Card("9")], rules, profile
        )
        result = sim.simulate(
            [Card("10"), Card("7")], [Card("9")], action="STAND", samples=2_000, seed=1
        )
        assert abs(result.ev - sim_analysis.actions["STAND"].ev) < 0.2
        checks.append("engine")

        from config.settings import AppSettings, SettingsStore

        store = SettingsStore()
        settings = AppSettings()
        store.save(settings)
        loaded = store.load()
        assert loaded.active_profile in loaded.profiles
        checks.append("settings")

        from ui.state import DOUBLE_COMPLETE, DOUBLE_PENDING_CARD, GameState

        double_state = GameState(settings)
        double_state.add_card_to("dealer", "6")
        double_state.add_card_to("player", "5")
        double_state.add_card_to("player", "6")
        assert double_state.apply_action("DOUBLE")
        assert double_state.active_hand.status == DOUBLE_PENDING_CARD
        assert double_state.active_hand.stake == 20.0
        assert double_state.add_card_to("player", "10") is not None
        assert double_state.active_hand.status == DOUBLE_COMPLETE
        assert double_state.analysis() is None
        assert not double_state.apply_action("HIT")

        split_state = GameState(settings)
        split_state.add_card_to("dealer", "6")
        split_state.add_card_to("player", "8")
        split_state.add_card_to("player", "8")
        assert split_state.apply_action("SPLIT")
        assert len(split_state.hands) == 2
        assert split_state.add_card_to("player", "A") is not None
        split_analysis = split_state.analysis()
        assert split_analysis is not None
        assert split_analysis.actions["DOUBLE"].available
        assert split_state.apply_action("DOUBLE")
        assert split_state.hands[0].status == DOUBLE_PENDING_CARD
        assert split_state.hands[0].stake == 20.0
        assert split_state.add_card_to("player", "10") is not None
        assert split_state.hands[0].status == DOUBLE_COMPLETE
        assert split_state.hands[1].is_waiting
        checks.append("split_double")

        from database.db import Database, RoundRecord

        db = Database()
        db.add_round(
            RoundRecord(
                player_cards=[Card("10"), Card("Q")],
                dealer_cards=[Card("6"), Card("10")],
                player_total=20,
                dealer_total=16,
                action="STAND",
                recommended="STAND",
                outcome="win",
                bet=10.0,
                net=10.0,
                ev=0.7,
                rules=rules.to_dict(),
                profile_name=profile.name,
            )
        )
        assert db.stats().total_rounds == 1
        export_path = temp_dir / "export.csv"
        assert db.export_csv(export_path) == 1
        db.close()
        checks.append("database")

        import cv2
        import mss

        from recognition.detector import CardRecognizer
        from recognition.regions import CaptureRegion

        assert cv2.__version__
        assert hasattr(mss, "MSS")
        region = CaptureRegion(0, 0, 800, 400)
        assert region.to_dict() and CaptureRegion.from_dict(region.to_dict()) == region
        assert CardRecognizer(min_confidence=0.55).min_confidence == 0.55
        checks.append("recognition")

        from ui.main_window import MainWindow

        window = MainWindow(store, Database())
        window.show()
        app.processEvents()
        window._quitting = True
        window.close()
        app.processEvents()
        checks.append("ui")
        logger.info("SELFTEST OK: %s", ", ".join(checks))
        print("SELFTEST OK: " + ", ".join(checks))
        return 0
    except Exception:
        logger.error("SELFTEST FAILED:\n%s", traceback.format_exc())
        print("SELFTEST FAILED:\n" + traceback.format_exc())
        return 1
    finally:
        try:
            import gc

            gc.collect()
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    _set_windows_app_id()
    logger = _configure_logging()
    logger.info("Starting %s", argv)

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from config.paths import APP_NAME, APP_TITLE, APP_VERSION
    from i18n import t

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("BlackjackAssistant")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(_make_qicon())
    app_font = app.font()
    app_font.setFamilies(["Segoe UI", "Noto Sans", "DejaVu Sans", "Arial"])
    app_font.setPointSize(10)
    app.setFont(app_font)

    from ui.theme import apply_theme

    apply_theme(app)

    if "--selftest" in argv:
        return _run_selftest(app, logger)

    _install_excepthook(logger)

    from config.settings import SettingsStore
    from database.db import Database
    from ui.main_window import MainWindow

    store = SettingsStore()
    db = Database()
    window = MainWindow(store, db)
    window.show()
    if store.last_error:
        logger.warning(store.last_error)
        window.statusBar().showMessage(
            t(
                "status.settings_corrupt",
                error=store.last_error_detail or store.last_error,
            ),
            10000,
        )

    if "--smoke-window" in argv or "--smoke-offscreen" in argv:
        from PySide6.QtCore import QTimer

        QTimer.singleShot(2500, app.quit)
        code = app.exec()
        logger.info("Smoke window exited with %s", code)
        return code

    code = app.exec()
    logger.info("Application exited with %s", code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
