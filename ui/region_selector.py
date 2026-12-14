"""Full-desktop drag selection overlay for capture regions."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

from i18n import t

from recognition.capture import CaptureUnavailable, capture_fullscreen, virtual_screen_region
from recognition.regions import CaptureRegion


def _bgr_to_pixmap(frame) -> QPixmap:
    height, width = frame.shape[:2]
    image = QImage(
        frame.data,
        width,
        height,
        int(frame.strides[0]),
        QImage.Format.Format_BGR888,
    ).copy()
    return QPixmap.fromImage(image)


class RegionSelectionOverlay(QWidget):
    selected = Signal(object)

    def __init__(self, target_label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.target_label = target_label
        self._start: QPoint | None = None
        self._current: QPoint | None = None
        self._virtual: CaptureRegion | None = None
        self._pixmap: QPixmap | None = None
        self._factor_x = 1.0
        self._factor_y = 1.0
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._prepare()

    def _prepare(self) -> None:
        try:
            self._virtual = virtual_screen_region()
            frame = capture_fullscreen()
            self._pixmap = _bgr_to_pixmap(frame)
        except (CaptureUnavailable, Exception):
            screen = QGuiApplication.primaryScreen()
            if screen is None:
                return
            geometry = screen.virtualGeometry()
            self._virtual = CaptureRegion(
                geometry.x(), geometry.y(), geometry.width(), geometry.height()
            )
            self._pixmap = screen.grabWindow(0)
        if self._virtual is None:
            return
        self.setGeometry(
            self._virtual.left,
            self._virtual.top,
            self._virtual.width,
            self._virtual.height,
        )
        if self._pixmap is not None and self.width() > 0 and self.height() > 0:
            self._factor_x = self._pixmap.width() / float(self.width())
            self._factor_y = self._pixmap.height() / float(self.height())

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._pixmap is not None:
            painter.drawPixmap(self.rect(), self._pixmap)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 125))

        selection = self._selection_rect()
        if selection is not None and self._pixmap is not None:
            source = QRect(
                int(selection.x() * self._factor_x),
                int(selection.y() * self._factor_y),
                max(1, int(selection.width() * self._factor_x)),
                max(1, int(selection.height() * self._factor_y)),
            )
            painter.drawPixmap(selection, self._pixmap, source)
            painter.setPen(QPen(QColor("#d9b766"), 2))
            painter.drawRect(selection)
        elif selection is not None:
            painter.setPen(QPen(QColor("#d9b766"), 2))
            painter.drawRect(selection)

        hint = t("recognition.select_dialog_hint", target=self.target_label)
        painter.setFont(self.font())
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(hint) + 28
        text_height = metrics.height() + 18
        box = QRect(
            (self.width() - text_width) // 2,
            22,
            text_width,
            text_height,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(12, 18, 24, 225))
        painter.drawRoundedRect(box, 8, 8)
        painter.setPen(QColor("#f1d58a"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, hint)
        painter.end()

    def _selection_rect(self) -> QRect | None:
        if self._start is None or self._current is None:
            return None
        return QRect(self._start, self._current).normalized()

    def _physical_region(self, selection: QRect) -> CaptureRegion | None:
        if self._virtual is None:
            return None
        left = self._virtual.left + int(round(selection.left() * self._factor_x))
        top = self._virtual.top + int(round(selection.top() * self._factor_y))
        width = int(round(selection.width() * self._factor_x))
        height = int(round(selection.height() * self._factor_y))
        if width < 20 or height < 12:
            return None
        return CaptureRegion(left, top, width, height)

    # ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.position().toPoint()
            self._current = self._start
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._start is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self._start is None:
            return
        self._current = event.position().toPoint()
        selection = self._selection_rect()
        if selection is None:
            return
        region = self._physical_region(selection)
        if region is None:
            self._start = None
            self._current = None
            self.update()
            return
        self.selected.emit(region)
        self.close()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)


__all__ = ["RegionSelectionOverlay", "_bgr_to_pixmap"]
