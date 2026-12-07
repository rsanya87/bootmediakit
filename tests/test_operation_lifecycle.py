"""The life of a write operation (T4 characterization) and the B1 contract (T4-fix).

Written before the operation code moved out of the main window, and kept
byte for byte unchanged by the move: the same file was green on the released
code (the base of the split, docs/history/), before and after T4. The
T4-fix changed it on purpose, in two places only: the window is busy exactly
while an operation's process exists (the released code never set the busy
flag, B1), and OperationContractTests holds the fix: no Start button and no
second worker during an operation. Both fail on the released code. A
harmless fake worker (a Python child that echoes every stdin line to its
stderr) stands in for pkexec and the worker; the production code only builds
the QProcess (QProcess.start is patched), and the test starts it.
The tests wait by spinning the event loop until a condition holds, never by
sleeping; a late signal is delivered through the event queue; SIGINT is a
real signal to the installed handler. After every round of the event loop
the combinations the state map calls impossible are checked.

Some ends are recorded as they are, though a later fix may change them
(docs/progress.md, deferred): a repeated finished runs the end again (B2) and
a late FailedToStart overwrites the status line (B3). Cancel then
FailedToStart left the button at "Megszakítás folyamatban…" (B5); T12 fixed
it, and test_cancel_before_failed_to_start now holds the fix.

Proof level: offscreen Qt with a real child process and real signals; no
root, no pkexec, no device.
"""

import importlib
import json
import os
import shutil
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="bmk-test-config-"))
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QCoreApplication, QDeadlineTimer, QEvent, QEventLoop, QObject, QProcess, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import app as gui  # noqa: E402

REAL_START = QProcess.start  # taken before any patch

FAKE_WORKER = r"""
import json, sys
mode = sys.argv[1]
def emit(**event):
    print(json.dumps(event), flush=True)
def started():
    emit(message="fake started", percent=1, worker_started=True, target_modified=False)
def read_line():
    line = sys.stdin.readline()
    sys.stderr.write("fake-stdin: " + (line.strip() or "<eof>") + "\n"); sys.stderr.flush()
    return line.strip()
if mode == "pending":        # pkexec still authenticating: nothing before stdin
    line = read_line()
    started()
    if line == "cancel":
        emit(message="fake cancelled", error="cancelled", cancelled=True, target_modified=False); sys.exit(130)
    sys.exit(1)
if mode == "running":
    started()
    line = read_line()
    if line == "cancel":
        emit(message="fake cancelled", error="cancelled", cancelled=True, target_modified=True); sys.exit(130)
    sys.exit(1)
if mode == "finishing":      # past the last cancel point: ends with success
    started()
    emit(message="fake done", percent=100, target_modified=True)
    read_line(); read_line()
    sys.exit(0)
if mode == "failing":        # a regular closing error, then exit 1
    started()
    emit(message="fake failed", error="boom", target_modified=False)
    sys.exit(1)
"""

DEVICE = {
    "path": "/dev/sdz", "size": 16 * 1024**3, "model": "Test", "serial": "S1", "wwn": "", "tran": "usb",
    "rm": True, "maj_min": "8:240", "diskseq": "9", "by_id": "/dev/disk/by-id/usb-Test_S1-0:0",
    "partitions": [], "mounts": [],
}


# Tree-independent access: the drive handling moved to window.device_controller
# (T3b), the operation to window.operation_controller (T4), the texts to
# bmk_gui.texts (T2) and the wrapper constant to bmk_gui.operation_controller
# (T4). Each helper falls back to where the released code kept it, so this
# file runs unchanged on the released code and on every later tree: the
# proof that the move did not change the operation's life.


def drives(window):
    return getattr(window, "device_controller", window)


def operation(window):
    return getattr(window, "operation_controller", window)


def gui_text(msg_id):
    try:
        texts = importlib.import_module("bmk_gui.texts")
    except ImportError:
        texts = gui
    return texts.gui_text(msg_id)


def wrapper_owner():
    try:
        return importlib.import_module("bmk_gui.operation_controller")
    except ImportError:
        return gui


class CloseCounter(QObject):
    def __init__(self):
        super().__init__()
        self.count = 0

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Close:
            self.count += 1
        return False


class OperationHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.dialogs = []
        for name in ("critical", "information", "warning"):
            patcher = patch.object(QMessageBox, name, staticmethod(
                lambda *a, _n=name, **k: self.dialogs.append((_n, a[1]))))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.confirms = []
        patcher = patch.object(gui.MainWindow, "confirm", lambda _w, title, *a: self.confirms.append(title) or True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.started = []
        patcher = patch.object(QProcess, "start", lambda proc, *a, **k: self.started.append(proc))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = gui.MainWindow()
        self.window.refresh_timer.stop()
        drives(self.window).lsblk_timeout_timer.stop()
        self.refreshes = []
        self.window.refresh_devices = lambda *a, **k: self.refreshes.append(k)
        self.closes = CloseCounter()
        self.window.installEventFilter(self.closes)
        self.window.show()
        self.addCleanup(self.cleanup_window)
        self.beat = QTimer()
        self.beat.start(10)
        self.addCleanup(self.beat.stop)
        handle, image = tempfile.mkstemp(suffix=".img")
        os.write(handle, b"\0" * 4096)
        os.close(handle)
        self.addCleanup(os.unlink, image)
        handle, wrapper = tempfile.mkstemp(prefix="bootmediakit-worker-")
        os.close(handle)
        self.addCleanup(os.unlink, wrapper)
        self.wrapper = Path(wrapper)
        self.window.select_mode("raw")
        self.window.iso_edit.setText(image)
        drives(self.window).current_device = dict(DEVICE)
        self.children = []
        self.started.clear()  # the constructor's lsblk query

    def cleanup_window(self):
        for proc in self.children:
            if proc.state() != QProcess.ProcessState.NotRunning:
                proc.kill()
                proc.waitForFinished(5000)
        self.window.removeEventFilter(self.closes)
        self.window.hide()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    # -- helpers ---------------------------------------------------------------

    def spin_until(self, condition, what, ms=15000):
        deadline = QDeadlineTimer(ms)
        self.check_combination()
        while not condition():
            if deadline.hasExpired():
                self.fail(f"timeout waiting for {what}")
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.WaitForMoreEvents)
            self.check_combination()

    def check_combination(self):
        """The combinations the state map calls impossible, from real events."""
        s = self.state()
        cancel_requested = self.window.cancel_button.text() == "Megszakítás folyamatban…"
        impossible = {
            "handled without request": s["interrupt_handled"] and not s["interrupt_requested"],
            "clock without process": s["elapsed_timer"] and not s["process"],
            "busy without an operation, or an operation without busy": s["busy"] != s["process"],
            "closing without cancel request": s["close_after"] and s["process"] and not cancel_requested,
            "cancelled without closing event": s["cancelled"] and not s["final_event"],
        }
        self.assertEqual([k for k, v in impossible.items() if v], [], msg=str(s))

    def spin_queue(self):
        """Run what is queued now (and what that queues at once)."""
        done = []
        QTimer.singleShot(0, lambda: QTimer.singleShot(0, lambda: done.append(True)))
        self.spin_until(lambda: done, "queued events")

    def start(self, mode, program=None):
        with patch.object(wrapper_owner(), "PRIVILEGED_WRAPPER", self.wrapper), patch.object(
            shutil, "which", return_value="/usr/bin/pkexec"
        ):
            self.window.start_operation()
        proc = operation(self.window).process
        self.assertIsNotNone(proc)
        self.assertIs(self.started.pop(), proc)
        self.assertEqual(self.started, [])
        self.assertEqual(proc.program(), "/usr/bin/pkexec")
        self.assertEqual(proc.arguments()[0], str(self.wrapper))
        proc.setProgram(program or sys.executable)
        proc.setArguments(["-I", "-c", FAKE_WORKER, mode])
        self.children.append(proc)
        REAL_START(proc)
        return proc

    def state(self):
        op = operation(self.window)
        return {
            "process": op.process is not None,
            "worker_started": op._worker_started,
            "close_after": op._close_after_operation,
            "interrupt_requested": op._interrupt_requested,
            "interrupt_handled": op._interrupt_handled,
            "final_event": op._final_event_received,
            "cancelled": op._operation_cancelled,
            "busy": self.window._busy,
            "elapsed_timer": operation(self.window).elapsed_timer.isActive(),
            "refresh_timer": self.window.refresh_timer.isActive(),
        }

    def log(self):
        return self.window.log.toPlainText()

    def finished(self):
        return operation(self.window).process is None

    # -- cases -------------------------------------------------------------------

    def run_to_end(self, mode="running"):
        proc = self.start(mode)
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        if mode == "running":
            self.window.cancel_operation()
        self.spin_until(self.finished, "the end of the operation")
        self.spin_queue()
        return proc

    def observe(self):
        return {"status": self.window.status_label.text(), "log": self.log(),
                "dialogs": list(self.dialogs), "refreshes": len(self.refreshes), "closes": self.closes.count,
                "last": operation(self.window)._last_target_state, "process": operation(self.window).process}

    def late(self, proc, emit):
        """Deliver a signal of the ended process through the event queue."""
        before = self.observe()
        QTimer.singleShot(0, emit)
        self.spin_queue()
        return before, self.observe()

    def install_sigint(self, poll=True):
        previous = signal.getsignal(signal.SIGINT)
        self.addCleanup(signal.signal, signal.SIGINT, previous)
        timer = gui.install_terminal_interrupt_handler(self.window)
        self.addCleanup(timer.stop)
        if not poll:
            timer.stop()
        return timer


class OperationCharacterizationTests(OperationHarness):
    def test_quick_start_then_cancel(self):
        proc = self.start("pending")
        self.assertEqual(proc.state(), QProcess.ProcessState.Starting)
        self.window.cancel_operation()  # before the child has even started
        self.assertEqual(self.confirms, ["Végleges megerősítés szükséges", "Művelet megszakítása"])
        self.assertFalse(self.window.cancel_button.isEnabled())
        self.assertEqual(self.window.cancel_button.text(), "Megszakítás folyamatban…")
        self.assertEqual(self.window.status_label.text(), gui_text("gui.cancel.pending_authentication"))
        self.assertIn(gui_text("gui.cancel.before_authentication"), self.log())
        self.assertEqual(self.state()["close_after"], False)
        self.spin_until(self.finished, "the end of the operation")
        self.assertEqual(self.log().count("fake-stdin: cancel"), 1)
        self.assertEqual(proc.exitCode(), 130)
        self.assertEqual(operation(self.window)._last_target_state, "not_modified")
        self.assertEqual(self.window.status_label.text(), "A művelet biztonságosan megszakítva.")
        self.assertEqual(self.dialogs, [])
        self.assertEqual(self.window.cancel_button.text(), "Megszakítás")
        self.assertFalse(self.window.cancel_button.isEnabled())
        self.assertTrue(self.window.start_button.isEnabled())
        self.assertEqual(self.refreshes, [{"preserve_selection": True, "quiet": True}])
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.closes.count, 0)

    def test_double_cancel_by_call(self):
        """A second programmatic cancel asks again; the worker gets one line."""
        self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        self.window.cancel_operation()
        self.window.cancel_operation()
        self.assertEqual(self.confirms, ["Végleges megerősítés szükséges", "Művelet megszakítása",
                                         "Művelet megszakítása"])
        self.spin_until(self.finished, "the end of the operation")
        self.assertEqual(self.log().count("fake-stdin: cancel"), 1)
        self.assertEqual(operation(self.window)._last_target_state, "modified")

    def test_double_cancel_by_button(self):
        """The button is off after the first request: the second click is lost."""
        self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        self.window.cancel_button.click()
        self.window.cancel_button.click()
        self.assertEqual(self.confirms, ["Végleges megerősítés szükséges", "Művelet megszakítása"])
        self.spin_until(self.finished, "the end of the operation")
        self.assertEqual(self.log().count("fake-stdin: cancel"), 1)

    def test_close_request_while_the_worker_finishes(self):
        proc = self.start("finishing")
        self.spin_until(lambda: self.window.progress.value() == 100, "the last event")
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.assertTrue(operation(self.window)._close_after_operation)
        self.window.close()  # asked again; the cancel line is not sent again
        self.assertEqual(self.confirms, ["Végleges megerősítés szükséges", "A BootMediaKit művelete még fut",
                                         "A BootMediaKit művelete még fut"])
        self.assertEqual(self.closes.count, 2)
        self.spin_until(self.finished, "the end of the operation")
        self.spin_queue()
        self.assertEqual(proc.exitCode(), 0)
        self.assertEqual(self.log().count("fake-stdin: cancel"), 1)
        self.assertEqual(operation(self.window)._last_target_state, "complete")
        self.assertIn("Kész. Biztonságosan eltávolíthatod az USB-meghajtót.", self.log())
        self.assertEqual(self.dialogs, [])  # no "Elkészült" while closing
        self.assertFalse(self.window.isVisible())
        self.assertEqual(self.closes.count, 3)

    def test_late_output_signals_change_nothing(self):
        proc = self.run_to_end()
        for name in ("readyReadStandardOutput", "readyReadStandardError"):
            with self.subTest(signal=name):
                before, after = self.late(proc, getattr(proc, name).emit)
                self.assertEqual(after, before)

    def test_late_finished_repeats_the_end(self):
        """Released behaviour: the ended process stays connected; a late finished runs the
        whole end again (characterization; see the plan, existing bug B2)."""
        proc = self.run_to_end("failing")
        self.assertEqual(self.dialogs, [("critical", "Sikertelen művelet")])
        before, after = self.late(proc, lambda: proc.finished.emit(proc.exitCode(), proc.exitStatus()))
        self.assertEqual(after["dialogs"], [("critical", "Sikertelen művelet")] * 2)
        self.assertEqual(after["refreshes"], before["refreshes"] + 1)
        self.assertEqual(after["log"].count("A háttérfolyamat kilépési kódja: 1"), 2)
        self.assertIsNone(after["process"])

    def test_late_failed_to_start_overwrites_the_status(self):
        """Released behaviour: a late errorOccurred(FailedToStart) still runs process_error."""
        self.run_to_end()
        proc = self.children[-1]
        before, after = self.late(proc, lambda: proc.errorOccurred.emit(QProcess.ProcessError.FailedToStart))
        self.assertEqual(before["status"], "A művelet biztonságosan megszakítva.")
        self.assertEqual(after["status"], "A háttérfolyamat nem indult el; a célmeghajtóhoz nem nyúltunk.")
        self.assertEqual(after["last"], "modified")

    def test_operation_finished_twice(self):
        """Released behaviour: a second call is a second end (log, refresh, dialog)."""
        proc = self.run_to_end("running")
        before = self.observe()
        operation(self.window).operation_finished(proc.exitCode(), proc.exitStatus())
        after = self.observe()
        self.assertEqual(after["log"].count("A célmeghajtó részleges állapotban maradhat."), 2)
        self.assertEqual(after["refreshes"], before["refreshes"] + 1)
        self.assertEqual(after["dialogs"], [])  # the cancelled end has no dialog
        self.assertEqual(after["last"], "modified")

    def test_sigint_without_an_operation(self):
        self.install_sigint()
        signal.raise_signal(signal.SIGINT)
        self.spin_until(lambda: not self.window.isVisible(), "the window to close")
        self.assertTrue(operation(self.window)._interrupt_handled)
        self.assertFalse(operation(self.window)._interrupted_operation)
        self.assertIsNone(operation(self.window).terminal_interrupt_summary())
        self.assertEqual(self.closes.count, 1)
        self.assertEqual(self.confirms, [])

    def test_sigint_during_an_operation(self):
        self.install_sigint()
        self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        signal.raise_signal(signal.SIGINT)
        self.spin_until(lambda: not self.window.isVisible(), "the window to close")
        self.assertEqual(self.confirms, ["Végleges megerősítés szükséges"])  # no close question
        self.assertEqual(self.log().count("fake-stdin: cancel"), 1)
        self.assertEqual(self.dialogs, [])
        self.assertEqual(self.closes.count, 1)
        self.assertTrue(operation(self.window)._close_after_operation)
        self.assertEqual(operation(self.window).terminal_interrupt_summary(), gui_text("gui.interrupt.partial"))

    def test_sigint_then_the_worker_ends_before_the_poll(self):
        self.install_sigint(poll=False)
        proc = self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        signal.raise_signal(signal.SIGINT)
        proc.kill()  # the worker dies before the poll timer acts on the flag
        self.spin_until(self.finished, "the end of the operation")
        self.spin_queue()
        self.assertEqual(self.dialogs, [])
        self.assertFalse(self.window.isVisible())
        self.assertFalse(operation(self.window)._close_after_operation)
        self.assertTrue(operation(self.window)._interrupt_handled)
        self.assertEqual(operation(self.window).terminal_interrupt_summary(), gui_text("gui.interrupt.partial"))

    def test_failed_to_start(self):
        """FailedToStart arrives queued; finished never comes; no refresh."""
        proc = self.start("running", program="/nonexistent/bmk-test/pkexec")
        self.assertIsNotNone(operation(self.window).process)
        self.spin_until(self.finished, "process = None")
        self.spin_queue()
        self.assertEqual(self.window.status_label.text(),
                         "A háttérfolyamat nem indult el; a célmeghajtóhoz nem nyúltunk.")
        self.assertEqual(self.refreshes, [])
        self.assertEqual(operation(self.window)._last_target_state, "")
        self.assertTrue(self.window.isVisible())
        self.assertTrue(self.window.start_button.isEnabled())

    def test_failed_to_start_while_closing(self):
        self.start("running", program="/nonexistent/bmk-test/pkexec")
        self.window.close()  # before the queued error: closing is requested
        self.spin_until(self.finished, "process = None")
        self.spin_queue()
        self.assertFalse(self.window.isVisible())
        self.assertEqual(self.closes.count, 2)

    def test_cancel_before_failed_to_start(self):
        self.start("running", program="/nonexistent/bmk-test/pkexec")
        self.window.cancel_operation()
        self.spin_until(self.finished, "process = None")
        self.spin_queue()
        # B5, fixed (T12): the cancel button is reset as at every other end,
        # not left at "Megszakítás folyamatban…".
        self.assertEqual(self.window.cancel_button.text(), "Megszakítás")
        self.assertFalse(self.window.cancel_button.isEnabled())
        self.assertTrue(self.window.isVisible())
        # The next start offers the cancel button with its normal text.
        self.start("running")
        self.assertEqual(self.window.cancel_button.text(), "Megszakítás")
        self.assertTrue(self.window.cancel_button.isEnabled())


LATE_DISK = {"path": "/nonexistent/bmk-test/sdz", "name": "sdz", "type": "disk", "size": 16 * 1024**3,
             "model": "Test", "vendor": "", "serial": "S1", "wwn": None, "tran": "usb", "rm": True,
             "ro": False, "maj:min": "0:0", "children": []}


class OperationContractTests(OperationHarness):
    """B1 (T4-fix): an operation can never be joined by a second worker."""

    def answer_lsblk(self, delay=0.0):
        """Let the drive query's process run: a child that prints one disk."""
        lsblk = drives(self.window).lsblk_process
        lsblk.setProgram(sys.executable)
        lsblk.setArguments(["-I", "-c", "import sys, time; time.sleep(float(sys.argv[2])); print(sys.argv[1])",
                            json.dumps({"blockdevices": [LATE_DISK]}), str(delay)])
        self.children.append(lsblk)
        REAL_START(lsblk)
        return lsblk

    def test_contract_no_start_button_during_an_operation(self):
        """An lsblk reply that was in flight at the start arrives during the operation."""
        drv = drives(self.window)
        self.assertTrue(drv._lsblk_request_active)  # the constructor's query, never answered
        first = self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        self.assertFalse(self.window.start_button.isEnabled())
        lsblk = self.answer_lsblk()
        # Wait for the reply itself: the fix ends the request at the start.
        self.spin_until(lambda: lsblk.state() == QProcess.ProcessState.NotRunning, "the lsblk reply")
        self.spin_queue()
        self.assertIs(operation(self.window).process, first)
        self.assertFalse(self.window.start_button.isEnabled())

    def test_contract_start_does_not_replace_a_running_operation(self):
        """The controller's own guard: the button state is not the safety boundary."""
        first = self.start("running")
        self.spin_until(lambda: operation(self.window)._worker_started, "worker_started")
        before = self.observe()
        with patch.object(wrapper_owner(), "PRIVILEGED_WRAPPER", self.wrapper), patch.object(
            shutil, "which", return_value="/usr/bin/pkexec"
        ):
            operation(self.window).start("raw", Path(self.window.iso_edit.text()),
                                         dict(drives(self.window).current_device))
        self.assertIs(operation(self.window).process, first)
        self.assertEqual(self.started, [])
        self.assertEqual(first.state(), QProcess.ProcessState.Running)
        self.assertEqual(self.observe(), before)

    def test_contract_a_running_drive_query_ends_at_the_start(self):
        """A query running at the start is stopped; its end is no error and changes nothing."""
        drv = drives(self.window)
        lsblk = self.answer_lsblk(delay=30)
        self.spin_until(lambda: lsblk.state() == QProcess.ProcessState.Running, "the lsblk child")
        items = self.window.device_combo.count()
        self.start("running")
        self.assertFalse(drv.refresh_in_progress())
        self.assertFalse(self.window.refresh_timer.isActive())
        self.spin_until(lambda: lsblk.state() == QProcess.ProcessState.NotRunning, "the stopped lsblk")
        self.spin_queue()
        self.assertEqual(self.dialogs, [])
        self.assertNotIn("lsblk", self.log())
        self.assertEqual(self.window.device_combo.count(), items)
        self.assertFalse(self.window.start_button.isEnabled())


if __name__ == "__main__":
    unittest.main()
