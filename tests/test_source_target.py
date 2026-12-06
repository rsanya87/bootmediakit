"""Source image on the target drive, before the password prompt (T11).

The detection (bmk_gui/devices.source_on_target) runs on a fake mountinfo
and a fake os.stat; the window tests use the real signal path (the drive
list's refresh, the source field, start_operation) with fake drives.
Only a certain collision blocks; everything else is left to the worker's
fail-closed ensure_source_not_on_target, which is not changed.
"""

import ast
import contextlib
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="bmk-test-config-")
ROOT = Path(__file__).resolve().parents[1]
TESTS = Path(__file__).resolve().parent
for path in (str(ROOT), str(TESTS)):
    if path not in sys.path:
        sys.path.insert(0, path)

from PySide6.QtCore import QEvent, QProcess
from PySide6.QtWidgets import QApplication
from shiboken6 import isValid

import app as gui
from bmk_gui import devices, texts
from gui_sources import gui_code_files

ON = devices.SOURCE_ON_TARGET
OFF = devices.SOURCE_NOT_ON_TARGET
UNDECIDED = devices.SOURCE_UNDECIDED

# The selected drive (8:32) with a partition (8:33), a LUKS layer on it
# (253:0) and an LVM volume on that (253:1); another disk (8:0) with its
# partition (8:1) holds the system.
TARGET_NODE = {
    "path": "/dev/sdc", "type": "disk", "maj:min": "8:32",
    "children": [{
        "path": "/dev/sdc1", "type": "part", "maj:min": "8:33",
        "children": [{
            "path": "/dev/mapper/usbcrypt", "type": "crypt", "maj:min": "253:0",
            "children": [{"path": "/dev/mapper/vg-lv", "type": "lvm", "maj:min": "253:1"}],
        }],
    }],
}
OTHER_NODE = {
    "path": "/dev/sda", "type": "disk", "maj:min": "8:0",
    "children": [{"path": "/dev/sda1", "type": "part", "maj:min": "8:1"}],
}
FOREST = [OTHER_NODE, TARGET_NODE]
TARGET = {"path": "/dev/sdc", "maj_min": "8:32", "partitions": devices.flatten_partitions(TARGET_NODE)}


def dev(text):
    major, minor = (int(part) for part in text.split(":"))
    return os.makedev(major, minor)


def regular(device):
    return SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_dev=dev(device), st_rdev=0)


def block(device):
    return SimpleNamespace(st_mode=stat.S_IFBLK | 0o660, st_dev=dev("0:5"), st_rdev=dev(device))


def mount_line(maj_min, mountpoint, filesystem, source, optional="shared:1"):
    """One /proc/self/mountinfo line; the path fields as the kernel escapes them."""
    middle = f" {optional}" if optional else ""
    return f"36 25 {maj_min} / {mountpoint} rw,relatime{middle} - {filesystem} {source} rw".encode("utf-8")


class Fake:
    """A fake os.stat by path and a fake mountinfo."""

    def __init__(self, files, lines):
        self.files = files
        self.data = b"\n".join(lines) + b"\n"
        self.paths = []

    def stat(self, path):
        self.paths.append(path)
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def read(self):
        return self.data

    def decide(self, image, target=TARGET, forest=FOREST):
        return devices.source_on_target(image, target, forest, read=self.read, stat_path=self.stat)


SYSTEM_ROOT = mount_line("0:31", "/", "btrfs", "/dev/sda1")


class DetectionTests(unittest.TestCase):
    def test_own_device_on_a_partition_of_the_target(self):
        fake = Fake({"/run/media/u/USB/a.iso": regular("8:33")},
                    [SYSTEM_ROOT, mount_line("8:33", "/run/media/u/USB", "vfat", "/dev/sdc1")])
        self.assertEqual(fake.decide("/run/media/u/USB/a.iso"), ON)

    def test_d_filesystem_on_the_whole_disk_without_partitions(self):
        target = {"path": "/dev/sdc", "maj_min": "8:32", "partitions": []}
        fake = Fake({"/run/media/u/USB/a.iso": regular("8:32")},
                    [SYSTEM_ROOT, mount_line("8:32", "/run/media/u/USB", "exfat", "/dev/sdc")])
        self.assertEqual(fake.decide("/run/media/u/USB/a.iso", target, [dict(TARGET_NODE, children=[])]), ON)

    def test_a_luks_and_lvm_layers_on_the_target(self):
        crypt = Fake({"/mnt/c/a.iso": regular("253:0")},
                     [SYSTEM_ROOT, mount_line("253:0", "/mnt/c", "ext4", "/dev/mapper/usbcrypt")])
        self.assertEqual(crypt.decide("/mnt/c/a.iso"), ON)
        # The file's device number does not tell it (btrfs on LVM): the
        # mount's source device is a descendant of the target.
        lvm = Fake({"/mnt/l/a.iso": regular("0:70"), "/dev/mapper/vg-lv": block("253:1")},
                   [SYSTEM_ROOT, mount_line("0:69", "/mnt/l", "btrfs", "/dev/mapper/vg-lv")])
        self.assertEqual(lvm.decide("/mnt/l/a.iso"), ON)

    def test_a_device_mapper_layer_of_unknown_ancestry_is_undecided(self):
        fake = Fake({"/mnt/m/a.iso": regular("253:5"), "/dev/mapper/other": block("253:5")},
                    [SYSTEM_ROOT, mount_line("253:5", "/mnt/m", "ext4", "/dev/mapper/other")])
        self.assertEqual(fake.decide("/mnt/m/a.iso"), UNDECIDED)

    def test_fuseblk_with_the_partition_number_or_an_anonymous_one(self):
        for maj_min in ("8:33", "0:51"):
            with self.subTest(mountinfo=maj_min):
                fake = Fake({"/run/media/u/WIN/a.iso": regular("0:51"), "/dev/sdc1": block("8:33")},
                            [SYSTEM_ROOT, mount_line(maj_min, "/run/media/u/WIN", "fuseblk", "/dev/sdc1")])
                self.assertEqual(fake.decide("/run/media/u/WIN/a.iso"), ON)

    def test_btrfs_on_the_target_and_elsewhere(self):
        on_target = Fake({"/mnt/b/a.iso": regular("0:40"), "/dev/sdc1": block("8:33")},
                         [SYSTEM_ROOT, mount_line("0:38", "/mnt/b", "btrfs", "/dev/sdc1")])
        self.assertEqual(on_target.decide("/mnt/b/a.iso"), ON)
        # Possibly a multi-device btrfs with a member on the target: the worker decides.
        elsewhere = Fake({"/home/u/a.iso": regular("0:40"), "/dev/sda1": block("8:1")},
                         [SYSTEM_ROOT])
        self.assertEqual(elsewhere.decide("/home/u/a.iso"), UNDECIDED)

    def test_bind_mount_of_a_target_directory(self):
        fake = Fake({"/home/u/isos/a.iso": regular("8:33")},
                    [SYSTEM_ROOT, mount_line("8:33", "/run/media/u/USB", "ext4", "/dev/sdc1"),
                     mount_line("8:33", "/home/u/isos", "ext4", "/dev/sdc1")])
        self.assertEqual(fake.decide("/home/u/isos/a.iso"), ON)

    def test_stacked_mounts_are_left_to_the_worker(self):
        fake = Fake({"/mnt/s/a.iso": regular("0:80"), "/dev/sdc1": block("8:33"), "/dev/sda1": block("8:1")},
                    [SYSTEM_ROOT, mount_line("0:79", "/mnt/s", "btrfs", "/dev/sdc1"),
                     mount_line("0:80", "/mnt/s", "btrfs", "/dev/sda1")])
        self.assertEqual(fake.decide("/mnt/s/a.iso"), UNDECIDED)

    def test_symbolic_link_in_the_source_path(self):
        folder = Path(tempfile.mkdtemp(prefix="bmk-test-"))
        real = folder / "real.iso"
        real.write_bytes(b"\0")
        link = folder / "link.iso"
        link.symlink_to(real)
        resolved = os.path.realpath(real)
        fake = Fake({resolved: regular("8:33")}, [SYSTEM_ROOT])
        self.assertEqual(fake.decide(str(link)), ON)
        self.assertEqual(fake.paths[0], resolved)
        fake = Fake({resolved: regular("8:1")}, [mount_line("8:1", "/", "ext4", "/dev/sda1")])
        self.assertEqual(fake.decide(str(link)), OFF)

    def test_c_resolved_path_and_mount_point_at_a_component_boundary(self):
        files = {"/mnt/ab/a.iso": regular("0:60"), "/mnt/a/a.iso": regular("0:60"),
                 "/dev/sdc1": block("8:33"), "/dev/sda1": block("8:1")}
        lines = [mount_line("8:1", "/", "ext4", "/dev/sda1"), mount_line("0:61", "/mnt/a", "btrfs", "/dev/sdc1")]
        fake = Fake(files, lines)
        self.assertEqual(fake.decide("/mnt/ab/a.iso"), OFF)
        self.assertEqual(fake.decide("/mnt/a/a.iso"), ON)
        self.assertEqual(fake.decide("/mnt/x/../a/a.iso"), ON)
        self.assertIn("/mnt/a/a.iso", fake.paths)

    def test_b_escaped_and_accented_mount_points_and_sources(self):
        cases = (
            ("space", "/run/media/ü/MY\\040USB", "/run/media/ü/MY USB", "/dev/disk/by-label/MY\\040USB",
             "/dev/disk/by-label/MY USB"),
            ("tab", "/mnt/a\\011b", "/mnt/a\tb", "/dev/sdc1", "/dev/sdc1"),
            ("newline", "/mnt/a\\012b", "/mnt/a\nb", "/dev/sdc1", "/dev/sdc1"),
            ("backslash", "/mnt/a\\134b", "/mnt/a\\b", "/dev/sdc1", "/dev/sdc1"),
            ("accented", "/run/media/sándor/PENDRIVE_ÁRVÍZTŰRŐ", "/run/media/sándor/PENDRIVE_ÁRVÍZTŰRŐ",
             "/dev/disk/by-label/ÁRVÍZTŰRŐ\\040TÜKÖRFÚRÓGÉP", "/dev/disk/by-label/ÁRVÍZTŰRŐ TÜKÖRFÚRÓGÉP"),
        )
        for name, escaped, mountpoint, escaped_source, source in cases:
            with self.subTest(name):
                image = mountpoint + "/kép.iso"
                fake = Fake({image: regular("0:90"), source: block("8:33"), "/dev/sda1": block("8:1")},
                            [mount_line("8:1", "/", "ext4", "/dev/sda1"),
                             mount_line("0:91", escaped, "btrfs", escaped_source)])
                self.assertEqual(fake.decide(image), ON)
                self.assertIn(source, fake.paths)
                self.assertEqual(devices.parse_mountinfo(fake.data)[1][1:], (mountpoint, "btrfs", source))

    def test_parse_mountinfo_optional_fields(self):
        data = b"\n".join([
            mount_line("8:1", "/", "ext4", "/dev/sda1", optional=""),
            mount_line("8:33", "/mnt/u", "vfat", "/dev/sdc1", optional="shared:5 master:2 propagate_from:3"),
        ])
        self.assertEqual(devices.parse_mountinfo(data),
                         [("8:1", "/", "ext4", "/dev/sda1"), ("8:33", "/mnt/u", "vfat", "/dev/sdc1")])
        with self.assertRaises(ValueError):
            devices.parse_mountinfo(b"36 25 8:1 / / rw shared:1 ext4 /dev/sda1 rw\n")

    def test_not_on_target(self):
        fake = Fake({"/home/u/a.iso": regular("8:1")}, [mount_line("8:1", "/", "ext4", "/dev/sda1")])
        self.assertEqual(fake.decide("/home/u/a.iso"), OFF)

    def test_f_undecided_cases_never_block(self):
        image = "/srv/a.iso"
        cases = {
            "UUID source": Fake({image: regular("0:44")}, [mount_line("0:44", "/", "ext4", "UUID=1234")]),
            "network": Fake({image: regular("0:45")}, [mount_line("0:45", "/", "cifs", "//server/share")]),
            "autofs only": Fake({image: regular("0:46")}, [mount_line("0:46", "/", "autofs", "systemd-1")]),
            "malformed line": Fake({image: regular("0:47")}, [b"36 25 0:47 / / rw shared:1"]),
            "missing file": Fake({}, [SYSTEM_ROOT]),
            "not a regular file": Fake({image: SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_dev=dev("8:33"),
                                                                st_rdev=0)}, [SYSTEM_ROOT]),
            "device the lsblk tree does not know": Fake({image: regular("8:200")},
                                                         [mount_line("8:200", "/", "ext4", "/dev/sdz1")]),
        }
        for name, fake in cases.items():
            with self.subTest(name):
                self.assertEqual(fake.decide(image), UNDECIDED)
        fake = Fake({image: regular("8:33")}, [SYSTEM_ROOT])
        self.assertEqual(fake.decide(image, {"path": "/dev/sdc", "partitions": TARGET["partitions"]}), UNDECIDED)

    def test_f_a_failing_mountinfo_read_does_not_block_or_crash(self):
        image = "/srv/a.iso"
        for error in (OSError("no /proc"), PermissionError("denied"), RuntimeError("boom"),
                      UnicodeDecodeError("ascii", b"\xff", 0, 1, "bad")):
            with self.subTest(error=type(error).__name__):
                def read(error=error):
                    raise error
                result = devices.source_on_target(image, TARGET, FOREST, read=read,
                                                  stat_path=lambda _path: regular("0:44"))
                self.assertEqual(result, UNDECIDED)

    def test_f_the_gui_does_not_import_the_worker(self):
        for name in gui_code_files():
            tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                with self.subTest(file=name, line=node.lineno):
                    self.assertNotIn("worker", [item.split(".")[0] for item in names])


def file_device(path):
    info = os.stat(path)
    return f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}"


class WindowTests(unittest.TestCase):
    """The block on the real signal path: the drive list refresh, the source
    field, the status line and start_operation (fake drives, real files)."""

    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def setUp(self):
        patcher = patch.object(QProcess, "start")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.diskseq = {"8:32": "1", "8:48": "2"}
        for name, value in (("read_diskseq", lambda maj_min: self.diskseq.get(maj_min, "")),
                            ("device_by_id", lambda path: "")):
            patcher = patch.object(devices, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.image = Path(tempfile.mkdtemp(prefix="bmk-test-")) / "image.iso"
        self.image.write_bytes(b"\0" * 4096)
        # The other image on another filesystem (a different device number):
        # a source change in the window tests, with the real detection.
        self.other_image = Path(tempfile.mkdtemp(prefix="bmk-test-", dir="/dev/shm")) / "other.iso"
        self.other_image.write_bytes(b"\0" * 4096)
        self.assertNotEqual(file_device(self.image), file_device(self.other_image))
        # The fake drive's partition has the image file's own device number,
        # so the real os.stat finds the image on it; no detection is patched.
        self.holding = self.disk("/dev/sdc", "HOLD", "8:32", file_device(self.image))
        self.free = self.disk("/dev/sdd", "FREE", "8:48", "8:49")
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

    @staticmethod
    def disk(path, serial, maj_min, partition):
        return {
            "path": path, "name": path, "type": "disk", "size": 16 * 1024 ** 3, "model": "Flash",
            "vendor": "Vendor", "serial": serial, "wwn": "", "tran": "usb", "rm": True, "ro": False,
            "maj:min": maj_min,
            "children": [{"path": path + "1", "name": path + "1", "type": "part", "size": 16 * 1024 ** 3,
                          "maj:min": partition, "fstype": "vfat", "label": "USB", "mountpoints": [None]}],
        }

    def refresh(self, *disks):
        controller = self.window.device_controller
        controller._lsblk_devices = list(disks)
        controller._populate_devices(list(disks), self.window.device_combo.currentData(), True)

    def choose(self, path):
        combo = self.window.device_combo
        index = next(i for i in range(combo.count()) if combo.itemData(i)["path"] == path)
        combo.setCurrentIndex(index)
        combo.activated.emit(index)

    @staticmethod
    def iso_checks():
        """The ISO contents are not listed (no 7z): a Linux ISO."""
        stack = contextlib.ExitStack()
        for name, value in (("is_windows_install_iso", False), ("windows_installer_state", gui.INSTALLER_UNKNOWN),
                            ("windows_uefi_block", None), ("ia32_only_uefi_loader", False)):
            stack.enter_context(patch.object(gui, name, return_value=value))
        return stack

    def pick_image(self, image):
        """As a browsed file."""
        with self.iso_checks():
            self.window.iso_edit.setText(str(image))
            self.window.inspect_image(str(image))

    def log_count(self, text):
        return self.window.log.toPlainText().count(text)

    def assert_blocked(self):
        window = self.window
        self.assertFalse(window.start_button.isEnabled())
        self.assertEqual(window.status_label.text(), texts.gui_text("gui.source.on_target"))
        self.assertEqual(window._status_state, "warning")

    def assert_free(self):
        self.assertTrue(self.window.start_button.isEnabled())
        self.assertNotEqual(self.window.status_label.text(), texts.gui_text("gui.source.on_target"))

    def start(self):
        """start_operation with the confirmations recorded: (confirm calls, warnings)."""
        warnings = []
        with self.iso_checks(), patch.object(gui.MainWindow, "confirm", return_value=False) as confirm, \
                patch.object(gui.QMessageBox, "warning", lambda *a, **k: warnings.append(a[1:3])):
            self.window.start_operation()
        return confirm.call_count, warnings

    def assert_no_pkexec(self):
        # Only the drive list's lsblk was started, never pkexec.
        self.assertEqual([call.args[0] for call in QProcess.start.call_args_list], ["lsblk"])
        self.assertIsNone(self.window.operation_controller.process)

    def test_collision_blocks_and_start_operation_does_not_start_pkexec(self):
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        self.assertEqual(self.log_count(texts.gui_text("gui.source.on_target")), 1)
        confirms, warnings = self.start()
        self.assertEqual(confirms, 0)
        self.assertEqual(warnings, [(texts.gui_text("gui.source.on_target_title"), texts.gui_text("gui.source.on_target"))])
        self.assert_no_pkexec()

    def test_start_operation_checks_again_before_the_password_prompt(self):
        self.refresh(self.free)
        self.choose("/dev/sdd")
        self.pick_image(self.image)
        self.assert_free()
        # The collision appears after the last refresh (the window's drive
        # data is all it has): start_operation finds it, not the old state.
        self.window.device_controller.current_device["partitions"][0]["maj:min"] = file_device(self.image)
        self.assertTrue(self.window.start_button.isEnabled())
        confirms, warnings = self.start()
        self.assertEqual(confirms, 0)
        self.assertEqual(len(warnings), 1)
        self.assert_blocked()
        self.assert_no_pkexec()

    def test_no_collision_and_undecided_do_not_block(self):
        # The image is not on the free drive: the real detection does not
        # say "on the target" (not on it, or undecided), the confirmation
        # comes, and after it the worker's own check would decide.
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdd")
        self.pick_image(self.image)
        self.assert_free()
        self.assertEqual(self.window.status_label.text(), "Készen áll.")
        confirms, warnings = self.start()
        self.assertEqual((confirms, warnings), (1, []))

    def test_a_failing_check_does_not_block_or_crash(self):
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        # Drive data the detection cannot read makes it raise: no block, no
        # crash, the worker decides (the same drive is blocked without it).
        class Unreadable:
            def __str__(self):
                raise RuntimeError("unreadable MAJ:MIN")

        self.window.device_controller.current_device["partitions"].append({"maj:min": Unreadable()})
        self.window.update_start_enabled()
        self.assert_free()
        self.assertEqual(self.window.status_label.text(), "Készen áll.")
        confirms, warnings = self.start()
        self.assertEqual((confirms, warnings), (1, []))

    def test_source_change_lifts_the_block(self):
        self.refresh(self.holding)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        self.pick_image(self.other_image)
        self.assert_free()
        self.assertEqual(self.window.status_label.text(), "Készen áll.")
        self.pick_image(self.image)
        self.assert_blocked()

    def test_target_change_lifts_the_block(self):
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        self.choose("/dev/sdd")
        self.assert_free()
        self.assertEqual(self.window.status_label.text(), "Készen áll.")
        self.choose("/dev/sdc")
        self.assert_blocked()

    def test_e_refreshes_and_other_texts_keep_the_block(self):
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        for _ in range(3):
            self.refresh(self.holding, self.free)
            self.assert_blocked()
        # Another status text overwrites it: the next evaluation brings it back.
        self.window.status_label.setText("Készen áll.")
        self.window.set_status_state("idle")
        self.assertFalse(self.window.start_button.isEnabled())
        self.refresh(self.holding, self.free)
        self.assert_blocked()
        self.assertEqual(self.log_count(texts.gui_text("gui.source.on_target")), 1)

    def test_lost_drive_takes_the_status_line_and_the_collision_returns(self):
        self.refresh(self.holding, self.free)
        self.choose("/dev/sdc")
        self.pick_image(self.image)
        self.assert_blocked()
        self.refresh(self.free)
        self.assertIsNone(self.window.device_controller.current_device)
        self.assertFalse(self.window.start_button.isEnabled())
        self.assertEqual(self.window.status_label.text(), texts.gui_text("gui.device.lost_status"))
        self.assertFalse(self.window._source_conflict)
        # Plugged in again: reselected, and the collision outranks that message.
        self.refresh(self.holding, self.free)
        self.assertEqual(self.window.device_controller.current_device["path"], "/dev/sdc")
        self.assert_blocked()


class TextTests(unittest.TestCase):
    def test_the_approved_texts(self):
        QApplication.instance() or QApplication([])
        self.assertEqual(texts.gui_text("gui.source.on_target"),
                         "A lemezkép a célmeghajtón van, az írás törölné. Másold máshová, és onnan válaszd ki.")
        self.assertEqual(texts.gui_text("gui.source.on_target_title"), "A lemezkép a célmeghajtón van")


if __name__ == "__main__":
    unittest.main()
