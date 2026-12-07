"""The drive handling controller (T3b, bmk_gui/device_controller.py).

Most tests use a fake host instead of MainWindow: the controller reaches the
window only through the DeviceHost methods, so a fake one records them. No
real process starts: QProcess.start is patched, and a running query is a
patched QProcess.state. The last class checks the signal wiring on the real
window.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent, QProcess, SIGNAL  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QMessageBox, QPushButton, QToolButton, QWidget  # noqa: E402
from shiboken6 import isValid  # noqa: E402

import app as gui  # noqa: E402
from bmk_gui import device_controller, devices, texts, widgets  # noqa: E402

RUNNING = QProcess.ProcessState.Running
SIGNALS = (
    ("lsblk_process", "finished(int,QProcess::ExitStatus)"),
    ("lsblk_process", "errorOccurred(QProcess::ProcessError)"),
    ("lsblk_timeout_timer", "timeout()"),
    ("device_combo", "currentIndexChanged(int)"),
    ("device_combo", "activated(int)"),
)
SLOTS = ("_lsblk_finished", "_lsblk_process_error", "_lsblk_timed_out", "device_changed", "device_chosen_by_user")


def usb_disk(serial: str = "TEST123") -> dict:
    return {
        "path": "/dev/sdx", "name": "/dev/sdx", "type": "disk", "size": 8 * 1024 ** 3,
        "model": "Stick", "vendor": "V", "serial": serial, "wwn": "", "tran": "usb",
        "rm": True, "ro": False, "maj:min": "8:16", "children": [],
    }


class FakeHost(QWidget):
    """Records the DeviceHost calls; can raise in one of them."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple] = []
        self.running = False
        self.raise_in = ""

    def _record(self, *call) -> None:
        self.calls.append(call)
        if call[0] == self.raise_in:
            raise RuntimeError(f"raised in host.{call[0]}")

    def operation_running(self) -> bool:
        self._record("operation_running")
        return self.running

    def append_log(self, text: str) -> None:
        self._record("append_log", text)

    def update_start_enabled(self) -> None:
        self._record("update_start_enabled")

    def show_device_status(self, text: str, state: str) -> None:
        self._record("show_device_status", text, state)

    def device_notice_layout_changed(self) -> None:
        self._record("device_notice_layout_changed")


class DeviceControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        start = patch.object(QProcess, "start")
        self.start = start.start()
        self.addCleanup(start.stop)
        identity = [patch.object(devices, "read_diskseq", return_value="17"),
                    patch.object(devices, "device_by_id", return_value="")]
        for patcher in identity:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.host = FakeHost()
        self.dc = device_controller.DeviceController(
            self.host,
            device_combo=QComboBox(self.host),
            device_detail=widgets.ElidedLabel("", self.host),
            device_hint=widgets.StatusLabel("", self.host),
            device_notice=widgets.WrappingLabel("", self.host),
            partition_info_label=QLabel(self.host),
            partition_info_button=QToolButton(self.host),
            refresh_button=QPushButton(self.host),
        )

        def dispose():
            if isValid(self.host):
                self.dc.lsblk_timeout_timer.stop()
                self.host.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(dispose)

    def names(self):
        return [call[0] for call in self.host.calls]

    def test_host_calls_in_order_when_the_drive_is_lost_and_reselected(self):
        self.dc._populate_devices([usb_disk()], None, True)
        selected = self.dc.current_device
        self.assertEqual(selected["path"], "/dev/sdx")
        self.host.calls.clear()

        self.dc._populate_devices([], selected, True)
        self.assertIsNone(self.dc.current_device)
        self.assertEqual(
            self.names(),
            ["update_start_enabled", "append_log", "device_notice_layout_changed", "operation_running",
             "show_device_status"],
        )
        self.assertEqual(self.host.calls[-1], ("show_device_status", texts.gui_text("gui.device.lost_status"), "warning"))
        self.host.calls.clear()

        self.dc._populate_devices([usb_disk()], None, True)
        self.assertEqual(self.dc.current_device["path"], "/dev/sdx")
        self.assertEqual(
            self.names(),
            ["update_start_enabled", "append_log", "device_notice_layout_changed", "operation_running",
             "show_device_status"],
        )
        self.assertEqual(self.host.calls[1], ("append_log", texts.gui_text("gui.device.reselected")))
        self.assertEqual(self.host.calls[-1], ("show_device_status", texts.gui_text("gui.device.reselected"), "idle"))

    def test_no_status_message_while_an_operation_runs(self):
        self.dc._populate_devices([usb_disk()], None, True)
        selected = self.dc.current_device
        self.host.running = True
        self.host.calls.clear()
        self.dc._populate_devices([], selected, True)
        self.assertEqual(self.names()[-1], "operation_running")
        self.assertNotIn("show_device_status", self.names())

    def test_an_exception_in_the_host_reaches_the_caller(self):
        # Direct calls, not signals: a slot's exception would be swallowed.
        self.host.raise_in = "update_start_enabled"
        with self.assertRaisesRegex(RuntimeError, "host.update_start_enabled"):
            self.dc.device_changed(-1)
        for name in ("append_log", "device_notice_layout_changed", "operation_running", "show_device_status"):
            with self.subTest(host_method=name):
                # A fresh start: no drive yet, then one appears and is selected.
                self.host.raise_in = ""
                self.dc._lost_device, self.dc._device_notice = None, ""
                self.dc._notice_layout_shown, self.dc._safe_device_count = False, 0
                self.dc._populate_devices([usb_disk()], None, True)
                selected = self.dc.current_device
                self.assertIsNotNone(selected)
                self.host.raise_in = name
                with self.assertRaisesRegex(RuntimeError, f"host.{name}"):
                    self.dc._populate_devices([], selected, True)

    def test_refresh_does_not_start_lsblk_while_a_query_runs(self):
        self.dc.refresh(preserve_selection=True, quiet=True)
        self.start.assert_called_once()
        self.assertEqual(self.start.call_args.args[0], "lsblk")
        self.assertTrue(self.dc.refresh_in_progress())
        self.assertTrue(self.dc.lsblk_timeout_timer.isActive())
        self.dc.refresh(preserve_selection=True, quiet=True)
        self.assertEqual(self.start.call_count, 1)

        self.dc._lsblk_request_active = False
        with patch.object(self.dc.lsblk_process, "state", return_value=RUNNING):
            self.dc.refresh()
        self.assertEqual(self.start.call_count, 1)

    def test_abort_refresh_stops_the_timer_and_the_process(self):
        with patch.object(self.dc.lsblk_process, "kill") as kill:
            self.dc.abort_refresh()  # nothing runs: nothing to stop
            kill.assert_not_called()
            self.dc.refresh()
            with patch.object(self.dc.lsblk_process, "state", return_value=RUNNING):
                self.dc.abort_refresh()
        kill.assert_called_once_with()
        self.assertFalse(self.dc.lsblk_timeout_timer.isActive())
        self.assertFalse(self.dc.refresh_in_progress())

    def test_shutdown_kills_and_reaps_a_running_query(self):
        self.dc.refresh()
        with patch.object(self.dc.lsblk_process, "state", return_value=RUNNING), \
                patch.object(self.dc.lsblk_process, "kill") as kill, \
                patch.object(self.dc.lsblk_process, "waitForFinished") as wait:
            self.dc.shutdown()
        kill.assert_called_once_with()
        wait.assert_called_once_with(1000)
        self.assertFalse(self.dc.lsblk_timeout_timer.isActive())
        self.assertEqual(self.start.call_count, 1)

    def test_shutdown_without_a_running_query_kills_nothing(self):
        with patch.object(self.dc.lsblk_process, "kill") as kill:
            self.dc.shutdown()
        kill.assert_not_called()

    def _late_signals(self, quiet: bool):
        """The signals of the killed query, in the measured order, then more."""
        self.dc.refresh(preserve_selection=True, quiet=quiet)
        self.host.calls.clear()
        with patch.object(QMessageBox, "warning") as warning:
            self.dc.lsblk_process.errorOccurred.emit(QProcess.ProcessError.Crashed)
            self.dc.lsblk_process.finished.emit(9, QProcess.ExitStatus.CrashExit)
            first = list(self.host.calls)
            warnings = warning.call_count
            parent = warning.call_args.args[0] if warning.called else None
            self.dc.lsblk_process.finished.emit(0, QProcess.ExitStatus.NormalExit)
            self.dc.lsblk_timeout_timer.timeout.emit()
            self.dc.lsblk_process.errorOccurred.emit(QProcess.ProcessError.Crashed)
            self.assertEqual(warning.call_count, warnings, msg="a later signal must not warn again")
        self.assertEqual(self.host.calls, first, msg="a later signal must not call the host")
        return first, warnings, parent

    def test_late_signals_of_a_killed_manual_query_warn_once(self):
        calls, warnings, parent = self._late_signals(quiet=False)
        self.assertEqual(warnings, 1)
        self.assertIs(parent, self.host)
        self.assertNotIn("append_log", [call[0] for call in calls])

    def test_late_signals_of_a_killed_silent_query_log_once(self):
        calls, warnings, _parent = self._late_signals(quiet=True)
        self.assertEqual(warnings, 0)
        self.assertEqual([call for call in calls if call[0] == "append_log"],
                         [("append_log", "Az lsblk parancs váratlanul leállt.")])


class DeviceControllerWiringTests(unittest.TestCase):
    """The five drive signals on the real window: one receiver each, the controller's."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        start = patch.object(QProcess, "start")
        start.start()
        self.addCleanup(start.stop)
        self.window = gui.MainWindow()
        self.dc = self.window.device_controller

        def dispose():
            if isValid(self.window):
                self.window.refresh_timer.stop()
                self.dc.lsblk_timeout_timer.stop()
                self.window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose)

    def test_each_drive_signal_has_exactly_one_receiver(self):
        for owner, signature in SIGNALS:
            with self.subTest(signal=f"{owner}.{signature}"):
                self.assertEqual(getattr(self.dc, owner).receivers(SIGNAL(signature)), 1)

    def test_the_window_has_no_drive_slot(self):
        for name in SLOTS:
            with self.subTest(slot=name):
                self.assertFalse(hasattr(gui.MainWindow, name))
                self.assertTrue(callable(getattr(device_controller.DeviceController, name)))

    def test_the_lsblk_process_and_timer_belong_to_the_controller(self):
        self.assertIs(self.dc.parent(), self.window)
        self.assertIs(self.dc.lsblk_process.parent(), self.dc)
        self.assertIs(self.dc.lsblk_timeout_timer.parent(), self.dc)
        self.assertIs(self.dc.device_combo, self.window.device_combo)

    def test_emitting_each_signal_runs_the_controller_slot(self):
        dc = self.dc
        dc._lsblk_request_active, dc._lsblk_quiet = True, True
        dc.lsblk_timeout_timer.timeout.emit()
        self.assertFalse(dc._lsblk_request_active, msg="timeout -> _lsblk_timed_out")
        self.assertIn("időtúllépéssel leállt", self.window.log.toPlainText())

        dc._lsblk_request_active = True
        dc.lsblk_process.errorOccurred.emit(QProcess.ProcessError.FailedToStart)
        self.assertFalse(dc._lsblk_request_active, msg="errorOccurred -> _lsblk_process_error")
        self.assertIn("nem indítható el", self.window.log.toPlainText())

        dc._lsblk_request_active = True
        dc._lsblk_devices = [{"stale": True}]
        with patch.object(dc.lsblk_process, "readAllStandardOutput", return_value=b'{"blockdevices": []}'), \
                patch.object(dc.lsblk_process, "readAllStandardError", return_value=b""):
            dc.lsblk_process.finished.emit(0, QProcess.ExitStatus.NormalExit)
        self.assertFalse(dc._lsblk_request_active, msg="finished -> _lsblk_finished")
        self.assertEqual(dc.lsblk_devices, [])

        dc.current_device = {"path": "/dev/sdx"}
        dc.device_combo.currentIndexChanged.emit(-1)
        self.assertIsNone(dc.current_device, msg="currentIndexChanged -> device_changed")

        dc._lost_device, dc._device_notice = {"key": None, "label": "x"}, "lost_no_id"
        dc.device_combo.activated.emit(0)
        self.assertIsNone(dc._lost_device, msg="activated -> device_chosen_by_user")
        self.assertEqual(dc._device_notice, "")


if __name__ == "__main__":
    unittest.main()
