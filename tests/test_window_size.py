"""The saved window size and maximized state (T9).

The window keeps its normal (not maximized) client size and whether it was
maximized in the settings file it is given (the theme's file in the
program, ``main()``); the start size is the saved one when it is valid,
never below the measured minimum, inside the work area (H14). Without a
settings object the window neither reads nor saves a size (H13: the tests'
windows in one process are independent; H16: the measuring tools).
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QProcess, QRect, QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from shiboken6 import isValid  # noqa: E402

import app as gui  # noqa: E402
import theme  # noqa: E402
import ui_helpers  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BIG = (0, 0, 2560, 1400)
SMALL = (0, 0, 1024, 600)


class WindowSizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def settings(self, values=None):
        """A settings file of this test only (H13)."""
        folder = tempfile.TemporaryDirectory(prefix="bmk-test-size-")
        self.addCleanup(folder.cleanup)
        settings = QSettings(str(Path(folder.name) / "BootMediaKit.ini"), QSettings.Format.IniFormat)
        for key, value in (values or {}).items():
            settings.setValue(key, value)
        settings.sync()
        return settings

    def make_window(self, settings=None, area=BIG):
        """The program's start order: the constructor, show, then the
        deferred fit (main())."""
        self.area = list(area)
        for patcher in (patch.object(QProcess, "start"),
                        patch.object(gui.MainWindow, "available_area", lambda _self: tuple(self.area))):
            patcher.start()
            self.addCleanup(patcher.stop)
        window = gui.MainWindow(settings=settings) if settings is not None else gui.MainWindow()
        window.refresh_timer.stop()
        window.device_controller.lsblk_timeout_timer.stop()
        window.show()
        window.fit_window_to_screen()
        self.run_events()

        def dispose():
            if isValid(window):
                window.hide()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(dispose)
        return window

    @staticmethod
    def run_events():
        for _ in range(6):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            QApplication.processEvents()

    def close(self, window):
        self.assertTrue(window.close())
        self.run_events()

    @staticmethod
    def client(window):
        return window.size().toTuple()

    def test_a_the_size_is_saved_and_restored(self):
        settings = self.settings()
        first = self.make_window(settings)
        first.resize(1000, 700)
        self.run_events()
        self.close(first)
        self.assertEqual((int(settings.value("window/width")), int(settings.value("window/height"))), (1000, 700))
        self.assertEqual(str(settings.value("window/maximized")).lower(), "false")
        second = self.make_window(settings)
        # After the deferred fit too (H14).
        self.assertEqual(self.client(second), (1000, 700))
        self.assertFalse(second.isMaximized())

    def test_b_the_maximized_state_is_saved_with_the_normal_size(self):
        settings = self.settings()
        first = self.make_window(settings)
        first.resize(900, 650)
        self.run_events()
        first.showMaximized()
        self.run_events()
        self.assertTrue(first.isMaximized())
        self.close(first)
        self.assertEqual((int(settings.value("window/width")), int(settings.value("window/height"))), (900, 650))
        self.assertEqual(str(settings.value("window/maximized")).lower(), "true")
        second = self.make_window(settings)
        # Maximized after the deferred fit; its normal size is the saved one.
        self.assertTrue(second.windowState() & Qt.WindowState.WindowMaximized)
        self.assertEqual(second.normalGeometry().size().toTuple(), (900, 650))

    def test_c_a_saved_size_larger_than_the_work_area_is_limited(self):
        settings = self.settings({"window/width": 1800, "window/height": 1100, "window/maximized": False})
        window = self.make_window(settings, area=SMALL)
        frame_width, frame_height = window.frame_extra()
        margin = ui_helpers.WORK_AREA_MARGIN
        self.assertEqual(self.client(window), (1024 - margin - frame_width, 600 - margin - frame_height))

    def test_d_wrong_or_missing_values_give_the_fixed_start_size(self):
        start = ui_helpers.START_CLIENT_SIZE
        cases = {
            "missing": {},
            "only the width": {"window/width": 1000},
            "text": {"window/width": "abc", "window/height": "700"},
            "negative": {"window/width": -5, "window/height": 700},
            "zero": {"window/width": 0, "window/height": 0},
            "huge": {"window/width": 99999, "window/height": 700},
            "fraction": {"window/width": "1000.5", "window/height": "700"},
            "empty": {"window/width": "", "window/height": ""},
        }
        for name, values in cases.items():
            with self.subTest(case=name):
                window = self.make_window(self.settings(values))
                self.assertEqual(self.client(window), start)
                self.assertFalse(window.isMaximized())
        window = self.make_window(self.settings({"window/maximized": "maybe"}))
        self.assertFalse(window.isMaximized())

    def test_e_the_start_size_is_at_least_the_measured_minimum(self):
        settings = self.settings({"window/width": 300, "window/height": 200})
        window = self.make_window(settings)
        self.assertEqual(self.client(window), window.minimum_client_size())
        self.assertEqual(window.minimum_client_size(), window.measured_minimum())

    def test_f_the_theme_key_and_other_keys_are_kept(self):
        settings = self.settings({theme.SETTINGS_KEY: "dark", "other/key": "kept"})
        window = self.make_window(settings)
        window.resize(950, 640)
        self.run_events()
        self.close(window)
        self.assertEqual(settings.value(theme.SETTINGS_KEY), "dark")
        self.assertEqual(settings.value("other/key"), "kept")
        theme_group = theme.SETTINGS_KEY.split("/")[0]
        self.assertEqual(sorted(settings.childGroups()), sorted([theme_group, "other", "window"]))
        self.assertEqual(sorted(settings.allKeys()), sorted([theme.SETTINGS_KEY, "other/key", "window/height",
                                                             "window/maximized", "window/width"]))

    def test_g_windows_without_settings_neither_read_nor_save(self):
        # H13: two windows one after the other in one process are independent;
        # the default settings file (the theme's) gets no window size.
        first = self.make_window()
        first.resize(1000, 700)
        self.run_events()
        self.close(first)
        second = self.make_window()
        self.assertEqual(self.client(second), ui_helpers.START_CLIENT_SIZE)
        self.assertEqual(theme.open_settings().childGroups().count("window"), 0)

    def test_h_no_save_while_an_operation_runs(self):
        settings = self.settings()
        window = self.make_window(settings)
        window.resize(1000, 700)
        self.run_events()
        window.operation_controller.process = object()
        asked = []
        # The user answers "continue" (an attribute of this window, not a patch).
        window.confirm = lambda *args: asked.append(args) or False
        self.assertFalse(window.close())
        self.assertEqual(len(asked), 1)
        window.operation_controller.process = None
        self.assertIsNone(settings.value("window/width"))

    def test_i_big_small_big_keeps_a_usable_size_inside_the_screen(self):
        # Saved on a large screen, started on a small one, then the large
        # work area comes back: never larger than the work area, never below
        # the minimum, and the frame inside the work area (only the size is
        # saved, not the position).
        settings = self.settings()
        first = self.make_window(settings, area=BIG)
        first.resize(1800, 1200)
        self.run_events()
        self.close(first)
        window = self.make_window(settings, area=SMALL)
        for area in (SMALL, BIG, SMALL, BIG):
            with self.subTest(area=area):
                self.area[:] = area
                window.adapt_to_screen()
                self.run_events()
                frame = window.frameGeometry()
                self.assertTrue(QRect(*area).contains(frame), msg=(frame, area))
                width, height = self.client(window)
                minimum = window.minimum_client_size()
                self.assertGreaterEqual((width, height), minimum)
                self.assertGreaterEqual(width, minimum[0])
                self.assertGreaterEqual(height, minimum[1])

    def test_j_main_gives_the_window_the_themes_settings_file(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        main = source[source.index("def main() -> int:"):]
        self.assertIn("MainWindow(theme_controller, settings=theme_controller.settings)", main)

    def test_k_saved_size_parsing(self):
        valid = ui_helpers.saved_window_size
        self.assertEqual(valid("1000", "700"), (1000, 700))
        self.assertEqual(valid(1000, 700), (1000, 700))
        for width, height in ((None, 700), ("abc", 700), (0, 700), (-1, 700), (1000.5, 700), ("1000.5", 700),
                              (ui_helpers.SAVED_SIZE_MAX + 1, 700), (ui_helpers.SAVED_SIZE_MIN - 1, 700),
                              (True, 700), ("", "")):
            with self.subTest(width=width, height=height):
                self.assertIsNone(valid(width, height))
        self.assertTrue(ui_helpers.saved_maximized("true"))
        self.assertTrue(ui_helpers.saved_maximized(True))
        for value in ("false", False, None, "maybe", "", "1"):
            with self.subTest(maximized=value):
                self.assertFalse(ui_helpers.saved_maximized(value))


if __name__ == "__main__":
    unittest.main()
