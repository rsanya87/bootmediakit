"""Diagnostic report (T3): collection, format and the personal-data filter.

Proof level: unit tests with fake programs and fake system files. No real
program is run: every test passes a fake runner, and a guard fails the test
if the real subprocess.run is reached.
"""

import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import diagnostics  # noqa: E402
from gui_sources import gui_package_files  # noqa: E402

# Canary values: each one is unique, so finding any of them in the report
# (in any case) means a personal value leaked.
USER = "bmkcanaryuser"
HOST = "bmkcanaryhost"
HOME = f"/home/{USER}"
ISO = f"{HOME}/Letöltések/Saját ISO-k/Win 11 bmkcanaryiso.iso"
MODEL = "BMKCanaryModel"
SERIAL = "BMKCANARYSERIAL1234"
WWN = "0x5bmkcanarywwn9999"
LABEL = "BMKCANARYLABEL"
PARTLABEL = "bmkcanarypartlabel"
UUID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
MOUNT = f"/run/media/{USER}/{LABEL}"
BY_ID = f"/dev/disk/by-id/usb-{MODEL}_{SERIAL}-0:0"
CANARIES = (USER, HOST, "bmkcanaryiso", MODEL, SERIAL, WWN, LABEL, PARTLABEL, UUID, "Letöltések", "Saját ISO-k")
# The real-world error line from the maintainer's unplug test (F6),
# with canary model and serial values.
LSBLK_ERROR = f"lsblk: {BY_ID}: Nincs ilyen fájl vagy könyvtár"


def fake_uname(nodename=HOST, release="7.3.6-test"):
    return os.uname_result(("Linux", nodename, release, "#1", "x86_64"))


class FakeRunner:
    def __init__(self, outputs=None, *, timeout=(), failing=None):
        self.outputs = outputs or {}
        self.timeout = set(timeout)
        self.failing = failing or {}
        self.calls = []

    def __call__(self, argv, **kwargs):
        self.calls.append((list(argv), kwargs))
        name = os.path.basename(argv[0])
        if name in self.timeout:
            raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))
        if name in self.failing:
            code, err = self.failing[name]
            return subprocess.CompletedProcess(argv, code, "", err)
        return subprocess.CompletedProcess(argv, 0, self.outputs.get(name, f"\n{name} 1.0\n"), "")


def which_all(name):
    return f"/usr/bin/{name}"


class ReportTestCase(unittest.TestCase):
    def setUp(self):
        guard = patch.object(diagnostics.subprocess, "run", side_effect=AssertionError("real subprocess.run"))
        guard.start()
        self.addCleanup(guard.stop)
        self.tmp = Path(tempfile.mkdtemp(prefix="bmk-diag-test-"))
        self.os_release = self.tmp / "os-release"
        self.os_release.write_text('NAME="Test OS"\nPRETTY_NAME="Test OS 1"\nID=testos\nVERSION_ID=1\n')
        self.proc = self.tmp / "filesystems"
        self.proc.write_text("nodev\tsysfs\n\text4\n\tntfs3\n")
        self.installed = self.tmp / "installed"
        self.installed.mkdir()
        self.app_dir = self.tmp / "src"
        self.app_dir.mkdir()
        for name in diagnostics.GUI_FILES + ("worker.py",):
            for base in (self.installed, self.app_dir):
                (base / name).parent.mkdir(parents=True, exist_ok=True)
                (base / name).write_text(f"# {name}\n")
        self.wrapper = self.tmp / "bootmediakit-worker"
        self.wrapper.write_text("#!/bin/sh\n")

    def report(self, data=None, *, runner=None, which=which_all, environ=None, uname=None):
        environ = environ if environ is not None else {
            "HOME": HOME, "USER": USER, "XDG_CURRENT_DESKTOP": "KDE", "XDG_SESSION_TYPE": "wayland",
        }
        return diagnostics.build_report(
            data or self.canary_input(),
            runner=runner or FakeRunner(),
            which=which,
            environ=environ,
            installed_dir=self.installed,
            installed_wrapper=self.wrapper,
            os_release_path=self.os_release,
            proc_filesystems=self.proc,
            modules_dir=self.tmp / "modules",
            uname=uname or fake_uname(),
        )

    def canary_input(self, error_text=LSBLK_ERROR, **overrides):
        values = dict(
            app_version="9.9.9",
            app_dir=self.app_dir,
            pyside_version="6.12.0",
            qt_version="6.12.1",
            qt_platform="wayland",
            operation=diagnostics.OperationInfo(
                mode="windows-uefi",
                verify=True,
                result="failed",
                exit_code=1,
                target_state="not_modified",
                events=(("worker.started", 0), ("worker.ntfs.mounting_ntfs3", 9), ("worker.failed", None)),
                error_msg_id="worker.failed",
                error_text=error_text,
            ),
            target=diagnostics.TargetInfo(
                size_bytes=16 * 1024 ** 3, tran="usb", removable=True, partitions=2, logical_sector=512
            ),
            image_path=ISO,
            device_paths=["/dev/sdc", "/dev/sdc1", "/dev/sdc2"],
            identifiers=[MODEL, SERIAL, WWN, LABEL, PARTLABEL, BY_ID],
            mountpoints=[MOUNT, "/", "/home"],
        )
        values.update(overrides)
        return diagnostics.ReportInput(**values)

    def assert_no_canary(self, text):
        lowered = text.lower()
        for canary in CANARIES:
            self.assertNotIn(canary.lower(), lowered, msg=f"személyes adat maradt a jelentésben: {canary}")


class PersonalDataTests(ReportTestCase):
    def test_canary_values_never_reach_the_report(self):
        error = "\n".join((
            LSBLK_ERROR,
            f"HIBA: A forrásfájl olyan fájlrendszeren van (típus: fuse.kio-fuse, forrás: {ISO})",
            f"umount {MOUNT}: target is busy; {BY_ID.upper()} {SERIAL.lower()}",
            f"/dev/sdc1 /dev/nvme0n1p2 /dev/mmcblk0p1 UUID={UUID} /run/bootmediakit-abc123/usb",
            f"{HOME}/.config/x and /home/otheruser/file on {HOST}",
        ))
        text = self.report(self.canary_input(error_text=error))
        self.assert_no_canary(text)
        for leaked in ("/dev/sdc", "/dev/nvme0n1", "/dev/mmcblk0", "/run/media/", "/run/bootmediakit-", "otheruser"):
            self.assertNotIn(leaked, text)

    def test_real_unplug_error_line_keeps_its_meaning_without_model_or_serial(self):
        text = self.report()
        self.assertIn("error: lsblk: <ID>: Nincs ilyen fájl vagy könyvtár", text)
        self.assert_no_canary(text)

    def test_unplugged_drive_is_filtered_even_when_lsblk_no_longer_lists_it(self):
        # The drive is gone: its model and serial are not among the known values.
        data = self.canary_input(identifiers=[], device_paths=[], mountpoints=[])
        text = self.report(data)
        self.assertIn("error: lsblk: <ID>: Nincs ilyen fájl vagy könyvtár", text)
        self.assertNotIn(MODEL.lower(), text.lower())
        self.assertNotIn(SERIAL.lower(), text.lower())

    def test_a_line_that_keeps_an_identifier_is_removed(self):
        items = diagnostics.sensitive_values(self.canary_input(), USER, HOST, HOME)
        self.assertEqual(diagnostics.redact("a path ends in /home/", items), diagnostics.REMOVED)
        self.assertEqual(diagnostics.redact("see /media/", items), diagnostics.REMOVED)
        self.assertEqual(diagnostics.redact("plain text", items), "plain text")

    def test_host_named_like_the_distribution_keeps_the_os_line(self):
        self.os_release.write_text('PRETTY_NAME="CachyOS"\nID=cachyos\n')
        text = self.report(uname=fake_uname(nodename="cachyos", release="7.3.6-3-cachyos"))
        self.assertIn("os: CachyOS (ID=<HOST>)", text)
        self.assertNotIn(diagnostics.REMOVED, text.split("[tools]")[0])

    def test_report_names_no_path_of_the_running_gui(self):
        text = self.report()
        self.assertIn("run_from: source", text)
        self.assertNotIn(str(self.app_dir), text)
        self.assertNotIn(str(self.tmp), text)


class ReportContentTests(ReportTestCase):
    def test_fixed_keys_in_fixed_order(self):
        text = self.report()
        keys = [line.split(":", 1)[0] for line in text.splitlines()[1:]]
        self.assertEqual(keys, [
            "format", "[program]", "app_version", "run_from", "gui_files_match_installed",
            "installed_worker_sha256", "installed_wrapper_sha256", "[system]", "kernel", "os", "python",
            "pyside6", "qt", "qt_platform", "desktop", "session_type", "ntfs3_kernel", "[tools]",
            *(name for name, _argv, _optional in diagnostics.TOOLS),
            "[last_operation]", "mode", "verify", "result", "exit_code", "target_state",
            "ntfs_driver_used", "events", "error_msg_id", "error", "target",
        ])
        self.assertEqual(text.splitlines()[0], diagnostics.REPORT_TITLE)

    def test_operation_and_target_summary(self):
        text = self.report()
        for expected in (
            "app_version: 9.9.9", "mode: windows-uefi", "verify: yes", "result: failed", "exit_code: 1",
            "target_state: not_modified", "ntfs_driver_used: ntfs3", "error_msg_id: worker.failed",
            "events: worker.started 0, worker.ntfs.mounting_ntfs3 9, worker.failed",
            "target: 16.0 GiB, tran=usb, rm=yes, partitions=2, logical_sector=512",
            "ntfs3_kernel: loaded", "os: Test OS 1 (ID=testos, VERSION_ID=1)", "desktop: KDE",
        ):
            self.assertIn(expected, text)

    def test_ntfs_driver_from_the_worker_events(self):
        self.assertEqual(diagnostics.ntfs_driver_used([]), "not used")
        self.assertEqual(diagnostics.ntfs_driver_used([("worker.ntfs.mounting_ntfs3", 9)]), "ntfs3")
        self.assertEqual(diagnostics.ntfs_driver_used(
            [("worker.ntfs.mounting_ntfs3", 9), ("worker.ntfs.ntfs3g_fallback", 9)]
        ), "ntfs-3g (fallback)")

    def test_no_operation_yet(self):
        text = self.report(self.canary_input(operation=diagnostics.OperationInfo(), target=None))
        for expected in ("mode: none", "verify: none", "result: none", "events: none", "error: none", "target: none"):
            self.assertIn(expected, text)

    def test_installed_copy_comparison_names_files_only(self):
        self.assertIn("gui_files_match_installed: yes", self.report())
        (self.app_dir / "app.py").write_text("# changed\n")
        self.assertIn("gui_files_match_installed: no (app.py)", self.report())
        self.assertEqual(diagnostics.run_location(self.installed, self.installed), "installed")
        missing = self.tmp / "missing"
        self.assertEqual(diagnostics.gui_files_match(self.app_dir, missing), "installed copy not found")
        self.assertEqual(diagnostics.file_digest(missing / "worker.py"), "not found")

    def test_installed_copy_comparison_covers_the_gui_package(self):
        # T2: a changed or missing bmk_gui file is not reported as equal.
        (self.app_dir / "bmk_gui/devices.py").write_text("# changed\n")
        self.assertIn("gui_files_match_installed: no (bmk_gui/devices.py)", self.report())
        (self.app_dir / "bmk_gui/devices.py").write_text("# bmk_gui/devices.py\n")
        (self.installed / "bmk_gui/__init__.py").unlink()
        self.assertIn("gui_files_match_installed: no (bmk_gui/__init__.py)", self.report())

    def test_gui_files_list_every_file_of_the_gui_package(self):
        # A new bmk_gui module must be added to GUI_FILES (H7, T2).
        package = set(gui_package_files())
        self.assertTrue(package)
        self.assertEqual({name for name in diagnostics.GUI_FILES if name.startswith("bmk_gui/")}, package)
        self.assertEqual(
            {name for name in diagnostics.GUI_FILES if "/" not in name},
            {"app.py", "diagnostics.py", "iso_utils.py", "theme.py", "ui_helpers.py", "version.py"},
        )
        self.assertEqual(len(set(diagnostics.GUI_FILES)), len(diagnostics.GUI_FILES))

    def test_ntfs3_module_states(self):
        modules = self.tmp / "modules" / "7.0"
        modules.mkdir(parents=True)
        self.proc.write_text("\text4\n")
        self.assertEqual(diagnostics.ntfs3_state("7.0", self.proc, self.tmp / "modules"), "not found")
        (modules / "modules.dep").write_text("kernel/fs/ntfs3/ntfs3.ko.zst:\n")
        self.assertEqual(diagnostics.ntfs3_state("7.0", self.proc, self.tmp / "modules"), "available (module)")


class ToolVersionTests(ReportTestCase):
    def test_commands_run_with_lc_all_c_as_argument_lists(self):
        runner = FakeRunner()
        self.report(runner=runner, environ={"LANG": "hu_HU.UTF-8", "LC_ALL": "hu_HU.UTF-8"})
        self.assertEqual(len(runner.calls), len(diagnostics.TOOLS))
        for (argv, kwargs), (_name, expected, _optional) in zip(runner.calls, diagnostics.TOOLS):
            self.assertEqual(argv, [f"/usr/bin/{expected[0]}", *expected[1:]])
            self.assertEqual(kwargs["env"]["LC_ALL"], "C")
            self.assertNotIn("shell", kwargs)
            self.assertEqual(kwargs["timeout"], diagnostics.TOOL_TIMEOUT)
            self.assertIs(kwargs["stdin"], subprocess.DEVNULL)

    def test_first_non_empty_line_and_states(self):
        runner = FakeRunner(
            {"7z": "\n7-Zip 26.06 (x64) : Copyright (c) 1999-2026 Igor Pavlov : 2026-11-06\n 64-bit\n"},
            timeout={"sfdisk"},
            failing={"mkfs.ntfs": (1, "mkntfs: bad option\n")},
        )

        def which(name):
            return None if name in ("grub-install", "qemu-system-x86_64") else f"/usr/bin/{name}"

        text = self.report(runner=runner, which=which)
        self.assertIn("7z: 7-Zip 26.06 (x64) : Copyright (c) 1999-2026 Igor Pavlov : 2026-11-06", text)
        self.assertIn("grub-install: not found", text)
        self.assertIn("qemu-system-x86_64: not installed (optional)", text)
        self.assertIn("sfdisk: timeout", text)
        self.assertIn("mkfs.ntfs: exit 1: mkntfs: bad option", text)

    # Outputs measured on the maintainer's computer (2026-11-29, LC_ALL=C).
    # grub-install prints its own argv[0], which is the full path here.
    MEASURED = {
        "sfdisk": "sfdisk from util-linux 2.42.4\n",
        "wipefs": "wipefs from util-linux 2.42.4\n",
        "lsblk": "lsblk from util-linux 2.42.4\n",
        "grub-install": "/usr/bin/grub-install (GRUB) 2:2.16-1.1\n",
        "mkfs.ntfs": (
            "\nmkntfs v2026.9.28 (libntfs-3g)\n\nCreate an NTFS volume on a user specified (block) device.\n\n"
            "Copyright (c) 2000-2007 Anton Altaparmakov\n"
        ),
        "ntfs-3g": "ntfs-3g 2026.9.28 external FUSE 29\n",
        "7z": "\n7-Zip 26.06 (x64) : Copyright (c) 1999-2026 Igor Pavlov : 2026-11-06\n 64-bit locale=C.UTF-8\n",
        "qemu-system-x86_64": "QEMU emulator version 11.1.3\nCopyright (c) 2003-2026 Fabrice Bellard\n",
    }

    def test_measured_version_outputs(self):
        text = self.report(runner=FakeRunner(self.MEASURED))
        for line in (
            "grub-install: /usr/bin/grub-install (GRUB) 2:2.16-1.1",
            "sfdisk: sfdisk from util-linux 2.42.4",
            "wipefs: wipefs from util-linux 2.42.4",
            "lsblk: lsblk from util-linux 2.42.4",
            "mkfs.ntfs: mkntfs v2026.9.28 (libntfs-3g)",
            "ntfs-3g: ntfs-3g 2026.9.28 external FUSE 29",
            "7z: 7-Zip 26.06 (x64) : Copyright (c) 1999-2026 Igor Pavlov : 2026-11-06",
            "qemu-system-x86_64: QEMU emulator version 11.1.3",
        ):
            self.assertIn(line + "\n", text)

    def test_version_on_stderr_is_used_when_stdout_is_empty(self):
        def runner(argv, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "", self.MEASURED["mkfs.ntfs"])

        self.assertEqual(diagnostics.tool_version(("mkfs.ntfs", "--version"), runner=runner, which=which_all),
                         "mkntfs v2026.9.28 (libntfs-3g)")

    def test_os_error_is_reported_by_type(self):
        def runner(argv, **kwargs):
            raise PermissionError("denied")

        self.assertEqual(diagnostics.tool_version(("lsblk", "--version"), runner=runner, which=which_all),
                         "error: PermissionError")


class StaticSourceTests(unittest.TestCase):
    SOURCE = (ROOT / "diagnostics.py").read_text(encoding="utf-8")

    def test_standard_library_only_and_no_network(self):
        tree = ast.parse(self.SOURCE)
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertEqual(modules - set(sys.stdlib_module_names), set())
        self.assertEqual(modules & {"socket", "urllib", "http", "ftplib", "smtplib", "ssl", "asyncio"}, set())

    def test_no_package_manager_and_no_shell(self):
        # INVARIANTS B7: versions come from the programs, not from a package manager.
        import re

        self.assertIsNone(re.search(r"\b(pacman|dpkg|apt|apt-get|dnf|rpm|zypper)\b", self.SOURCE))
        for word in ("shell=True", "os.system", "os.popen", "Popen"):
            self.assertNotIn(word, self.SOURCE)

    def test_writes_nothing(self):
        tree = ast.parse(self.SOURCE)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, {"write_text", "write_bytes", "unlink", "mkdir", "rename", "replace_file"})
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
                self.fail("diagnostics.py opens a file directly")


if __name__ == "__main__":
    unittest.main()
