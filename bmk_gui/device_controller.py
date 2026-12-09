"""Drive handling of the main window (T3b, moved from app.py).

The asynchronous lsblk query, the drive list, the stable identification of
the selected drive, its reselection and the lost-drive notice. The selected
drive never changes unnoticed to another one: when it disappears the
selection is empty, writing is off and the notice is shown; a drive is
reselected only by its stable key (docs/INVARIANTS.md, tests/test_target_state.py).

The controller reaches the window only by direct calls to the DeviceHost
methods, not by signals of its own: with PySide6 an exception raised in a
slot connected on the same thread is printed and swallowed and never reaches
the code that emitted the signal (docs/LESSONS.md), so a signal would change
the error path. tests/test_module_boundaries.py keeps it that way.
"""

from __future__ import annotations

import html
import json
from typing import Any, Protocol

from PySide6.QtCore import QObject, QProcess, QTimer
from PySide6.QtWidgets import QComboBox, QLabel, QMessageBox, QPushButton, QToolButton, QWidget

from bmk_gui import devices, texts, widgets


class DeviceHost(Protocol):
    """What the controller needs from the main window."""

    def operation_running(self) -> bool:
        """A privileged operation runs (the drive list is not replaced)."""

    def append_log(self, text: str) -> None:
        """Add a line to the process log."""

    def update_start_enabled(self) -> None:
        """Enable or disable the Start button for the current state."""

    def show_device_status(self, text: str, state: str) -> None:
        """Show a drive message in the status line with the given state."""

    def device_notice_layout_changed(self) -> None:
        """The lost-drive notice was shown or hidden: lay out again."""


class DeviceController(QObject):
    """Owns the lsblk process, its timeout and the drive selection state.

    The widgets are built by the window (the layout and the operation code
    use them too); the controller gets them and keeps them under the same
    names.
    """

    def __init__(
        self,
        host: QWidget,
        *,
        device_combo: QComboBox,
        device_detail: widgets.ElidedLabel,
        device_hint: widgets.StatusLabel,
        device_notice: widgets.WrappingLabel,
        partition_info_label: QLabel,
        partition_info_button: QToolButton,
        refresh_button: QPushButton,
    ) -> None:
        super().__init__(host)
        self.host: DeviceHost = host
        self.device_combo = device_combo
        self.device_detail = device_detail
        self.device_hint = device_hint
        self.device_notice = device_notice
        self.partition_info_label = partition_info_label
        self.partition_info_button = partition_info_button
        self.refresh_button = refresh_button
        self.current_device: dict[str, Any] | None = None

        # Device discovery runs asynchronously so a slow USB controller cannot
        # block painting, input handling, or cancellation controls.
        self.lsblk_process = QProcess(self)
        self.lsblk_process.finished.connect(self._lsblk_finished)
        self.lsblk_process.errorOccurred.connect(self._lsblk_process_error)
        self._lsblk_request_active = False
        self._lsblk_preserve_selection = False
        self._lsblk_quiet = False
        self._lsblk_current_selection: dict[str, Any] | None = None
        # Last error logged by a silent (automatic) refresh; used to avoid
        # repeating the same log line every refresh interval.
        self._lsblk_last_quiet_error: str | None = None
        self.lsblk_timeout_timer = QTimer(self)
        self.lsblk_timeout_timer.setSingleShot(True)
        self.lsblk_timeout_timer.setInterval(5000)
        self.lsblk_timeout_timer.timeout.connect(self._lsblk_timed_out)

        self.device_combo.currentIndexChanged.connect(self.device_changed)
        # activated: only a choice made by the user (not a programmatic one).
        self.device_combo.activated.connect(self.device_chosen_by_user)

        # The last lsblk answer (diagnostics: it only feeds the report's
        # filter, diagnostics.py).
        self._lsblk_devices: list[dict[str, Any]] = []
        # Target selection: what was lost, which notice is shown, and how
        # many writable drives the last list had (an automatic choice is made
        # only when the first one appears).
        self._lost_device: dict[str, Any] | None = None
        self._device_notice = ""
        self._safe_device_count = 0
        self._device_status_shown = False
        self._notice_layout_shown = False

    @property
    def lsblk_devices(self) -> list[dict[str, Any]]:
        """The last lsblk answer (read by the diagnostics report)."""
        return self._lsblk_devices

    def refresh_in_progress(self) -> bool:
        return self._lsblk_request_active

    def abort_refresh(self) -> None:
        """Stop a running query (an operation starts)."""
        if self._lsblk_request_active:
            self.lsblk_timeout_timer.stop()
            self._lsblk_request_active = False
            if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
                self.lsblk_process.kill()

    def forget_notice(self) -> None:
        """A new operation ends the lost/reselected notice in the status line."""
        self._device_notice = ""
        self._device_status_shown = False

    def shutdown(self) -> None:
        """Stop the timeout and reap a running query (the window is closing)."""
        self.lsblk_timeout_timer.stop()
        # The query is ended here, not failed: its kill below must not reach
        # the error handlers (T12: a manual refresh warned "Az lsblk parancs
        # váratlanul leállt." while the window closed).
        self._lsblk_request_active = False

        # Device discovery is non-destructive and may still be running if the
        # window is closed immediately after startup. Reap it before deleting its
        # owning MainWindow; the privileged writer is governed by closeEvent's
        # cooperative-cancellation flow and is deliberately not force-killed here.
        if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
            self.lsblk_process.kill()
            self.lsblk_process.waitForFinished(1000)

    def refresh(self, preserve_selection: bool = False, quiet: bool = False) -> None:
        """Start an lsblk query unless one is already running (the window
        checks first that no operation runs: MainWindow.refresh_devices)."""
        if self._lsblk_request_active:
            return
        if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
            return

        self._lsblk_request_active = True
        self._lsblk_preserve_selection = preserve_selection
        self._lsblk_quiet = quiet
        self._lsblk_current_selection = (
            self.device_combo.currentData() if preserve_selection else None
        )
        self.refresh_button.setEnabled(False)
        self.lsblk_process.start(
            "lsblk",
            [
                "--json", "--bytes", "--paths", "--tree",
                "--output", devices.LSBLK_OUTPUT_COLUMNS,
            ],
        )
        self.lsblk_timeout_timer.start()

    def _finish_lsblk_error(self, message: str) -> None:
        if not self._lsblk_request_active:
            return
        self._lsblk_request_active = False
        self.lsblk_timeout_timer.stop()
        if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
            self.lsblk_process.kill()
        if not self.host.operation_running():
            self.refresh_button.setEnabled(True)
        if self._lsblk_quiet:
            # Log an unchanged error only once until a refresh succeeds.
            if message != self._lsblk_last_quiet_error:
                self._lsblk_last_quiet_error = message
                self.host.append_log(message)
        else:
            QMessageBox.warning(self.host, "Meghajtók listázása", message)

    def _lsblk_process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_lsblk_error("Az lsblk parancs nem indítható el.")
        elif error == QProcess.ProcessError.Crashed:
            self._finish_lsblk_error("Az lsblk parancs váratlanul leállt.")

    def _lsblk_timed_out(self) -> None:
        self._finish_lsblk_error(
            "Az lsblk lekérdezés 5 másodperc után időtúllépéssel leállt. "
            "Ellenőrizd a csatlakoztatott USB-eszközt vagy az USB-vezérlőt."
        )

    def _lsblk_finished(
        self,
        exit_code: int,
        exit_status: QProcess.ExitStatus,
    ) -> None:
        if not self._lsblk_request_active:
            return
        self.lsblk_timeout_timer.stop()

        stdout = bytes(self.lsblk_process.readAllStandardOutput()).decode(
            "utf-8", errors="replace"
        )
        stderr = bytes(self.lsblk_process.readAllStandardError()).decode(
            "utf-8", errors="replace"
        ).strip()
        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            self._finish_lsblk_error(
                stderr or f"Az lsblk sikertelenül állt le (kilépési kód: {exit_code})."
            )
            return
        try:
            disks = json.loads(stdout).get("blockdevices", [])
            if not isinstance(disks, list):
                raise ValueError("Az lsblk válasza nem tartalmazott eszközlistát.")
        except (json.JSONDecodeError, AttributeError, ValueError) as exc:
            self._finish_lsblk_error(f"Nem sikerült feldolgozni az lsblk válaszát: {exc}")
            return

        self._lsblk_request_active = False
        self._lsblk_devices = disks
        # State change: after a successful refresh the same error may be logged again.
        self._lsblk_last_quiet_error = None
        if not self.host.operation_running():
            self.refresh_button.setEnabled(True)
        self._populate_devices(
            disks,
            self._lsblk_current_selection,
            self._lsblk_quiet,
        )

    def _populate_devices(
        self,
        disks: list[dict[str, Any]],
        current: dict[str, Any] | None,
        quiet: bool,
        read_system: bool = True,
    ) -> None:
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        for disk in disks:
            if disk.get("type") != "disk":
                continue
            transport = (disk.get("tran") or "").lower()
            removable_value = disk.get("rm")
            removable = removable_value is True or str(removable_value).lower() in {"1", "true", "yes"}
            if transport != "usb" and not removable:
                continue
            ro_value = disk.get("ro")
            readonly = ro_value is True or str(ro_value).lower() in {"1", "true", "yes"}
            if readonly:
                continue
            path = disk.get("path")
            if not path:
                continue
            raw_model = str(disk.get("model") or "")
            model_display = raw_model.strip() or str(disk.get("name") or "USB-meghajtó").strip()
            if not model_display:
                model_display = "USB-meghajtó"
            size = int(disk.get("size") or 0)
            identity = devices.disk_identity(disk, read_system=read_system)
            partitions = devices.flatten_partitions(disk)
            mounts = devices.mounted_paths(disk)
            unsafe_reason = devices.unsafe_layout_reason(disk, identity)
            tag = "USB" if transport == "usb" else "eltávolítható"
            serial = identity.get("serial") or identity.get("wwn") or identity.get("diskseq") or "nincs sorozatszám"
            label = f"{model_display}   •   {devices.human_size(size)}   •   {path}   [{tag}]"
            if unsafe_reason:
                label += "   [VÉDETT]"
            data = {
                **identity,
                "path": path,
                "size": size,
                "model_display": model_display,
                "mounts": mounts,
                "partitions": partitions,
                "unsafe_reason": unsafe_reason,
                "serial_display": serial,
            }
            self.device_combo.addItem(label, data)
            if unsafe_reason:
                item = self.device_combo.model().item(self.device_combo.count() - 1)
                if item is not None:
                    item.setEnabled(False)
                    item.setToolTip(unsafe_reason)
        items = [self.device_combo.itemData(index) for index in range(self.device_combo.count())]
        selectable = [index for index, item in enumerate(items) if item and not item.get("unsafe_reason")]
        index, notice = self.choose_device_index(items, selectable, current)
        self._safe_device_count = len(selectable)
        # Qt selects the first item added to an empty combo; set it explicitly.
        self.device_combo.setCurrentIndex(index)
        self.device_combo.blockSignals(False)
        self.device_changed(self.device_combo.currentIndex())
        if notice is not None:
            if notice and notice != self._device_notice:
                # Once per change, so the log tells what happened and when.
                if notice == "reselected":
                    self.host.append_log(texts.gui_text("gui.device.reselected"))
                elif self._lost_device is not None:
                    self.host.append_log(texts.gui_text(devices.LOST_NOTICE_IDS[notice]).format(device=self._lost_device["label"] or "?"))
            self._device_notice = notice
        self.show_device_notice()

    def show_example_drive(self, disk: dict[str, Any]) -> None:
        """One drive listed and selected, as a quiet refresh shows it, without
        reading the system: the measuring instance of the window minimum
        (T8). lsblk does not run."""
        self._populate_devices([disk], None, True, read_system=False)

    def lose_example_drive(self, disks: list[dict[str, Any]], chosen: int) -> None:
        """The drives listed, one chosen by the user, then a refresh no
        longer lists it: the lost-drive notice, without reading the system
        (the measuring instance of the window minimum, T8)."""
        self._populate_devices(disks, None, True, read_system=False)
        self.device_combo.setCurrentIndex(chosen)
        self.device_combo.activated.emit(chosen)
        remaining = [disk for index, disk in enumerate(disks) if index != chosen]
        self._populate_devices(remaining, self.device_combo.currentData(), True, read_system=False)

    def choose_device_index(
        self,
        items: list[dict[str, Any] | None],
        selectable: list[int],
        current: dict[str, Any] | None,
    ) -> tuple[int, str | None]:
        """Which item to select after a refresh, and the notice to show.

        Never another drive than the selected one: the same drive in the same
        plug-in session stays selected; one that was plugged in again is
        reselected only by its stable key and only if exactly one present
        drive has it. An automatic first choice is made only when the list
        had no writable drive and now has exactly one, and only while no
        selected drive is missing. The notice None keeps the current one.
        """
        if current:
            for index in selectable:
                if devices.same_device_still_present(current, items[index]):
                    return index, None
            key = devices.stable_device_key(current)
            matches = [index for index in selectable if key and devices.stable_device_key(items[index]) == key]
            if len(matches) == 1:
                return matches[0], "reselected"
            self._lost_device = {
                "key": key,
                "label": f"{current.get('model_display') or current.get('model') or ''}, "
                         f"{devices.human_size(int(current.get('size') or 0))}".strip(", "),
            }
            return -1, "lost" if key else "lost_no_id"
        if self._lost_device is not None:
            key = self._lost_device["key"]
            matches = [index for index in selectable if key and devices.stable_device_key(items[index]) == key]
            if len(matches) == 1:
                self._lost_device = None
                return matches[0], "reselected"
            return -1, None
        if self._safe_device_count == 0 and len(selectable) == 1:
            return selectable[0], ""
        return -1, None

    def show_device_notice(self) -> None:
        """The lost/reselected notice in the detail line and the status line."""
        notice = self._device_notice
        lost = notice in ("lost", "lost_no_id") and self._lost_device is not None
        if lost:
            # The drive name is shortened in the notice above a limit; the
            # full text is in the tooltip and was written to the log.
            template = texts.gui_text(devices.LOST_NOTICE_IDS[notice])
            name = self._lost_device["label"] or "?"
            self.device_notice.setText(template.format(device=devices.shown_device_name(name)))
            self.device_notice.setToolTip(template.format(device=name))
        else:
            self.device_notice.clear()
            self.device_notice.setToolTip("")
        self.device_notice.setVisible(lost)
        self.show_detail_or_hint()
        # No drive is selected while the notice is shown: the partition row
        # has nothing to show and gives its height to the notice.
        if lost != self._notice_layout_shown:
            # The notice changes the height the content needs: choose the
            # layout again (one column may no longer fit), and in the wide
            # layout switch between the 2x2 grid and the right column.
            self._notice_layout_shown = lost
            self.host.device_notice_layout_changed()
        if self.host.operation_running():
            return
        if lost:
            self.host.show_device_status(texts.gui_text("gui.device.lost_status"), "warning")
            self._device_status_shown = True
        elif notice == "reselected" and self.current_device:
            self.host.show_device_status(texts.gui_text("gui.device.reselected"), "idle")
            self._device_status_shown = True
        elif self._device_status_shown:
            self.host.show_device_status("Készen áll.", "idle")
            self._device_status_shown = False

    def show_detail_or_hint(self) -> None:
        """One line under the drive list: the selected drive's identifiers
        (may be shortened), or the message while none is selected (wraps,
        never shortened); neither while the lost-drive notice is shown."""
        lost = self._device_notice in ("lost", "lost_no_id") and self._lost_device is not None
        self.device_detail.setVisible(not lost and self.current_device is not None)
        self.device_hint.setVisible(not lost and self.current_device is None)
        # The partition row only with a drive selected: without one it has
        # nothing to show and gives its height to the hint (the fix before
        # T8, the maintainer's choice V1).
        self.partition_info_label.setVisible(not lost and self.current_device is not None)
        self.partition_info_button.setVisible(not lost and self.current_device is not None)

    def device_chosen_by_user(self, _index: int) -> None:
        """A manual choice ends the lost/reselected notice."""
        self._lost_device = None
        self._device_notice = ""
        self.show_device_notice()

    def device_changed(self, index: int) -> None:
        self.current_device = self.device_combo.itemData(index) if index >= 0 else None
        self.host.update_start_enabled()
        self.show_detail_or_hint()
        if not self.current_device:
            # One hint for an empty list (start, manual and quiet refresh);
            # "none selected" only when the list has drives.
            if self.device_combo.count() == 0:
                self.device_hint.setText("Csatlakoztass egy USB-meghajtót, majd frissítsd a listát.")
            else:
                self.device_hint.setText("Nincs kiválasztott USB-meghajtó.")
            self.device_detail.setText("")
            self.device_detail.setToolTip("")
            self.partition_info_label.setText("Partíció információk:")
            self.partition_info_button.setEnabled(False)
            self.partition_info_button.setToolTip("Nincs elérhető partícióinformáció.")
            return

        model = self.current_device.get("model_display") or self.current_device.get("model") or "Ismeretlen eszköz"
        serial = self.current_device.get("serial_display") or "ismeretlen"
        capacity = devices.human_size(self.current_device["size"])
        # The line shows capacity and identifier; the model is in the list
        # and, with the whole line, in the tooltip. Only the identifier value
        # may be shortened (the maintainer's decision B, the Debian row of T14).
        captions = f"Kapacitás: {capacity} • Azonosító: "
        self.device_detail.set_identifier_text(captions, serial)
        self.device_detail.setToolTip(
            f"{captions}{serial} • Eszköz: {model}\n"
            f"Eszközútvonal: {self.current_device.get('path') or 'ismeretlen'}"
        )

        partitions = self.current_device.get("partitions") or []
        if not partitions:
            tooltip = "<b>Partíció információk</b><br>Nincs felismert partíció."
        else:
            rows: list[str] = []
            for number, part in enumerate(partitions, start=1):
                path = html.escape(str(part.get("path") or "ismeretlen"))
                fs = html.escape(str(part.get("fstype") or part.get("type") or "ismeretlen").upper())
                label = html.escape(str(part.get("label") or "nincs címke"))
                size = html.escape(devices.human_size(int(part.get("size") or 0)))
                mounts = part.get("mountpoints") or []
                if isinstance(mounts, str):
                    mounts = [mounts]
                mount_text = ", ".join(str(item) for item in mounts if item) or "nincs csatolva"
                mount_text = html.escape(mount_text)
                rows.append(
                    f"<b>{number}. {path}</b><br>"
                    f"Fájlrendszer: {fs}<br>"
                    f"Címke: {label}<br>"
                    f"Méret: {size}<br>"
                    f"Csatolás: {mount_text}"
                )
            tooltip = "<b>Partíció információk</b><br><br>" + "<br><br>".join(rows)

        self.partition_info_button.setEnabled(True)
        self.partition_info_button.setToolTip(tooltip)
        self.partition_info_button.setToolTipDuration(15000)
