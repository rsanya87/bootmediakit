"""Diagnostic report for bug reports (T3).

The report is built only when the user asks for it, shown to the user and
copied by the user; nothing is sent anywhere and nothing is written to disk.
Standard library only, no Qt: the GUI passes in what it knows about itself
and the last operation.

Personal data. The report is an allowlist of fixed keys: it never contains
the image path or name, device or partition paths, model, serial number,
WWN, by-id names, volume labels, UUIDs, mount points, the user name, the
host name or the home directory. The only free text is the last worker
error message; it goes through redact(), and a line that still holds a
known identifier after the replacements is dropped (fail-closed,
INVARIANTS B3). Program versions come from the programs themselves with
LC_ALL=C; no package manager is called (INVARIANTS B7).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

REPORT_TITLE = "BootMediaKit diagnostics"
REPORT_FORMAT = "1"
INSTALLED_APP_DIR = Path("/usr/lib/bootmediakit")
INSTALLED_WORKER = INSTALLED_APP_DIR / "worker.py"
INSTALLED_WRAPPER = Path("/usr/libexec/bootmediakit/bootmediakit-worker")
# The GUI's own files; the report says whether they equal the installed copy.
# The bmk_gui package files are listed one by one (T2); a test keeps
# the list equal to the package in the repository.
GUI_FILES = (
    "app.py", "diagnostics.py", "iso_utils.py", "theme.py", "ui_helpers.py", "version.py",
    "bmk_gui/__init__.py", "bmk_gui/devices.py", "bmk_gui/dialogs.py", "bmk_gui/widgets.py", "bmk_gui/texts.py", "bmk_gui/device_controller.py", "bmk_gui/operation_controller.py",
)
TOOL_TIMEOUT = 3.0
MAX_VALUE_LENGTH = 200
MAX_EVENTS = 20
# (report name, command, optional). Flags checked against the installed
# man pages or measured (docs/history/, T3 diagnostics).
TOOLS: tuple[tuple[str, tuple[str, ...], bool], ...] = (
    ("grub-install", ("grub-install", "--version"), False),
    ("sfdisk", ("sfdisk", "--version"), False),
    ("wipefs", ("wipefs", "--version"), False),
    ("lsblk", ("lsblk", "--version"), False),
    ("mkfs.ntfs", ("mkfs.ntfs", "--version"), False),
    ("ntfs-3g", ("ntfs-3g", "--version"), False),
    ("7z", ("7z", "i"), False),
    ("qemu-system-x86_64", ("qemu-system-x86_64", "--version"), True),
)
REMOVED = "<removed>"

Runner = Callable[..., subprocess.CompletedProcess]


@dataclass
class OperationInfo:
    """What the GUI knows about the last write; no paths, no identifiers."""

    mode: str = ""
    verify: bool | None = None
    result: str = "none"
    exit_code: int | None = None
    target_state: str = ""
    events: Sequence[tuple[str, int | None]] = ()
    error_msg_id: str = ""
    error_text: str = ""


@dataclass
class TargetInfo:
    """The selected drive, reduced to non-identifying properties."""

    size_bytes: int = 0
    tran: str = ""
    removable: bool | None = None
    partitions: int = 0
    logical_sector: int | None = None


@dataclass
class ReportInput:
    app_version: str
    app_dir: Path
    pyside_version: str = ""
    qt_version: str = ""
    qt_platform: str = ""
    operation: OperationInfo = field(default_factory=OperationInfo)
    target: TargetInfo | None = None
    # Values that must not appear in the report: the image path, device and
    # partition paths, and every model, serial, WWN, label, by-id name and
    # mount point the GUI saw in lsblk.
    image_path: str = ""
    device_paths: Sequence[str] = ()
    identifiers: Sequence[str] = ()
    mountpoints: Sequence[str] = ()


# -- collection -------------------------------------------------------------


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:MAX_VALUE_LENGTH]
    return ""


def tool_version(
    argv: Sequence[str],
    optional: bool = False,
    *,
    runner: Runner | None = None,
    which: Callable[[str], str | None] | None = None,
    environ: Mapping[str, str] | None = None,
) -> str:
    """First output line of a version command, or a machine-readable state."""
    runner = runner or subprocess.run
    which = which or shutil.which
    path = which(argv[0])
    if not path:
        return "not installed (optional)" if optional else "not found"
    env = dict(os.environ if environ is None else environ)
    env["LC_ALL"] = "C"
    try:
        result = runner(
            [path, *argv[1:]],
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError as exc:
        return f"error: {type(exc).__name__}"
    line = first_line(result.stdout or "") or first_line(result.stderr or "")
    if result.returncode != 0:
        return f"exit {result.returncode}" + (f": {line}" if line else "")
    return line or "no output"


def file_digest(path: Path) -> str:
    """First 16 hex digits of the SHA-256, or a state."""
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return "not found"
    except OSError:
        return "unreadable"
    return digest[:16]


def run_location(app_dir: Path, installed_dir: Path = INSTALLED_APP_DIR) -> str:
    try:
        same = app_dir.resolve() == installed_dir.resolve()
    except OSError:
        same = False
    return "installed" if same else "source"


def gui_files_match(app_dir: Path, installed_dir: Path = INSTALLED_APP_DIR) -> str:
    """Whether the running GUI files equal the installed ones (names only)."""
    if not installed_dir.is_dir():
        return "installed copy not found"
    different = []
    for name in GUI_FILES:
        if file_digest(app_dir / name) != file_digest(installed_dir / name):
            different.append(name)
    return "yes" if not different else "no (" + ", ".join(different) + ")"


def os_release(path: Path = Path("/etc/os-release")) -> str:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "unknown"
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values[key.strip()] = value.strip().strip('"').strip("'")
    pretty = values.get("PRETTY_NAME") or values.get("NAME") or "unknown"
    ident = ", ".join(f"{key}={values[key]}" for key in ("ID", "VERSION_ID") if values.get(key))
    return f"{pretty} ({ident})" if ident else pretty


def ntfs3_state(
    kernel: str,
    proc_filesystems: Path = Path("/proc/filesystems"),
    modules_dir: Path = Path("/lib/modules"),
) -> str:
    """ntfs3 in the running kernel: loaded, available as a module, or not found."""
    try:
        if any(line.split()[-1:] == ["ntfs3"] for line in proc_filesystems.read_text().splitlines()):
            return "loaded"
    except OSError:
        pass
    for name in ("modules.builtin", "modules.dep"):
        try:
            if re.search(r"(^|/)ntfs3\.ko", (modules_dir / kernel / name).read_text(), flags=re.MULTILINE):
                return "available (module)" if name == "modules.dep" else "built in"
        except OSError:
            continue
    return "not found"


def logical_sector_size(device_path: str, sys_block: Path = Path("/sys/block")) -> int | None:
    """The drive's logical sector size from sysfs; the name is not reported."""
    name = os.path.basename(os.path.realpath(device_path)) if device_path else ""
    if not name:
        return None
    try:
        return int((sys_block / name / "queue" / "logical_block_size").read_text().strip())
    except (OSError, ValueError):
        return None


def ntfs_driver_used(events: Iterable[tuple[str, int | None]]) -> str:
    ids = [msg_id for msg_id, _percent in events]
    if "worker.ntfs.ntfs3g_fallback" in ids:
        return "ntfs-3g (fallback)"
    if "worker.ntfs.mounting_ntfs3" in ids:
        return "ntfs3"
    return "not used"


def operation_result(state: str, *, cancelled: bool, exit_code: int, worker_started: bool) -> str:
    """The result word of the last operation, in the GUI's own order of cases."""
    if state == "complete":
        return "complete"
    if cancelled or exit_code == 130:
        return "cancelled"
    if not worker_started:
        return "not started"
    return "failed"


def failure_report(exc: BaseException) -> str:
    """What the dialog shows if building the report itself failed."""
    return f"{REPORT_TITLE}\nerror: {type(exc).__name__}\n"


# -- personal data ----------------------------------------------------------

_UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_BY_LINK = re.compile(r"/dev/disk/by-[a-z]+/[^\s'\"]+")
_DEVICE = re.compile(r"/dev/(?:sd[a-z]+|vd[a-z]+|hd[a-z]+|nvme\d+n\d+|mmcblk\d+|loop\d+|sr\d+|dm-\d+|mapper/[^\s'\"]+)(?:p?\d+)?")
_MEDIA = re.compile(r"/(?:run/)?media/[^/\s'\"]+/[^\s'\"]+")
_TEMP = re.compile(r"/run/bootmediakit-[^\s/'\"]+")
_HOME = re.compile(r"/home/[^/\s'\"]+")
# What may not survive redaction at all (the fail-closed gate).
_LEFTOVER = re.compile(r"/home/(?!<USER>)|/(?:run/)?media/|/dev/disk/by-[a-z]+/(?!<ID>)")


def _by_link(match: re.Match[str]) -> str:
    # Keep a trailing ':' (an lsblk error says "<path>: <reason>").
    return "<ID>:" if match.group(0).endswith(":") else "<ID>"


# Generic system mount points identify nobody; they stay readable.
SYSTEM_MOUNTPOINTS = frozenset({"/", "/home", "/boot", "/boot/efi", "/efi", "/usr", "/var", "/tmp", "/srv", "/opt", "[SWAP]"})
MIN_IDENTIFIER_LENGTH = 4


@dataclass(frozen=True)
class Sensitive:
    value: str
    placeholder: str
    # Device identifiers are matched in any case; the user and host names
    # only as written (a host named like the distribution must not drop the
    # os line).
    any_case: bool = True


def sensitive_values(data: ReportInput, user: str, host: str, home: str) -> list[Sensitive]:
    """Known values to replace, longest first."""
    items: list[Sensitive] = []
    if data.image_path:
        image = Path(data.image_path)
        items += [Sensitive(str(image), "<ISO>"), Sensitive(image.name, "<ISO>")]
        if str(image.parent) not in SYSTEM_MOUNTPOINTS:
            items.append(Sensitive(str(image.parent), "<ISO_DIR>"))
        if len(image.stem) >= MIN_IDENTIFIER_LENGTH:
            items.append(Sensitive(image.stem, "<ISO>"))
    items += [Sensitive(path, "<DEVICE>") for path in data.device_paths]
    items += [Sensitive(value, "<MOUNT>") for value in data.mountpoints if value not in SYSTEM_MOUNTPOINTS]
    items += [
        Sensitive(value, "<ID>") for value in data.identifiers
        if len(value.strip()) >= MIN_IDENTIFIER_LENGTH
    ]
    if home and home not in SYSTEM_MOUNTPOINTS:
        items.append(Sensitive(home, "~", any_case=False))
    if len(user) >= 3:
        items.append(Sensitive(user, "<USER>", any_case=False))
    if len(host) >= 3:
        items.append(Sensitive(host, "<HOST>", any_case=False))
    seen: set[str] = set()
    result = []
    for item in sorted(items, key=lambda entry: len(entry.value.strip()), reverse=True):
        value = item.value.strip()
        if len(value) >= 2 and value not in seen:
            seen.add(value)
            result.append(Sensitive(value, item.placeholder, item.any_case))
    return result


def _still_present(line: str, items: Sequence[Sensitive]) -> bool:
    lowered = line.lower()
    return any(
        (item.value.lower() in lowered) if item.any_case else (item.value in line)
        for item in items
    )


def redact(text: str, items: Sequence[Sensitive]) -> str:
    """Replace known and pattern-shaped identifiers; drop lines that keep any."""
    out = []
    for line in text.splitlines():
        for item in items:
            if item.any_case:
                line = re.sub(re.escape(item.value), item.placeholder, line, flags=re.IGNORECASE)
            else:
                line = line.replace(item.value, item.placeholder)
        line = _BY_LINK.sub(_by_link, line)
        line = _TEMP.sub("<TEMP>", line)
        line = _MEDIA.sub("<MOUNT>", line)
        line = _DEVICE.sub("<DEVICE>", line)
        line = _HOME.sub("/home/<USER>", line)
        line = _UUID.sub("<UUID>", line)
        if _LEFTOVER.search(line) or _still_present(line, items):
            line = REMOVED
        out.append(line[:MAX_VALUE_LENGTH * 2])
    return "\n".join(out)


# -- report -----------------------------------------------------------------


def _yes_no(value: bool | None) -> str:
    return "unknown" if value is None else ("yes" if value else "no")


def build_report(
    data: ReportInput,
    *,
    runner: Runner | None = None,
    which: Callable[[str], str | None] | None = None,
    environ: Mapping[str, str] | None = None,
    installed_dir: Path = INSTALLED_APP_DIR,
    installed_wrapper: Path = INSTALLED_WRAPPER,
    os_release_path: Path = Path("/etc/os-release"),
    proc_filesystems: Path = Path("/proc/filesystems"),
    modules_dir: Path = Path("/lib/modules"),
    uname: os.uname_result | None = None,
) -> str:
    env = dict(os.environ if environ is None else environ)
    uts = uname or os.uname()
    home = env.get("HOME", "")
    user = env.get("USER") or env.get("LOGNAME") or (Path(home).name if home else "")
    items = sensitive_values(data, user, uts.nodename, home)
    lines: list[tuple[str, str]] = [
        ("format", REPORT_FORMAT),
        ("[program]", ""),
        ("app_version", data.app_version),
        ("run_from", run_location(data.app_dir, installed_dir)),
        ("gui_files_match_installed", gui_files_match(data.app_dir, installed_dir)),
        ("installed_worker_sha256", file_digest(installed_dir / "worker.py")),
        ("installed_wrapper_sha256", file_digest(installed_wrapper)),
        ("[system]", ""),
        ("kernel", uts.release),
        ("os", os_release(os_release_path)),
        ("python", ".".join(str(part) for part in sys.version_info[:3])),
        ("pyside6", data.pyside_version or "unknown"),
        ("qt", data.qt_version or "unknown"),
        ("qt_platform", data.qt_platform or "unknown"),
        ("desktop", env.get("XDG_CURRENT_DESKTOP", "") or "unknown"),
        ("session_type", env.get("XDG_SESSION_TYPE", "") or "unknown"),
        ("ntfs3_kernel", ntfs3_state(uts.release, proc_filesystems, modules_dir)),
        ("[tools]", ""),
    ]
    for name, argv, optional in TOOLS:
        lines.append((name, tool_version(argv, optional, runner=runner, which=which, environ=env)))
    op = data.operation
    lines += [
        ("[last_operation]", ""),
        ("mode", op.mode or "none"),
        ("verify", _yes_no(op.verify) if op.mode else "none"),
        ("result", op.result),
        ("exit_code", "none" if op.exit_code is None else str(op.exit_code)),
        ("target_state", op.target_state or "none"),
        ("ntfs_driver_used", ntfs_driver_used(op.events)),
        ("events", ", ".join(
            f"{msg_id} {percent}" if percent is not None else msg_id
            for msg_id, percent in list(op.events)[-MAX_EVENTS:]
        ) or "none"),
        ("error_msg_id", op.error_msg_id or "none"),
        ("error", " | ".join(redact(op.error_text, items).splitlines()) if op.error_text else "none"),
    ]
    target = data.target
    if target is None:
        lines.append(("target", "none"))
    else:
        lines.append(("target", (
            f"{target.size_bytes / 1024 ** 3:.1f} GiB, tran={target.tran or 'unknown'}, "
            f"rm={_yes_no(target.removable)}, partitions={target.partitions}, "
            f"logical_sector={target.logical_sector or 'unknown'}"
        )))
    text = [REPORT_TITLE]
    for key, value in lines:
        if key.startswith("["):
            text.append(key)
        else:
            # Every value goes through the same filter; the keys are fixed.
            text.append(f"{key}: {redact(value, items) if value else value}")
    return "\n".join(text) + "\n"
