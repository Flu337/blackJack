"""Programmatic application icon (kept as a resource for the EXE build)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap, QPen

from . import theme


def make_pixmap(size: int = 256) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(size * 0.05, size * 0.05, size * 0.90, size * 0.90)

    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0.0, QColor("#152033"))
    gradient.setColorAt(1.0, QColor("#0b0f14"))
    painter.setBrush(gradient)
    painter.setPen(QPen(QColor(theme.GOLD), max(2.0, size * 0.018)))
    painter.drawRoundedRect(rect, size * 0.20, size * 0.20)

    painter.setPen(QColor(theme.GOLD))
    painter.setFont(QFont(theme.FONT_FAMILY, int(size * 0.36), QFont.Weight.Black))
    painter.drawText(
        QRectF(0, size * 0.16, size, size * 0.56),
        Qt.AlignmentFlag.AlignCenter,
        "21",
    )
    painter.setPen(QColor(theme.TEXT_MUTED))
    painter.setFont(QFont(theme.FONT_FAMILY, int(size * 0.095), QFont.Weight.DemiBold))
    painter.drawText(
        QRectF(0, size * 0.66, size, size * 0.18),
        Qt.AlignmentFlag.AlignCenter,
        "RADMIR",
    )
    painter.end()
    return pixmap


def make_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_pixmap(size))
    return icon


__all__ = ["make_icon", "make_pixmap"]
