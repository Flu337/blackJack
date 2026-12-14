"""Reusable painted widgets: cards, stat tiles, probability bars, charts."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from engine.cards import Card

from . import theme


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        child = item.layout()
        if child is not None:
            clear_layout(child)


class CardView(QWidget):
    """A painted playing card, face-down card or dashed empty slot."""

    def __init__(
        self,
        card: Card | None = None,
        *,
        width: int = 66,
        height: int = 92,
        face_down: bool = False,
        placeholder: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._card = card
        self._face_down = face_down
        self._placeholder = placeholder
        self.setFixedSize(width, height)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_card(
        self,
        card: Card | None,
        *,
        face_down: bool = False,
        placeholder: bool = False,
    ) -> None:
        self._card = card
        self._face_down = face_down
        self._placeholder = placeholder
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(3, 2, -3, -4)
        radius = 9.0

        # soft shadow
        shadow = rect.translated(0, 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 90))
        painter.drawRoundedRect(shadow, radius, radius)

        if self._placeholder:
            pen = QPen(QColor(theme.BORDER_LIGHT), 1.4, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QColor(theme.SURFACE))
            painter.drawRoundedRect(rect, radius, radius)
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.setFont(QFont(theme.FONT_FAMILY, 18, QFont.Weight.DemiBold))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "+")
            painter.end()
            return

        if self._face_down or self._card is None:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, QColor("#223a58"))
            gradient.setColorAt(1.0, QColor("#101a29"))
            painter.setBrush(QBrush(gradient))
            painter.setPen(QPen(QColor("#3a557a"), 1.2))
            painter.drawRoundedRect(rect, radius, radius)

            painter.setPen(QPen(QColor(255, 255, 255, 22), 1.0))
            step = 9
            x = rect.left() - rect.height()
            while x < rect.right():
                painter.drawLine(
                    QPointF(x, rect.bottom()),
                    QPointF(x + rect.height(), rect.top()),
                )
                x += step
            painter.setPen(QColor(theme.GOLD))
            painter.setFont(QFont(theme.FONT_FAMILY, 20, QFont.Weight.Black))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "?")
            painter.end()
            return

        # face-up card
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, QColor("#fbf8f1"))
        gradient.setColorAt(1.0, QColor("#efe8da"))
        painter.setBrush(QBrush(gradient))
        painter.setPen(QPen(QColor("#d6cdbb"), 1.0))
        painter.drawRoundedRect(rect, radius, radius)

        suit = self._card.suit or "\u2660"
        is_red = suit in ("\u2665", "\u2666")
        ink = QColor("#c0392b") if is_red else QColor("#1b2028")
        painter.setPen(ink)

        rank = self._card.rank
        corner_font = QFont(theme.FONT_FAMILY, 10 if len(rank) < 2 else 8, QFont.Weight.Bold)
        painter.setFont(corner_font)
        corner_h = 16
        painter.drawText(
            QRectF(rect.left() + 6, rect.top() + 4, rect.width() / 2, corner_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            rank,
        )
        painter.setFont(QFont(theme.FONT_FAMILY, 9))
        painter.drawText(
            QRectF(rect.left() + 6, rect.top() + 18, 16, 14),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            suit,
        )

        # mirrored bottom-right corner
        painter.save()
        painter.translate(rect.center())
        painter.rotate(180)
        painter.translate(-rect.center())
        painter.setFont(corner_font)
        painter.drawText(
            QRectF(rect.right() - 6 - rect.width() / 2, rect.bottom() - 4 - corner_h,
                   rect.width() / 2, corner_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            rank,
        )
        painter.setFont(QFont(theme.FONT_FAMILY, 9))
        painter.drawText(
            QRectF(rect.right() - 22, rect.bottom() - 32, 16, 14),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            suit,
        )
        painter.restore()

        # central suit watermark
        painter.setPen(QColor(ink.red(), ink.green(), ink.blue(), 40))
        painter.setFont(QFont("Segoe UI Symbol", 26))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, suit)
        painter.end()


class CardRow(QWidget):
    def __init__(
        self,
        *,
        width: int = 66,
        height: int = 92,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.card_width = width
        self.card_height = height
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self._layout.addStretch(1)
        self.setMinimumHeight(height + 4)

    def set_cards(
        self,
        cards: Iterable[Card],
        *,
        hole_card: bool = False,
        placeholders: int = 0,
    ) -> None:
        cards = list(cards)
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for card in cards:
            self._layout.addWidget(
                CardView(card, width=self.card_width, height=self.card_height)
            )
        if hole_card:
            self._layout.addWidget(
                CardView(
                    None,
                    width=self.card_width,
                    height=self.card_height,
                    face_down=True,
                )
            )
        for _ in range(placeholders):
            self._layout.addWidget(
                CardView(
                    None,
                    width=self.card_width,
                    height=self.card_height,
                    placeholder=True,
                )
            )
        self._layout.addStretch(1)


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)


class StatTile(QFrame):
    def __init__(
        self,
        title: str,
        value: str = "\u2014",
        hint: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("statTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)
        self.title = QLabel(title.upper())
        self.title.setObjectName("statTitle")
        self.value = QLabel(value)
        self.value.setObjectName("statValue")
        self.hint = QLabel(hint)
        self.hint.setObjectName("statHint")
        self.hint.setWordWrap(True)
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.hint)
        layout.addStretch(1)

    def set_value(self, value: str, color: str | None = None) -> None:
        self.value.setText(value)
        self.value.setStyleSheet(f"color: {color};" if color else "")

    def set_hint(self, text: str) -> None:
        self.hint.setText(text)


class ProbabilityBar(QWidget):
    def __init__(
        self,
        label: str,
        color: str = theme.ACCENT,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._color = color
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(10)
        self.label = QLabel(label)
        self.label.setFixedWidth(70)
        self.label.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 9pt;")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.value_label = QLabel("0.0%")
        self.value_label.setFixedWidth(52)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value_label.setStyleSheet("font-size: 9pt; font-weight: 700;")
        layout.addWidget(self.label)
        layout.addWidget(self.bar, 1)
        layout.addWidget(self.value_label)
        self.set_value(0.0)

    def set_color(self, color: str) -> None:
        self._color = color
        self.bar.setStyleSheet(
            f"QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}"
        )

    def set_value(self, fraction: float, color: str | None = None) -> None:
        fraction = max(0.0, min(1.0, float(fraction)))
        if color and color != self._color:
            self.set_color(color)
        self.bar.setValue(int(round(fraction * 1000)))
        self.value_label.setText(f"{fraction * 100:.1f}%")
        self.value_label.setStyleSheet(
            f"font-size: 9pt; font-weight: 700; color: {self._color};"
        )


class BarChart(QWidget):
    """Grouped bar chart with percentage axis, drawn without extra dependencies."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.labels: list[str] = []
        self.series: list[tuple[str, list[float], str]] = []
        self.setMinimumHeight(230)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(
        self,
        labels: Sequence[str],
        series: Sequence[tuple[str, Sequence[float], str]],
    ) -> None:
        self.labels = list(labels)
        self.series = [(name, list(values), color) for name, values, color in series]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))
        if not self.labels or not self.series:
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.setFont(QFont(theme.FONT_FAMILY, 10))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No data yet")
            painter.end()
            return

        left, right, top, bottom = 42, 14, 30, 30
        plot = QRectF(left, top, max(10, self.width() - left - right),
                      max(10, self.height() - top - bottom))
        max_value = max((max(values) for _, values, _ in self.series), default=0.0)
        max_value = max(5.0, max_value * 1.18)
        nice_max = math.ceil(max_value / 5.0) * 5.0
        grid_pen = QPen(QColor(theme.BORDER), 1)
        painter.setFont(QFont(theme.FONT_FAMILY, 8))
        for i in range(5):
            fraction = i / 4
            y = plot.bottom() - fraction * plot.height()
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.drawText(
                QRectF(0, y - 8, left - 8, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{nice_max * fraction:.0f}%",
            )

        n = len(self.labels)
        group_width = plot.width() / n
        series_count = max(1, len(self.series))
        bar_width = min(18.0, group_width * 0.72 / series_count)
        painter.setFont(QFont(theme.FONT_FAMILY, 8))
        for idx, label in enumerate(self.labels):
            center = plot.left() + group_width * (idx + 0.5)
            total_width = bar_width * series_count + 3 * (series_count - 1)
            start = center - total_width / 2
            for s_idx, (_, values, color) in enumerate(self.series):
                value = values[idx] if idx < len(values) else 0.0
                height = plot.height() * (value / nice_max)
                bar = QRectF(start + s_idx * (bar_width + 3),
                             plot.bottom() - height, bar_width, height)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(color))
                painter.drawRoundedRect(bar, 3, 3)
            painter.setPen(QColor(theme.TEXT_MUTED))
            painter.drawText(
                QRectF(center - group_width / 2, plot.bottom() + 6, group_width, 18),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                label,
            )

        # legend
        x = plot.left()
        painter.setFont(QFont(theme.FONT_FAMILY, 8))
        for name, _, color in self.series:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(QRectF(x, 10, 10, 10), 2, 2)
            painter.setPen(QColor(theme.TEXT_MUTED))
            painter.drawText(QRectF(x + 15, 4, 120, 20),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
            x += 24 + painter.fontMetrics().horizontalAdvance(name)
        painter.end()


class TrendChart(QWidget):
    """Win-rate trend line over days."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.labels: list[str] = []
        self.values: list[float] = []
        self.setMinimumHeight(190)

    def set_data(self, labels: Sequence[str], values: Sequence[float]) -> None:
        self.labels = list(labels)
        self.values = [max(0.0, min(1.0, float(v))) for v in values]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))
        if not self.labels or not self.values:
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.setFont(QFont(theme.FONT_FAMILY, 10))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No completed rounds yet")
            painter.end()
            return

        left, right, top, bottom = 42, 16, 20, 32
        plot = QRectF(left, top, max(10, self.width() - left - right),
                      max(10, self.height() - top - bottom))
        painter.setFont(QFont(theme.FONT_FAMILY, 8))
        for i in range(5):
            fraction = i / 4
            y = plot.bottom() - fraction * plot.height()
            painter.setPen(QPen(QColor(theme.BORDER), 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.drawText(QRectF(0, y - 8, left - 8, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             f"{fraction * 100:.0f}%")

        count = len(self.values)
        if count == 1:
            points = [QPointF(plot.center().x(), plot.bottom() - plot.height() * self.values[0])]
        else:
            points = [
                QPointF(
                    plot.left() + plot.width() * i / (count - 1),
                    plot.bottom() - plot.height() * value,
                )
                for i, value in enumerate(self.values)
            ]

        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        fill_path = QPainterPath(path)
        fill_path.lineTo(points[-1].x(), plot.bottom())
        fill_path.lineTo(points[0].x(), plot.bottom())
        fill_path.closeSubpath()
        gradient = QLinearGradient(plot.topLeft(), plot.bottomLeft())
        gradient.setColorAt(0.0, QColor(47, 129, 247, 80))
        gradient.setColorAt(1.0, QColor(47, 129, 247, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(fill_path)

        painter.setPen(QPen(QColor(theme.ACCENT), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.setBrush(QColor(theme.ACCENT))
        painter.setPen(QPen(QColor(theme.SURFACE), 1))
        for point in points:
            painter.drawEllipse(point, 3.4, 3.4)

        painter.setPen(QColor(theme.TEXT_MUTED))
        step = max(1, count // 7)
        for i, label in enumerate(self.labels):
            if i % step and i != count - 1:
                continue
            x = plot.left() + (plot.width() * i / (count - 1) if count > 1 else plot.width() / 2)
            painter.drawText(QRectF(x - 40, plot.bottom() + 8, 80, 18),
                             Qt.AlignmentFlag.AlignHCenter, label[-5:])
        painter.end()


__all__ = [
    "BarChart",
    "CardRow",
    "CardView",
    "Divider",
    "ProbabilityBar",
    "StatTile",
    "TrendChart",
    "clear_layout",
]
