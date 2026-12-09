"""Responsive layout, minimum size and scrolling (T3, layout work), offscreen.

Proof level: offscreen Qt (logical pixels, fonts of the test machine). It
does not replace the maintainer's checks on real desktops and screens.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="bmk-test-config-")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent, QPoint, QProcess, QRect, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QFontInfo, QFontMetrics, QTextCursor
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QWidget
from shiboken6 import isValid

import app as gui
import iso_utils
import ui_helpers
from gui_sources import gui_code_files, gui_code_text, read as read_gui_source
from text_scan import text_literals
from theme import build_stylesheet
from bmk_gui import devices, texts, widgets

# Logical work areas: 1366x768 at 100 %, and 1280x800 at 125 % (1024x640)
# minus a 44 px panel. Window frames are not part of the offscreen platform.
WORK_AREA = (0, 0, 1366, 728)
# The smallest tested size is the window's own minimum, measured with its
# font (T8; it was the fixed 880x550 before); the other sizes are fixed.
MINIMUM = "minimum"
TESTED_SIZES = (MINIMUM, (1024, 600), (1280, 720), (1366, 700))
TESTED_FONT_SIZES = (9.0, 10.0)
# Offscreen layout results depend on the font: the CI runner uses DejaVu Sans,
# a desktop often Noto Sans, and DejaVu Sans is wider (docs/LESSONS.md). Both
# must be installed; a missing one is an error, not a skip (CI installs
# fonts-dejavu-core and fonts-noto-core; Arch: ttf-dejavu and noto-fonts).
TESTED_FONT_FAMILIES = ("DejaVu Sans", "Noto Sans")
# The start size test (T7(c)) also measures with the 15 px Adwaita Sans, the
# second reference font of the start size; CI installs it (K-H23: Ubuntu
# fonts-adwaita-sans, Arch adwaita-fonts), and its absence is an error.
CI_FONT_FAMILIES = TESTED_FONT_FAMILIES + ("Adwaita Sans",)
FONT_MATRIX = tuple((family, size) for family in TESTED_FONT_FAMILIES for size in TESTED_FONT_SIZES)
FONT_HINT = (
    "Az offscreen elrendezési teszt betűtípusfüggő: a CI DejaVu Sanst használ, "
    "a fejlesztői gép gyakran mást (docs/LESSONS.md)."
)


def require_test_fonts():
    families = set(QFontDatabase.families())
    missing = [family for family in TESTED_FONT_FAMILIES if family not in families]
    if missing:
        raise AssertionError(
            f"Hiányzó teszt-betűtípus: {', '.join(missing)}. Telepítsd (Ubuntu: fonts-dejavu-core, "
            "fonts-noto-core; Arch: ttf-dejavu, noto-fonts). " + FONT_HINT
        )
# Every visible state of the mode card (and the always shown danger warning):
# the minimum once failed in Windows mode because only the default state was
# tested (docs/LESSONS.md).
UI_STATES = (
    "raw",
    "raw-grub-missing",
    "raw-ia32-only",
    "windows-no-iso",
    "windows-not-installer",
    "windows-unverified",
    "windows-uefi",
    "windows-legacy",
    "windows-legacy-grub-missing",
    "windows-legacy-only",
)
_ISO_DIR = tempfile.mkdtemp(prefix="bmk-test-iso-")
WINDOWS_ISO = Path(_ISO_DIR) / "Win11_25H2_Hungarian_x64.iso"
WINDOWS_ISO.write_bytes(b"")


def window_minimum(window):
    """The window's minimum client size (the measured minimum, T8, inside
    the work area)."""
    return window.minimumWidth(), window.minimumHeight()


def resolve_size(window, size):
    return window_minimum(window) if size == MINIMUM else tuple(size)


def tested_sizes(window):
    return [resolve_size(window, size) for size in TESTED_SIZES]


def apply_ui_state(window, state):
    """Put the window into one visible state without touching any device."""
    # Do not depend on whether the test machine has GRUB i386-pc installed.
    window._bios_grub_available = not state.endswith("grub-missing")
    window.apply_grub_availability()
    if state.startswith("raw"):
        # A RAW image with only a 32-bit UEFI loader: the longer RAW text.
        window._ia32_only_image = state == "raw-ia32-only"
        window.select_mode("raw")
        return
    if state == "windows-not-installer":
        # An ISO that 7z lists without an install image: Windows mode blocked.
        window.iso_edit.setText(str(WINDOWS_ISO))
        window._windows_iso_path = None
        window._installer_state = "not_windows"
        window._installer_state_path = str(WINDOWS_ISO.resolve())
    elif state == "windows-unverified":
        # An ISO that 7z cannot list: UEFI description with the note.
        window.iso_edit.setText(str(WINDOWS_ISO))
        window._windows_iso_path = None
        window._installer_state = "unknown"
        window._installer_state_path = str(WINDOWS_ISO.resolve())
    elif state != "windows-no-iso":
        window.iso_edit.setText(str(WINDOWS_ISO))
        window._windows_iso_path = str(WINDOWS_ISO.resolve())
    # UEFI not offered (T1): Legacy selected, the reason in the description.
    # The 32-bit reason is the longest of the three texts.
    window._uefi_block = "x86" if state == "windows-legacy-only" else None
    window.select_mode("windows")
    if state == "windows-legacy" or state == "windows-legacy-grub-missing":
        # With GRUB missing the Legacy item is disabled; the hint is shown
        # next to the selector, which stays on UEFI.
        window.boot_mode_combo.setCurrentIndex(1 if window._bios_grub_available else 0)
    window.update_boot_mode_controls()


# Target-selection notices (the item after T3) on top of every mode state.
DEVICE_NOTICES = ("lost", "lost_no_id", "reselected")
LONG_DEVICE_LABEL = "Very Long Vendor Model Name USB 3.2 Flash Drive, 14.5 GiB"


def overlapping_or_clipped_texts(root):
    """The measuring tool's text check (worst_case_layout text_layout_issues),
    in the tests: visible text elements (QLabel with text, buttons, line
    edits, combo boxes, plain text edits) that overlap in window coordinates
    (a pair where one is the other's ancestor is not checked), and
    word-wrapping labels shorter than their height for their width."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLineEdit, QPlainTextEdit

    def is_text(widget):
        if isinstance(widget, QLabel):
            return bool(widget.text())
        return isinstance(widget, (QAbstractButton, QLineEdit, QComboBox, QPlainTextEdit))

    items = []
    for kind in (QLabel, QAbstractButton, QLineEdit, QComboBox, QPlainTextEdit):
        for widget in root.findChildren(kind):
            if not widget.isVisible() or widget.width() <= 0 or widget.height() <= 0 or not is_text(widget):
                continue
            if any(widget is other for other, _rect in items):
                continue
            items.append((widget, QRect(widget.mapTo(root, widget.rect().topLeft()), widget.size())))
    issues = []
    for index, (first, first_rect) in enumerate(items):
        for second, second_rect in items[index + 1:]:
            if first.isAncestorOf(second) or second.isAncestorOf(first):
                continue
            if first_rect.intersects(second_rect):
                issues.append(f"átfedés: {first.objectName() or type(first).__name__} <-> "
                              f"{second.objectName() or type(second).__name__}")
    for widget, _rect in items:
        if isinstance(widget, QLabel) and widget.wordWrap() and widget.heightForWidth(widget.width()) > widget.height():
            issues.append(f"levágva: {widget.objectName() or type(widget).__name__}: {widget.text()[:40]!r}")
    return sorted(issues)


def apply_device_notice(window, notice):
    """Show a target-selection notice without any device (the combo stays
    empty, so its placeholder is shown as well)."""
    window.device_controller._lost_device = None if notice == "reselected" else {"key": None, "label": LONG_DEVICE_LABEL}
    window.device_controller._device_notice = notice
    window.device_controller.device_changed(-1)
    if notice == "reselected":
        # The reselected notice is shown with a selected drive; only its
        # status text matters for the layout.
        window.device_controller._device_status_shown = True
        window.status_label.setText(texts.gui_text("gui.device.reselected"))
    else:
        window.device_controller.show_device_notice()


# Buttons whose style sheet draws the text bold while the size hint is
# computed with the normal weight (and a checked "modeButton").
BOLD_BUTTON_NAMES = ("primaryButton",)


def _bold(font):
    font.setBold(True)
    return font


def cut_off_texts(window):
    """Visible texts that do not fit their widget (cut or hidden), with reasons.

    Elided labels (ElidedLabel) are excluded: shortening with "…" and the
    full text in the tooltip is their intended behaviour.
    """
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel

    problems = []

    def wrapped_fits(name, text, font, width, height):
        metrics = QFontMetrics(font)
        # A zero-width space is a break point as well (the status line's
        # long paths, T6).
        words = re.split(r"[\s\u200b]+", text)
        widest = max((metrics.horizontalAdvance(word) for word in words), default=0)
        if widest > width:
            problems.append(f"{name}: a leghosszabb szó nem fér el ({widest} > {width}): {text!r}")
        needed = metrics.boundingRect(0, 0, max(1, width), 100_000, int(Qt.TextFlag.TextWordWrap), text).height()
        if needed > height:
            problems.append(f"{name}: a tördelt szöveg nem fér el ({needed} > {height}): {text!r}")

    for widget in window.findChildren(QWidget):
        if not widget.isVisible() or isinstance(widget, widgets.ElidedLabel):
            continue
        name = widget.objectName() or type(widget).__name__
        if isinstance(widget, widgets.WrappingButton):
            label = widget.label
            wrapped_fits(name, widget.text(), widget.label_font(), label.contentsRect().width(),
                         label.contentsRect().height())
        elif isinstance(widget, QLabel):
            text = QLabel.text(widget)  # the text as shown (StatusLabel adds break points)
            if not text or widget.parent() is not None and isinstance(widget.parent(), widgets.WrappingButton):
                continue
            if widget.wordWrap():
                wrapped_fits(name, text, widget.font(), widget.contentsRect().width(), widget.contentsRect().height())
            elif widget.sizeHint().width() > widget.width():
                problems.append(f"{name}: {widget.sizeHint().width()} > {widget.width()}: {text!r}")
        elif isinstance(widget, QAbstractButton) and widget.text():
            need = widget.sizeHint().width()
            bold = widget.objectName() in BOLD_BUTTON_NAMES or (
                widget.objectName() == "modeButton" and widget.isChecked()
            )
            if bold:
                metrics = QFontMetrics(widget.font())
                need += QFontMetrics(_bold(widget.font())).horizontalAdvance(widget.text()) - metrics.horizontalAdvance(widget.text())
            if need > widget.width():
                problems.append(f"{name}: {need} > {widget.width()}: {widget.text()!r}")
        elif isinstance(widget, QComboBox) and widget.currentText():
            if widget.sizeHint().width() > widget.width():
                problems.append(f"{name}: {widget.sizeHint().width()} > {widget.width()}: {widget.currentText()!r}")
    return problems


def describe_state(window):
    return {
        "mode": window.selected_worker_mode(),
        "boot_combo_enabled": window.boot_mode_combo.isEnabled(),
        "grub_hint": window.grub_hint.text(),
        "warning": window.findChild(QWidget, "warningPanel").isVisible(),
    }


def key_controls(window):
    """Controls that must never disappear (docs/INVARIANTS.md C3)."""
    return {
        "forrásfájl": window.iso_edit,
        "tallózás": window.browse_button,
        "célmeghajtó": window.device_combo,
        "frissítés": window.refresh_button,
        "lemezkép mód": window.raw_button,
        "windows mód": window.windows_button,
        "indítási mód": window.boot_mode_combo,
        "ellenőrzés": window.verify_checkbox,
        "megszakítás": window.cancel_button,
        "indítás": window.start_button,
        "figyelmeztetés": window.findChild(QWidget, "warningPanel"),
        "állapot": window.status_label,
        "folyamatjelző": window.progress,
        "napló": window.log,
        "téma": window.theme_button,
    }


# The minimum measurement cache of the layout tests (T8, the maintainer's
# decision B). The program measures its minimum on hidden instances once
# per font and screen; the tests keep many windows open and change the font
# often, and every open window measures again. LayoutTestCase.make_window
# builds a subclass whose measure_minimum answers from a cache that lives
# for one test (unittest makes a new TestCase instance for every test
# method). The key holds every input of the measurement: the font, the
# screen, the style sheet, the installed translation (every tr() text of
# the GUI sources, translated now) and the leading states' inputs. Tests
# that examine the measurement itself set MINIMUM_CACHE = False and use the
# program's class; DynamicMinimumTests checks both, and that the cached and
# the measured values agree.
def _gui_tr_sources():
    found = set()
    for name in gui_code_files():
        found.update(item.text for item in text_literals(read_gui_source(name)) if item.in_tr)
    return tuple(sorted(found))


GUI_TR_SOURCES = _gui_tr_sources()


def minimum_cache_key(window):
    screen = window.screen() or QApplication.primaryScreen()
    screen_key = None if screen is None else (screen.name(), screen.geometry().getRect(), screen.devicePixelRatio())
    translated = hash(tuple(QApplication.translate("BootMediaKit", text) for text in GUI_TR_SOURCES))
    inputs = repr((gui.LEADING_STATES, gui.WORKER_LONGEST_STATUS, gui.MEASURED_DRIVE, gui.MEASURED_LOST_DRIVE,
                   gui.MEASURED_IMAGE_SIZE, gui.MEASURING_HEIGHT, devices.DEVICE_NAME_LIMIT))
    stylesheet = build_stylesheet(window.theme.tokens())
    return (QApplication.font().toString(), screen_key, hash(stylesheet), translated, hash(inputs))


def cached_minimum_window_class(cache):
    """A MainWindow whose minimum measurement answers from ``cache``."""

    def measure_minimum(window):
        key = minimum_cache_key(window)
        if key in cache["entries"]:
            cache["hits"] += 1
            value, report = cache["entries"][key]
            window.minimum_measurements += 1
            window.minimum_probe_report = dict(report, cached=True)
            return value
        value = gui.MainWindow.measure_minimum(window)
        cache["measured"] += 1
        cache["entries"][key] = (value, window.minimum_probe_report)
        return value

    return type("CachedMinimumWindow", (gui.MainWindow,), {"measure_minimum": measure_minimum})


class LayoutTestCase(unittest.TestCase):
    # Whether make_window answers the minimum measurement from a cache that
    # lives for this test (above); False in tests of the measurement itself.
    MINIMUM_CACHE = True

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])
        cls.original_font = cls.qt_app.font()
        require_test_fonts()

    def tearDown(self):
        self.qt_app.setFont(self.original_font)

    def window_class(self):
        """The program's window class, or with MINIMUM_CACHE its subclass that
        answers the minimum measurement from this test's cache."""
        if not self.MINIMUM_CACHE:
            return gui.MainWindow
        if "_window_class" not in self.__dict__:
            self.minimum_cache = {"entries": {}, "hits": 0, "measured": 0}
            self._window_class = cached_minimum_window_class(self.minimum_cache)
        return self._window_class

    def make_window(self, *, font_size=None, font_family=None, work_area=WORK_AREA):
        if font_size is not None or font_family is not None:
            font = self.qt_app.font()
            if font_size is not None:
                font.setPointSizeF(font_size)
            if font_family is not None:
                font.setFamily(font_family)
                # The family must really be used, not silently substituted.
                self.assertEqual(QFontInfo(font).family(), font_family, msg=FONT_HINT)
            self.qt_app.setFont(font)
        patchers = [patch.object(QProcess, "start")]
        if work_area is not None:  # None: the real available_area() (screen patched by the test)
            patchers.append(patch.object(gui.MainWindow, "available_area", lambda _self: work_area))
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        window = self.window_class()()
        # QProcess.start is patched, so lsblk never answers: without this the
        # 5 s lsblk timeout opens a modal warning in long test runs.
        window.refresh_timer.stop()
        window.device_controller.lsblk_timeout_timer.stop()
        window.show()

        def dispose():
            if isValid(window):
                window.close()
                window.refresh_timer.stop()
                window.device_controller.lsblk_timeout_timer.stop()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose)
        return window

    def sizes_for(self, font_size, family):
        """TESTED_SIZES with the minimum of a window with this font."""
        cache = self.__dict__.setdefault("_sizes_for", {})
        if (font_size, family) not in cache:
            cache[(font_size, family)] = tested_sizes(self.make_window(font_size=font_size, font_family=family))
        return cache[(font_size, family)]

    def settle(self, window, width, height):
        window.resize(width, height)
        for _ in range(3):
            QApplication.processEvents()
        window.update_layout_profile()
        QApplication.processEvents()

    def assert_client_size(self, window, width, height):
        """The real client area, not only the requested size, is width x height."""
        self.assertEqual((window.geometry().width(), window.geometry().height()), (width, height))
        central = window.centralWidget()
        self.assertEqual((central.width(), central.height()), (width, height))
        # No scrollbar takes room from the page: the viewport is the whole area.
        frame = window.scroll_area.frameWidth()
        viewport = window.scroll_area.viewport()
        self.assertEqual(
            (viewport.width(), viewport.height()),
            (window.scroll_area.width() - 2 * frame, window.scroll_area.height() - 2 * frame),
        )

    def font_context(self):
        font = self.qt_app.font()
        return f"[{QFontInfo(font).family()} {font.pointSizeF():g} pt] {FONT_HINT}"

    def assert_no_page_scrollbar(self, window):
        context = self.font_context()
        self.assertFalse(window.scroll_area.verticalScrollBar().isVisible(), msg=f"függőleges görgetősáv {context}")
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible(), msg=f"vízszintes görgetősáv {context}")

    def window_rect(self, window, widget):
        top_left = widget.mapTo(window, QPoint(0, 0))
        return QRect(top_left, widget.size())

    def assert_controls_usable(self, window, *, must_be_in_viewport):
        controls = key_controls(window)
        rects = {}
        for name, widget in controls.items():
            self.assertIsNotNone(widget, msg=name)
            self.assertTrue(widget.isVisible(), msg=f"nem látható: {name}")
            self.assertGreater(widget.width(), 10, msg=f"túl keskeny: {name}")
            self.assertGreater(widget.height(), 8, msg=f"túl alacsony: {name}")
            rects[name] = self.window_rect(window, widget)
            if must_be_in_viewport:
                viewport = window.scroll_area.viewport()
                inside = QRect(widget.mapTo(viewport, QPoint(0, 0)), widget.size())
                self.assertTrue(viewport.rect().contains(inside), msg=f"kilóg: {name} {inside} {viewport.rect()}")
        names = list(rects)
        for index, first in enumerate(names):
            for second in names[index + 1:]:
                if controls[first].isAncestorOf(controls[second]) or controls[second].isAncestorOf(controls[first]):
                    continue
                self.assertFalse(
                    rects[first].intersects(rects[second]),
                    msg=f"átfedés: {first} {rects[first]} és {second} {rects[second]}",
                )


class ResponsiveLayoutTests(LayoutTestCase):
    def test_tested_sizes_have_no_main_scrollbar_and_keep_every_control(self):
        for family, font_size in FONT_MATRIX:
            for state in UI_STATES:
                window = self.make_window(font_size=font_size, font_family=family)
                apply_ui_state(window, state)
                for width, height in tested_sizes(window):
                    with self.subTest(font=(family, font_size), state=state, size=(width, height)):
                        self.settle(window, width, height)
                        self.assert_no_page_scrollbar(window)
                        self.assert_client_size(window, width, height)
                        self.assert_controls_usable(window, must_be_in_viewport=True)
                        self.assertEqual(cut_off_texts(window), [], msg=f"levágott felirat {self.font_context()}")

    def test_device_notices_keep_the_layout(self):
        # Every mode state with each target-selection notice: the detail line
        # elides (full text in its tooltip), the status line must not be cut.
        for family, font_size in FONT_MATRIX:
            for state in UI_STATES:
                for notice in DEVICE_NOTICES:
                    window = self.make_window(font_size=font_size, font_family=family)
                    apply_ui_state(window, state)
                    apply_device_notice(window, notice)
                    for width, height in tested_sizes(window):
                        with self.subTest(font=(family, font_size), state=state, notice=notice, size=(width, height)):
                            self.settle(window, width, height)
                            self.assert_no_page_scrollbar(window)
                            self.assert_controls_usable(window, must_be_in_viewport=True)
                            self.assertEqual(cut_off_texts(window), [], msg=f"levágott felirat {self.font_context()}")
                            if notice != "reselected":
                                # The notice wraps (checked by cut_off_texts), it is not elided.
                                self.assertNotIsInstance(window.device_notice, widgets.ElidedLabel)
                                self.assertTrue(window.device_notice.isVisible())
                                self.assertTrue(window.device_notice.wordWrap())
                                self.assertFalse(window.device_detail.isVisible())
                            # The right column is in the window's widget tree, so a theme
                            # change polishes the moved cards too (INVARIANTS C4).
                            self.assertTrue(window.isAncestorOf(window.right_column))

    def test_mode_card_keeps_its_contents_at_the_top_in_wide_windows(self):
        # The mode card shares its row with the progress card; in a tall
        # two-column window the spare height stays under its contents instead
        # of stretching the mode buttons and spreading the texts (smaller
        # proposal, 2026-11-29).
        for family, font_size in FONT_MATRIX:
            for state in UI_STATES:
                with self.subTest(font=(family, font_size), state=state):
                    window = self.make_window(font_size=font_size, font_family=family)
                    apply_ui_state(window, state)
                    self.settle(window, 1366, 708)
                    self.assertEqual(window.layout_profile(), "wide")
                    for button in (window.raw_button, window.windows_button):
                        expected = max(button.minimumHeight(), button.heightForWidth(button.width()))
                        self.assertEqual(button.height(), expected, msg=self.font_context())
                    card = window.mode_card
                    last = window.verify_checkbox.label
                    bottom = last.mapTo(card, last.rect().bottomLeft()).y()
                    self.assertGreater(card.height() - bottom, 40, msg=self.font_context())

    def test_image_card_keeps_its_contents_at_the_top_in_wide_windows(self):
        # The image card shares its row with the taller drive card; its
        # contents stay packed at the top instead of spreading out
        # (smaller proposal, 2026-11-29).
        for family, font_size in FONT_MATRIX:
            for state in UI_STATES:
                with self.subTest(font=(family, font_size), state=state):
                    window = self.make_window(font_size=font_size, font_family=family)
                    apply_ui_state(window, state)
                    self.settle(window, 1366, 708)
                    self.assertEqual(window.layout_profile(), "wide")
                    card = window.image_card
                    title = next(label for label in card.findChildren(QLabel) if label.objectName() == "sectionTitle")
                    spacing = card.layout().spacing()
                    top_margin = card.layout().contentsMargins().top()
                    self.assertLessEqual(title.y(), top_margin + 2, msg=self.font_context())
                    # The title keeps its own height (a spread layout stretched it).
                    self.assertLessEqual(title.height(), title.sizeHint().height() + 2, msg=self.font_context())
                    # Packed: each item follows the previous one at the layout
                    # spacing (a spread layout adds the spare height between them).
                    edit_top = window.iso_edit.mapTo(card, window.iso_edit.rect().topLeft()).y()
                    self.assertLessEqual(edit_top - (title.geometry().bottom() + 1), spacing + 2,
                                         msg=self.font_context())
                    info_top = window.file_info.y()
                    row_bottom = max(window.iso_edit.mapTo(card, window.iso_edit.rect().bottomLeft()).y(),
                                     window.browse_button.mapTo(card, window.browse_button.rect().bottomLeft()).y())
                    self.assertLessEqual(info_top - (row_bottom + 1), spacing + 2, msg=self.font_context())

    def test_first_window_on_tall_screens_is_not_screen_high(self):
        # Since the T3 log header the single-column need passed 900 px with
        # Noto Sans 10 pt and the window opened at the full work area height
        # (2560x1440 on Wayland, maintainer report; docs/history/). Since
        # T7(c) the first window is the fixed two-column start size (or the
        # minimum where that is larger) on every screen, never screen high.
        for family, font_size in FONT_MATRIX:
            for area in ((0, 0, 2560, 1380), (0, 0, 1920, 1020)):
                with self.subTest(font=(family, font_size), area=area):
                    window = self.make_window(font_size=font_size, font_family=family, work_area=area)
                    for _ in range(5):
                        QApplication.processEvents()
                    expected = (max(ui_helpers.START_CLIENT_SIZE[0], window.minimumWidth()),
                                max(ui_helpers.START_CLIENT_SIZE[1], window.minimumHeight()))
                    self.assertEqual(window.size().toTuple(), expected, msg=self.font_context())
                    self.assertLess(window.geometry().height(), area[3] - 100, msg=self.font_context())
                    # One column when the single-column need fits the chosen first
                    # height, else two columns (T7(a): the four-line log made the
                    # single column too tall for Noto Sans 9 and 10 pt); no page
                    # scroll bar in either (H18, maintainer decision 2026-12-06).
                    viewport = window.scroll_area.maximumViewportSize()
                    chosen = window.layout_profile()
                    window.apply_layout_profile("normal")
                    need = window.content_requirement(viewport.width())
                    window.apply_layout_profile(chosen)
                    QApplication.processEvents()
                    fits = need[0] <= viewport.width() and need[1] <= viewport.height()
                    self.assertEqual(chosen, "normal" if fits else "wide",
                                     msg=f"{need} {viewport.toTuple()} {self.font_context()}")
                    self.assert_no_page_scrollbar(window)

    def test_empty_selection_shows_the_placeholder(self):
        window = self.make_window(font_size=9.0)
        self.settle(window, *window_minimum(window))
        self.assertEqual(window.device_combo.currentIndex(), -1)
        self.assertEqual(window.device_combo.placeholderText(), texts.gui_text("gui.device.choose"))
        self.assertFalse(window.start_button.isEnabled())

    def test_a_mode_change_chooses_the_layout_again(self):
        # Windows Legacy and RAW show a longer description than Windows UEFI.
        # Switching through the real controls must choose the layout again:
        # no scrollbar where the two-column layout fits (it did stay single
        # column with a scrollbar before).
        switches = {
            "raw": lambda window: window.raw_button.click(),
            "windows-uefi": lambda window: (window.windows_button.click(), window.boot_mode_combo.setCurrentIndex(0)),
            "windows-legacy": lambda window: (window.windows_button.click(), window.boot_mode_combo.setCurrentIndex(1)),
        }
        exercised = 0
        for family, font_size in FONT_MATRIX:
            window = self.make_window(font_size=font_size, font_family=family)
            apply_ui_state(window, "windows-uefi")  # a Windows ISO and GRUB, so Legacy is selectable
            needs = {}
            for state, switch in switches.items():
                switch(window)
                QApplication.processEvents()
                self.settle(window, 1024, 1000)
                viewport_width = window.scroll_area.maximumViewportSize().width()
                window.apply_layout_profile("normal")
                single = window.content_requirement(viewport_width)[1]
                window.apply_layout_profile("wide")
                double = window.content_requirement(viewport_width)[1]
                window._last_viewport = None
                needs[state] = (single, double)
            for before, after in ((a, b) for a in switches for b in switches if a != b):
                if not needs[before][0] < needs[after][0] or needs[after][1] > needs[before][0]:
                    continue
                with self.subTest(font=(family, font_size), switch=(before, after)):
                    switches[before](window)
                    window._last_viewport = None
                    self.settle(window, 1024, needs[before][0])
                    self.assertEqual(window.layout_profile(), "normal")
                    self.assert_no_page_scrollbar(window)
                    switches[after](window)
                    for _ in range(5):
                        QApplication.processEvents()
                    self.assertEqual(window.layout_profile(), "wide")
                    self.assert_no_page_scrollbar(window)
                    exercised += 1
        self.assertGreater(exercised, 0, msg="egyik váltás sem növelte az egyoszlopos igényt")

    def test_ui_states_are_what_they_claim(self):
        expected = {
            "raw": ("raw", False, ""),
            "raw-grub-missing": ("raw", False, "Legacy nem elérhető: sudo pacman -S grub"),
            "raw-ia32-only": ("raw", False, ""),
            "windows-no-iso": ("windows", False, ""),
            "windows-not-installer": ("windows", False, ""),
            "windows-unverified": ("windows", False, ""),
            "windows-uefi": ("windows", True, ""),
            "windows-legacy": ("windows-bios", True, ""),
            "windows-legacy-grub-missing": ("windows", True, "Legacy nem elérhető: sudo pacman -S grub"),
            "windows-legacy-only": ("windows-bios", True, ""),
        }
        self.assertEqual(set(expected), set(UI_STATES))
        for state in UI_STATES:
            with self.subTest(state=state):
                window = self.make_window(font_size=9.0)
                apply_ui_state(window, state)
                self.settle(window, *window_minimum(window))
                described = describe_state(window)
                self.assertEqual(
                    (described["mode"], described["boot_combo_enabled"], described["grub_hint"]),
                    expected[state],
                )
                self.assertTrue(described["warning"])

    def test_short_windows_use_two_columns_and_tall_ones_one(self):
        window = self.make_window(font_size=9.0)
        self.settle(window, 1024, 600)
        self.assertEqual(window.layout_profile(), "wide")
        self.assertLess(self.window_rect(window, window.device_card).top(),
                        self.window_rect(window, window.mode_card).top())
        self.assertLess(self.window_rect(window, window.image_card).left(),
                        self.window_rect(window, window.device_card).left())
        self.settle(window, 1600, 1000)
        self.assertEqual(window.layout_profile(), "normal")
        tops = [self.window_rect(window, card).top()
                for card in (window.image_card, window.device_card, window.mode_card, window.progress_card)]
        self.assertEqual(tops, sorted(tops))
        self.assertFalse(window.scroll_area.verticalScrollBar().isVisible())

    def test_the_log_scrolls_inside_its_box(self):
        window = self.make_window(font_size=9.0)
        self.settle(window, *window_minimum(window))
        for index in range(200):
            window.append_log(f"naplósor {index}")
        QApplication.processEvents()
        self.assertGreater(window.log.verticalScrollBar().maximum(), 0)
        self.assertFalse(window.scroll_area.verticalScrollBar().isVisible())

    def test_below_the_minimum_the_page_scrolls_and_no_control_is_lost(self):
        window = self.make_window(font_size=9.0)
        window.setMinimumSize(0, 0)
        self.settle(window, 620, 420)
        self.assertTrue(window.scroll_area.verticalScrollBar().isVisible())
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible())
        self.assert_controls_usable(window, must_be_in_viewport=False)
        for name, widget in key_controls(window).items():
            window.scroll_area.ensureWidgetVisible(widget)
            QApplication.processEvents()
            viewport = window.scroll_area.viewport()
            mapped = QRect(widget.mapTo(viewport, QPoint(0, 0)), widget.size())
            self.assertTrue(viewport.rect().intersects(mapped), msg=f"nem görgethető elő: {name}")

    def test_large_font_at_the_minimum_falls_back_to_scrolling_without_overlap(self):
        window = self.make_window(font_size=14.0)
        self.settle(window, *window_minimum(window))
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible())
        self.assert_controls_usable(window, must_be_in_viewport=False)

    def test_minimum_size_is_the_measured_minimum_and_never_exceeds_the_work_area(self):
        # The fixed 880x550 constant is gone (T8): the window's minimum is the
        # one measured with its font, inside the work area.
        window = self.make_window()
        self.assertEqual(window_minimum(window), window.measured_minimum())
        self.assertEqual(window_minimum(window), window.minimum_client_size())
        small = self.make_window(work_area=(0, 0, 800, 480))
        self.assertLessEqual(small.minimumWidth(), 800)
        self.assertLessEqual(small.minimumHeight(), 480)
        small.fit_window_to_screen()
        self.assertLessEqual(small.width(), 800)
        self.assertLessEqual(small.height(), 480)

    def test_window_has_no_fixed_maximum_size(self):
        window = self.make_window()
        self.assertGreaterEqual(window.maximumWidth(), 10_000)
        self.assertGreaterEqual(window.maximumHeight(), 10_000)

    def test_long_names_are_elided_with_the_full_text_in_the_tooltip(self):
        window = self.make_window(font_size=9.0)
        self.settle(window, *window_minimum(window))
        before = window.scroll_area.widget().minimumSizeHint().width()
        long_text = "Win11_25H2_Hungarian_x64_" + "nagyon_hosszu_fajlnev_" * 12 + ".iso • 7,2 GiB"
        window.device_detail.setText(long_text)
        window.about_label.setText(long_text)
        QApplication.processEvents()
        self.assertEqual(window.scroll_area.widget().minimumSizeHint().width(), before)
        self.assertTrue(window.device_detail.is_elided())
        self.assertEqual(window.device_detail.text(), long_text)
        self.assertEqual(window.about_label.toolTip(), long_text)
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible())

    def test_keyboard_order_and_accessible_names_survive_reflow(self):
        window = self.make_window(font_size=9.0)

        def chain():
            order, widget = [], window.iso_edit
            for _ in range(80):
                order.append(widget)
                widget = widget.nextInFocusChain()
                if widget is window.iso_edit:
                    break
            wanted = [window.iso_edit, window.browse_button, window.refresh_button, window.device_combo,
                      window.raw_button, window.windows_button, window.boot_mode_combo,
                      window.verify_checkbox, window.cancel_button, window.start_button]
            return [item for item in order if item in wanted]

        self.settle(window, 1600, 1000)
        tall = chain()
        self.settle(window, 1024, 600)
        short = chain()
        self.assertEqual(tall, short)
        self.assertEqual(tall[0], window.iso_edit)
        self.assertLess(tall.index(window.device_combo), tall.index(window.raw_button))
        self.assertLess(tall.index(window.verify_checkbox), tall.index(window.start_button))
        for widget in (window.iso_edit, window.device_combo, window.log, window.progress,
                       window.theme_button, window.partition_info_button):
            self.assertTrue(widget.accessibleName(), msg=widget.objectName())
        self.assertEqual(window.boot_mode_label.buddy(), window.boot_mode_combo)


def populate_fake_drives(window, count):
    """A quiet refresh that lists ``count`` fake USB drives; with more than
    one, none is chosen automatically."""
    disks = [{"path": f"/dev/sd{letter}", "name": f"/dev/sd{letter}", "type": "disk", "size": 16 * 1024 ** 3,
              "model": "Flash", "vendor": "Vendor", "serial": f"WCL{number}", "wwn": "", "tran": "usb", "rm": True,
              "ro": False, "maj:min": f"8:{16 * number}", "children": []}
             for number, letter in zip(range(1, count + 1), "bcdefg")]
    with patch.object(devices, "read_diskseq", return_value=""), \
            patch.object(devices, "device_by_id", return_value=""):
        window.device_controller._populate_devices(disks, None, True)


def select_fake_drive(window):
    """Select one fake USB drive on the real path of a quiet refresh (no
    device is touched: the identity helpers are patched)."""
    disk = {"path": "/dev/sdb", "name": "/dev/sdb", "type": "disk", "size": 16 * 1024 ** 3, "model": "Flash",
            "vendor": "Vendor", "serial": "WCL1", "wwn": "", "tran": "usb", "rm": True, "ro": False,
            "maj:min": "8:16", "children": []}
    with patch.object(devices, "read_diskseq", return_value="1"), \
            patch.object(devices, "device_by_id", return_value=""):
        window.device_controller._populate_devices([disk], None, True)
    assert window.device_controller.current_device is not None
    assert window.device_detail.isVisibleTo(window) and window.device_hint.isHidden()


def clipped_wrapped_labels(window):
    """Visible word-wrapping labels shorter than their heightForWidth at the
    width they got (the text is cut at the bottom), anywhere in the window."""
    problems = []
    for label in window.findChildren(QLabel):
        if not (label.isVisible() and label.wordWrap() and label.text() and label.width() > 0):
            continue
        need = label.heightForWidth(label.width())
        if label.height() < need:
            name = label.objectName() or type(label).__name__
            problems.append(f"{name}: {label.height()} < {need} at {label.width()} px: {label.text()[:40]!r}")
    return problems


class StartSizeTests(LayoutTestCase):
    """T7(c): the fixed start size is the measured worst case (the most text
    the window can show at once) at the 15 px reference fonts (docs/progress.md,
    "T7(c) – a terv és a gazda döntései"), and the start-up sequence keeps it."""

    FAMILIES = CI_FONT_FAMILIES
    # The states that lead the worst case at every measured width (the
    # measuring tool, 128 states), each with the longest worker status line:
    # (UI state, GRUB i386-pc available).
    LEADERS = (("windows-unverified", True), ("raw-ia32-only", True), ("raw-ia32-only", False),
               ("windows-not-installer", True))
    # The robust need at the start width, measured (the progress table).
    MEASURED = {"Noto Sans": 605, "Adwaita Sans": 561, "DejaVu Sans": 560}
    FRAME = (1270, 668)
    RESERVE = 16
    WIDTH_CAP = 1100

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if "Adwaita Sans" not in QFontDatabase.families():
            raise AssertionError("Hiányzó teszt-betűtípus: Adwaita Sans. Telepítsd (Ubuntu: fonts-adwaita-sans; "
                                 "Arch: adwaita-fonts). " + FONT_HINT)

    def set_px_font(self, family):
        font = self.qt_app.font()
        font.setFamily(family)
        font.setPixelSize(15)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)

    @staticmethod
    def run_events():
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            QApplication.processEvents()

    def leader_window(self, state, grub):
        window = self.make_window(work_area=(0, 0, 2000, 1500))
        # A worker status line needs a selected drive (the list is not
        # replaced while a write runs): its summary line, as in the
        # measuring tool, not the no-drive message (the fix before T8).
        select_fake_drive(window)
        apply_ui_state(window, state)
        window._bios_grub_available = grub
        window.apply_grub_availability()
        window.update_boot_mode_controls()
        metrics = window.status_label.fontMetrics()
        message = max(worker_status_messages(), key=metrics.horizontalAdvance)
        controller = window.operation_controller
        controller.record_operation_start("raw", Path(_ISO_DIR) / "image.img", {"path": "/dev/null"})
        controller.handle_worker_line(json.dumps({"message": message}, ensure_ascii=False))
        window.setMinimumSize(0, 0)
        self.run_events()
        return window

    def robust_need(self, window, width):
        """The two-column need at this window width with the vertical scroll
        bar's width taken off (the robust rule, T4), as the measuring tool
        and update_layout_profile measure it."""
        bar = window.scroll_area.verticalScrollBar().sizeHint().width()
        window.resize(width - bar, 1400)
        self.run_events()
        viewport = window.scroll_area.maximumViewportSize()
        window.apply_layout_profile("normal")
        window.apply_layout_profile("wide")
        minimum_width, need = window.content_requirement(viewport.width())
        window._last_viewport = None
        self.assertLessEqual(minimum_width, viewport.width(), msg=f"nincs két oszlop {self.font_context()}")
        return need + window.height() - viewport.height()

    def test_a_the_start_size_fits_the_frame(self):
        width, height = ui_helpers.START_CLIENT_SIZE
        self.assertLessEqual(width, self.WIDTH_CAP)
        self.assertLessEqual(width, self.FRAME[0])
        self.assertLessEqual(height + self.RESERVE, self.FRAME[1])

    def test_b_the_start_size_is_the_measured_worst_case(self):
        width, height = ui_helpers.START_CLIENT_SIZE
        for family in self.FAMILIES:
            with self.subTest(font=family):
                self.set_px_font(family)
                needs = {}
                for state, grub in self.LEADERS:
                    window = self.leader_window(state, grub)
                    needs[(state, grub)] = self.robust_need(window, width)
                    window.close()
                worst = max(needs.values())
                self.assertEqual(worst, self.MEASURED[family], msg=f"{needs} {self.font_context()}")
                self.assertLessEqual(worst, height, msg=self.font_context())
        # The start height is the reference font's need, not a guess.
        self.assertEqual(height, self.MEASURED["Noto Sans"])

    def test_c_the_worst_case_at_the_start_size_has_two_columns_and_no_scroll_bar(self):
        size = ui_helpers.START_CLIENT_SIZE
        for family in self.FAMILIES:
            self.set_px_font(family)
            for state, grub in self.LEADERS:
                for history in ("directly", "after scrolling"):
                    with self.subTest(font=family, state=state, grub=grub, history=history):
                        window = self.leader_window(state, grub)
                        if history == "after scrolling":
                            window.resize(size[0], 420)
                            self.run_events()
                            bar = window.scroll_area.verticalScrollBar()
                            self.assertGreater(bar.maximum(), 0, msg=self.font_context())
                            bar.setValue(bar.maximum())
                            self.run_events()
                        window.resize(*size)
                        self.run_events()
                        context = f"{state} grub={grub} {history} {self.font_context()}"
                        self.assertEqual(window.size().toTuple(), size, msg=context)
                        self.assertEqual(window.layout_profile(), "wide", msg=context)
                        self.assertEqual(window.scroll_area.verticalScrollBar().maximum(), 0, msg=context)
                        self.assert_no_page_scrollbar(window)
                        self.assertEqual(cut_off_texts(window), [], msg=context)
                        self.assertEqual(overlapping_or_clipped_texts(window), [], msg=context)
                        self.assert_controls_usable(window, must_be_in_viewport=True)
                        window.close()

    def test_d_the_deferred_fit_keeps_the_start_size(self):
        # H14: main() shows the window, then fits it once the frame is known;
        # both use the same start size, so the fit never overrides it.
        start = ui_helpers.START_CLIENT_SIZE
        margin = ui_helpers.WORK_AREA_MARGIN
        for area in ((0, 0, 2560, 1440), (0, 0, 1270, 668), (0, 0, 1366, 668), (0, 0, 1024, 600),
                     (0, 0, 800, 480)):
            with self.subTest(area=area):
                window = self.make_window(font_size=10.0, font_family="Noto Sans", work_area=area)
                shown = window.size().toTuple()
                QTimer.singleShot(0, window.fit_window_to_screen)
                for _ in range(5):
                    QApplication.processEvents()
                minimum = (window.minimumWidth(), window.minimumHeight())
                frame = window.frame_extra()
                wanted = tuple(max(start[i], minimum[i]) for i in (0, 1))
                room = tuple(area[2 + i] - margin - frame[i] for i in (0, 1))
                expected = tuple(max(minimum[i], min(wanted[i], room[i])) for i in (0, 1))
                self.assertEqual(window.size().toTuple(), expected)
                if all(wanted[i] <= room[i] for i in (0, 1)):
                    # Room for it: the fit does not change the first size. On a
                    # smaller area it only takes the real frame off.
                    self.assertEqual(shown, expected)
                self.assertTrue(QRect(*area).contains(window.frameGeometry()), msg=f"{window.frameGeometry()}")
                window.close()


class WrappedLabelHeightTests(LayoutTestCase):
    """Every visible word-wrapping label gets the height its text needs at
    the width it got: at narrow two-column widths, at the start size and at
    880x550. An AlignTop card layout gave its labels only the size hint's
    height, so they were cut in narrow two-column windows (docs/progress.md,
    the fix before T6)."""

    NARROW_BAND = (574, 673)   # measured with 15 px fonts (worst_case_layout, T6 plan)
    FAMILIES = ("DejaVu Sans", "Noto Sans")

    def make_px_window(self, family):
        font = self.qt_app.font()
        font.setFamily(family)
        font.setPixelSize(15)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)
        return self.make_window()

    def narrow_points(self, window):
        """Two narrow two-column widths: the narrowest one and the top of the
        measured band; a state whose two columns start above the band (the
        lost-drive notice) gets its narrowest width and 40 px more."""
        window.setMinimumSize(0, 0)
        window.apply_layout_profile("wide")
        minimum = window.content_requirement(self.NARROW_BAND[1])[0] + 2 * window.scroll_area.frameWidth()
        window._last_viewport = None
        if minimum < self.NARROW_BAND[1]:
            return [max(minimum, self.NARROW_BAND[0]), self.NARROW_BAND[1]]
        return [minimum, minimum + 40]

    def place(self, window, width):
        """The window at this width and at the two-column need: the height the
        program itself would accept for two columns."""
        window.resize(width, 1400)
        for _ in range(3):
            QApplication.processEvents()
        window.apply_layout_profile("wide")
        height = window.content_requirement(window.scroll_area.maximumViewportSize().width())[1]
        window._last_viewport = None
        self.settle(window, width, height)
        return height

    def test_wrapped_labels_are_never_cut(self):
        checked = 0
        for family in self.FAMILIES:
            for state in UI_STATES + tuple(f"raw+{notice}" for notice in ("lost", "lost_no_id")):
                window = self.make_px_window(family)
                start = (window.width(), window.height())
                base, _sep, notice = state.partition("+")
                apply_ui_state(window, base)
                if notice:
                    apply_device_notice(window, notice)
                QApplication.processEvents()
                sizes = [("induló", start), ("minimum", window_minimum(window))]
                for width in self.narrow_points(window):
                    sizes.append((f"keskeny {width}", (width, None)))
                for label, (width, height) in sizes:
                    with self.subTest(font=family, state=state, size=label):
                        checked += 1
                        if height is None:
                            height = self.place(window, width)
                            self.assertEqual(window.layout_profile(), "wide", msg=f"{width}x{height}")
                        else:
                            window.setMinimumSize(0, 0)
                            self.settle(window, width, height)
                        self.assertEqual(clipped_wrapped_labels(window), [],
                                         msg=f"{window.width()}x{window.height()} {window.layout_profile()} "
                                             f"{self.font_context()}")
        self.assertEqual(checked, 2 * 12 * 4)


class DeviceNameLimitTests(LayoutTestCase):
    """A drive name in a wrapping message (the lost-drive notices) is cut at
    devices.DEVICE_NAME_LIMIT characters and ends in "…"; the full name is in
    the log and in the notice's tooltip. An identifier may be shortened where
    its full value is available elsewhere (the maintainer's rule). Without
    the limit a very long model name made the notice need more height than
    the states that set the window's minimum."""

    MODEL = "Very Long Vendor Model Name USB 3.2 Flash Drive"

    def test_names_up_to_the_limit_are_unchanged_and_longer_ones_are_cut_at_the_end(self):
        limit = devices.DEVICE_NAME_LIMIT
        self.assertEqual(limit, 32)
        for name in ("", "Flash, 16.0 GiB", "DataTraveler 3.0, 14.5 GiB", "x" * limit):
            self.assertEqual(devices.shown_device_name(name), name)
        for name in ("x" * (limit + 1), LONG_DEVICE_LABEL, "Vendor " * 40):
            shown = devices.shown_device_name(name)
            self.assertLessEqual(len(shown), limit)
            self.assertTrue(shown.endswith("…"), msg=shown)
            self.assertEqual(shown.count("…"), 1)
            self.assertTrue(name.startswith(shown[:-1]), msg=shown)
            self.assertFalse(shown[:-1].endswith(" "), msg=shown)
        self.assertEqual(devices.shown_device_name("a" * 30 + " bbbb"), "a" * 30 + "…")

    def lose_drive(self, window, model, serial):
        """The real path: a listed drive is chosen, then a refresh no longer lists it."""
        disks = [{"path": "/dev/sdb", "name": "/dev/sdb", "type": "disk", "size": 16 * 1024 ** 3, "model": model,
                  "vendor": "Vendor", "serial": serial, "wwn": "", "tran": "usb", "rm": True, "ro": False,
                  "maj:min": "8:16", "children": []}]
        controller = window.device_controller
        with patch.object(devices, "read_diskseq", return_value=""), \
                patch.object(devices, "device_by_id", return_value=""):
            controller._populate_devices(disks, None, True)
            # Chosen by the user, as in use (no automatic first choice here).
            controller.device_combo.setCurrentIndex(0)
            controller.device_combo.activated.emit(0)
            self.assertIsNotNone(controller.current_device)
            controller._populate_devices([], controller.device_combo.currentData(), True)
        QApplication.processEvents()

    def test_the_lost_notice_cuts_the_name_and_keeps_the_full_text_in_the_tooltip_and_the_log(self):
        for serial, message_id in (("WCL1", "gui.device.lost"), ("", "gui.device.lost_no_id")):
            for model in ("Flash", self.MODEL, "Vendor " * 30 + "Drive"):
                with self.subTest(model=model[:20], serial=serial):
                    window = self.make_window()
                    self.lose_drive(window, model, serial)
                    full = f"{model}, 16.0 GiB"
                    template = texts.gui_text(message_id)
                    self.assertTrue(window.device_notice.isVisible())
                    self.assertEqual(window.device_notice.text(),
                                     template.format(device=devices.shown_device_name(full)))
                    self.assertEqual(window.device_notice.toolTip(), template.format(device=full))
                    self.assertIn(template.format(device=full), window.log.toPlainText())
                    if len(full) > devices.DEVICE_NAME_LIMIT:
                        self.assertNotIn(full, window.device_notice.text())
                    else:
                        self.assertIn(full, window.device_notice.text())

    def test_a_longer_name_needs_no_more_height_than_one_at_the_limit(self):
        # The height of the notice is bounded by the limit: a 200-character
        # name gives the same layout as its first 33 characters (both are cut
        # to the same text).
        long_name = "Very Long Vendor Model Name " * 8
        for family in ("DejaVu Sans", "Noto Sans", "Adwaita Sans"):
            for points in (10.0, None):
                for width, height in ((812, 605), (880, 605), (1024, 600)):
                    with self.subTest(font=family, points=points, size=(width, height)):
                        needs = []
                        for name in (long_name[:devices.DEVICE_NAME_LIMIT + 1], long_name[:200]):
                            font = self.qt_app.font()
                            font.setFamily(family)
                            if points:
                                font.setPointSizeF(points)
                            else:
                                font.setPixelSize(15)
                            self.qt_app.setFont(font)
                            window = self.make_window()
                            window.setMinimumSize(0, 0)
                            window.device_controller._lost_device = {"key": None, "label": name}
                            window.device_controller._device_notice = "lost"
                            window.device_controller.device_changed(-1)
                            window.device_controller.show_device_notice()
                            self.settle(window, width, height)
                            viewport = window.scroll_area.maximumViewportSize()
                            needs.append((window.layout_profile(), window.device_notice.height(),
                                          window.content_requirement(viewport.width())))
                        self.assertEqual(needs[0], needs[1], msg=self.font_context())


class DeviceCardMessageTests(LayoutTestCase):
    """The drive card's messages to the user (hints and notices) are never
    shortened with "\u2026": they wrap and are shown whole at 812 and 880 px and at
    the window's minimum, with 13 and 15 px fonts and Noto Sans 10 pt (the
    maintainer's desktop font). The "none found" hint was elided in the
    middle and could not be read (the maintainer's report from an installed
    development build on KDE Plasma, the fix before T8). Only an identifier
    may be shortened: the selected drive's summary line, whose full text is
    in its tooltip. An empty list always shows the same hint (at start, after
    a refresh the user asked for and after the quiet refresh); "none
    selected" only when the list has drives. Without a drive the partition
    row is hidden (the maintainer's choice V1)."""

    # (family, pixel size, point size)
    FONTS = (("DejaVu Sans", 13, None), ("DejaVu Sans", 15, None), ("Noto Sans", 13, None),
             ("Noto Sans", 15, None), ("Noto Sans", None, 10.0))
    START_HINT = "Csatlakoztass egy USB-meghajtót, majd frissítsd a listát."
    NONE_SELECTED = "Nincs kiválasztott USB-meghajtó."

    def set_font(self, family, pixels, points):
        font = self.qt_app.font()
        font.setFamily(family)
        if pixels:
            font.setPixelSize(pixels)
        else:
            font.setPointSizeF(points)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)

    def messages(self):
        """(name, how the window gets there, the text the card must show)."""
        # The drive name is cut at its limit in the notice (identifier rule).
        name = devices.shown_device_name(LONG_DEVICE_LABEL)
        lost = texts.gui_text("gui.device.lost").format(device=name)
        lost_no_id = texts.gui_text("gui.device.lost_no_id").format(device=name)
        return (
            ("start", lambda window: None, self.START_HINT),
            # A refresh the user asked for found no drive (not quiet).
            ("none found", lambda window: window.device_controller._populate_devices([], None, False),
             self.START_HINT),
            # Then the periodic quiet refresh: the hint stays.
            ("quiet refresh", lambda window: (window.device_controller._populate_devices([], None, False),
                                              window.device_controller._populate_devices([], None, True)),
             self.START_HINT),
            # Two drives on the list, none chosen (no automatic choice).
            ("none selected", lambda window: populate_fake_drives(window, 2), self.NONE_SELECTED),
            ("lost", lambda window: apply_device_notice(window, "lost"), lost),
            ("lost without id", lambda window: apply_device_notice(window, "lost_no_id"), lost_no_id),
        )

    def shown_whole(self, window, text):
        """Problems if no visible label of the drive card shows ``text`` whole."""
        for label in window.device_card.findChildren(QLabel):
            shown = QLabel.text(label).replace("\u200b", "")
            if not label.isVisible() or shown.replace("\u2026", "") == "" or (
                    shown != text and not (isinstance(label, widgets.ElidedLabel) and label.text() == text)):
                continue
            problems = []
            if "\u2026" in shown and "\u2026" not in text:
                problems.append(f"kipontozva: {QLabel.text(label)!r}")
            if label.wordWrap():
                if label.height() < label.heightForWidth(label.width()):
                    problems.append(f"levágva: {label.height()} < {label.heightForWidth(label.width())}")
            elif label.fontMetrics().horizontalAdvance(text) > label.contentsRect().width():
                problems.append(f"nem fér el: {label.fontMetrics().horizontalAdvance(text)} > "
                                f"{label.contentsRect().width()}")
            return problems
        return [f"nincs látható címke ezzel a szöveggel: {text!r}"]

    def test_the_drive_card_messages_are_shown_whole(self):
        checked = 0
        for family, pixels, points in self.FONTS:
            self.set_font(family, pixels, points)
            for name, enter, text in self.messages():
                window = self.make_window()
                minimum = (window.minimumWidth(), window.minimumHeight())
                enter(window)
                QApplication.processEvents()
                for size in ((812, 605), (880, 605), minimum):
                    with self.subTest(font=(family, pixels or f"{points:g} pt"), message=name, size=size):
                        checked += 1
                        if size == minimum:
                            window.setMinimumSize(*minimum)
                        else:
                            window.setMinimumSize(0, 0)
                        self.settle(window, *size)
                        self.assertEqual(window.size().toTuple(), size)
                        self.assertEqual(self.shown_whole(window, text), [],
                                         msg=f"{size} {window.layout_profile()} {self.font_context()}")
                        self.assertEqual(overlapping_or_clipped_texts(window), [], msg=self.font_context())
        self.assertEqual(checked, len(self.FONTS) * 6 * 3)

    def test_the_partition_row_is_shown_only_with_a_drive(self):
        self.set_font("Noto Sans", 15, None)
        window = self.make_window()
        row = (window.partition_info_label, window.partition_info_button)
        for name, enter, shown in (
                ("start", lambda: None, False),
                ("none found", lambda: window.device_controller._populate_devices([], None, False), False),
                ("none selected", lambda: populate_fake_drives(window, 2), False),
                ("drive", lambda: (window.device_combo.setCurrentIndex(0), window.device_combo.activated.emit(0)),
                 True),
                ("drive gone", lambda: window.device_controller._populate_devices([], None, True), False)):
            with self.subTest(step=name):
                enter()
                QApplication.processEvents()
                self.assertEqual([widget.isVisible() for widget in row], [shown, shown])
                self.assertEqual(window.device_hint.isVisible(), not shown)
                self.assertEqual(window.device_detail.isVisible(), shown)

    def test_the_tab_order_of_the_drive_card_is_unchanged(self):
        # Refresh, the list, then the partition information button (as before the fix).
        window = self.make_window()
        select_fake_drive(window)
        window.refresh_button.setEnabled(True)
        QApplication.processEvents()
        order, widget = [], window.iso_edit
        for _ in range(80):
            if widget in (window.refresh_button, window.device_combo, window.partition_info_button):
                order.append(widget)
            widget = widget.nextInFocusChain()
            if widget is window.iso_edit:
                break
        self.assertEqual(order, [window.refresh_button, window.device_combo, window.partition_info_button])

    def test_the_none_found_text_is_gone(self):
        # One hint for an empty list: the old "none found" text is not used anywhere.
        self.assertNotIn("Nem található USB / eltávolítható lemez", gui_code_text())

    def test_only_the_drive_summary_may_be_shortened(self):
        # With a drive selected the summary line is an identifier: shortened
        # in the middle, the full text in its tooltip; the hint is hidden.
        self.set_font("Noto Sans", 15, None)
        window = self.make_window()
        disk = {"path": "/dev/sdx", "name": "/dev/sdx", "type": "disk", "size": 16 * 1024 ** 3,
                "model": "Very Long Vendor Model Name USB 3.2 Flash Drive", "vendor": "Vendor",
                "serial": "0123456789ABCDEF0123", "wwn": "", "tran": "usb", "rm": True, "ro": False,
                "maj:min": "8:16", "children": []}
        with patch.object(devices, "read_diskseq", return_value="1"), \
                patch.object(devices, "device_by_id", return_value=""):
            window.device_controller._populate_devices([disk], None, True)
        window.setMinimumSize(0, 0)
        self.settle(window, 812, 605)
        detail = window.device_detail
        self.assertTrue(detail.isVisible())
        self.assertTrue(detail.text().startswith("Kapacitás: "))
        self.assertTrue(detail.is_elided())
        self.assertIn(detail.text(), detail.toolTip())
        for label in window.device_card.findChildren(QLabel):
            if label.isVisible() and label is not detail:
                self.assertNotIn("\u2026", QLabel.text(label), msg=label.objectName())
        for text in (self.START_HINT, self.NONE_SELECTED):
            self.assertIn("nincs látható címke", self.shown_whole(window, text)[0])


# --------------------------------------------------------------------------- drive detail line (T14)
# A drive with a long serial number and a long model name (synthetic values;
# the maintainer's drive had a serial number of more than 20 characters).
LONG_SERIAL = "AA00BB11CC22DD33EE44FF55"
LONG_MODEL_NAME = "Very Long Vendor Model Name USB 3.2 Flash Drive"


class DriveDetailLineTests(LayoutTestCase):
    """The drive card's detail line (the Debian row of T14, the maintainer's
    decision B, 2026-12-09): "Kapacitás: <size> • Azonosító: <value>" on one
    line. The captions and the separator are always whole; only the
    identifier value may be shortened, by a fixed rule: "…" and its last six
    characters. The full line, the model included, is in the tooltip."""

    FONTS = (("DejaVu Sans", None, 10), ("DejaVu Sans", 13, None), ("DejaVu Sans", 15, None),
             ("Noto Sans", None, 10), ("Noto Sans", 13, None), ("Noto Sans", 15, None),
             ("Adwaita Sans", None, 10), ("Adwaita Sans", 13, None), ("Adwaita Sans", 15, None))

    def select_drive(self, window, serial=LONG_SERIAL, model=LONG_MODEL_NAME):
        disk = {"path": "/dev/sdx", "name": "/dev/sdx", "type": "disk", "size": 4_000_000_000, "model": model,
                "vendor": "Vendor", "serial": serial, "wwn": "", "tran": "usb", "rm": True, "ro": False,
                "maj:min": "8:16", "children": []}
        with patch.object(devices, "read_diskseq", return_value="1"), \
                patch.object(devices, "device_by_id", return_value=""):
            window.device_controller._populate_devices([disk], None, True)
        QApplication.processEvents()

    def check_line(self, window, size, serial, model):
        detail = window.device_detail
        capacity = devices.human_size(4_000_000_000)
        whole = f"Kapacitás: {capacity} • Azonosító: {serial}"
        short = f"Kapacitás: {capacity} • Azonosító: …{serial[-6:]}"
        shown = QLabel.text(detail)
        context = f"{size} {self.font_context()} shown {shown!r}"
        self.assertTrue(detail.isVisible(), msg=context)
        self.assertIn(shown, (whole, short), msg=context)
        # One line, and the shown text fits the width it got (nothing clipped).
        self.assertFalse(detail.wordWrap())
        self.assertNotIn("\n", shown)
        self.assertLessEqual(detail.fontMetrics().horizontalAdvance(shown), detail.contentsRect().width(),
                             msg=context)
        # The whole value whenever it fits.
        if detail.fontMetrics().horizontalAdvance(whole) <= detail.contentsRect().width():
            self.assertEqual(shown, whole, msg=context)
        self.assertNotIn("Eszköz", shown)
        self.assertEqual(detail.toolTip(), f"{whole} • Eszköz: {model}\nEszközútvonal: /dev/sdx")

    def set_font(self, family, pixels, points):
        font = self.qt_app.font()
        font.setFamily(family)
        if pixels:
            font.setPixelSize(pixels)
        else:
            font.setPointSizeF(points)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)

    def font_context(self):
        font = self.qt_app.font()
        return f"{font.family()} {font.pixelSize()}px/{font.pointSizeF()}pt"

    def test_the_captions_stay_whole_on_one_line(self):
        checked = 0
        for family, pixels, points in self.FONTS:
            self.set_font(family, pixels, points)
            window = self.make_window()
            self.select_drive(window)
            minimum = window_minimum(window)
            height = max(605, minimum[1])
            for size in (minimum, (812, height), (880, height)):
                with self.subTest(font=self.font_context(), size=size):
                    self.settle(window, *size)
                    self.check_line(window, size, LONG_SERIAL, LONG_MODEL_NAME)
                    checked += 1
        self.assertEqual(checked, len(self.FONTS) * 3)

    def test_the_reported_case_keeps_the_identifier_caption(self):
        # The maintainer's report (Debian 13 XFCE, 2026-12-09): DejaVu Sans
        # 10 pt, a short model and a long serial; at 812 px the middle "…"
        # cut the caption ("Azonosít…").
        self.set_font("DejaVu Sans", None, 10)
        window = self.make_window()
        self.select_drive(window, model="USB Disk")
        self.settle(window, 812, 605)
        shown = QLabel.text(window.device_detail)
        self.assertIn(" • Azonosító: ", shown)
        self.check_line(window, (812, 605), LONG_SERIAL, "USB Disk")

    def test_a_wide_window_shows_the_whole_value(self):
        self.set_font("Noto Sans", 15, None)
        window = self.make_window()
        self.select_drive(window)
        self.settle(window, 1100, 605)
        self.assertFalse(window.device_detail.is_elided())
        self.check_line(window, (1100, 605), LONG_SERIAL, LONG_MODEL_NAME)

    def test_the_shortening_rule_of_the_label(self):
        root = QWidget()
        self.addCleanup(root.deleteLater)
        label = widgets.ElidedLabel("", root)
        label.setGeometry(0, 0, 400, 30)
        root.show()
        prefix = "Kapacitás: 3.7 GiB • Azonosító: "
        metrics = label.fontMetrics()
        label.set_identifier_text(prefix, LONG_SERIAL)
        for width, wanted in ((metrics.horizontalAdvance(prefix + LONG_SERIAL) + 4, prefix + LONG_SERIAL),
                              (metrics.horizontalAdvance(prefix + "…" + LONG_SERIAL[-6:]) + 4,
                               prefix + "…" + LONG_SERIAL[-6:])):
            with self.subTest(width=width):
                label.resize(width, 30)
                QApplication.processEvents()
                self.assertEqual(QLabel.text(label), wanted)
                self.assertEqual(label.text(), prefix + LONG_SERIAL)
        # Narrower than the short form: still the same fixed short form,
        # never a cut caption.
        label.resize(20, 30)
        QApplication.processEvents()
        self.assertEqual(QLabel.text(label), prefix + "…" + LONG_SERIAL[-6:])
        # A value of at most seven characters is never shortened (the short
        # form would not be shorter).
        label.set_identifier_text(prefix, "1234567")
        self.assertEqual(QLabel.text(label), prefix + "1234567")
        # A plain text afterwards is elided as before.
        label.setText("x" * 200)
        self.assertTrue(label.is_elided())


# --------------------------------------------------------------------------- status line (T6)
LONG_NUMBER ="137,438,953,472"  # a 128 GiB drive, in the worker's {:,} format


def worker_status_messages():
    """Every message the worker can put on the status line, its arguments
    filled with long values (the error field goes to the log, H17)."""
    sys.path.insert(0, str(ROOT / "tests"))
    from test_messages import emit_calls

    long_mountpoint = "/run/media/user/BOOTMEDIAKIT_USB_DRIVE_32CHARS"
    filled = set()
    for _line, _msg_id, template, _names in emit_calls():
        # Byte counts or the mount point being unmounted.
        value = LONG_NUMBER if "bájt" in template else long_mountpoint
        filled.add(template.replace("{}", value))
    return sorted(filled)


class LogMinimumTests(LayoutTestCase):
    """T7(a), E2: the process log's minimum is four lines of the current font
    (in every layout profile), it follows a font change while running, and
    the log, not the cards, takes the spare height."""

    FAMILIES = ("DejaVu Sans", "Noto Sans")
    PIXEL_SIZES = (13, 15)

    def set_px_font(self, family, pixels):
        font = self.qt_app.font()
        font.setFamily(family)
        font.setPixelSize(pixels)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)

    @staticmethod
    def run_events():
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            QApplication.processEvents()

    def fill(self, log, lines):
        log.clear()
        for number in range(1, lines + 1):
            log.appendPlainText(f"{number}. sor: Írás és ellenőrzés")
        log.moveCursor(QTextCursor.MoveOperation.Start)
        self.run_events()

    def lines_shown_whole(self, log):
        """The number of blocks whose whole line box is inside the viewport."""
        offset = log.contentOffset()
        whole, block = 0, log.firstVisibleBlock()
        while block.isValid():
            box = log.blockBoundingGeometry(block).translated(offset)
            if box.top() >= 0 and box.bottom() <= log.viewport().height():
                whole += 1
            block = block.next()
        return whole

    def assert_four_lines_at(self, log, height, context):
        log.setFixedHeight(height)
        self.run_events()
        self.assertEqual(log.height(), height, msg=context)
        self.fill(log, 4)
        self.assertEqual(log.verticalScrollBar().maximum(), 0, msg=f"4 sor görget {context}")
        self.assertFalse(log.verticalScrollBar().isVisible(), msg=f"4 sornál görgetősáv {context}")
        self.assertEqual(self.lines_shown_whole(log), 4, msg=context)
        self.fill(log, 5)
        self.assertGreater(log.verticalScrollBar().maximum(), 0, msg=f"5 sor nem görget {context}")
        self.assertTrue(log.verticalScrollBar().isVisible(), msg=f"5 sornál nincs görgetősáv {context}")

    def test_a_the_minimum_is_exactly_four_lines_of_the_current_font(self):
        for family in self.FAMILIES:
            for pixels in self.PIXEL_SIZES:
                with self.subTest(font=(family, pixels)):
                    self.set_px_font(family, pixels)
                    window = self.make_window()
                    self.run_events()
                    minima = set()
                    for profile in ui_helpers.LAYOUT_PROFILES:
                        window.apply_layout_profile(profile, force=True)
                        self.run_events()
                        minima.add(window.log.minimumHeight())
                    # The same four lines in every density.
                    self.assertEqual(len(minima), 1, msg=f"{minima} {self.font_context()}")
                    minimum = minima.pop()
                    context = f"{family} {pixels} px, minimum {minimum} {self.font_context()}"
                    self.assertGreater(minimum, 4 * QFontMetrics(window.log.font()).lineSpacing(), msg=context)
                    self.assert_four_lines_at(window.log, minimum, context)
                    # Exactly four: one pixel less no longer shows four lines without scrolling.
                    window.log.setFixedHeight(minimum - 1)
                    self.fill(window.log, 4)
                    self.assertGreater(window.log.verticalScrollBar().maximum(), 0, msg=context)

    def test_b_a_font_change_while_running_updates_the_minimum(self):
        expected = {}
        for pixels in self.PIXEL_SIZES:
            self.set_px_font("Noto Sans", pixels)
            expected[pixels] = self.make_window().log.minimumHeight()
        self.assertLess(expected[13], expected[15])
        self.set_px_font("Noto Sans", 13)
        window = self.make_window()
        self.run_events()
        self.assertEqual(window.log.minimumHeight(), expected[13])
        # The system font changes while the program runs (QApplication.setFont,
        # as the platform theme does: fontChanged, FontChange events).
        self.set_px_font("Noto Sans", 15)
        self.run_events()
        self.assertEqual(window.log.minimumHeight(), expected[15], msg=self.font_context())
        self.assert_four_lines_at(window.log, window.log.minimumHeight(), self.font_context())
        window.log.setMinimumHeight(0)
        window.log.setMaximumHeight(16777215)
        self.set_px_font("Noto Sans", 13)
        self.run_events()
        self.assertEqual(window.log.minimumHeight(), expected[13], msg=self.font_context())
        # The log's own font changes too.
        own = QFont(window.log.font())
        own.setPixelSize(15)
        window.log.setFont(own)
        self.run_events()
        self.assertEqual(window.log.minimumHeight(), expected[15])

    @staticmethod
    def card_contents(card):
        """The geometry of every visible widget inside a card, in card coordinates."""
        return sorted((child.objectName() or type(child).__name__, child.mapTo(card, QPoint(0, 0)).toTuple(),
                       child.size().toTuple()) for child in card.findChildren(QWidget) if child.isVisible())

    def test_c_the_log_takes_the_spare_height_not_the_cards(self):
        # Two columns share grid row 1 (the mode card next to the progress
        # card), so the mode card's frame follows the row; its contents stay
        # (the stretch below them, the fix before T6). In one column every
        # card but the progress card keeps its height.
        for family in self.FAMILIES:
            for size, profile in (((1100, 640), "wide"), ((700, 1000), "normal")):
                with self.subTest(font=family, size=size):
                    self.set_px_font(family, 15)
                    window = self.make_window()
                    window.resize(*size)
                    self.run_events()
                    window.update_layout_profile()
                    self.run_events()
                    self.assertEqual(window._layout_profile, profile, msg=self.font_context())
                    fixed = (window.image_card, window.device_card) + ((window.mode_card,) if profile == "normal" else ())
                    contents = (window.image_card, window.device_card, window.mode_card)

                    def snapshot():
                        return ([card.height() for card in fixed], [self.card_contents(card) for card in contents],
                                window.log.height())

                    before = snapshot()
                    window.resize(size[0], size[1] + 120)
                    self.run_events()
                    window.update_layout_profile()
                    self.run_events()
                    self.assertEqual(window._layout_profile, profile)
                    after = snapshot()
                    self.assertEqual(after[0], before[0], msg=f"a kártyák nőttek {self.font_context()}")
                    self.assertEqual(after[1], before[1], msg=f"a kártyák tartalma változott {self.font_context()}")
                    self.assertEqual(after[2] - before[2], 120, msg=f"{before[2]} {after[2]} {self.font_context()}")


class StatusLineTests(LayoutTestCase):
    """The status line wraps, is never cut and never widens its column (T6, D-7).

    Every text is set through its real path (the operation controller's
    handlers, the device controller), and the window chooses its layout by
    itself: only the pending events run, update_layout_profile is not called
    by the test (docs/LESSONS.md: a test that settles by hand hides the bug).
    """

    def setUp(self):
        self.relayouts = 0
        original = gui.MainWindow.request_relayout

        def counting(window_self):
            self.relayouts += 1
            original(window_self)

        for patcher in (
            patch.object(gui.MainWindow, "request_relayout", counting),
            patch.object(QMessageBox, "critical", staticmethod(lambda *a, **k: None)),
            patch.object(QMessageBox, "information", staticmethod(lambda *a, **k: None)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    @staticmethod
    def run_events(window):
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            QApplication.processEvents()

    def operation(self, window):
        controller = window.operation_controller
        controller.record_operation_start("raw", Path(_ISO_DIR) / "image.img", {"path": "/dev/null"})
        return controller

    def status_paths(self):
        """(name, expected text, setter) for every status text of the GUI and the worker."""
        paths = []
        for code in (texts.PKEXEC_DISMISSED, texts.PKEXEC_NOT_AUTHORIZED, 1):
            paths.append((f"pkexec {code}", texts.describe_privilege_failure(code)[0],
                          lambda w, c=code: self.operation(w).operation_finished(c, QProcess.ExitStatus.NormalExit)))
        paths.append(("FailedToStart", "A háttérfolyamat nem indult el; a célmeghajtóhoz nem nyúltunk.",
                      lambda w: self.operation(w).process_error(QProcess.ProcessError.FailedToStart)))

        def not_finished(window):
            controller = self.operation(window)
            controller.handle_worker_line(json.dumps({"worker_started": True}))
            controller.operation_finished(1, QProcess.ExitStatus.NormalExit)

        paths.append(("worker exit 1", "A művelet nem fejeződött be.", not_finished))
        paths.append(("lost drive", texts.gui_text("gui.device.lost_status"), lambda w: apply_device_notice(w, "lost")))
        paths.append(("source on target", texts.gui_text("gui.source.on_target"), self.source_on_target))
        for message in worker_status_messages():
            paths.append((message, message, lambda w, m=message: self.operation(w).handle_worker_line(
                json.dumps({"message": m}, ensure_ascii=False))))
        return paths

    def source_on_target(self, window):
        """The collision text (T11) through the window's own evaluation and
        the real detection: the drive's partition has the image file's own
        device number (tests/test_source_target.py)."""
        image = Path(_ISO_DIR) / "on_target.iso"
        image.write_bytes(b"\0" * 4096)
        info = os.stat(image)
        window.device_controller.current_device = {
            "path": "/dev/sdx", "maj_min": "8:16",
            "partitions": [{"maj:min": f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}"}],
        }
        window.iso_edit.setText(str(image))
        window.update_start_enabled()
        self.assertEqual(devices.source_on_target(str(image), window.device_controller.current_device, []),
                         devices.SOURCE_ON_TARGET)

    def longest_path(self, window):
        """The path whose text is the widest with the window's font: each path
        runs on one probe window (only the text it leaves is read)."""
        metrics = window.status_label.fontMetrics()
        probe = self.make_window()
        widest = None
        for name, _expected, setter in self.status_paths():
            setter(probe)
            width = metrics.horizontalAdvance(probe.status_label.text())
            if widest is None or width > widest[0]:
                widest = (width, name, setter)
        return widest[1], widest[2]

    def columns(self, window):
        return (window.layout_profile(), window.image_card.width(), window.progress_card.width(),
                window.device_card.width(), window.mode_card.width())

    def assert_status_whole(self, window, text):
        """(c): the whole text, no elision, not cut, nothing overlaps."""
        label = window.status_label
        shown = QLabel.text(label)
        self.assertEqual(shown.replace("\u200b", ""), text)
        self.assertNotIn("…", shown.replace("\u200b", "").replace(text, ""))
        self.assertEqual(cut_off_texts(window), [], msg=f"levágott felirat {self.font_context()}")
        self.assert_controls_usable(window, must_be_in_viewport=False)
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible())
        self.assertTrue(label.wordWrap())
        self.assertGreaterEqual(label.height(), label.heightForWidth(label.width()),
                                msg=f"levágott állapotsor {label.width()}x{label.height()} {self.font_context()}")

    def test_a_the_longest_status_keeps_the_column_widths_of_an_empty_one(self):
        for family, font_size in FONT_MATRIX:
            for width, height in self.sizes_for(font_size, family):
                with self.subTest(font=(family, font_size), size=(width, height)):
                    window = self.make_window(font_size=font_size, font_family=family)
                    window.status_label.setText("")
                    self.settle(window, width, height)
                    empty = self.columns(window)
                    name, setter = self.longest_path(window)
                    setter(window)
                    self.run_events(window)
                    self.assertEqual(self.columns(window), empty, msg=f"{name} {self.font_context()}")

    def test_b_c_every_status_text_on_its_real_path_is_shown_whole(self):
        for family, font_size in FONT_MATRIX:
            for name, expected, setter in self.status_paths():
                with self.subTest(font=(family, font_size), status=name):
                    window = self.make_window(font_size=font_size, font_family=family)
                    self.settle(window, *window_minimum(window))
                    setter(window)
                    self.run_events(window)
                    self.assert_status_whole(window, expected)

    def test_d_long_short_long_requests_a_bounded_number_of_relayouts(self):
        for family, font_size in FONT_MATRIX:
            with self.subTest(font=(family, font_size)):
                window = self.make_window(font_size=font_size, font_family=family)
                self.settle(window, *window_minimum(window))
                _name, long_setter = self.longest_path(window)
                self.relayouts = 0
                for setter in (long_setter, lambda w: w.status_label.setText("Készen áll."), long_setter):
                    setter(window)
                    self.run_events(window)
                # At most one request per text change and one per resulting
                # width change: a loop would keep requesting.
                self.assertLessEqual(self.relayouts, 6)
                self.assertFalse(window._layout_timer.isActive())
                pending = []
                watcher = _LayoutRequestWatcher(pending)
                window.scroll_area.widget().installEventFilter(watcher)
                QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
                window.scroll_area.widget().removeEventFilter(watcher)
                self.assertEqual(pending, [], msg="függő LayoutRequest a hurok után")

    def test_e_the_result_does_not_depend_on_the_history(self):
        for family, font_size in FONT_MATRIX:
            for width, height in self.sizes_for(font_size, family):
                with self.subTest(font=(family, font_size), size=(width, height)):
                    direct = self.make_window(font_size=font_size, font_family=family)
                    name, setter = self.longest_path(direct)
                    self.settle(direct, width, height)
                    setter(direct)
                    self.run_events(direct)
                    results = {"közvetlen": self.columns(direct) + (direct.status_label.height(),)}
                    for label, other, before in (("rövid, más méret", (1366, 700), "Készen áll."),
                                                 ("üres, kisebb", MINIMUM, ""),
                                                 ("hosszú, más méret", (1280, 720), None)):
                        window = self.make_window(font_size=font_size, font_family=family)
                        self.settle(window, *resolve_size(window, other))
                        if before is None:
                            setter(window)
                        else:
                            window.status_label.setText(before)
                        self.run_events(window)
                        window.resize(width, height)
                        self.run_events(window)
                        if before is not None:
                            setter(window)
                            self.run_events(window)
                        results[label] = self.columns(window) + (window.status_label.height(),)
                    self.assertEqual(len(set(results.values())), 1, msg=f"{name}: {results} {self.font_context()}")

    def test_f_progress_messages_of_the_same_height_request_no_relayout(self):
        # The worker sends a progress message per percentage point: one of the
        # same wrapped height must not choose the layout again; a request is
        # only allowed where the height did change.
        total = 15_000_000_000
        for family, font_size in FONT_MATRIX:
            for start in (0, 10_000_000_000):
                with self.subTest(font=(family, font_size), start=start):
                    window = self.make_window(font_size=font_size, font_family=family)
                    self.settle(window, *window_minimum(window))
                    controller = self.operation(window)

                    def send(offset, percent):
                        controller.handle_worker_line(json.dumps(
                            {"message": f"Lemezkép kiírása… {offset:,} / {total:,} bájt", "percent": percent},
                            ensure_ascii=False))
                        self.run_events(window)
                        return window.status_label.heightForWidth(window.status_label.width())

                    height = send(start, 3)
                    self.relayouts = 0
                    changes = 0
                    for step in range(1, 40):
                        new_height = send(start + (total - start) * step // 40, 3 + step * 2)
                        changes += new_height != height
                        height = new_height
                    self.assertEqual(self.relayouts, changes)
                    if start:
                        # Same number of digits throughout: no height change at all.
                        self.assertEqual(changes, 0)


    def test_e_lost_drive_notices_do_not_depend_on_the_history(self):
        # The lost-drive layout (the right column spans two grid rows, its
        # height comes from SpanningColumn at the real width): the same final
        # size gives the same layout, whatever sizes and order came before.
        orders = {
            "közvetlen": (),
            "nagyobbról": ((1366, 700),),
            "kisebbről": (MINIMUM,),
            "két lépésben": ((1366, 700), MINIMUM),
            "fordított sorrendben": (MINIMUM, (1280, 720)),
        }
        for family, font_size in FONT_MATRIX:
            for notice in ("lost", "lost_no_id"):
                for width, height in self.sizes_for(font_size, family):
                    with self.subTest(font=(family, font_size), notice=notice, size=(width, height)):
                        results = {}
                        for name, before in orders.items():
                            for notice_first in (False, True):
                                window = self.make_window(font_size=font_size, font_family=family)
                                if notice_first:
                                    apply_device_notice(window, notice)
                                for size in before:
                                    window.resize(*resolve_size(window, size))
                                    self.run_events(window)
                                if not notice_first:
                                    apply_device_notice(window, notice)
                                window.resize(width, height)
                                self.run_events(window)
                                results[(name, notice_first)] = self.columns(window) + (
                                    window.right_column.width(), window.status_label.height(),
                                    window.device_notice.height(), window.scroll_area.verticalScrollBar().isVisible())
                        self.assertEqual(len(set(results.values())), 1, msg=f"{results} {self.font_context()}")

    def test_g_break_points_only_in_path_like_words(self):
        unmount = next(m for m in worker_status_messages() if m.startswith("Meghajtó leválasztása: /"))
        for family, font_size in FONT_MATRIX:
            with self.subTest(font=(family, font_size)):
                window = self.make_window(font_size=font_size, font_family=family)
                self.settle(window, *window_minimum(window))
                controller = self.operation(window)
                label = window.status_label
                # The longest real filling of worker.disk.unmounting: not cut,
                # and the text and the accessible name are the text as given.
                controller.handle_worker_line(json.dumps({"message": unmount}, ensure_ascii=False))
                self.run_events(window)
                self.assert_status_whole(window, unmount)
                self.assertEqual(label.text(), unmount)
                self.assertEqual(label.accessibleName(), unmount)
                self.assertNotIn("\u200b", label.text() + label.accessibleName())
                self.assertIn("\u200b", QLabel.text(label))  # the break points are only drawn
                # Texts without a path-like word are shown exactly as given,
                # " / " between numbers and "BMK_EFI" included.
                for message in worker_status_messages() + ["Lemezkép kiírása… 1,024 / 2,048 bájt"]:
                    if any("/" in word and len(word) > 1 for word in message.split()):
                        continue
                    controller.handle_worker_line(json.dumps({"message": message}, ensure_ascii=False))
                    self.assertEqual(QLabel.text(label), message)
                    self.assertEqual(label.accessibleName(), message)


    def test_h_the_collision_text_is_never_taller_than_the_widest_worker_message(self):
        """K-A3 (b) for T11: the collision state differs from the worst case of
        its mode only in the status text, so at no status line width may its
        text wrap to more lines than the widest worker message (the one
        worst_case_layout measures). The text has no slack for a longer
        wording (docs/progress.md, T11)."""
        fonts = [(family, size, False) for family, size in FONT_MATRIX]
        fonts += [(family, 15, True) for family in ("DejaVu Sans", "Noto Sans")]
        collision = texts.gui_text("gui.source.on_target")
        for family, size, pixels in fonts:
            with self.subTest(font=(family, size, "px" if pixels else "pt")):
                if pixels:
                    font = self.qt_app.font()
                    font.setFamily(family)
                    font.setPixelSize(size)
                    self.qt_app.setFont(font)
                    window = self.make_window()
                else:
                    window = self.make_window(font_size=size, font_family=family)
                label = window.status_label
                metrics = label.fontMetrics()
                widest = max(worker_status_messages(), key=metrics.horizontalAdvance)
                for width in range(100, 1101, 2):
                    label.setText(widest)
                    worst = label.heightForWidth(width)
                    label.setText(collision)
                    self.assertLessEqual(label.heightForWidth(width), worst, msg=f"width {width}")


class _LayoutRequestWatcher(QWidget):
    def __init__(self, seen):
        super().__init__()
        self._seen = seen

    def eventFilter(self, watched, event):  # noqa: N802 - Qt naming
        if event.type() == QEvent.Type.LayoutRequest:
            self._seen.append(watched)
        return False


class FontAndDpiTests(unittest.TestCase):
    def test_no_fixed_application_font(self):
        source = gui_code_text()  # app.py and the bmk_gui package (T2)
        self.assertNotIn("Noto Sans", source)
        self.assertNotRegex(source, r"app\.setFont\(")
        self.assertNotIn("QFont(", source)

    def test_sizes_are_not_multiplied_by_the_device_pixel_ratio(self):
        source = gui_code_text() + (ROOT / "ui_helpers.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"devicePixelRatio\w*\(\)\s*\*|\*\s*[\w.]*devicePixelRatio")
        for name in ("logicalDotsPerInch", "physicalDotsPerInch", "QT_SCALE_FACTOR", "QT_SCREEN_SCALE_FACTORS"):
            self.assertNotIn(name, source)

    def test_simulated_125_percent_scale_keeps_the_logical_layout(self):
        """QT_SCALE_FACTOR=1.25: the same logical size still needs no scrollbar."""
        script = textwrap.dedent(f"""
            import os, sys, tempfile
            sys.path.insert(0, {str(ROOT)!r})
            os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
            from unittest.mock import patch
            from PySide6.QtCore import QProcess
            from PySide6.QtWidgets import QApplication
            app = QApplication([])
            font = app.font(); font.setPointSizeF(9.0); app.setFont(font)
            import app as gui
            with patch.object(QProcess, "start"), patch.object(
                gui.MainWindow, "available_area", lambda self: (0, 0, 1024, 596)
            ):
                window = gui.MainWindow()
                window.show()
                window.resize(1024, 560)
                for _ in range(3):
                    app.processEvents()
                window.update_layout_profile()
                app.processEvents()
                print(window.devicePixelRatioF(), window.width(), window.height(),
                      window.scroll_area.verticalScrollBar().isVisible(),
                      window.scroll_area.horizontalScrollBar().isVisible(), flush=True)
            # Measurement done; skip interpreter-exit Qt cleanup.
            os._exit(0)
        """)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1.25")
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env,
                                timeout=60, cwd=ROOT)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        ratio, width, height, vertical, horizontal = result.stdout.split()[-5:]
        self.assertAlmostEqual(float(ratio), 1.25, places=2)
        self.assertEqual((int(width), int(height)), (1024, 560))
        self.assertEqual((vertical, horizontal), ("False", "False"))


# The measuring tool's states (worst_case_layout, workspace; T3 list, T11
# collision, the no-drive state of the fix before T8 and the lost-drive
# state with a name at the limit): (mode, image) by name, entered below on
# the program's own paths, as the tool enters them.
TOOL_MODES = {
    "raw_start": ("raw", "none"), "raw_iso": ("raw", "linux"), "raw_ia32": ("raw", "ia32"),
    "win_noiso": ("windows", "none"), "win_uefi": ("windows", "win"), "win_unknown": ("windows", "win_unknown"),
    "win_bios": ("bios", "win"), "win7": ("windows", "win7"), "win_x86": ("windows", "x86"),
    "win_nox64": ("windows", "nox64"), "win_notwin": ("windows", "notwin"),
}


def tool_states():
    names = []
    for mode, (_kind, image) in TOOL_MODES.items():
        for grub in ("grub", "nogrub"):
            names += [f"{mode}+{grub}+none+{status}" for status in ("short", "gui_longest", "worker_longest")]
            if image != "none":
                names.append(f"{mode}+{grub}+none+conflict")
            names += [f"{mode}+{grub}+{notice}+own" for notice in ("lost", "lost_no_id", "lost_limit")]
            names.append(f"{mode}+{grub}+nodrive+short")
    return names


class DynamicMinimumTests(LayoutTestCase):
    """T8: the window's minimum is the worst case with the current font,
    measured at run time on hidden instances of the window (M3, D3; the T7(c)
    plan, docs/progress.md), only when the font or the screen changes."""

    # The measurement itself is examined: no cache (the layout tests' cache,
    # above LayoutTestCase).
    MINIMUM_CACHE = False

    # The minimum by the M3 rule, measured (docs/progress.md, T8): the start
    # width, the worst case's robust need there.
    EXPECTED = {("Noto Sans", 15): (812, 605), ("Adwaita Sans", 15): (812, 561),
                ("DejaVu Sans", 15): (812, 560), ("Noto Sans", 13): (812, 539),
                ("DejaVu Sans", 13): (812, 515)}
    GUARD_FONTS = tuple(EXPECTED)
    # Widths of the guard besides the minimum's: below it the lost-drive
    # state with a name at the limit leads on DejaVu Sans (measured at 660
    # and 760 px), which made it the fifth leading state.
    GUARD_WIDTHS = (660, 760, 1024)

    def set_px_font(self, family, pixels):
        font = self.qt_app.font()
        font.setFamily(family)
        font.setPixelSize(pixels)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)

    @staticmethod
    def run_events():
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            QApplication.processEvents()

    def probe(self, window):
        """A hidden instance of the window, as measure_minimum builds it."""
        probe = gui.MainWindow(window.theme, probe=True)
        probe.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        probe.setMinimumSize(0, 0)
        probe.show()
        probe.update_layout_profile()

        def dispose():
            if isValid(probe):
                probe.close()
                probe.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(dispose)
        return probe, dispose

    def enter_tool_state(self, probe, state):
        """The measuring tool's state on the program's own paths; True for a
        collision state (the caller ends it once the state is measured)."""
        mode_name, grub, notice, status = state.split("+")
        mode, image = TOOL_MODES[mode_name]
        probe._bios_grub_available = grub == "grub"
        probe.apply_grub_availability()
        drives = probe.device_controller
        if notice == "nodrive":
            drives._populate_devices([], None, False)
        elif notice == "none":
            drives.show_example_drive(gui.MEASURED_DRIVE)
        else:
            lost = dict(gui.MEASURED_LOST_DRIVE, model="Flash" if notice != "lost_limit" else gui.MEASURED_LONG_MODEL,
                        serial="" if notice == "lost_no_id" else "WCL2")
            drives.lose_example_drive([gui.MEASURED_DRIVE, lost], 1)
        if image != "none":
            is_windows = image in ("win", "win7", "x86", "nox64")
            block = {"win7": iso_utils.UEFI_BLOCK_WINDOWS_7, "x86": iso_utils.UEFI_BLOCK_32_BIT,
                     "nox64": iso_utils.UEFI_BLOCK_NO_X64_LOADER}.get(image)
            installer = ("windows" if is_windows else gui.INSTALLER_UNKNOWN if image == "win_unknown"
                         else gui.NOT_WINDOWS_INSTALLER if image in ("notwin", "linux") else "")
            name = "image.img" if image == "ia32" else "image.iso"
            probe.iso_edit.setText(name)
            probe.show_image_inspection(Path(name), gui.MEASURED_IMAGE_SIZE, is_windows, block, installer,
                                        image == "ia32")
        probe.select_mode("raw" if mode == "raw" else "windows")
        if mode == "bios" and probe.boot_mode_combo.isEnabled():
            probe.boot_mode_combo.setCurrentIndex(1)
        metrics = probe.status_label.fontMetrics()
        collision = False
        if status == "gui_longest":
            candidates = [(texts.describe_privilege_failure(code)[0], code) for code in (126, 127, 1)]
            text, code = max(candidates, key=lambda c: metrics.horizontalAdvance(c[0]))
            probe.status_label.setText(text)
            probe.set_status_state("warning" if code == texts.PKEXEC_DISMISSED else "error")
        elif status == "worker_longest":
            text = max(worker_status_messages(), key=metrics.horizontalAdvance)
            probe.operation_controller.handle_worker_line(json.dumps({"message": text}, ensure_ascii=False))
        elif status == "conflict":
            # Only for this state: the caller ends it once the state is
            # measured (the window checks again on every relayout).
            self.collision.append(True)
            collision = True
            probe.update_start_enabled()
            self.assertEqual(probe.status_label.text(), texts.gui_text("gui.source.on_target"))
        probe.status_spin_timer.stop()
        probe.operation_controller.elapsed_timer.stop()
        return collision

    def robust_need(self, probe, width):
        bar = probe.scroll_area.verticalScrollBar().sizeHint().width()
        probe.resize(width - bar, gui.MEASURING_HEIGHT)
        # As the program's measuring instance does it (H25).
        QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        viewport = probe.scroll_area.maximumViewportSize()
        probe.apply_layout_profile("normal")
        probe.apply_layout_profile("wide")
        minimum_width, need = probe.content_requirement(viewport.width())
        probe._last_viewport = None
        return minimum_width <= viewport.width(), need + probe.height() - viewport.height()

    def test_1_the_runtime_minimum_is_the_measured_table_h25(self):
        for (family, pixels), expected in self.EXPECTED.items():
            with self.subTest(font=(family, pixels)):
                self.set_px_font(family, pixels)
                window = self.make_window(work_area=(0, 0, 2000, 1500))
                self.assertEqual(window.measured_minimum(), expected, msg=self.font_context())
                self.assertEqual(window_minimum(window), expected)
                self.assertFalse(window.minimum_probe_report["native_visible"])
        # With the reference font the need at the fixed start width is the
        # fixed start height (H25: the start size and the runtime need agree).
        self.set_px_font("Noto Sans", 15)
        window = self.make_window(work_area=(0, 0, 2000, 1500))
        width, height = ui_helpers.START_CLIENT_SIZE
        self.assertEqual(max(window.minimum_probe_report["needs"][width]), height)

    def test_2_3_dejavu_13(self):
        self.check_leading_states_cover_every_state("DejaVu Sans", 13)

    def test_2_3_dejavu_15(self):
        self.check_leading_states_cover_every_state("DejaVu Sans", 15)

    def test_2_3_noto_13(self):
        self.check_leading_states_cover_every_state("Noto Sans", 13)

    def test_2_3_noto_15(self):
        self.check_leading_states_cover_every_state("Noto Sans", 15)

    def test_2_3_adwaita_15(self):
        self.check_leading_states_cover_every_state("Adwaita Sans", 15)

    def test_2_3_every_guard_font_has_a_test(self):
        tested = {(name.split("_")[3], int(name.split("_")[4])) for name in dir(self)
                  if name.startswith("test_2_3_") and name.split("_")[-1].isdigit()}
        self.assertEqual(tested, {(family.split()[0].lower(), pixels) for family, pixels in self.GUARD_FONTS})

    def check_leading_states_cover_every_state(self, family, pixels):
        # 2: the maximum of the leading states is the maximum of every state
        # of the measuring tool, at the minimum's width and at GUARD_WIDTHS; a new
        # text that brings a new leader makes this fail. 3: every state is
        # shown in two columns without a scroll bar at the minimum, directly
        # and after a scrolled history (a history scrolled at a smaller size, T4).
        names = tool_states()
        self.assertEqual(len(names), 172)
        leaders = {"win_unknown+grub+none+worker_longest", "raw_ia32+grub+none+worker_longest",
                   "raw_ia32+nogrub+none+worker_longest", "win_notwin+grub+none+worker_longest",
                   "win_x86+nogrub+lost_limit+own"}
        self.assertEqual(len(gui.LEADING_STATES), len(leaders))
        # One guard font per test method (the 60 s limit of patch_audit).
        # The collision is patched for the whole test, on only while a
        # collision state is entered and measured (enter_tool_state).
        self.collision = []
        real_check = devices.source_on_target

        def source_on_target(*args, **kwargs):
            return devices.SOURCE_ON_TARGET if self.collision else real_check(*args, **kwargs)

        patcher = patch.object(devices, "source_on_target", source_on_target)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.set_px_font(family, pixels)
        window = self.make_window(work_area=(0, 0, 2000, 1500))
        minimum = window.measured_minimum()
        needs = {}
        for state in names:
            probe, dispose = self.probe(window)
            collision = self.enter_tool_state(probe, state)
            needs[state] = {width: self.robust_need(probe, width) for width in self.GUARD_WIDTHS + (minimum[0],)}
            for history in ("directly", "after scrolling"):
                with self.subTest(font=(family, pixels), state=state, history=history):
                    if history == "after scrolling":
                        self.settle(probe, minimum[0], minimum[1] - 60)
                        bar = probe.scroll_area.verticalScrollBar()
                        bar.setValue(bar.maximum())
                    self.settle(probe, *minimum)
                    context = f"{state} {history} {self.font_context()}"
                    self.assertEqual(probe.size().toTuple(), minimum, msg=context)
                    self.assertEqual(probe.layout_profile(), "wide", msg=context)
                    self.assertEqual(probe.scroll_area.verticalScrollBar().maximum(), 0, msg=context)
                    self.assertEqual(overlapping_or_clipped_texts(probe), [], msg=context)
                    if collision:
                        self.assertEqual(probe.status_label.text(), texts.gui_text("gui.source.on_target"))
            dispose()
            if collision:
                self.collision.clear()
        for width in self.GUARD_WIDTHS + (minimum[0],):
            with self.subTest(font=(family, pixels), width=width):
                worst = max(needs[state][width][1] for state in names)
                lead = max(needs[state][width][1] for state in leaders)
                self.assertEqual(lead, worst, msg=f"{[s for s in names if needs[s][width][1] > lead]}")
                if width >= minimum[0]:
                    self.assertTrue(all(needs[state][width][0] for state in leaders))
        self.assertEqual(max(needs[state][minimum[0]][1] for state in leaders), minimum[1])

    def test_4_two_state_orders_give_the_same_minimum(self):
        window = self.make_window(font_size=10.0, font_family="Noto Sans")
        first = window.measured_minimum()
        results = []
        for order in (UI_STATES, tuple(reversed(UI_STATES))):
            for state in order:
                apply_ui_state(window, state)
            apply_device_notice(window, "lost")
            QApplication.processEvents()
            results.append(window.measure_minimum())
        self.assertEqual(results, [first, first])
        other = self.make_window(font_size=10.0, font_family="Noto Sans")
        self.assertEqual(other.measured_minimum(), first)
        self.assertEqual(other.start_client_size(), window.start_client_size())

    def test_5_a_state_change_measures_nothing_and_keeps_the_minimum(self):
        window = self.make_window(font_size=10.0, font_family="DejaVu Sans")
        minimum = window_minimum(window)
        measured = window.minimum_measurements
        self.assertEqual(measured, 1)
        for state in UI_STATES:
            apply_ui_state(window, state)
            QApplication.processEvents()
        for notice in DEVICE_NOTICES:
            apply_device_notice(window, notice)
            QApplication.processEvents()
        window.operation_controller.handle_worker_line(json.dumps({"message": gui.WORKER_LONGEST_STATUS}))
        window.operation_controller.elapsed_timer.stop()
        for size in ((1366, 700), (900, 600)):
            self.settle(window, *size)
        self.assertEqual(window.minimum_measurements, measured)
        self.assertEqual(window_minimum(window), minimum)

    def test_6_a_font_or_screen_change_measures_again(self):
        # The screen's geometry is patched for the whole test: the real one
        # until the resolution changes below.
        from PySide6.QtGui import QScreen
        real_geometry = QScreen.geometry
        new_resolution = []

        def geometry(screen):
            return QRect(0, 0, 1366, 768) if new_resolution else real_geometry(screen)

        patcher = patch.object(QScreen, "geometry", geometry)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.set_px_font("Noto Sans", 13)
        window = self.make_window(work_area=(0, 0, 2000, 1500))
        seen = [(window.minimum_measurements, window_minimum(window))]
        for pixels in (15, 17):
            self.set_px_font("Noto Sans", pixels)
            for _ in range(8):
                QApplication.processEvents()
            seen.append((window.minimum_measurements, window_minimum(window)))
        self.assertEqual(seen, [(1, (812, 539)), (2, (812, 605)), (3, (976, 632))])
        # The same font again: nothing to measure.
        self.set_px_font("Noto Sans", 17)
        for _ in range(8):
            QApplication.processEvents()
        self.assertEqual(window.minimum_measurements, 3)
        # Another resolution of the screen: measured again, and limited by
        # the new work area.
        new_resolution.append(True)
        with patch.object(gui.MainWindow, "available_area", lambda _self: (0, 0, 1366, 600)):
            window.screen().availableGeometryChanged.emit(QRect(0, 0, 1366, 600))
            for _ in range(8):
                QApplication.processEvents()
            self.assertEqual(window.minimum_measurements, 4)
            self.assertEqual(window_minimum(window), (976, 600 - window.frame_extra()[1]))

    def test_7_a_work_area_below_the_need_scrolls_without_losing_a_control(self):
        self.set_px_font("Noto Sans", 15)
        area = (0, 0, 1024, 560)
        window = self.make_window(work_area=area)
        self.assertEqual(window.measured_minimum(), (812, 605))
        self.assertEqual(window_minimum(window), (812, 560 - window.frame_extra()[1]))
        for state in ("windows-unverified", "raw-ia32-only"):
            apply_ui_state(window, state)
            window.operation_controller.handle_worker_line(json.dumps({"message": gui.WORKER_LONGEST_STATUS}))
            window.operation_controller.elapsed_timer.stop()
            self.settle(window, *window_minimum(window))
            with self.subTest(state=state):
                self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible())
                self.assertEqual(overlapping_or_clipped_texts(window), [])
                self.assert_controls_usable(window, must_be_in_viewport=False)
                viewport = window.scroll_area.viewport()
                for button in (window.start_button, window.cancel_button):
                    window.scroll_area.ensureWidgetVisible(button, 0, 0)
                    QApplication.processEvents()
                    mapped = QRect(button.mapTo(viewport, QPoint(0, 0)), button.size())
                    self.assertTrue(viewport.rect().contains(mapped), msg=button.text())

    def test_8_the_hidden_instances_never_show_and_do_not_remain(self):
        # Nothing is read from the system: no lsblk, no GRUB check, no disk
        # sequence number or by-id link of the example drives. The patches
        # cover the whole test; the window itself (built inside them) starts
        # lsblk and checks GRUB, the measurement must not.
        started, grub_checks, seen, windows = [], [], [], []
        original = gui.MainWindow.leading_state_need

        def spy(probe, state, width):
            seen.append((probe not in windows, probe.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen),
                         probe.windowHandle() is not None and probe.windowHandle().isVisible(),
                         probe.windowHandle() is not None and probe.windowHandle().isExposed()))
            return original(probe, state, width)

        with patch.object(QProcess, "start", lambda *a, **k: started.append(a)), \
                patch.object(gui, "bios_grub_available", lambda *a, **k: grub_checks.append(a) or False), \
                patch.object(devices, "read_diskseq", side_effect=AssertionError("probe read diskseq")), \
                patch.object(devices, "device_by_id", side_effect=AssertionError("probe read by-id")), \
                patch.object(gui.MainWindow, "leading_state_need", spy):
            window = self.make_window(font_size=10.0, font_family="Noto Sans")
            windows.append(window)
            before = set(QApplication.topLevelWidgets())
            started_before, grub_before = len(started), len(grub_checks)
            seen.clear()
            window.measure_minimum()
            self.assertEqual((len(started), len(grub_checks)), (started_before, grub_before))
        self.assertTrue(seen)
        self.assertEqual(set(seen), {(True, True, False, False)})
        self.assertFalse(window.minimum_probe_report["native_visible"])
        QApplication.processEvents()
        self.assertEqual(set(QApplication.topLevelWidgets()) - before, set())

    def test_9_the_worker_status_mirror_is_the_widest_worker_message(self):
        messages = worker_status_messages()
        self.assertIn(gui.WORKER_LONGEST_STATUS, messages)
        for family, pixels, points in (("Noto Sans", 13, None), ("Noto Sans", 15, None), ("Adwaita Sans", 15, None),
                                       ("DejaVu Sans", 15, None), ("Noto Sans", None, 10.0),
                                       ("DejaVu Sans", None, 10.0)):
            with self.subTest(font=(family, pixels or f"{points:g} pt")):
                font = QFont(family)
                if pixels:
                    font.setPixelSize(pixels)
                else:
                    font.setPointSizeF(points)
                self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)
                metrics = QFontMetrics(font)
                self.assertEqual(max(metrics.horizontalAdvance(m) for m in messages),
                                 metrics.horizontalAdvance(gui.WORKER_LONGEST_STATUS))

    def test_10_any_drive_name_fits_the_minimum_dejavu(self):
        self.check_any_drive_name_fits_the_minimum("DejaVu Sans")

    def test_10_any_drive_name_fits_the_minimum_noto(self):
        self.check_any_drive_name_fits_the_minimum("Noto Sans")

    def test_10_any_drive_name_fits_the_minimum_adwaita(self):
        self.check_any_drive_name_fits_the_minimum("Adwaita Sans")

    def check_any_drive_name_fits_the_minimum(self, family):
        # The drive name limit (the fix before T8): a 200-character name in
        # the lost-drive notice gives no scroll bar at the minimum.
        name = ("Very Long Vendor Model Name " * 8)[:200]
        # One family per test method (the 60 s limit of patch_audit).
        for pixels, points in ((None, 10.0), (13, None), (15, None)):
            font = self.qt_app.font()
            font.setFamily(family)
            if pixels:
                font.setPixelSize(pixels)
            else:
                font.setPointSizeF(points)
            self.qt_app.setFont(font)
            for state in UI_STATES:
                with self.subTest(font=(family, pixels or f"{points:g} pt"), state=state):
                    window = self.make_window(work_area=(0, 0, 2000, 1500))
                    apply_ui_state(window, state)
                    window.device_controller._lost_device = {"key": ("x",), "label": name}
                    window.device_controller._device_notice = "lost"
                    window.device_controller.device_changed(-1)
                    window.device_controller.show_device_notice()
                    self.settle(window, *window_minimum(window))
                    self.assert_no_page_scrollbar(window)
                    self.assertEqual(window.layout_profile(), "wide")
                    self.assertEqual(cut_off_texts(window), [], msg=self.font_context())
                    window.close()


    def test_11_these_tests_measure_on_the_real_path(self):
        # Without the layout tests' cache: the program's own class, and a
        # font change measures again on the hidden instances.
        entered = []
        original = gui.MainWindow.leading_state_need

        def spy(probe, state, width):
            entered.append(state)
            return original(probe, state, width)

        with patch.object(gui.MainWindow, "leading_state_need", spy):
            self.set_px_font("Noto Sans", 13)
            window = self.make_window(work_area=(0, 0, 2000, 1500))
            self.assertIs(type(window), gui.MainWindow)
            self.assertEqual(set(entered), set(gui.LEADING_STATES))
            entered.clear()
            self.set_px_font("Noto Sans", 15)
            for _ in range(8):
                QApplication.processEvents()
        self.assertEqual(window.minimum_measurements, 2)
        self.assertNotIn("cached", window.minimum_probe_report)
        self.assertEqual(set(entered), set(gui.LEADING_STATES))
        self.assertEqual(window_minimum(window), (812, 605))

    def test_12_the_layout_tests_cache_gives_the_measured_values(self):
        # The cache of the layout tests answers what the program measures
        # (the examined fonts), once per key; another translation (the pseudo
        # locale) is another key and is measured.
        from pseudo_locale import PseudoTranslator
        cache = {"entries": {}, "hits": 0, "measured": 0}
        cached = cached_minimum_window_class(cache)
        fonts = (("Noto Sans", 15, None), ("Adwaita Sans", 15, None), ("DejaVu Sans", 15, None),
                 ("Noto Sans", 13, None), ("DejaVu Sans", 13, None), ("Noto Sans", None, 10.0),
                 ("DejaVu Sans", None, 10.0), ("Adwaita Sans", None, 10.0))
        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        for family, pixels, points in fonts:
            with self.subTest(font=(family, pixels or f"{points:g} pt")):
                font = self.qt_app.font()
                font.setFamily(family)
                if pixels:
                    font.setPixelSize(pixels)
                else:
                    font.setPointSizeF(points)
                self.qt_app.setFont(font)
                self.assertEqual(QFontInfo(font).family(), family, msg=FONT_HINT)
                measured = cache["measured"]
                windows = [gui.MainWindow(), cached(), cached()]
                self.assertEqual([w.measured_minimum() for w in windows], [windows[0].measured_minimum()] * 3)
                self.assertEqual(cache["measured"], measured + 1)
                self.assertTrue(windows[2].minimum_probe_report["cached"])
                for window in windows:
                    window.refresh_timer.stop()
                    window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        translator = PseudoTranslator()
        self.qt_app.installTranslator(translator)
        self.addCleanup(self.qt_app.removeTranslator, translator)
        measured = cache["measured"]
        window = cached()
        window.refresh_timer.stop()
        self.addCleanup(window.deleteLater)
        self.assertEqual(cache["measured"], measured + 1)


class MeasuredMinimumTests(LayoutTestCase):
    """The minimum with the 15 px reference font (T8, M3) against the screens
    of the old fixed-minimum test (T3): it fits 1280x800 at 100 % with a 44 px
    panel and a 40 px window frame; at 125 % (1024x640 logical) it does not,
    so the window's minimum is the work area there and the page scrolls
    (approved, T7(c) plan, H15)."""
    MINIMUM_CACHE = False


    def reference_window(self, work_area=WORK_AREA):
        font = self.qt_app.font()
        font.setFamily("Noto Sans")
        font.setPixelSize(15)
        self.qt_app.setFont(font)
        self.assertEqual(QFontInfo(font).family(), "Noto Sans", msg=FONT_HINT)
        return self.make_window(work_area=work_area)

    def test_minimum_fits_1280x800_at_100_percent_and_is_limited_at_125(self):
        width, height = self.reference_window().measured_minimum()
        self.assertLessEqual(width, 1280 - 2 * 8)
        self.assertLessEqual(height, 800 - 44 - 40)
        self.assertGreater(height, 640 - 44 - 40)
        window = self.reference_window(work_area=(0, 0, 1024, 640 - 44))
        frame = window.frame_extra()
        self.assertEqual(window_minimum(window), (width, 640 - 44 - frame[1]))

    def test_minimum_is_documented(self):
        # D4 (T7(c) plan): the minimum sentence of the README and of
        # docs/TESTING names the measured minimum with the reference font.
        width, height = self.reference_window().measured_minimum()
        size = f"{width}×{height}"
        for guide in ("TESTING.md", "TESTING.hu.md"):
            testing = (ROOT / "docs" / guide).read_text(encoding="utf-8")
            self.assertTrue(size in testing, msg=f"docs/{guide} nem említi: {size}")
            self.assertIn("measure_minimum", testing)
        for readme in ("README.md", "README.hu.md"):
            text = (ROOT / readme).read_text(encoding="utf-8")
            self.assertTrue(size in text, msg=f"{readme} nem említi: {size}")
            self.assertNotIn("880×550 logi", text)


class TestFontRequirementTests(unittest.TestCase):
    def test_ci_installs_and_checks_both_fonts(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        for package in ("fontconfig", "fonts-dejavu-core", "fonts-noto-core", "fonts-adwaita-sans"):
            self.assertIn(package, workflow)
        quoted = " ".join(f'"{family}"' for family in CI_FONT_FAMILIES)
        self.assertIn(f"for family in {quoted}; do", workflow)
        self.assertIn('echo "::error::Missing layout test font: $family"', workflow)

    def test_a_missing_font_is_an_error_not_a_skip(self):
        QApplication.instance() or QApplication([])
        with patch.object(QFontDatabase, "families", return_value=["DejaVu Sans"]):
            with self.assertRaises(AssertionError) as raised:
                require_test_fonts()
        self.assertIn("Noto Sans", str(raised.exception))
        self.assertIn("betűtípusfüggő", str(raised.exception))


class ScreenChangeTests(LayoutTestCase):
    """The work area can change after start-up: another monitor, undocking,
    a new resolution or scale. Simulated by changing available_area() and
    emitting the real Qt signals."""

    def area_window(self, area):
        self.area = list(area)
        window = self.make_window(font_size=10.0, font_family="DejaVu Sans")
        patcher = patch.object(gui.MainWindow, "available_area", lambda _self: tuple(self.area))
        patcher.start()
        self.addCleanup(patcher.stop)
        return window

    def assert_inside(self, window, area):
        frame = window.frameGeometry()
        self.assertTrue(QRect(*area).contains(frame), msg=f"{frame} kilóg a munkaterületből: {area}")
        self.assertLessEqual(window.minimumWidth(), area[2])
        self.assertLessEqual(window.minimumHeight(), area[3])

    def assert_buttons_reachable(self, window, *, without_scrolling):
        viewport = window.scroll_area.viewport()
        for button in (window.start_button, window.cancel_button):
            if not without_scrolling:
                window.scroll_area.ensureWidgetVisible(button, 0, 0)
                QApplication.processEvents()
            mapped = QRect(button.mapTo(viewport, QPoint(0, 0)), button.size())
            self.assertTrue(viewport.rect().contains(mapped), msg=f"a gomb nem érhető el: {button.text()}")

    def change_area(self, window, area):
        self.area = list(area)
        window.screen().availableGeometryChanged.emit(QRect(*area))
        for _ in range(5):
            QApplication.processEvents()

    def test_smaller_work_area_after_start(self):
        window = self.area_window((0, 0, 1366, 728))
        self.settle(window, 1280, 720)
        measured = window.minimum_measurements
        self.change_area(window, (0, 0, 1024, 600))
        self.assert_inside(window, (0, 0, 1024, 600))
        # A smaller work area only limits the measured minimum (T8): it fits
        # 1024x600 with this font, and nothing is measured again.
        self.assertEqual(window_minimum(window), window.measured_minimum())
        self.assertEqual(window.minimum_measurements, measured)
        self.assert_no_page_scrollbar(window)
        self.assert_buttons_reachable(window, without_scrolling=True)
        self.assertEqual(cut_off_texts(window), [])

    def test_work_area_below_the_minimum(self):
        window = self.area_window((0, 0, 1366, 728))
        self.settle(window, 1280, 720)
        self.change_area(window, (0, 0, 800, 480))
        self.assert_inside(window, (0, 0, 800, 480))
        self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible(), msg=self.font_context())
        self.assert_buttons_reachable(window, without_scrolling=False)

    def test_moving_to_another_screen(self):
        window = self.area_window((0, 0, 1366, 728))
        self.settle(window, 1280, 720)
        # A second, smaller monitor to the right.
        self.area = [1366, 0, 1024, 600]
        window.windowHandle().screenChanged.emit(window.screen())
        for _ in range(5):
            QApplication.processEvents()
        self.assert_inside(window, (1366, 0, 1024, 600))
        self.assert_no_page_scrollbar(window)
        # The new screen's work area is watched too.
        self.change_area(window, (1366, 0, 900, 560))
        self.assert_inside(window, (1366, 0, 900, 560))

    def test_a_window_that_fits_is_left_alone(self):
        window = self.area_window((0, 0, 1366, 728))
        self.settle(window, 1100, 650)
        window.move(40, 30)
        QApplication.processEvents()
        before = window.frameGeometry()
        self.change_area(window, (0, 0, 1280, 720))
        self.assertEqual(window.frameGeometry(), before)


class WaylandScaleChangeTests(LayoutTestCase):
    """GNOME on Wayland (maintainer's log, 1360x768): switching from 100 % to
    133 % while running gives a 1020x576 logical output, and Qt reports the
    whole output as the available area, without the top bar. The window was
    fitted to all 576 px and its bottom hung off the screen. The screen is
    simulated by patching QScreen; the real signal is emitted."""

    def screen_window(self, geometry, *, wayland, available=None, family="DejaVu Sans"):
        from PySide6.QtGui import QScreen

        self.geometry = QRect(*geometry)
        self.available = QRect(*(available or geometry))
        patchers = [
            patch.object(QScreen, "geometry", lambda _screen: self.geometry),
            patch.object(QScreen, "availableGeometry", lambda _screen: self.available),
            patch.object(gui.MainWindow, "on_wayland", staticmethod(lambda: wayland)),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        window = self.make_window(font_size=10.0, font_family=family, work_area=None)
        window.fit_window_to_screen()
        for _ in range(3):
            QApplication.processEvents()
        return window

    def change_scale(self, window, geometry):
        self.geometry = QRect(*geometry)
        self.available = QRect(*geometry)
        window.screen().geometryChanged.emit(self.geometry)
        window.screen().availableGeometryChanged.emit(self.available)
        for _ in range(5):
            QApplication.processEvents()

    def test_scale_change_at_runtime_keeps_the_reserve(self):
        reserve = ui_helpers.WAYLAND_PANEL_RESERVE
        usable = (0, 0, 1020, 576 - reserve)
        for family in TESTED_FONT_FAMILIES:
            with self.subTest(font=family):
                window = self.screen_window((0, 0, 1360, 768), wayland=True, family=family)
                self.change_scale(window, (0, 0, 1020, 576))
                frame = window.frameGeometry()
                self.assertTrue(QRect(*usable).contains(frame), msg=f"{frame} nem fér a {usable} területbe")
                self.assertLessEqual(window.minimumHeight(), usable[3])
                for state in UI_STATES:
                    apply_ui_state(window, state)
                    window.update_layout_profile()
                    QApplication.processEvents()
                    context = f"{state} {self.font_context()}"
                    self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible(), msg=context)
                    self.assertEqual(cut_off_texts(window), [], msg=context)
                    viewport = window.scroll_area.viewport()
                    for button in (window.start_button, window.cancel_button):
                        window.scroll_area.ensureWidgetVisible(button, 0, 0)
                        QApplication.processEvents()
                        mapped = QRect(button.mapTo(viewport, QPoint(0, 0)), button.size())
                        self.assertTrue(viewport.rect().contains(mapped), msg=f"{button.text()} {context}")

    def test_the_reserve_on_a_1366x768_wayland_output(self):
        # T7(b), E1: 1366x768 at 100 % on Wayland (no work area reported):
        # 100 px stay free, 668 px remain; the window and its minimum fit.
        for family in TESTED_FONT_FAMILIES:
            with self.subTest(font=family):
                window = self.screen_window((0, 0, 1366, 768), wayland=True, family=family)
                self.assertEqual(window.available_area(), (0, 0, 1366, 668))
                self.assertTrue(QRect(0, 0, 1366, 668).contains(window.frameGeometry()),
                                msg=f"{window.frameGeometry()} {self.font_context()}")
                self.assertLessEqual(window.minimumHeight(), 668, msg=self.font_context())
                self.assertLessEqual(window.minimumWidth(), 1366, msg=self.font_context())
                # X11 reports the panels itself: the whole available area is used.
                x11 = self.screen_window((0, 0, 1366, 768), wayland=False, family=family)
                self.assertEqual(x11.available_area(), (0, 0, 1366, 768))

    def test_restart_at_the_new_scale_uses_the_same_area(self):
        window = self.screen_window((0, 0, 1020, 576), wayland=True)
        self.assertEqual(window.available_area(), (0, 0, 1020, 576 - ui_helpers.WAYLAND_PANEL_RESERVE))
        usable_height = 576 - ui_helpers.WAYLAND_PANEL_RESERVE
        self.assertTrue(QRect(window.available_area()[0], 0, 1020, usable_height).contains(window.frameGeometry()))

    def test_large_screens_are_unchanged(self):
        # Reference: the earlier code, which used the available area as it is.
        def snapshot(window):
            result = (window.size().toTuple(), (window.minimumWidth(), window.minimumHeight()),
                      window.layout_profile())
            window.close()
            return result

        for geometry in ((0, 0, 1920, 1080), (0, 0, 2560, 1440)):
            with patch.object(gui, "usable_work_area", lambda _geometry, available, **_kwargs: tuple(available)):
                earlier = snapshot(self.screen_window(geometry, wayland=True))
            with self.subTest(geometry=geometry):
                self.assertEqual(snapshot(self.screen_window(geometry, wayland=True)), earlier)
                self.assertEqual(snapshot(self.screen_window(geometry, wayland=False)), earlier)

    def test_no_reserve_when_the_work_area_is_known(self):
        # X11 (or a compositor that reports the panels): unchanged.
        window = self.screen_window((0, 0, 1366, 768), wayland=False)
        self.assertEqual(window.available_area(), (0, 0, 1366, 768))
        window = self.screen_window((0, 0, 1366, 768), wayland=True, available=(0, 0, 1366, 724))
        self.assertEqual(window.available_area(), (0, 0, 1366, 724))


class CompositorRestoresSizeTests(LayoutTestCase):
    """KDE Plasma on Wayland (maintainer's WAYLAND_DEBUG log): on a resolution
    or scale change KWin sends xdg_toplevel.configure with the window's old
    size (880x900 from 2560x1440) in the same batch, and Qt applies it after
    our fitting resize, so the window stayed 900 px high on a 720 or 600 px
    output. The compositor is simulated by a resize that does not come from
    our code (window.resize), after the real screen signals."""

    START = (0, 0, 2560, 1440)
    # 100 % outputs: strict (no page scroll bar, every button in view), with
    # the Wayland reserve (T7(b), E1: 100 px). 1280x800 and 1366x768 are the
    # frame's screens (N2); 1280x720 is the maintainer's measured case.
    TARGETS = ((0, 0, 1280, 720), (0, 0, 1280, 800), (0, 0, 1366, 768))
    # 1600x900 at 150 %: above 125 % the page may scroll (C3; the work
    # description, section 1); its own test below.
    SCALED_TARGET = (0, 0, 1067, 600)

    def setUp(self):
        self.program_resizes = []
        original = gui.MainWindow.resize_by_program

        def spy(window, width, height):
            self.program_resizes.append((width, height))
            original(window, width, height)

        patcher = patch.object(gui.MainWindow, "resize_by_program", spy)
        patcher.start()
        self.addCleanup(patcher.stop)

    def pump(self):
        for _ in range(5):
            QApplication.processEvents()

    # The window's size on the large output in the maintainer's log. The
    # program used to start at a size that tall there; since T7(c) it starts
    # at the fixed two-column size, lower than every target, so the user's
    # enlarged window stands for the old size the compositor sends back.
    OLD_SIZE = (880, 900)

    def changed_window(self, target, *, wayland=True, family="DejaVu Sans"):
        """A window started at 2560x1440 and enlarged there by the user, then
        the output changes to target."""
        window = WaylandScaleChangeTests.screen_window(self, self.START, wayland=wayland, family=family)
        window.resize(*self.OLD_SIZE)  # by the user, not through resize_by_program
        self.pump()
        self.assertEqual(window.size().toTuple(), self.OLD_SIZE)
        self.old_size = window.size().toTuple()
        WaylandScaleChangeTests.change_scale(self, window, target)
        self.program_resizes.clear()
        return window

    def compositor_sends(self, window, size):
        window.resize(*size)  # not through resize_by_program: from outside
        self.pump()

    def usable(self, target):
        return ui_helpers.usable_work_area(target, target, wayland=True)

    def assert_inside(self, window, area):
        frame = window.frameGeometry()
        self.assertTrue(QRect(*area).contains(frame), msg=f"{frame} kilóg a munkaterületből: {area}")

    def test_old_size_from_the_compositor_is_undone(self):
        for family in TESTED_FONT_FAMILIES:
            for target in self.TARGETS:
                with self.subTest(font=family, target=target):
                    window = self.changed_window(target, family=family)
                    self.assertGreater(self.old_size[1], target[3])
                    self.compositor_sends(window, self.old_size)
                    self.assert_inside(window, self.usable(target))
                    self.assertEqual(len(self.program_resizes), 1)
                    for state in UI_STATES:
                        apply_ui_state(window, state)
                        window.update_layout_profile()
                        self.pump()
                        context = f"{state} {self.font_context()}"
                        self.assert_no_page_scrollbar(window)
                        self.assertEqual(cut_off_texts(window), [], msg=context)
                        viewport = window.scroll_area.viewport()
                        for button in (window.start_button, window.cancel_button):
                            mapped = QRect(button.mapTo(viewport, QPoint(0, 0)), button.size())
                            self.assertTrue(viewport.rect().contains(mapped), msg=f"{button.text()} {context}")
                    window.close()

    def test_above_125_percent_the_page_scrolls_as_the_fallback(self):
        """1600x900 at 150 % (1067x600 logical, 500 px left with the Wayland
        reserve): the scrolling fallback of C3, accepted above 125 % (the
        work description, section 1). The page may scroll vertically; never
        horizontally; no text is cut or overlaps (the measuring tool's text
        check); the window stays inside the work area; Start and Cancel are
        in view after scrolling to them."""
        target = self.SCALED_TARGET
        for family in TESTED_FONT_FAMILIES:
            with self.subTest(font=family):
                window = self.changed_window(target, family=family)
                self.assertGreater(self.old_size[1], target[3])
                self.compositor_sends(window, self.old_size)
                self.assert_inside(window, self.usable(target))
                self.assertEqual(len(self.program_resizes), 1)
                for state in UI_STATES:
                    apply_ui_state(window, state)
                    window.update_layout_profile()
                    self.pump()
                    context = f"{state} {self.font_context()}"
                    self.assert_inside(window, self.usable(target))
                    self.assertFalse(window.scroll_area.horizontalScrollBar().isVisible(), msg=context)
                    self.assertEqual(cut_off_texts(window), [], msg=context)
                    self.assertEqual(overlapping_or_clipped_texts(window), [], msg=context)
                    viewport = window.scroll_area.viewport()
                    for button in (window.start_button, window.cancel_button):
                        window.scroll_area.ensureWidgetVisible(button, 0, 0)
                        self.pump()
                        mapped = QRect(button.mapTo(viewport, QPoint(0, 0)), button.size())
                        self.assertTrue(viewport.rect().contains(mapped), msg=f"{button.text()} {context}")
                window.close()

    def test_at_most_two_corrections_per_change(self):
        target = self.TARGETS[0]
        window = self.changed_window(target)
        for _ in range(4):
            self.compositor_sends(window, self.old_size)
        self.assertEqual(len(self.program_resizes), gui.COMPOSITOR_RESIZE_CORRECTIONS)
        self.assertFalse(window.size_guard_active())
        # A compositor that insists keeps its size; no loop.
        self.assertEqual(window.size().toTuple(), self.old_size)

    def test_late_resize_within_the_limit(self):
        from PySide6.QtTest import QTest

        target = self.SCALED_TARGET
        window = self.changed_window(target)
        QTest.qWait(300)
        self.compositor_sends(window, self.old_size)
        self.assert_inside(window, self.usable(target))
        self.assertEqual(len(self.program_resizes), 1)

    def test_resize_after_the_limit_is_left_alone(self):
        # Also a resize by the user outside the watching window.
        from PySide6.QtTest import QTest

        with patch.object(gui, "COMPOSITOR_RESIZE_GUARD_MS", 100):
            window = self.changed_window(self.TARGETS[0])
            QTest.qWait(200)
            self.assertFalse(window.size_guard_active())
            self.compositor_sends(window, self.old_size)
        self.assertEqual(self.program_resizes, [])
        self.assertEqual(window.size().toTuple(), self.old_size)

    def test_no_extra_resize_with_a_compositor_that_keeps_the_size(self):
        # GNOME (mutter) kept the fitted size: nothing more happens.
        from PySide6.QtTest import QTest

        with patch.object(gui, "COMPOSITOR_RESIZE_GUARD_MS", 100):
            for target in self.TARGETS + (self.SCALED_TARGET,):
                with self.subTest(target=target):
                    window = self.changed_window(target)
                    fitted = window.size().toTuple()
                    QTest.qWait(200)
                    self.assertEqual(self.program_resizes, [])
                    self.assertEqual(window.size().toTuple(), fitted)
                    self.assert_inside(window, self.usable(target))
                    window.close()

    def test_a_fitting_answer_ends_the_watch(self):
        target = self.TARGETS[0]
        window = self.changed_window(target)
        self.assertTrue(window.size_guard_active())
        self.compositor_sends(window, (880, 600))
        self.assertFalse(window.size_guard_active())
        self.compositor_sends(window, self.old_size)
        self.assertEqual(self.program_resizes, [])

    def test_maximized_window_is_left_alone(self):
        window = self.changed_window(self.TARGETS[0])
        window.setWindowState(Qt.WindowState.WindowMaximized)
        self.pump()
        self.program_resizes.clear()
        self.compositor_sends(window, self.old_size)
        self.assertEqual(self.program_resizes, [])
        self.assertFalse(window.size_guard_active())

    def test_x11_is_unchanged(self):
        window = self.changed_window(self.TARGETS[0], wayland=False)
        self.assertFalse(window.size_guard_active())
        self.compositor_sends(window, self.old_size)
        self.assertEqual(self.program_resizes, [])
        self.assertEqual(window.size().toTuple(), self.old_size)


class UsableWorkAreaTests(unittest.TestCase):
    def test_usable_work_area(self):
        usable = ui_helpers.usable_work_area
        reserve = ui_helpers.WAYLAND_PANEL_RESERVE
        # E1 (T7(b)): 100 px, was 60 (H18: the old value is obsolete).
        self.assertEqual(reserve, 100)
        cases = [
            # (geometry, available, wayland) -> expected
            (((0, 0, 1020, 576), (0, 0, 1020, 576), True), (0, 0, 1020, 576 - reserve)),  # GNOME 133 %
            (((0, 0, 1360, 768), (0, 0, 1360, 768), True), (0, 0, 1360, 768 - reserve)),
            (((1366, 0, 1024, 600), (1366, 0, 1024, 600), True), (1366, 0, 1024, 600 - reserve)),  # second screen
            (((0, 0, 1366, 768), (0, 0, 1366, 724), True), (0, 0, 1366, 724)),  # panel reported
            (((0, 0, 1366, 768), (0, 0, 1366, 768), False), (0, 0, 1366, 768)),  # X11: as reported
            (((0, 0, 1366, 768), (0, 32, 1366, 736), False), (0, 32, 1366, 736)),
            (((0, 0, 100, 40), (0, 0, 100, 40), True), (0, 0, 100, 1)),
        ]
        for (geometry, available, wayland), expected in cases:
            with self.subTest(geometry=geometry, available=available, wayland=wayland):
                self.assertEqual(usable(geometry, available, wayland=wayland), expected)


class FitRectIntoAreaTests(unittest.TestCase):
    def test_fit_rect_into_area(self):
        fit = ui_helpers.fit_rect_into_area
        area = (0, 0, 1024, 600)
        self.assertEqual(fit((10, 20, 900, 560), area), (10, 20, 900, 560))   # fits: unchanged
        self.assertEqual(fit((0, 0, 1280, 720), area), (0, 0, 1024, 600))     # larger: shrunk
        self.assertEqual(fit((300, 200, 900, 560), area), (124, 40, 900, 560))  # sticks out: moved
        self.assertEqual(fit((-50, -10, 900, 560), area), (0, 0, 900, 560))
        self.assertEqual(fit((0, 0, 1280, 720), (1366, 0, 1024, 600)), (1366, 0, 1024, 600))  # other screen
        self.assertEqual(fit((0, 0, 880, 550), (0, 0, 800, 480)), (0, 0, 800, 480))  # below the minimum


class LayoutHelperTests(unittest.TestCase):
    def test_choose_layout_profile(self):
        choose = ui_helpers.choose_layout_profile
        self.assertEqual(choose((900, 900), {"normal": (400, 850)}), "normal")
        self.assertEqual(choose((900, 600), {"normal": (400, 850), "wide": (600, 540)}), "wide")
        self.assertEqual(choose((900, 500), {"normal": (400, 850), "wide": (600, 540)}), "wide")
        self.assertEqual(choose((500, 500), {"normal": (400, 850), "wide": (600, 540)}), "narrow")

    def test_density_profiles(self):
        self.assertIs(ui_helpers.density_for("wide"), ui_helpers.density_for("narrow"))
        self.assertLess(ui_helpers.density_for("wide")["spacing"], ui_helpers.density_for("normal")["spacing"])
        with self.assertRaises(ValueError):
            ui_helpers.density_for("tiny")

    def test_initial_window_size(self):
        # T7(c), H14: the fixed start size, or the minimum where that is
        # larger, inside the work area minus the 24 px margin and the frame.
        size = ui_helpers.initial_window_size
        start = ui_helpers.START_CLIENT_SIZE
        self.assertEqual(size(1270, 668, (1, 1)), start)
        self.assertEqual(size(2560, 1400, (1, 1)), start)
        self.assertEqual(size(3840, 2100, (1, 1)), start)
        self.assertEqual(size(1270, 668, (880, 550)), (880, start[1]))
        self.assertEqual(size(1270, 668, (900, 640)), (900, 640))
        self.assertEqual(size(800, 480, (1, 1)), (776, 456))
        self.assertEqual(size(1366, 668, (1, 1), (0, 40)), (start[0], 604))
        self.assertEqual(size(1366, 668, (1, 1), (10, 30)), start)

    def test_tall_work_area_does_not_change_the_start_size(self):
        # The single-column start of earlier versions grew with the work
        # area; the fixed start size does not (T7(c)).
        size = ui_helpers.initial_window_size
        for area in ((1920, 1020), (2560, 1380), (1366, 708), (1280, 776)):
            with self.subTest(area=area):
                self.assertEqual(size(*area, (880, 550)), (880, ui_helpers.START_CLIENT_SIZE[1]))

    def test_clamp_minimum_size(self):
        self.assertEqual(ui_helpers.clamp_minimum_size((880, 540), (1366, 700)), (880, 540))
        self.assertEqual(ui_helpers.clamp_minimum_size((880, 540), (800, 480)), (800, 480))


if __name__ == "__main__":
    unittest.main()
