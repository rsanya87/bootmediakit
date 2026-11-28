"""Summarise a verbose unittest log for the CI job summary (T2).

Usage (CI):

    python3 -I tests/ci_test_summary.py LOG TITLE [--fail-on-skip]

Reads the output of ``python3 -m unittest discover ... -v`` (stdout and
stderr together), counts the run, passed, skipped, failed and erroring
tests per module and appends a Markdown table to the file named by
GITHUB_STEP_SUMMARY (or prints it when that is unset). The per-test lines
are cross-checked with unittest's own "Ran N tests" line and closing
"OK"/"FAILED (...)" line; a mismatch is an error, so a log the parser does
not understand cannot pass as a clean summary.

Exit status: 0 if the counts agree and (with --fail-on-skip) nothing was
skipped; 1 otherwise. The unittest exit status itself is checked by the CI
step, not here.

Only the standard library; it runs with "python3 -I".
"""

from __future__ import annotations

import os
import re
import sys
from collections import OrderedDict
from pathlib import Path

TEST_START = re.compile(r"^(test\w*) \(([\w.]+)\)")
INLINE_RESULT = re.compile(r" \.\.\. (ok|FAIL|ERROR|skipped '(.*)'|expected failure|unexpected success)\s*$")
ALONE_RESULT = re.compile(r"^(ok|FAIL|ERROR|skipped '(.*)'|expected failure|unexpected success)\s*$")
RAN = re.compile(r"^Ran (\d+) tests? in ")
CLOSING = re.compile(r"^(OK|FAILED)(?: \((.*)\))?\s*$")
STATUS_COLUMNS = ("ok", "skipped", "failed", "error")


def parse(text: str) -> dict[str, object]:
    """Per-test outcomes, unittest's totals and the skip reasons."""
    outcomes: OrderedDict[str, str] = OrderedDict()
    reasons: dict[str, str] = {}
    current: str | None = None
    ran = None
    closing: dict[str, int] = {}
    closing_word = None
    for line in text.splitlines():
        start = TEST_START.match(line)
        if start:
            current = start.group(2)
        result = INLINE_RESULT.search(line) or (ALONE_RESULT.match(line) if current else None)
        if result and current and current not in outcomes:
            word = result.group(1)
            if word.startswith("skipped"):
                outcomes[current] = "skipped"
                reasons[current] = result.group(2) or ""
            elif word in ("ok", "expected failure"):
                outcomes[current] = "ok"
            elif word == "FAIL" or word == "unexpected success":
                outcomes[current] = "failed"
            else:
                outcomes[current] = "error"
            current = None
            continue
        ran_match = RAN.match(line)
        if ran_match:
            ran = int(ran_match.group(1))
        closing_match = CLOSING.match(line)
        if closing_match and ran is not None:
            closing_word = closing_match.group(1)
            for part in (closing_match.group(2) or "").split(","):
                if "=" in part:
                    key, value = part.strip().split("=", 1)
                    closing[key] = int(value)
    return {"outcomes": outcomes, "reasons": reasons, "ran": ran, "closing_word": closing_word, "closing": closing}


def summarise(parsed: dict[str, object], title: str, fail_on_skip: bool) -> tuple[str, list[str]]:
    outcomes: OrderedDict[str, str] = parsed["outcomes"]  # type: ignore[assignment]
    reasons: dict[str, str] = parsed["reasons"]  # type: ignore[assignment]
    closing: dict[str, int] = parsed["closing"]  # type: ignore[assignment]
    problems: list[str] = []
    modules: OrderedDict[str, dict[str, int]] = OrderedDict()
    for test_id, status in outcomes.items():
        counts = modules.setdefault(test_id.split(".")[0], dict.fromkeys(STATUS_COLUMNS, 0))
        counts[status] += 1
    totals = {column: sum(counts[column] for counts in modules.values()) for column in STATUS_COLUMNS}
    if parsed["ran"] is None or parsed["closing_word"] is None:
        problems.append("the log has no unittest 'Ran N tests' and closing 'OK'/'FAILED' line")
    else:
        if parsed["ran"] != len(outcomes):
            problems.append(f"unittest ran {parsed['ran']} tests, the log lists {len(outcomes)}")
        if closing.get("skipped", 0) != totals["skipped"]:
            problems.append(f"unittest reports skipped={closing.get('skipped', 0)}, the log lists {totals['skipped']}")
        if closing.get("failures", 0) != totals["failed"] or closing.get("errors", 0) != totals["error"]:
            problems.append("the failure/error counts of unittest and of the log differ")
    if fail_on_skip and totals["skipped"]:
        problems.append(f"{totals['skipped']} test(s) skipped in a step that must not skip")
    lines = [f"### {title}", "", "| Module | Run | Passed | Skipped | Failed | Errors |", "|---|---:|---:|---:|---:|---:|"]
    for module, counts in modules.items():
        run = sum(counts.values())
        lines.append(f"| `{module}` | {run} | {counts['ok']} | {counts['skipped']} | {counts['failed']} | {counts['error']} |")
    lines.append(
        f"| **Total** | **{len(outcomes)}** | **{totals['ok']}** | **{totals['skipped']}** | "
        f"**{totals['failed']}** | **{totals['error']}** |"
    )
    if reasons:
        lines += ["", "Skipped:", ""]
        lines += [f"- `{test_id}`: {reason}" for test_id, reason in reasons.items()]
    if problems:
        lines += ["", "**Summary check failed:**", ""] + [f"- {problem}" for problem in problems]
    return "\n".join(lines) + "\n", problems


def main(argv: list[str]) -> int:
    args = [arg for arg in argv if not arg.startswith("--")]
    fail_on_skip = "--fail-on-skip" in argv
    if len(args) != 2 or any(arg not in ("--fail-on-skip",) for arg in argv if arg.startswith("--")):
        print("Usage: ci_test_summary.py LOG TITLE [--fail-on-skip]", file=sys.stderr)
        return 2
    log, title = args
    text = Path(log).read_text(encoding="utf-8", errors="replace")
    report, problems = summarise(parse(text), title, fail_on_skip)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as stream:
            stream.write(report + "\n")
    print(report)
    for problem in problems:
        print(f"::error::{title}: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
