"""The CI job summary of verbose unittest logs (tests/ci_test_summary.py, T2).

Proof level: unit, with hand-written logs in the shapes unittest prints.
"""

from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ci_test_summary as summary  # noqa: E402

CLEAN_LOG = """\
test_a (test_loop_raw.LoopRawTests.test_a) ... ok
test_b (test_loop_raw.LoopRawTests.test_b)
A docstring's first line ... ok
test_c (test_loop_windows_uefi_ovmf.LoopWindowsUefiOvmfBootTests.test_c) ...
[T2 OVMF versions] QEMU emulator version 11.1.3; OVMF: /x/OVMF_CODE.fd
[T2 OVMF] 2.1 s, exit=-9, debugcon=b'BMK-EFI-BOOT-OK'
ok

----------------------------------------------------------------------
Ran 3 tests in 12.345s

OK
"""

SKIP_LOG = """\
test_a (test_loop_raw.LoopRawTests.test_a) ... ok
test_q (test_loop_windows_bios.LoopWindowsBiosWriterTests.test_q) ... skipped 'QEMU-próba kihagyva: BMK_QEMU=1 szükséges.'

----------------------------------------------------------------------
Ran 2 tests in 1.000s

OK (skipped=1)
"""

FAILED_LOG = """\
test_a (test_loop_raw.LoopRawTests.test_a) ... FAIL
test_b (test_loop_raw.LoopRawTests.test_b) ... ERROR
test_c (test_loop_raw.LoopRawTests.test_c) ... ok

======================================================================
FAIL: test_a (test_loop_raw.LoopRawTests.test_a)
----------------------------------------------------------------------
Traceback (most recent call last):
AssertionError: ok

----------------------------------------------------------------------
Ran 3 tests in 1.000s

FAILED (failures=1, errors=1)
"""


class CiTestSummaryTests(unittest.TestCase):
    def run_main(self, log: str, *flags: str) -> tuple[int, str, str]:
        directory = Path(tempfile.mkdtemp(prefix="bmk-ci-summary-"))
        self.addCleanup(shutil.rmtree, directory, True)
        log_path = directory / "unit.log"
        log_path.write_text(log, encoding="utf-8")
        target = directory / "summary.md"
        output = io.StringIO()
        with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(target)}), redirect_stdout(output):
            status = summary.main([str(log_path), "Integration", *flags])
        return status, target.read_text(encoding="utf-8"), output.getvalue()

    def test_clean_log_with_docstring_and_interleaved_output_is_counted_per_module(self):
        status, report, _ = self.run_main(CLEAN_LOG, "--fail-on-skip")
        self.assertEqual(status, 0)
        self.assertIn("| `test_loop_raw` | 2 | 2 | 0 | 0 | 0 |", report)
        self.assertIn("| `test_loop_windows_uefi_ovmf` | 1 | 1 | 0 | 0 | 0 |", report)
        self.assertIn("| **Total** | **3** | **3** | **0** | **0** | **0** |", report)
        self.assertNotIn("Summary check failed", report)

    def test_skip_is_listed_with_its_reason_and_fails_only_when_asked(self):
        status, report, _ = self.run_main(SKIP_LOG)
        self.assertEqual(status, 0)
        self.assertIn("QEMU-próba kihagyva: BMK_QEMU=1 szükséges.", report)
        self.assertIn("| **Total** | **2** | **1** | **1** | **0** | **0** |", report)
        status, report, printed = self.run_main(SKIP_LOG, "--fail-on-skip")
        self.assertEqual(status, 1)
        self.assertIn("1 test(s) skipped in a step that must not skip", report)
        self.assertIn("::error::", printed)

    def test_failures_and_errors_are_counted_and_agree_with_unittest(self):
        status, report, _ = self.run_main(FAILED_LOG)
        self.assertEqual(status, 0)
        self.assertIn("| `test_loop_raw` | 3 | 1 | 0 | 1 | 1 |", report)

    def test_a_count_mismatch_or_a_missing_closing_line_is_an_error(self):
        status, report, _ = self.run_main(CLEAN_LOG.replace("Ran 3 tests", "Ran 4 tests"))
        self.assertEqual(status, 1)
        self.assertIn("unittest ran 4 tests, the log lists 3", report)
        status, report, _ = self.run_main(SKIP_LOG.replace("OK (skipped=1)", "OK"))
        self.assertEqual(status, 1)
        self.assertIn("skipped=0, the log lists 1", report)
        status, report, _ = self.run_main("garbage\n")
        self.assertEqual(status, 1)
        self.assertIn("no unittest 'Ran N tests'", report)

    def test_bad_arguments_give_usage(self):
        with redirect_stdout(io.StringIO()), patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(summary.main(["only-one"]), 2)
            self.assertEqual(summary.main(["log", "title", "--unknown"]), 2)


if __name__ == "__main__":
    unittest.main()
