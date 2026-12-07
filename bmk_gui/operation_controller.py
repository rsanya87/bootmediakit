"""The worker process of a write operation (T4, moved from app.py).

Starts the privileged worker through pkexec and the fixed wrapper, reads its
JSON events (docs/MESSAGES.md), cancels it cooperatively, closes the window
only after the worker has ended, handles Ctrl+C from the terminal, and says
what the GUI may say about the target at the end (fail-closed,
docs/INVARIANTS.md B3). The window checks the request and asks for the
confirmations; the controller owns the QProcess, the elapsed-time timer and
the terminal poll timer.

The controller reaches the window only by direct calls to the OperationHost
methods, not by signals of its own: with PySide6 an exception raised in a
slot connected on the same thread is printed and swallowed and never reaches
the code that emitted the signal (docs/LESSONS.md), so a signal would change
the error path. tests/test_module_boundaries.py keeps it that way.
"""

from __future__ import annotations

import json
import os
import shutil
from collections import deque
from pathlib import Path
from typing import Any, Protocol

from PySide6.QtCore import QElapsedTimer, QObject, QProcess, QTimer
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QWidget

import diagnostics
from bmk_gui import texts, widgets
from theme import tr
from ui_helpers import format_elapsed_time

PRIVILEGED_WRAPPER = Path("/usr/libexec/bootmediakit/bootmediakit-worker")


class OperationHost(Protocol):
    """What the controller needs from the main window."""

    def append_log(self, text: str) -> None:
        """Add a line to the process log."""

    def set_status_state(self, state: str) -> None:
        """Show the state (icon) of the status line."""

    def set_busy(self, busy: bool) -> None:
        """Enable or disable the controls for a running operation."""

    def confirm(self, title: str, text: str, accept_text: str, reject_text: str) -> bool:
        """Ask a yes/no question; True if the user accepted."""

    def refresh_devices(self, preserve_selection: bool = False, quiet: bool = False) -> None:
        """Ask for a new drive list."""

    def close(self) -> bool:
        """Close the window."""


class OperationController(QObject):
    """Owns the worker QProcess, the operation state and its timers.

    The widgets are built by the window (the layout and the request checks
    use them too); the controller gets them and keeps them under the same
    names, and so the window's DeviceController (a new operation ends its
    lost-drive notice).
    """

    def __init__(
        self,
        host: QWidget,
        *,
        status_label: QLabel,
        progress: QProgressBar,
        log: widgets.LogView,
        cancel_button: QPushButton,
        start_button: QPushButton,
        refresh_button: QPushButton,
        browse_button: QPushButton,
        device_combo: QComboBox,
        raw_button: widgets.WrappingButton,
        windows_button: widgets.WrappingButton,
        boot_mode_combo: QComboBox,
        iso_edit: QLineEdit,
        elapsed_label: QLabel,
        verify_checkbox: widgets.WrappingCheckBox,
        device_controller: QObject,
    ) -> None:
        super().__init__(host)
        self.host: OperationHost = host
        self.status_label = status_label
        self.progress = progress
        self.log = log
        self.cancel_button = cancel_button
        self.start_button = start_button
        self.refresh_button = refresh_button
        self.browse_button = browse_button
        self.device_combo = device_combo
        self.raw_button = raw_button
        self.windows_button = windows_button
        self.boot_mode_combo = boot_mode_combo
        self.iso_edit = iso_edit
        self.elapsed_label = elapsed_label
        self.verify_checkbox = verify_checkbox
        self.device_controller = device_controller

        self.process: QProcess | None = None
        self.output_buffer = ""
        self._worker_started = False
        self._target_modified = False
        self._operation_cancelled = False
        self._final_event_received = False
        self._close_after_operation = False

        # Start timing on the first worker progress event, not while pkexec
        # is waiting for the user's authentication.
        self._operation_elapsed = QElapsedTimer()
        self._operation_timer_started = False
        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(1000)
        self.elapsed_timer.timeout.connect(self.update_elapsed_display)
        self._interrupt_requested = False
        self._interrupt_handled = False
        self._last_target_state = ""
        # Diagnostics (T3): the last operation, and the identifying values
        # seen at its start; the report never shows them, they only feed its
        # filter (diagnostics.py). The last lsblk answer is the device
        # controller's.
        self._diag_operation = diagnostics.OperationInfo()
        self._diag_events: deque[tuple[str, int | None]] = deque(maxlen=diagnostics.MAX_EVENTS)
        self._diag_snapshot: dict[str, list[str]] = {"image": [], "devices": [], "ids": [], "mounts": []}
        self._operation_target_path = ""
        self._interrupted_operation = False

    @property
    def diag_operation(self) -> diagnostics.OperationInfo:
        """The last operation (read by the diagnostics report)."""
        return self._diag_operation

    @property
    def diag_events(self) -> deque[tuple[str, int | None]]:
        """The worker events of the last operation (read by the diagnostics report)."""
        return self._diag_events

    @property
    def diag_snapshot(self) -> dict[str, list[str]]:
        """What identified the image and the drive at the start (read by the
        diagnostics report)."""
        return self._diag_snapshot

    def start_operation_clock(self) -> None:
        if self._operation_timer_started:
            return
        self._operation_elapsed.start()
        self._operation_timer_started = True
        self.elapsed_timer.start()
        self.update_elapsed_display()

    def update_elapsed_display(self) -> None:
        if self._operation_timer_started and self._operation_elapsed.isValid():
            elapsed = self._operation_elapsed.elapsed()
            self.elapsed_label.setText(f"Eltelt idő: {format_elapsed_time(elapsed)}")

    def stop_operation_clock(self) -> None:
        self.elapsed_timer.stop()
        self.update_elapsed_display()

    def start(self, worker_mode: str, image: Path, device: dict[str, Any]) -> None:
        """Start the privileged worker for a checked and confirmed request
        (the window's start_operation checks the image, the mode and the
        drive and asks for the confirmations first)."""
        if self.process is not None:
            # A running operation is never replaced (T4-fix, B1): a second
            # privileged worker for the same target must not start.
            return
        if not PRIVILEGED_WRAPPER.is_file():
            QMessageBox.critical(
                self.host,
                tr("Hiányzó worker-indító"),
                tr("Nem található a telepített worker-indító:\n{path}\n\nTelepítsd újra a BootMediaKitet.").format(
                    path=PRIVILEGED_WRAPPER
                ),
            )
            return
        if not shutil.which("pkexec"):
            QMessageBox.critical(self.host, "Hiányzó pkexec", "A pkexec / polkit nem található. Telepítsd a polkit csomagot.")
            return

        identity_json = json.dumps(
            {
                key: device.get(key, "")
                for key in (
                    "path", "size", "model", "serial", "wwn", "tran",
                    "rm", "maj_min", "diskseq", "by_id",
                )
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        # Prefer a persistent /dev/disk/by-id symlink so a hot-unplug/
        # replug cannot redirect the privileged worker to a newly assigned sdX.
        target_path = str(device.get("by_id") or device["path"])
        self._operation_target_path = target_path
        args = [
            str(PRIVILEGED_WRAPPER),
            worker_mode,
            str(image.resolve()),
            target_path,
            "1" if self.verify_checkbox.isChecked() else "0",
            identity_json,
        ]
        self.record_operation_start(worker_mode, image, device)
        # A new operation ends the lost/reselected notice in the status line.
        self.device_controller.forget_notice()

        self.progress.setValue(0)
        self.log.clear()
        self.status_label.setText("Rendszergazdai jogosultság kérése…")
        self.host.set_status_state("progress")
        # The window is busy from here until the end (T4-fix, B1): a drive
        # query still running is stopped and its late reply is ignored, and
        # nothing can enable Start again while the worker runs.
        self.host.set_busy(True)
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.refresh_button.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.device_combo.setEnabled(False)
        self.raw_button.setEnabled(False)
        self.windows_button.setEnabled(False)
        self.boot_mode_combo.setEnabled(False)
        self.iso_edit.setEnabled(False)

        self.output_buffer = ""
        self._worker_started = False
        self._target_modified = False
        self._operation_cancelled = False
        self._final_event_received = False
        self._close_after_operation = False
        self.cancel_button.setText("Megszakítás")
        self.elapsed_timer.stop()
        self._operation_elapsed = QElapsedTimer()
        self._operation_timer_started = False
        self.elapsed_label.setText("Eltelt idő: 00:00")
        self.process = QProcess(self)
        self.process.setProgram("/usr/bin/pkexec")
        self.process.setArguments(args)
        self.process.readyReadStandardOutput.connect(self.read_stdout)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.finished.connect(self.operation_finished)
        self.process.errorOccurred.connect(self.process_error)
        self.process.start()

    def _send_cancel_request(self) -> None:
        if not self.process:
            return
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Megszakítás folyamatban…")
        if self._worker_started:
            self.status_label.setText("Biztonságos megszakítás kérése…")
        else:
            # pkexec is still authenticating: the cancel line waits in the
            # pipe and the worker reads it before it changes anything.
            self.status_label.setText(texts.gui_text("gui.cancel.pending_authentication"))
            self.host.append_log(texts.gui_text("gui.cancel.before_authentication"))
        self.process.write(b"cancel\n")
        self.process.closeWriteChannel()

    def cancel_operation(self) -> None:
        if not self.process:
            return
        if self._worker_started:
            text = (
                "A műveletet biztonságos írási határon állítjuk le. A pendrive részleges állapotban maradhat, "
                "ha a törlés vagy írás már elkezdődött.\n\nBiztosan megszakítod?"
            )
        else:
            text = texts.gui_text("gui.cancel.confirm_before_start")
        if self.host.confirm(
            "Művelet megszakítása",
            text,
            texts.gui_text("gui.button.stop"),
            texts.gui_text("gui.button.continue"),
        ):
            self._send_cancel_request()

    def close_requested(self) -> None:
        """The window is asked to close while an operation runs: ask, and if
        the user agrees, cancel and close when the worker has ended."""
        if self._worker_started:
            text = (
                "Bezárás előtt biztonságosan megszakítjuk a pendrive készítését. "
                "A célmeghajtó részleges állapotban maradhat.\n\nMegszakítod és bezárod?"
            )
        else:
            text = texts.gui_text("gui.close.before_start")
        if self.host.confirm(
            "A BootMediaKit művelete még fut",
            text,
            texts.gui_text("gui.button.stop_and_close"),
            texts.gui_text("gui.button.continue"),
        ):
            self.close_after_cancel()

    def terminal_interrupt_summary(self) -> str | None:
        """One line for the terminal after Ctrl+C, only if an operation ran.

        It says no more than the GUI knows (target_state): anything not
        reported by the worker is "may be partial".
        """
        if not self._interrupted_operation:
            return None
        msg_id = {
            "untouched": "gui.interrupt.untouched",
            "not_modified": "gui.interrupt.not_modified",
            "complete": "gui.interrupt.complete",
        }.get(self._last_target_state, "gui.interrupt.partial")
        return texts.gui_text(msg_id)

    def close_after_cancel(self) -> None:
        """Cancel cooperatively and close when the worker has finished.

        The path of a confirmed window close; Ctrl+C in the terminal uses it too.
        """
        if self._close_after_operation:
            return
        self._close_after_operation = True
        self._send_cancel_request()

    def poll_terminal_interrupt(self) -> None:
        if self._interrupt_requested and not self._interrupt_handled:
            self._interrupt_handled = True
            self._interrupted_operation = self.process is not None
            if self.process is None:
                self.host.close()
            else:
                self.close_after_cancel()

    def read_stdout(self) -> None:
        if not self.process:
            return
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.output_buffer += data
        while "\n" in self.output_buffer:
            line, self.output_buffer = self.output_buffer.split("\n", 1)
            self.handle_worker_line(line)

    def read_stderr(self) -> None:
        if not self.process:
            return
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        if data:
            self.host.append_log(data)

    def handle_worker_line(self, line: str) -> None:
        if not line.strip():
            return
        # The first worker progress event marks the actual operation start.
        # Time spent waiting for the polkit password is intentionally excluded.
        self.start_operation_clock()
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self.host.append_log(line)
            return
        if event.get("worker_started"):
            self._worker_started = True
        if "target_modified" in event:
            self._target_modified = bool(event.get("target_modified"))
        if event.get("cancelled"):
            self._operation_cancelled = True
        self.record_operation_event(event)
        # The worker's closing events (cancelled, failed and the early errors)
        # carry "error"; only they report the target state at the end.
        if event.get("error") or event.get("cancelled"):
            self._final_event_received = True
        message = str(event.get("message", ""))
        if message:
            self.status_label.setText(message)
        if event.get("error"):
            self.host.set_status_state("warning" if event.get("cancelled") else "error")
        if "percent" in event:
            self.progress.setValue(max(0, min(100, int(event["percent"]))))
        if event.get("log"):
            self.host.append_log(str(event["log"]))
        if event.get("error"):
            self.host.append_log("HIBA: " + str(event["error"]))

    def process_error(self, error: QProcess.ProcessError) -> None:
        self.host.append_log(f"A háttérfolyamat indítási hibája: {error}")
        if error == QProcess.ProcessError.FailedToStart:
            self.stop_operation_clock()
            self.host.set_busy(False)
            self.status_label.setText(tr("A háttérfolyamat nem indult el; a célmeghajtóhoz nem nyúltunk."))
            self.host.set_status_state("error")
            self.process = None
            # B5 (T12): reset the cancel button as every other end does; a
            # cancel before the failure had left it at "Megszakítás folyamatban…".
            self.cancel_button.setEnabled(False)
            self.cancel_button.setText("Megszakítás")
            if self._close_after_operation:
                self.host.close()

    def operation_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        self.read_stdout()
        if self.output_buffer.strip():
            self.handle_worker_line(self.output_buffer.strip())
            self.output_buffer = ""
        self.stop_operation_clock()
        self.host.set_busy(False)
        # Ctrl+C may have stopped pkexec before the poll timer ran: no dialog then.
        was_closing = self._close_after_operation or self._interrupt_requested
        if self._interrupt_requested:
            self._interrupt_handled = True
            self._interrupted_operation = True

        state = self.target_state(exit_code, exit_status)
        self.record_operation_end(state, exit_code)
        if state == "complete":
            self.progress.setValue(100)
            self.status_label.setText("Sikeres befejezés.")
            self.host.set_status_state("success")
            self.host.append_log("Kész. Biztonságosan eltávolíthatod az USB-meghajtót.")
            if not was_closing:
                QMessageBox.information(self.host, "Elkészült", "Az USB-meghajtó elkészült. Biztonságosan eltávolíthatod.")
        elif self._operation_cancelled or exit_code == 130:
            self.status_label.setText("A művelet biztonságosan megszakítva.")
            self.host.set_status_state("warning")
            if state == "unknown":
                self.host.append_log(texts.gui_text("gui.result.target_unknown"))
            else:
                self.host.append_log(
                    "A célmeghajtó részleges állapotban maradhat."
                    if self._target_modified
                    else "A megszakítás a célmeghajtó módosítása előtt történt; a lemez tartalmához nem nyúltunk."
                )
        elif not self._worker_started:
            # pkexec 126/127 and failures before the worker's first structured
            # event cannot have touched the target disk.
            status, title, text = texts.describe_privilege_failure(exit_code)
            self.status_label.setText(status)
            self.host.set_status_state("warning" if exit_code == texts.PKEXEC_DISMISSED else "error")
            self.host.append_log(f"A pkexec kilépési kódja: {exit_code}. A célmeghajtót nem módosítottuk.")
            if not was_closing:
                if exit_code == texts.PKEXEC_NOT_AUTHORIZED:
                    QMessageBox.critical(self.host, title, text)
                else:
                    QMessageBox.information(self.host, title, text)
        else:
            self.status_label.setText("A művelet nem fejeződött be.")
            self.host.set_status_state("error")
            self.host.append_log(f"A háttérfolyamat kilépési kódja: {exit_code}")
            target_gone = self.target_gone(state)
            if state == "unknown":
                self.host.append_log(texts.gui_text("gui.result.target_unknown"))
            elif target_gone:
                self.host.append_log(texts.gui_text("gui.result.target_gone"))
            if not was_closing:
                if state == "unknown":
                    target_text = texts.gui_text("gui.result.target_unknown")
                elif target_gone:
                    target_text = texts.gui_text("gui.result.target_gone")
                elif self._target_modified:
                    target_text = "A célmeghajtó állapota részleges lehet; újrahasználat előtt készítsd el újra."
                else:
                    target_text = "A célmeghajtó tartalmát a worker nem módosította."
                QMessageBox.critical(
                    self.host,
                    "Sikertelen művelet",
                    "A művelet nem fejeződött be. A naplóban látható a hiba oka. " + target_text,
                )
        self._last_target_state = state
        self.process = None
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Megszakítás")
        self.host.refresh_devices(preserve_selection=True, quiet=True)
        if was_closing:
            self.host.close()

    def target_gone(self, state: str) -> bool:
        """The drive vanished before the worker touched it.

        Only after the worker's regular closing event with target_modified
        false and a normal exit ("not_modified", see target_state()), and only
        if the target path given to the worker no longer exists; every other
        end keeps the fail-closed texts (docs/LESSONS.md, INVARIANTS B3).
        """
        return (
            state == "not_modified"
            and not self._operation_cancelled
            and bool(self._operation_target_path)
            and not os.path.exists(self._operation_target_path)
        )

    def target_state(self, exit_code: int, exit_status: QProcess.ExitStatus) -> str:
        """What the GUI may say about the target after the worker ended.

        "complete": success. "untouched": the worker never started (it changes
        nothing before its first event). "not_modified" or "modified": the
        worker reported its end with a closing event and exited normally, so
        its target_modified field is final. "unknown": any other end (killed,
        crashed, no closing event); fail-closed (docs/INVARIANTS.md B3), the
        last target_modified is not proof that nothing was changed.
        """
        normal = exit_status == QProcess.ExitStatus.NormalExit
        if normal and exit_code == 0:
            return "complete"
        if not self._worker_started:
            return "untouched"
        if normal and self._final_event_received:
            return "modified" if self._target_modified else "not_modified"
        return "unknown"

    def record_operation_start(self, worker_mode: str, image: Path, device: dict[str, Any]) -> None:
        mode = {"raw": "raw", "windows": "windows-uefi", "windows-bios": "windows-legacy"}.get(worker_mode, worker_mode)
        self._diag_operation = diagnostics.OperationInfo(
            mode=mode, verify=self.verify_checkbox.isChecked(), result="running"
        )
        self._diag_events.clear()
        # The drive may be gone later (unplugged); keep what identifies it.
        partitions = device.get("partitions") or []
        self._diag_snapshot = {
            "image": [str(image), str(image.resolve())],
            "devices": [str(device.get("path") or ""), *(str(part.get("path") or "") for part in partitions)],
            "ids": [
                str(device.get(key) or "") for key in ("model", "serial", "wwn", "by_id", "model_display")
            ] + [str(part.get(key) or "") for part in partitions for key in ("label", "partlabel")],
            "mounts": [str(item) for part in partitions for item in (part.get("mountpoints") or []) if item],
        }

    def record_operation_event(self, event: dict[str, Any]) -> None:
        msg_id = event.get("msg_id")
        if isinstance(msg_id, str) and msg_id:
            percent = event.get("percent")
            self._diag_events.append((msg_id, int(percent) if isinstance(percent, (int, float)) else None))
        if event.get("error"):
            self._diag_operation.error_msg_id = str(msg_id or "")
            self._diag_operation.error_text = str(event.get("error"))

    def record_operation_end(self, state: str, exit_code: int) -> None:
        self._diag_operation.result = diagnostics.operation_result(
            state, cancelled=self._operation_cancelled, exit_code=exit_code, worker_started=self._worker_started
        )
        self._diag_operation.exit_code = exit_code
        self._diag_operation.target_state = state
