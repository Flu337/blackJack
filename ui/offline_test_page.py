"""Offline Test Recognition: import a screenshot, select regions, verify cards."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.paths import resource_root
from config.settings import AppSettings
from engine.analysis import analyze
from engine.cards import RANKS
from engine.hand import hand_value
from i18n import t

from recognition.detector import CardDetection, CardRecognizer, normalize_detected_rank, OpenCVUnavailable

from . import theme
from .card_assets import SUIT_GLYPHS, SUITS, suit_icon
from .localized import LocalizedMixin
from .state import GameState

TARGETS = ("player", "dealer")
EXAMPLE_PATH = resource_root() / "assets" / "examples" / "test_table.png"
EXAMPLE_REGIONS = {
    "player": QRectF(0.333, 0.557, 0.292, 0.329),
    "dealer": QRectF(0.333, 0.114, 0.292, 0.329),
}


def _image_to_bgr(image: QImage, rect: QRectF | None = None) -> np.ndarray:
    if rect is not None:
        source = image.copy(
            int(rect.x()),
            int(rect.y()),
            max(1, int(rect.width())),
            max(1, int(rect.height())),
        )
    else:
        source = image
    converted = source.convertToFormat(QImage.Format.Format_BGR888)
    height = converted.height()
    width = converted.width()
    stride = converted.bytesPerLine()
    buffer = np.frombuffer(converted.bits(), dtype=np.uint8).reshape(height, stride)
    return buffer[:, : width * 3].reshape(height, width, 3).copy()


class ImageRegionCanvas(QWidget):
    """Displays an imported image and draws player/dealer regions and boxes."""

    region_drawn = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.image: QImage | None = None
        self.regions: dict[str, QRectF] = {}
        self.detections: dict[str, list[CardDetection]] = {key: [] for key in TARGETS}
        self.active_target: str | None = None
        self._drag_start: object | None = None
        self._drag_current: object | None = None
        self.setMinimumHeight(360)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def set_image(self, image: QImage | None) -> None:
        self.image = image
        self.update()

    def set_regions(self, regions: dict[str, QRectF]) -> None:
        self.regions = dict(regions)
        self.update()

    def set_detections(self, detections: dict[str, list[CardDetection]]) -> None:
        self.detections = {key: list(value) for key, value in detections.items()}
        self.update()

    def set_active_target(self, target: str | None) -> None:
        self.active_target = target
        self.setCursor(
            Qt.CursorShape.CrossCursor if target else Qt.CursorShape.ArrowCursor
        )
        self.update()

    # ------------------------------------------------------------------
    def _image_rect(self) -> QRectF:
        if self.image is None or self.image.isNull():
            return QRectF()
        available = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        factor = min(
            available.width() / max(1, self.image.width()),
            available.height() / max(1, self.image.height()),
        )
        width = self.image.width() * factor
        height = self.image.height() * factor
        return QRectF(
            available.x() + (available.width() - width) / 2,
            available.y() + (available.height() - height) / 2,
            width,
            height,
        )

    def _to_widget(self, rect: QRectF) -> QRectF:
        image_rect = self._image_rect()
        if self.image is None:
            return QRectF()
        return QRectF(
            image_rect.x() + rect.x() * image_rect.width(),
            image_rect.y() + rect.y() * image_rect.height(),
            rect.width() * image_rect.width(),
            rect.height() * image_rect.height(),
        )

    def _from_widget(self, point) -> tuple[float, float]:
        image_rect = self._image_rect()
        if image_rect.width() <= 0 or image_rect.height() <= 0:
            return 0.0, 0.0
        x = (point.x() - image_rect.x()) / image_rect.width()
        y = (point.y() - image_rect.y()) / image_rect.height()
        return min(1.0, max(0.0, x)), min(1.0, max(0.0, y))

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(theme.BG_ALT))
        if self.image is None or self.image.isNull():
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                t("test.no_image"),
            )
            painter.end()
            return
        image_rect = self._image_rect()
        painter.drawImage(image_rect, self.image)
        painter.setPen(QPen(QColor(theme.BORDER_LIGHT), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(image_rect)

        colors = {"player": theme.CYAN, "dealer": theme.GOLD}
        for target in TARGETS:
            region = self.regions.get(target)
            if region is None:
                continue
            rect = self._to_widget(region)
            painter.setPen(QPen(QColor(colors[target]), 2))
            painter.setBrush(QColor(colors[target] + "22"))
            painter.drawRect(rect)
            painter.setBrush(QColor(theme.BG_ALT))
            painter.drawText(
                rect.adjusted(6, 4, 0, 0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                t("test.region_player" if target == "player" else "test.region_dealer"),
            )

            for detection in self.detections.get(target, []):
                bx, by, bw, bh = detection.bbox
                box = self._to_widget(
                    QRectF(
                        region.x() + bx / max(1, self.image.width()),
                        region.y() + by / max(1, self.image.height()),
                        bw / max(1, self.image.width()),
                        bh / max(1, self.image.height()),
                    )
                )
                color = theme.GREEN if (detection.rank and not detection.uncertain) else theme.GOLD
                painter.setPen(QPen(QColor(color), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(box)
                text = detection.rank or "?"
                if detection.suit:
                    text += SUIT_GLYPHS.get(detection.suit, "")
                painter.setBrush(QColor(theme.BG))
                painter.setPen(QColor(color))
                label_font = self.font()
                label_font.setPointSizeF(8.5)
                painter.setFont(label_font)
                tag_width = min(
                    box.width(),
                    painter.fontMetrics().horizontalAdvance(text) + 9,
                )
                tag = QRectF(box.x(), box.y(), tag_width, 16)
                painter.fillRect(tag, QColor(12, 18, 16, 220))
                painter.drawText(
                    tag.adjusted(4, 0, 0, 0),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    text,
                )

        if self._drag_start is not None and self._drag_current is not None:
            painter.setPen(QPen(QColor(theme.ACCENT), 2, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(self._drag_start, self._drag_current).normalized())
        painter.end()

    # ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self.active_target is None:
            return
        if not self._image_rect().contains(event.position()):
            return
        self._drag_start = event.position()
        self._drag_current = event.position()
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_start is not None:
            self._drag_current = event.position()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self._drag_start is None:
            return
        self._drag_current = event.position()
        a = self._drag_start
        b = self._drag_current
        self._drag_start = None
        self._drag_current = None
        x1, y1 = self._from_widget(a)
        x2, y2 = self._from_widget(b)
        left, right = sorted((x1, x2))
        top, bottom = sorted((y1, y2))
        if right - left < 0.02 or bottom - top < 0.02:
            self.update()
            return
        self.region_drawn.emit(
            self.active_target,
            QRectF(left, top, right - left, bottom - top),
        )
        self.update()


class OfflineTestPage(LocalizedMixin, QWidget):
    settings_saved = Signal(object)
    message = Signal(str)
    open_table = Signal()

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
        self.image: QImage | None = None
        self.image_path: Path | None = None
        self.regions: dict[str, QRectF] = {}
        self.detections: dict[str, list[CardDetection]] = {key: [] for key in TARGETS}
        self._combos: dict[str, dict[int, QComboBox]] = {key: {} for key in TARGETS}
        self._suit_combos: dict[str, dict[int, QComboBox]] = {key: {} for key in TARGETS}
        self._busy = False
        self._build()
        self._load_saved_regions()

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
        layout.setSpacing(12)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(self.localized_label("test.title", "pageTitle"))
        subtitle = self.localized_label("test.subtitle", "pageSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        badge = self.localized_label("test.badge", "badge")
        badge.setProperty("tone", "good")
        header.addWidget(badge)
        layout.addLayout(header)

        note = self.localized_label("test.no_history_note", "smallHint")
        note.setWordWrap(True)
        layout.addWidget(note)

        image_panel = QFrame()
        image_panel.setObjectName("panel")
        image_layout = QVBoxLayout(image_panel)
        image_layout.setContentsMargins(14, 12, 14, 12)
        image_layout.setSpacing(8)
        toolbar = QHBoxLayout()
        self.import_button = self.localized_button("test.import", role="primary")
        self.import_button.clicked.connect(self._import_image)
        self.example_button = self.localized_button("test.load_example")
        self.example_button.clicked.connect(self._load_example)
        self.clear_button = self.localized_button("test.clear", role="ghost")
        self.clear_button.clicked.connect(self._clear)
        self.save_button = self.localized_button("test.save_regions", role="ghost")
        self.save_button.clicked.connect(self._save_regions)
        toolbar.addWidget(self.import_button)
        toolbar.addWidget(self.example_button)
        toolbar.addWidget(self.clear_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.save_button)
        image_layout.addLayout(toolbar)

        self.canvas = ImageRegionCanvas()
        self.canvas.region_drawn.connect(self._region_drawn)
        image_layout.addWidget(self.canvas, 1)

        region_row = QHBoxLayout()
        self.player_region_button = self.localized_button(
            "test.select_player_region", role="ghost", checkable=True
        )
        self.dealer_region_button = self.localized_button(
            "test.select_dealer_region", role="ghost", checkable=True
        )
        self.player_region_button.clicked.connect(lambda: self._select_target("player"))
        self.dealer_region_button.clicked.connect(lambda: self._select_target("dealer"))
        self.clear_regions_button = self.localized_button(
            "test.clear_regions", role="ghost"
        )
        self.clear_regions_button.clicked.connect(self._clear_regions)
        region_row.addWidget(self.player_region_button)
        region_row.addWidget(self.dealer_region_button)
        region_row.addWidget(self.clear_regions_button)
        self.region_status = QLabel("")
        self.region_status.setObjectName("smallHint")
        self.region_status.setWordWrap(True)
        region_row.addWidget(self.region_status, 1)
        image_layout.addLayout(region_row)
        layout.addWidget(image_panel)

        action_row = QHBoxLayout()
        self.detect_button = self.localized_button("test.detect", role="primary")
        self.detect_button.clicked.connect(self._detect)
        self.send_button = self.localized_button("test.send_to_table")
        self.send_button.clicked.connect(self._send_to_table)
        self.status_label = QLabel("")
        self.status_label.setObjectName("smallHint")
        self.status_label.setWordWrap(True)
        action_row.addWidget(self.detect_button)
        action_row.addWidget(self.send_button)
        action_row.addWidget(self.status_label, 1)
        layout.addLayout(action_row)

        results_panel = QFrame()
        results_panel.setObjectName("panel")
        results_layout = QVBoxLayout(results_panel)
        results_layout.setContentsMargins(16, 14, 16, 14)
        results_layout.setSpacing(8)
        results_layout.addWidget(
            self.localized_label("test.results_title", "sectionTitle")
        )
        tables = QHBoxLayout()
        tables.setSpacing(12)
        self.tables: dict[str, QTableWidget] = {}
        for target in TARGETS:
            box = QVBoxLayout()
            box.setSpacing(4)
            box.addWidget(
                self.localized_label(
                    "test.result_player" if target == "player" else "test.result_dealer",
                    "fieldLabel",
                )
            )
            table = QTableWidget(0, 5)
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            table.setAlternatingRowColors(True)
            table.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.Stretch
            )
            table.setMinimumHeight(150)
            self.tables[target] = table
            box.addWidget(table)
            remove = self.localized_button("test.remove_selected", role="ghost")
            remove.clicked.connect(lambda _c=False, tg=target: self._remove_selected(tg))
            box.addWidget(remove)
            tables.addLayout(box, 1)
        results_layout.addLayout(tables)
        self._set_table_headers()
        layout.addWidget(results_panel)

        final_panel = QFrame()
        final_panel.setObjectName("panel")
        final_layout = QVBoxLayout(final_panel)
        final_layout.setContentsMargins(16, 12, 16, 12)
        final_layout.setSpacing(4)
        final_layout.addWidget(self.localized_label("test.final_title", "sectionTitle"))
        self.final_label = QLabel("")
        self.final_label.setObjectName("smallHint")
        self.final_label.setWordWrap(True)
        final_layout.addWidget(self.final_label)
        layout.addWidget(final_panel)
        layout.addStretch(1)
        self._refresh_all()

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
        self.recognizer.min_confidence = settings.recognition_threshold

    def refresh(self) -> None:
        self.recognizer.min_confidence = self.settings.recognition_threshold
        self._refresh_all()

    # ------------------------------------------------------------------
    def _select_target(self, target: str) -> None:
        self.player_region_button.setChecked(target == "player")
        self.dealer_region_button.setChecked(target == "dealer")
        self.canvas.set_active_target(target)
        self.region_status.setText(t("test.draw_region_hint"))

    def _region_drawn(self, target: str, region: QRectF) -> None:
        self.regions[target] = QRectF(region)
        self.canvas.set_regions(self.regions)
        self.canvas.set_active_target(None)
        self.player_region_button.setChecked(False)
        self.dealer_region_button.setChecked(False)
        self._update_region_status()
        self._refresh_all()

    def _update_region_status(self) -> None:
        parts = []
        for target in TARGETS:
            region = self.regions.get(target)
            if region is not None:
                parts.append(
                    t(
                        "test.region_info",
                        target=t("test.region_player" if target == "player" else "test.region_dealer"),
                        width=int(region.width() * (self.image.width() if self.image else 0)),
                        height=int(region.height() * (self.image.height() if self.image else 0)),
                    )
                )
        self.region_status.setText(" · ".join(parts) if parts else t("test.no_regions"))

    def _clear_regions(self) -> None:
        self.regions.clear()
        self.detections = {key: [] for key in TARGETS}
        self.canvas.set_regions({})
        self.canvas.set_detections(self.detections)
        self._update_region_status()
        self._refresh_all()

    def _save_regions(self) -> None:
        for target in TARGETS:
            region = self.regions.get(target)
            value = (
                {
                    "x": float(region.x()),
                    "y": float(region.y()),
                    "width": float(region.width()),
                    "height": float(region.height()),
                }
                if region is not None
                else None
            )
            if target == "player":
                self.settings.test_player_region = value
            else:
                self.settings.test_dealer_region = value
        self.settings_saved.emit(self.settings)
        self.status_label.setText(t("test.regions_saved"))
        self.message.emit(t("test.regions_saved"))

    def _load_saved_regions(self) -> None:
        for target in TARGETS:
            value = (
                self.settings.test_player_region
                if target == "player"
                else self.settings.test_dealer_region
            )
            if isinstance(value, dict):
                self.regions[target] = QRectF(
                    float(value["x"]),
                    float(value["y"]),
                    float(value["width"]),
                    float(value["height"]),
                )
        if self.regions:
            self.canvas.set_regions(self.regions)
        self._update_region_status()

    # ------------------------------------------------------------------
    def _import_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, t("test.import_title"), "", t("test.import_filter")
        )
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            QMessageBox.warning(
                self, t("test.import_failed_title"), t("test.import_failed")
            )
            return
        self.image = image.convertToFormat(QImage.Format.Format_RGB32)
        self.image_path = Path(path)
        self.detections = {key: [] for key in TARGETS}
        self.canvas.set_image(self.image)
        self.canvas.set_regions(self.regions)
        self.canvas.set_detections(self.detections)
        self.status_label.setText(
            t("test.loaded", name=Path(path).name, width=image.width(), height=image.height())
        )
        self._update_region_status()
        self._refresh_all()

    def _load_example(self) -> None:
        if not EXAMPLE_PATH.exists():
            QMessageBox.warning(
                self, t("test.example_missing_title"), t("test.example_missing")
            )
            return
        image = QImage(str(EXAMPLE_PATH))
        if image.isNull():
            QMessageBox.warning(
                self, t("test.import_failed_title"), t("test.import_failed")
            )
            return
        self.image = image.convertToFormat(QImage.Format.Format_RGB32)
        self.image_path = EXAMPLE_PATH
        self.regions = {key: QRectF(value) for key, value in EXAMPLE_REGIONS.items()}
        self.detections = {key: [] for key in TARGETS}
        self.canvas.set_image(self.image)
        self.canvas.set_regions(self.regions)
        self.canvas.set_detections(self.detections)
        self.status_label.setText(t("test.example_loaded"))
        self._update_region_status()
        self._refresh_all()

    def _clear(self) -> None:
        self.image = None
        self.image_path = None
        self.detections = {key: [] for key in TARGETS}
        self.regions.clear()
        self.canvas.set_image(None)
        self.canvas.set_regions({})
        self.canvas.set_detections(self.detections)
        self.canvas.set_active_target(None)
        self.player_region_button.setChecked(False)
        self.dealer_region_button.setChecked(False)
        self.status_label.clear()
        self._update_region_status()
        self._refresh_all()

    # ------------------------------------------------------------------
    def _detect(self) -> None:
        if self.image is None:
            self._warn("test.no_image")
            return
        if not self.regions:
            self._warn("test.no_regions")
            return
        self._busy = True
        try:
            for target in TARGETS:
                region = self.regions.get(target)
                if region is None:
                    continue
                pixel_rect = QRectF(
                    region.x() * self.image.width(),
                    region.y() * self.image.height(),
                    region.width() * self.image.width(),
                    region.height() * self.image.height(),
                )
                frame = _image_to_bgr(self.image, pixel_rect)
                try:
                    self.detections[target] = self.recognizer.recognize(
                        frame, threshold=self.settings.recognition_threshold
                    )
                except OpenCVUnavailable:
                    self._warn("recognition.opencv_missing")
                    return
                except Exception as exc:  # pragma: no cover - defensive
                    self.status_label.setText(t("recognition.recognition_failed", error=exc))
                    return
        finally:
            self._busy = False
        self.canvas.set_detections(self.detections)
        self._refresh_all()
        count = sum(len(value) for value in self.detections.values())
        self.status_label.setText(t("test.detected", n=count))

    def _warn(self, key: str) -> None:
        text = t(key)
        self.status_label.setText(text)
        self.message.emit(text)

    # ------------------------------------------------------------------
    def _refresh_all(self) -> None:
        self.canvas.set_detections(self.detections)
        for target in TARGETS:
            self._refresh_table(target)
        self._update_final()
        self.send_button.setEnabled(bool(self.detections["player"] or self.detections["dealer"]))

    def _refresh_table(self, target: str) -> None:
        table = self.tables[target]
        detections = self.detections[target]
        table.setRowCount(len(detections))
        self._combos[target] = {}
        self._suit_combos[target] = {}
        for row, detection in enumerate(detections):
            slot_item = QTableWidgetItem(str(detection.slot + 1))
            slot_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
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
                lambda _i, tg=target, slot=detection.slot, cb=combo: self._rank_changed(tg, slot, cb)
            )
            table.setCellWidget(row, 1, combo)
            self._combos[target][detection.slot] = combo

            suit_combo = QComboBox()
            suit_combo.addItem("—", None)
            for suit in SUITS:
                suit_combo.addItem(suit_icon(suit, 14), t("suit." + suit), suit)
            suit_combo.blockSignals(True)
            suit_index = suit_combo.findData(detection.suit)
            suit_combo.setCurrentIndex(suit_index if suit_index >= 0 else 0)
            suit_combo.blockSignals(False)
            suit_combo.currentIndexChanged.connect(
                lambda _i, tg=target, slot=detection.slot, cb=suit_combo: self._suit_changed(tg, slot, cb)
            )
            table.setCellWidget(row, 2, suit_combo)
            self._suit_combos[target][detection.slot] = suit_combo

            confidence = QTableWidgetItem(
                f"{detection.confidence * 100:.1f}%" if detection.rank else "—"
            )
            confidence.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, 3, confidence)
            if detection.rank is None or detection.uncertain:
                status, color = t("test.status_uncertain"), theme.GOLD
            elif detection.suit is None:
                status, color = t("test.status_suit_unknown"), theme.TEXT_MUTED
            else:
                status, color = t("test.status_ok"), theme.GREEN
            status_item = QTableWidgetItem(status)
            status_item.setForeground(QColor(color))
            table.setItem(row, 4, status_item)

    def _update_row_state(self, target: str, slot: int) -> None:
        table = self.tables[target]
        row = next(
            (i for i, d in enumerate(self.detections[target]) if d.slot == slot),
            None,
        )
        if row is None:
            return
        detection = self.detections[target][row]
        confidence = QTableWidgetItem(
            f"{detection.confidence * 100:.1f}%" if detection.rank else "—"
        )
        confidence.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, 3, confidence)
        if detection.rank is None or detection.uncertain:
            status, color = t("test.status_uncertain"), theme.GOLD
        elif detection.suit is None:
            status, color = t("test.status_suit_unknown"), theme.TEXT_MUTED
        else:
            status, color = t("test.status_ok"), theme.GREEN
        status_item = QTableWidgetItem(status)
        status_item.setForeground(QColor(color))
        table.setItem(row, 4, status_item)

    def _rank_changed(self, target: str, slot: int, combo: QComboBox) -> None:
        rank = normalize_detected_rank(combo.currentData())
        for index, detection in enumerate(self.detections[target]):
            if detection.slot != slot:
                continue
            self.detections[target][index] = replace(
                detection,
                rank=rank,
                confidence=1.0 if rank else detection.confidence,
                uncertain=rank is None,
            )
            break
        self.canvas.set_detections(self.detections)
        self._update_row_state(target, slot)
        self._update_final()

    def _suit_changed(self, target: str, slot: int, combo: QComboBox) -> None:
        suit = combo.currentData()
        for index, detection in enumerate(self.detections[target]):
            if detection.slot != slot:
                continue
            self.detections[target][index] = replace(
                detection, suit=suit, suit_confidence=1.0 if suit else 0.0
            )
            break
        self.canvas.set_detections(self.detections)
        self._update_row_state(target, slot)
        self._update_final()

    def _remove_selected(self, target: str) -> None:
        rows = self.tables[target].selectionModel().selectedRows()
        if not rows:
            self.status_label.setText(t("test.select_row"))
            return
        row = rows[0].row()
        if 0 <= row < len(self.detections[target]):
            self.detections[target].pop(row)
            for index, detection in enumerate(self.detections[target]):
                self.detections[target][index] = replace(detection, slot=index)
            self._refresh_all()

    # ------------------------------------------------------------------
    def _cards_for(self, target: str) -> list:
        from engine.cards import Card

        cards = []
        for detection in self.detections[target]:
            if detection.rank is None:
                continue
            cards.append(Card(detection.rank, detection.suit))
        return cards

    def _update_final(self) -> None:
        player = self._cards_for("player")
        dealer = self._cards_for("dealer")
        if not player or not dealer:
            self.final_label.setText(t("test.final_waiting"))
            return
        player_value = hand_value(player)
        dealer_value = hand_value(dealer)
        upcard = dealer[0]
        parts = [
            t(
                "test.final_player",
                cards=" ".join(
                    f"{card.rank}{SUIT_GLYPHS.get(card.suit, '')}" for card in player
                ),
                total=player_value.total,
                soft=t("test.soft") if player_value.is_soft else t("test.hard"),
            ),
            t(
                "test.final_dealer",
                upcard=upcard.rank,
                cards=" ".join(
                    f"{card.rank}{SUIT_GLYPHS.get(card.suit, '')}" for card in dealer
                ),
                total=dealer_value.total,
            ),
        ]
        try:
            result = analyze(
                player, dealer[:1], self.state.settings.rules, self.state.settings.active()
            )
            if result.recommended:
                parts.append(
                    t(
                        "test.final_recommendation",
                        action=result.recommended,
                        ev=f"{result.recommended_ev:+.3f}",
                    )
                )
                probabilities = t(
                    "test.final_probabilities",
                    win=f"{result.summary.p_win * 100:.1f}%",
                    loss=f"{result.summary.p_loss * 100:.1f}%",
                    push=f"{result.summary.p_push * 100:.1f}%",
                )
                if result.summary_approximate:
                    probabilities = "≈ " + probabilities
                parts.append(probabilities)
                if result.summary_approximate:
                    parts.append(t("table.split_probability_approx"))
        except ValueError:
            parts.append(t("test.final_invalid"))
        self.final_label.setText("\n".join(parts))

    def _send_to_table(self) -> None:
        missing = [
            detection.rank is None
            for target in TARGETS
            for detection in self.detections[target]
        ]
        if any(missing):
            self._warn("test.final_invalid")
            return
        player = self._cards_for("player")
        dealer = self._cards_for("dealer")
        if not player or not dealer:
            self._warn("test.final_waiting")
            return
        uncertain = any(
            detection.uncertain
            for target in TARGETS
            for detection in self.detections[target]
        )
        if uncertain:
            confirm = QMessageBox.question(
                self,
                t("test.uncertain_title"),
                t("test.uncertain_confirm"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        confirm = QMessageBox.question(
            self,
            t("test.send_title"),
            t("test.send_confirm", player=len(player), dealer=len(dealer)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.state.clear_cards()
        for card in player:
            self.state.add_card_to("player", card.rank, card.suit)
        for card in dealer:
            self.state.add_card_to("dealer", card.rank, card.suit)
        self.status_label.setText(t("test.sent"))
        self.message.emit(t("test.sent"))
        self.open_table.emit()

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.retranslate_registered()
        self._set_table_headers()
        self._update_region_status()
        for target in TARGETS:
            for combo, detection in zip(
                self._suit_combos[target].values(), self.detections[target]
            ):
                for index in range(1, combo.count()):
                    suit = combo.itemData(index)
                    if suit:
                        combo.setItemText(index, t("suit." + suit))
        self._refresh_all()

    def _load_from_settings(self) -> None:
        self.recognizer.min_confidence = self.settings.recognition_threshold


__all__ = ["OfflineTestPage", "ImageRegionCanvas"]
