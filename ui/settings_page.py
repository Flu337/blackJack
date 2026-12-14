"""Settings page: table rules, probability profiles, simulation and interface."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.paths import app_data_dir, database_path, settings_path
from config.settings import AppSettings
from engine.cards import RANKS
from engine.profile import ProbabilityProfile
from engine.rules import Rules
from engine.simulator import DEFAULT_SAMPLE_SIZES

from . import theme


class SettingsPage(QWidget):
    settings_saved = Signal(object)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._editing_profile = ""
        self._build()
        self.reload_from_settings()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(16)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Settings")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Configure the table rules and the card-generation assumption. "
            "Everything is stored locally."
        )
        subtitle.setObjectName("pageSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        self.save_button = QPushButton("Save settings")
        self.save_button.setProperty("role", "primary")
        self.save_button.clicked.connect(self._save)
        header.addWidget(self.save_button)
        layout.addLayout(header)

        # rules ---------------------------------------------------------
        rules_panel = QFrame()
        rules_panel.setObjectName("panel")
        rules_layout = QVBoxLayout(rules_panel)
        rules_layout.setContentsMargins(18, 16, 18, 16)
        rules_layout.setSpacing(12)
        rules_title = QLabel("TABLE RULES (CONFIGURABLE ASSUMPTIONS)")
        rules_title.setObjectName("sectionTitle")
        rules_layout.addWidget(rules_title)
        rules_note = QLabel(
            "These rules are assumptions. RADMIR's server rules are not verified by this tool; "
            "disable any action the table does not support."
        )
        rules_note.setObjectName("smallHint")
        rules_note.setWordWrap(True)
        rules_layout.addWidget(rules_note)
        rules_grid = QGridLayout()
        rules_grid.setHorizontalSpacing(26)
        rules_grid.setVerticalSpacing(12)

        self.h17 = QCheckBox("Dealer hits soft 17 (H17)")
        self.bj_payout = QDoubleSpinBox()
        self.bj_payout.setRange(1.0, 2.0)
        self.bj_payout.setSingleStep(0.1)
        self.bj_payout.setDecimals(2)
        self.bj_payout.setPrefix("")
        self.bj_payout.setSuffix(" : 1")
        self.bj_payout.setToolTip("Net payout for a natural blackjack (1.5 = 3:2).")
        self.double_allowed = QCheckBox("Double allowed")
        self.double_after_split = QCheckBox("Double after split (DAS)")
        self.split_allowed = QCheckBox("Split allowed")
        self.max_splits = QSpinBox()
        self.max_splits.setRange(0, 8)
        self.hit_split_aces = QCheckBox("Hit split aces")
        self.resplit_aces = QCheckBox("Re-split aces")
        self.surrender_allowed = QCheckBox("Late surrender allowed")
        self.surrender_fraction = QDoubleSpinBox()
        self.surrender_fraction.setRange(0.0, 1.0)
        self.surrender_fraction.setSingleStep(0.05)
        self.surrender_fraction.setDecimals(2)
        self.dealer_peek = QCheckBox("Dealer peeks for blackjack")

        rules_grid.addWidget(self.h17, 0, 0)
        rules_grid.addWidget(self._field("Blackjack payout", self.bj_payout), 0, 1)
        rules_grid.addWidget(self.double_allowed, 1, 0)
        rules_grid.addWidget(self.double_after_split, 2, 0)
        rules_grid.addWidget(self.split_allowed, 1, 1)
        rules_grid.addWidget(self._field("Maximum splits", self.max_splits), 2, 1)
        rules_grid.addWidget(self.hit_split_aces, 3, 0)
        rules_grid.addWidget(self.resplit_aces, 4, 0)
        rules_grid.addWidget(self.surrender_allowed, 3, 1)
        rules_grid.addWidget(self._field("Surrender loss fraction", self.surrender_fraction), 4, 1)
        rules_grid.addWidget(self.dealer_peek, 5, 0)
        rules_grid.setColumnStretch(0, 1)
        rules_layout.addLayout(rules_grid)
        layout.addWidget(rules_panel)

        # profile -------------------------------------------------------
        profile_panel = QFrame()
        profile_panel.setObjectName("panel")
        profile_layout = QVBoxLayout(profile_panel)
        profile_layout.setContentsMargins(18, 16, 18, 16)
        profile_layout.setSpacing(12)
        profile_title = QLabel("CARD PROBABILITY PROFILE")
        profile_title.setObjectName("sectionTitle")
        profile_layout.addWidget(profile_title)
        profile_note = QLabel(
            "Default assumption: every rank A,2..9,10,J,Q,K is equally likely "
            "(1/13 each; ten-valued cards 4/13 combined). Weights are normalized to 100%."
        )
        profile_note.setObjectName("smallHint")
        profile_note.setWordWrap(True)
        profile_layout.addWidget(profile_note)

        profile_row = QHBoxLayout()
        profile_row.addWidget(QLabel("Active profile"))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(240)
        self.profile_combo.currentTextChanged.connect(self._profile_changed)
        profile_row.addWidget(self.profile_combo, 1)
        self.update_profile_button = QPushButton("Update profile")
        self.update_profile_button.clicked.connect(self._update_profile)
        self.new_profile_button = QPushButton("Save as new\u2026")
        self.new_profile_button.clicked.connect(self._new_profile)
        self.delete_profile_button = QPushButton("Delete")
        self.delete_profile_button.setProperty("role", "danger")
        self.delete_profile_button.clicked.connect(self._delete_profile)
        self.reset_profile_button = QPushButton("Reset uniform")
        self.reset_profile_button.clicked.connect(self._reset_uniform)
        profile_row.addWidget(self.update_profile_button)
        profile_row.addWidget(self.new_profile_button)
        profile_row.addWidget(self.delete_profile_button)
        profile_layout.addLayout(profile_row)

        weight_grid = QGridLayout()
        weight_grid.setHorizontalSpacing(8)
        weight_grid.setVerticalSpacing(8)
        self.weight_spins: dict[str, QDoubleSpinBox] = {}
        for index, rank in enumerate(RANKS):
            cell = QVBoxLayout()
            cell.setSpacing(2)
            label = QLabel(rank)
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            label.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-weight: 700;")
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 1000.0)
            spin.setDecimals(2)
            spin.setSingleStep(0.1)
            spin.setAlignment(Qt.AlignmentFlag.AlignRight)
            spin.valueChanged.connect(self._update_preview)
            self.weight_spins[rank] = spin
            cell.addWidget(label)
            cell.addWidget(spin)
            weight_grid.addLayout(cell, index // 7, index % 7)
        profile_layout.addLayout(weight_grid)
        self.normalized_label = QLabel("")
        self.normalized_label.setObjectName("hint")
        self.normalized_label.setWordWrap(True)
        profile_layout.addWidget(self.normalized_label)
        weight_hint = QLabel(
            "Weights are relative. Editing a built-in profile is allowed; choose "
            "\u201cSave as new\u201d to keep the default intact."
        )
        weight_hint.setObjectName("smallHint")
        weight_hint.setWordWrap(True)
        profile_layout.addWidget(weight_hint)
        layout.addWidget(profile_panel)

        # simulation ----------------------------------------------------
        sim_panel = QFrame()
        sim_panel.setObjectName("panel")
        sim_layout = QVBoxLayout(sim_panel)
        sim_layout.setContentsMargins(18, 16, 18, 16)
        sim_layout.setSpacing(12)
        sim_title = QLabel("SIMULATION & BETTING")
        sim_title.setObjectName("sectionTitle")
        sim_layout.addWidget(sim_title)
        sim_grid = QGridLayout()
        sim_grid.setHorizontalSpacing(26)
        sim_grid.setVerticalSpacing(12)
        self.bet_spin = QDoubleSpinBox()
        self.bet_spin.setRange(0.01, 1_000_000.0)
        self.bet_spin.setDecimals(2)
        self.bet_spin.setPrefix("$ ")
        self.samples_combo = QComboBox()
        for size in DEFAULT_SAMPLE_SIZES:
            self.samples_combo.addItem(f"{size:,}", size)
        sim_grid.addWidget(self._field("Default bet", self.bet_spin), 0, 0)
        sim_grid.addWidget(self._field("Default sample count", self.samples_combo), 0, 1)
        sim_grid.setColumnStretch(0, 1)
        sim_grid.setColumnStretch(1, 1)
        sim_layout.addLayout(sim_grid)
        layout.addWidget(sim_panel)

        # interface -----------------------------------------------------
        ui_panel = QFrame()
        ui_panel.setObjectName("panel")
        ui_layout = QVBoxLayout(ui_panel)
        ui_layout.setContentsMargins(18, 16, 18, 16)
        ui_layout.setSpacing(12)
        ui_title = QLabel("INTERFACE")
        ui_title.setObjectName("sectionTitle")
        ui_layout.addWidget(ui_title)
        self.always_on_top = QCheckBox("Compact window always on top")
        self.minimize_to_tray = QCheckBox("Minimize to system tray")
        self.show_compact_on_start = QCheckBox("Open compact window at startup")
        ui_row = QHBoxLayout()
        ui_row.addWidget(self.always_on_top)
        ui_row.addWidget(self.minimize_to_tray)
        ui_row.addWidget(self.show_compact_on_start)
        ui_row.addStretch(1)
        ui_layout.addLayout(ui_row)
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(QLabel("Compact opacity"))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setFixedWidth(220)
        self.opacity_slider.valueChanged.connect(self._opacity_changed)
        self.opacity_label = QLabel("92%")
        self.opacity_label.setFixedWidth(48)
        opacity_row.addWidget(self.opacity_slider)
        opacity_row.addWidget(self.opacity_label)
        opacity_row.addStretch(1)
        ui_layout.addLayout(opacity_row)
        layout.addWidget(ui_panel)

        # storage -------------------------------------------------------
        storage_panel = QFrame()
        storage_panel.setObjectName("panel")
        storage_layout = QVBoxLayout(storage_panel)
        storage_layout.setContentsMargins(18, 16, 18, 16)
        storage_layout.setSpacing(8)
        storage_title = QLabel("STORAGE")
        storage_title.setObjectName("sectionTitle")
        storage_layout.addWidget(storage_title)
        paths = QLabel(
            f"Data folder: {app_data_dir()}\n"
            f"Database: {database_path()}\n"
            f"Settings: {settings_path()}"
        )
        paths.setObjectName("smallHint")
        paths.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        paths.setWordWrap(True)
        storage_layout.addWidget(paths)
        storage_row = QHBoxLayout()
        open_folder = QPushButton("Open data folder")
        open_folder.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_data_dir())))
        )
        storage_row.addWidget(open_folder)
        storage_row.addStretch(1)
        storage_layout.addLayout(storage_row)
        layout.addWidget(storage_panel)
        layout.addStretch(1)

    def _field(self, label: str, widget: QWidget) -> QWidget:
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        text = QLabel(label)
        text.setObjectName("hint")
        row.addWidget(text)
        row.addWidget(widget)
        row.addStretch(1)
        return container

    # ------------------------------------------------------------------
    def reload_from_settings(self) -> None:
        settings = self.settings
        rules = settings.rules
        self.h17.setChecked(rules.dealer_hits_soft_17)
        self.bj_payout.setValue(rules.blackjack_payout)
        self.double_allowed.setChecked(rules.double_allowed)
        self.double_after_split.setChecked(rules.double_after_split)
        self.split_allowed.setChecked(rules.split_allowed)
        self.max_splits.setValue(rules.max_splits)
        self.hit_split_aces.setChecked(rules.hit_split_aces)
        self.resplit_aces.setChecked(rules.resplit_aces)
        self.surrender_allowed.setChecked(rules.surrender_allowed)
        self.surrender_fraction.setValue(rules.surrender_fraction)
        self.dealer_peek.setChecked(rules.dealer_peek)

        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for name in sorted(settings.profiles):
            self.profile_combo.addItem(name)
        index = self.profile_combo.findText(settings.active_profile)
        if index >= 0:
            self.profile_combo.setCurrentIndex(index)
        self.profile_combo.blockSignals(False)
        self._editing_profile = self.profile_combo.currentText()
        self._load_weights(self._editing_profile)

        self.bet_spin.setValue(max(0.01, settings.bet))
        sample_index = self.samples_combo.findData(settings.mc_samples)
        self.samples_combo.setCurrentIndex(sample_index if sample_index >= 0 else 1)
        self.always_on_top.setChecked(settings.always_on_top)
        self.minimize_to_tray.setChecked(settings.minimize_to_tray)
        self.show_compact_on_start.setChecked(settings.show_compact_on_start)
        self.opacity_slider.setValue(int(round(settings.compact_opacity * 100)))
        self.opacity_label.setText(f"{self.opacity_slider.value()}%")

    def _load_weights(self, name: str) -> None:
        profile = self.settings.profiles.get(name)
        if profile is None:
            return
        for rank, spin in self.weight_spins.items():
            spin.blockSignals(True)
            spin.setValue(float(profile.weights.get(rank, 1.0)))
            spin.blockSignals(False)
        self._update_preview()

    def _read_weights(self) -> dict[str, float]:
        return {rank: float(spin.value()) for rank, spin in self.weight_spins.items()}

    def _preview_profile(self) -> ProbabilityProfile | None:
        try:
            return ProbabilityProfile(name=self._editing_profile or "Preview",
                                      weights=self._read_weights())
        except ValueError:
            return None

    def _update_preview(self) -> None:
        profile = self._preview_profile()
        if profile is None:
            self.normalized_label.setText("Weights must contain at least one positive value.")
            return
        probs = profile.normalized()
        parts = [f"{rank} {probs[rank] * 100:.2f}%" for rank in RANKS]
        self.normalized_label.setText(
            "  \u00b7  ".join(parts[:7])
            + "\n"
            + "  \u00b7  ".join(parts[7:])
            + f"\nTen-valued combined: {profile.ten_probability() * 100:.2f}%"
        )

    def _opacity_changed(self, value: int) -> None:
        self.opacity_label.setText(f"{value}%")

    def _profile_changed(self, name: str) -> None:
        if not name:
            return
        self._editing_profile = name
        self.settings.active_profile = name
        self._load_weights(name)

    # ------------------------------------------------------------------
    def _update_profile(self) -> None:
        name = self.profile_combo.currentText()
        profile = self.settings.profiles.get(name)
        if profile is None:
            return
        preview = self._preview_profile()
        if preview is None:
            QMessageBox.warning(self, "Invalid profile", "At least one weight must be positive.")
            return
        profile.weights = dict(preview.weights)
        self.settings.active_profile = name
        self._update_preview()
        self.settings_saved.emit(self.settings)

    def _new_profile(self) -> None:
        preview = self._preview_profile()
        if preview is None:
            QMessageBox.warning(self, "Invalid profile", "At least one weight must be positive.")
            return
        name, ok = QInputDialog.getText(self, "Save profile", "Profile name:")
        name = name.strip()
        if not ok or not name:
            return
        if name in self.settings.profiles:
            confirm = QMessageBox.question(
                self,
                "Overwrite profile",
                f"A profile named {name!r} exists. Overwrite it?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        preview.name = name
        self.settings.add_profile(preview, overwrite=True)
        self.settings.active_profile = name
        self.profile_combo.blockSignals(True)
        self.profile_combo.addItem(name)
        self.profile_combo.setCurrentText(name)
        self.profile_combo.blockSignals(False)
        self._editing_profile = name
        self.settings_saved.emit(self.settings)

    def _delete_profile(self) -> None:
        name = self.profile_combo.currentText()
        if len(self.settings.profiles) <= 1:
            QMessageBox.information(self, "Delete profile", "At least one profile must remain.")
            return
        confirm = QMessageBox.question(
            self,
            "Delete profile",
            f"Delete probability profile {name!r}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.settings.delete_profile(name)
        self.settings_saved.emit(self.settings)
        self.reload_from_settings()

    def _reset_uniform(self) -> None:
        for spin in self.weight_spins.values():
            spin.blockSignals(True)
            spin.setValue(1.0)
            spin.blockSignals(False)
        self._update_preview()

    def _rules_from_widgets(self) -> Rules:
        return Rules(
            dealer_hits_soft_17=self.h17.isChecked(),
            blackjack_payout=self.bj_payout.value(),
            double_allowed=self.double_allowed.isChecked(),
            double_after_split=self.double_after_split.isChecked(),
            split_allowed=self.split_allowed.isChecked(),
            max_splits=self.max_splits.value(),
            hit_split_aces=self.hit_split_aces.isChecked(),
            resplit_aces=self.resplit_aces.isChecked(),
            surrender_allowed=self.surrender_allowed.isChecked(),
            surrender_fraction=self.surrender_fraction.value(),
            dealer_peek=self.dealer_peek.isChecked(),
        ).validate()

    def _save(self) -> None:
        try:
            rules = self._rules_from_widgets()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid rules", str(exc))
            return
        name = self.profile_combo.currentText()
        profile = self.settings.profiles.get(name)
        preview = self._preview_profile()
        if profile is not None and preview is not None:
            profile.weights = dict(preview.weights)
        elif preview is None:
            QMessageBox.warning(self, "Invalid profile", "At least one weight must be positive.")
            return
        self.settings.rules = rules
        self.settings.active_profile = name
        self.settings.bet = float(self.bet_spin.value())
        self.settings.mc_samples = int(self.samples_combo.currentData())
        self.settings.always_on_top = self.always_on_top.isChecked()
        self.settings.minimize_to_tray = self.minimize_to_tray.isChecked()
        self.settings.show_compact_on_start = self.show_compact_on_start.isChecked()
        self.settings.compact_opacity = self.opacity_slider.value() / 100.0
        self._editing_profile = name
        self.settings_saved.emit(self.settings)
        self._update_preview()


__all__ = ["SettingsPage"]
