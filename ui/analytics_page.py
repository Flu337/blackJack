"""Analytics dashboard: KPIs, card frequencies and historical trends."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from database.db import Database

from . import theme
from .widgets import BarChart, StatTile, TrendChart

RANK_ORDER = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


class AnalyticsPage(QWidget):
    def __init__(self, db: Database, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self._build()
        self.refresh()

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
        layout.setSpacing(16)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Analytics")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Observed results and card frequencies versus the active theoretical profile."
        )
        subtitle.setObjectName("pageSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        header.addWidget(refresh)
        layout.addLayout(header)

        # KPI tiles
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self.tiles = {
            "rounds": StatTile("Total rounds", "0", "completed and recorded"),
            "win_rate": StatTile("Win rate", "0.0%", "wins / all rounds"),
            "wins": StatTile("Wins", "0", "including blackjacks"),
            "losses": StatTile("Losses", "0", ""),
            "pushes": StatTile("Pushes", "0", ""),
            "net": StatTile("Net units", "0.00", "sum of recorded net results"),
            "roi": StatTile("ROI", "0.0%", "net / total amount bet"),
            "adherence": StatTile("Followed recommendation", "0.0%", "action = recommendation"),
        }
        order = ["rounds", "win_rate", "wins", "losses", "pushes", "net", "roi", "adherence"]
        for index, key in enumerate(order):
            kpi_grid.addWidget(self.tiles[key], index // 4, index % 4)
        layout.addLayout(kpi_grid)

        # card distribution
        card_panel = QFrame()
        card_panel.setObjectName("panel")
        card_layout = QVBoxLayout(card_panel)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(10)
        card_header = QHBoxLayout()
        card_title = QLabel("CARD DISTRIBUTION \u2014 OBSERVED VS THEORETICAL")
        card_title.setObjectName("sectionTitle")
        card_header.addWidget(card_title)
        card_header.addStretch(1)
        self.profile_label = QLabel("")
        self.profile_label.setObjectName("smallHint")
        card_header.addWidget(self.profile_label)
        card_layout.addLayout(card_header)
        self.card_chart = BarChart()
        card_layout.addWidget(self.card_chart, 1)
        self.card_table = QTableWidget(0, 6)
        self.card_table.setHorizontalHeaderLabels(
            ["Rank", "Player cards", "Dealer cards", "Observed", "Theoretical", "Delta"]
        )
        self.card_table.verticalHeader().setVisible(False)
        self.card_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.card_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.card_table.setAlternatingRowColors(True)
        self.card_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.card_table.setMinimumHeight(220)
        self.card_table.setMaximumHeight(280)
        card_layout.addWidget(self.card_table)
        self.card_note = QLabel(
            "Under the independent-generation model, observed frequencies are expected to "
            "approach the profile over time. Past cards do not change the next draw."
        )
        self.card_note.setObjectName("smallHint")
        self.card_note.setWordWrap(True)
        card_layout.addWidget(self.card_note)
        layout.addWidget(card_panel)

        # trends
        trend_panel = QFrame()
        trend_panel.setObjectName("panel")
        trend_layout = QVBoxLayout(trend_panel)
        trend_layout.setContentsMargins(18, 16, 18, 16)
        trend_layout.setSpacing(10)
        trend_title = QLabel("HISTORICAL TRENDS")
        trend_title.setObjectName("sectionTitle")
        trend_layout.addWidget(trend_title)
        self.trend_chart = TrendChart()
        trend_layout.addWidget(self.trend_chart, 1)
        self.trend_table = QTableWidget(0, 7)
        self.trend_table.setHorizontalHeaderLabels(
            ["Day", "Rounds", "Wins", "Losses", "Pushes", "Win rate", "Net"]
        )
        self.trend_table.verticalHeader().setVisible(False)
        self.trend_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.trend_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.trend_table.setAlternatingRowColors(True)
        self.trend_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.trend_table.setMinimumHeight(160)
        trend_layout.addWidget(self.trend_table)
        layout.addWidget(trend_panel)
        layout.addStretch(1)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        stats = self.db.stats()
        rounds = stats.total_rounds
        self.tiles["rounds"].set_value(f"{rounds:,}")
        self.tiles["win_rate"].set_value(f"{stats.win_rate * 100:.1f}%")
        self.tiles["wins"].set_value(f"{stats.wins:,}", theme.GREEN if stats.wins else None)
        self.tiles["losses"].set_value(f"{stats.losses:,}", theme.RED if stats.losses else None)
        self.tiles["pushes"].set_value(f"{stats.pushes:,}", theme.GOLD if stats.pushes else None)
        self.tiles["net"].set_value(
            f"{stats.net_units:+.2f}",
            theme.GREEN if stats.net_units > 0 else theme.RED if stats.net_units < 0 else None,
        )
        self.tiles["roi"].set_value(f"{stats.roi * 100:+.1f}%")
        self.tiles["adherence"].set_value(f"{stats.adherence * 100:.1f}%")
        self.tiles["adherence"].set_hint(
            f"{stats.followed_recommendation:,} of {rounds:,} rounds"
        )

        # card frequencies
        counts = self.db.card_frequency()
        total_cards = sum(counts["all"].values())
        profile = self.settings.active()
        probs = profile.normalized()
        self.profile_label.setText(
            f"{profile.name} \u00b7 {total_cards:,} observed cards"
        )
        labels = list(RANK_ORDER)
        observed = [
            counts["all"][rank] / total_cards * 100 if total_cards else 0.0
            for rank in labels
        ]
        expected = [probs.get(rank, 0.0) * 100 for rank in labels]
        self.card_chart.set_data(
            labels,
            [
                ("Observed", observed, theme.ACCENT),
                ("Theoretical", expected, theme.GOLD),
            ],
        )
        self.card_table.setRowCount(len(labels))
        for row, rank in enumerate(labels):
            player = counts["player"][rank]
            dealer = counts["dealer"][rank]
            obs = counts["all"][rank] / total_cards if total_cards else 0.0
            exp = probs.get(rank, 0.0)
            delta = obs - exp
            values = [
                rank,
                f"{player:,}",
                f"{dealer:,}",
                f"{obs * 100:.2f}%",
                f"{exp * 100:.2f}%",
                f"{delta * 100:+.2f} pp",
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    if col == 0
                    else Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                if col == 5 and total_cards:
                    item.setForeground(
                        Qt.GlobalColor.green if delta >= 0 else Qt.GlobalColor.red
                    )
                self.card_table.setItem(row, col, item)

        # trends
        trend = self.db.daily_trend(30)
        self.trend_chart.set_data(
            [row["day"] for row in trend],
            [row["win_rate"] for row in trend],
        )
        self.trend_table.setRowCount(len(trend))
        for row, entry in enumerate(reversed(trend)):
            values = [
                entry["day"],
                str(entry["rounds"]),
                str(entry["wins"]),
                str(entry["losses"]),
                str(entry["pushes"]),
                f"{entry['win_rate'] * 100:.1f}%",
                f"{entry['net']:+.2f}",
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    if col == 0
                    else Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                if col == 6:
                    item.setForeground(
                        Qt.GlobalColor.green if entry["net"] > 0
                        else Qt.GlobalColor.red if entry["net"] < 0
                        else Qt.GlobalColor.gray
                    )
                self.trend_table.setItem(row, col, item)


__all__ = ["AnalyticsPage"]
