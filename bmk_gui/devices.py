"""Drive data of the GUI's device list, without Qt (T2, moved from app.py).

lsblk output, stable drive identity and the safety reasons a drive is not
offered as a target. The privileged worker checks the target again; this
module only decides what the GUI shows and preselects.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Any


def human_size(value: int | float) -> str:
    size = float(value)
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TiB"


# Columns of the GUI's device list (VENDOR: part of the stable key that
# recognises a returning drive; see stable_device_key()).
LSBLK_OUTPUT_COLUMNS = (
    "PATH,NAME,TYPE,SIZE,MODEL,VENDOR,SERIAL,WWN,TRAN,RM,RO,MAJ:MIN,"
    "PKNAME,FSTYPE,LABEL,PARTTYPE,PARTLABEL,MOUNTPOINTS"
)


def run_lsblk() -> list[dict[str, Any]]:
    command = [
        "lsblk", "--json", "--bytes", "--paths", "--tree",
        "--output", LSBLK_OUTPUT_COLUMNS,
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=5)
    return json.loads(result.stdout).get("blockdevices", [])


def read_diskseq(maj_min: str) -> str:
    try:
        return (Path("/sys/dev/block") / maj_min / "diskseq").read_text(encoding="ascii").strip()
    except OSError:
        return ""


def device_by_id(path: str) -> str:
    wanted = os.path.realpath(path)
    directory = Path("/dev/disk/by-id")
    try:
        matches = sorted(
            str(entry) for entry in directory.iterdir()
            if entry.is_symlink() and os.path.realpath(entry) == wanted
        )
    except OSError:
        return ""
    return next((item for item in matches if "-part" not in Path(item).name), matches[0] if matches else "")


def flatten_partitions(node: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for child in node.get("children") or []:
        result.append(child)
        result.extend(flatten_partitions(child))
    return result


def disk_identity(disk: dict[str, Any], *, read_system: bool = True) -> dict[str, Any]:
    """The drive's identifying data from its lsblk entry; with ``read_system``
    also its disk sequence number and /dev/disk/by-id link (read from the
    system). The measuring instance of the window minimum (T8) shows an
    example drive and reads nothing."""
    path = str(disk.get("path") or "")
    maj_min = str(disk.get("maj:min") or "")
    return {
        "path": path,
        "size": int(disk.get("size") or 0),
        "model": str(disk.get("model") or ""),
        "serial": str(disk.get("serial") or "").strip(),
        "wwn": str(disk.get("wwn") or "").strip(),
        "vendor": str(disk.get("vendor") or "").strip(),
        "tran": str(disk.get("tran") or "").strip().lower(),
        "rm": disk.get("rm") is True or str(disk.get("rm")).lower() in {"1", "true"},
        "maj_min": maj_min,
        "diskseq": read_diskseq(maj_min) if read_system else "",
        "by_id": device_by_id(path) if read_system else "",
    }


def _collapse(value: Any) -> str:
    return " ".join(str(value or "").split())


# The lost-drive notice by its kind (docs/MESSAGES.md, GUI texts).
LOST_NOTICE_IDS = {"lost": "gui.device.lost", "lost_no_id": "gui.device.lost_no_id"}
# The longest drive name a wrapping message shows (docs/MESSAGES.md): a
# longer one is cut there and ends in "…"; the full name is in the log and in
# the message's tooltip. An identifier may be shortened where its full value
# is available elsewhere (the maintainer's rule, the fix before T8).
DEVICE_NAME_LIMIT = 32
ELLIPSIS = "\u2026"


def shown_device_name(name: str, limit: int = DEVICE_NAME_LIMIT) -> str:
    """The drive name as a wrapping message shows it: unchanged up to
    ``limit`` characters, otherwise its first ``limit - 1`` characters
    (without trailing spaces) and "…"."""
    if len(name) <= limit:
        return name
    return name[: limit - 1].rstrip() + ELLIPSIS


def stable_device_key(device: dict[str, Any] | None) -> tuple[str, str, int, str, str] | None:
    """What recognises the same drive after it was plugged in again.

    The serial number or the WWN, plus the exact size, model and vendor; the
    device name, maj:min and disk sequence change on every plug-in. A drive
    without serial number and WWN has no key: it is never reselected
    automatically (fail-closed).
    """
    if not device:
        return None
    serial = str(device.get("serial") or "").strip()
    wwn = str(device.get("wwn") or "").strip()
    if not serial and not wwn:
        return None
    return (serial, wwn, int(device.get("size") or 0), _collapse(device.get("model")), _collapse(device.get("vendor")))


def same_device_still_present(previous: dict[str, Any] | None, candidate: dict[str, Any] | None) -> bool:
    """The same drive in the same plug-in session: name, numbers and identity."""
    if not previous or not candidate or previous.get("path") != candidate.get("path"):
        return False
    for key in ("maj_min", "size", "serial", "wwn", "diskseq"):
        if str(previous.get(key) or "").strip() != str(candidate.get(key) or "").strip():
            return False
    return _collapse(previous.get("model")) == _collapse(candidate.get("model"))


def unsafe_layout_reason(disk: dict[str, Any], identity: dict[str, Any] | None = None) -> str:
    """Why the drive is not a write target ("" if it is). ``identity`` is
    the drive's disk_identity when the caller has it already (the drive
    list reads it once; the measuring instance of the window minimum, T8,
    gives one read without the system)."""
    unsafe_types = {"crypt", "lvm", "raid", "raid0", "raid1", "raid5", "raid6", "raid10", "mpath"}
    unsafe_fs = {"crypto_luks", "lvm2_member", "swap", "linux_raid_member", "isw_raid_member", "ddf_raid_member"}
    if identity is None:
        identity = disk_identity(disk)
    if not any(identity.get(key) for key in ("serial", "wwn", "diskseq", "by_id")):
        return "Nem írható cél: a meghajtóhoz nem található stabil fizikai azonosító."
    for part in flatten_partitions(disk):
        kind = str(part.get("type") or "").lower()
        fstype = str(part.get("fstype") or "").lower()
        if kind in unsafe_types or fstype in unsafe_fs:
            return (
                f"Nem írható cél: védett/összetett kötet található "
                f"({part.get('path')}, {fstype or kind}, {part.get('label') or 'nincs címke'}). "
                "A LUKS/LVM/RAID/swap réteget előbb külön kell kezelni."
            )
    return ""


def mounted_paths(node: dict[str, Any]) -> list[str]:
    found: list[str] = []
    values = node.get("mountpoints") or []
    if isinstance(values, str):
        values = [values]
    for item in values:
        if item:
            found.append(str(item))
    for child in node.get("children") or []:
        found.extend(mounted_paths(child))
    return found


# -- source image on the target drive (T11) ---------------------------------
# A convenience check before the password prompt, not the safety check: it
# answers SOURCE_ON_TARGET only when the image's own filesystem is certainly
# on the selected drive. Every other case, a failure included, is
# SOURCE_UNDECIDED or SOURCE_NOT_ON_TARGET and does not block; the worker's
# fail-closed ensure_source_not_on_target decides (it is not imported here).
SOURCE_ON_TARGET = "on_target"
SOURCE_NOT_ON_TARGET = "not_on_target"
SOURCE_UNDECIDED = "undecided"
MOUNTINFO = Path("/proc/self/mountinfo")
# The kernel writes space, tab, newline and backslash in mountinfo paths as
# a backslash and three octal digits; every other byte is the path's own.
_MOUNTINFO_ESCAPE = re.compile(rb"\\([0-7]{3})")


def read_mountinfo() -> bytes:
    return MOUNTINFO.read_bytes()


def _mountinfo_text(field: bytes) -> str:
    """A mountinfo field as a path string, decoded like os.path.realpath's
    result (the file system encoding)."""
    return os.fsdecode(_MOUNTINFO_ESCAPE.sub(lambda match: bytes([int(match.group(1), 8)]), field))


def parse_mountinfo(data: bytes) -> list[tuple[str, str, str, str]]:
    """(MAJ:MIN, mount point, filesystem type, source) for every line.

    A line has six fields, optional fields, a "-" and then the type and the
    source (proc(5)). A malformed line raises ValueError.
    """
    entries = []
    for line in data.splitlines():
        if not line.strip():
            continue
        fields = line.split(b" ")
        if b"-" not in fields[6:]:
            raise ValueError("malformed mountinfo line")
        separator = fields.index(b"-", 6)
        if len(fields) < separator + 3:
            raise ValueError("malformed mountinfo line")
        entries.append((
            fields[2].decode("ascii"),
            _mountinfo_text(fields[4]),
            _mountinfo_text(fields[separator + 1]),
            _mountinfo_text(fields[separator + 2]),
        ))
    return entries


def _contains(mountpoint: str, path: str) -> bool:
    """The mount point holds the path: compared at a path component boundary,
    so /mnt/a does not hold /mnt/ab."""
    return mountpoint == "/" or path == mountpoint or path.startswith(mountpoint.rstrip("/") + "/")


def _maj_min(device_number: int) -> str:
    return f"{os.major(device_number)}:{os.minor(device_number)}"


def _tree_maj_mins(nodes: list[dict[str, Any]]) -> set[str]:
    found: set[str] = set()
    for node in nodes:
        if node.get("maj:min"):
            found.add(str(node["maj:min"]))
        found |= _tree_maj_mins(node.get("children") or [])
    return found


def source_on_target(
    image: str,
    target: dict[str, Any],
    lsblk_tree: list[dict[str, Any]],
    *,
    read=None,
    stat_path=None,
) -> str:
    """Whether the image file is on the selected target drive.

    target is a drive record of the device list (its own maj_min and every
    descendant in partitions: partitions and device-mapper layers on them);
    lsblk_tree is the last lsblk answer, the whole forest. read and
    stat_path replace the mountinfo reader and os.stat (tests).
    """
    try:
        return _source_on_target(image, target, lsblk_tree, read or read_mountinfo, stat_path or os.stat)
    except Exception:  # noqa: BLE001 - any failure leaves the decision to the worker
        return SOURCE_UNDECIDED


def _source_on_target(image, target, lsblk_tree, read, stat_path) -> str:
    real = os.path.realpath(os.path.expanduser(image))
    info = stat_path(real)
    if not stat.S_ISREG(info.st_mode):
        return SOURCE_UNDECIDED
    disk = str(target.get("maj_min") or "")
    if not disk:
        return SOURCE_UNDECIDED
    on_target = {disk} | {
        str(item["maj:min"]) for item in target.get("partitions") or [] if item.get("maj:min")
    }
    # The file's own device: a filesystem on a partition, on the disk itself
    # or on a device-mapper layer of the drive; a bind mount has it too.
    if _maj_min(info.st_dev) in on_target:
        return SOURCE_ON_TARGET
    # Otherwise the mount holding the file (btrfs and FUSE report another
    # device number for their files): its source device.
    holding = [entry for entry in parse_mountinfo(read()) if _contains(entry[1], real)]
    if not holding:
        return SOURCE_UNDECIDED
    deepest = max(len(entry[1]) for entry in holding)
    layers = [entry for entry in holding if len(entry[1]) == deepest and entry[2] != "autofs"]
    if len(layers) != 1:
        return SOURCE_UNDECIDED      # stacked mounts: the worker checks every layer
    maj_min, _mountpoint, filesystem, source = layers[0]
    candidates = set()
    if not maj_min.startswith("0:"):
        candidates.add(maj_min)
    if source.startswith("/dev/"):
        try:
            source_info = stat_path(source)
        except OSError:
            source_info = None
        if source_info is not None and stat.S_ISBLK(source_info.st_mode):
            candidates.add(_maj_min(source_info.st_rdev))
    if candidates & on_target:
        return SOURCE_ON_TARGET
    # Not on the drive only for a device the lsblk tree knows (so its
    # ancestry is known); a btrfs can have members on more devices.
    if not candidates or filesystem == "btrfs" or not candidates <= _tree_maj_mins(lsblk_tree):
        return SOURCE_UNDECIDED
    return SOURCE_NOT_ON_TARGET
