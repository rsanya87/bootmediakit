import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Never read or write the real user's ~/.config/BootMediaKit in tests.
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="bmk-test-config-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QEvent, QProcess

# The real QProcess.start, before any test patches it (a real child stands
# in for lsblk in the shutdown test).
REAL_QPROCESS_START = QProcess.start
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

import app as gui
from bmk_gui import devices, dialogs, operation_controller, texts
import theme as gui_theme
import ui_helpers
import worker


class GuiStabilitySmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def make_window(self):
        start_patcher = patch.object(QProcess, "start")
        start_mock = start_patcher.start()
        self.addCleanup(start_patcher.stop)
        window = gui.MainWindow()

        def dispose_window():
            if isValid(window):
                window.close()
                window.refresh_timer.stop()
                window.device_controller.lsblk_timeout_timer.stop()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose_window)
        return window, start_mock

    def test_window_initializes_and_starts_async_lsblk_without_blocking(self):
        window, start_patch = self.make_window()
        start_patch.assert_called_once()
        self.assertEqual(start_patch.call_args.args[0], "lsblk")
        self.assertTrue(window.device_controller._lsblk_request_active)
        self.assertTrue(window.device_controller.lsblk_timeout_timer.isActive())
        self.assertEqual(
            window.device_controller.lsblk_process.state(),
            QProcess.ProcessState.NotRunning,
        )

    def test_second_refresh_is_ignored_while_lsblk_is_in_progress(self):
        window, start_patch = self.make_window()
        initial_calls = start_patch.call_count
        window.refresh_devices(preserve_selection=True, quiet=True)
        self.assertEqual(start_patch.call_count, initial_calls)

    def test_empty_raw_model_is_kept_separate_from_display_fallback(self):
        window, _ = self.make_window()
        disk = {
            "path": "/dev/sdb",
            "name": "/dev/sdb",
            "type": "disk",
            "size": 1024,
            "model": "   ",
            "serial": "TEST123",
            "wwn": "",
            "tran": "usb",
            "rm": False,
            "ro": False,
            "maj:min": "8:16",
            "children": [],
        }
        with patch.object(devices, "read_diskseq", return_value="17"), patch.object(
            devices, "device_by_id", return_value=""
        ):
            window.device_controller._populate_devices([disk], None, True)
        data = window.device_combo.currentData()
        self.assertEqual(data["model"], "   ")
        self.assertEqual(data["model_display"], "/dev/sdb")
        self.assertTrue(window.device_combo.currentText().startswith("/dev/sdb"))

    def _silent_timeout(self, window):
        window.device_controller._lsblk_request_active = False
        window.refresh_devices(preserve_selection=True, quiet=True)
        self.assertTrue(window.device_controller._lsblk_request_active)
        window.device_controller._lsblk_timed_out()

    def _successful_silent_refresh(self, window):
        window.device_controller._lsblk_request_active = False
        window.refresh_devices(preserve_selection=True, quiet=True)
        with patch.object(
            window.device_controller.lsblk_process, "readAllStandardOutput",
            return_value=b'{"blockdevices": []}',
        ), patch.object(
            window.device_controller.lsblk_process, "readAllStandardError", return_value=b""
        ):
            window.device_controller._lsblk_finished(0, QProcess.ExitStatus.NormalExit)

    def test_repeated_silent_lsblk_timeout_is_logged_once_until_a_refresh_succeeds(self):
        window, _ = self.make_window()
        window.log.clear()
        needle = "időtúllépéssel leállt"

        for _ in range(3):
            self._silent_timeout(window)
        self.assertEqual(window.log.toPlainText().count(needle), 1)

        self._successful_silent_refresh(window)
        self._silent_timeout(window)
        self.assertEqual(window.log.toPlainText().count(needle), 2)

    def test_a_different_silent_lsblk_error_is_still_logged(self):
        window, _ = self.make_window()
        window.log.clear()
        self._silent_timeout(window)
        window.device_controller._lsblk_request_active = False
        window.refresh_devices(preserve_selection=True, quiet=True)
        window.device_controller._finish_lsblk_error("Az lsblk parancs váratlanul leállt.")
        text = window.log.toPlainText()
        self.assertEqual(text.count("időtúllépéssel leállt"), 1)
        self.assertEqual(text.count("váratlanul leállt"), 1)

    def test_manual_refresh_timeout_always_shows_the_dialog(self):
        window, _ = self.make_window()
        window.log.clear()
        with patch.object(gui.QMessageBox, "warning") as warning:
            for _ in range(2):
                window.device_controller._lsblk_request_active = False
                window.refresh_devices()
                window.device_controller._lsblk_timed_out()
        self.assertEqual(warning.call_count, 2)
        self.assertEqual(window.log.toPlainText(), "")

    def test_closing_during_a_manual_refresh_gives_no_lsblk_warning(self):
        # T12: the first (not quiet) drive query is still running when the
        # window closes; main() then calls shutdown_window, which kills it.
        # The killed query must not warn "Az lsblk parancs váratlanul leállt."
        window, _ = self.make_window()
        drives = window.device_controller
        self.assertTrue(drives._lsblk_request_active)
        self.assertFalse(drives._lsblk_quiet)
        REAL_QPROCESS_START(drives.lsblk_process, sys.executable, ["-I", "-c", "import time; time.sleep(30)"])
        self.assertTrue(drives.lsblk_process.waitForStarted(5000))
        process = drives.lsblk_process
        with patch.object(gui.QMessageBox, "warning") as warning:
            self.assertTrue(window.close())
            gui.shutdown_window(window)
        self.assertEqual([call.args[2] for call in warning.call_args_list], [])
        self.assertFalse(isValid(process))

    def test_shutdown_window_explicitly_deletes_the_qobject_tree(self):
        window, _ = self.make_window()
        refresh_timer = window.refresh_timer
        discovery_process = window.device_controller.lsblk_process
        gui.shutdown_window(window)
        self.assertFalse(isValid(window))
        self.assertFalse(isValid(refresh_timer))
        self.assertFalse(isValid(discovery_process))

    def test_application_subprocess_exits_after_explicit_qt_cleanup(self):
        script = textwrap.dedent(
            """
            import sys
            from PySide6.QtCore import QTimer
            from PySide6.QtWidgets import QApplication
            import app

            qt_app = QApplication([])
            window = app.MainWindow()
            window.show()
            QTimer.singleShot(100, window.close)
            exit_code = qt_app.exec()
            app.shutdown_window(window)
            del window
            raise SystemExit(exit_code)
            """
        )
        env = dict(os.environ)
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(Path(__file__).resolve().parents[1]),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            msg=f"GUI subprocess failed. stdout:\\n{result.stdout}\\nstderr:\\n{result.stderr}",
        )


class BiosGrubAvailabilityTests(unittest.TestCase):
    def make_grub_dir(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        for name in files:
            (directory / name).write_bytes(b"x")
        return directory

    def test_gui_check_uses_the_same_grub_files_as_the_worker(self):
        self.assertEqual(ui_helpers.GRUB_PC_DIRECTORY, worker.GRUB_PC_DIRECTORY)
        self.assertEqual(ui_helpers.GRUB_PC_REQUIRED_FILES, worker.GRUB_PC_REQUIRED_FILES)

    def test_available_when_grub_install_and_all_i386_pc_files_exist(self):
        directory = self.make_grub_dir(ui_helpers.GRUB_PC_REQUIRED_FILES)
        self.assertTrue(
            ui_helpers.bios_grub_available(lambda _name: "/usr/bin/grub-install", directory)
        )

    def test_unavailable_without_grub_install(self):
        directory = self.make_grub_dir(ui_helpers.GRUB_PC_REQUIRED_FILES)
        self.assertFalse(ui_helpers.bios_grub_available(lambda _name: None, directory))

    def test_unavailable_without_i386_pc_directory_or_with_a_missing_module(self):
        which = lambda _name: "/usr/bin/grub-install"
        directory = self.make_grub_dir(ui_helpers.GRUB_PC_REQUIRED_FILES[:-1])
        self.assertFalse(ui_helpers.bios_grub_available(which, directory))
        self.assertFalse(ui_helpers.bios_grub_available(which, directory / "missing"))


class BootModeSelectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def make_window(self, grub_available=True):
        start_patcher = patch.object(QProcess, "start")
        self.start_mock = start_patcher.start()
        self.addCleanup(start_patcher.stop)
        with patch.object(gui, "bios_grub_available", return_value=grub_available):
            window = gui.MainWindow()

        def dispose_window():
            if isValid(window):
                window.operation_controller.process = None
                window.close()
                window.refresh_timer.stop()
                window.device_controller.lsblk_timeout_timer.stop()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose_window)
        return window

    def make_image(self, name):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        image = Path(tmp.name) / name
        image.write_bytes(b"\0" * 4096)
        return image

    # What iso_utils returns for the zero-filled test images (7z cannot list
    # them; the same without 7z): the tests stay hermetic and start no 7z.
    UNLISTABLE_INSTALLER_STATE = gui.INSTALLER_UNKNOWN
    UNLISTABLE_IA32_ONLY = False

    def select_image(self, window, image, windows_iso, uefi_block=None):
        with patch.object(gui, "is_windows_install_iso", return_value=windows_iso) as probe, patch.object(
            gui, "windows_uefi_block", return_value=uefi_block
        ), patch.object(gui, "windows_installer_state", return_value=self.UNLISTABLE_INSTALLER_STATE), patch.object(
            gui, "ia32_only_uefi_loader", return_value=self.UNLISTABLE_IA32_ONLY
        ):
            window.iso_edit.setText(str(image))
            window.inspect_image(str(image))
        return probe

    def test_selector_defaults_to_uefi_and_is_inactive_in_raw_mode(self):
        window = self.make_window()
        self.select_image(window, self.make_image("win.iso"), True)
        self.assertEqual(window.boot_mode_combo.currentData(), "uefi")
        self.assertEqual(window.boot_mode_combo.itemText(0), "UEFI (GPT)")
        self.assertEqual(window.boot_mode_combo.itemText(1), "Legacy BIOS (MBR)")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.selected_worker_mode(), "raw")

    def test_selector_is_active_only_for_a_recognised_windows_iso(self):
        window = self.make_window()
        window.select_mode("windows")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.select_image(window, self.make_image("linux.iso"), False)
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.select_image(window, self.make_image("win.iso"), True)
        self.assertTrue(window.boot_mode_combo.isEnabled())

    def test_leaving_the_windows_iso_resets_the_selector_to_uefi(self):
        window = self.make_window()
        window.select_mode("windows")
        self.select_image(window, self.make_image("win.iso"), True)
        window.boot_mode_combo.setCurrentIndex(1)
        self.assertEqual(window.selected_worker_mode(), "windows-bios")
        window.iso_edit.setText(str(self.make_image("other.iso")))
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.boot_mode_combo.currentData(), "uefi")
        self.assertEqual(window.selected_worker_mode(), "windows")

    def test_switching_to_raw_mode_resets_the_selector_to_uefi(self):
        window = self.make_window()
        window.select_mode("windows")
        self.select_image(window, self.make_image("win.iso"), True)
        window.boot_mode_combo.setCurrentIndex(1)
        window.select_mode("raw")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.boot_mode_combo.currentData(), "uefi")
        window.select_mode("windows")
        self.assertEqual(window.selected_worker_mode(), "windows")

    def test_typed_path_is_inspected_once(self):
        window = self.make_window()
        window.select_mode("windows")
        image = self.make_image("win.iso")
        window.iso_edit.setText(str(image))
        with patch.object(gui, "is_windows_install_iso", return_value=True) as probe, patch.object(
            gui, "windows_uefi_block", return_value=None
        ):
            window.inspect_typed_image()
            window.inspect_typed_image()
        self.assertEqual(probe.call_count, 1)
        self.assertTrue(window.boot_mode_combo.isEnabled())

    def test_legacy_item_is_disabled_with_install_hint_when_grub_is_missing(self):
        window = self.make_window(grub_available=False)
        window.select_mode("windows")
        self.select_image(window, self.make_image("win.iso"), True)
        self.assertTrue(window.boot_mode_combo.isEnabled())
        legacy = window.boot_mode_combo.model().item(1)
        self.assertFalse(legacy.isEnabled())
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertIn("sudo pacman -S grub", window.grub_hint.text())
        self.assertIn("sudo pacman -S grub", legacy.toolTip())
        self.assertEqual(window.selected_worker_mode(), "windows")

    # T1: Windows 7 and 32-bit Windows ISOs are Legacy BIOS only; decided
    # from the ISO (iso_utils, fake here) before the password prompt.
    BLOCK_HINTS = {
        "windows7": "Windows 7: csak Legacy BIOS mód",
        "x86": "32 bites Windows: csak Legacy BIOS mód",
        "no_x64_loader": "Nincs x64 UEFI-indítófájl (efi/boot/bootx64.efi)",
    }

    def test_uefi_is_disabled_and_legacy_selected_for_legacy_only_isos(self):
        for block, hint in self.BLOCK_HINTS.items():
            with self.subTest(block=block):
                window = self.make_window(grub_available=True)
                window.select_mode("windows")
                self.select_image(window, self.make_image("win.iso"), True, uefi_block=block)
                uefi = window.boot_mode_combo.model().item(0)
                legacy = window.boot_mode_combo.model().item(1)
                self.assertTrue(window.boot_mode_combo.isEnabled())
                self.assertFalse(uefi.isEnabled())
                self.assertTrue(legacy.isEnabled())
                self.assertEqual(window.boot_mode_combo.currentData(), "bios")
                self.assertEqual(window.selected_worker_mode(), "windows-bios")
                # The reason is shown in full in the wrapping description, not elided.
                self.assertTrue(window.mode_description.text().startswith(hint))
                self.assertTrue(window.mode_description.text().endswith(texts.gui_text("gui.mode.windows_legacy_only")))
                self.assertEqual(window.grub_hint.text(), "")
                self.assertIn(hint, uefi.toolTip())
                self.assertIn(hint, window.boot_mode_combo.toolTip())
                self.assertIsNone(window.operation_controller.process)

    def test_uefi_stays_available_for_a_windows_8_1_x64_iso(self):
        window = self.make_window(grub_available=True)
        window.select_mode("windows")
        self.select_image(window, self.make_image("win81.iso"), True, uefi_block=None)
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertTrue(window.boot_mode_combo.model().item(1).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows")
        self.assertEqual(window.grub_hint.text(), "")
        window.boot_mode_combo.setCurrentIndex(1)
        self.assertEqual(window.selected_worker_mode(), "windows-bios")

    def test_changing_the_iso_re_evaluates_the_uefi_restriction(self):
        window = self.make_window(grub_available=True)
        window.select_mode("windows")
        win7, win81, win81_x86 = (self.make_image(name) for name in ("win7.iso", "win81.iso", "win81x86.iso"))
        self.select_image(window, win7, True, uefi_block="windows7")
        self.assertEqual(window.selected_worker_mode(), "windows-bios")
        # Another ISO that allows UEFI: the item is enabled again and the
        # default (UEFI) comes back, Legacy was not the user's choice.
        self.select_image(window, win81, True, uefi_block=None)
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows")
        self.assertEqual(window.grub_hint.text(), "")
        # And back to a restricted one: UEFI must not stay selected.
        self.select_image(window, win81_x86, True, uefi_block="x86")
        self.assertFalse(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")
        # A non-Windows image: selector inactive, UEFI item enabled, no hint.
        self.select_image(window, self.make_image("linux.iso"), False)
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.grub_hint.text(), "")

    def test_restriction_re_evaluated_without_a_text_change(self):
        # inspect_image() alone (no textChanged in between) must also lift it.
        window = self.make_window(grub_available=True)
        window.select_mode("windows")
        image = self.make_image("win.iso")
        self.select_image(window, image, True, uefi_block="windows7")
        with patch.object(gui, "is_windows_install_iso", return_value=True), patch.object(
            gui, "windows_uefi_block", return_value=None
        ):
            window.inspect_image(str(image))
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows")

    def test_raw_mode_ignores_the_restriction_and_windows_mode_restores_it(self):
        window = self.make_window(grub_available=True)
        window.select_mode("windows")
        self.select_image(window, self.make_image("win7.iso"), True, uefi_block="windows7")
        window.select_mode("raw")
        self.assertEqual(window.selected_worker_mode(), "raw")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.grub_hint.text(), "")
        window.select_mode("windows")
        self.assertFalse(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")

    def test_legacy_only_iso_without_grub_offers_no_mode_and_cannot_start(self):
        window = self.make_window(grub_available=False)
        window.select_mode("windows")
        image = self.make_image("win7.iso")
        self.select_image(window, image, True, uefi_block="windows7")
        self.assertFalse(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertFalse(window.boot_mode_combo.model().item(1).isEnabled())
        self.assertIn(self.BLOCK_HINTS["windows7"], window.mode_description.text())
        self.assertIn("sudo pacman -S grub", window.grub_hint.text())
        self.assertIn(self.BLOCK_HINTS["windows7"], window.boot_mode_combo.toolTip())
        self.assertIn("sudo pacman -S grub", window.boot_mode_combo.toolTip())
        # Nothing can be chosen: the whole selector looks disabled (regression
        # check, 2026-11-28: it looked selectable), Legacy stays the mode.
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertFalse(window.boot_mode_label.isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")
        warning = self.start_and_capture(window, image, grub_available=False).warning
        self.assertIsNone(window.operation_controller.process)
        self.assertEqual(warning.call_args.args[1], "Hiányzó GRUB")
        # UEFI is not offered for this ISO, so the dialog must not suggest it.
        self.assertEqual(warning.call_args.args[2], texts.gui_text("gui.grub.missing_legacy_only"))
        self.assertIn("sudo pacman -S grub", warning.call_args.args[2])
        self.assertIn("csak a Legacy BIOS mód használható", warning.call_args.args[2])
        self.assertNotIn("UEFI (GPT) indítási módot", warning.call_args.args[2])

    def test_without_grub_changing_the_iso_re_enables_the_selector(self):
        window = self.make_window(grub_available=False)
        window.select_mode("windows")
        self.select_image(window, self.make_image("win7.iso"), True, uefi_block="windows7")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.select_image(window, self.make_image("win81.iso"), True, uefi_block=None)
        self.assertTrue(window.boot_mode_combo.isEnabled())
        self.assertTrue(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertFalse(window.boot_mode_combo.model().item(1).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows")
        self.select_image(window, self.make_image("win81x86.iso"), True, uefi_block="x86")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")
        window.select_mode("raw")
        self.assertEqual(window.selected_worker_mode(), "raw")
        window.select_mode("windows")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")

    def test_missing_grub_hint_is_bold_warning_coloured_with_a_warning_icon(self):
        # Not by colour alone: bold text and the shape-coded warning icon, in both themes.
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                window = self.make_window(grub_available=False)
                window.theme.set_mode(mode)
                window.select_mode("windows")
                self.select_image(window, self.make_image("win7.iso"), True, uefi_block="windows7")
                window.show()
                QApplication.processEvents()
                hint = window.grub_hint
                self.assertEqual(hint.objectName(), "bootModeHint")
                self.assertTrue(hint.font().bold())
                # The colour is the theme's warning text token (contrast-checked
                # in tests/test_theme.py), and it is readable on this window.
                color = hint.palette().color(hint.foregroundRole())
                self.assertIn(f"QLabel#bootModeHint {{ color: {color.name()}; font-weight: 700; }}", window.styleSheet())
                background = window.palette().color(window.backgroundRole())
                self.assertGreaterEqual(gui_theme.contrast_ratio(color, background), gui_theme.TEXT_CONTRAST)
                self.assertFalse(window.boot_mode_hint_icon.isHidden())
                self.assertFalse(window.boot_mode_hint_icon.pixmap().isNull())
                self.assertEqual(window.boot_mode_hint_icon.accessibleName(), gui.status_accessible_name("warning"))

    def test_hint_icon_is_hidden_while_there_is_nothing_to_warn_about(self):
        window = self.make_window(grub_available=True)
        window.select_mode("windows")
        self.select_image(window, self.make_image("win7.iso"), True, uefi_block="windows7")
        self.assertEqual(window.grub_hint.text(), "")
        self.assertTrue(window.boot_mode_hint_icon.isHidden())

    def test_legacy_item_is_enabled_without_hint_when_grub_is_present(self):
        window = self.make_window(grub_available=True)
        self.assertTrue(window.boot_mode_combo.model().item(1).isEnabled())
        self.assertEqual(window.grub_hint.text(), "")

    def test_permanent_note_about_older_machines_is_shown(self):
        window = self.make_window()
        note = window.boot_mode_note.text()
        self.assertIn("régebbi gépekhez", note)
        self.assertIn("megtagadhatják a telepítést", note)
        self.assertFalse(window.boot_mode_note.isHidden())

    def start_and_capture(self, window, image, grub_available=True):
        wrapper = self.make_image("bootmediakit-worker")
        window.device_controller.current_device = {
            "path": "/dev/sdz", "size": 16 * 1024**3, "model": "Test", "serial": "S1",
            "wwn": "", "tran": "usb", "rm": True, "maj_min": "8:240", "diskseq": "9",
            "by_id": "/dev/disk/by-id/usb-Test_S1-0:0", "partitions": [], "mounts": [],
        }
        # The confirmations go through MainWindow.confirm (Hungarian buttons);
        # plain warnings (e.g. missing GRUB) still through QMessageBox.warning.
        with patch.object(operation_controller, "PRIVILEGED_WRAPPER", wrapper), patch.object(
            shutil, "which", return_value="/usr/bin/pkexec"
        ), patch.object(gui, "bios_grub_available", return_value=grub_available), patch.object(
            gui, "is_windows_install_iso", return_value=True
        ), patch.object(gui.MainWindow, "confirm", return_value=True) as confirm, patch.object(
            gui.QMessageBox, "warning"
        ) as warning:
            window.start_operation()
        confirm.warning = warning
        return confirm

    def windows_iso_window(self):
        window = self.make_window()
        window.select_mode("windows")
        image = self.make_image("win.iso")
        self.select_image(window, image, True)
        return window, image

    def test_uefi_boot_mode_passes_the_windows_worker_mode(self):
        window, image = self.windows_iso_window()
        warning = self.start_and_capture(window, image)
        args = window.operation_controller.process.arguments()
        self.assertEqual(args[1:4], ["windows", str(image.resolve()), "/dev/disk/by-id/usb-Test_S1-0:0"])
        self.assertEqual(args[4], "0")
        details = warning.call_args_list[0].args[1]
        self.assertIn("indítási mód: UEFI (GPT)", details)
        # No Legacy write is described; the one Legacy sentence says that
        # this drive does not start on a Legacy BIOS computer.
        self.assertNotIn("indítási mód: Legacy", details)
        self.assertNotIn("GRUB", details)
        self.assertTrue(details.endswith(texts.gui_text("gui.confirm.windows_uefi_not_on_legacy")))
        self.assertEqual(details.count("Legacy"), texts.gui_text("gui.confirm.windows_uefi_not_on_legacy").count("Legacy"))
        self.assertFalse(window.boot_mode_combo.isEnabled())

    def test_verify_label_click_toggles_the_box_and_reaches_the_worker(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        window, image = self.windows_iso_window()
        window.show()
        QApplication.processEvents()
        box = window.verify_checkbox
        self.assertFalse(box.isChecked())  # Windows mode default: off
        QTest.mouseClick(box.label, Qt.MouseButton.LeftButton)
        self.assertTrue(box.isChecked())
        self.assertIs(QApplication.focusWidget(), box)
        self.start_and_capture(window, image)
        self.assertEqual(window.operation_controller.process.arguments()[4], "1")

    def test_verify_box_keeps_focus_space_and_accessible_name(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QCheckBox

        window = self.make_window()
        window.show()
        QApplication.processEvents()
        box = window.verify_checkbox
        label = box.label
        self.assertIs(label.buddy(), box)
        self.assertEqual(label.focusPolicy(), Qt.FocusPolicy.NoFocus)
        self.assertTrue(box.focusPolicy() & Qt.FocusPolicy.TabFocus)
        # The QCheckBox draws no text itself; the label shows it in full.
        self.assertEqual(QCheckBox.text(box), "")
        for mode, text in (
            ("raw", "Kiírás utáni teljes visszaolvasás és ellenőrzés"),
            ("windows", "USB-re másolt fájlok teljes SHA-256 visszaellenőrzése"),
        ):
            with self.subTest(mode=mode):
                window.select_mode(mode)
                self.assertEqual(box.text(), text)
                self.assertEqual(label.text(), text)
                self.assertEqual(box.accessibleName(), text)
        box.setFocus()
        QApplication.processEvents()
        before = box.isChecked()
        QTest.keyClick(box, Qt.Key.Key_Space)
        self.assertEqual(box.isChecked(), not before)
        self.assertIs(QApplication.focusWidget(), box)
        self.assertTrue(label.property("checkFocus"))

    def test_disabled_verify_label_follows_the_box_and_stays_readable(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        import theme

        window = self.make_window()
        window.show()
        QApplication.processEvents()
        box = window.verify_checkbox
        box.setEnabled(False)
        QApplication.processEvents()
        self.assertFalse(box.label.isEnabled())
        before = box.isChecked()
        QTest.mouseClick(box.label, Qt.MouseButton.LeftButton)
        self.assertEqual(box.isChecked(), before)
        self.assertIn("QLabel#checkBoxLabel:disabled { color: ", window.styleSheet())
        for name, palette in (("light", theme.light_palette()), ("dark", theme.dark_palette())):
            with self.subTest(palette=name):
                tokens = theme.compute_tokens(palette)
                self.assertGreaterEqual(
                    theme.contrast_ratio(tokens["disabled_text"], tokens["window"]), theme.NON_TEXT_CONTRAST
                )
                self.assertNotEqual(tokens["disabled_text"].name(), tokens["text"].name())
        box.setEnabled(True)
        self.assertTrue(box.label.isEnabled())

    def test_mode_buttons_keep_text_api_click_focus_and_state(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QPushButton

        window = self.make_window()
        window.show()
        QApplication.processEvents()
        raw, windows = window.raw_button, window.windows_button
        self.assertEqual(raw.text(), "Lemezkép közvetlen kiírása")
        self.assertEqual(windows.text(), "Windows telepítő (NTFS)")
        for button in (raw, windows):
            self.assertIsInstance(button, QPushButton)
            self.assertEqual(QPushButton.text(button), "")  # drawn by the label
            self.assertEqual(button.label.text(), button.text())
            self.assertEqual(button.accessibleName(), button.text())
            self.assertTrue(button.focusPolicy() & Qt.FocusPolicy.TabFocus)
            self.assertTrue(button.label.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        # A click on the text reaches the button.
        QTest.mouseClick(windows, Qt.MouseButton.LeftButton, pos=windows.label.geometry().center())
        self.assertTrue(windows.isChecked())
        self.assertFalse(raw.isChecked())
        self.assertEqual(window.selected_worker_mode(), "windows")
        self.assertEqual(windows.label.font().weight(), QFont.Weight(650))
        self.assertTrue(windows.label.property("checked"))
        self.assertEqual(raw.label.font().weight(), QFont.Weight.Normal)
        # Space on the focused button.
        raw.setFocus()
        QTest.keyClick(raw, Qt.Key.Key_Space)
        self.assertTrue(raw.isChecked())
        self.assertEqual(window.selected_worker_mode(), "raw")
        # The label follows the disabled state.
        raw.setEnabled(False)
        self.assertFalse(raw.label.isEnabled())
        raw.setEnabled(True)
        self.assertTrue(raw.label.isEnabled())
        self.assertIn('QLabel#buttonLabel:disabled { color: ', window.styleSheet())
        self.assertIn('QLabel#buttonLabel[checked="true"] { color: ', window.styleSheet())

    def test_legacy_boot_mode_passes_windows_bios_and_warns_about_uefi(self):
        window, image = self.windows_iso_window()
        window.boot_mode_combo.setCurrentIndex(1)
        window.verify_checkbox.setChecked(True)
        warning = self.start_and_capture(window, image)
        args = window.operation_controller.process.arguments()
        self.assertEqual(args[1:5], ["windows-bios", str(image.resolve()), "/dev/disk/by-id/usb-Test_S1-0:0", "1"])
        details = warning.call_args_list[0].args[1]
        self.assertIn("indítási mód: Legacy BIOS (MBR)", details)
        self.assertIn("Legacy BIOS / CSM indításhoz készül", details)
        # The GUI text revision (K-T5) keeps the warning in one sentence and
        # drops the partition description and the NTFS firmware remark.
        self.assertIn("\n\nFIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül; UEFI-s géphez az "
                      "UEFI (GPT) indítási módot használd.", details)
        self.assertNotIn("MBR-t hoz létre", details)
        self.assertIn("UEFI (GPT) indítási módot használd", details)
        self.assertNotIn("UEFI módban NEM", details)

    def test_legacy_only_iso_starts_the_bios_worker_with_its_own_warning(self):
        window = self.make_window()
        window.select_mode("windows")
        image = self.make_image("win7.iso")
        self.select_image(window, image, True, uefi_block="windows7")
        warning = self.start_and_capture(window, image)
        args = window.operation_controller.process.arguments()
        self.assertEqual(args[1], "windows-bios")
        details = warning.call_args_list[0].args[1]
        self.assertIn("indítási mód: Legacy BIOS (MBR)", details)
        self.assertIn("Ehhez az ISO-hoz az UEFI (GPT) mód nem használható", details)
        self.assertNotIn("UEFI (GPT) indítási módot használd", details)

    def test_uefi_start_is_refused_for_a_legacy_only_iso_before_the_password_prompt(self):
        # The selector does not offer it; this guards the start itself.
        window = self.make_window()
        window.select_mode("windows")
        image = self.make_image("win7.iso")
        self.select_image(window, image, True, uefi_block="windows7")
        window.boot_mode_combo.setCurrentIndex(0)
        self.assertEqual(window.selected_worker_mode(), "windows")
        confirm = self.start_and_capture(window, image)
        self.assertIsNone(window.operation_controller.process)
        confirm.assert_not_called()
        self.assertEqual(confirm.warning.call_args.args[1], texts.gui_text("gui.boot_mode.uefi_unavailable_title"))
        self.assertIn(self.BLOCK_HINTS["windows7"], confirm.warning.call_args.args[2])

    def test_finished_operation_keeps_the_uefi_restriction(self):
        window = self.make_window()
        window.select_mode("windows")
        image = self.make_image("win7.iso")
        self.select_image(window, image, True, uefi_block="x86")
        self.start_and_capture(window, image)
        window.set_busy(False)
        self.assertTrue(window.boot_mode_combo.isEnabled())
        self.assertFalse(window.boot_mode_combo.model().item(0).isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")

    def test_legacy_start_is_refused_when_grub_disappeared(self):
        window, image = self.windows_iso_window()
        window.boot_mode_combo.setCurrentIndex(1)
        warning = self.start_and_capture(window, image, grub_available=False).warning
        self.assertIsNone(window.operation_controller.process)
        self.assertEqual(warning.call_args.args[1], "Hiányzó GRUB")
        self.assertIn("sudo pacman -S grub", warning.call_args.args[2])
        # For an ISO that allows UEFI the earlier advice stays.
        self.assertIn("vagy válaszd az UEFI (GPT) indítási módot", warning.call_args.args[2])

    def test_raw_mode_still_passes_the_raw_worker_mode(self):
        window = self.make_window()
        image = self.make_image("linux.img")
        self.select_image(window, image, False)
        self.start_and_capture(window, image)
        self.assertEqual(window.operation_controller.process.arguments()[1], "raw")

    def test_finished_operation_restores_the_selector_state(self):
        window, image = self.windows_iso_window()
        window.boot_mode_combo.setCurrentIndex(1)
        self.start_and_capture(window, image)
        self.assertFalse(window.boot_mode_combo.isEnabled())
        window.set_busy(False)
        self.assertTrue(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.selected_worker_mode(), "windows-bios")



class CancelBeforeAuthenticationTests(unittest.TestCase):
    """Megszakítás while pkexec still authenticates: the user is told when it
    takes effect; the cancel protocol (a cancel line on stdin) is unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def make_window(self, worker_started):
        from unittest.mock import MagicMock

        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        window = gui.MainWindow()
        window.refresh_timer.stop()
        window.device_controller.lsblk_timeout_timer.stop()
        self.addCleanup(window.deleteLater)
        window.operation_controller.process = MagicMock()
        window.operation_controller._worker_started = worker_started
        self.addCleanup(setattr, window.operation_controller, "process", None)
        return window

    def test_before_the_worker_started(self):
        window = self.make_window(False)
        window.operation_controller._send_cancel_request()
        self.assertEqual(window.status_label.text(), texts.gui_text("gui.cancel.pending_authentication"))
        self.assertIn(texts.gui_text("gui.cancel.before_authentication"), window.log.toPlainText())
        window.operation_controller.process.write.assert_called_once_with(b"cancel\n")
        window.operation_controller.process.closeWriteChannel.assert_called_once_with()

    def test_after_the_worker_started_unchanged(self):
        window = self.make_window(True)
        window.operation_controller._send_cancel_request()
        self.assertEqual(window.status_label.text(), "Biztonságos megszakítás kérése…")
        self.assertNotIn(texts.gui_text("gui.cancel.before_authentication"), window.log.toPlainText())
        window.operation_controller.process.write.assert_called_once_with(b"cancel\n")



class HungarianConfirmationButtonsTests(unittest.TestCase):
    """The four confirmations had Qt's English Yes/Cancel (no Qt catalogue is
    loaded); they now have tr() labels, and the safe choice is the default."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def make_window(self):
        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        window = gui.MainWindow()
        window.refresh_timer.stop()
        window.device_controller.lsblk_timeout_timer.stop()
        self.addCleanup(window.deleteLater)
        return window

    def test_buttons_are_hungarian_and_the_safe_one_is_default(self):
        window = self.make_window()
        box = window.confirmation_box("Cím", "Szöveg", texts.gui_text("gui.button.stop_and_close"),
                                      texts.gui_text("gui.button.continue"))
        self.addCleanup(box.deleteLater)
        labels = sorted(button.text().replace("&", "") for button in box.buttons())
        self.assertEqual(labels, ["Folytatás", "Megszakítás és bezárás"])
        self.assertNotIn("Yes", labels)
        self.assertEqual(box.defaultButton().text(), "Folytatás")
        self.assertIs(box.escapeButton(), box.defaultButton())
        self.assertEqual(box.buttonRole(box.defaultButton()), gui.QMessageBox.ButtonRole.RejectRole)

    def test_confirm_returns_true_only_for_the_accept_button(self):
        window = self.make_window()
        for role, expected in ((gui.QMessageBox.ButtonRole.AcceptRole, True),
                               (gui.QMessageBox.ButtonRole.RejectRole, False)):
            with self.subTest(role=role):
                def exec_and_click(box, role=role):
                    for button in box.buttons():
                        if box.buttonRole(button) == role:
                            button.click()
                    return 0
                with patch.object(gui.QMessageBox, "exec", exec_and_click):
                    self.assertIs(window.confirm("Cím", "Szöveg", "Igen", "Mégse"), expected)

    def test_every_confirmation_uses_hungarian_buttons(self):
        window = self.make_window()
        from unittest.mock import MagicMock

        window.operation_controller.process = MagicMock()
        self.addCleanup(setattr, window.operation_controller, "process", None)
        with patch.object(gui.MainWindow, "confirm", return_value=False) as confirm:
            window.cancel_operation()
            window.close()
        buttons = [call.args[2:] for call in confirm.call_args_list]
        self.assertEqual(buttons, [("Megszakítás", "Folytatás"), ("Megszakítás és bezárás", "Folytatás")])
        window.operation_controller.process.write.assert_not_called()  # rejected: nothing sent
        source = Path(gui.__file__).read_text(encoding="utf-8")
        self.assertNotIn("StandardButton.Yes", source)



class ConfirmationTextByStateTests(unittest.TestCase):
    """Before the worker started (pkexec still authenticates) the close and
    Megszakítás confirmations say what is certain and what is not; after it
    started the earlier conservative texts stay."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def texts(self, worker_started):
        from unittest.mock import MagicMock

        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        window = gui.MainWindow()
        window.refresh_timer.stop()
        window.device_controller.lsblk_timeout_timer.stop()
        self.addCleanup(window.deleteLater)
        window.operation_controller.process = MagicMock()
        window.operation_controller._worker_started = worker_started
        self.addCleanup(setattr, window.operation_controller, "process", None)
        with patch.object(gui.MainWindow, "confirm", return_value=False) as confirm:
            window.cancel_operation()
            window.close()
        window.operation_controller.process.write.assert_not_called()
        return [call.args[1] for call in confirm.call_args_list]

    def test_before_the_worker_started(self):
        cancel, close = self.texts(False)
        self.assertEqual(cancel, texts.gui_text("gui.cancel.confirm_before_start"))
        self.assertEqual(close, texts.gui_text("gui.close.before_start"))
        for text in (cancel, close):
            self.assertIn("az írás nem kezdődött el", text)
            # Certain only for the Mégse of the authentication dialog.
            self.assertIn("Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk", text)
            # The cancel itself: expected, not promised (worker reader thread).
            self.assertIn("várhatóan a lemez módosítása előtt", text)
            self.assertIn("ez nem garantált", text)
            self.assertNotIn("azonnal", text)
        self.assertTrue(close.endswith("Megszakítod és bezárod?"))
        self.assertTrue(cancel.endswith("Biztosan megszakítod?"))

    def test_after_the_worker_started_unchanged(self):
        cancel, close = self.texts(True)
        self.assertTrue(cancel.startswith("A műveletet biztonságos írási határon állítjuk le."))
        self.assertTrue(close.startswith("Bezárás előtt biztonságosan megszakítjuk a pendrive készítését."))

    def test_status_and_log_promise_nothing_more(self):
        status = texts.gui_text("gui.cancel.pending_authentication")
        log = texts.gui_text("gui.cancel.before_authentication")
        self.assertEqual(status, "Megszakítás kérve; a hitelesítés után érvényesül.")
        self.assertNotIn("azonnal", log)
        self.assertIn("nem szigorúan garantált", log)


class DiagnosticsWindowTests(unittest.TestCase):
    """T3: the diagnostics button, its read-only window and the clipboard.
    No real program runs: build_report is replaced, or gets a fake runner."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def make_window(self):
        start_patcher = patch.object(QProcess, "start")
        start_patcher.start()
        self.addCleanup(start_patcher.stop)
        window = gui.MainWindow()

        def dispose_window():
            if isValid(window):
                if window._diagnostics_collector is not None:
                    window._diagnostics_collector.wait(5000)
                window.close()
                window.refresh_timer.stop()
                window.device_controller.lsblk_timeout_timer.stop()
                window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose_window)
        return window

    def open_and_wait(self, window, report="BootMediaKit diagnostics\nformat: 1\n"):
        with patch.object(gui.diagnostics, "build_report", return_value=report) as build:
            window.open_diagnostics()
            collector = window._diagnostics_collector
            self.assertIsNotNone(collector)
            self.assertFalse(window.diagnostics_button.isEnabled())
            self.assertTrue(collector.wait(5000))
            for _ in range(5):
                QApplication.processEvents()
        return window._diagnostics_dialog, build

    def test_button_sits_in_the_log_header_and_follows_the_busy_state(self):
        window = self.make_window()
        self.assertEqual(window.diagnostics_button.text(), texts.gui_text("gui.diagnostics.button"))
        self.assertEqual(window.diagnostics_button.toolTip(), texts.gui_text("gui.diagnostics.button_tooltip"))
        self.assertTrue(window.diagnostics_button.isEnabled())
        window.set_busy(True)
        self.assertFalse(window.diagnostics_button.isEnabled())
        window.set_busy(False)
        self.assertTrue(window.diagnostics_button.isEnabled())

    def test_window_is_read_only_and_copies_exactly_the_shown_text(self):
        window = self.make_window()
        report = "BootMediaKit diagnostics\nformat: 1\nkernel: 7.0\n"
        dialog, build = self.open_and_wait(window, report)
        build.assert_called_once()
        self.assertTrue(dialog.text_view.isReadOnly())
        self.assertEqual(dialog.windowTitle(), texts.gui_text("gui.diagnostics.title"))
        self.assertEqual(dialog.text_view.toPlainText(), report)
        self.assertEqual(dialog.status.text(), texts.gui_text("gui.diagnostics.ready"))
        self.assertTrue(dialog.copy_button.isEnabled())
        self.assertTrue(window.diagnostics_button.isEnabled())
        gui.QGuiApplication.clipboard().setText("")
        dialog.copy_button.click()
        self.assertEqual(gui.QGuiApplication.clipboard().text(), dialog.text_view.toPlainText())
        self.assertEqual(dialog.status.text(), texts.gui_text("gui.diagnostics.copied"))
        dialog.close_button.click()
        self.assertFalse(dialog.isVisible())

    def test_the_report_is_shown_in_a_fixed_pitch_font_of_the_window_size(self):
        from PySide6.QtGui import QFontMetricsF

        window = self.make_window()
        dialog, _build = self.open_and_wait(window)
        font = dialog.text_view.font()
        metrics = QFontMetricsF(font)
        self.assertEqual(metrics.horizontalAdvance("i" * 10), metrics.horizontalAdvance("W" * 10))
        self.assertEqual(font.pointSizeF(), dialog.font().pointSizeF())

    def test_no_program_code_asks_the_platform_for_its_fixed_font(self):
        # Seen on Debian 13 XFCE: with Qt's GTK3 platform theme one
        # QFontDatabase.systemFont(FixedFont) call (the diagnostics window's)
        # turned the platform's general font into monospace; at the next
        # system theme switch the application font followed, and the image
        # field, the combo boxes and the log changed to a fixed-pitch font
        # (measured on Qt 6.8.2 and 6.12.1). The fixed-pitch font is built
        # from a family name instead.
        import ast

        root = Path(gui.__file__).resolve().parent
        files = sorted([*root.glob("*.py"), *(root / "bmk_gui").glob("*.py")])
        self.assertIn(root / "bmk_gui" / "dialogs.py", files)
        uses = []
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            uses += [f"{path.relative_to(root)}:{node.lineno}" for node in ast.walk(tree)
                     if (isinstance(node, ast.Attribute) and node.attr in {"FixedFont", "systemFont"})
                     or (isinstance(node, ast.Name) and node.id in {"FixedFont", "systemFont"})]
        self.assertEqual(uses, [])

    def test_copy_waits_for_the_report(self):
        window = self.make_window()
        dialog = dialogs.DiagnosticsDialog(window)
        self.assertFalse(dialog.copy_button.isEnabled())
        self.assertEqual(dialog.status.text(), texts.gui_text("gui.diagnostics.collecting"))

    def test_no_diagnostics_while_an_operation_runs(self):
        window = self.make_window()
        window.operation_controller.process = QProcess(window)
        try:
            with patch.object(dialogs, "DiagnosticsCollector") as collector:
                window.open_diagnostics()
            collector.assert_not_called()
        finally:
            window.operation_controller.process = None

    def test_last_operation_is_recorded_from_the_worker_events(self):
        window = self.make_window()
        device = {"path": "/dev/sdx", "model": "M", "partitions": []}
        window.operation_controller.record_operation_start("windows", Path("/tmp/x.iso"), device)
        for event in (
            {"message": "a", "percent": 0, "msg_id": "worker.started", "worker_started": True},
            {"message": "b", "percent": 9, "msg_id": "worker.ntfs.mounting_ntfs3"},
            {"message": "c", "error": "lsblk: hiba", "msg_id": "worker.failed"},
        ):
            window.operation_controller.record_operation_event(event)
        window.operation_controller._worker_started = True
        window.operation_controller.record_operation_end("not_modified", 1)
        info = window.diagnostics_input().operation
        self.assertEqual(info.mode, "windows-uefi")
        self.assertEqual(info.result, "failed")
        self.assertEqual(info.exit_code, 1)
        self.assertEqual(info.target_state, "not_modified")
        self.assertEqual(info.error_msg_id, "worker.failed")
        self.assertEqual(info.error_text, "lsblk: hiba")
        self.assertEqual(
            list(info.events),
            [("worker.started", 0), ("worker.ntfs.mounting_ntfs3", 9), ("worker.failed", None)],
        )

    def test_report_from_the_gui_state_holds_no_canary_value(self):
        # End to end: the GUI's own collection of identifying values feeds
        # the real report builder (with fake programs); nothing leaks.
        window = self.make_window()
        model, serial, label = "GuiCanaryModel", "GUICANARYSERIAL77", "GUICANARYLABEL"
        image = "/home/guicanaryuser/Képek/guicanary image.iso"
        by_id = f"/dev/disk/by-id/usb-{model}_{serial}-0:0"
        disk = {
            "path": "/dev/sdx", "name": "/dev/sdx", "type": "disk", "size": 8 * 1024 ** 3, "model": model,
            "serial": serial, "wwn": "", "tran": "usb", "rm": True,
            "children": [{"path": "/dev/sdx1", "name": "/dev/sdx1", "type": "part", "label": label,
                          "partlabel": None, "mountpoints": [f"/run/media/guicanaryuser/{label}"]}],
        }
        window.device_controller._lsblk_devices = [disk]
        device = {"path": "/dev/sdx", "model": model, "serial": serial, "by_id": by_id, "size": disk["size"],
                  "tran": "usb", "rm": True, "partitions": disk["children"]}
        window.device_controller.current_device = device
        window.iso_edit.setText(image)
        window.operation_controller.record_operation_start("windows", Path(image), device)
        window.operation_controller.record_operation_event({"message": "x", "error": f"lsblk: {by_id}: Nincs ilyen fájl vagy könyvtár",
                                       "msg_id": "worker.failed"})
        data = window.diagnostics_input()

        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "tool 1.0\n", "")

        text = gui.diagnostics.build_report(
            data, runner=runner, which=lambda name: f"/usr/bin/{name}",
            environ={"HOME": "/home/guicanaryuser", "USER": "guicanaryuser"},
        )
        lowered = text.lower()
        for canary in (model, serial, label, "guicanaryuser", "guicanary image", "képek", "/dev/sdx"):
            self.assertNotIn(canary.lower(), lowered, msg=f"személyes adat maradt: {canary}")
        self.assertIn("error: lsblk: <ID>: Nincs ilyen fájl vagy könyvtár", text)
        self.assertIn("mode: windows-uefi", text)


def fake_disk(path, serial="", *, size=16 * 1024 ** 3, model="Flash", vendor="Vendor", maj_min="8:32", wwn=""):
    return {
        "path": path, "name": path, "type": "disk", "size": size, "model": model, "vendor": vendor,
        "serial": serial, "wwn": wwn, "tran": "usb", "rm": True, "ro": False, "maj:min": maj_min,
        "children": [],
    }


class DeviceSelectionTests(unittest.TestCase):
    """The selected target never moves to another drive (the item after T3).

    Fake lsblk answers are fed to _populate_devices the way a refresh does
    (with the combo's current data); the disk sequence number stands for one
    plug-in session and changes when a drive is plugged in again.
    """

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        start_patcher = patch.object(QProcess, "start")
        start_patcher.start()
        self.addCleanup(start_patcher.stop)
        self.diskseq = {}
        for name, value in (
            ("read_diskseq", lambda maj_min: self.diskseq.get(maj_min, "")),
            ("device_by_id", lambda path: ""),
        ):
            patcher = patch.object(devices, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.window = gui.MainWindow()
        self.window.refresh_timer.stop()
        self.window.device_controller.lsblk_timeout_timer.stop()
        self.window.device_controller._lsblk_request_active = False

        def dispose():
            if isValid(self.window):
                self.window.close()
                self.window.deleteLater()
                QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                QApplication.processEvents()

        self.addCleanup(dispose)

    # -- helpers -------------------------------------------------------------
    def refresh(self, *disks):
        self.window.device_controller._populate_devices(list(disks), self.window.device_combo.currentData(), True)

    def plug(self, disk, seq):
        self.diskseq[disk["maj:min"]] = str(seq)
        return disk

    def choose(self, path):
        combo = self.window.device_combo
        for index in range(combo.count()):
            if combo.itemData(index)["path"] == path:
                combo.setCurrentIndex(index)
                combo.activated.emit(index)
                return
        self.fail(f"nincs a listában: {path}")

    def selected(self):
        data = self.window.device_combo.currentData()
        return data["path"] if data else None

    def assert_nothing_selected(self):
        self.assertEqual(self.window.device_combo.currentIndex(), -1)
        self.assertIsNone(self.window.device_controller.current_device)
        self.assertFalse(self.window.start_button.isEnabled())

    def assert_lost_notice(self, kind="gui.device.lost"):
        window = self.window
        expected_start = texts.gui_text(kind).split("{device}")[0]
        # The notice wraps in its own label and replaces the detail line.
        self.assertFalse(window.device_notice.isHidden())
        self.assertTrue(window.device_detail.isHidden())
        self.assertTrue(window.device_notice.wordWrap())
        self.assertTrue(window.device_notice.text().startswith(expected_start))
        self.assertIn(self.window.device_controller._lost_device["label"], window.device_notice.text())
        self.assertEqual(window.device_notice.property("state"), "warning")
        self.assertEqual(window.status_label.text(), texts.gui_text("gui.device.lost_status"))
        self.assertEqual(window._status_state, "warning")

    # -- a)-e) automatic choice ---------------------------------------------
    def test_a_one_drive_at_start_is_selected(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        self.refresh(x)
        self.assertEqual(self.selected(), "/dev/sdb")
        self.assertTrue(self.window.start_button.isEnabled())

    def test_b_first_drive_after_an_empty_list_is_selected(self):
        self.refresh()
        self.assert_nothing_selected()
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        self.refresh(x)
        self.assertEqual(self.selected(), "/dev/sdb")

    def test_c_several_drives_at_start_select_nothing(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(x, y)
        self.assert_nothing_selected()
        self.assertEqual(self.window.device_combo.placeholderText(), texts.gui_text("gui.device.choose"))
        self.choose("/dev/sdc")
        self.assertEqual(self.selected(), "/dev/sdc")
        self.assertTrue(self.window.start_button.isEnabled())

    def test_d_lost_drive_is_not_replaced_by_the_remaining_one(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(x, y)
        self.choose("/dev/sdc")
        self.refresh(x)
        self.assert_nothing_selected()
        self.assert_lost_notice()
        self.refresh(x)
        self.assert_nothing_selected()
        self.assert_lost_notice()

    def test_d_lost_drive_then_empty_list_then_a_new_drive_selects_nothing(self):
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(y)
        self.assertEqual(self.selected(), "/dev/sdc")
        self.refresh()
        self.assert_nothing_selected()
        z = self.plug(fake_disk("/dev/sdd", "Z1", maj_min="8:48", model="Other"), 3)
        self.refresh(z)
        self.assert_nothing_selected()
        self.assert_lost_notice()

    def test_e_another_drive_does_not_change_the_selection(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        self.refresh(x)
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(y, x)  # the new drive first in the list
        self.assertEqual(self.selected(), "/dev/sdb")

    # -- reselection and its fail-closed cases ------------------------------
    def test_returning_drive_is_reselected_under_a_new_name(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        y = self.plug(fake_disk("/dev/sdd", "Y1", maj_min="8:48"), 2)
        self.refresh(x, y)
        self.choose("/dev/sdd")
        self.refresh(x)
        self.assert_nothing_selected()
        back = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 5)  # sdd -> sdc
        self.window.log.clear()
        self.refresh(x, back)
        self.assertEqual(self.selected(), "/dev/sdc")
        self.assertTrue(self.window.start_button.isEnabled())
        self.assertEqual(self.window.status_label.text(), texts.gui_text("gui.device.reselected"))
        self.assertTrue(self.window.device_notice.isHidden())
        self.assertFalse(self.window.device_detail.isHidden())
        self.refresh(x, back)
        self.assertEqual(self.window.log.toPlainText().count(texts.gui_text("gui.device.reselected")), 1)

    def test_reused_name_with_another_drive_is_not_selected(self):
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        self.refresh(x, y)
        self.choose("/dev/sdc")
        z = self.plug(fake_disk("/dev/sdc", "Z1", maj_min="8:32", model="Other"), 7)
        self.refresh(x, z)
        self.assert_nothing_selected()
        self.assert_lost_notice()

    def test_two_drives_with_the_same_key_are_not_reselected(self):
        y = self.plug(fake_disk("/dev/sdc", "SAME", maj_min="8:32"), 2)
        self.refresh(y)
        self.refresh()
        twin_a = self.plug(fake_disk("/dev/sdc", "SAME", maj_min="8:32"), 8)
        twin_b = self.plug(fake_disk("/dev/sdd", "SAME", maj_min="8:48"), 9)
        self.refresh(twin_a, twin_b)
        self.assert_nothing_selected()
        self.assert_lost_notice()

    def test_drive_without_serial_or_wwn_is_never_reselected(self):
        y = self.plug(fake_disk("/dev/sdc", "", maj_min="8:32"), 2)
        self.refresh(y)
        self.assertEqual(self.selected(), "/dev/sdc")
        self.refresh()
        self.assert_nothing_selected()
        self.assert_lost_notice("gui.device.lost_no_id")
        back = self.plug(fake_disk("/dev/sdc", "", maj_min="8:32"), 6)
        self.refresh(back)
        self.assert_nothing_selected()

    def test_same_serial_but_other_size_model_or_vendor_is_not_the_same_drive(self):
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(y)
        self.refresh()
        for other in (
            fake_disk("/dev/sdc", "Y1", maj_min="8:32", size=8 * 1024 ** 3),
            fake_disk("/dev/sdc", "Y1", maj_min="8:32", model="Other"),
            fake_disk("/dev/sdc", "Y1", maj_min="8:32", vendor="Else"),
        ):
            with self.subTest(other=other):
                self.refresh(self.plug(other, 9))
                self.assert_nothing_selected()

    def test_wwn_alone_is_a_stable_key(self):
        y = self.plug(fake_disk("/dev/sdc", "", wwn="0x5000", maj_min="8:32"), 2)
        self.refresh(y)
        self.refresh()
        self.assert_lost_notice()
        self.refresh(self.plug(fake_disk("/dev/sdd", "", wwn="0x5000", maj_min="8:48"), 3))
        self.assertEqual(self.selected(), "/dev/sdd")

    def test_manual_choice_ends_the_notice(self):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(x, y)
        self.choose("/dev/sdc")
        self.refresh(x)
        self.assert_lost_notice()
        self.choose("/dev/sdb")
        self.assertEqual(self.selected(), "/dev/sdb")
        self.assertTrue(self.window.device_notice.isHidden())
        self.assertFalse(self.window.device_detail.isHidden())
        self.assertEqual(self.window.status_label.text(), "Készen áll.")
        self.assertEqual(self.window._status_state, "idle")
        # The lost drive returning later does not take the selection back.
        self.refresh(x, self.plug(fake_disk("/dev/sdd", "Y1", maj_min="8:48"), 4))
        self.assertEqual(self.selected(), "/dev/sdb")

    def test_refresh_button_keeps_the_selection(self):
        calls = []
        self.window.refresh_devices = lambda *args, **kwargs: calls.append((args, kwargs))
        self.window.refresh_button.setEnabled(True)
        self.window.refresh_button.click()
        self.assertEqual(calls, [((), {"preserve_selection": True})])

    # -- the confirmation dialog --------------------------------------------
    def start_with_drive_vanishing_in_confirmation(self, vanish):
        x = self.plug(fake_disk("/dev/sdb", "X1", maj_min="8:16"), 1)
        y = self.plug(fake_disk("/dev/sdc", "Y1", maj_min="8:32"), 2)
        self.refresh(x, y)
        self.choose("/dev/sdc")
        image = Path(tempfile.mkdtemp(prefix="bmk-test-")) / "linux.img"
        image.write_bytes(b"\0" * 1024)
        self.window.select_mode("raw")
        self.window.iso_edit.setText(str(image))

        def confirm(*_args):
            if vanish:
                self.refresh(x)  # the timer refreshes behind the modal dialog
            return True

        with patch.object(gui.MainWindow, "confirm", side_effect=confirm), patch.object(
            gui.QMessageBox, "warning"
        ) as warning, patch.object(gui.QMessageBox, "critical") as critical, patch.object(
            operation_controller, "PRIVILEGED_WRAPPER", Path("/nonexistent/bmk-test-wrapper")
        ):
            self.window.start_operation()
        return warning, critical

    def test_drive_vanishing_during_confirmation_stops_before_pkexec(self):
        warning, _critical = self.start_with_drive_vanishing_in_confirmation(True)
        warning.assert_called_once()
        self.assertEqual(warning.call_args.args[1], texts.gui_text("gui.device.changed_title"))
        self.assertEqual(warning.call_args.args[2], texts.gui_text("gui.device.changed_during_confirmation"))
        self.assertIsNone(self.window.operation_controller.process)

    def test_unchanged_drive_passes_the_check_after_confirmation(self):
        warning, critical = self.start_with_drive_vanishing_in_confirmation(False)
        warning.assert_not_called()
        critical.assert_called_once()  # the next check: the test wrapper path does not exist
        self.assertIsNone(self.window.operation_controller.process)


class RawIa32WarningTests(unittest.TestCase):
    """RAW mode hint for an image with only a 32-bit UEFI loader (smaller
    proposals): shown under the image, never blocks the write."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = gui.MainWindow()
        self.window.refresh_timer.stop()
        self.window.device_controller.lsblk_timeout_timer.stop()
        self.addCleanup(self.window.deleteLater)
        self.image = Path(tempfile.mkdtemp(prefix="bmk-test-")) / "linux32.img"
        self.image.write_bytes(b"\0" * 4096)

    def inspect(self, ia32_only):
        with patch.object(gui, "is_windows_install_iso", return_value=False), patch.object(
            gui, "ia32_only_uefi_loader", return_value=ia32_only
        ) as probe:
            self.window.inspect_image(str(self.image))
        probe.assert_called_once()

    def test_warning_appears_in_raw_mode_and_goes_with_another_image(self):
        warning = texts.gui_text("gui.mode.raw_ia32_only")
        label = self.window.image_warning
        self.window.select_mode("raw")
        self.inspect(True)
        self.assertEqual(label.text(), warning)
        self.assertFalse(label.isHidden())
        self.assertTrue(label.wordWrap())
        self.assertEqual(label.property("state"), "warning")
        self.window.select_mode("windows")
        self.assertTrue(label.isHidden())
        self.window.select_mode("raw")
        self.assertFalse(label.isHidden())
        self.inspect(False)
        self.assertTrue(label.isHidden())
        self.assertNotIn(warning, self.window.mode_description.text())

    def test_the_hint_does_not_block_the_write(self):
        self.window.select_mode("raw")
        self.inspect(True)
        self.window.iso_edit.setText(str(self.image))
        self.window.device_controller.current_device = {"path": "/dev/sdx", "size": 8 * 1024 ** 3, "partitions": [], "mounts": []}
        with patch.object(gui.MainWindow, "confirm", return_value=False) as confirm, patch.object(
            gui.QMessageBox, "warning"
        ) as warning, patch.object(gui.QMessageBox, "critical") as critical:
            self.window.start_operation()
        warning.assert_not_called()
        critical.assert_not_called()
        confirm.assert_called_once()


class WindowsInstallerStateTests(unittest.TestCase):
    """Windows mode with an ISO that 7z lists without an install image: the
    write is blocked before the password prompt; an ISO 7z cannot list is
    left to the worker with a note (fake 7z results, offscreen)."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = gui.MainWindow()
        self.window.refresh_timer.stop()
        self.window.device_controller.lsblk_timeout_timer.stop()
        self.addCleanup(self.window.deleteLater)
        self.window.device_controller.current_device = {"path": "/dev/sdx", "size": 16 * 1024 ** 3, "model": "M", "serial": "S",
                                      "wwn": "", "tran": "usb", "rm": True, "maj_min": "8:16", "diskseq": "1",
                                      "by_id": "", "partitions": [], "mounts": []}
        self.image = Path(tempfile.mkdtemp(prefix="bmk-test-")) / "image.iso"
        self.image.write_bytes(b"\0" * 4096)

    def choose(self, state):
        with patch.object(gui, "is_windows_install_iso", return_value=state == "windows"), patch.object(
            gui, "windows_installer_state", return_value=state
        ), patch.object(gui, "windows_uefi_block", return_value=None), patch.object(
            gui, "ia32_only_uefi_loader", return_value=False
        ):
            self.window.inspect_image(str(self.image))
            self.window.iso_edit.setText(str(self.image))
        self.window.update_boot_mode_controls()

    def test_not_a_windows_installer_blocks_the_windows_mode_only(self):
        window = self.window
        window.select_mode("windows")
        self.choose("not_windows")
        self.assertFalse(window.start_button.isEnabled())
        self.assertEqual(window.mode_description.text(), texts.gui_text("gui.mode.windows_not_installer"))
        self.assertEqual(window.mode_description.property("state"), "warning")
        self.assertFalse(window.boot_mode_combo.isEnabled())
        self.assertEqual(window.boot_mode_combo.currentData(), "uefi")
        window.select_mode("raw")
        self.assertTrue(window.start_button.isEnabled())
        self.assertNotEqual(window.mode_description.property("state"), "warning")
        window.select_mode("windows")
        self.assertFalse(window.start_button.isEnabled())

    def test_start_operation_stops_before_the_password_prompt(self):
        window = self.window
        window.select_mode("windows")
        self.choose("not_windows")
        with patch.object(gui.MainWindow, "confirm") as confirm, patch.object(gui.QMessageBox, "warning") as warning:
            window.start_operation()
        confirm.assert_not_called()
        warning.assert_called_once()
        self.assertEqual(warning.call_args.args[1], texts.gui_text("gui.mode.windows_not_installer_title"))
        self.assertIsNone(window.operation_controller.process)

    def test_unknown_iso_is_left_to_the_worker_with_a_note(self):
        window = self.window
        window.select_mode("windows")
        self.choose("unknown")
        self.assertTrue(window.start_button.isEnabled())
        self.assertTrue(window.mode_description.text().endswith(texts.gui_text("gui.mode.windows_unverified")))
        with patch.object(gui.MainWindow, "confirm", return_value=False) as confirm, patch.object(
            gui.QMessageBox, "warning"
        ) as warning:
            window.start_operation()
        warning.assert_not_called()
        confirm.assert_called_once()

    def test_windows_installer_is_unchanged(self):
        window = self.window
        window.select_mode("windows")
        self.choose("windows")
        self.assertTrue(window.start_button.isEnabled())
        self.assertNotIn(texts.gui_text("gui.mode.windows_unverified"), window.mode_description.text())
        self.assertNotEqual(window.mode_description.property("state"), "warning")


if __name__ == "__main__":
    unittest.main()
