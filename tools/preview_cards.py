"""Render a contact sheet of the bundled SVG deck for visual inspection."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("spades", "hearts", "diamonds", "clubs")
CARDS = ROOT / "assets" / "cards"
CELL_W, CELL_H = 158, 228
PAD = 12
COLS = 7


def main() -> int:
    app = QApplication([])
    paths = [CARDS / "back.svg"] + [
        CARDS / f"{suit}_{rank}.svg" for suit in SUITS for rank in RANKS
    ]
    rows = (len(paths) + COLS - 1) // COLS
    sheet = QImage(COLS * CELL_W + PAD * 2, rows * CELL_H + PAD * 2, QImage.Format.Format_ARGB32)
    sheet.fill(QColor("#20242b"))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    try:
        for index, path in enumerate(paths):
            col, row = index % COLS, index // COLS
            x = PAD + col * CELL_W
            y = PAD + row * CELL_H
            renderer = QSvgRenderer(str(path))
            if not renderer.isValid():
                raise RuntimeError(f"Invalid SVG: {path}")
            card_rect = QRectF(x + 12, y + 4, 132, 184.8)
            painter.fillRect(card_rect, QColor("#f3efe4"))
            renderer.render(painter, card_rect)
            painter.setPen(QPen(QColor("#414852"), 1))
            painter.drawRect(card_rect)
    finally:
        painter.end()
    target = ROOT / "shots" / "card_deck.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not sheet.save(str(target)):
        raise RuntimeError("Could not save contact sheet")
    print(f"Rendered {len(paths)} SVGs to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
