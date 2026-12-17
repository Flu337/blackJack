"""Stage 2 recognition page: regions, local capture, confidence review, apply."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from engine.cards import RANKS
from i18n import nt, t

from recognition.capture import CaptureUnavailable, capture_region
from recognition.detector import (
    CardDetection,
    CardRecognizer,
    OpenCVUnavailable,
    normalize_detected_rank,
)
from recognition.regions import CaptureRegion
from recognition.sync import RecognitionSession, SyncPlan

from . import theme
from .card_assets import SUITS, suit_icon
from .localized import LocalizedMixin
from .region_selector import RegionSelectionOverlay, _bgr_to_pixmap
from .state import GameState

RECOGNITION_INTERVALS = (500, 1000, 1500, 2000, 3000, 5000)
TARGETS = ("player", "dealer")


class RecognitionPage(LocalizedMixin, QWidget):
    settings_saved = Signal(object)
    message = Signal(str)

    def __init__(
        self,
        state: GameState,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._init_localized()
        self.state = state
        self.settings = settings
        self.recognizer = CardRecognizer(min_confidence=settings.recognition_threshold)
        self._sessions = {target: RecognitionSession(target) for target in TARGETS}
        self._detections: dict[str, list[CardDetection]] = {
            target: [] for target in TARGETS
        }
        self._combos: dict[str, dict[int, QComboBox]] = {
            target: {} for target in TARGETS
        }
        self._suit_combos: dict[str, dict[int, QComboBox]] = {
            target: {} for target in TARGETS
        }
        self._preview_pixmaps: dict[str, object] = {}
        self._preview_labels: dict[str, QLabel] = {}
        self._status_state: tuple[str, dict] | None = None
        self._overlay: RegionSelectionOverlay | None = None
        self._last_generation = state.generation
        self._busy = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._auto_scan)
        self._build()
        self._load_from_settings()
        self.state.changed.connect(self._on_state_changed)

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
        layout.setContentsMargins(24, 20, 24, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(self.localized_label("recognition.title", "pageTitle"))
        subtitle = self.localized_label("recognition.subtitle", "pageSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        local_badge = self.localized_label("common.local_only", "badge")
        local_badge.setProperty("tone", "good")
        header.addWidget(local_badge)
        live_badge = self.localized_label("recognition.mode_live", "badge")
        live_badge.setProperty("tone", "warn")
        header.addWidget(live_badge)
        layout.addLayout(header)

        privacy = QFrame()
        privacy.setObjectName("panel")
        privacy_layout = QHBoxLayout(privacy)
        privacy_layout.setContentsMargins(14, 10, 14, 10)
        privacy_text = self.localized_label("recognition.privacy", "smallHint")
        privacy_text.setWordWrap(True)
        privacy_layout.addWidget(privacy_text)
        layout.addWidget(privacy)

        # regions -------------------------------------------------------
        region_panel = QFrame()
        region_panel.setObjectName("panel")
        region_layout = QVBoxLayout(region_panel)
        region_layout.setContentsMargins(18, 16, 18, 16)
        region_layout.setSpacing(10)
        region_layout.addWidget(
            self.localized_label("recognition.regions_title", "sectionTitle")
        )
        region_hint = self.localized_label("recognition.regions_hint", "smallHint")
        region_hint.setWordWrap(True)
        region_layout.addWidget(region_hint)

        self.region_info: dict[str, QLabel] = {}
        self.select_buttons: dict[str, QPushButton] = {}
        for target in TARGETS:
            row = QFrame()
            row.setObjectName("regionRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 8, 12, 8)
            row_layout.setSpacing(10)
            title = self.localized_label(
                "recognition.player_region"
                if target == "player"
                else "recognition.dealer_region",
                "fieldLabel",
            )
            title.setFixedWidth(128)
            row_layout.addWidget(title)
            info = QLabel("")
            info.setObjectName("hint")
            row_layout.addWidget(info, 1)
            self.region_info[target] = info
            select = self.localized_button("recognition.select_region", role="ghost")
            select.clicked.connect(lambda _c=False, tg=target: self._select_region(tg))
            clear = self.localized_button("recognition.clear_region", role="ghost")
            clear.clicked.connect(lambda _c=False, tg=target: self._clear_region(tg))
            capture = self.localized_button(
                "recognition.capture_player"
                if target == "player"
                else "recognition.capture_dealer"
            )
            capture.clicked.connect(lambda _c=False, tg=target: self._capture(tg))
            row_layout.addWidget(select)
            row_layout.addWidget(clear)
            row_layout.addWidget(capture)
            self.select_buttons[target] = select
            region_layout.addWidget(row)

        action_row = QHBoxLayout()
        self.capture_both = self.localized_button(
            "recognition.capture_both", role="primary"
        )
        self.capture_both.clicked.connect(self._capture_both)
        action_row.addWidget(self.capture_both)
        self.auto_scan = self.localized_checkbox("recognition.auto_scan")
        self._bind_tip(self.auto_scan, "recognition.auto_scan_tip")
        self.auto_scan.toggled.connect(self._auto_scan_toggled)
        action_row.addWidget(self.auto_scan)
        action_row.addWidget(self.localized_label("recognition.interval", "hint"))
        self.interval_combo = QComboBox()
        self.interval_combo.setMinimumWidth(120)
        self.interval_combo.currentIndexChanged.connect(self._interval_changed)
        action_row.addWidget(self.interval_combo)
        action_row.addStretch(1)
        reset = self.localized_button("recognition.reset_tracking", role="ghost")
        reset.clicked.connect(self._reset_tracking)
        action_row.addWidget(reset)
        region_layout.addLayout(action_row)
        layout.addWidget(region_panel)

        # threshold + manual note --------------------------------------
        settings_panel = QFrame()
        settings_panel.setObjectName("panel")
        settings_layout = QHBoxLayout(settings_panel)
        settings_layout.setContentsMargins(18, 12, 18, 12)
        settings_layout.setSpacing(12)
        settings_layout.addWidget(
            self.localized_label("recognition.threshold", "hint")
        )
        self.threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.threshold_slider.setRange(20, 99)
        self.threshold_slider.setFixedWidth(220)
        self.threshold_slider.valueChanged.connect(self._threshold_changed)
        settings_layout.addWidget(self.threshold_slider)
        self.threshold_label = QLabel("55%")
        self.threshold_label.setFixedWidth(48)
        settings_layout.addWidget(self.threshold_label)
        threshold_hint = self.localized_label(
            "recognition.threshold_hint", "smallHint"
        )
        threshold_hint.setWordWrap(True)
        settings_layout.addWidget(threshold_hint, 1)
        layout.addWidget(settings_panel)

        # previews ------------------------------------------------------
        preview_panel = QFrame()
        preview_panel.setObjectName("panel")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(18, 16, 18, 16)
        preview_layout.setSpacing(8)
        preview_layout.addWidget(
            self.localized_label("recognition.preview_title", "sectionTitle")
        )
        preview_row = QHBoxLayout()
        preview_row.setSpacing(12)
        for target in TARGETS:
            box = QVBoxLayout()
            box.setSpacing(4)
            box.addWidget(
                self.localized_label(
                    "recognition.player_hand"
                    if target == "player"
                    else "recognition.dealer_hand",
                    "fieldLabel",
                )
            )
            label = QLabel(t("recognition.no_capture"))
            label.setObjectName("previewBox")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setMinimumHeight(150)
            label.setScaledContents(False)
            self._preview_labels[target] = label
            box.addWidget(label, 1)
            preview_row.addLayout(box, 1)
        preview_layout.addLayout(preview_row)
        layout.addWidget(preview_panel)

        # detections ----------------------------------------------------
        detection_panel = QFrame()
        detection_panel.setObjectName("panel")
        detection_layout = QVBoxLayout(detection_panel)
        detection_layout.setContentsMargins(18, 16, 18, 16)
        detection_layout.setSpacing(8)
        detection_layout.addWidget(
            self.localized_label("recognition.detected_cards", "sectionTitle")
        )
        tables = QHBoxLayout()
        tables.setSpacing(12)
        self.tables: dict[str, QTableWidget] = {}
        for target in TARGETS:
            box = QVBoxLayout()
            box.setSpacing(4)
            box.addWidget(
                self.localized_label(
                    "recognition.player_hand"
                    if target == "player"
                    else "recognition.dealer_hand",
                    "fieldLabel",
                )
            )
            table = QTableWidget(0, 5)
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
            table.setAlternatingRowColors(True)
            table.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.Stretch
            )
            table.setMinimumHeight(165)
            self.tables[target] = table
            box.addWidget(table)
            tables.addLayout(box, 1)
        detection_layout.addLayout(tables)
        self.correction_hint = self.localized_label(
            "recognition.manual_correction", "smallHint"
        )
        self.correction_hint.setWordWrap(True)
        detection_layout.addWidget(self.correction_hint)
        apply_row = QHBoxLayout()
        apply_row.addWidget(
            self.localized_label("recognition.engine_note", "smallHint"), 1
        )
        self.apply_button = self.localized_button(
            "recognition.apply", role="primary"
        )
        self._bind_tip(self.apply_button, "recognition.apply_tip")
        self.apply_button.clicked.connect(self._apply_all)
        apply_row.addWidget(self.apply_button)
        detection_layout.addLayout(apply_row)
        layout.addWidget(detection_panel)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hint")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        manual_note = self.localized_label("recognition.manual_note", "smallHint")
        manual_note.setWordWrap(True)
        layout.addWidget(manual_note)
        layout.addStretch(1)
        self._set_table_headers()

    def _set_table_headers(self) -> None:
        for table in self.tables.values():
            table.setHorizontalHeaderLabels(
                [
                    t("recognition.col_slot"),
                    t("recognition.col_rank"),
                    t("recognition.col_suit"),
                    t("recognition.col_confidence"),
                    t("recognition.col_status"),
                ]
            )

    # ------------------------------------------------------------------
    def apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self._load_from_settings()

    def refresh(self) -> None:
        self._load_from_settings()
        self._update_region_labels()
        for target in TARGETS:
            self._refresh_table(target)
        self._render_status()

    def _load_from_settings(self) -> None:
        self.settings = self.state.settings
        self.recognizer.min_confidence = self.settings.recognition_threshold
        self.threshold_slider.blockSignals(True)
        self.threshold_slider.setValue(
            int(round(self.settings.recognition_threshold * 100))
        )
        self.threshold_slider.blockSignals(False)
        self.threshold_label.setText(
            t(
                "recognition.threshold_percent",
                value=float(self.threshold_slider.value()),
            )
        )
        self.auto_scan.blockSignals(True)
        self.auto_scan.setChecked(self.settings.recognition_auto_scan)
        self.auto_scan.blockSignals(False)
        self._populate_intervals(self.settings.recognition_interval_ms)
        self._update_region_labels()
        self._sync_timer()

    def _populate_intervals(self, current: int) -> None:
        self.interval_combo.blockSignals(True)
        self.interval_combo.clear()
        for value in RECOGNITION_INTERVALS:
            self.interval_combo.addItem(t("recognition.interval_ms", value=value), value)
        index = self.interval_combo.findData(current)
        self.interval_combo.setCurrentIndex(index if index >= 0 else 2)
        self.interval_combo.blockSignals(False)

    def _region_for(self, target: str) -> CaptureRegion | None:
        value = (
            self.settings.recognition_player_region
            if target == "player"
            else self.settings.recognition_dealer_region
        )
        return CaptureRegion.from_dict(value)

    def _store_region(self, target: str, region: CaptureRegion | None) -> None:
        if target == "player":
            self.settings.recognition_player_region = (
                region.to_dict() if region else None
            )
        else:
            self.settings.recognition_dealer_region = (
                region.to_dict() if region else None
            )

    def _update_region_labels(self) -> None:
        for target in TARGETS:
            region = self._region_for(target)
            label = self.region_info[target]
            if region is None:
                label.setText(t("recognition.no_region"))
            else:
                label.setText(
                    t(
                        "recognition.region_info",
                        width=region.width,
                        height=region.height,
                        left=region.left,
                        top=region.top,
                    )
                )
            button = self.select_buttons[target]
            button.setText(
                t("recognition.reselect_region")
                if region is not None
                else t("recognition.select_region")
            )

    def _save_settings(self) -> None:
        self.settings_saved.emit(self.settings)

    # ------------------------------------------------------------------
    def _select_region(self, target: str) -> None:
        self._timer.stop()
        label = t(
            "recognition.player_target"
            if target == "player"
            else "recognition.dealer_target"
        )
        overlay = RegionSelectionOverlay(label, self)
        overlay.selected.connect(
            lambda region, tg=target: self._region_selected(tg, region)
        )
        overlay.destroyed.connect(lambda: self._sync_timer())
        self._overlay = overlay
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def _region_selected(self, target: str, region: CaptureRegion) -> None:
        self._store_region(target, region)
        self._update_region_labels()
        self._save_settings()
        self._set_status("recognition.region_saved")
        self.message.emit(t("recognition.region_saved"))
        self._timer.stop()
        self._sync_timer()

    def _clear_region(self, target: str) -> None:
        self._store_region(target, None)
        self._update_region_labels()
        self._save_settings()
        self._set_status("recognition.no_region")

    # ------------------------------------------------------------------
    def _threshold_changed(self, value: int) -> None:
        self.settings.recognition_threshold = value / 100.0
        self.recognizer.min_confidence = self.settings.recognition_threshold
        self.threshold_label.setText(
            t("recognition.threshold_percent", value=float(value))
        )
        self._save_settings()

    def _interval_changed(self) -> None:
        data = self.interval_combo.currentData()
        if data is None:
            return
        self.settings.recognition_interval_ms = int(data)
        self._save_settings()
        self._sync_timer()

    def _auto_scan_toggled(self, enabled: bool) -> None:
        self.settings.recognition_auto_scan = bool(enabled)
        self._save_settings()
        self._sync_timer()

    def _sync_timer(self) -> None:
        self._timer.stop()
        if self.settings.recognition_auto_scan:
            self._timer.start(max(250, int(self.settings.recognition_interval_ms)))

    # ------------------------------------------------------------------
    def _capture(
        self, target: str, *, notify: bool = True, apply: bool = True
    ) -> bool:
        if self._busy:
            return False
        region = self._region_for(target)
        if region is None:
            text = t("recognition.region_required")
            self._set_status("recognition.region_required")
            if notify:
                self.message.emit(text)
            return False
        try:
            frame = capture_region(region)
        except CaptureUnavailable as exc:
            key = (
                "recognition.mss_missing"
                if exc.code == "mss_missing"
                else "recognition.capture_failed"
            )
            self._set_status(key, error=str(exc))
            if notify:
                self.message.emit(t(key, error=str(exc)))
            return False
        try:
            detections = self.recognizer.recognize(
                frame, threshold=self.settings.recognition_threshold
            )
        except OpenCVUnavailable:
            self._set_status("recognition.opencv_missing")
            if notify:
                self.message.emit(t("recognition.opencv_missing"))
            return False
        except Exception as exc:  # pragma: no cover - defensive
            self._set_status("recognition.recognition_failed", error=str(exc))
            if notify:
                self.message.emit(
                    t("recognition.recognition_failed", error=str(exc))
                )
            return False
        self._detections[target] = detections
        self._preview_pixmaps[target] = frame
        self._show_preview(target)
        self._refresh_table(target)
        if not detections:
            self._set_status("recognition.none_detected")
            if notify:
                self.message.emit(t("recognition.no_cards_in_region"))
            return True
        if apply:
            self._apply_target(target, confirm_all=False, notify=notify)
        elif notify:
            self._set_status("recognition.detected_count", n=len(detections))
        return True

    def _capture_both(self) -> None:
        done = False
        for target in TARGETS:
            if self._region_for(target) is not None:
                done = self._capture(target) or done
        if not done:
            self._set_status("recognition.region_required")
            self.message.emit(t("recognition.region_required"))
        else:
            self._set_status("recognition.capture_both_done")

    def _auto_scan(self) -> None:
        if not self.settings.recognition_auto_scan or self._busy:
            return
        for target in TARGETS:
            if self._region_for(target) is not None:
                self._capture(target, notify=False, apply=True)

    def _show_preview(self, target: str) -> None:
        frame = self._preview_pixmaps.get(target)
        label = self._preview_labels[target]
        if frame is None:
            label.setPixmap(QPixmap())
            label.setText(t("recognition.no_capture"))
            return
        pixmap = _bgr_to_pixmap(frame)
        label.setText("")
        label.setPixmap(
            pixmap.scaled(
                max(160, label.width()),
                max(120, label.height()),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _set_row_status(
        self, table: QTableWidget, row: int, text: str, color: str
    ) -> None:
        item = QTableWidgetItem(text)
        item.setForeground(QColor(color))
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        table.setItem(row, 4, item)

    def _refresh_table(self, target: str) -> None:
        table = self.tables[target]
        detections = self._detections[target]
        cards = (
            self.state.player_cards
            if target == "player"
            else self.state.dealer_cards
        )
        table.setRowCount(len(detections))
        self._combos[target] = {}
        for row, detection in enumerate(detections):
            slot_item = QTableWidgetItem(str(detection.slot + 1))
            slot_item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )
            table.setItem(row, 0, slot_item)

            combo = QComboBox()
            combo.addItem("—", None)
            for rank in RANKS:
                combo.addItem(rank, rank)
            combo.blockSignals(True)
            index = combo.findData(detection.rank)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)
            combo.currentIndexChanged.connect(
                lambda _i, tg=target, slot=detection.slot, cb=combo: (
                    self._rank_changed(tg, slot, cb)
                )
            )
            table.setCellWidget(row, 1, combo)
            self._combos[target][detection.slot] = combo

            suit_combo = QComboBox()
            suit_combo.addItem("—", None)
            for suit in SUITS:
                suit_combo.addItem(suit_icon(suit, 14), t(f"suit.{suit}"), suit)
            suit_combo.blockSignals(True)
            suit_index = suit_combo.findData(detection.suit)
            suit_combo.setCurrentIndex(suit_index if suit_index >= 0 else 0)
            suit_combo.blockSignals(False)
            suit_combo.currentIndexChanged.connect(
                lambda _i, tg=target, slot=detection.slot, cb=suit_combo: (
                    self._suit_changed(tg, slot, cb)
                )
            )
            table.setCellWidget(row, 2, suit_combo)
            self._suit_combos[target][detection.slot] = suit_combo

            confidence = QTableWidgetItem(
                f"{detection.confidence * 100:.1f}%"
                if detection.rank
                else "—"
            )
            confidence.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
            )
            table.setItem(row, 3, confidence)

            if detection.rank is None or detection.uncertain:
                self._set_row_status(
                    table, row, t("recognition.status_uncertain"), theme.GOLD
                )
            elif detection.slot < len(cards):
                self._set_row_status(
                    table, row, t("recognition.status_applied"), theme.GREEN
                )
            else:
                self._set_row_status(
                    table, row, t("recognition.status_confident"), theme.TEXT_MUTED
                )

    def _update_row(self, target: str, slot: int) -> None:
        table = self.tables[target]
        row = next(
            (i for i, d in enumerate(self._detections[target]) if d.slot == slot),
            None,
        )
        if row is None:
            return
        detection = self._detections[target][row]
        confidence = QTableWidgetItem(
            f"{detection.confidence * 100:.1f}%" if detection.rank else "—"
        )
        confidence.setTextAlignment(
            Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter
        )
        table.setItem(row, 3, confidence)
        cards = (
            self.state.player_cards
            if target == "player"
            else self.state.dealer_cards
        )
        if detection.rank is None or detection.uncertain:
            self._set_row_status(
                table, row, t("recognition.status_uncertain"), theme.GOLD
            )
        elif detection.slot < len(cards):
            self._set_row_status(
                table, row, t("recognition.status_applied"), theme.GREEN
            )
        else:
            self._set_row_status(
                table, row, t("recognition.status_confident"), theme.TEXT_MUTED
            )

    def _rank_changed(self, target: str, slot: int, combo: QComboBox) -> None:
        rank = combo.currentData()
        detections = self._detections[target]
        for index, detection in enumerate(detections):
            if detection.slot != slot:
                continue
            if rank:
                detections[index] = replace(
                    detection,
                    rank=normalize_detected_rank(rank),
                    confidence=1.0,
                    uncertain=False,
                )
                self._sessions[target].note_manual(slot, rank)
            else:
                detections[index] = replace(detection, rank=None, uncertain=True)
            break
        self._update_row(target, slot)
        self._set_status("recognition.manual_correction")

    def _current_detections(self, target: str) -> list[CardDetection]:
        detections = list(self._detections[target])
        combos = self._combos[target]
        suit_combos = self._suit_combos[target]
        result: list[CardDetection] = []
        for detection in detections:
            combo = combos.get(detection.slot)
            rank = combo.currentData() if combo is not None else detection.rank
            suit_combo = suit_combos.get(detection.slot)
            suit = suit_combo.currentData() if suit_combo is not None else detection.suit
            result.append(
                replace(
                    detection,
                    rank=normalize_detected_rank(rank),
                    suit=suit,
                    suit_confidence=1.0 if suit else detection.suit_confidence,
                    uncertain=False if rank else detection.uncertain,
                )
            )
        return result

    def _suit_changed(self, target: str, slot: int, combo: QComboBox) -> None:
        suit = combo.currentData()
        for index, detection in enumerate(self._detections[target]):
            if detection.slot != slot:
                continue
            self._detections[target][index] = replace(
                detection, suit=suit, suit_confidence=1.0 if suit else 0.0
            )
            break
        self._set_status("recognition.manual_correction")

    def _apply_target(
        self, target: str, *, confirm_all: bool, notify: bool = True
    ) -> SyncPlan:
        if target == "player" and self.state.tracked_play:
            text = t("recognition.apply_blocked")
            self._set_status_text(text)
            if notify:
                self.message.emit(text)
            return SyncPlan()
        detections = (
            self._current_detections(target)
            if confirm_all
            else self._detections[target]
        )
        cards = (
            self.state.player_cards
            if target == "player"
            else self.state.dealer_cards
        )
        plan = self._sessions[target].plan(
            detections,
            cards,
            generation=self.state.generation,
            confirm_all=confirm_all,
        )
        by_slot = {
            detection.slot: detection
            for detection in (self._current_detections(target) if confirm_all else self._detections[target])
        }
        for slot, rank in plan.updates:
            suit = by_slot.get(slot).suit if by_slot.get(slot) else None
            self.state.replace_card(target, slot, rank, suit)
        for slot, rank in plan.additions:
            suit = by_slot.get(slot).suit if by_slot.get(slot) else None
            self.state.add_card_to(target, rank, suit)
        self._refresh_table(target)
        added = len(plan.additions) + len(plan.updates)
        if added:
            cards_text = nt("common.cards", added)
            target_name = (
                t("recognition.player_target")
                if target == "player"
                else t("recognition.dealer_target")
            )
            text = t(
                "recognition.auto_added",
                cards=cards_text,
                target=target_name,
            )
            self._set_status_text(text)
            if notify:
                self.message.emit(text)
        elif plan.pending:
            self._set_status("recognition.pending", n=len(plan.pending))
        else:
            self._set_status("recognition.no_new")
            if notify:
                self.message.emit(t("recognition.no_new"))
        return plan

    def _apply_all(self) -> None:
        changed = False
        for target in TARGETS:
            if not self._detections[target]:
                continue
            plan = self._apply_target(target, confirm_all=True, notify=False)
            changed = changed or plan.changed
        if changed:
            self._set_status("recognition.applied_status")
            self.message.emit(t("recognition.applied_status"))
        else:
            self._set_status("recognition.no_new")

    # ------------------------------------------------------------------
    def _on_state_changed(self) -> None:
        if self.state.generation != self._last_generation:
            self._last_generation = self.state.generation
            for target in TARGETS:
                self._sessions[target].reset()
                self._detections[target] = []
                self._preview_pixmaps.pop(target, None)
                self._preview_labels[target].setPixmap(QPixmap())
                self._preview_labels[target].setText(t("recognition.no_capture"))
                self._refresh_table(target)
            return
        for target in TARGETS:
            if self._detections[target]:
                self._refresh_table(target)

    def _reset_tracking(self) -> None:
        for target in TARGETS:
            self._sessions[target].reset()
            self._detections[target] = []
            self._preview_pixmaps.pop(target, None)
            self._preview_labels[target].setPixmap(QPixmap())
            self._preview_labels[target].setText(t("recognition.no_capture"))
            self._refresh_table(target)
        self._set_status("recognition.tracking_reset")

    # ------------------------------------------------------------------
    def _set_status(self, key: str, **kwargs) -> None:
        self._status_state = (key, kwargs)
        self._render_status()

    def _set_status_text(self, text: str) -> None:
        self._status_state = None
        self.status_label.setText(text)

    def _render_status(self) -> None:
        if self._status_state is None:
            self.status_label.setText("")
            return
        key, kwargs = self._status_state
        if "n" in kwargs:
            self.status_label.setText(nt(key, int(kwargs["n"]), **kwargs))
        else:
            self.status_label.setText(t(key, **kwargs))

    def retranslate(self) -> None:
        self.retranslate_registered()
        self._set_table_headers()
        self._update_region_labels()
        self._populate_intervals(self.settings.recognition_interval_ms)
        self.threshold_label.setText(
            t(
                "recognition.threshold_percent",
                value=float(self.threshold_slider.value()),
            )
        )
        for target in TARGETS:
            if target not in self._preview_pixmaps:
                self._preview_labels[target].setText(t("recognition.no_capture"))
            self._refresh_table(target)
        self._render_status()


__all__ = ["RecognitionPage"]
