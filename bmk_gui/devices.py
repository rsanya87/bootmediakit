"""Drive data of the GUI's device list, without Qt (T2, moved from app.py).

lsblk output, stable drive identity and the safety reasons a drive is not
offered as a target. The privileged worker checks the target again; this
module only decides what the GUI shows and preselects.
"""

from __future__ import annotations

import json
import os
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


def disk_identity(disk: dict[str, Any]) -> dict[str, Any]:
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
        "diskseq": read_diskseq(maj_min),
        "by_id": device_by_id(path),
    }


def _collapse(value: Any) -> str:
    return " ".join(str(value or "").split())


# The lost-drive notice by its kind (docs/MESSAGES.md, GUI texts).
LOST_NOTICE_IDS = {"lost": "gui.device.lost", "lost_no_id": "gui.device.lost_no_id"}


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


def unsafe_layout_reason(disk: dict[str, Any]) -> str:
    unsafe_types = {"crypt", "lvm", "raid", "raid0", "raid1", "raid5", "raid6", "raid10", "mpath"}
    unsafe_fs = {"crypto_luks", "lvm2_member", "swap", "linux_raid_member", "isw_raid_member", "ddf_raid_member"}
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
