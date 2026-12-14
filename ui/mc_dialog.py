"""Monte Carlo simulation dialog with a cancellable worker thread."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from engine.analysis import Analysis
from engine.cards import Card
from engine.simulator import (
    DEFAULT_SAMPLE_SIZES,
    MonteCarloSimulator,
    SimulationCancelled,
    SimulationResult,
)
from i18n import t

from . import theme
from .formatting import localized_sim_note
from .widgets import Divider


class SimulationWorker(QThread):
    progress = Signal(int, int)
    succeeded = Signal(object)
    failed = Signal(str)
    was_cancelled = Signal()

    def __init__(
        self,
        rules,
        profile,
        player_cards: list[Card],
        dealer_cards: list[Card],
        action: str,
        samples: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.rules = rules
        self.profile = profile
        self.player_cards = list(player_cards)
        self.dealer_cards = list(dealer_cards)
        self.action = action
        self.samples = samples
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:  # noqa: D401
        simulator = MonteCarloSimulator(self.rules, self.profile)
        try:
            result = simulator.simulate(
                self.player_cards,
                self.dealer_cards,
                action=self.action,
                samples=self.samples,
                progress=lambda done, total: self.progress.emit(done, total),
                cancel=lambda: self._cancel,
            )
        except SimulationCancelled:
            self.was_cancelled.emit()
        except Exception as exc:  # pragma: no cover - defensive UI path
            self.failed.emit(str(exc))
        else:
            self.succeeded.emit(result)


class MonteCarloDialog(QDialog):
    def __init__(
        self,
        analysis: Analysis,
        state,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("mc.window_title"))
        self.setMinimumSize(600, 560)
        self.setModal(True)
        self.analysis = analysis
        self.state = state
        self.settings = settings
        self.worker: SimulationWorker | None = None
        self.result: SimulationResult | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        title = QLabel(t("mc.title"))
        title.setObjectName("pageTitle")
        title.setStyleSheet("font-size: 16pt;")
        layout.addWidget(title)
        subtitle = QLabel(t("mc.subtitle"))
        subtitle.setObjectName("pageSubtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        hand_row = QHBoxLayout()
        player_text = " ".join(c.rank for c in state.player_cards)
        dealer_text = " ".join(c.rank for c in state.dealer_cards[:1])
        hand_row.addWidget(QLabel(t("mc.player", cards=player_text)))
        hand_row.addSpacing(16)
        hand_row.addWidget(QLabel(t("mc.dealer", cards=dealer_text)))
        hand_row.addStretch(1)
        layout.addLayout(hand_row)

        action_frame = QFrame()
        action_frame.setObjectName("panel")
        action_layout = QVBoxLayout(action_frame)
        action_layout.setContentsMargins(14, 12, 14, 12)
        action_layout.setSpacing(8)
        action_title = QLabel(t("mc.action_title"))
        action_title.setObjectName("sectionTitle")
        action_layout.addWidget(action_title)
        action_buttons = QHBoxLayout()
        self.action_group = QButtonGroup(self)
        self.action_group.setExclusive(True)
        default_action = analysis.recommended or analysis.available_actions[0]
        for action in ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER"):
            button = QPushButton(action)
            button.setProperty("role", "action")
            button.setCheckable(True)
            button.setEnabled(analysis.actions[action].available)
            button.setChecked(action == default_action)
            button.clicked.connect(
                lambda _checked, a=action: self._update_comparison(a)
            )
            self.action_group.addButton(button)
            action_buttons.addWidget(button)
        action_layout.addLayout(action_buttons)
        layout.addWidget(action_frame)

        sample_frame = QFrame()
        sample_frame.setObjectName("panel")
        sample_layout = QVBoxLayout(sample_frame)
        sample_layout.setContentsMargins(14, 12, 14, 12)
        sample_layout.setSpacing(8)
        sample_title = QLabel(t("mc.sample_title"))
        sample_title.setObjectName("sectionTitle")
        sample_layout.addWidget(sample_title)
        samples_row = QHBoxLayout()
        self.sample_group = QButtonGroup(self)
        default_samples = settings.mc_samples
        for size in DEFAULT_SAMPLE_SIZES:
            button = QPushButton(f"{size // 1000}K")
            button.setProperty("role", "samples")
            button.setCheckable(True)
            button.setChecked(size == default_samples)
            button.clicked.connect(lambda _c, s=size: self._set_samples(s))
            self.sample_group.addButton(button)
            samples_row.addWidget(button)
        self.samples = default_samples
        sample_layout.addLayout(samples_row)
        layout.addWidget(sample_frame)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.status = QLabel(t("mc.ready"))
        self.status.setObjectName("hint")
        layout.addWidget(self.status)

        layout.addWidget(Divider())
        self.result_box = QFrame()
        self.result_box.setObjectName("panel")
        self.result_layout = QVBoxLayout(self.result_box)
        self.result_layout.setContentsMargins(16, 14, 16, 14)
        self.result_layout.setSpacing(8)
        result_title = QLabel(t("mc.result_title"))
        result_title.setObjectName("sectionTitle")
        self.result_layout.addWidget(result_title)
        self.result_grid = QGridLayout()
        self.result_grid.setHorizontalSpacing(18)
        self.result_grid.setVerticalSpacing(7)
        self.result_layout.addLayout(self.result_grid)
        self.result_note = QLabel(t("mc.result_note_empty"))
        self.result_note.setObjectName("smallHint")
        self.result_note.setWordWrap(True)
        self.result_layout.addWidget(self.result_note)
        layout.addWidget(self.result_box, 1)

        buttons = QHBoxLayout()
        self.compare = QLabel("")
        self.compare.setObjectName("hint")
        buttons.addWidget(self.compare, 1)
        self.cancel_button = QPushButton(t("mc.cancel"))
        self.cancel_button.setProperty("role", "danger")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel)
        self.run_button = QPushButton(t("mc.run"))
        self.run_button.setProperty("role", "primary")
        self.run_button.clicked.connect(self._run)
        self.close_button = QPushButton(t("mc.close"))
        self.close_button.clicked.connect(self.close)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.close_button)
        buttons.addWidget(self.run_button)
        layout.addLayout(buttons)

        self._update_comparison(default_action)

    # ------------------------------------------------------------------
    def _selected_action(self) -> str:
        button = self.action_group.checkedButton()
        return button.text() if button else (self.analysis.recommended or "STAND")

    def _set_samples(self, size: int) -> None:
        self.samples = size

    def _update_comparison(self, action: str) -> None:
        exact = self.analysis.actions[action].ev
        self.compare.setText(t("mc.exact", action=action, ev=exact))

    def _run(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        action = self._selected_action()
        samples = self.samples
        if samples not in DEFAULT_SAMPLE_SIZES:
            samples = 50_000
        self.run_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText(t("mc.simulating", samples=f"{samples:,}"))
        self.result_note.setText(t("mc.result_caption"))
        self.settings.mc_samples = samples

        self.worker = SimulationWorker(
            self.state.settings.rules,
            self.state.settings.active(),
            list(self.state.player_cards),
            list(self.state.dealer_cards[:1]),
            action,
            samples,
            self,
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.succeeded.connect(self._on_success)
        self.worker.failed.connect(self._on_failed)
        self.worker.was_cancelled.connect(self._on_cancelled)
        self.worker.finished.connect(self._on_thread_finished)
        self.worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setValue(int(done / total * 1000))
        self.status.setText(
            t("mc.progress", done=f"{done:,}", total=f"{total:,}")
        )

    def _on_success(self, result: SimulationResult) -> None:
        self.result = result
        while self.result_grid.count():
            item = self.result_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        rows = [
            (t("mc.row_action"), result.action, theme.ACCENT),
            (
                t("mc.row_ev"),
                f"{result.ev:+.4f} ± {result.std_error:.4f}",
                theme.GOLD,
            ),
            (
                t("mc.row_wlp"),
                f"{result.p_win * 100:.2f}% / {result.p_loss * 100:.2f}% / {result.p_push * 100:.2f}%",
                theme.TEXT,
            ),
            (t("mc.row_bust"), f"{result.p_bust * 100:.2f}%", theme.RED),
            (t("mc.row_mean"), f"{result.mean_total:.2f}", theme.TEXT),
            (t("mc.row_elapsed"), t("common.seconds", value=result.elapsed), theme.TEXT_MUTED),
            (t("mc.row_samples"), f"{result.samples:,}", theme.TEXT_MUTED),
        ]
        for row, (label, value, color) in enumerate(rows):
            key = QLabel(label)
            key.setObjectName("hint")
            val = QLabel(value)
            val.setStyleSheet(f"font-weight: 800; color: {color};")
            self.result_grid.addWidget(key, row, 0)
            self.result_grid.addWidget(val, row, 1)
        self.result_grid.setColumnStretch(1, 1)
        exact = self.analysis.actions[result.action].ev
        delta = result.ev - exact
        self.result_note.setText(
            t(
                "mc.result_note",
                exact=exact,
                delta=delta,
                note=localized_sim_note(result.note),
            )
        )
        self.progress.setValue(1000)
        self.status.setText(t("mc.complete"))
        self.settings.mc_samples = result.samples

    def _on_failed(self, message: str) -> None:
        self.status.setText(t("mc.failed"))
        QMessageBox.warning(self, t("mc.failed_title"), message)

    def _on_cancelled(self) -> None:
        self.progress.setValue(0)
        self.status.setText(t("mc.cancelled"))

    def _on_thread_finished(self) -> None:
        self.run_button.setEnabled(True)
        self.close_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.worker = None

    def _cancel(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.status.setText(t("mc.cancelling"))

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        event.accept()


__all__ = ["MonteCarloDialog", "SimulationWorker"]
