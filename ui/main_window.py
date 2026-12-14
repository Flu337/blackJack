"""Application shell: sidebar navigation, tray integration, compact overlay."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from config.paths import APP_TITLE, APP_VERSION, app_data_dir
from config.settings import AppSettings, SettingsStore
from database.db import Database, RoundRecord

from . import theme
from .analytics_page import AnalyticsPage
from .compact_window import CompactWindow
from .history_page import HistoryPage
from .icon import make_icon, make_pixmap
from .settings_page import SettingsPage
from .state import GameState
from .table_page import TablePage


class MainWindow(QMainWindow):
    def __init__(
        self,
        store: SettingsStore | None = None,
        db: Database | None = None,
    ) -> None:
        super().__init__()
        self.store = store or SettingsStore()
        self.settings: AppSettings = self.store.load()
        self.db = db or Database()
        self._quitting = False
        self._tray_notice_shown = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(350)
        self._save_timer.timeout.connect(self._write_settings)

        self.setWindowTitle(f"{APP_TITLE} v{APP_VERSION}")
        self.setWindowIcon(make_icon())
        self.resize(1340, 880)
        self.setMinimumSize(1120, 720)

        self.state = GameState(self.settings, self)
        self._build_ui()
        self._build_tray()
        self._wire()
        self.analytics.refresh()
        self.history.refresh()
        self._update_status()
        if self.settings.show_compact_on_start:
            QTimer.singleShot(200, self._show_compact)

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(216)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 18, 14, 14)
        side.setSpacing(6)

        brand = QHBoxLayout()
        icon_label = QLabel()
        icon_label.setPixmap(make_pixmap(40))
        icon_label.setFixedSize(42, 42)
        brand.addWidget(icon_label)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        app_title = QLabel("BLACKJACK")
        app_title.setObjectName("appTitle")
        app_subtitle = QLabel("ASSISTANT \u00b7 RADMIR RP")
        app_subtitle.setObjectName("appSubtitle")
        brand_text.addWidget(app_title)
        brand_text.addWidget(app_subtitle)
        brand.addLayout(brand_text)
        side.addLayout(brand)
        side.addSpacing(16)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, label in enumerate(("Table", "Analytics", "History", "Settings")):
            button = QPushButton(label)
            button.setProperty("role", "nav")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked, i=index: self.open_page(i))
            self.nav_group.addButton(button)
            self.nav_buttons.append(button)
            side.addWidget(button)
        self.nav_buttons[0].setChecked(True)

        side.addStretch(1)
        stage = QLabel("STAGE 1 \u00b7 MANUAL INPUT")
        stage.setObjectName("badge")
        stage.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(stage)
        self.compact_button = QPushButton("Compact mode  (Ctrl+M)")
        self.compact_button.clicked.connect(self._toggle_compact)
        side.addWidget(self.compact_button)
        version = QLabel(f"v{APP_VERSION} \u00b7 independent-draw model")
        version.setObjectName("smallHint")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(version)
        layout.addWidget(sidebar)

        self.stack = QStackedWidget()
        self.table = TablePage(self.state, self.settings)
        self.analytics = AnalyticsPage(self.db, self.settings)
        self.history = HistoryPage(self.db)
        self.settings_page = SettingsPage(self.settings)
        for page in (self.table, self.analytics, self.history, self.settings_page):
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)

        self.compact = CompactWindow(self.settings)

        self.statusBar().showMessage(
            "Ready. Enter the dealer upcard and your cards to get a recommendation.", 6000
        )
        self.profile_status = QLabel("")
        self.profile_status.setObjectName("smallHint")
        self.data_status = QLabel(f"Data: {app_data_dir()}")
        self.data_status.setObjectName("smallHint")
        self.statusBar().addPermanentWidget(self.profile_status)
        self.statusBar().addPermanentWidget(self.data_status)
        self.statusBar().setSizeGripEnabled(True)

        QShortcut(QKeySequence("Ctrl+M"), self).activated.connect(self._toggle_compact)
        QShortcut(QKeySequence("Ctrl+Z"), self).activated.connect(self.state.undo)
        for index in range(4):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda i=index: self.open_page(i))

    def _wire(self) -> None:
        self.state.round_completed.connect(self._record_round)
        self.state.message.connect(self._status_message)
        self.state.changed.connect(lambda: self.compact.refresh(self.state))
        self.table.settings_changed.connect(self._schedule_save)
        self.settings_page.settings_saved.connect(self._apply_settings)
        self.compact.open_main.connect(self._show_main)
        self.compact.opacity_changed.connect(self._compact_opacity)
        self.compact.topmost_changed.connect(self._compact_topmost)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._cleanup)

    def _build_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon(), self)
        menu = QMenu()
        show_action = QAction("Show table", self)
        show_action.triggered.connect(self._show_main)
        compact_action = QAction("Compact mode", self)
        compact_action.triggered.connect(self._toggle_compact)
        analytics_action = QAction("Analytics", self)
        analytics_action.triggered.connect(lambda: self._show_page(1))
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit)
        menu.addAction(show_action)
        menu.addAction(compact_action)
        menu.addAction(analytics_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(f"{APP_TITLE} v{APP_VERSION}")
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    # ------------------------------------------------------------------
    def open_page(self, index: int) -> None:
        index = max(0, min(3, index))
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if index == 1:
            self.analytics.settings = self.settings
            self.analytics.refresh()
        elif index == 2:
            self.history.refresh()
        elif index == 3:
            self.settings_page.reload_from_settings()
        elif index == 0:
            self.table.refresh()

    def _show_page(self, index: int) -> None:
        self._show_main()
        self.open_page(index)

    def _show_main(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.compact.hide()

    def _show_compact(self) -> None:
        self.compact.apply_settings(self.settings)
        self.compact.refresh(self.state)
        self.compact.show()
        self.compact.raise_()
        self.compact.activateWindow()

    def _toggle_compact(self) -> None:
        if self.compact.isVisible():
            self.compact.hide()
        else:
            self._show_compact()

    def _tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_main()

    # ------------------------------------------------------------------
    def _record_round(self, record: RoundRecord) -> None:
        try:
            self.db.add_round(record)
        except Exception as exc:  # pragma: no cover - IO failure path
            self._status_message(f"Could not save round: {exc}")
            return
        self.analytics.refresh()
        self.history.refresh()
        self._status_message(
            f"Round #{record.id} saved \u00b7 {record.outcome.upper()} \u00b7 {record.net:+.2f}"
        )

    def _status_message(self, text: str) -> None:
        self.statusBar().showMessage(text, 7000)

    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _write_settings(self) -> None:
        try:
            self.store.save(self.settings)
        except OSError as exc:  # pragma: no cover - disk failure path
            self._status_message(f"Could not save settings: {exc}")
            return
        self._update_status()

    def _apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.state.set_settings(settings)
        self.compact.apply_settings(settings)
        self.table.refresh()
        self.analytics.settings = settings
        if self.stack.currentWidget() is self.analytics:
            self.analytics.refresh()
        self._write_settings()
        self._status_message("Settings saved.")

    def _compact_opacity(self, opacity: float) -> None:
        self.settings.compact_opacity = float(opacity)
        self._schedule_save()

    def _compact_topmost(self, enabled: bool) -> None:
        self.settings.always_on_top = bool(enabled)
        self._schedule_save()

    def _update_status(self) -> None:
        profile = self.settings.active()
        rules = self.settings.rules.describe()
        self.profile_status.setText(f"{profile.name} \u00b7 {rules}")
        self.data_status.setText(f"DB: {self.db.path}")
        self.compact_button.setToolTip(
            f"Compact overlay \u00b7 always on top: {self.settings.always_on_top}"
        )

    # ------------------------------------------------------------------
    def _tray_notice(self) -> None:
        if self._tray_notice_shown or self.tray is None:
            return
        self._tray_notice_shown = True
        self.tray.showMessage(
            "Blackjack Assistant",
            "Still running in the system tray. Use the tray menu to reopen or quit.",
            QSystemTrayIcon.MessageIcon.Information,
            3000,
        )

    def _quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        try:
            self.store.save(self.settings)
        except OSError:
            pass
        self._cleanup()
        if self.tray is not None:
            self.tray.hide()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _cleanup(self) -> None:
        try:
            self.db.close()
        except Exception:
            pass

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._quitting:
            event.accept()
            return
        if self.settings.minimize_to_tray and self.tray is not None:
            event.ignore()
            self.hide()
            self.compact.hide()
            self._tray_notice()
            return
        self._quitting = True
        try:
            self.store.save(self.settings)
        except OSError:
            pass
        self._cleanup()
        event.accept()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.compact.refresh(self.state)
        self._update_status()


__all__ = ["MainWindow"]
