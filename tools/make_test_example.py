"""Generate the offline Test Recognition example table.

Run from the repository root:
    python tools/make_test_example.py
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "examples" / "test_table.png"


def draw_card(painter: QPainter, suit: str, rank: str, x: int, y: int) -> None:
    renderer = QSvgRenderer(str(ROOT / "assets" / "cards" / f"{suit}_{rank}.svg"))
    renderer.render(painter, QRectF(x, y, 150, 210))


def main() -> None:
    app = QApplication.instance() or QApplication([])
    image = QImage(1200, 700, QImage.Format.Format_RGB32)
    image.fill(QColor("#153a2f"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#2d5a49"), 3))
    painter.setBrush(QColor("#1b4638"))
    painter.drawRoundedRect(QRectF(36, 30, 1128, 640), 28, 28)
    painter.setPen(QPen(QColor(205, 170, 102, 110), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(54, 48, 1092, 604), 20, 20)

    draw_card(painter, "diamonds", "10", 415, 95)
    draw_card(painter, "clubs", "7", 585, 95)
    draw_card(painter, "spades", "A", 415, 405)
    draw_card(painter, "hearts", "9", 585, 405)
    painter.end()

    # Qt's offscreen platform may not expose system fonts.  Use OpenCV's
    # built-in Hershey font for the image labels so generation is reproducible.
    frame = np.frombuffer(image.bits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine() // 4, 4
    )[:, : image.width(), :3].copy()
    cv2.putText(
        frame,
        "TEST LAYOUT - OFFLINE ONLY",
        (70, 88),
        cv2.FONT_HERSHEY_DUPLEX,
        0.85,
        (194, 196, 216),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(frame, "DEALER", (90, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (235, 227, 233), 2, cv2.LINE_AA)
    cv2.putText(frame, "PLAYER", (90, 445), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (235, 227, 233), 2, cv2.LINE_AA)
    cv2.putText(frame, "dealer cards", (415, 332), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (178, 189, 169), 1, cv2.LINE_AA)
    cv2.putText(frame, "player cards", (415, 643), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (178, 189, 169), 1, cv2.LINE_AA)
    image = QImage(
        frame.data,
        frame.shape[1],
        frame.shape[0],
        int(frame.strides[0]),
        QImage.Format.Format_BGR888,
    ).copy()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(OUT)):
        raise SystemExit(f"Could not save {OUT}")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
