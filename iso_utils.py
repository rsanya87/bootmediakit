"""ISO inspection helpers that do not depend on the GUI toolkit.

These are UX guards, not trust: the worker checks the mounted ISO again
before it writes anything (fail-closed). Nothing here mounts or copies the
ISO; 7z only lists it and prints one small text file to a pipe.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

# The worker accepts the same install images (scan_windows_iso); for a split
# WIM, install.swm is the first part and install2.swm, ... are plain files.
WINDOWS_INSTALL_IMAGES = frozenset(
    {"sources/install.wim", "sources/install.esd", "sources/install.swm"}
)
X64_UEFI_LOADER = "efi/boot/bootx64.efi"
IA32_UEFI_LOADER = "efi/boot/bootia32.efi"
BUILD_INFO_FILE = "sources/idwbinfo.txt"
SEVEN_ZIP_TIMEOUT = 15
# sources/idwbinfo.txt is a few hundred bytes on the measured ISOs.
BUILD_INFO_MAX_BYTES = 64 * 1024

UEFI_BLOCK_WINDOWS_7 = "windows7"
UEFI_BLOCK_32_BIT = "x86"
UEFI_BLOCK_NO_X64_LOADER = "no_x64_loader"


@dataclass(frozen=True)
class IsoMember:
    path: str
    is_folder: bool
    size: int | None


@dataclass(frozen=True)
class WindowsIsoInfo:
    """What the GUI knows about a Windows ISO before the password prompt."""

    has_install_image: bool
    has_x64_uefi_loader: bool
    build_branch: str | None = None
    build_arch: str | None = None

    @property
    def is_windows_7(self) -> bool:
        return (self.build_branch or "").strip().lower().startswith("win7")

    @property
    def is_32_bit(self) -> bool:
        return (self.build_arch or "").strip().lower() == "x86"

    @property
    def uefi_block(self) -> str | None:
        """Why the Windows UEFI mode must not be offered, or None.

        Windows 7 and 32-bit (x86) Windows are Legacy BIOS only (maintainer
        decision, Windows ISO detection, T1; the closed release records are in
        docs/history/). Without build information the rule
        is the worker's: an x64 UEFI loader (efi/boot/bootx64.efi) is needed.
        """
        if self.is_windows_7:
            return UEFI_BLOCK_WINDOWS_7
        if self.is_32_bit:
            return UEFI_BLOCK_32_BIT
        if not self.has_x64_uefi_loader:
            return UEFI_BLOCK_NO_X64_LOADER
        return None


def _seven_zip_env() -> dict[str, str]:
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    return env


def _normalise(member: str) -> str:
    return member.strip().replace("\\", "/").lower().lstrip("/")


# The last listings, keyed by the file's identity, so that the GUI's
# checks of one selected image (Windows installer, UEFI restriction, 32-bit
# UEFI hint) share one 7z run. A failed listing is not kept.
_LISTING_CACHE: dict[tuple[str, int, int, int], dict[str, IsoMember]] = {}
_LISTING_CACHE_SIZE = 8


def _listing_key(path: Path) -> tuple[str, int, int, int] | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return (str(path.resolve()), info.st_size, info.st_mtime_ns, info.st_ino)


def list_iso_members(path: Path) -> dict[str, IsoMember] | None:
    """Return the ISO members by lower-case path, or None if 7z fails."""
    key = _listing_key(path)
    if key is not None and key in _LISTING_CACHE:
        return _LISTING_CACHE[key]
    members = _list_iso_members_uncached(path)
    if key is not None and members is not None:
        if len(_LISTING_CACHE) >= _LISTING_CACHE_SIZE:
            _LISTING_CACHE.pop(next(iter(_LISTING_CACHE)))
        _LISTING_CACHE[key] = members
    return members


def _list_iso_members_uncached(path: Path) -> dict[str, IsoMember] | None:
    seven_zip = shutil.which("7z")
    if not seven_zip:
        return None
    try:
        result = subprocess.run(
            [seven_zip, "l", "-slt", "--", str(path)],
            capture_output=True,
            text=True,
            timeout=SEVEN_ZIP_TIMEOUT,
            env=_seven_zip_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    members: dict[str, IsoMember] = {}
    current: dict[str, str] | None = None

    def finish() -> None:
        if current is None or "path" not in current:
            return
        size_text = current.get("size", "")
        size = int(size_text) if size_text.isdigit() else None
        member = IsoMember(
            path=current["path"],
            is_folder=current.get("folder", "-") == "+",
            size=size,
        )
        members.setdefault(_normalise(member.path), member)

    for line in result.stdout.splitlines():
        key, sep, value = line.partition(" = ")
        if not sep:
            continue
        key = key.strip().lower()
        if key == "path":
            finish()
            current = {"path": value.strip()}
        elif current is not None and key in {"folder", "size"}:
            current[key] = value.strip()
    finish()
    return members


def _regular_file(members: dict[str, IsoMember], relative: str) -> IsoMember | None:
    member = members.get(relative)
    if member is None or member.is_folder:
        return None
    return member


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace").lstrip("﻿")


def read_build_info(path: Path, member: IsoMember) -> tuple[str | None, str | None]:
    """BuildBranch and BuildArch from sources/idwbinfo.txt; (None, None) on failure."""
    if member.size is None or member.size > BUILD_INFO_MAX_BYTES:
        return None, None
    seven_zip = shutil.which("7z")
    if not seven_zip:
        return None, None
    try:
        result = subprocess.run(
            [seven_zip, "e", "-so", "--", str(path), member.path],
            capture_output=True,
            timeout=SEVEN_ZIP_TIMEOUT,
            env=_seven_zip_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    data = result.stdout
    if result.returncode != 0 or not isinstance(data, bytes) or len(data) > BUILD_INFO_MAX_BYTES:
        return None, None
    branch = arch = None
    for line in _decode_text(data).splitlines():
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip().lower()
        if key == "buildbranch" and branch is None:
            branch = value.strip() or None
        elif key == "buildarch" and arch is None:
            arch = value.strip() or None
    return branch, arch


def inspect_windows_iso(path: Path, *, read_build: bool = True) -> WindowsIsoInfo | None:
    """Inspect a Windows installer ISO; None if it cannot be listed."""
    members = list_iso_members(path)
    if members is None:
        return None
    has_install_image = any(_regular_file(members, name) for name in WINDOWS_INSTALL_IMAGES)
    has_loader = _regular_file(members, X64_UEFI_LOADER) is not None
    branch = arch = None
    build_info = _regular_file(members, BUILD_INFO_FILE)
    if read_build and has_install_image and build_info is not None:
        branch, arch = read_build_info(path, build_info)
    return WindowsIsoInfo(has_install_image, has_loader, branch, arch)


WINDOWS_INSTALLER = "windows"
NOT_WINDOWS_INSTALLER = "not_windows"
INSTALLER_UNKNOWN = "unknown"


def windows_installer_state(path: Path) -> str:
    """Windows installer, certainly not one (listed, no install image), or
    unknown (7z cannot list it). Only the certain case may block the
    Windows mode in the GUI; the unknown one is left to the worker."""
    info = inspect_windows_iso(path, read_build=False)
    if info is None:
        return INSTALLER_UNKNOWN
    return WINDOWS_INSTALLER if info.has_install_image else NOT_WINDOWS_INSTALLER


def is_windows_install_iso(path: Path) -> bool:
    """Best-effort ISO directory listing; this is a UX guard, not trust."""
    info = inspect_windows_iso(path, read_build=False)
    return info is not None and info.has_install_image


def ia32_only_uefi_loader(path: Path) -> bool:
    """True when the image has a 32-bit UEFI loader and no x64 one.

    A hint for the RAW mode, not a check: the GUI shows a warning and the
    write stays allowed (the image may still boot in BIOS/CSM mode, and its
    content is not interpreted). False when 7z cannot list the image.
    """
    members = list_iso_members(path)
    if members is None:
        return False
    return (
        _regular_file(members, IA32_UEFI_LOADER) is not None
        and _regular_file(members, X64_UEFI_LOADER) is None
    )


def windows_uefi_block(path: Path) -> str | None:
    """Why the Windows UEFI mode is not offered for this ISO, or None.

    None also when the ISO cannot be inspected: the worker's pre-check
    stays the last line of defence.
    """
    info = inspect_windows_iso(path)
    if info is None or not info.has_install_image:
        return None
    return info.uefi_block
