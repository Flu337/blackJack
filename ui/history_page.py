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
from i18n import nt, t

from . import theme
from .formatting import outcome_label
from .localized import LocalizedMixin


class HistoryPage(LocalizedMixin, QWidget):
    def __init__(self, db: Database, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_localized()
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
        titles.addWidget(self.localized_label("history.title", "pageTitle"))
        subtitle = self.localized_label("history.subtitle", "pageSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        self.count_label = QLabel("")
        self.count_label.setObjectName("badge")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        refresh = self.localized_button("common.refresh")
        refresh.clicked.connect(self.refresh)
        export = self.localized_button("history.export", role="primary")
        export.clicked.connect(self._export)
        delete = self.localized_button("history.delete_selected")
        delete.clicked.connect(self._delete_selected)
        clear = self.localized_button("history.clear_all", role="danger")
        clear.clicked.connect(self._clear_all)
        toolbar.addWidget(refresh)
        toolbar.addWidget(export)
        toolbar.addStretch(1)
        toolbar.addWidget(delete)
        toolbar.addWidget(clear)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 10)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.table.horizontalHeader().setMinimumSectionSize(44)
        for column, width in enumerate((142, 130, 130, 52, 74, 92, 82, 58, 62, 56)):
            self.table.setColumnWidth(column, width)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.setMinimumWidth(0)
        layout.addWidget(self.table, 1)

        self.empty_label = self.localized_label("history.empty", "hint")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        self.status = QLabel("")
        self.status.setObjectName("smallHint")
        layout.addWidget(self.status)
        self._set_table_headers()

    def _set_table_headers(self) -> None:
        self.table.setHorizontalHeaderLabels(
            [
                t("history.col_date"),
                t("history.col_player"),
                t("history.col_dealer"),
                t("history.col_total"),
                t("history.col_action"),
                t("history.col_recommended"),
                t("history.col_outcome"),
                t("history.col_bet"),
                t("history.col_net"),
                t("history.col_ev"),
            ]
        )

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.retranslate_registered()
        self._set_table_headers()
        self.refresh()

    def refresh(self) -> None:
        rounds = self.db.fetch_rounds(limit=1000)
        total = self.db.count_rounds()
        self.count_label.setText(nt("history.count", total))
        self.table.setRowCount(len(rounds))
        self.empty_label.setVisible(not rounds)
        for row, record in enumerate(rounds):
            created = record.created_at.replace("T", " ")
            values = [
                created,
                record.player_text,
                record.dealer_text,
                record.player_total_text,
                record.action,
                record.recommended or "",
                outcome_label(record.outcome),
                f"{record.bet:.2f}",
                f"{record.net:+.2f}",
                "—" if record.ev is None else f"{record.ev:+.3f}",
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
            t(
                "history.showing",
                shown=f"{len(rounds):,}",
                total=f"{total:,}",
            )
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
            self,
            t("history.export_title"),
            str(default_name),
            t("history.export_filter"),
        )
        if not path:
            return
        try:
            count = self.db.export_csv(Path(path))
        except OSError as exc:
            QMessageBox.warning(
                self,
                t("history.export_failed_title"),
                t("history.export_failed", error=exc),
            )
            return
        self.status.setText(
            t("history.exported_status", count=f"{count:,}", path=path)
        )
        QMessageBox.information(
            self,
            t("history.export_done_title"),
            t("history.export_done", count=f"{count:,}", path=path),
        )

    def _delete_selected(self) -> None:
        round_id = self._selected_id()
        if round_id is None:
            QMessageBox.information(
                self, t("history.delete_title"), t("history.select_row")
            )
            return
        confirm = QMessageBox.question(
            self,
            t("history.delete_title"),
            t("history.delete_confirm", id=round_id),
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
            t("history.clear_title"),
            t("history.clear_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.db.clear_rounds()
            self.refresh()


__all__ = ["HistoryPage"]
