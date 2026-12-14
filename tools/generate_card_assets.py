"""Generate the complete local playing-card SVG deck.

The deck is original vector artwork drawn with primitives and paths.  It is
generated once and committed under ``assets/cards`` so the application never
needs network access.  Run from the project root:

    python tools/generate_card_assets.py

The generator is deterministic; running it again produces identical files.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase, QPainterPath
from PySide6.QtWidgets import QApplication

CARD_WIDTH = 300
CARD_HEIGHT = 420
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "cards"

RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("S", "H", "D", "C")

SUIT_NAMES = {"S": "spades", "H": "hearts", "D": "diamonds", "C": "clubs"}

PALETTES = {
    "S": {
        "ink": "#171a1d",
        "deep": "#29323b",
        "mid": "#3f4c58",
        "pale": "#eceeea",
        "paper": "#f7f5ef",
        "accent": "#b08a4f",
        "skin": "#e5c09b",
        "hair": "#3b2d25",
        "name": "SPADES",
    },
    "H": {
        "ink": "#a8232c",
        "deep": "#7c1c25",
        "mid": "#a9343c",
        "pale": "#f7e8e5",
        "paper": "#fbf4ef",
        "accent": "#bd9454",
        "skin": "#e8c4a1",
        "hair": "#6b3527",
        "name": "HEARTS",
    },
    "D": {
        "ink": "#b62f28",
        "deep": "#863027",
        "mid": "#c0503f",
        "pale": "#f8ebe2",
        "paper": "#fbf5ec",
        "accent": "#c09a58",
        "skin": "#e7c29d",
        "hair": "#4a2b22",
        "name": "DIAMONDS",
    },
    "C": {
        "ink": "#18261d",
        "deep": "#294536",
        "mid": "#3d5e48",
        "pale": "#e8eee4",
        "paper": "#f7f5ed",
        "accent": "#aa8953",
        "skin": "#e3bf99",
        "hair": "#2f2a22",
        "name": "CLUBS",
    },
}

SUIT_SHAPES = {
    "S": (
        '<path d="M50 4C50 4 13 33 13 60c0 15 11 26 26 26 6 0 11-2 15-7'
        "-1 11-6 21-14 29h20c-8-8-13-18-14-29 4 5 9 7 15 7 15 0 26-11 "
        '26-26C87 33 50 4 50 4z"/>'
    ),
    "H": (
        '<path d="M50 93C22 71 8 54 8 34 8 18 20 7 35 7c7 0 12 3 15 9 '
        '3-6 8-9 15-9 15 0 27 11 27 27 0 20-14 37-42 59z"/>'
    ),
    "D": '<path d="M50 3 88 50 50 97 12 50z"/>',
    "C": (
        '<circle cx="50" cy="25" r="22"/><circle cx="22" cy="59" r="22"/>'
        '<circle cx="78" cy="59" r="22"/>'
        '<path d="M45 63c3 14 1 25-8 34h26c-9-9-11-20-8-34z"/>'
    ),
}

# Standard-ish pip layouts, in card coordinates.  Lower-row pips are inverted.
PIP_LAYOUTS = {
    "2": [(150, 108, 0), (150, 312, 1)],
    "3": [(150, 96, 0), (150, 210, 0), (150, 324, 1)],
    "4": [(101, 101, 0), (199, 101, 0), (101, 319, 1), (199, 319, 1)],
    "5": [
        (101, 101, 0),
        (199, 101, 0),
        (150, 210, 0),
        (101, 319, 1),
        (199, 319, 1),
    ],
    "6": [
        (101, 94, 0),
        (199, 94, 0),
        (101, 210, 0),
        (199, 210, 0),
        (101, 326, 1),
        (199, 326, 1),
    ],
    "7": [
        (101, 90, 0),
        (199, 90, 0),
        (150, 156, 0),
        (101, 226, 0),
        (199, 226, 0),
        (101, 330, 1),
        (199, 330, 1),
    ],
    "8": [
        (101, 88, 0),
        (199, 88, 0),
        (150, 151, 0),
        (101, 205, 0),
        (199, 205, 0),
        (150, 269, 1),
        (101, 332, 1),
        (199, 332, 1),
    ],
    "9": [
        (101, 83, 0),
        (199, 83, 0),
        (101, 148, 0),
        (199, 148, 0),
        (150, 210, 0),
        (101, 272, 1),
        (199, 272, 1),
        (101, 337, 1),
        (199, 337, 1),
    ],
    "10": [
        (101, 78, 0),
        (199, 78, 0),
        (101, 137, 0),
        (199, 137, 0),
        (150, 184, 0),
        (101, 238, 1),
        (199, 238, 1),
        (150, 286, 1),
        (101, 343, 1),
        (199, 343, 1),
    ],
}


def esc(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def suit_mark(
    suit: str,
    cx: float,
    cy: float,
    size: float,
    color: str,
    *,
    rotate: int = 0,
    opacity: float = 1.0,
) -> str:
    scale = size / 100.0
    return (
        f'<g transform="translate({cx - size / 2:.2f} {cy - size / 2:.2f}) '
        f'scale({scale:.5f}) rotate({rotate} 50 50)" fill="{color}" '
        f'opacity="{opacity:.3f}">{SUIT_SHAPES[suit]}</g>'
    )


_QT_APP = None
_RANK_FONT_FAMILY = "Caladea"


def _qt_app():
    global _QT_APP
    if _QT_APP is None:
        _QT_APP = QApplication.instance() or QApplication([])
    families = QFontDatabase.families()
    if _RANK_FONT_FAMILY not in families:
        # Caladea is a freely licensed serif face.  The generated outline is
        # embedded in the SVG, so the runtime application needs no font file.
        fallback = ["Georgia", "Times New Roman", "Cambria", "DejaVu Serif"]
        for candidate in fallback:
            if candidate in families:
                return _QT_APP, candidate
        raise RuntimeError("No suitable serif font available to build card indices")
    return _QT_APP, _RANK_FONT_FAMILY


def _path_to_svg(path: QPainterPath) -> str:
    parts: list[str] = []
    i = 0
    while i < path.elementCount():
        element = path.elementAt(i)
        if element.type == QPainterPath.ElementType.MoveToElement:
            parts.append(f"M{element.x:.3f} {element.y:.3f}")
        elif element.type == QPainterPath.ElementType.LineToElement:
            parts.append(f"L{element.x:.3f} {element.y:.3f}")
        elif element.type == QPainterPath.ElementType.CurveToElement:
            c1 = path.elementAt(i + 1)
            c2 = path.elementAt(i + 2)
            end = path.elementAt(i + 3)
            parts.append(
                f"C{c1.x:.3f} {c1.y:.3f} {c2.x:.3f} {c2.y:.3f} "
                f"{end.x:.3f} {end.y:.3f}"
            )
            i += 2
        i += 1
    if not parts:
        raise RuntimeError("Empty rank outline")
    return "".join(parts) + "Z"


def rank_glyph(
    rank: str,
    x: float,
    y: float,
    height: float,
    color: str,
    *,
    max_width: float | None = None,
) -> str:
    """Return rank letters as embedded vector outlines (no runtime fonts)."""

    _, family = _qt_app()
    font = QFont(family)
    font.setPixelSize(180)
    font.setWeight(QFont.Weight.Bold)
    path = QPainterPath()
    path.addText(0, 0, font, rank)
    bounds = path.boundingRect()
    if bounds.width() <= 0 or bounds.height() <= 0:
        raise RuntimeError(f"Could not outline rank {rank}")
    scale = height / bounds.height()
    if max_width and bounds.width() * scale > max_width:
        scale = max_width / bounds.width()
    tx = x - bounds.left() * scale
    ty = y - bounds.top() * scale
    return (
        f'<g transform="translate({tx:.3f} {ty:.3f}) scale({scale:.5f})">'
        f'<path d="{_path_to_svg(path)}" fill="{color}"/></g>'
    )


def card_base(paper: str) -> str:
    return (
        f'<rect width="{CARD_WIDTH}" height="{CARD_HEIGHT}" rx="16" fill="{paper}"/>'
        f'<rect x="3.2" y="3.2" width="293.6" height="413.6" rx="13.5" '
        'fill="none" stroke="#cdc3b2" stroke-width="1.4"/>'
        '<rect x="7.2" y="7.2" width="285.6" height="405.6" rx="10.5" '
        'fill="none" stroke="#e6e0d4" stroke-width="0.8"/>'
    )


def corner_index(rank: str, suit: str, palette: dict[str, str]) -> str:
    glyph = rank_glyph(rank, 20, 11, 32, palette["ink"], max_width=46)
    top = f'{glyph}{suit_mark(suit, 33, 60, 17, palette["ink"])}'
    bottom = f'<g transform="rotate(180 150 210)">{top}</g>'
    return top + bottom


def ornamental_panel(suit: str, palette: dict[str, str], top: int = 61, height: int = 298) -> str:
    """Frame and suit-specific background filigree for a court card."""
    ink = palette["ink"]
    accent = palette["accent"]
    pale = palette["pale"]
    pieces = [
        f'<rect x="30" y="{top}" width="240" height="{height}" rx="5" fill="{pale}" '
        f'stroke="{accent}" stroke-width="2"/>',
        f'<rect x="36" y="{top + 6}" width="228" height="{height - 12}" rx="3" '
        f'fill="none" stroke="{ink}" stroke-width="0.9" opacity="0.30"/>',
    ]
    # Large ghost suit behind the figure.
    pieces.append(suit_mark(suit, 150, 220, 155, ink, opacity=0.055))
    if suit == "S":
        for offset in range(0, 5):
            y = top + 20 + offset * 64
            pieces.append(
                f'<path d="M44 {y} L256 {y - 28}" stroke="{ink}" stroke-width="1" opacity="0.06"/>'
            )
        for cx, cy in ((52, top + 25), (248, top + 25), (52, top + height - 25), (248, top + height - 25)):
            pieces.append(suit_mark("S", cx, cy, 19, ink, opacity=0.55))
    elif suit == "H":
        for cx, cy, flip in (
            (52, top + 28, 1),
            (248, top + 28, -1),
            (52, top + height - 28, -1),
            (248, top + height - 28, 1),
        ):
            pieces.append(
                f'<path d="M{cx} {cy + 13} C{cx + flip * 3} {cy + 1} '
                f'{cx + flip * 24} {cy - 1} {cx + flip * 26} {cy + 15} '
                f'C{cx + flip * 18} {cy + 17} {cx + flip * 7} {cy + 11} {cx} {cy + 13}z" '
                f'fill="none" stroke="{accent}" stroke-width="1.4" opacity="0.7"/>'
            )
    elif suit == "D":
        for cx, cy in ((55, top + 30), (245, top + 30), (55, top + height - 30), (245, top + height - 30)):
            pieces.append(
                f'<path d="M{cx} {cy - 12} L{cx + 12} {cy} L{cx} {cy + 12} '
                f'L{cx - 12} {cy}z" fill="none" stroke="{accent}" stroke-width="1.4" '
                'opacity="0.75"/>'
            )
            pieces.append(suit_mark("D", cx, cy, 11, palette["ink"], opacity=0.5))
    else:
        for cx, cy in ((54, top + 30), (246, top + 30), (54, top + height - 30), (246, top + height - 30)):
            pieces.append(suit_mark("C", cx, cy, 21, ink, opacity=0.55))
    return "".join(pieces)


def common_head(suit: str, palette: dict[str, str], rank: str) -> str:
    skin = palette["skin"]
    ink = palette["ink"]
    hair = palette["hair"]
    accent = palette["accent"]
    pieces = []
    if rank == "Q":
        # Hair mass behind the face.
        pieces.append(
            f'<path d="M120 132 C112 100 129 83 150 83 C171 83 188 100 180 132 '
            f'L184 198 C172 208 128 208 116 198 Z" fill="{hair}" opacity="0.92"/>'
        )
        pieces.append(
            f'<path d="M113 144 C98 170 102 205 117 221 L128 210 C118 192 118 169 126 151 Z" '
            f'fill="{hair}" opacity="0.86"/>'
        )
        pieces.append(
            f'<path d="M187 144 C202 170 198 205 183 221 L172 210 C182 192 182 169 174 151 Z" '
            f'fill="{hair}" opacity="0.86"/>'
        )
    else:
        pieces.append(
            f'<path d="M125 142 C118 110 131 88 150 88 C169 88 182 110 175 142 '
            f'C168 127 159 119 150 119 C141 119 132 127 125 142z" fill="{hair}"/>'
        )
    pieces.append(
        f'<path d="M136 199 L136 178 L164 178 L164 199 C159 207 141 207 136 199z" fill="{skin}"/>'
    )
    pieces.append(
        f'<ellipse cx="150" cy="151" rx="23" ry="28" fill="{skin}" stroke="{ink}" stroke-width="1"/>'
    )
    # Ears and simple face.
    pieces.append(f'<ellipse cx="126" cy="153" rx="5" ry="8" fill="{skin}" stroke="{ink}" stroke-width="0.7"/>')
    pieces.append(f'<ellipse cx="174" cy="153" rx="5" ry="8" fill="{skin}" stroke="{ink}" stroke-width="0.7"/>')
    pieces.append(f'<path d="M138 143 Q143 139 148 143" fill="none" stroke="{hair}" stroke-width="2"/>')
    pieces.append(f'<path d="M152 143 Q157 139 162 143" fill="none" stroke="{hair}" stroke-width="2"/>')
    pieces.append(f'<circle cx="143" cy="148" r="2.2" fill="{ink}"/>')
    pieces.append(f'<circle cx="157" cy="148" r="2.2" fill="{ink}"/>')
    pieces.append(f'<path d="M150 150 L149 158 Q150 160 153 158" fill="none" stroke="{ink}" stroke-width="1.1"/>')
    if rank == "K":
        pieces.append(
            f'<path d="M130 162 C136 157 142 161 150 158 C158 161 164 157 170 162 '
            f'C166 184 158 194 150 194 C142 194 134 184 130 162z" fill="{hair}"/>'
        )
        pieces.append(f'<path d="M141 170 Q150 176 159 170" fill="none" stroke="{skin}" stroke-width="1.2"/>')
    elif rank == "Q":
        pieces.append(f'<path d="M142 169 Q150 165 158 169 Q154 175 150 175 Q146 175 142 169z" fill="#a83b43"/>')
        pieces.append(f'<circle cx="150" cy="177" r="1.4" fill="{ink}" opacity="0.45"/>')
    else:
        pieces.append(f'<path d="M143 171 Q150 175 157 171" fill="none" stroke="{ink}" stroke-width="1.2"/>')
    return "".join(pieces)


def crown(rank: str, palette: dict[str, str]) -> str:
    gold = palette["accent"]
    ink = palette["ink"]
    pale = "#f4e4b8"
    if rank == "K":
        return (
            f'<path d="M120 123 L127 94 L138 111 L150 86 L162 111 L173 94 L180 123z" '
            f'fill="{gold}" stroke="{ink}" stroke-width="1.5"/>'
            f'<rect x="118" y="121" width="64" height="10" rx="3" fill="{pale}" '
            f'stroke="{ink}" stroke-width="1.2"/>'
            f'<circle cx="127" cy="126" r="2.4" fill="{palette["deep"]}"/>'
            f'<circle cx="150" cy="126" r="2.8" fill="#9b2b32"/>'
            f'<circle cx="173" cy="126" r="2.4" fill="{palette["deep"]}"/>'
        )
    if rank == "Q":
        return (
            f'<path d="M123 124 L131 104 L140 117 L150 96 L160 117 L169 104 L177 124z" '
            f'fill="{gold}" stroke="{ink}" stroke-width="1.3"/>'
            f'<path d="M126 124 Q150 132 174 124" fill="none" stroke="{pale}" stroke-width="3"/>'
            f'<circle cx="131" cy="112" r="2" fill="#a83b43"/>'
            f'<circle cx="150" cy="105" r="2.2" fill="#7b3a95"/>'
            f'<circle cx="169" cy="112" r="2" fill="#a83b43"/>'
        )
    # Jack's soft cap and feather.
    return (
        f'<path d="M122 128 C123 109 134 100 150 100 C166 100 177 109 178 128 '
        f'Q150 140 122 128z" fill="{palette["deep"]}" stroke="{ink}" stroke-width="1.3"/>'
        f'<path d="M121 127 Q150 140 179 127" fill="none" stroke="{gold}" stroke-width="3"/>'
        f'<path d="M166 106 C180 91 194 88 201 80 C198 96 186 112 173 117z" '
        f'fill="{gold}" stroke="{ink}" stroke-width="1"/>'
        f'<circle cx="150" cy="105" r="3" fill="{gold}"/>'
    )


def body_figure(suit: str, palette: dict[str, str], rank: str) -> str:
    ink = palette["ink"]
    deep = palette["deep"]
    mid = palette["mid"]
    accent = palette["accent"]
    pale = palette["pale"]
    skin = palette["skin"]

    pieces = []
    # Arms behind the robe.
    pieces.append(
        f'<path d="M116 211 C99 232 91 263 92 291" fill="none" stroke="{deep}" '
        'stroke-width="19" stroke-linecap="round"/>'
    )
    pieces.append(
        f'<path d="M184 211 C201 232 209 263 208 291" fill="none" stroke="{deep}" '
        'stroke-width="19" stroke-linecap="round"/>'
    )
    pieces.append(f'<circle cx="92" cy="294" r="9" fill="{skin}" stroke="{ink}" stroke-width="1"/>')
    pieces.append(f'<circle cx="208" cy="294" r="9" fill="{skin}" stroke="{ink}" stroke-width="1"/>')

    # Main robe silhouette.
    pieces.append(
        f'<path d="M111 211 Q150 190 189 211 L210 330 Q150 351 90 330z" '
        f'fill="{deep}" stroke="{ink}" stroke-width="1.4"/>'
    )
    # Shoulder mantle.
    pieces.append(
        f'<path d="M114 212 Q150 231 186 212 L195 238 Q150 258 105 238z" '
        f'fill="{mid}" stroke="{accent}" stroke-width="1.2"/>'
    )
    # Central tunic panel.
    pieces.append(
        f'<path d="M132 226 L168 226 L182 326 Q150 338 118 326z" fill="{pale}" '
        f'stroke="{accent}" stroke-width="1.3"/>'
    )
    if rank == "K":
        # Fur collar and hem.
        pieces.append(
            f'<path d="M113 214 Q150 245 187 214 L194 233 Q150 262 106 233z" '
            'fill="#f7f2e6" stroke="#cfc4ae" stroke-width="1"/>'
        )
        pieces.append(
            f'<path d="M93 321 Q150 342 207 321 L211 335 Q150 355 89 335z" '
            'fill="#f7f2e6" stroke="#cfc4ae" stroke-width="1"/>'
        )
        pieces.append(f'<path d="M116 248 L184 248" stroke="{accent}" stroke-width="2"/>')
    elif rank == "Q":
        # Gown folds and necklace.
        for x in (122, 136, 164, 178):
            pieces.append(f'<path d="M{x} 239 L{x + (4 if x < 150 else -4)} 327" stroke="{mid}" stroke-width="2" opacity="0.65"/>')
        pieces.append(
            f'<path d="M135 209 Q150 229 165 209" fill="none" stroke="{accent}" stroke-width="2"/>'
        )
        for x in (140, 150, 160):
            pieces.append(f'<circle cx="{x}" cy="{220 + abs(x - 150) // 3}" r="2" fill="{accent}"/>')
    else:
        # Jack's belt and diagonal sash.
        pieces.append(f'<path d="M120 286 L180 286" stroke="{accent}" stroke-width="5"/>')
        pieces.append(f'<rect x="143" y="281" width="14" height="10" rx="2" fill="{pale}" stroke="{ink}" stroke-width="1"/>')
        pieces.append(f'<path d="M118 240 Q150 256 182 240" fill="none" stroke="{accent}" stroke-width="3"/>')

    # Embroidered suit pattern on the robe.
    for cx, cy, size in ((108, 301, 13), (192, 302, 13), (129, 252, 10), (171, 252, 10)):
        pieces.append(suit_mark(suit, cx, cy, size, accent, opacity=0.8))
    # Chest medallion.
    pieces.append(f'<circle cx="150" cy="269" r="16" fill="{deep}" stroke="{accent}" stroke-width="2"/>')
    pieces.append(suit_mark(suit, 150, 269, 22, "#f3e4bd"))

    # Held objects: sword, sceptre/flower, or halberd/shield.
    if rank == "K":
        pieces.append(
            f'<path d="M214 171 L214 310" stroke="#d8d9d4" stroke-width="6"/>'
            f'<path d="M206 197 L222 197" stroke="{accent}" stroke-width="5"/>'
            f'<path d="M210 183 L218 183" stroke="{accent}" stroke-width="4"/>'
            f'<circle cx="214" cy="315" r="5" fill="{accent}"/>'
            f'<circle cx="84" cy="263" r="17" fill="{accent}" stroke="{ink}" stroke-width="1.2"/>'
            f'<path d="M84 249 L84 277 M70 263 L98 263" stroke="#f5e6bd" stroke-width="3"/>'
        )
    elif rank == "Q":
        pieces.append(
            f'<path d="M214 180 L214 307" stroke="{accent}" stroke-width="4"/>'
            f'<circle cx="214" cy="176" r="8" fill="{accent}" stroke="{ink}" stroke-width="1"/>'
            f'<path d="M214 166 L214 186 M204 176 L224 176" stroke="#f5e6bd" stroke-width="2"/>'
            f'<path d="M85 290 C85 270 85 258 86 244" stroke="{palette["deep"]}" stroke-width="3"/>'
        )
        for angle, dx, dy in ((0, 0, -12), (60, 10, -4), (120, 8, 8), (180, -8, 8), (240, -10, -4)):
            pieces.append(
                f'<circle cx="{86 + dx}" cy="{244 + dy}" r="7" fill="{pale}" '
                f'stroke="{accent}" stroke-width="1.5"/>'
            )
        pieces.append(f'<circle cx="86" cy="244" r="5" fill="{accent}"/>')
        pieces.append(f'<path d="M78 263 Q86 269 94 263" fill="{palette["deep"]}"/>')
    else:
        pieces.append(
            f'<path d="M214 165 L214 315" stroke="{palette["deep"]}" stroke-width="4"/>'
            f'<path d="M214 169 C198 171 195 190 209 196 L214 192z" fill="#d7d9d5" '
            f'stroke="{ink}" stroke-width="1"/>'
            f'<path d="M214 169 C230 171 233 190 219 196 L214 192z" fill="#d7d9d5" '
            f'stroke="{ink}" stroke-width="1"/>'
            f'<path d="M203 205 L225 205" stroke="{accent}" stroke-width="5"/>'
            f'<path d="M86 243 L86 307" stroke="{accent}" stroke-width="3"/>'
            f'<path d="M68 251 Q86 224 104 251 L104 292 Q86 309 68 292z" '
            f'fill="{palette["deep"]}" stroke="{accent}" stroke-width="2"/>'
        )
        pieces.append(suit_mark(suit, 86, 274, 31, "#f3e4bd"))
    return "".join(pieces)


def court_variant_detail(suit: str, palette: dict[str, str], rank: str) -> str:
    """Small suit-specific court details so the twelve figures read distinctly."""
    accent = palette["accent"]
    deep = palette["deep"]
    pale = palette["pale"]
    ink = palette["ink"]
    if suit == "S":
        return (
            f'<path d="M116 247 Q150 260 184 247" fill="none" stroke="{accent}" stroke-width="1"/>'
            f'<path d="M120 257 Q150 269 180 257" fill="none" stroke="{accent}" stroke-width="0.8" opacity="0.7"/>'
            f'<circle cx="116" cy="247" r="2.4" fill="{accent}"/>'
            f'<circle cx="184" cy="247" r="2.4" fill="{accent}"/>'
        )
    if suit == "H":
        return (
            f'<path d="M128 232 Q150 245 172 232" fill="none" stroke="{accent}" stroke-width="1.2"/>'
            + "".join(f'<circle cx="{x}" cy="{236 + abs(x - 150) // 5}" r="2.3" fill="{pale}" stroke="{accent}" stroke-width="0.7"/>' for x in (132, 141, 150, 159, 168))
            + f'<path d="M150 246 C145 240 137 242 137 249 C137 255 150 262 150 262 C150 262 163 255 163 249 C163 242 155 240 150 246z" fill="{accent}" opacity="0.9"/>'
        )
    if suit == "D":
        return (
            f'<path d="M106 238 L194 314" stroke="{accent}" stroke-width="5" opacity="0.85"/>'
            f'<path d="M106 238 L194 314" stroke="{pale}" stroke-width="1" opacity="0.7"/>'
            f'<path d="M166 286 l9 8 -9 8 -9 -8z" fill="{pale}" stroke="{deep}" stroke-width="1"/>'
        )
    return (
        f'<path d="M112 306 C102 292 106 276 119 267" fill="none" stroke="{accent}" stroke-width="1.3"/>'
        f'<path d="M188 306 C198 292 194 276 181 267" fill="none" stroke="{accent}" stroke-width="1.3"/>'
        + "".join(f'<ellipse cx="{x}" cy="{y}" rx="4" ry="2" fill="{accent}" transform="rotate({r} {x} {y})"/>' for x, y, r in ((107, 279, -30), (99, 291, -20), (193, 279, 30), (201, 291, 20)))
        + f'<circle cx="150" cy="238" r="3" fill="{ink}" opacity="0.4"/>'
    )


def court_card(rank: str, suit: str) -> str:
    palette = PALETTES[suit]
    variant = SUITS.index(suit)
    figure = (
        common_head(suit, palette, rank)
        + body_figure(suit, palette, rank)
        + court_variant_detail(suit, palette, rank)
        + crown(rank, palette)
    )
    # Alternate the figure composition across suits, giving the twelve court
    # cards distinct poses as well as distinct palettes and emblems.
    if variant % 2 == 1:
        figure = f'<g transform="translate(300 0) scale(-1 1)">{figure}</g>'
    body = [
        card_base(palette["paper"]),
        ornamental_panel(suit, palette),
        figure,
        corner_index(rank, suit, palette),
    ]
    # Thin side rails with suit finials frame the court illustration.
    for rail_x, rail_rotate in ((18, 0), (282, 180)):
        body.append(
            f'<g transform="rotate({rail_rotate} {rail_x} 210)">'
            f'<path d="M{rail_x} 152 L{rail_x} 268" stroke="{palette["accent"]}" '
            'stroke-width="1.4" opacity="0.9"/>'
            f'{suit_mark(suit, rail_x, 145, 12, palette["ink"], opacity=0.8)}'
            f'{suit_mark(suit, rail_x, 275, 12, palette["ink"], opacity=0.8)}'
            "</g>"
        )
    path_count = "".join(body).count("<path")
    if path_count < 15:  # pragma: no cover - generator sanity guard
        raise RuntimeError(f"Court artwork too sparse for {rank}{suit}")
    return svg_document("".join(body))


def number_card(rank: str, suit: str) -> str:
    palette = PALETTES[suit]
    pieces = [card_base(palette["paper"])]
    pip_size = 39 if rank in ("6", "7", "8") else 37
    if rank in ("9", "10"):
        pip_size = 33
    for cx, cy, inverted in PIP_LAYOUTS[rank]:
        pieces.append(
            suit_mark(
                suit,
                cx,
                cy,
                pip_size,
                palette["ink"],
                rotate=180 if inverted else 0,
            )
        )
    # Fine central hairlines give the number cards a classic engraved feel.
    pieces.append(
        f'<path d="M82 79 C120 70 180 70 218 79" fill="none" stroke="{palette["ink"]}" '
        'stroke-width="0.8" opacity="0.16"/>'
    )
    pieces.append(
        f'<path d="M82 341 C120 350 180 350 218 341" fill="none" stroke="{palette["ink"]}" '
        'stroke-width="0.8" opacity="0.16"/>'
    )
    pieces.append(corner_index(rank, suit, palette))
    return svg_document("".join(pieces))


def ace_card(suit: str) -> str:
    palette = PALETTES[suit]
    ink = palette["ink"]
    accent = palette["accent"]
    pieces = [card_base(palette["paper"])]
    cx, cy = 150, 210

    if suit == "S":
        pieces.append(f'<ellipse cx="{cx}" cy="{cy}" rx="91" ry="124" fill="none" stroke="{accent}" stroke-width="1.5" opacity="0.9"/>')
        pieces.append(f'<ellipse cx="{cx}" cy="{cy}" rx="79" ry="112" fill="none" stroke="{ink}" stroke-width="1" opacity="0.22"/>')
        for angle in range(0, 360, 30):
            pieces.append(
                f'<circle cx="{cx}" cy="89" r="2.2" fill="{accent}" '
                f'transform="rotate({angle} {cx} {cy})"/>'
            )
        pieces.append(suit_mark(suit, cx, cy, 132, ink))
        pieces.append(f'<path d="M117 88 Q150 70 183 88" fill="none" stroke="{accent}" stroke-width="2"/>')
        pieces.append(f'<path d="M117 332 Q150 350 183 332" fill="none" stroke="{accent}" stroke-width="2"/>')
    elif suit == "H":
        pieces.append(f'<path d="M72 210 C60 174 72 127 117 103" fill="none" stroke="{accent}" stroke-width="2"/>')
        pieces.append(f'<path d="M228 210 C240 174 228 127 183 103" fill="none" stroke="{accent}" stroke-width="2"/>')
        pieces.append(f'<path d="M72 210 C60 246 72 293 117 317" fill="none" stroke="{accent}" stroke-width="2"/>')
        pieces.append(f'<path d="M228 210 C240 246 228 293 183 317" fill="none" stroke="{accent}" stroke-width="2"/>')
        for x, y, s in ((83, 118, 18), (217, 118, 18), (83, 302, 18), (217, 302, 18)):
            pieces.append(suit_mark("H", x, y, s, accent, opacity=0.65))
        pieces.append(suit_mark(suit, cx, cy, 128, ink))
        pieces.append(f'<path d="M106 210 Q150 176 194 210 Q150 244 106 210z" fill="none" stroke="{accent}" stroke-width="1.5"/>')
    elif suit == "D":
        for size in (154, 176):
            pieces.append(
                f'<path d="M{cx} {cy - size / 2} L{cx + size * 0.36} {cy} '
                f'L{cx} {cy + size / 2} L{cx - size * 0.36} {cy}z" '
                f'fill="none" stroke="{accent}" stroke-width="1.5" opacity="0.9"/>'
            )
        for x, y, s in ((80, 92, 17), (220, 92, 17), (80, 328, 17), (220, 328, 17)):
            pieces.append(suit_mark("D", x, y, s, accent, opacity=0.65))
        pieces.append(suit_mark(suit, cx, cy, 119, ink))
        pieces.append(f'<path d="M150 126 L172 210 L150 294 L128 210z" fill="none" stroke="{accent}" stroke-width="1" opacity="0.45"/>')
    else:
        pieces.append(f'<circle cx="{cx}" cy="{cy}" r="100" fill="none" stroke="{accent}" stroke-width="1.5"/>')
        pieces.append(f'<circle cx="{cx}" cy="{cy}" r="87" fill="none" stroke="{ink}" stroke-width="1" opacity="0.25"/>')
        for angle in (0, 90, 180, 270):
            pieces.append(
                f'<circle cx="{cx}" cy="102" r="3" fill="{accent}" '
                f'transform="rotate({angle} {cx} {cy})"/>'
            )
        pieces.append(suit_mark(suit, cx, cy, 128, ink))
        pieces.append(f'<path d="M104 210 Q150 172 196 210 Q150 248 104 210z" fill="none" stroke="{accent}" stroke-width="1.4"/>')
        pieces.append(suit_mark("C", 82, 116, 21, accent, opacity=0.65))
        pieces.append(suit_mark("C", 218, 304, 21, accent, opacity=0.65))

    # A restrained high-value accent at the top and bottom.
    pieces.append(f'<path d="M111 70 L189 70" stroke="{accent}" stroke-width="1.2" opacity="0.55"/>')
    pieces.append(f'<path d="M111 350 L189 350" stroke="{accent}" stroke-width="1.2" opacity="0.55"/>')
    pieces.append(corner_index("A", suit, palette))
    return svg_document("".join(pieces))


def line_clip(x0: float, y0: float, x1: float, y1: float, rect: tuple[float, float, float, float]):
    """Clip a line segment to an axis-aligned rectangle (Liang-Barsky)."""
    rx, ry, rw, rh = rect
    dx, dy = x1 - x0, y1 - y0
    p = (-dx, dx, -dy, dy)
    q = (x0 - rx, rx + rw - x0, y0 - ry, ry + rh - y0)
    u0, u1 = 0.0, 1.0
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-9:
            if qi < 0:
                return None
            continue
        t = qi / pi
        if pi < 0:
            u0 = max(u0, t)
        else:
            u1 = min(u1, t)
        if u0 > u1:
            return None
    return (x0 + u0 * dx, y0 + u0 * dy, x0 + u1 * dx, y0 + u1 * dy)


def back_card() -> str:
    pieces = [
        '<rect width="300" height="420" rx="16" fill="#0d2c27"/>',
        '<rect x="4" y="4" width="292" height="412" rx="13" fill="none" stroke="#c0a064" stroke-width="2.5"/>',
        '<rect x="15" y="15" width="270" height="390" rx="8" fill="#123a32" stroke="#c0a064" stroke-width="1"/>',
    ]
    # Diagonal guilloche lattice, clipped mathematically to the inner panel.
    for offset in range(-260, 300, 26):
        for sign in (1, -1):
            if sign == 1:
                segment = line_clip(24, 24 + offset, 276, 24 + offset + 252, (24, 24, 252, 372))
            else:
                segment = line_clip(24, 24 + offset, 276, 24 + offset - 252, (24, 24, 252, 372))
            if segment:
                x0, y0, x1, y1 = segment
                pieces.append(
                    f'<path d="M{x0:.1f} {y0:.1f} L{x1:.1f} {y1:.1f}" '
                    'stroke="#c0a064" stroke-width="0.7" opacity="0.15"/>'
                )
    # Border pips and corner rosettes.
    for x, y in ((32, 32), (268, 32), (32, 388), (268, 388)):
        pieces.append(suit_mark("S", x, y, 18, "#c0a064", opacity=0.85))
    pieces.append('<ellipse cx="150" cy="210" rx="91" ry="119" fill="#0c2b26" stroke="#c0a064" stroke-width="2"/>')
    pieces.append('<ellipse cx="150" cy="210" rx="82" ry="109" fill="none" stroke="#c0a064" stroke-width="0.8" opacity="0.75"/>')
    pieces.append(suit_mark("S", 150, 192, 78, "#d2b477"))
    pieces.append(
        '<path d="M105 267 Q150 287 195 267" fill="none" stroke="#c0a064" stroke-width="1.4"/>'
        '<path d="M116 277 Q150 293 184 277" fill="none" stroke="#c0a064" stroke-width="0.9"/>'
        '<path d="M150 258 L150 286" stroke="#c0a064" stroke-width="1"/>'
    )
    pieces.append('<circle cx="150" cy="300" r="3.2" fill="#c0a064"/>')
    pieces.append(
        '<path d="M44 60 Q76 42 108 60" fill="none" stroke="#c0a064" stroke-width="1" opacity="0.65"/>'
        '<path d="M192 60 Q224 42 256 60" fill="none" stroke="#c0a064" stroke-width="1" opacity="0.65"/>'
        '<path d="M44 360 Q76 378 108 360" fill="none" stroke="#c0a064" stroke-width="1" opacity="0.65"/>'
        '<path d="M192 360 Q224 378 256 360" fill="none" stroke="#c0a064" stroke-width="1" opacity="0.65"/>'
    )
    return svg_document("".join(pieces))


def svg_document(content: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" '
        f'height="{CARD_HEIGHT}" viewBox="0 0 {CARD_WIDTH} {CARD_HEIGHT}">\n'
        f"{content}\n</svg>\n"
    )


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written = 0
    seen: dict[str, str] = {}
    for suit in SUITS:
        for rank in RANKS:
            if rank == "A":
                content = ace_card(suit)
            elif rank in ("J", "Q", "K"):
                content = court_card(rank, suit)
            else:
                content = number_card(rank, suit)
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if digest in seen:
                raise RuntimeError(f"Duplicate artwork: {rank}{suit} equals {seen[digest]}")
            seen[digest] = f"{rank}{suit}"
            path = OUT_DIR / f"{SUIT_NAMES[suit]}_{rank}.svg"
            path.write_text(content, encoding="utf-8")
            written += 1
    (OUT_DIR / "back.svg").write_text(back_card(), encoding="utf-8")
    print(f"Wrote {written} card faces and 1 card back to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
