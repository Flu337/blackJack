"""Round history page with CSV export and cleanup controls."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.paths import export_dir
from database.db import Database

from . import theme

OUTCOME_TEXT = {"win": "WIN", "loss": "LOSS", "push": "PUSH", "surrender": "SURRENDER"}


class HistoryPage(QWidget):
    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._build()
        self.refresh()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Game history")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Completed rounds stored locally. Recommendations are saved with the outcome."
        )
        subtitle.setObjectName("pageSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        self.count_label = QLabel("0 rounds")
        self.count_label.setObjectName("badge")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        export = QPushButton("Export CSV\u2026")
        export.setProperty("role", "primary")
        export.clicked.connect(self._export)
        delete = QPushButton("Delete selected")
        delete.clicked.connect(self._delete_selected)
        clear = QPushButton("Clear all")
        clear.setProperty("role", "danger")
        clear.clicked.connect(self._clear_all)
        toolbar.addWidget(refresh)
        toolbar.addWidget(export)
        toolbar.addStretch(1)
        toolbar.addWidget(delete)
        toolbar.addWidget(clear)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(
            ["Date", "Player", "Dealer", "Total", "Action", "Recommended",
             "Outcome", "Bet", "Net", "EV"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel("No rounds recorded yet. Complete a round on the Table page.")
        self.empty_label.setObjectName("hint")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        self.status = QLabel("")
        self.status.setObjectName("smallHint")
        layout.addWidget(self.status)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        rounds = self.db.fetch_rounds(limit=1000)
        total = self.db.count_rounds()
        self.count_label.setText(f"{total:,} round{'s' if total != 1 else ''}")
        self.table.setRowCount(len(rounds))
        self.empty_label.setVisible(not rounds)
        for row, record in enumerate(rounds):
            created = record.created_at.replace("T", " ")
            values = [
                created,
                record.player_text,
                record.dealer_text,
                str(record.player_total),
                record.action,
                record.recommended or "",
                OUTCOME_TEXT.get(record.outcome, record.outcome.upper()),
                f"{record.bet:.2f}",
                f"{record.net:+.2f}",
                "\u2014" if record.ev is None else f"{record.ev:+.3f}",
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, record.id)
                if col in (7, 8, 9, 3):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                if col == 6:
                    color = theme.OUTCOME_COLORS.get(record.outcome, theme.TEXT)
                    item.setForeground(QColor(color))
                if col == 1 or col == 2:
                    item.setFont(self.font())
                self.table.setItem(row, col, item)
        self.status.setText(
            f"Showing {len(rounds):,} of {total:,} rounds. "
            "Database: local SQLite (no network access)."
        )

    def _selected_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return int(value) if value is not None else None

    def _export(self) -> None:
        default_name = export_dir() / f"blackjack_history_{datetime.now():%Y%m%d_%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export history", str(default_name), "CSV files (*.csv)"
        )
        if not path:
            return
        try:
            count = self.db.export_csv(Path(path))
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", f"Could not write CSV:\n{exc}")
            return
        self.status.setText(f"Exported {count:,} rounds to {path}.")
        QMessageBox.information(
            self, "Export complete", f"Exported {count:,} rounds to:\n{path}"
        )

    def _delete_selected(self) -> None:
        round_id = self._selected_id()
        if round_id is None:
            QMessageBox.information(self, "Delete round", "Select a row first.")
            return
        confirm = QMessageBox.question(
            self,
            "Delete round",
            f"Delete round #{round_id}? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.db.delete_round(round_id)
            self.refresh()

    def _clear_all(self) -> None:
        if self.db.count_rounds() == 0:
            return
        confirm = QMessageBox.question(
            self,
            "Clear history",
            "Delete every recorded round? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.db.clear_rounds()
            self.refresh()


__all__ = ["HistoryPage"]
