"""install.sh and uninstall.sh in their test mode (T1), without root.

BMK_INSTALL_ROOT points both scripts at a temporary root marked with a
.bmk-test-root file. Fake sudo, pacman and cache tools on PATH record any
call; in test mode none may be called, and the real system paths must not
change. The real mode is checked statically (its steps and their order)
and by its first step, the sudo re-execution, which a fake sudo stops.

Proof level: the scripts really run, as the normal user, into a temporary
directory. Owners (root:root) are checked by the root run in
tests/integration/test_install_root.py; a real installation by the
maintainer (docs/history/, T1).
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = ".bmk-test-root"
PACKAGES = "pyside6 util-linux parted ntfs-3g ntfsprogs dosfstools polkit 7zip grub"

# Everything install.sh puts under the root in test mode, with its mode; the
# UEFI:NTFS image is downloaded and verified only in the real mode. The
# installation manifest planned in ROADMAP.md can take this list over.
INSTALLED = {
    "usr/lib/bootmediakit": 0o755,
    "usr/lib/bootmediakit/app.py": 0o755,
    "usr/lib/bootmediakit/worker.py": 0o755,
    "usr/lib/bootmediakit/iso_utils.py": 0o644,
    "usr/lib/bootmediakit/ui_helpers.py": 0o644,
    "usr/lib/bootmediakit/theme.py": 0o644,
    "usr/lib/bootmediakit/diagnostics.py": 0o644,
    "usr/lib/bootmediakit/version.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui": 0o755,
    "usr/lib/bootmediakit/bmk_gui/__init__.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/devices.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/dialogs.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/widgets.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/texts.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/device_controller.py": 0o644,
    "usr/lib/bootmediakit/bmk_gui/operation_controller.py": 0o644,
    "usr/lib/bootmediakit/bootmediakit.svg": 0o644,
    "usr/libexec/bootmediakit": 0o755,
    "usr/libexec/bootmediakit/bootmediakit-worker": 0o755,
    "usr/share/polkit-1/actions/org.bootmediakit.policy": 0o644,
    "usr/share/applications/bootmediakit.desktop": 0o644,
    "usr/share/icons/hicolor/scalable/apps/bootmediakit.svg": 0o644,
    "usr/share/bootmediakit": 0o755,
    "usr/share/bootmediakit/uefi": 0o755,
    "usr/bin/bootmediakit": 0o755,
}
# Same bytes as in the repository.
SOURCES = {
    "usr/lib/bootmediakit/app.py": "app.py",
    "usr/lib/bootmediakit/worker.py": "worker.py",
    "usr/lib/bootmediakit/iso_utils.py": "iso_utils.py",
    "usr/lib/bootmediakit/ui_helpers.py": "ui_helpers.py",
    "usr/lib/bootmediakit/theme.py": "theme.py",
    "usr/lib/bootmediakit/diagnostics.py": "diagnostics.py",
    "usr/lib/bootmediakit/version.py": "version.py",
    "usr/lib/bootmediakit/bmk_gui/__init__.py": "bmk_gui/__init__.py",
    "usr/lib/bootmediakit/bmk_gui/devices.py": "bmk_gui/devices.py",
    "usr/lib/bootmediakit/bmk_gui/dialogs.py": "bmk_gui/dialogs.py",
    "usr/lib/bootmediakit/bmk_gui/widgets.py": "bmk_gui/widgets.py",
    "usr/lib/bootmediakit/bmk_gui/texts.py": "bmk_gui/texts.py",
    "usr/lib/bootmediakit/bmk_gui/device_controller.py": "bmk_gui/device_controller.py",
    "usr/lib/bootmediakit/bmk_gui/operation_controller.py": "bmk_gui/operation_controller.py",
    "usr/lib/bootmediakit/bootmediakit.svg": "bootmediakit.svg",
    "usr/libexec/bootmediakit/bootmediakit-worker": "bootmediakit-worker",
    "usr/share/polkit-1/actions/org.bootmediakit.policy": "org.bootmediakit.policy",
    "usr/share/applications/bootmediakit.desktop": "bootmediakit.desktop",
    "usr/share/icons/hicolor/scalable/apps/bootmediakit.svg": "bootmediakit.svg",
}
LAUNCHER = '#!/usr/bin/env sh\nexec /usr/bin/python3 /usr/lib/bootmediakit/app.py "$@"\n'
# Shared directories the scripts create but never remove.
SHARED_DIRS = {
    "usr", "usr/bin", "usr/lib", "usr/libexec", "usr/share", "usr/share/applications", "usr/share/icons",
    "usr/share/icons/hicolor", "usr/share/icons/hicolor/scalable", "usr/share/icons/hicolor/scalable/apps",
    "usr/share/polkit-1", "usr/share/polkit-1/actions",
}
# Real system paths that a test-mode run must leave alone.
SYSTEM_PATHS = (
    "/usr/lib/bootmediakit", "/usr/lib/bootmediakit.new", "/usr/lib/bootmediakit.old",
    "/usr/share/bootmediakit", "/usr/bin/bootmediakit", "/usr/libexec/bootmediakit",
    "/usr/share/polkit-1/actions/org.bootmediakit.policy", "/usr/share/applications/bootmediakit.desktop",
    "/usr/share/icons/hicolor/scalable/apps/bootmediakit.svg",
)
FAKE_TOOLS = ("sudo", "pacman", "gtk-update-icon-cache", "update-desktop-database")


def tree(root: Path) -> dict[str, int]:
    """Relative path -> permission bits of everything under root (no marker)."""
    found = {}
    for path in sorted(root.rglob("*")):
        relative = str(path.relative_to(root))
        if relative == MARKER:
            continue
        found[relative] = stat.S_IMODE(path.lstat().st_mode)
    return found


def system_snapshot() -> dict[str, tuple]:
    result = {}
    for name in SYSTEM_PATHS:
        try:
            info = os.lstat(name)
            result[name] = (info.st_mode, info.st_mtime_ns, info.st_ino)
        except FileNotFoundError:
            result[name] = None
    return result


class InstallScriptCase(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="bmk-install-test-"))
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.bin = self.work / "fake-bin"
        self.bin.mkdir()
        self.log = self.work / "calls.log"
        for tool in FAKE_TOOLS:
            fake = self.bin / tool
            fake.write_text(f'#!/bin/sh\nprintf "%s\\n" "{tool} $*" >> "{self.log}"\nexit 0\n')
            fake.chmod(0o755)
        self.home = self.work / "home"
        (self.home / ".config" / "BootMediaKit").mkdir(parents=True)
        (self.home / ".config" / "BootMediaKit" / "BootMediaKit.ini").write_text("[theme]\nmode=dark\n")
        self.system_before = system_snapshot()

    def tearDown(self):
        self.assertEqual(system_snapshot(), self.system_before, msg="a valódi rendszerútvonalak megváltoztak")

    def make_root(self, name="root", marker=True) -> Path:
        root = self.work / name
        root.mkdir(parents=True)
        if marker:
            (root / MARKER).write_text("")
        return root

    def run_script(self, script: str, root: str | Path | None, cwd: Path | None = None):
        env = {
            "PATH": f"{self.bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
            "HOME": str(self.home),
            "LC_ALL": "C",
        }
        if root is not None:
            env["BMK_INSTALL_ROOT"] = str(root)
        return subprocess.run(
            ["bash", str(ROOT / script)], env=env, cwd=cwd or self.work,
            capture_output=True, text=True, timeout=120,
        )

    def calls(self) -> list[str]:
        return self.log.read_text().splitlines() if self.log.exists() else []


class TestModeInstallTests(InstallScriptCase):
    def install(self, root):
        result = self.run_script("install.sh", root)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        return result

    def assert_installed(self, root: Path):
        found = {path: mode for path, mode in tree(root).items() if path not in SHARED_DIRS}
        self.assertEqual(found, INSTALLED)
        for target, source in SOURCES.items():
            self.assertEqual((root / target).read_bytes(), (ROOT / source).read_bytes(), msg=target)
        self.assertEqual((root / "usr/bin/bootmediakit").read_text(), LAUNCHER)
        # The wrapper and the launcher name the real paths, not the test root.
        self.assertNotIn(str(root), (root / "usr/libexec/bootmediakit/bootmediakit-worker").read_text())

    def test_install_creates_exactly_the_expected_files(self):
        root = self.make_root()
        self.install(root)
        self.assert_installed(root)
        self.assertEqual(self.calls(), [], msg="tesztmódban sudo, pacman vagy gyorsítótár-frissítés futott")

    def test_install_twice_and_upgrade_removes_obsolete_files_and_leftovers(self):
        root = self.make_root()
        self.install(root)
        app_dir = root / "usr/lib/bootmediakit"
        (app_dir / "obsolete_module.py").write_text("# from an older version\n")
        (root / "usr/lib/bootmediakit.new").mkdir()
        (root / "usr/lib/bootmediakit.new" / "half.py").write_text("")
        (root / "usr/lib/bootmediakit.old").mkdir()
        self.install(root)
        self.assert_installed(root)
        self.assertFalse((app_dir / "obsolete_module.py").exists())
        self.assertFalse((root / "usr/lib/bootmediakit.new").exists())
        self.assertFalse((root / "usr/lib/bootmediakit.old").exists())

    def test_uninstall_removes_ours_and_keeps_foreign_files_and_settings(self):
        root = self.make_root()
        foreign = [
            "usr/share/applications/other.desktop",
            "usr/share/polkit-1/actions/org.other.policy",
            "usr/share/icons/hicolor/scalable/apps/other.svg",
            "usr/lib/other/module.py",
            "usr/bin/other",
        ]
        for name in foreign:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text("foreign\n")
        self.install(root)
        (root / "usr/lib/bootmediakit.old").mkdir()
        result = self.run_script("uninstall.sh", root)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        remaining = set(tree(root))
        for name in foreign:
            self.assertIn(name, remaining)
        ours = [name for name in remaining if "bootmediakit" in name]
        self.assertEqual(ours, [], msg="árva BootMediaKit-fájl maradt")
        self.assertTrue((self.home / ".config/BootMediaKit/BootMediaKit.ini").exists())
        again = self.run_script("uninstall.sh", root)
        self.assertEqual(again.returncode, 0, msg=again.stderr)
        self.assertEqual(self.calls(), [])


class InvalidRootTests(InstallScriptCase):
    """An invalid BMK_INSTALL_ROOT stops both scripts before any write or removal."""

    def plant(self, root: Path) -> None:
        # What a mistaken removal would hit first.
        target = root / "usr/lib/bootmediakit"
        target.mkdir(parents=True, exist_ok=True)
        (target / "app.py").write_text("keep\n")

    def assert_rejected(self, value, watched: Path, cwd: Path | None = None):
        before = tree(watched)
        for script in ("install.sh", "uninstall.sh"):
            with self.subTest(script=script, root=str(value)):
                result = self.run_script(script, value, cwd=cwd)
                self.assertEqual(result.returncode, 2, msg=result.stderr)
                self.assertIn("BMK_INSTALL_ROOT", result.stderr)
                self.assertEqual(tree(watched), before)
                self.assertEqual(self.calls(), [])

    def test_root_without_marker(self):
        root = self.make_root(marker=False)
        self.plant(root)
        self.assert_rejected(root, root)

    def test_marker_that_is_a_symlink(self):
        root = self.make_root(marker=False)
        (self.work / "elsewhere").write_text("")
        (root / MARKER).symlink_to(self.work / "elsewhere")
        self.plant(root)
        self.assert_rejected(root, root)

    def test_slash(self):
        self.assert_rejected("/", self.work)
        self.assert_rejected("//", self.work)

    def test_relative_path(self):
        root = self.make_root("relative/root")
        self.plant(root)
        self.assert_rejected("relative/root", root, cwd=self.work)

    def test_symlinked_root_and_symlinked_parent(self):
        root = self.make_root()
        self.plant(root)
        link = self.work / "link-root"
        link.symlink_to(root)
        self.assert_rejected(link, root)
        parent_link = self.work / "link-parent"
        parent_link.symlink_to(self.work)
        self.assert_rejected(parent_link / "root", root)

    def test_missing_and_dotted_paths(self):
        root = self.make_root()
        self.plant(root)
        self.assert_rejected(self.work / "missing", root)
        self.assert_rejected(f"{root}/../root", root)


class RealModeTests(InstallScriptCase):
    def lines(self, script):
        return (ROOT / script).read_text(encoding="utf-8").splitlines()

    def code_lines(self, script):
        return [
            line for line in self.lines(script)
            if line.strip() and not line.lstrip().startswith(("#", "printf", "echo"))
        ]

    def test_without_the_variable_the_first_step_is_the_sudo_restart(self):
        if os.geteuid() == 0:
            self.skipTest("rootként a valódi telepítés futna; ez a teszt normál felhasználóval fut")
        for script in ("install.sh", "uninstall.sh"):
            with self.subTest(script=script):
                if self.log.exists():
                    self.log.unlink()
                result = self.run_script(script, None)
                self.assertEqual(result.returncode, 0, msg=result.stderr)
                self.assertEqual(self.calls(), [f"sudo bash {ROOT / script}"])

    def real_only_lines(self, script):
        """Code lines inside `if [[ -z "$ROOT" ...` blocks (nesting counted)."""
        inside, depth_stack = [], []
        for line in self.lines(script):
            stripped = line.strip()
            if stripped.startswith("if "):
                if any(depth_stack):
                    inside.append(stripped)
                depth_stack.append(stripped.startswith('if [[ -z "$ROOT"'))
                continue
            if stripped == "fi":
                depth_stack.pop()
                continue
            if any(depth_stack) and stripped and not stripped.startswith(("#", "printf", "echo")):
                inside.append(stripped)
        return inside

    def test_install_real_steps_are_today_s_steps_in_order(self):
        code = self.code_lines("install.sh")
        order = [
            'exec sudo bash "$0" "$@"',
            "command -v pacman",
            f"pacman -S --needed {PACKAGES}",
            f"pacman -D -q --asexplicit {PACKAGES}",
            '/usr/bin/python3 -B "$SCRIPT_DIR/fetch_uefi_ntfs.py" "$UEFI_DIR/uefi-ntfs.img"',
            'mv -T -- "$APP_DIR" "$APP_FINAL_DIR"',
            'install -o root -g root -m 0755 "$SCRIPT_DIR/bootmediakit-worker" "$WRAPPER_PATH"',
            'cat > "$BIN_PATH"',
            "gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor",
            "update-desktop-database -q /usr/share/applications",
        ]
        positions = []
        for needle in order:
            hits = [index for index, line in enumerate(code) if needle in line]
            self.assertEqual(len(hits), 1, msg=needle)
            positions.append(hits[0])
        self.assertEqual(positions, sorted(positions))
        # The steps on the real system run only without BMK_INSTALL_ROOT.
        real_only = self.real_only_lines("install.sh")
        for needle in order[:5] + order[-2:]:
            self.assertTrue(any(needle in line for line in real_only), msg=needle)
        # The install reason is set for exactly the installed packages.
        self.assertEqual(len([line for line in code if line.startswith("pacman -D")]), 1)

    def test_uninstall_real_paths_are_unchanged(self):
        code = self.code_lines("uninstall.sh")
        for name in (
            "/usr/lib/bootmediakit", "/usr/lib/bootmediakit.new", "/usr/lib/bootmediakit.old",
            "/usr/share/bootmediakit", "/usr/bin/bootmediakit", "/usr/libexec/bootmediakit/bootmediakit-worker",
            "/usr/share/polkit-1/actions/org.bootmediakit.policy", "/usr/share/applications/bootmediakit.desktop",
            "/usr/share/icons/hicolor/scalable/apps/bootmediakit.svg",
        ):
            self.assertTrue(any(f'"$ROOT{name}"' in line for line in code if line.startswith("rm ")), msg=name)
        real_only = self.real_only_lines("uninstall.sh")
        for needle in ("update-desktop-database -q", "gtk-update-icon-cache -q"):
            self.assertTrue(any(needle in line for line in real_only), msg=needle)
        # Nothing is removed before the root check and the sudo restart.
        lines = self.code_lines("uninstall.sh")
        first_rm = next(index for index, line in enumerate(lines) if line.startswith("rm "))
        sudo = next(index for index, line in enumerate(lines) if "exec sudo" in line)
        check = next(index for index, line in enumerate(lines) if "realpath -e" in line)
        self.assertLess(check, sudo)
        self.assertLess(sudo, first_rm)

    def test_install_reason_is_not_parsed_from_output(self):
        # Rule 11: no script decision depends on a program's localised text.
        for script in ("install.sh", "uninstall.sh"):
            text = (ROOT / script).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"pacman[^\n|]*\|\s*grep", text), msg=script)


if __name__ == "__main__":
    unittest.main()
