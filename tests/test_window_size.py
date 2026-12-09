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
# The default settings file (theme.open_settings) of this module's windows is
# in a temporary folder of its own: run alone it does not read or check the
# user's real settings, and it does not depend on another test module having
# set this before it.
TEST_CONFIG_HOME = tempfile.mkdtemp(prefix="bmk-test-config-")
os.environ["XDG_CONFIG_HOME"] = TEST_CONFIG_HOME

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

    def make_window(self, settings=None, area=BIG, window_class=None):
        """The program's start order: the constructor, show, then the
        deferred fit (main()). ``window_class``: a subclass of the program's
        window (default: the program's window)."""
        self.area = list(area)
        for patcher in (patch.object(QProcess, "start"),
                        patch.object(gui.MainWindow, "available_area", lambda _self: tuple(self.area))):
            patcher.start()
            self.addCleanup(patcher.stop)
        window_class = window_class or gui.MainWindow
        window = window_class(settings=settings) if settings is not None else window_class()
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

    def test_l_the_default_settings_file_is_a_temporary_one(self):
        # H13: the default settings file is this module's own, never the
        # user's (the maintainer's real [window] group made test_g fail when
        # this module ran alone).
        self.assertEqual(os.environ.get("XDG_CONFIG_HOME"), TEST_CONFIG_HOME)
        path = Path(theme.open_settings().fileName()).resolve()
        self.assertTrue(path.is_relative_to(Path(TEST_CONFIG_HOME).resolve()), msg=str(path))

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


class MaximizedNormalSizeTests(unittest.TestCase):
    """The normal size under a maximized window (T9, H14; the maintainer's R1
    on KDE Plasma Wayland, 2026-12-09: after a maximized close and start,
    restoring gave almost the maximized size, not the saved normal size).

    The window keeps its last normal size itself. A maximize by the window
    manager (double click on the title bar) does not go through
    QWidget.setWindowState: offscreen it is emulated with
    QWindow.setWindowStates, which gives the resize with the maximized size
    before the state change (measured offscreen; the order on Wayland is
    not verified). Then QWidget.normalGeometry() is the maximized geometry.
    """

    NORMAL = (900, 650)
    # The helpers of WindowSizeTests (its tests are not inherited).
    setUpClass = classmethod(WindowSizeTests.setUpClass.__func__)
    settings = WindowSizeTests.settings
    make_window = WindowSizeTests.make_window
    run_events = staticmethod(WindowSizeTests.run_events)
    close = WindowSizeTests.close
    client = staticmethod(WindowSizeTests.client)

    def maximize(self, window, how):
        if how == "window manager":
            window.windowHandle().setWindowStates(Qt.WindowState.WindowMaximized)
        else:
            window.showMaximized()
        self.run_events()
        self.assertTrue(window.isMaximized())

    def restore(self, window, how):
        if how == "window manager":
            window.windowHandle().setWindowStates(Qt.WindowState.WindowNoState)
        else:
            window.showNormal()
        self.run_events()
        self.assertFalse(window.isMaximized())

    def saved(self, settings):
        return int(settings.value("window/width")), int(settings.value("window/height"))

    def normal_window(self, settings):
        window = self.make_window(settings)
        window.resize(*self.NORMAL)
        self.run_events()
        self.assertEqual(self.client(window), self.NORMAL)
        return window

    def test_a_a_maximized_close_saves_the_normal_size(self):
        for how in ("window manager", "program"):
            with self.subTest(maximized_by=how):
                settings = self.settings()
                window = self.normal_window(settings)
                self.maximize(window, how)
                self.assertNotEqual(self.client(window), self.NORMAL)
                self.close(window)
                self.assertEqual(self.saved(settings), self.NORMAL)
                self.assertEqual(str(settings.value("window/maximized")).lower(), "true")

    def test_b_after_a_maximized_start_restoring_gives_the_saved_normal_size(self):
        for maximized_by in ("window manager", "program"):
            for restored_by in ("window manager", "program"):
                with self.subTest(maximized_by=maximized_by, restored_by=restored_by):
                    settings = self.settings()
                    first = self.normal_window(settings)
                    self.maximize(first, maximized_by)
                    self.close(first)
                    second = self.make_window(settings)
                    self.assertTrue(second.isMaximized())
                    self.restore(second, restored_by)
                    self.assertEqual(self.client(second), self.NORMAL)
                    # Closed again after the restore: the same normal size.
                    self.close(second)
                    self.assertEqual(self.saved(settings), self.NORMAL)
                    self.assertEqual(str(settings.value("window/maximized")).lower(), "false")

    def test_d_a_maximized_start_sets_the_normal_size_before_it_maximizes(self):
        # The start order (H14): the saved normal size first, then the
        # maximize, and no resize after it; the normal size is the saved one.
        calls = []

        class Recording(gui.MainWindow):
            def resize(self, *args):  # noqa: N802 - Qt naming
                size = args[0].toTuple() if len(args) == 1 else tuple(args)
                calls.append(("resize", size, self.isMaximized()))
                super().resize(*args)

            def showMaximized(self):  # noqa: N802 - Qt naming
                calls.append(("showMaximized", self.size().toTuple(), self.isMaximized()))
                super().showMaximized()

        settings = self.settings({"window/width": self.NORMAL[0], "window/height": self.NORMAL[1],
                                  "window/maximized": True})
        window = self.make_window(settings, window_class=Recording)
        self.assertTrue(window.isMaximized())
        names = [name for name, _size, _maximized in calls]
        self.assertEqual(names.count("showMaximized"), 1, msg=calls)
        maximize = names.index("showMaximized")
        self.assertGreater(maximize, 0, msg=calls)
        self.assertEqual(calls[maximize - 1], ("resize", self.NORMAL, False), msg=calls)
        self.assertEqual(calls[maximize], ("showMaximized", self.NORMAL, False), msg=calls)
        self.assertNotIn("resize", names[maximize + 1:], msg=calls)
        self.assertEqual(window.normalGeometry().size().toTuple(), self.NORMAL)
        self.close(window)
        self.assertEqual(self.saved(settings), self.NORMAL)

    def test_c_maximize_and_restore_twice_keeps_the_normal_size(self):
        for how in ("window manager", "program"):
            with self.subTest(how=how):
                settings = self.settings()
                window = self.normal_window(settings)
                for _ in range(2):
                    self.maximize(window, how)
                    self.restore(window, how)
                    self.assertEqual(self.client(window), self.NORMAL)
                self.maximize(window, how)
                self.close(window)
                self.assertEqual(self.saved(settings), self.NORMAL)
                second = self.make_window(settings)
                self.restore(second, how)
                self.assertEqual(self.client(second), self.NORMAL)


if __name__ == "__main__":
    unittest.main()
