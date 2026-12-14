"""Small helpers that register widgets for live language switching."""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton, QWidget

from i18n import t


class LocalizedMixin:
    def _init_localized(self) -> None:
        self._tr_texts: list[tuple[QWidget, str]] = []
        self._tr_tips: list[tuple[QWidget, str]] = []
        self._tr_placeholders: list[tuple[QWidget, str]] = []

    def _bind_text(self, widget: QWidget, key: str) -> QWidget:
        self._tr_texts.append((widget, key))
        return widget

    def _bind_tip(self, widget: QWidget, key: str) -> QWidget:
        self._tr_tips.append((widget, key))
        return widget

    def _bind_placeholder(self, widget: QWidget, key: str) -> QWidget:
        self._tr_placeholders.append((widget, key))
        return widget

    def _label(self, key: str, object_name: str | None = None) -> QLabel:
        label = QLabel(t(key))
        if object_name:
            label.setObjectName(object_name)
        return label  # type: ignore[return-value]

    def _button(
        self,
        key: str,
        *,
        role: str | None = None,
        checkable: bool = False,
    ) -> QPushButton:
        button = QPushButton(t(key))
        if role:
            button.setProperty("role", role)
        if checkable:
            button.setCheckable(True)
        return button

    def _checkbox(self, key: str) -> QCheckBox:
        return QCheckBox(t(key))

    def localized_label(self, key: str, object_name: str | None = None) -> QLabel:
        label = self._label(key, object_name)
        self._bind_text(label, key)
        return label

    def localized_button(
        self,
        key: str,
        *,
        role: str | None = None,
        checkable: bool = False,
    ) -> QPushButton:
        button = self._button(key, role=role, checkable=checkable)
        self._bind_text(button, key)
        return button

    def localized_checkbox(self, key: str) -> QCheckBox:
        box = self._checkbox(key)
        self._bind_text(box, key)
        return box

    def retranslate_registered(self) -> None:
        for widget, key in self._tr_texts:
            if isinstance(widget, QPushButton):
                widget.setText(t(key))
            elif isinstance(widget, QCheckBox):
                widget.setText(t(key))
            elif isinstance(widget, QLabel):
                widget.setText(t(key))
            else:  # pragma: no cover - defensive
                try:
                    widget.setText(t(key))  # type: ignore[attr-defined]
                except Exception:
                    pass
        for widget, key in self._tr_tips:
            widget.setToolTip(t(key))
        for widget, key in self._tr_placeholders:
            try:
                widget.setPlaceholderText(t(key))  # type: ignore[attr-defined]
            except Exception:
                pass

    def retranslate(self) -> None:
        self.retranslate_registered()


__all__ = ["LocalizedMixin"]
