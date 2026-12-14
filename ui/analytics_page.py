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
from i18n import t

from . import theme
from .localized import LocalizedMixin
from .widgets import BarChart, StatTile, TrendChart

RANK_ORDER = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


class AnalyticsPage(LocalizedMixin, QWidget):
    def __init__(
        self, db: Database, settings: AppSettings, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._init_localized()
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
        titles.addWidget(self.localized_label("analytics.title", "pageTitle"))
        titles.addWidget(self.localized_label("analytics.subtitle", "pageSubtitle"))
        header.addLayout(titles)
        header.addStretch(1)
        refresh = self.localized_button("common.refresh")
        refresh.clicked.connect(self.refresh)
        header.addWidget(refresh)
        layout.addLayout(header)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self._tile_keys = {
            "rounds": ("analytics.tile_rounds", "analytics.tile_rounds_hint"),
            "win_rate": ("analytics.tile_win_rate", "analytics.tile_win_rate_hint"),
            "wins": ("analytics.tile_wins", "analytics.tile_wins_hint"),
            "losses": ("analytics.tile_losses", ""),
            "pushes": ("analytics.tile_pushes", ""),
            "net": ("analytics.tile_net", "analytics.tile_net_hint"),
            "roi": ("analytics.tile_roi", "analytics.tile_roi_hint"),
            "adherence": (
                "analytics.tile_adherence",
                "analytics.tile_adherence_hint",
            ),
        }
        self.tiles = {
            key: StatTile(
                t(title_key),
                "0",
                t(hint_key) if hint_key else "",
            )
            for key, (title_key, hint_key) in self._tile_keys.items()
        }
        order = [
            "rounds",
            "win_rate",
            "wins",
            "losses",
            "pushes",
            "net",
            "roi",
            "adherence",
        ]
        for index, key in enumerate(order):
            kpi_grid.addWidget(self.tiles[key], index // 4, index % 4)
        layout.addLayout(kpi_grid)

        card_panel = QFrame()
        card_panel.setObjectName("panel")
        card_layout = QVBoxLayout(card_panel)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(10)
        card_header = QHBoxLayout()
        card_header.addWidget(
            self.localized_label("analytics.card_title", "sectionTitle")
        )
        card_header.addStretch(1)
        self.profile_label = QLabel("")
        self.profile_label.setObjectName("smallHint")
        card_header.addWidget(self.profile_label)
        card_layout.addLayout(card_header)
        self.card_chart = BarChart()
        card_layout.addWidget(self.card_chart, 1)
        self.card_table = QTableWidget(0, 6)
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
        self.card_note = self.localized_label("analytics.card_note", "smallHint")
        self.card_note.setWordWrap(True)
        card_layout.addWidget(self.card_note)
        layout.addWidget(card_panel)

        trend_panel = QFrame()
        trend_panel.setObjectName("panel")
        trend_layout = QVBoxLayout(trend_panel)
        trend_layout.setContentsMargins(18, 16, 18, 16)
        trend_layout.setSpacing(10)
        trend_layout.addWidget(
            self.localized_label("analytics.trend_title", "sectionTitle")
        )
        self.trend_chart = TrendChart()
        trend_layout.addWidget(self.trend_chart, 1)
        self.trend_table = QTableWidget(0, 7)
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
        self._set_table_headers()

    def _set_table_headers(self) -> None:
        self.card_table.setHorizontalHeaderLabels(
            [
                t("analytics.col_rank"),
                t("analytics.col_player"),
                t("analytics.col_dealer"),
                t("analytics.col_observed"),
                t("analytics.col_theoretical"),
                t("analytics.col_delta"),
            ]
        )
        self.trend_table.setHorizontalHeaderLabels(
            [
                t("analytics.col_day"),
                t("analytics.col_rounds"),
                t("analytics.col_wins"),
                t("analytics.col_losses"),
                t("analytics.col_pushes"),
                t("analytics.col_win_rate"),
                t("analytics.col_net"),
            ]
        )

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.retranslate_registered()
        for key, (title_key, hint_key) in self._tile_keys.items():
            self.tiles[key].set_title(t(title_key))
            if hint_key:
                self.tiles[key].set_hint(t(hint_key))
        self._set_table_headers()
        self.refresh()

    def refresh(self) -> None:
        stats = self.db.stats()
        rounds = stats.total_rounds
        self.tiles["rounds"].set_value(f"{rounds:,}")
        self.tiles["win_rate"].set_value(f"{stats.win_rate * 100:.1f}%")
        self.tiles["wins"].set_value(
            f"{stats.wins:,}", theme.GREEN if stats.wins else None
        )
        self.tiles["losses"].set_value(
            f"{stats.losses:,}", theme.RED if stats.losses else None
        )
        self.tiles["pushes"].set_value(
            f"{stats.pushes:,}", theme.GOLD if stats.pushes else None
        )
        self.tiles["net"].set_value(
            f"{stats.net_units:+.2f}",
            theme.GREEN
            if stats.net_units > 0
            else theme.RED
            if stats.net_units < 0
            else None,
        )
        self.tiles["roi"].set_value(f"{stats.roi * 100:+.1f}%")
        self.tiles["adherence"].set_value(f"{stats.adherence * 100:.1f}%")
        self.tiles["adherence"].set_hint(
            t(
                "analytics.followed",
                followed=f"{stats.followed_recommendation:,}",
                total=f"{rounds:,}",
            )
        )

        counts = self.db.card_frequency()
        total_cards = sum(counts["all"].values())
        profile = self.settings.active()
        probs = profile.normalized()
        self.profile_label.setText(
            t(
                "analytics.profile_line",
                name=profile.name,
                count=f"{total_cards:,}",
            )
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
                (t("analytics.series_observed"), observed, theme.ACCENT),
                (t("analytics.series_theoretical"), expected, theme.GOLD),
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
                f"{delta * 100:+.2f} {t('analytics.pp')}",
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
                        Qt.GlobalColor.green
                        if entry["net"] > 0
                        else Qt.GlobalColor.red
                        if entry["net"] < 0
                        else Qt.GlobalColor.gray
                    )
                self.trend_table.setItem(row, col, item)


__all__ = ["AnalyticsPage"]
