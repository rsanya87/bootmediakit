"""Qt widgets of the main window with their own size behaviour (T2, moved from app.py).

Labels, check boxes and buttons that elide or wrap their text (the status
line among them, T6), and the process log view. They hold no application state.
"""

from __future__ import annotations

import math
import re

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics, QFontMetricsF
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QWidget,
)


ELLIPSIS = "\u2026"

class ElidedLabel(QLabel):
    """One-line label that shortens long text with "…" instead of clipping.

    A plain text (setText) is shortened in the middle. A text of fixed
    captions and one identifier value (set_identifier_text) keeps the
    captions whole: only the value is shortened, by a fixed rule, to "…"
    and its last IDENTIFIER_TAIL characters (the drive card's detail line,
    the Debian row of T14).
    """

    IDENTIFIER_TAIL = 6

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self._identifier: tuple[str, str] | None = None
        self._auto_tooltip = False
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._full_text = text or ""
        self._identifier = None
        self._elide()

    def set_identifier_text(self, captions: str, value: str) -> None:
        """Show ``captions`` followed by ``value``; only ``value`` may be shortened."""
        self._full_text = captions + value
        self._identifier = (captions, value)
        self._elide()

    def text(self) -> str:
        return self._full_text

    def setToolTip(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._auto_tooltip = False
        super().setToolTip(text)

    def is_elided(self) -> bool:
        return super().text() != self._full_text

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._elide()

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        # A style sheet may change the font (for example to bold): measure again.
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._elide()

    def _shown_text(self, width: int) -> str:
        if self._identifier is None:
            return self.fontMetrics().elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, width)
        captions, value = self._identifier
        if (self.fontMetrics().horizontalAdvance(self._full_text) <= width
                or len(value) <= self.IDENTIFIER_TAIL + 1):
            return self._full_text
        return captions + ELLIPSIS + value[-self.IDENTIFIER_TAIL:]

    def _elide(self) -> None:
        width = max(0, self.contentsRect().width())
        shown = self._shown_text(width)
        QLabel.setText(self, shown)
        if shown != self._full_text and (self._auto_tooltip or not self.toolTip()):
            QLabel.setToolTip(self, self._full_text)
            self._auto_tooltip = True
        elif shown == self._full_text and self._auto_tooltip:
            QLabel.setToolTip(self, "")
            self._auto_tooltip = False


class WrappingLabel(QLabel):
    """A word-wrapping label whose height follows its real width.

    Qt's minimum size hint of a word-wrapping QLabel assumes a narrow width
    (several lines more than needed); the layout asks heightForWidth for
    the real height, so the minimum is one line.
    """

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setWordWrap(True)

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        return QSize(0, self.fontMetrics().lineSpacing())

    def sizeHint(self):  # noqa: N802 - Qt naming
        hint = super().sizeHint()
        width = self.contentsRect().width()
        if width > 0:
            hint.setHeight(self.heightForWidth(self.width()))
        return hint


class StatusLabel(WrappingLabel):
    """The status line: wraps, never truncates, never widens its column (T6).
    Also the image card's file line and the drive card's message line (the
    fix before T8: a message to the user is never shortened with "…").

    A WrappingLabel (its height follows its real width, its minimum is one
    line) with an ignored horizontal size hint, like the mode description:
    the text's natural width does not decide the column widths or the
    two-column threshold; its height counts through heightForWidth. A text
    whose wrapped height differs from the previous one calls the height
    listener (the window chooses its layout again); a text of the same height,
    such as the next progress message, does not.
    """

    def __init__(self, text: str = "", parent=None) -> None:
        self._height_listener = None
        self._wrapped_height = None
        super().__init__("", parent)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.setText(text)

    def set_height_listener(self, listener) -> None:
        self._height_listener = listener

    # Qt wraps only between words: a long path (a mount point in the
    # worker's unmount message) would run past the column. A word without
    # spaces that contains "/" (a path) gets an invisible zero-width space
    # after each "/" and "_" as break points; every other word is shown as
    # given. text() and the accessible name are the text as given.
    BREAK_AFTER = ("/", "_")
    ZERO_WIDTH_SPACE = "\u200b"

    @classmethod
    def with_break_points(cls, text: str) -> str:
        def word(match):
            shown = match.group(0)
            if len(shown) < 2 or "/" not in shown:
                return shown
            for mark in cls.BREAK_AFTER:
                shown = shown.replace(mark, mark + cls.ZERO_WIDTH_SPACE)
            return shown
        return re.sub(r"\S+", word, text)

    def text(self) -> str:
        return super().text().replace(self.ZERO_WIDTH_SPACE, "")

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        super().setText(self.with_break_points(text))
        self.setAccessibleName(text)
        height = self.heightForWidth(max(1, self.width()))
        changed = self._wrapped_height is not None and height != self._wrapped_height
        self._wrapped_height = height
        if changed and self._height_listener is not None:
            self._height_listener()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        # The layout gave a new width: the next text compares with this one.
        self._wrapped_height = self.heightForWidth(max(1, self.width()))


class SpanningColumn(QWidget):
    """A column of cards that spans two grid rows (the lost-drive layout).

    QGridLayout sizes a multi-row item by its size hint, not by its
    heightForWidth, and a widget's size hint takes the height at the hint
    width. This Qt behaviour is established by measurement only (Qt 6.12.1,
    no Qt source or documentation installed; docs/progress.md, T6). Once the column has a real width, the hint height is the height
    at that width, so a wrapping text in it (the status line, T6) is not
    counted as wrapped at a narrower width than it gets.
    """

    def sizeHint(self):  # noqa: N802 - Qt naming
        hint = super().sizeHint()
        if self.width() > 0 and self.hasHeightForWidth():
            hint.setHeight(self.heightForWidth(self.width()))
        return hint


class CheckBoxLabel(QLabel):
    """Wrapping text of a WrappingCheckBox; a click toggles the check box."""

    def __init__(self, check_box: QCheckBox) -> None:
        super().__init__()
        self.setObjectName("checkBoxLabel")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setBuddy(check_box)
        self.setProperty("checkFocus", False)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt naming
        check_box = self.buddy()
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
            and check_box is not None
            and check_box.isEnabled()
        ):
            check_box.setFocus(Qt.FocusReason.MouseFocusReason)
            check_box.click()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class WrappingCheckBox(QCheckBox):
    """Check box whose text wraps (QCheckBox text never does).

    The QCheckBox itself has no text; ``label`` shows it and must be put next
    to the box in the layout. ``text()``/``setText()`` keep the QCheckBox API,
    the accessible name is the full text, focus and the Space key stay on the
    check box, and the label follows its enabled state (T5, pseudo-locale work).
    """

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.label = CheckBoxLabel(self)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._text = text or ""
        self.label.setText(self._text)
        self.setAccessibleName(self._text)

    def text(self) -> str:
        return self._text

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.label.setEnabled(self.isEnabled())

    def focusInEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().focusInEvent(event)
        self._show_focus(True)

    def focusOutEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().focusOutEvent(event)
        self._show_focus(False)

    def _show_focus(self, focused: bool) -> None:
        # The focus frame of a check box is drawn around its text, which is
        # now in the label: mark the label instead.
        self.label.setProperty("checkFocus", focused)
        self.label.style().unpolish(self.label)
        self.label.style().polish(self.label)
        self.label.update()


class WrappingButton(QPushButton):
    """Checkable push button whose text wraps instead of being cut off.

    QPushButton never wraps, and a checked mode button is drawn bold, which
    its size hint does not account for; at narrow widths the end of the text
    was cut off. The QPushButton itself has no text; ``label`` shows it,
    bold when checked. ``text()``/``setText()`` keep the QPushButton API and
    the accessible name is the full text. Clicks go through the label to the
    button; focus, Space and the focus frame stay on the button.
    """

    CHECKED_WEIGHT = QFont.Weight(650)

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.label = QLabel(self)
        self.label.setObjectName("buttonLabel")
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.label.setProperty("checked", False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.addWidget(self.label)
        self.toggled.connect(self._show_checked)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._text = text or ""
        self.label.setText(self._text)
        self.setAccessibleName(self._text)
        self.updateGeometry()

    def text(self) -> str:
        return self._text

    def label_font(self) -> QFont:
        # From the button's own (inherited) font, so system font changes apply.
        font = self.font()
        font.setWeight(self.CHECKED_WEIGHT if self.isChecked() else QFont.Weight.Normal)
        return font

    def _show_checked(self, checked: bool) -> None:
        self.label.setFont(self.label_font())
        self.label.setProperty("checked", checked)
        self.label.style().unpolish(self.label)
        self.label.style().polish(self.label)
        self.updateGeometry()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.label.setEnabled(self.isEnabled())
        elif event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.label.setFont(self.label_font())

    def _margins(self) -> tuple[int, int]:
        margins = self.layout().contentsMargins()
        return margins.left() + margins.right(), margins.top() + margins.bottom()

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt naming
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt naming
        horizontal, vertical = self._margins()
        metrics = QFontMetrics(self.label_font())
        text_rect = metrics.boundingRect(
            0, 0, max(1, width - horizontal), 10_000, int(Qt.TextFlag.TextWordWrap), self._text
        )
        return max(self.minimumHeight(), text_rect.height() + vertical)

    def sizeHint(self):  # noqa: N802 - Qt naming
        horizontal, _vertical = self._margins()
        width = QFontMetrics(self.label_font()).horizontalAdvance(self._text) + horizontal
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        # The longest word must fit; the rest may wrap.
        horizontal, _vertical = self._margins()
        metrics = QFontMetrics(self.label_font())
        widest = max((metrics.horizontalAdvance(word) for word in self._text.split()), default=0)
        width = widest + horizontal
        return QSize(width, self.heightForWidth(width))


class LogView(QPlainTextEdit):
    """Process log: asks only for its minimum height and takes the spare
    space; long logs scroll inside the box, never the window.

    The minimum is four whole lines of the current font (T7(a), E2), in every
    layout profile, recomputed when the widget's or the application's font
    or the style (frame and padding) changes."""

    MIN_LINES = 4

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.update_line_minimum()

    def line_minimum_height(self) -> int:
        """MIN_LINES lines without a scroll bar, measured (Qt 6.12.1, offscreen,
        DejaVu, Noto and Adwaita Sans at 13 and 15 px): the document lays a
        line out at ceil(lineSpacing), adds its margin above and below, and the
        scroll range counts a viewport exactly as tall as the text one line
        short, hence the extra pixel; the frame and the style sheet's padding
        are the contents margins."""
        self.ensurePolished()
        line = math.ceil(QFontMetricsF(self.font()).lineSpacing())
        margins, viewport = self.contentsMargins(), self.viewportMargins()
        frame = margins.top() + margins.bottom() + viewport.top() + viewport.bottom()
        document = 2 * math.ceil(self.document().documentMargin())
        return self.MIN_LINES * line + document + frame + 1

    def update_line_minimum(self) -> None:
        height = self.line_minimum_height()
        if height != self.minimumHeight():
            self.setMinimumHeight(height)

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.ApplicationFontChange, QEvent.Type.StyleChange):
            self.update_line_minimum()

    def sizeHint(self):  # noqa: N802 - Qt naming
        hint = super().sizeHint()
        hint.setHeight(self.minimumHeight())
        return hint
