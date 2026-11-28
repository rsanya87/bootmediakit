"""Windows UEFI media from the production writer boots in QEMU/OVMF (T2).

``worker.write_windows_uefi`` writes a loop device (GPT: NTFS with the ISO
files, the 1 MiB FAT ``BMK_EFI`` partition with UEFI:NTFS). The ISO is a
bind-mounted directory (``worker.mount_iso`` is replaced) whose
``efi/boot/bootx64.efi`` is the small test EFI program of
``efi_test_app.py``. QEMU then starts OVMF without Secure Boot, with the
image as a removable usb-storage device on an xHCI controller (the bus of
the maintainer's UEFI VM measurements). The expected chain: OVMF -> the
FAT partition's \\EFI\\BOOT\\BOOTX64.EFI (UEFI:NTFS) -> its NTFS driver ->
the NTFS partition's \\efi\\boot\\bootx64.efi (the test program), which
writes ``EFI_BOOT_MARKER`` to the debugcon port.

The firmware is chosen from the QEMU firmware descriptors
(``/usr/share/qemu/firmware/*.json``, machine-readable), or given with
BMK_OVMF_CODE and BMK_OVMF_VARS. The QEMU boot is opt-in with
``BMK_QEMU=1``; with ``BMK_INTEGRATION_REQUIRED=1`` a missing QEMU binary
or OVMF firmware is an error, not a skip.

Proof level: loop device + QEMU/OVMF with a test EFI program, Secure Boot
off. It does not prove that a real Windows Setup starts, nor anything about
Secure Boot or real firmware (docs/INVARIANTS.md D6).
"""

from __future__ import annotations

import fnmatch
import json
import os
import random
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from efi_test_app import EFI_BOOT_MARKER, make_test_efi_app  # noqa: E402
from loop_helpers import MIB, LoopIntegrationCase, run, worker  # noqa: E402
from test_loop_windows_bios import monitor_command, tool_version  # noqa: E402

DISK_SIZE = 384 * MIB
ISO_LABEL = "BMK_OVMF_TEST"
QEMU_PROGRAM = "qemu-system-x86_64"
QEMU_TIMEOUT = 120.0
FIRMWARE_DESCRIPTOR_DIRS = (Path("/usr/share/qemu/firmware"), Path("/etc/qemu/firmware"))
# A descriptor with one of these features is not the plain, Secure Boot off
# firmware the test needs.
EXCLUDED_FEATURES = {"secure-boot", "enrolled-keys", "requires-smm", "amd-sev-es", "amd-sev-snp", "intel-tdx"}

# What scan_windows_iso(boot_mode="uefi") needs; the x64 UEFI loader is the
# test program.
OVMF_ISO_FILES: dict[str, bytes | int] = {
    "bootmgr": 64 * 1024,
    "bootmgr.efi": 64 * 1024,
    "setup.exe": 100_000,
    "efi/boot/bootx64.efi": make_test_efi_app(),
    "boot/bcd": 16 * 1024,
    "sources/boot.wim": 6 * MIB,
    "sources/install.wim": 8 * MIB + 12_345,
    "sources/lang.ini": 0,
}


def firmware_from_descriptors(directories=FIRMWARE_DESCRIPTOR_DIRS) -> tuple[Path, Path, Path] | None:
    """(descriptor, executable, nvram template) of the first plain x86_64 q35
    UEFI flash firmware without Secure Boot, in descriptor file name order
    (the QEMU convention: the numeric prefix is the priority)."""
    files = sorted(
        (path for directory in directories if directory.is_dir() for path in directory.glob("*.json")),
        key=lambda path: path.name,
    )
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if "uefi" not in data.get("interface-types", []):
            continue
        mapping = data.get("mapping", {})
        if mapping.get("device") != "flash" or mapping.get("mode", "split") != "split":
            continue
        if EXCLUDED_FEATURES & set(data.get("features", [])):
            continue
        if not any(
            target.get("architecture") == "x86_64"
            and any(fnmatch.fnmatch("pc-q35-9.0", pattern) for pattern in target.get("machines", []))
            for target in data.get("targets", [])
        ):
            continue
        executable = mapping.get("executable", {})
        template = mapping.get("nvram-template", {})
        if executable.get("format", "raw") != "raw" or template.get("format", "raw") != "raw":
            continue
        code, variables = Path(executable.get("filename", "")), Path(template.get("filename", ""))
        if code.is_file() and variables.is_file():
            return path, code, variables
    return None


class LoopWindowsUefiOvmfBootTests(LoopIntegrationCase):
    """The production Windows UEFI writer's media starts a test EFI program in OVMF."""

    WORKDIR_SIZE_MIB = 512

    # -- environment ------------------------------------------------------

    def find_qemu_and_firmware(self) -> tuple[str, Path, Path]:
        if os.environ.get("BMK_QEMU") != "1":
            raise unittest.SkipTest("QEMU/OVMF-próba kihagyva: BMK_QEMU=1 szükséges.")
        required = os.environ.get("BMK_INTEGRATION_REQUIRED") == "1"
        qemu = shutil.which(QEMU_PROGRAM)
        problem = None
        if qemu is None:
            problem = f"nincs {QEMU_PROGRAM}."
        code = os.environ.get("BMK_OVMF_CODE", "")
        variables = os.environ.get("BMK_OVMF_VARS", "")
        if problem is None and (code or variables):
            if not (Path(code).is_file() and Path(variables).is_file()):
                problem = f"a BMK_OVMF_CODE / BMK_OVMF_VARS nem létező fájl: {code!r}, {variables!r}."
            else:
                firmware = (Path(code), Path(variables))
        elif problem is None:
            found = firmware_from_descriptors()
            if found is None:
                searched = ", ".join(str(directory) for directory in FIRMWARE_DESCRIPTOR_DIRS)
                problem = (
                    f"nincs megfelelő OVMF-leíró ({searched}/*.json): olyan kell, amelynek "
                    "interface-types: uefi, mapping.device: flash (split), x86_64 pc-q35-* cél, "
                    f"raw executable és nvram-template, és nincs benne: {', '.join(sorted(EXCLUDED_FEATURES))}. "
                    "Megadható a BMK_OVMF_CODE és a BMK_OVMF_VARS változóval is."
                )
            else:
                descriptor, *firmware = found
                sys.stderr.write(f"\n[OVMF] leíró: {descriptor}\n")
        if problem is not None:
            if required:
                self.fail("A QEMU/OVMF-próba kötelező (BMK_INTEGRATION_REQUIRED=1, BMK_QEMU=1), de " + problem)
            raise unittest.SkipTest("QEMU/OVMF-próba kihagyva: " + problem)
        return qemu, firmware[0], firmware[1]

    # -- media --------------------------------------------------------------

    def make_iso_tree(self) -> Path:
        root = self.workdir / "iso-root"
        generator = random.Random(0x4F564D46)
        for relative, content in OVMF_ISO_FILES.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else generator.randbytes(content))
        return root

    def write_uefi_media(self, iso_root: Path, verify: bool) -> Path:
        helper_image = self.locate_uefi_ntfs_image()
        iso_file = self.workdir / "windows.iso"
        iso_file.write_bytes(b"BootMediaKit integration test placeholder ISO\n")
        disk = self.workdir / "disk.img"
        with disk.open("wb") as stream:
            stream.truncate(DISK_SIZE)
        device = self.attach_loop(disk)

        def bind_mount_iso(_image: Path, mountpoint: Path) -> None:
            mountpoint.mkdir(parents=True, exist_ok=True)
            run(["mount", "--bind", str(iso_root), str(mountpoint)])
            run(["mount", "-o", "remount,bind,ro", str(mountpoint)])

        with self.loop_as_usb_disk(device), patch.object(
            worker, "mount_iso", side_effect=bind_mount_iso
        ), patch.object(worker, "read_iso_volume_label", return_value=ISO_LABEL), patch.object(
            worker, "UEFI_NTFS_IMAGE", helper_image
        ):
            worker.write_windows_uefi(iso_file, device, verify, worker.device_identity(device))
        run(["udevadm", "settle"], check=False)
        self.assertTrue(worker.TARGET_MODIFIED)
        self.assertEqual(self.events[-1]["percent"], 100)
        self.assert_worker_left_no_mounts_or_temp_dirs(device)
        self._detach_loop(device)
        return disk

    # -- QEMU -----------------------------------------------------------------

    def assert_boots_in_ovmf(self, qemu: str, code: Path, variables: Path, disk: Path, tag: str) -> None:
        output = self.workdir / "debugcon.txt"
        firmware_log = self.workdir / "ovmf.log"
        monitor_socket = self.workdir / "qemu-monitor.sock"
        own_variables = self.workdir / "OVMF_VARS.fd"
        shutil.copyfile(variables, own_variables)
        args = [
            qemu, "-machine", "q35", "-accel", "tcg", "-m", "256",
            "-display", "none", "-no-reboot", "-serial", "none", "-parallel", "none",
            "-monitor", f"unix:{monitor_socket},server=on,wait=off",
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,unit=1,file={own_variables}",
            "-drive", f"file={disk},format=raw,if=none,id=stick,snapshot=on",
            "-device", "qemu-xhci,id=xhci",
            "-device", "usb-storage,bus=xhci.0,drive=stick,removable=on",
            "-debugcon", f"file:{output}",
            # Diagnostics only: a debug build of OVMF logs to port 0x402.
            "-chardev", f"file,id=ovmflog,path={firmware_log}",
            "-device", "isa-debugcon,iobase=0x402,chardev=ovmflog",
        ]
        sys.stderr.write(
            f"\n[{tag} versions] {tool_version([qemu, '--version'])}; OVMF: {code} "
            f"({code.stat().st_size} bytes), Secure Boot: off\n"
        )
        started = time.monotonic()
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        found = False
        diagnostics = ""
        try:
            while time.monotonic() - started < QEMU_TIMEOUT:
                if output.is_file() and EFI_BOOT_MARKER in output.read_bytes():
                    found = True
                    break
                if process.poll() is not None:
                    break
                time.sleep(0.25)
            if not found and process.poll() is None:
                diagnostics = self.collect_ovmf_diagnostics(monitor_socket)
        finally:
            if process.poll() is None:
                process.kill()
            stdout, stderr = process.communicate(timeout=10)
        debug = output.read_bytes() if output.is_file() else b""
        sys.stderr.write(
            f"\n[{tag}] {time.monotonic() - started:.1f} s, exit={process.returncode}, "
            f"debugcon={debug[:200]!r}\nqemu stderr: {stderr.decode(errors='replace').strip()}\n"
        )
        if not found:
            log = firmware_log.read_text(encoding="utf-8", errors="replace") if firmware_log.is_file() else ""
            sys.stderr.write(
                f"[{tag} diag] OVMF log on 0x402 (last 60 lines):\n"
                + ("\n".join(log.splitlines()[-60:]) or "(empty: a release build of OVMF does not log)")
                + "\n" + diagnostics + "\n"
            )
        self.assertTrue(
            found,
            msg=(
                f"A {EFI_BOOT_MARKER.decode()} nem jelent meg {QEMU_TIMEOUT:.0f} s alatt (OVMF, Secure Boot ki). "
                f"debugcon: {debug[:200]!r}; qemu stdout: {stdout[:500]!r}; stderr: {stderr[:500]!r}"
            ),
        )

    def collect_ovmf_diagnostics(self, monitor_socket: Path) -> str:
        """Block and USB state and a screenshot of a running guest; never raises.

        The screenshot goes to the test's temporary directory only.
        """
        parts: list[str] = []
        for command in ("info block", "info usb", "info status"):
            try:
                parts.append(f"[QEMU diag] {command}:\n" + monitor_command(monitor_socket, command))
            except OSError as exc:
                parts.append(f"[QEMU diag] {command} not readable: {exc}")
        screenshot = self.workdir / "ovmf-screen.ppm"
        try:
            monitor_command(monitor_socket, f"screendump {screenshot}")
            parts.append(f"[QEMU diag] screendump: {screenshot} (in the test directory, removed afterwards)")
        except OSError as exc:
            parts.append(f"[QEMU diag] screendump failed: {exc}")
        return "\n".join(parts)

    # -- tests ----------------------------------------------------------------

    def test_qemu_ovmf_boots_test_efi_from_written_uefi_media(self):
        qemu, code, variables = self.find_qemu_and_firmware()
        disk = self.write_uefi_media(self.make_iso_tree(), verify=True)
        self.assert_boots_in_ovmf(qemu, code, variables, disk, "T2 OVMF verified")

    def test_qemu_ovmf_boots_test_efi_without_verification(self):
        qemu, code, variables = self.find_qemu_and_firmware()
        disk = self.write_uefi_media(self.make_iso_tree(), verify=False)
        self.assert_boots_in_ovmf(qemu, code, variables, disk, "T2 OVMF unverified")


if __name__ == "__main__":
    # CI: print the descriptor, firmware and variable template the test
    # would use (one per line); nothing and exit status 1 if none is found.
    if sys.argv[1:] == ["--print-firmware"]:
        found = firmware_from_descriptors()
        if found is None:
            sys.exit(1)
        print("\n".join(str(path) for path in found))
        sys.exit(0)
    unittest.main()
