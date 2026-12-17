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
from i18n import t

from . import theme
from .card_assets import svg_renderer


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
    """A locally rendered playing card, card back or quiet empty slot."""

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
        self._renderer = None
        self.setFixedSize(width, height)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._sync_renderer()

    def _sync_renderer(self) -> None:
        if self._placeholder:
            self._renderer = None
        elif self._card is not None and not self._face_down:
            self._renderer = svg_renderer(self._card.rank, self._card.suit, False)
        else:
            self._renderer = svg_renderer("A", None, True)

    def set_card_size(self, width: int, height: int) -> None:
        self.setFixedSize(width, height)
        self.updateGeometry()
        self.update()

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
        self._sync_renderer()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(2.5, 1.6, -2.5, -3.6)
        radius = max(4.0, rect.width() * 0.062)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.drawRoundedRect(rect.translated(0.7, 2.0), radius, radius)

        if self._placeholder:
            painter.setBrush(QColor(0, 0, 0, 24))
            painter.setPen(QPen(QColor(255, 255, 255, 28), 1.0, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(rect, radius, radius)
            painter.end()
            return

        if self._renderer is None or not self._renderer.isValid():
            painter.setBrush(QColor("#f8f4ea"))
            painter.setPen(QPen(QColor("#c9bfae"), 1.0))
            painter.drawRoundedRect(rect, radius, radius)
            painter.setPen(QColor("#8e2f2b"))
            painter.setFont(QFont(theme.FONT_FAMILY, max(7, int(rect.height() * 0.075))))
            label = "?" if self._face_down or self._card is None else self._card.rank
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
            painter.end()
            return

        self._renderer.render(painter, rect)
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
        self._layout.setSpacing(max(4, round(width * 0.085)))
        self._layout.addStretch(1)
        self.setMinimumHeight(height + 5)

    def set_cards(
        self,
        cards: Iterable[Card],
        *,
        hole_card: bool = False,
        placeholders: int = 0,
        hidden_indices: Iterable[int] = (),
    ) -> None:
        cards = list(cards)
        hidden = set(hidden_indices)
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._layout.addStretch(1)
        for index, card in enumerate(cards):
            self._layout.addWidget(
                CardView(
                    card,
                    width=self.card_width,
                    height=self.card_height,
                    face_down=index in hidden,
                )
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

    def set_title(self, title: str) -> None:
        self.title.setText(title.upper())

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
        self.set_color(color)
        self.set_value(0.0)

    def set_color(self, color: str) -> None:
        self._color = color
        self.bar.setStyleSheet(
            f"QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}"
        )

    def set_value(
        self, fraction: float, color: str | None = None, *, approximate: bool = False
    ) -> None:
        fraction = max(0.0, min(1.0, float(fraction)))
        if color and color != self._color:
            self.set_color(color)
        self.bar.setValue(int(round(fraction * 1000)))
        prefix = "≈ " if approximate else ""
        self.value_label.setText(prefix + f"{fraction * 100:.1f}%")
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
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, t("chart.no_data"))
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
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, t("chart.no_rounds"))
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
