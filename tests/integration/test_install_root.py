"""install.sh and uninstall.sh in test mode as root (T1): owners and modes.

The same temporary-root test mode as tests/test_install.py, run as root so
that the owner flags really apply: every installed file and directory is
root:root with the expected mode, the staging swap leaves nothing behind,
the uninstaller removes everything of ours, and the real system paths do
not change. Opt-in like every integration test (BMK_INTEGRATION=1, root).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loop_helpers import skip_unless_integration_environment  # noqa: E402
from test_install import INSTALLED, MARKER, ROOT, SHARED_DIRS, system_snapshot, tree  # noqa: E402


class InstallAsRootTests(unittest.TestCase):
    def setUp(self):
        skip_unless_integration_environment()
        self.work = Path(tempfile.mkdtemp(prefix="bmk-install-root-test-"))
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.root = self.work / "root"
        self.root.mkdir()
        (self.root / MARKER).write_text("")
        self.system_before = system_snapshot()

    def tearDown(self):
        self.assertEqual(system_snapshot(), self.system_before, msg="a valódi rendszerútvonalak megváltoztak")

    def run_script(self, script):
        env = dict(os.environ, BMK_INSTALL_ROOT=str(self.root), LC_ALL="C")
        return subprocess.run(["bash", str(ROOT / script)], env=env, capture_output=True, text=True, timeout=120)

    def test_installed_files_are_root_owned_with_their_modes(self):
        result = self.run_script("install.sh")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        found = {path: mode for path, mode in tree(self.root).items() if path not in SHARED_DIRS}
        self.assertEqual(found, INSTALLED)
        for relative in INSTALLED:
            info = os.lstat(self.root / relative)
            self.assertEqual((info.st_uid, info.st_gid), (0, 0), msg=relative)
        self.assertFalse((self.root / "usr/lib/bootmediakit.new").exists())
        self.assertFalse((self.root / "usr/lib/bootmediakit.old").exists())
        # Upgrade over the existing installation, then remove it.
        result = self.run_script("install.sh")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        result = self.run_script("uninstall.sh")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual([name for name in tree(self.root) if "bootmediakit" in name], [])

    def test_installed_mode_bits_allow_no_group_or_other_write(self):
        result = self.run_script("install.sh")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        for relative, mode in tree(self.root).items():
            self.assertEqual(mode & 0o022, 0, msg=relative)


if __name__ == "__main__":
    unittest.main()
