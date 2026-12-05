"""The worker process handling controller (T4, bmk_gui/operation_controller.py).

Most tests use a fake host instead of MainWindow: the controller reaches the
window only through the OperationHost methods, so a fake one records them.
No real process starts: QProcess.start is patched or the process is never
started. The last class checks the signal wiring and the ownership on the
real window.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="bmk-test-config-"))

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEvent, QObject, QProcess, SIGNAL  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QComboBox, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QWidget,
)
from shiboken6 import isValid  # noqa: E402

import app as gui  # noqa: E402
from bmk_gui import operation_controller, texts, widgets  # noqa: E402

NORMAL = QProcess.ExitStatus.NormalExit
SIGNALS = (
    ("process", "readyReadStandardOutput()"),
    ("process", "readyReadStandardError()"),
    ("process", "finished(int,QProcess::ExitStatus)"),
    ("process", "errorOccurred(QProcess::ProcessError)"),
    ("elapsed_timer", "timeout()"),
)
SLOTS = ("read_stdout", "read_stderr", "operation_finished", "process_error", "update_elapsed_display",
         "poll_terminal_interrupt", "_send_cancel_request", "close_after_cancel", "handle_worker_line")
DEVICE = {
    "path": "/dev/sdz", "size": 16 * 1024**3, "model": "Test", "serial": "S1", "wwn": "", "tran": "usb",
    "rm": True, "maj_min": "8:240", "diskseq": "9", "by_id": "/dev/disk/by-id/usb-Test_S1-0:0",
    "partitions": [], "mounts": [],
}


class FakeHost(QWidget):
    """Records the OperationHost calls; can raise in one of them."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple] = []
        self.raise_in = ""
        self.answer = True

    def _record(self, *call) -> None:
        self.calls.append(call)
        if call[0] == self.raise_in:
            raise RuntimeError(f"raised in host.{call[0]}")

    def append_log(self, text: str) -> None:
        self._record("append_log", text)

    def set_status_state(self, state: str) -> None:
        self._record("set_status_state", state)

    def set_busy(self, busy: bool) -> None:
        self._record("set_busy", busy)

    def confirm(self, title: str, text: str, accept_text: str, reject_text: str) -> bool:
        self._record("confirm", title)
        return self.answer

    def refresh_devices(self, preserve_selection: bool = False, quiet: bool = False) -> None:
        self._record("refresh_devices", preserve_selection, quiet)

    def close(self) -> bool:
        self._record("close")
        return True


class FakeDrives(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.forgotten = 0

    def forget_notice(self) -> None:
        self.forgotten += 1


class OperationControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        start = patch.object(QProcess, "start")
        self.start = start.start()
        self.addCleanup(start.stop)
        self.host = FakeHost()
        self.drives = FakeDrives()
        host = self.host
        self.op = operation_controller.OperationController(
            host,
            status_label=QLabel(host), progress=QProgressBar(host), log=widgets.LogView(host),
            cancel_button=QPushButton(host), start_button=QPushButton(host), refresh_button=QPushButton(host),
            browse_button=QPushButton(host), device_combo=QComboBox(host),
            raw_button=widgets.WrappingButton("raw", host), windows_button=widgets.WrappingButton("win", host),
            boot_mode_combo=QComboBox(host), iso_edit=QLineEdit(host), elapsed_label=QLabel(host),
            verify_checkbox=widgets.WrappingCheckBox("verify", host), device_controller=self.drives,
        )
        self.dialogs = []
        for name in ("critical", "information", "warning"):
            patcher = patch.object(QMessageBox, name, staticmethod(
                lambda parent, title, *_a, _n=name: self.host.calls.append((_n, parent is self.host, title))))
            patcher.start()
            self.addCleanup(patcher.stop)

        def dispose():
            if isValid(self.host):
                self.op.elapsed_timer.stop()
                self.host.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        self.addCleanup(dispose)

    def names(self):
        return [call[0] for call in self.host.calls]

    def end(self, exit_code, **state):
        self.op.process = QProcess(self.op)  # never started: no output to read
        for name, value in state.items():
            setattr(self.op, name, value)
        self.host.calls.clear()
        self.op.operation_finished(exit_code, NORMAL)

    def test_host_calls_in_order_at_a_successful_end(self):
        self.end(0, _worker_started=True)
        self.assertEqual(self.host.calls, [
            ("set_busy", False), ("set_status_state", "success"),
            ("append_log", "Kész. Biztonságosan eltávolíthatod az USB-meghajtót."),
            ("information", True, "Elkészült"), ("refresh_devices", True, True),
        ])
        self.assertIsNone(self.op.process)
        self.assertEqual(self.op._last_target_state, "complete")

    def test_host_calls_in_order_at_a_cancelled_end(self):
        self.end(130, _worker_started=True, _operation_cancelled=True, _final_event_received=True)
        self.assertEqual(self.host.calls, [
            ("set_busy", False), ("set_status_state", "warning"),
            ("append_log", "A megszakítás a célmeghajtó módosítása előtt történt; a lemez tartalmához nem nyúltunk."),
            ("refresh_devices", True, True),
        ])
        self.assertEqual(self.op._last_target_state, "not_modified")

    def test_host_calls_in_order_at_a_failed_end(self):
        self.end(1, _worker_started=True, _final_event_received=True, _target_modified=True)
        self.assertEqual(self.host.calls, [
            ("set_busy", False), ("set_status_state", "error"),
            ("append_log", "A háttérfolyamat kilépési kódja: 1"),
            ("critical", True, "Sikertelen művelet"), ("refresh_devices", True, True),
        ])
        self.assertEqual(self.op._last_target_state, "modified")

    def test_a_failed_end_while_closing_closes_without_a_dialog(self):
        self.end(1, _worker_started=True, _final_event_received=True, _close_after_operation=True)
        self.assertEqual(self.names(), ["set_busy", "set_status_state", "append_log", "refresh_devices", "close"])

    def test_an_exception_in_the_host_reaches_the_caller(self):
        self.host.raise_in = "set_busy"
        with self.assertRaisesRegex(RuntimeError, "raised in host.set_busy"):
            self.end(0, _worker_started=True)
        self.assertEqual(self.names(), ["set_busy"])

    def test_close_after_cancel_twice_sends_one_line(self):
        self.op.process = MagicMock()
        self.op._worker_started = True
        self.op.close_after_cancel()
        self.op.close_after_cancel()
        self.op.process.write.assert_called_once_with(b"cancel\n")
        self.op.process.closeWriteChannel.assert_called_once_with()
        self.assertTrue(self.op._close_after_operation)

    def test_close_requested_asks_and_cancels_only_if_accepted(self):
        self.op.process = MagicMock()
        self.host.answer = False
        self.op.close_requested()
        self.op.process.write.assert_not_called()
        self.assertFalse(self.op._close_after_operation)
        self.host.answer = True
        self.op.close_requested()
        self.op.process.write.assert_called_once_with(b"cancel\n")
        self.assertEqual(self.host.calls, [("confirm", "A BootMediaKit művelete még fut")] * 2
                         + [("append_log", texts.gui_text("gui.cancel.before_authentication"))])

    def test_start_builds_the_privileged_process(self):
        handle, wrapper = tempfile.mkstemp(prefix="bootmediakit-worker-")
        os.close(handle)
        self.addCleanup(os.unlink, wrapper)
        with patch.object(operation_controller, "PRIVILEGED_WRAPPER", Path(wrapper)), \
                patch.object(shutil, "which", return_value="/usr/bin/pkexec"):
            self.op.start("raw", Path(wrapper), dict(DEVICE))
        process = self.op.process
        self.start.assert_called_once_with()
        self.assertIs(process.parent(), self.op)
        self.assertEqual(process.program(), "/usr/bin/pkexec")
        self.assertEqual(process.arguments()[:5], [wrapper, "raw", str(Path(wrapper).resolve()), DEVICE["by_id"], "0"])
        self.assertEqual(self.host.calls, [("set_status_state", "progress"), ("set_busy", True)])
        self.assertEqual(self.drives.forgotten, 1)
        self.assertFalse(self.op.start_button.isEnabled())
        self.assertTrue(self.op.cancel_button.isEnabled())

    def test_start_with_a_running_process_does_nothing(self):
        """T4-fix (B1): a running operation's process is never replaced."""
        running = QProcess(self.op)
        self.op.process = running
        self.op.status_label.setText("running")
        self.op.log.appendPlainText("worker line")
        diag = self.op.diag_operation
        self.op.start_button.setEnabled(True)
        handle, wrapper = tempfile.mkstemp(prefix="bootmediakit-worker-")
        os.close(handle)
        self.addCleanup(os.unlink, wrapper)
        with patch.object(operation_controller, "PRIVILEGED_WRAPPER", Path(wrapper)), \
                patch.object(shutil, "which", return_value="/usr/bin/pkexec"):
            self.op.start("raw", Path(wrapper), dict(DEVICE))
        self.assertIs(self.op.process, running)
        self.start.assert_not_called()
        self.assertEqual(self.host.calls, [])
        self.assertEqual(self.drives.forgotten, 0)
        self.assertEqual(self.op.status_label.text(), "running")
        self.assertIn("worker line", self.op.log.toPlainText())
        self.assertTrue(self.op.start_button.isEnabled())
        self.assertIs(self.op.diag_operation, diag)


class OperationControllerWiringTests(unittest.TestCase):
    """The operation signals on the real window: one receiver each, the controller's."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        start = patch.object(QProcess, "start")
        start.start()
        self.addCleanup(start.stop)
        # No grub lookup outside a patch (the constructor's GRUB check).
        with patch.object(gui, "bios_grub_available", return_value=True):
            self.window = gui.MainWindow()
        self.window.refresh_timer.stop()
        self.window.device_controller.lsblk_timeout_timer.stop()
        self.op = self.window.operation_controller
        for name in ("critical", "information", "warning"):
            patcher = patch.object(QMessageBox, name)
            patcher.start()
            self.addCleanup(patcher.stop)

        def dispose():
            if isValid(self.window):
                self.op.process = None
                self.window.refresh_timer.stop()
                self.window.device_controller.lsblk_timeout_timer.stop()
                self.op.elapsed_timer.stop()
                self.window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose)
        handle, image = tempfile.mkstemp(suffix=".img")
        os.write(handle, b"\0" * 4096)
        os.close(handle)
        self.addCleanup(os.unlink, image)
        handle, wrapper = tempfile.mkstemp(prefix="bootmediakit-worker-")
        os.close(handle)
        self.addCleanup(os.unlink, wrapper)
        self.window.select_mode("raw")
        self.window.iso_edit.setText(image)
        self.window.device_controller.current_device = dict(DEVICE)
        with patch.object(operation_controller, "PRIVILEGED_WRAPPER", Path(wrapper)), \
                patch.object(shutil, "which", return_value="/usr/bin/pkexec"), \
                patch.object(gui.MainWindow, "confirm", return_value=True):
            self.window.start_operation()
        self.assertIsNotNone(self.op.process)

    def test_each_operation_signal_has_exactly_one_receiver(self):
        for owner, signature in SIGNALS:
            with self.subTest(signal=f"{owner}.{signature}"):
                self.assertEqual(getattr(self.op, owner).receivers(SIGNAL(signature)), 1)

    def test_the_window_has_no_operation_slot(self):
        for name in SLOTS:
            with self.subTest(slot=name):
                self.assertFalse(hasattr(gui.MainWindow, name))
                self.assertTrue(callable(getattr(operation_controller.OperationController, name)))

    def test_the_process_and_the_timers_belong_to_the_controller(self):
        self.assertIs(self.op.parent(), self.window)
        self.assertIs(self.op.process.parent(), self.op)
        self.assertIs(self.op.elapsed_timer.parent(), self.op)
        timer = gui.install_terminal_interrupt_handler(self.window)
        self.addCleanup(timer.stop)
        self.assertIs(timer.parent(), self.op)
        self.assertEqual(timer.receivers(SIGNAL("timeout()")), 1)

    def test_emitting_each_signal_runs_the_controller_slot(self):
        op, process = self.op, self.op.process
        with patch.object(process, "readAllStandardOutput", return_value=b'{"message": "from the worker", "worker_started": true}\n'):
            process.readyReadStandardOutput.emit()
        self.assertEqual(self.window.status_label.text(), "from the worker", msg="-> read_stdout")
        with patch.object(process, "readAllStandardError", return_value=b"stderr line\n"):
            process.readyReadStandardError.emit()
        self.assertIn("stderr line", self.window.log.toPlainText(), msg="-> read_stderr")
        op.elapsed_label.setText("")
        op.elapsed_timer.timeout.emit()
        self.assertTrue(op.elapsed_label.text().startswith("Eltelt idő: "), msg="-> update_elapsed_display")
        process.errorOccurred.emit(QProcess.ProcessError.Crashed)
        self.assertIn("A háttérfolyamat indítási hibája", self.window.log.toPlainText(), msg="-> process_error")
        process.finished.emit(1, QProcess.ExitStatus.CrashExit)  # the end refreshes (QProcess.start is patched)
        self.assertIsNone(op.process, msg="-> operation_finished")
        self.assertEqual(op._last_target_state, "unknown")


if __name__ == "__main__":
    unittest.main()
