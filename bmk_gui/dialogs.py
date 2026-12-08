"""Dialogs of the GUI besides the main window (T2, moved from app.py).

The read-only diagnostics window and the thread that builds its report.
"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

import diagnostics
from bmk_gui import texts
from theme import tr


class DiagnosticsCollector(QThread):
    """Builds the diagnostic report off the GUI thread (T3); standard library
    work only, the result comes back through a queued signal."""

    report_ready = Signal(str)

    def __init__(self, data: diagnostics.ReportInput, parent=None) -> None:
        super().__init__(parent)
        self.data = data

    def run(self) -> None:  # noqa: D401 - Qt naming
        try:
            text = diagnostics.build_report(self.data)
        except Exception as exc:  # never let the thread die silently
            text = diagnostics.failure_report(exc)
        self.report_ready.emit(text)


def fixed_pitch_font(widget: QWidget) -> QFont:
    """A fixed-pitch font in the size of the widget's font, chosen by family
    name (widget.font() is a copy, the widget keeps its own).

    Never asks the platform theme for its fixed font: with Qt's GTK3 platform
    theme that query turned the platform's general font into monospace, and
    the next system theme switch gave it to the fields, the combo boxes and
    the log (seen on Debian 13 XFCE; tests/test_app.py)."""
    font = widget.font()
    font.setFamilies(["monospace"])
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    return font


class DiagnosticsDialog(QDialog):
    """Read-only view of the report; the user copies it (T3)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(texts.gui_text("gui.diagnostics.title"))
        self.setModal(True)
        layout = QVBoxLayout(self)
        intro = QLabel(texts.gui_text("gui.diagnostics.intro"))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        layout.addWidget(intro)
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text_view.setFont(fixed_pitch_font(self))
        self.text_view.setAccessibleName(tr("Diagnosztikai jelentés"))
        layout.addWidget(self.text_view, 1)
        self.status = QLabel(texts.gui_text("gui.diagnostics.collecting"))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.copy_button = QPushButton(texts.gui_text("gui.diagnostics.copy"))
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        self.close_button = QPushButton(texts.gui_text("gui.diagnostics.close"))
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self.resize(640, 480)

    def show_report(self, text: str) -> None:
        self.text_view.setPlainText(text)
        self.copy_button.setEnabled(True)
        self.status.setText(texts.gui_text("gui.diagnostics.ready"))

    def copy_to_clipboard(self) -> None:
        QGuiApplication.clipboard().setText(self.text_view.toPlainText())
        self.status.setText(texts.gui_text("gui.diagnostics.copied"))
