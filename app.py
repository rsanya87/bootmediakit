#!/usr/bin/env python3
"""BootMediaKit - a native Linux bootable USB creator for Arch-based Linux.

The GUI deliberately runs unprivileged. Only the narrowly-scoped worker is
launched via pkexec when the user confirms a destructive operation.
"""

from __future__ import annotations

import html
import json
import os
import shutil
import signal
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Any

import PySide6
from PySide6.QtCore import (
    QCoreApplication,
    QElapsedTimer,
    QEvent,
    QProcess,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
    qVersion,
)
from PySide6.QtGui import QAction, QActionGroup, QFont, QFontDatabase, QFontMetrics, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QToolButton,
    QWidget,
)

import diagnostics
from iso_utils import (
    UEFI_BLOCK_32_BIT,
    UEFI_BLOCK_NO_X64_LOADER,
    UEFI_BLOCK_WINDOWS_7,
    NOT_WINDOWS_INSTALLER,
    INSTALLER_UNKNOWN,
    ia32_only_uefi_loader,
    is_windows_install_iso,
    windows_installer_state,
    windows_uefi_block,
)
from theme import (
    ThemeController,
    build_stylesheet,
    open_settings,
    status_accessible_name,
    status_icon_pixmap,
    theme_icon,
    tr,
)
from ui_helpers import (
    bios_grub_available,
    choose_layout_profile,
    clamp_minimum_size,
    fit_rect_into_area,
    density_for,
    format_elapsed_time,
    initial_window_size,
    usable_work_area,
)
from version import __version__

APP_VERSION = __version__
APP_NAME = "BootMediaKit"
PRIVILEGED_WRAPPER = Path("/usr/libexec/bootmediakit/bootmediakit-worker")
APP_ICON = Path(__file__).with_name("bootmediakit.svg")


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



# Minimum logical client size (T3, layout work). Measured offscreen with the
# two-column layout at 880 px width in every visible state (RAW, Windows
# without ISO, Windows UEFI, Windows Legacy, and both with the "Legacy nem
# elérhető" hint), with both test fonts (TESTED_FONT_FAMILIES in
# tests/test_layout.py): with the compact spacing tightened in T5, at most
# 524 px high with a 9 pt and a 10 pt font. The first value, 540, was
# measured in the start-up state only and was 8 px short after a mode change
# (548 px needed then). It fits
# the work area of a 1280x800 screen at 100 % and 125 % scaling (1280x800 and
# 1024x640 logical, minus a 44 px panel and a 40 px window frame: at most
# 556 px). Larger fonts can need more; the content then scrolls as a last
# resort. The minimum is never larger than the available area.
MIN_WINDOW_WIDTH = 880
MIN_WINDOW_HEIGHT = 550

# After a work-area change on Wayland the compositor may answer the window's
# new size with its old one: KWin sends xdg_toplevel.configure with the size
# from before the output change in the same batch, and Qt applies it after our
# resize (docs/LESSONS.md, docs/TESTING.md). For this long after fitting the
# window, a resize from outside that is larger than the work area is undone,
# at most COMPOSITOR_RESIZE_CORRECTIONS times per change. Measured on KDE
# Plasma: the old size arrived 1 ms after our resize; the limit leaves room
# for a slow or busy machine (a VM) and is restarted after each correction.
COMPOSITOR_RESIZE_GUARD_MS = 2000
COMPOSITOR_RESIZE_CORRECTIONS = 2

# Ctrl+C in the terminal reaches the GUI and pkexec (one process group). With
# Python's default handler the pending KeyboardInterrupt crashed PySide when
# the QProcess.finished slot ran (SIGSEGV, docs/LESSONS.md). The GUI's own
# handler only sets a flag; this timer lets Python run it while the Qt loop
# idles and does the work on the approved close path. A handler, not SIG_IGN:
# children get the default action back on exec, so pkexec still stops.
TERMINAL_INTERRUPT_POLL_MS = 200
EXIT_INTERRUPTED = 130

# Spinner of the "progress" status icon: one step every 90 ms, 30 degrees per
# step (one turn in about 1.1 s). Reduced motion is not detected: Qt offers no
# dedicated setting for it (docs/progress.md, spinner fix).
STATUS_SPIN_INTERVAL_MS = 90
STATUS_SPIN_STEP_DEGREES = 30


class ElidedLabel(QLabel):
    """One-line label that shortens long text with "…" instead of clipping."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self._auto_tooltip = False
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._full_text = text or ""
        self._elide()

    def text(self) -> str:
        return self._full_text

    def setToolTip(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._auto_tooltip = False
        super().setToolTip(text)

    def is_elided(self) -> bool:
        return super().text() != self._full_text

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._elide()

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        # A style sheet may change the font (for example to bold): measure again.
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._elide()

    def _elide(self) -> None:
        width = max(0, self.contentsRect().width())
        shown = self.fontMetrics().elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, width)
        QLabel.setText(self, shown)
        if shown != self._full_text and (self._auto_tooltip or not self.toolTip()):
            QLabel.setToolTip(self, self._full_text)
            self._auto_tooltip = True
        elif shown == self._full_text and self._auto_tooltip:
            QLabel.setToolTip(self, "")
            self._auto_tooltip = False


class WrappingLabel(QLabel):
    """A word-wrapping label whose height follows its real width.

    Qt's minimum size hint of a word-wrapping QLabel assumes a narrow width
    (several lines more than needed); the layout asks heightForWidth for
    the real height, so the minimum is one line.
    """

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setWordWrap(True)

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        return QSize(0, self.fontMetrics().lineSpacing())

    def sizeHint(self):  # noqa: N802 - Qt naming
        hint = super().sizeHint()
        width = self.contentsRect().width()
        if width > 0:
            hint.setHeight(self.heightForWidth(self.width()))
        return hint


class CheckBoxLabel(QLabel):
    """Wrapping text of a WrappingCheckBox; a click toggles the check box."""

    def __init__(self, check_box: QCheckBox) -> None:
        super().__init__()
        self.setObjectName("checkBoxLabel")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setBuddy(check_box)
        self.setProperty("checkFocus", False)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt naming
        check_box = self.buddy()
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
            and check_box is not None
            and check_box.isEnabled()
        ):
            check_box.setFocus(Qt.FocusReason.MouseFocusReason)
            check_box.click()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class WrappingCheckBox(QCheckBox):
    """Check box whose text wraps (QCheckBox text never does).

    The QCheckBox itself has no text; ``label`` shows it and must be put next
    to the box in the layout. ``text()``/``setText()`` keep the QCheckBox API,
    the accessible name is the full text, focus and the Space key stay on the
    check box, and the label follows its enabled state (T5, pseudo-locale work).
    """

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.label = CheckBoxLabel(self)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._text = text or ""
        self.label.setText(self._text)
        self.setAccessibleName(self._text)

    def text(self) -> str:
        return self._text

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.label.setEnabled(self.isEnabled())

    def focusInEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().focusInEvent(event)
        self._show_focus(True)

    def focusOutEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().focusOutEvent(event)
        self._show_focus(False)

    def _show_focus(self, focused: bool) -> None:
        # The focus frame of a check box is drawn around its text, which is
        # now in the label: mark the label instead.
        self.label.setProperty("checkFocus", focused)
        self.label.style().unpolish(self.label)
        self.label.style().polish(self.label)
        self.label.update()


class WrappingButton(QPushButton):
    """Checkable push button whose text wraps instead of being cut off.

    QPushButton never wraps, and a checked mode button is drawn bold, which
    its size hint does not account for; at narrow widths the end of the text
    was cut off. The QPushButton itself has no text; ``label`` shows it,
    bold when checked. ``text()``/``setText()`` keep the QPushButton API and
    the accessible name is the full text. Clicks go through the label to the
    button; focus, Space and the focus frame stay on the button.
    """

    CHECKED_WEIGHT = QFont.Weight(650)

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.label = QLabel(self)
        self.label.setObjectName("buttonLabel")
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.label.setProperty("checked", False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.addWidget(self.label)
        self.toggled.connect(self._show_checked)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._text = text or ""
        self.label.setText(self._text)
        self.setAccessibleName(self._text)
        self.updateGeometry()

    def text(self) -> str:
        return self._text

    def label_font(self) -> QFont:
        # From the button's own (inherited) font, so system font changes apply.
        font = self.font()
        font.setWeight(self.CHECKED_WEIGHT if self.isChecked() else QFont.Weight.Normal)
        return font

    def _show_checked(self, checked: bool) -> None:
        self.label.setFont(self.label_font())
        self.label.setProperty("checked", checked)
        self.label.style().unpolish(self.label)
        self.label.style().polish(self.label)
        self.updateGeometry()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.label.setEnabled(self.isEnabled())
        elif event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.label.setFont(self.label_font())

    def _margins(self) -> tuple[int, int]:
        margins = self.layout().contentsMargins()
        return margins.left() + margins.right(), margins.top() + margins.bottom()

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt naming
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt naming
        horizontal, vertical = self._margins()
        metrics = QFontMetrics(self.label_font())
        text_rect = metrics.boundingRect(
            0, 0, max(1, width - horizontal), 10_000, int(Qt.TextFlag.TextWordWrap), self._text
        )
        return max(self.minimumHeight(), text_rect.height() + vertical)

    def sizeHint(self):  # noqa: N802 - Qt naming
        horizontal, _vertical = self._margins()
        width = QFontMetrics(self.label_font()).horizontalAdvance(self._text) + horizontal
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self):  # noqa: N802 - Qt naming
        # The longest word must fit; the rest may wrap.
        horizontal, _vertical = self._margins()
        metrics = QFontMetrics(self.label_font())
        widest = max((metrics.horizontalAdvance(word) for word in self._text.split()), default=0)
        width = widest + horizontal
        return QSize(width, self.heightForWidth(width))


# pkexec(1), polkit 128: 126 = the user dismissed the authentication dialog;
# 127 = not authorized, no authorization obtained, or an error. Without a
# registered authentication agent pkexec tries its own textual agent, which
# fails without a terminal, so a missing agent also ends with 127. Only the
# exit code is used; pkexec's (possibly translated) text is only logged.
PKEXEC_DISMISSED = 126
PKEXEC_NOT_AUTHORIZED = 127


# Why the Windows UEFI mode is not offered (iso_utils.windows_uefi_block, T1).
UEFI_BLOCK_TEXTS = {
    UEFI_BLOCK_WINDOWS_7: "gui.boot_mode.legacy_only_windows7",
    UEFI_BLOCK_32_BIT: "gui.boot_mode.legacy_only_x86",
    UEFI_BLOCK_NO_X64_LOADER: "gui.boot_mode.legacy_only_no_x64_loader",
}


def gui_text(msg_id: str) -> str:
    """A user text of the GUI by its identifier (docs/MESSAGES.md, GUI texts)."""
    texts = {
        "gui.result.target_unknown": tr(
            "A háttérfolyamat záró jelzés nélkül állt le, ezért nem tudjuk, módosult-e a célmeghajtó. "
            "A célmeghajtó részleges állapotban maradhat; újrahasználat előtt készítsd el újra."
        ),
        "gui.device.choose": tr("Válassz céleszközt"),
        "gui.device.lost": tr(
            "A kiválasztott pendrive ({device}) eltűnt. Az írás le van tiltva; válassz céleszközt a listából. "
            "Ha ugyanezt a pendrive-ot csatlakoztatod újra, a program visszaválasztja, ha egyértelműen felismeri."
        ),
        "gui.device.lost_no_id": tr(
            "A kiválasztott pendrive ({device}) eltűnt. Az írás le van tiltva; válassz céleszközt a listából. "
            "A program ezt a pendrive-ot nem ismeri fel biztosan, ezért nem választja vissza."
        ),
        "gui.device.lost_status": tr("A kiválasztott pendrive eltűnt; válassz céleszközt."),
        "gui.device.reselected": tr("A korábbi pendrive ismét ki van választva."),
        "gui.device.changed_title": tr("A céleszköz megváltozott"),
        "gui.device.changed_during_confirmation": tr(
            "A kiválasztott meghajtó a megerősítés közben eltűnt vagy megváltozott; az írás nem indult el. "
            "Ellenőrizd a kiválasztást, és indítsd újra."
        ),
        "gui.result.target_gone": tr(
            "A kiválasztott pendrive a művelet indulása előtt eltűnt (valószínűleg kihúzták). "
            "A célmeghajtóhoz nem nyúltunk; csatlakoztasd újra, és válaszd ki a listából."
        ),
        "gui.diagnostics.button": tr("Diagnosztika…"),
        "gui.diagnostics.button_tooltip": tr(
            "A hibabejelentéshez szükséges adatok a programról, a rendszerről és az utolsó műveletről; "
            "személyes adat nélkül, a program semmit nem küld el."
        ),
        "gui.diagnostics.title": tr("Diagnosztikai adatok"),
        "gui.diagnostics.intro": tr(
            "A program, a rendszer, a lemezkezelő programok és az utolsó művelet adatai. "
            "Nem tartalmazza a lemezkép útvonalát és nevét, az eszköz- és partícióneveket, "
            "a modellt, a sorozatszámot, a kötetcímkéket, a csatolási pontokat, a felhasználó- és a gépnevet. "
            "A program semmit nem küld el és nem ment fájlba: a szöveget te másolod ki."
        ),
        "gui.diagnostics.collecting": tr("Adatok gyűjtése…"),
        "gui.diagnostics.ready": tr("Kész. Nézd át, mielőtt továbbadod."),
        "gui.diagnostics.copy": tr("Másolás a vágólapra"),
        "gui.diagnostics.copied": tr("A szöveg a vágólapra került."),
        "gui.diagnostics.close": tr("Bezárás"),
        "gui.button.erase_and_write": tr("Törlés és írás"),
        "gui.button.erase_this_drive": tr("Igen, ezt a meghajtót törlöm"),
        "gui.button.cancel": tr("Mégse"),
        "gui.button.stop": tr("Megszakítás"),
        "gui.button.stop_and_close": tr("Megszakítás és bezárás"),
        "gui.button.continue": tr("Folytatás"),
        "gui.cancel.pending_authentication": tr("Megszakítás kérve; a hitelesítés után érvényesül."),
        "gui.cancel.before_authentication": tr(
            "A megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt "
            "(ez nem szigorúan garantált). A hitelesítő ablak Mégse gombjával a művelet nem indul el, "
            "és a lemezhez nem nyúlunk."
        ),
        "gui.close.before_start": tr(
            "A jelszókérés még folyamatban van, a pendrive írása még nem kezdődött el. "
            "A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. "
            "Ha itt szakítod meg, a megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; "
            "ezt nem garantáljuk szigorúan, a célmeghajtó részleges állapotban maradhat.\n\n"
            "Megszakítod és bezárod?"
        ),
        "gui.cancel.confirm_before_start": tr(
            "A jelszókérés még folyamatban van, a pendrive írása még nem kezdődött el. "
            "A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. "
            "Ha itt szakítod meg, a megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; "
            "ezt nem garantáljuk szigorúan, a célmeghajtó részleges állapotban maradhat.\n\n"
            "Biztosan megszakítod?"
        ),
        "gui.interrupt.untouched": tr(
            "BootMediaKit: megszakítva (Ctrl+C). A háttérfolyamat nem indult el, a célmeghajtóhoz nem nyúltunk."
        ),
        "gui.interrupt.not_modified": tr(
            "BootMediaKit: megszakítva (Ctrl+C). A worker jelezte, hogy a célmeghajtót nem módosította."
        ),
        "gui.interrupt.complete": tr("BootMediaKit: megszakítva (Ctrl+C). A művelet előtte sikeresen befejeződött."),
        "gui.interrupt.partial": tr("BootMediaKit: megszakítva (Ctrl+C). A célmeghajtó részleges állapotban maradhat."),
        "gui.boot_mode.legacy_only_windows7": tr(
            "Windows 7: csak Legacy BIOS mód, az UEFI nem támogatott."
        ),
        "gui.boot_mode.legacy_only_x86": tr(
            "32 bites Windows: csak Legacy BIOS mód, a 32 bites UEFI nem támogatott."
        ),
        "gui.boot_mode.legacy_only_no_x64_loader": tr(
            "Nincs x64 UEFI-indítófájl (efi/boot/bootx64.efi): csak Legacy BIOS mód."
        ),
        "gui.boot_mode.uefi_unavailable_title": tr("Az UEFI mód nem használható"),
        "gui.grub.missing_legacy_only": tr(
            "A Legacy BIOS módhoz szükséges GRUB (i386-pc) nem található a gépen.\n\n"
            "Ehhez az ISO-hoz csak a Legacy BIOS mód használható. Telepítsd a grub csomagot "
            "(sudo pacman -S grub), majd indítsd újra a programot."
        ),
        "gui.mode.raw_ia32_only": tr(
            "Csak 32 bites UEFI-betöltő: 64 bites UEFI-s gépen valószínűleg nem indul; "
            "BIOS/CSM módban indulhat."
        ),
        "gui.mode.windows_not_installer": tr(
            "Ez a lemezkép nem Windows-telepítő ISO (nincs rajta sources/install.wim, .esd vagy .swm), "
            "ezért Windows módban nem írható ki; ehhez a „Lemezkép közvetlen kiírása” mód való."
        ),
        "gui.mode.windows_not_installer_title": tr("Nem Windows-telepítő ISO"),
        "gui.mode.windows_unverified": tr("Az ISO tartalma előre nem ellenőrizhető; a program írás előtt ellenőrzi."),
        "gui.mode.windows_legacy_only": tr(
            "MBR, aktív NTFS partíció, GRUB a /grub könyvtárban; UEFI-s gépen CSM-mel indul."
        ),
        "gui.confirm.windows_uefi_not_on_legacy": tr(
            "Legacy BIOS (CSM) módban induló gépen ez a pendrive nem indul, mert nincs rajta BIOS-os boot-kód: "
            "a mért gépen (Lenovo G565) néhány másodperc után, üzenet nélkül a következő indítóeszköz indult; "
            "más firmware másképp viselkedhet. Legacy BIOS-os géphez a Legacy BIOS (MBR) mód való."
        ),
        "gui.confirm.windows_bios_legacy_only": tr(
            "Írási mód: Windows telepítő, indítási mód: Legacy BIOS (MBR).\n"
            "MBR-t hoz létre egy aktív NTFS partícióval, és a GRUB láncbetöltőt a pendrive "
            "/grub könyvtárába telepíti. A Windows ISO eredeti fájljai másolódnak.\n\n"
            "FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül. Ehhez az ISO-hoz az "
            "UEFI (GPT) mód nem használható; UEFI-s gépen a CSM (Legacy) indítást kell bekapcsolni."
        ),
    }
    return texts[msg_id]



def describe_privilege_failure(exit_code: int) -> tuple[str, str, str]:
    """(status line, dialog title, dialog text) for a worker that never started.

    BootMediaKit brings no authentication agent of its own, starts none and
    never falls back to sudo (docs/INVARIANTS.md B1).
    """
    if exit_code == PKEXEC_DISMISSED:
        return (
            tr("A jogosultságkérés megszakítva; a célmeghajtóhoz nem nyúltunk."),
            tr("A hitelesítés megszakítva"),
            tr(
                "A jelszókérő ablakot bezártad vagy megszakítottad, ezért a művelet nem indult el. "
                "A célmeghajtóhoz nem nyúltunk.\n\n"
                "Ha folytatnád, indítsd újra a műveletet, és add meg a rendszergazdai jelszót."
            ),
        )
    if exit_code == PKEXEC_NOT_AUTHORIZED:
        return (
            tr("Nem sikerült rendszergazdai jogosultságot kapni; a célmeghajtóhoz nem nyúltunk."),
            tr("A hitelesítés nem sikerült"),
            tr(
                "A rendszer nem adott jogosultságot a lemezíráshoz (pkexec kilépési kód: 127), "
                "ezért a művelet nem indult el. A célmeghajtóhoz nem nyúltunk.\n\n"
                "Lehetséges okok:\n"
                "• Ebben a munkamenetben nem fut polkit hitelesítési ügynök, ezért nem jelent meg "
                "jelszókérő ablak. A legtöbb asztali környezet indít ilyet; minimális ablakkezelő "
                "vagy távoli munkamenet esetén külön kell elindítani.\n"
                "• A jelszó hibás volt, vagy a felhasználód nem jogosult rendszergazdai műveletre.\n"
                "• A polkit szolgáltatás nem fut.\n\n"
                "Mit tegyél: indítsd el a munkamenetedhez tartozó polkit hitelesítési ügynököt, vagy "
                "jelentkezz be egy olyan grafikus munkamenetbe, amely elindítja; ellenőrizd, hogy a "
                "felhasználód rendszergazdai jogosultságú; majd próbáld újra. "
                "A BootMediaKit nem indít saját ügynököt, és nem használ sudo-t."
            ),
        )
    return (
        tr("A jogosultságkérés vagy a worker indítása nem sikerült."),
        tr("A művelet nem indult el"),
        tr(
            "A rendszergazdai jogosultságkérés megszakadt/megtagadásra került, "
            "vagy a biztonságos worker nem indult el. A célmeghajtóhoz nem nyúltunk."
        ),
    )


class LogView(QPlainTextEdit):
    """Process log: asks only for its minimum height and takes the spare
    space; long logs scroll inside the box, never the window."""

    def sizeHint(self):  # noqa: N802 - Qt naming
        hint = super().sizeHint()
        hint.setHeight(self.minimumHeight())
        return hint


class DiagnosticsCollector(QThread):
    """Builds the diagnostic report off the GUI thread (T3); standard library
    work only, the result comes back through a queued signal."""

    report_ready = Signal(str)

    def __init__(self, data: diagnostics.ReportInput, parent=None) -> None:
        super().__init__(parent)
        self.data = data

    def run(self) -> None:  # noqa: D401 - Qt naming
        try:
            text = diagnostics.build_report(self.data)
        except Exception as exc:  # never let the thread die silently
            text = diagnostics.failure_report(exc)
        self.report_ready.emit(text)


class DiagnosticsDialog(QDialog):
    """Read-only view of the report; the user copies it (T3)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(gui_text("gui.diagnostics.title"))
        self.setModal(True)
        layout = QVBoxLayout(self)
        intro = QLabel(gui_text("gui.diagnostics.intro"))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        layout.addWidget(intro)
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.text_view.setAccessibleName(tr("Diagnosztikai jelentés"))
        layout.addWidget(self.text_view, 1)
        self.status = QLabel(gui_text("gui.diagnostics.collecting"))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.copy_button = QPushButton(gui_text("gui.diagnostics.copy"))
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self.copy_to_clipboard)
        self.close_button = QPushButton(gui_text("gui.diagnostics.close"))
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)
        self.resize(640, 480)

    def show_report(self, text: str) -> None:
        self.text_view.setPlainText(text)
        self.copy_button.setEnabled(True)
        self.status.setText(gui_text("gui.diagnostics.ready"))

    def copy_to_clipboard(self) -> None:
        QGuiApplication.clipboard().setText(self.text_view.toPlainText())
        self.status.setText(gui_text("gui.diagnostics.copied"))


class MainWindow(QMainWindow):
    def __init__(self, theme_controller: ThemeController | None = None) -> None:
        super().__init__()
        if theme_controller is None:
            theme_controller = ThemeController(QApplication.instance(), open_settings())
            # Owned by this window, so it cannot outlive it and call into a
            # deleted window when the system palette changes.
            theme_controller.setParent(self)
            theme_controller.apply()
        self.theme = theme_controller
        self._status_state = "idle"
        # The "progress" icon turns while an operation runs (spinner); the
        # timer runs only in that state and is stopped by every other one.
        self._status_phase = 0
        self.status_spin_timer = QTimer(self)
        self.status_spin_timer.setInterval(STATUS_SPIN_INTERVAL_MS)
        self.status_spin_timer.timeout.connect(self.advance_status_spinner)
        self.setWindowTitle(f"{APP_NAME} – bootolható USB készítő")
        self._layout_profile = ""
        self._single_column_height = 0
        self._last_viewport: tuple[int, int] | None = None
        if APP_ICON.is_file():
            self.setWindowIcon(QIcon(str(APP_ICON)))
        self.process: QProcess | None = None
        self.output_buffer = ""
        self._worker_started = False
        self._target_modified = False
        self._operation_cancelled = False
        self._final_event_received = False
        self._close_after_operation = False
        self.current_device: dict[str, Any] | None = None
        self._selected_mode = "raw"
        # Resolved path of the last image recognised as a Windows installer
        # ISO; the boot mode selector is only active for that image.
        self._windows_iso_path: str | None = None
        # Why the UEFI mode is not offered for that ISO (iso_utils, T1), and
        # whether Legacy was selected for that reason rather than by the user.
        self._uefi_block: str | None = None
        self._ia32_only_image = False
        # Windows installer state of the selected ISO (iso_utils): only the
        # certain "not a Windows installer" blocks the Windows mode.
        self._installer_state = ""
        self._installer_state_path: str | None = None
        self._legacy_forced = False
        self._bios_grub_available = bios_grub_available()

        # Start timing on the first worker progress event, not while pkexec
        # is waiting for the user's authentication.
        self._operation_elapsed = QElapsedTimer()
        self._operation_timer_started = False
        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(1000)
        self.elapsed_timer.timeout.connect(self.update_elapsed_display)

        # Device discovery runs asynchronously so a slow USB controller cannot
        # block painting, input handling, or cancellation controls.
        self.lsblk_process = QProcess(self)
        self.lsblk_process.finished.connect(self._lsblk_finished)
        self.lsblk_process.errorOccurred.connect(self._lsblk_process_error)
        self._lsblk_request_active = False
        self._lsblk_preserve_selection = False
        self._lsblk_quiet = False
        self._lsblk_current_selection: dict[str, Any] | None = None
        # Last error logged by a silent (automatic) refresh; used to avoid
        # repeating the same log line every refresh interval.
        self._lsblk_last_quiet_error: str | None = None
        self.lsblk_timeout_timer = QTimer(self)
        self.lsblk_timeout_timer.setSingleShot(True)
        self.lsblk_timeout_timer.setInterval(5000)
        self.lsblk_timeout_timer.timeout.connect(self._lsblk_timed_out)

        root = QWidget()
        root_layout = QVBoxLayout(root)
        self._root_layout = root_layout
        outer_margin = 12
        root_layout.setContentsMargins(
            outer_margin, outer_margin, outer_margin, outer_margin
        )
        root_layout.setSpacing(7)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title = QLabel("BootMediaKit")
        title.setObjectName("appTitle")
        meta_row = QHBoxLayout()
        version = QLabel(APP_VERSION)
        version.setObjectName("version")
        subtitle = QLabel("Bootolható USB-meghajtók készítése Linux alatt")
        subtitle.setObjectName("subtitle")
        meta_row.addWidget(version, 0, Qt.AlignmentFlag.AlignVCenter)
        meta_row.addWidget(subtitle, 0, Qt.AlignmentFlag.AlignVCenter)
        meta_row.addStretch(1)
        title_block.addWidget(title)
        title_block.addLayout(meta_row)
        header.addLayout(title_block)
        header.addStretch(1)
        # Quick light/dark switch: the icon shows the current appearance, a
        # click switches to the other one (manual override), the menu restores
        # the system-following mode.
        self.theme_button = QToolButton()
        self.theme_button.setObjectName("themeButton")
        self.theme_button.setAutoRaise(False)
        self.theme_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.theme_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.theme_button.clicked.connect(self.theme.toggle)
        theme_menu = QMenu(self.theme_button)
        self.theme_actions: dict[str, QAction] = {}
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        for mode, label in (
            ("system", tr("Rendszer / Automatikus")),
            ("light", tr("Világos")),
            ("dark", tr("Sötét")),
        ):
            action = QAction(label, theme_menu)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, value=mode: self.theme.set_mode(value))
            theme_group.addAction(action)
            theme_menu.addAction(action)
            self.theme_actions[mode] = action
        self.theme_button.setMenu(theme_menu)
        header.addWidget(self.theme_button, 0, Qt.AlignmentFlag.AlignTop)
        root_layout.addLayout(header)

        warning = QFrame()
        warning.setObjectName("warningPanel")
        warning_layout = QHBoxLayout(warning)
        warning_layout.setContentsMargins(
            10,
            7,
            10,
            7,
        )
        warning_icon = QLabel("⚠")
        warning_icon.setObjectName("warningIcon")
        warning_text = QLabel(
            "A kiválasztott USB-meghajtó teljes tartalma törlődik. "
            "A művelet előtt ellenőrizd a meghajtó típusát és kapacitását."
        )
        warning_text.setWordWrap(True)
        warning_layout.addWidget(warning_icon)
        warning_layout.addWidget(warning_text, 1)
        self._warning_layout = warning_layout
        root_layout.addWidget(warning)

        # Image selection
        image_card = QFrame()
        image_card.setObjectName("panel")
        image_layout = QVBoxLayout(image_card)
        image_layout.setContentsMargins(
            11,
            7,
            11,
            7,
        )
        image_layout.setSpacing(5)
        image_label = QLabel("1. Lemezkép kiválasztása")
        image_label.setObjectName("sectionTitle")
        image_layout.addWidget(image_label)
        image_row = QHBoxLayout()
        self.iso_edit = QLineEdit()
        self.iso_edit.setPlaceholderText("Válassz ISO / IMG / BIN fájlt…")
        self.iso_edit.setClearButtonEnabled(True)
        self.iso_edit.setAccessibleName(tr("Forrás lemezkép"))
        self.iso_edit.setMinimumHeight(32)
        self.iso_edit.setMinimumWidth(0)
        self.iso_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.browse_button = QPushButton("Tallózás…")
        self.browse_button.clicked.connect(self.choose_image)
        self._inspected_image: str | None = None
        self.iso_edit.textChanged.connect(lambda _text: self.update_boot_mode_controls())
        self.iso_edit.editingFinished.connect(self.inspect_typed_image)
        image_row.addWidget(self.iso_edit, 1)
        image_row.addWidget(self.browse_button)
        image_layout.addLayout(image_row)
        self.file_info = ElidedLabel("Támogatott formátumok: ISO, IMG, BIN, RAW")
        self.file_info.setObjectName("muted")
        self.file_info.setWordWrap(False)
        self.file_info.setMinimumWidth(0)
        self.file_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        image_layout.addWidget(self.file_info)
        self.image_warning = WrappingLabel()
        self.image_warning.setObjectName("muted")
        self.image_warning.setProperty("state", "warning")
        self.image_warning.setMinimumWidth(0)
        self.image_warning.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.image_warning.setVisible(False)
        image_layout.addWidget(self.image_warning)
        # In the two-column layout this card shares its row with the drive
        # card and gets its height; the spare height collects under the
        # contents instead of spreading them apart. (A top alignment of the
        # layout would ignore the word-wrapping hint's height for width.)
        image_layout.addStretch(1)
        self.image_card = image_card

        # Device selection
        device_card = QFrame()
        device_card.setObjectName("panel")
        device_layout = QVBoxLayout(device_card)
        device_layout.setContentsMargins(
            11,
            7,
            11,
            7,
        )
        device_layout.setSpacing(5)
        device_header = QHBoxLayout()
        device_title = QLabel("2. Célmeghajtó")
        device_title.setObjectName("sectionTitle")
        self.refresh_button = QPushButton("↻ Frissítés")
        # The manual refresh keeps the selection too (it used to pass the
        # clicked() argument as preserve_selection=False).
        self.refresh_button.clicked.connect(lambda: self.refresh_devices(preserve_selection=True))
        device_header.addWidget(device_title)
        device_header.addStretch(1)
        device_header.addWidget(self.refresh_button)
        device_layout.addLayout(device_header)
        self.device_combo = QComboBox()
        self.device_combo.setMinimumHeight(33)
        self.device_combo.setMinimumWidth(0)
        self.device_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.device_combo.setMinimumContentsLength(12)
        self.device_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.device_combo.setPlaceholderText(gui_text("gui.device.choose"))
        self.device_combo.currentIndexChanged.connect(self.device_changed)
        # activated: only a choice made by the user (not a programmatic one).
        self.device_combo.activated.connect(self.device_chosen_by_user)
        self.device_combo.setAccessibleName(tr("Célmeghajtó"))
        device_layout.addWidget(self.device_combo)
        self.device_detail = ElidedLabel("Csatlakoztass egy USB-meghajtót, majd frissítsd a listát.")
        self.device_detail.setObjectName("muted")
        self.device_detail.setWordWrap(False)
        self.device_detail.setMinimumWidth(0)
        self.device_detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        device_layout.addWidget(self.device_detail)
        # The lost-drive notice wraps instead of eliding; it replaces the
        # detail line while shown (the log gives up the height it needs).
        self.device_notice = WrappingLabel()
        self.device_notice.setObjectName("muted")
        self.device_notice.setProperty("state", "warning")
        self.device_notice.setMinimumWidth(0)
        self.device_notice.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.device_notice.setVisible(False)
        device_layout.addWidget(self.device_notice)

        partition_info_row = QHBoxLayout()
        partition_info_row.setSpacing(5)
        self.partition_info_label = QLabel("Partíció információk:")
        self.partition_info_label.setObjectName("muted")
        self.partition_info_label.setMinimumWidth(0)
        self.partition_info_button = QToolButton()
        self.partition_info_button.setObjectName("infoButton")
        self.partition_info_button.setText("i")
        self.partition_info_button.setAutoRaise(True)
        self.partition_info_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.partition_info_button.setFixedSize(20, 20)
        self.partition_info_button.setToolTip("A teljes partíciólista megjelenítése.")
        self.partition_info_button.setToolTipDuration(15000)
        self.partition_info_button.setAccessibleName("Partíció információk")
        partition_info_row.addWidget(self.partition_info_label)
        partition_info_row.addWidget(self.partition_info_button)
        partition_info_row.addStretch(1)
        device_layout.addLayout(partition_info_row)
        self.device_card = device_card

        # Mode selection
        mode_card = QFrame()
        mode_card.setObjectName("panel")
        mode_layout = QVBoxLayout(mode_card)
        mode_layout.setContentsMargins(
            11,
            7,
            11,
            7,
        )
        mode_layout.setSpacing(5)
        mode_title = QLabel("3. Írási mód")
        mode_title.setObjectName("sectionTitle")
        mode_layout.addWidget(mode_title)

        self.raw_button = WrappingButton("Lemezkép közvetlen kiírása")
        self.raw_button.setCheckable(True)
        self.raw_button.setChecked(True)
        self.raw_button.setObjectName("modeButton")
        self.windows_button = WrappingButton("Windows telepítő (NTFS)")
        self.windows_button.setCheckable(True)
        self.windows_button.setObjectName("modeButton")
        self.raw_button.clicked.connect(lambda: self.select_mode("raw"))
        self.windows_button.clicked.connect(lambda: self.select_mode("windows"))
        for button in (self.raw_button, self.windows_button):
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
            button.setMinimumHeight(34)
        mode_buttons = QHBoxLayout()
        mode_buttons.setSpacing(8)
        mode_buttons.addWidget(self.raw_button, 1)
        mode_buttons.addWidget(self.windows_button, 1)
        mode_layout.addLayout(mode_buttons)
        boot_mode_row = QHBoxLayout()
        boot_mode_row.setSpacing(8)
        self.boot_mode_label = QLabel("Indítási mód:")
        self.boot_mode_combo = QComboBox()
        self.boot_mode_combo.addItem("UEFI (GPT)", "uefi")
        self.boot_mode_combo.addItem("Legacy BIOS (MBR)", "bios")
        self.boot_mode_combo.setMinimumHeight(30)
        self.boot_mode_combo.currentIndexChanged.connect(self.boot_mode_changed)
        self.boot_mode_label.setBuddy(self.boot_mode_combo)
        # Shape-coded warning icon next to the hint, so the missing GRUB is
        # not told by colour alone (the status icon convention).
        self.boot_mode_hint_icon = QLabel()
        self.boot_mode_hint_icon.setObjectName("bootModeHintIcon")
        self.boot_mode_hint_icon.setFixedSize(16, 16)
        self.boot_mode_hint_icon.hide()
        # A wrapping line under the selector, in place of the general Legacy
        # note: next to the selector the command was always elided (about
        # 115 px; regression check, 2026-11-28), and an extra line did not
        # fit the minimum size. Without GRUB the Legacy note says nothing
        # usable, so the hint replaces it; hidden while empty.
        self.grub_hint = QLabel()
        self.grub_hint.setObjectName("bootModeHint")
        self.grub_hint.setWordWrap(True)
        self.grub_hint.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.grub_hint.setMinimumWidth(0)
        self.grub_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.grub_hint.hide()
        boot_mode_row.addWidget(self.boot_mode_label)
        boot_mode_row.addWidget(self.boot_mode_combo)
        boot_mode_row.addStretch(1)
        mode_layout.addLayout(boot_mode_row)
        hint_row = QHBoxLayout()
        hint_row.setSpacing(6)
        hint_row.addWidget(self.boot_mode_hint_icon, 0, Qt.AlignmentFlag.AlignTop)
        hint_row.addWidget(self.grub_hint, 1)
        mode_layout.addLayout(hint_row)
        self.boot_mode_note = QLabel(
            "A Legacy BIOS mód régebbi gépekhez készült. Az újabb Windows telepítők "
            "a hardverkövetelményeik miatt régi gépen megtagadhatják a telepítést."
        )
        self.boot_mode_note.setObjectName("muted")
        self.boot_mode_note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.boot_mode_note.setWordWrap(True)
        self.boot_mode_note.setMinimumWidth(0)
        self.boot_mode_note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        mode_layout.addWidget(self.boot_mode_note)
        self.apply_grub_availability()
        self.mode_description = QLabel(
            "ISOHybrid Linux- és egyéb lemezképekhez. A teljes lemezkép közvetlenül "
            "az USB-re kerül; minden meglévő adat felülíródik."
        )
        self.mode_description.setObjectName("muted")
        self.mode_description.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.mode_description.setWordWrap(True)
        self.mode_description.setMinimumWidth(0)
        self.mode_description.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        mode_layout.addWidget(self.mode_description)
        self.verify_checkbox = WrappingCheckBox("Kiírás utáni teljes visszaolvasás és ellenőrzés")
        self.verify_checkbox.setChecked(True)
        verify_row = QHBoxLayout()
        verify_row.setSpacing(8)
        verify_row.addWidget(self.verify_checkbox, 0, Qt.AlignmentFlag.AlignTop)
        verify_row.addWidget(self.verify_checkbox.label, 1)
        mode_layout.addLayout(verify_row)
        # In the two-column layout this card shares its row with the
        # progress card and gets its height; the contents stay at the top
        # instead of spreading the buttons and texts apart.
        mode_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.mode_card = mode_card
        self.update_boot_mode_controls()

        # Progress / log
        progress_card = QFrame()
        progress_card.setObjectName("panel")
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(
            11,
            7,
            11,
            7,
        )
        progress_layout.setSpacing(5)
        progress_header = QHBoxLayout()
        progress_title = QLabel("Művelet állapota")
        progress_title.setObjectName("sectionTitle")
        self.elapsed_label = QLabel("Eltelt idő: 00:00")
        self.elapsed_label.setObjectName("elapsed")
        self.elapsed_label.setToolTip("A pendrive-készítés tényleges futási ideje")
        self.elapsed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.elapsed_label.setMinimumWidth(120)
        self.elapsed_label.setFixedHeight(30)
        self.elapsed_label.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        progress_header.addWidget(progress_title)
        progress_header.addStretch(1)
        progress_header.addWidget(self.elapsed_label)
        progress_layout.addLayout(progress_header)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_icon = QLabel()
        self.status_icon.setObjectName("statusIcon")
        self.status_icon.setFixedSize(16, 16)
        self.status_label = QLabel("Készen áll.")
        self.status_label.setObjectName("status")
        self.status_label.setProperty("state", "idle")
        status_row.addWidget(self.status_icon, 0, Qt.AlignmentFlag.AlignVCenter)
        status_row.addWidget(self.status_label, 1)
        progress_layout.addLayout(status_row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setAccessibleName(tr("Folyamatjelző"))
        progress_layout.addWidget(self.progress)
        # Log header (T3): the diagnostics button sits next to the log.
        log_header = QHBoxLayout()
        log_header.setSpacing(6)
        self.log_title = QLabel(tr("Folyamatnapló"))
        self.log_title.setObjectName("muted")
        self.log_title.setMinimumWidth(0)
        self.diagnostics_button = QPushButton(gui_text("gui.diagnostics.button"))
        self.diagnostics_button.setToolTip(gui_text("gui.diagnostics.button_tooltip"))
        self.diagnostics_button.setAccessibleDescription(gui_text("gui.diagnostics.button_tooltip"))
        self.diagnostics_button.clicked.connect(self.open_diagnostics)
        log_header.addWidget(self.log_title, 1)
        log_header.addWidget(self.diagnostics_button)
        progress_layout.addLayout(log_header)
        self.log = LogView()
        self.log.setReadOnly(True)
        self.log.setAccessibleName(tr("Folyamatnapló"))
        self.log.setMaximumBlockCount(500)
        self.log.setMinimumHeight(56)
        self.log.setMinimumWidth(0)
        # The log takes the spare height; it scrolls inside, the window does not.
        self.log.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.log.setPlaceholderText("A műveletek és az ellenőrzés részletei itt jelennek meg.")
        progress_layout.addWidget(self.log)
        self.progress_card = progress_card
        self._card_layouts = (image_layout, device_layout, mode_layout, progress_layout)
        # The four cards sit in a grid: one column on tall screens, two
        # columns (settings left, progress and log right) on short ones.
        self.cards_widget = QWidget()
        self.cards_grid = QGridLayout(self.cards_widget)
        self.cards_grid.setContentsMargins(0, 0, 0, 0)
        # Two-column layout while the lost-drive notice is shown: the drive
        # card and the progress/log card share one right column spanning both
        # rows, so the taller drive card (the wrapped notice) takes height from
        # the log, not from the left column. Otherwise the classic 2x2 grid.
        self.right_column = QWidget(self.cards_widget)
        self.right_column.setVisible(False)
        self.right_column_layout = QVBoxLayout(self.right_column)
        self.right_column_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(self.cards_widget, 1)

        footer = QHBoxLayout()
        self.about_label = ElidedLabel("Linux • helyi, nyílt forráskódú projekt")
        self.about_label.setObjectName("muted")
        self.about_label.setMinimumWidth(0)
        self.about_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.cancel_button = QPushButton("Megszakítás")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_operation)
        self.start_button = QPushButton("USB elkészítése")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setMinimumWidth(150)
        self.start_button.setMinimumHeight(38)
        self.cancel_button.setMinimumHeight(38)
        self.start_button.clicked.connect(self.start_operation)
        footer.addWidget(self.about_label, 1)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.start_button)
        root_layout.addLayout(footer)

        # Keep content inside the viewport; long ISO metadata wraps in its card.
        root.setMinimumWidth(0)
        root.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setWidget(root)
        self.setCentralWidget(scroll_area)
        self.scroll_area = scroll_area
        self.theme.changed.connect(self.apply_style)
        self.apply_style()
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.setInterval(0)
        self._layout_timer.timeout.connect(self.update_layout_profile)
        self._measure_timer = QTimer(self)
        self._measure_timer.setSingleShot(True)
        self._measure_timer.setInterval(0)
        self._measure_timer.timeout.connect(self.measure_layout_profiles)
        self.measure_layout_profiles()
        self._own_resize = False
        self._interrupt_requested = False
        self._interrupt_handled = False
        self._last_target_state = ""
        # Diagnostics (T3): the last lsblk answer, the last operation, and the
        # identifying values seen at its start; the report never shows them,
        # they only feed its filter (diagnostics.py).
        self._lsblk_devices: list[dict[str, Any]] = []
        self._diag_operation = diagnostics.OperationInfo()
        self._diag_events: deque[tuple[str, int | None]] = deque(maxlen=diagnostics.MAX_EVENTS)
        self._diag_snapshot: dict[str, list[str]] = {"image": [], "devices": [], "ids": [], "mounts": []}
        self._diagnostics_dialog: DiagnosticsDialog | None = None
        # Target selection (the item after T3): what was lost, which notice
        # is shown, and how many writable drives the last list had (an
        # automatic choice is made only when the first one appears).
        self._lost_device: dict[str, Any] | None = None
        self._device_notice = ""
        self._safe_device_count = 0
        self._device_status_shown = False
        self._operation_target_path = ""
        self._busy = False
        self._notice_layout_shown = False
        # No drive is selected until the first device list arrives.
        self.update_start_enabled()
        self._diagnostics_collector: DiagnosticsCollector | None = None
        self._interrupted_operation = False
        self._size_guard_corrections = 0
        self._size_guard_timer = QTimer(self)
        self._size_guard_timer.setSingleShot(True)
        self._size_guard_timer.timeout.connect(self.stop_size_guard)
        self.setup_initial_geometry()
        self._watched_screen = None
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(5000)
        self.refresh_timer.timeout.connect(self.refresh_devices_silently)
        self.refresh_timer.start()
        self.refresh_devices()

    # -- responsive layout (T3, layout work) ---------------------------------
    def available_area(self) -> tuple[int, int, int, int]:
        """Logical work area (x, y, width, height) of the window's screen.

        The one place the work area is computed: the minimum size, the first
        size and the fitting after a screen or scale change all use it. On
        Wayland the panels are unknown to Qt, so a reserve is kept free
        (ui_helpers.usable_work_area); after the compositor's answer the
        layout works from the real window size (resizeEvent)."""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return 0, 0, 1366, 768
        return usable_work_area(
            screen.geometry().getRect(),
            screen.availableGeometry().getRect(),
            wayland=self.on_wayland(),
        )

    @staticmethod
    def on_wayland() -> bool:
        return QApplication.platformName().lower().startswith("wayland")

    def frame_extra(self) -> tuple[int, int]:
        frame = self.frameGeometry()
        client = self.geometry()
        return max(0, frame.width() - client.width()), max(0, frame.height() - client.height())

    def minimum_client_size(self) -> tuple[int, int]:
        _x, _y, width, height = self.available_area()
        frame_width, frame_height = self.frame_extra()
        return clamp_minimum_size(
            (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT),
            (width - frame_width, height - frame_height),
        )

    def setup_initial_geometry(self) -> None:
        x, y, width, height = self.available_area()
        self.setMinimumSize(*self.minimum_client_size())
        initial_width, initial_height = initial_window_size(
            width, height, self._single_column_height, (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        )
        self.resize_by_program(max(initial_width, self.minimumWidth()), max(initial_height, self.minimumHeight()))
        self.move(
            x + max(0, (width - self.width()) // 2),
            y + max(0, (height - self.height()) // 2),
        )

    def fit_window_to_screen(self) -> None:
        """Fit the outer window frame inside the active screen's work area."""
        x, y, width, height = self.available_area()
        frame_width, frame_height = self.frame_extra()
        self.setMinimumSize(*self.minimum_client_size())
        initial_width, initial_height = initial_window_size(
            width, height, self._single_column_height, (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        )
        self.resize_by_program(
            max(self.minimumWidth(), initial_width - frame_width),
            max(self.minimumHeight(), initial_height - frame_height),
        )
        frame = self.frameGeometry()
        self.move(
            x + max(0, (width - frame.width()) // 2),
            y + max(0, (height - frame.height()) // 2),
        )

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        handle = self.windowHandle()
        if handle is not None and self._watched_screen is None:
            # The window can move to another screen, and a screen's work area
            # can change (undocking, a new resolution or scale) after start-up.
            handle.screenChanged.connect(self.on_screen_changed)
            self.on_screen_changed(self.screen())

    def on_screen_changed(self, screen) -> None:
        if self._watched_screen is not None:
            try:
                self._watched_screen.availableGeometryChanged.disconnect(self.adapt_to_screen)
            except (RuntimeError, TypeError):
                pass  # the old screen is already gone
        self._watched_screen = screen
        if screen is not None:
            screen.availableGeometryChanged.connect(self.adapt_to_screen)
        self.adapt_to_screen()

    def adapt_to_screen(self, *_args) -> None:
        """Keep the minimum and the window inside the current work area."""
        self.setMinimumSize(*self.minimum_client_size())
        frame = self.frameGeometry()
        current = (frame.x(), frame.y(), frame.width(), frame.height())
        x, y, width, height = fit_rect_into_area(current, self.available_area())
        if (width, height) != current[2:]:
            frame_width, frame_height = self.frame_extra()
            self.resize_by_program(width - frame_width, height - frame_height)
        if (x, y) != current[:2]:
            self.move(x, y)
        self.request_relayout()
        if self.on_wayland():
            self.start_size_guard()

    def resize_by_program(self, width: int, height: int) -> None:
        """Resize from our own code; the size guard only judges other resizes."""
        self._own_resize = True
        try:
            self.resize(width, height)
        finally:
            self._own_resize = False

    def start_size_guard(self) -> None:
        """Watch for the compositor's answer to the fitted size (Wayland only)."""
        self._size_guard_corrections = COMPOSITOR_RESIZE_CORRECTIONS
        self._size_guard_timer.start(COMPOSITOR_RESIZE_GUARD_MS)

    def stop_size_guard(self) -> None:
        self._size_guard_timer.stop()
        self._size_guard_corrections = 0

    def size_guard_active(self) -> bool:
        return self._size_guard_timer.isActive()

    def exceeds_work_area(self) -> bool:
        frame = self.frameGeometry()
        _x, _y, width, height = self.available_area()
        return frame.width() > width or frame.height() > height

    def check_outside_resize(self) -> None:
        """A resize not made by our code arrived while the guard watches.

        Larger than the work area: the compositor restored an old size, undo
        it (limited, so a compositor that insists cannot cause a loop). Fits:
        the compositor's answer has arrived, stop watching.
        """
        if not self.size_guard_active():
            return
        states = Qt.WindowState.WindowMaximized | Qt.WindowState.WindowFullScreen
        if self.windowState() & states or not self.exceeds_work_area():
            self.stop_size_guard()
            return
        if self._size_guard_corrections <= 0:
            self.stop_size_guard()
            return
        # Later, not inside the resize event the compositor's size came with.
        QTimer.singleShot(0, self.correct_outside_resize)

    def correct_outside_resize(self) -> None:
        if not self.size_guard_active() or self._size_guard_corrections <= 0:
            return
        states = Qt.WindowState.WindowMaximized | Qt.WindowState.WindowFullScreen
        if self.windowState() & states or not self.exceeds_work_area():
            return
        self._size_guard_corrections -= 1
        self._size_guard_timer.start(COMPOSITOR_RESIZE_GUARD_MS)
        frame = self.frameGeometry()
        current = (frame.x(), frame.y(), frame.width(), frame.height())
        x, y, width, height = fit_rect_into_area(current, self.available_area())
        frame_width, frame_height = self.frame_extra()
        self.resize_by_program(width - frame_width, height - frame_height)
        if (x, y) != current[:2]:
            self.move(x, y)
        self.request_relayout()

    def apply_layout_profile(self, profile: str, *, force: bool = False) -> None:
        """Arrange the cards and set the density for one layout profile."""
        if profile == self._layout_profile and not force:
            return
        self._layout_profile = profile
        metrics = density_for(profile)
        margin = metrics["outer_margin"]
        self._root_layout.setContentsMargins(margin, margin, margin, margin)
        self._root_layout.setSpacing(metrics["spacing"])
        self.cards_grid.setHorizontalSpacing(metrics["spacing"] + 3)
        self.cards_grid.setVerticalSpacing(metrics["spacing"])
        horizontal, vertical = metrics["card_margin"]
        for layout in self._card_layouts:
            layout.setContentsMargins(horizontal, vertical, horizontal, vertical)
            layout.setSpacing(metrics["card_spacing"])
        horizontal, vertical = metrics["warning_margin"]
        self._warning_layout.setContentsMargins(horizontal, vertical, horizontal, vertical)
        self.iso_edit.setMinimumHeight(metrics["line_edit"])
        self.device_combo.setMinimumHeight(metrics["combo"])
        self.raw_button.setMinimumHeight(metrics["mode_button"])
        self.windows_button.setMinimumHeight(metrics["mode_button"])
        self.boot_mode_combo.setMinimumHeight(metrics["boot_combo"])
        self.start_button.setMinimumHeight(metrics["action_button"])
        self.cancel_button.setMinimumHeight(metrics["action_button"])
        self.log.setMinimumHeight(metrics["log_min"])

        for card in (self.image_card, self.device_card, self.mode_card, self.progress_card):
            self.cards_grid.removeWidget(card)
            self.right_column_layout.removeWidget(card)
        self.cards_grid.removeWidget(self.right_column)
        self.right_column_layout.setSpacing(metrics["spacing"])
        for row in range(5):
            self.cards_grid.setRowStretch(row, 0)
        for column in range(2):
            self.cards_grid.setColumnStretch(column, 0)
        self._wide_with_notice = profile == "wide" and not self.device_notice.isHidden()
        if self._wide_with_notice:
            # Lost-drive notice: 1 | (2 above progress), the log gives the height.
            self.cards_grid.addWidget(self.image_card, 0, 0)
            self.cards_grid.addWidget(self.mode_card, 1, 0)
            self.right_column_layout.addWidget(self.device_card, 0)
            self.right_column_layout.addWidget(self.progress_card, 1)
            self.cards_grid.addWidget(self.right_column, 0, 1, 2, 1)
            self.right_column.setVisible(True)
            self.cards_grid.setRowStretch(1, 1)
            self.cards_grid.setColumnStretch(0, 1)
            self.cards_grid.setColumnStretch(1, 1)
        elif profile == "wide":
            # Two by two, read left to right: 1 | 2, then 3 | progress.
            self.right_column.setVisible(False)
            self.cards_grid.addWidget(self.image_card, 0, 0)
            self.cards_grid.addWidget(self.device_card, 0, 1)
            self.cards_grid.addWidget(self.mode_card, 1, 0)
            self.cards_grid.addWidget(self.progress_card, 1, 1)
            self.cards_grid.setRowStretch(1, 1)
            self.cards_grid.setColumnStretch(0, 1)
            self.cards_grid.setColumnStretch(1, 1)
        else:
            self.right_column.setVisible(False)
            self.cards_grid.addWidget(self.image_card, 0, 0)
            self.cards_grid.addWidget(self.device_card, 1, 0)
            self.cards_grid.addWidget(self.mode_card, 2, 0)
            self.cards_grid.addWidget(self.progress_card, 3, 0)
            self.cards_grid.setRowStretch(3, 1)
            self.cards_grid.setColumnStretch(0, 1)
        # The cards were created without a parent; a re-parented widget stays
        # hidden until shown, and hidden widgets do not count in the layout.
        for card in (self.image_card, self.device_card, self.mode_card, self.progress_card):
            card.setVisible(True)
        self.centralWidget().widget().layout().activate()

    def content_requirement(self, width: int) -> tuple[int, int]:
        """Minimum width and the height the content needs at ``width``."""
        root = self.scroll_area.widget()
        layout = root.layout()
        layout.invalidate()
        layout.activate()
        hint = root.minimumSizeHint()
        height = hint.height()
        if layout.hasHeightForWidth():
            height = max(height, layout.totalHeightForWidth(max(width, hint.width())))
        return hint.width(), height

    def measure_layout_profiles(self) -> None:
        """Measure the single-column height with the current fonts.

        It is taken at the classic 740 px window width and decides the first
        window size; the layout itself is chosen from live measurements.
        """
        self.setUpdatesEnabled(False)
        try:
            self._layout_profile = ""
            self.apply_layout_profile("normal")
            reference = 740 - 2 * density_for("normal")["outer_margin"]
            self._single_column_height = self.content_requirement(reference)[1]
        finally:
            self.setUpdatesEnabled(True)
        self._last_viewport = None
        self.update_layout_profile()

    def update_layout_profile(self) -> None:
        """Choose the first layout that fits the viewport without scrolling."""
        if not self._single_column_height:
            return
        # A text change (e.g. a mode description) posts a layout request; let
        # it run first, or the measurement below still sees the old texts.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        viewport = self.scroll_area.maximumViewportSize()
        key = (viewport.width(), viewport.height())
        if key == self._last_viewport:
            return
        self._last_viewport = key
        requirements: dict[str, tuple[int, int]] = {}
        self.setUpdatesEnabled(False)
        try:
            for profile in ("normal", "wide"):
                self.apply_layout_profile(profile)
                requirements[profile] = self.content_requirement(viewport.width())
                if requirements[profile][0] <= key[0] and requirements[profile][1] <= key[1]:
                    break
            self.apply_layout_profile(choose_layout_profile(key, requirements))
        finally:
            self.setUpdatesEnabled(True)

    def layout_profile(self) -> str:
        return self._layout_profile

    def request_relayout(self) -> None:
        """Choose the layout again although the window size did not change.

        A mode change shows texts of a different length (the Windows Legacy
        and RAW descriptions are longer), so the content may no longer fit
        the current profile while another one would.
        """
        self._last_viewport = None
        if hasattr(self, "_layout_timer"):
            self._layout_timer.start()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        if hasattr(self, "_size_guard_timer") and not self._own_resize:
            self.check_outside_resize()
        if hasattr(self, "_layout_timer"):
            self._layout_timer.start()

    def apply_style(self) -> None:
        """Style sheet from palette-derived tokens (theme.py); no fixed colours here.

        Always complete (docs/INVARIANTS.md C4): the style sheet is set and
        every widget is polished again even when the text is unchanged,
        because the palette or the style under it may have changed (a
        switch between manual dark and a dark automatic mode mixed the
        colours when this step was skipped)."""
        tokens = self.theme.tokens()
        stylesheet = build_stylesheet(tokens)
        self.setStyleSheet(stylesheet)
        for widget in (self, *self.findChildren(QWidget)):
            style = widget.style()
            style.unpolish(widget)
            style.polish(widget)
            widget.update()
        # Polishing applies the style sheet's minimum sizes again (e.g. the
        # mode buttons' min-height); the layout profile's sizes are set after
        # it, as on a fresh start, so a switch matches a fresh start (C4).
        if self._layout_profile:
            self.apply_layout_profile(self._layout_profile, force=True)
        self.update_theme_button(tokens)
        self.set_status_state(self._status_state)
        self.update_boot_mode_hint_icon()

    def update_theme_button(self, tokens=None) -> None:
        tokens = tokens or self.theme.tokens()
        scheme = self.theme.scheme
        ratio = self.devicePixelRatioF() if hasattr(self, "devicePixelRatioF") else 1.0
        self.theme_button.setIcon(theme_icon(scheme, tokens["text"], 20, ratio))
        appearance = tr("Sötét") if scheme == "dark" else tr("Világos")
        source = {
            "system": tr("a rendszer beállítása szerint"),
            "manual": tr("kézi beállítás"),
            "fallback": tr("a rendszer témája nem állapítható meg, ezért sötét"),
        }[self.theme.source]
        target = tr("világos") if scheme == "dark" else tr("sötét")
        tooltip = tr(
            "Megjelenés: {appearance} ({source}).\n"
            "Kattintás: váltás {target} megjelenésre.\n"
            "A gomb menüjében a „Rendszer / Automatikus” visszaállítja a rendszer szerinti módot."
        ).format(appearance=appearance, source=source, target=target)
        self.theme_button.setToolTip(tooltip)
        self.theme_button.setAccessibleName(tr("Megjelenés váltása"))
        self.theme_button.setAccessibleDescription(tooltip)
        for mode, action in self.theme_actions.items():
            action.setChecked(mode == self.theme.mode)

    def set_status_state(self, state: str) -> None:
        """Status icon and colour; the shape and the text tell the state too.

        Only the "progress" state animates its icon; entering any other state
        stops the timer and resets the arc. A theme change calls this again,
        so a running spinner continues in the new colours.
        """
        self._status_state = state
        if state == "progress":
            if not self.status_spin_timer.isActive():
                self.status_spin_timer.start()
        else:
            self.status_spin_timer.stop()
            self._status_phase = 0
        self.draw_status_icon()
        self.status_icon.setAccessibleName(status_accessible_name(state))
        self.status_icon.setToolTip(status_accessible_name(state))
        if self.status_label.property("state") != state:
            self.status_label.setProperty("state", state)
            self.status_label.style().unpolish(self.status_label)
            self.status_label.style().polish(self.status_label)

    def changeEvent(self, event) -> None:
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.ApplicationFontChange) and self._single_column_height:
            # A different system font size changes every layout's minimum.
            # The timer belongs to the window, so it dies with it.
            self._measure_timer.start()
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            # A system theme switch while running. The controller applies
            # again only when the application palette itself changed, so the
            # palette events caused by apply_style() do not loop.
            self.theme.palette_changed()
        super().changeEvent(event)

    def choose_image(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Lemezkép kiválasztása",
            str(Path.home()),
            "Lemezképek (*.iso *.img *.bin *.raw);;Minden fájl (*)",
        )
        if filename:
            self.iso_edit.setText(filename)
            self.inspect_image(filename)

    def inspect_typed_image(self) -> None:
        """Recognise a path typed into the field once, like a browsed file."""
        text = self.iso_edit.text().strip()
        if not text:
            return
        try:
            resolved = str(Path(text).expanduser().resolve())
        except (OSError, RuntimeError):
            return
        if resolved != self._inspected_image and Path(resolved).is_file():
            self.inspect_image(resolved)

    def inspect_image(self, filename: str) -> None:
        try:
            selected = Path(filename).expanduser()
            self._inspected_image = str(selected.resolve())
            size = selected.stat().st_size
            is_windows = (
                selected.suffix.lower() == ".iso"
                and is_windows_install_iso(selected)
            )
            self._windows_iso_path = str(selected.resolve()) if is_windows else None
            # Decided before the password prompt: Windows 7 and 32-bit Windows
            # are Legacy BIOS only (T1). The worker's pre-check stays.
            self._uefi_block = windows_uefi_block(selected) if is_windows else None
            if selected.suffix.lower() != ".iso":
                state = ""
            elif is_windows:
                state = "windows"
            else:
                state = windows_installer_state(selected)
            self._installer_state = state
            self._installer_state_path = str(selected.resolve())
            # RAW hint only: a 32-bit-only UEFI image (no x64 loader).
            self._ia32_only_image = not is_windows and ia32_only_uefi_loader(selected)
            if self.raw_button.isChecked():
                self.update_raw_description()
            self.update_boot_mode_controls()
            description = f"{selected.name} • {human_size(size)}"
            if is_windows:
                description += " • Windows telepítő ISO felismerve"
            short_description = (
                f"{human_size(size)} • "
                + ("Windows telepítő ISO" if is_windows else "Lemezkép")
            )
            self.file_info.setText(short_description)
            self.file_info.setToolTip(description)
        except OSError:
            self._windows_iso_path = None
            self._uefi_block = None
            self._ia32_only_image = False
            self._installer_state = ""
            self._installer_state_path = None
            if self.raw_button.isChecked():
                self.update_raw_description()
            self.update_boot_mode_controls()
            self.file_info.setText("A fájl nem olvasható.")
            self.file_info.setToolTip("A kiválasztott fájl nem olvasható.")

    def refresh_devices_silently(self) -> None:
        # Don't replace the list while a privileged operation is running.
        if self.process is None:
            self.refresh_devices(preserve_selection=True, quiet=True)

    def refresh_devices(self, preserve_selection: bool = False, quiet: bool = False) -> None:
        if self.process is not None or self._lsblk_request_active:
            return
        if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
            return

        self._lsblk_request_active = True
        self._lsblk_preserve_selection = preserve_selection
        self._lsblk_quiet = quiet
        self._lsblk_current_selection = (
            self.device_combo.currentData() if preserve_selection else None
        )
        self.refresh_button.setEnabled(False)
        self.lsblk_process.start(
            "lsblk",
            [
                "--json", "--bytes", "--paths", "--tree",
                "--output", LSBLK_OUTPUT_COLUMNS,
            ],
        )
        self.lsblk_timeout_timer.start()

    def _finish_lsblk_error(self, message: str) -> None:
        if not self._lsblk_request_active:
            return
        self._lsblk_request_active = False
        self.lsblk_timeout_timer.stop()
        if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
            self.lsblk_process.kill()
        if self.process is None:
            self.refresh_button.setEnabled(True)
        if self._lsblk_quiet:
            # Log an unchanged error only once until a refresh succeeds.
            if message != self._lsblk_last_quiet_error:
                self._lsblk_last_quiet_error = message
                self.append_log(message)
        else:
            QMessageBox.warning(self, "Meghajtók listázása", message)

    def _lsblk_process_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_lsblk_error("Az lsblk parancs nem indítható el.")
        elif error == QProcess.ProcessError.Crashed:
            self._finish_lsblk_error("Az lsblk parancs váratlanul leállt.")

    def _lsblk_timed_out(self) -> None:
        self._finish_lsblk_error(
            "Az lsblk lekérdezés 5 másodperc után időtúllépéssel leállt. "
            "Ellenőrizd a csatlakoztatott USB-eszközt vagy az USB-vezérlőt."
        )

    def _lsblk_finished(
        self,
        exit_code: int,
        exit_status: QProcess.ExitStatus,
    ) -> None:
        if not self._lsblk_request_active:
            return
        self.lsblk_timeout_timer.stop()

        stdout = bytes(self.lsblk_process.readAllStandardOutput()).decode(
            "utf-8", errors="replace"
        )
        stderr = bytes(self.lsblk_process.readAllStandardError()).decode(
            "utf-8", errors="replace"
        ).strip()
        if exit_status != QProcess.ExitStatus.NormalExit or exit_code != 0:
            self._finish_lsblk_error(
                stderr or f"Az lsblk sikertelenül állt le (kilépési kód: {exit_code})."
            )
            return
        try:
            devices = json.loads(stdout).get("blockdevices", [])
            if not isinstance(devices, list):
                raise ValueError("Az lsblk válasza nem tartalmazott eszközlistát.")
        except (json.JSONDecodeError, AttributeError, ValueError) as exc:
            self._finish_lsblk_error(f"Nem sikerült feldolgozni az lsblk válaszát: {exc}")
            return

        self._lsblk_request_active = False
        self._lsblk_devices = devices
        # State change: after a successful refresh the same error may be logged again.
        self._lsblk_last_quiet_error = None
        if self.process is None:
            self.refresh_button.setEnabled(True)
        self._populate_devices(
            devices,
            self._lsblk_current_selection,
            self._lsblk_quiet,
        )

    def _populate_devices(
        self,
        devices: list[dict[str, Any]],
        current: dict[str, Any] | None,
        quiet: bool,
    ) -> None:
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        for disk in devices:
            if disk.get("type") != "disk":
                continue
            transport = (disk.get("tran") or "").lower()
            removable_value = disk.get("rm")
            removable = removable_value is True or str(removable_value).lower() in {"1", "true", "yes"}
            if transport != "usb" and not removable:
                continue
            ro_value = disk.get("ro")
            readonly = ro_value is True or str(ro_value).lower() in {"1", "true", "yes"}
            if readonly:
                continue
            path = disk.get("path")
            if not path:
                continue
            raw_model = str(disk.get("model") or "")
            model_display = raw_model.strip() or str(disk.get("name") or "USB-meghajtó").strip()
            if not model_display:
                model_display = "USB-meghajtó"
            size = int(disk.get("size") or 0)
            identity = disk_identity(disk)
            partitions = flatten_partitions(disk)
            mounts = mounted_paths(disk)
            unsafe_reason = unsafe_layout_reason(disk)
            tag = "USB" if transport == "usb" else "eltávolítható"
            serial = identity.get("serial") or identity.get("wwn") or identity.get("diskseq") or "nincs sorozatszám"
            label = f"{model_display}   •   {human_size(size)}   •   {path}   [{tag}]"
            if unsafe_reason:
                label += "   [VÉDETT]"
            data = {
                **identity,
                "path": path,
                "size": size,
                "model_display": model_display,
                "mounts": mounts,
                "partitions": partitions,
                "unsafe_reason": unsafe_reason,
                "serial_display": serial,
            }
            self.device_combo.addItem(label, data)
            if unsafe_reason:
                item = self.device_combo.model().item(self.device_combo.count() - 1)
                if item is not None:
                    item.setEnabled(False)
                    item.setToolTip(unsafe_reason)
        items = [self.device_combo.itemData(index) for index in range(self.device_combo.count())]
        selectable = [index for index, item in enumerate(items) if item and not item.get("unsafe_reason")]
        index, notice = self.choose_device_index(items, selectable, current)
        self._safe_device_count = len(selectable)
        # Qt selects the first item added to an empty combo; set it explicitly.
        self.device_combo.setCurrentIndex(index)
        self.device_combo.blockSignals(False)
        self.device_changed(self.device_combo.currentIndex())
        if notice is not None:
            if notice and notice != self._device_notice:
                # Once per change, so the log tells what happened and when.
                if notice == "reselected":
                    self.append_log(gui_text("gui.device.reselected"))
                elif self._lost_device is not None:
                    self.append_log(gui_text(LOST_NOTICE_IDS[notice]).format(device=self._lost_device["label"] or "?"))
            self._device_notice = notice
        self.show_device_notice()
        if not quiet and self.device_combo.count() == 0:
            self.device_detail.setText("Nem található USB / eltávolítható lemez. Csatlakoztass egyet, majd frissítsd a listát.")

    def choose_device_index(
        self,
        items: list[dict[str, Any] | None],
        selectable: list[int],
        current: dict[str, Any] | None,
    ) -> tuple[int, str | None]:
        """Which item to select after a refresh, and the notice to show.

        Never another drive than the selected one: the same drive in the same
        plug-in session stays selected; one that was plugged in again is
        reselected only by its stable key and only if exactly one present
        drive has it. An automatic first choice is made only when the list
        had no writable drive and now has exactly one, and only while no
        selected drive is missing. The notice None keeps the current one.
        """
        if current:
            for index in selectable:
                if same_device_still_present(current, items[index]):
                    return index, None
            key = stable_device_key(current)
            matches = [index for index in selectable if key and stable_device_key(items[index]) == key]
            if len(matches) == 1:
                return matches[0], "reselected"
            self._lost_device = {
                "key": key,
                "label": f"{current.get('model_display') or current.get('model') or ''}, "
                         f"{human_size(int(current.get('size') or 0))}".strip(", "),
            }
            return -1, "lost" if key else "lost_no_id"
        if self._lost_device is not None:
            key = self._lost_device["key"]
            matches = [index for index in selectable if key and stable_device_key(items[index]) == key]
            if len(matches) == 1:
                self._lost_device = None
                return matches[0], "reselected"
            return -1, None
        if self._safe_device_count == 0 and len(selectable) == 1:
            return selectable[0], ""
        return -1, None

    def show_device_notice(self) -> None:
        """The lost/reselected notice in the detail line and the status line."""
        notice = self._device_notice
        lost = notice in ("lost", "lost_no_id") and self._lost_device is not None
        if lost:
            self.device_notice.setText(
                gui_text(LOST_NOTICE_IDS[notice]).format(device=self._lost_device["label"] or "?")
            )
        else:
            self.device_notice.clear()
        self.device_notice.setVisible(lost)
        self.device_detail.setVisible(not lost)
        # No drive is selected while the notice is shown: the partition row
        # has nothing to show and gives its height to the notice.
        self.partition_info_label.setVisible(not lost)
        self.partition_info_button.setVisible(not lost)
        if lost != self._notice_layout_shown:
            # The notice changes the height the content needs: choose the
            # layout again (one column may no longer fit), and in the wide
            # layout switch between the 2x2 grid and the right column.
            self._notice_layout_shown = lost
            if self._layout_profile == "wide":
                self.apply_layout_profile("wide", force=True)
            self._last_viewport = None
            self.update_layout_profile()
        if self.process is not None:
            return
        if lost:
            self.status_label.setText(gui_text("gui.device.lost_status"))
            self.set_status_state("warning")
            self._device_status_shown = True
        elif notice == "reselected" and self.current_device:
            self.status_label.setText(gui_text("gui.device.reselected"))
            self.set_status_state("idle")
            self._device_status_shown = True
        elif self._device_status_shown:
            self.status_label.setText("Készen áll.")
            self.set_status_state("idle")
            self._device_status_shown = False

    def device_chosen_by_user(self, _index: int) -> None:
        """A manual choice ends the lost/reselected notice."""
        self._lost_device = None
        self._device_notice = ""
        self.show_device_notice()

    def update_start_enabled(self) -> None:
        """Writing needs a selected drive and, in Windows mode, an ISO that is
        not certainly something else; while busy the button stays off."""
        if not hasattr(self, "start_button") or not hasattr(self, "_busy"):
            return  # still being built; the constructor calls this at its end
        self.start_button.setEnabled(
            not self._busy and self.current_device is not None and not self.windows_mode_blocked()
        )

    def device_changed(self, index: int) -> None:
        self.current_device = self.device_combo.itemData(index) if index >= 0 else None
        self.update_start_enabled()
        if not self.current_device:
            self.device_detail.setText("Nincs kiválasztott USB-meghajtó.")
            self.device_detail.setToolTip("")
            self.partition_info_label.setText("Partíció információk:")
            self.partition_info_button.setEnabled(False)
            self.partition_info_button.setToolTip("Nincs elérhető partícióinformáció.")
            return

        model = self.current_device.get("model_display") or self.current_device.get("model") or "Ismeretlen eszköz"
        serial = self.current_device.get("serial_display") or "ismeretlen"
        capacity = human_size(self.current_device["size"])
        summary = f"Kapacitás: {capacity} • Azonosító: {serial} • Eszköz: {model}"
        self.device_detail.setText(summary)
        self.device_detail.setToolTip(
            f"{summary}\nEszközútvonal: {self.current_device.get('path') or 'ismeretlen'}"
        )

        partitions = self.current_device.get("partitions") or []
        if not partitions:
            tooltip = "<b>Partíció információk</b><br>Nincs felismert partíció."
        else:
            rows: list[str] = []
            for number, part in enumerate(partitions, start=1):
                path = html.escape(str(part.get("path") or "ismeretlen"))
                fs = html.escape(str(part.get("fstype") or part.get("type") or "ismeretlen").upper())
                label = html.escape(str(part.get("label") or "nincs címke"))
                size = html.escape(human_size(int(part.get("size") or 0)))
                mounts = part.get("mountpoints") or []
                if isinstance(mounts, str):
                    mounts = [mounts]
                mount_text = ", ".join(str(item) for item in mounts if item) or "nincs csatolva"
                mount_text = html.escape(mount_text)
                rows.append(
                    f"<b>{number}. {path}</b><br>"
                    f"Fájlrendszer: {fs}<br>"
                    f"Címke: {label}<br>"
                    f"Méret: {size}<br>"
                    f"Csatolás: {mount_text}"
                )
            tooltip = "<b>Partíció információk</b><br><br>" + "<br><br>".join(rows)

        self.partition_info_button.setEnabled(True)
        self.partition_info_button.setToolTip(tooltip)
        self.partition_info_button.setToolTipDuration(15000)

    
    def select_mode(self, mode: str) -> None:
        raw = mode == "raw"
        self.raw_button.setChecked(raw)
        self.windows_button.setChecked(not raw)
        self.verify_checkbox.setEnabled(True)
        if mode != self._selected_mode:
            # Raw image mode keeps full read-back verification enabled by
            # default. Windows mode defaults to faster writing; SHA-256
            # read-back remains available as an explicit opt-in.
            self.verify_checkbox.setChecked(raw)
            self._selected_mode = mode
        if raw:
            self.verify_checkbox.setText("Kiírás utáni teljes visszaolvasás és ellenőrzés")
            self.update_raw_description()
        else:
            self.verify_checkbox.setText("USB-re másolt fájlok teljes SHA-256 visszaellenőrzése")
            self.update_image_warning()
        self.update_boot_mode_controls()
        self.request_relayout()

    def apply_grub_availability(self) -> None:
        """Enable or disable the Legacy BIOS item from the GRUB i386-pc check."""
        item = self.boot_mode_combo.model().item(1)
        item.setEnabled(self._bios_grub_available)
        if self._bios_grub_available:
            item.setToolTip("")
        else:
            if self.boot_mode_combo.currentData() == "bios" and not self.active_uefi_block():
                self.boot_mode_combo.setCurrentIndex(0)
            item.setToolTip(
                "A Legacy BIOS módhoz a GRUB (i386-pc) szükséges. "
                "Telepítsd: sudo pacman -S grub, majd indítsd újra a programot."
            )
        self.apply_boot_mode_hint()

    def update_boot_mode_hint_icon(self) -> None:
        """Warning icon (shape and colour) only while the hint shows a problem."""
        shown = bool(self.grub_hint.text())
        if shown:
            ratio = self.devicePixelRatioF() if hasattr(self, "devicePixelRatioF") else 1.0
            self.boot_mode_hint_icon.setPixmap(status_icon_pixmap("warning", self.theme.tokens(), 16, ratio))
            self.boot_mode_hint_icon.setAccessibleName(status_accessible_name("warning"))
        self.boot_mode_hint_icon.setVisible(shown)
        self.grub_hint.setVisible(shown)
        self.boot_mode_note.setVisible(not shown)

    def installer_state(self) -> str:
        """The installer state of the image in the field now, or ""."""
        if not self._installer_state_path:
            return ""
        try:
            current = str(Path(self.iso_edit.text().strip()).expanduser().resolve())
        except (OSError, RuntimeError):
            return ""
        return self._installer_state if current == self._installer_state_path else ""

    def windows_mode_blocked(self) -> bool:
        """Windows mode with an ISO that is certainly not a Windows installer."""
        return self._selected_mode == "windows" and self.installer_state() == NOT_WINDOWS_INSTALLER

    def active_uefi_block(self) -> str | None:
        """The UEFI restriction of the selected Windows ISO in Windows mode, or None."""
        if self._selected_mode != "windows" or not self.windows_iso_selected():
            return None
        return self._uefi_block

    def apply_boot_mode_hint(self) -> None:
        """Hint and tooltips of the selector: missing GRUB and/or the UEFI restriction.

        The reason of the restriction is shown in full in the mode description
        (it wraps); the one-line hint next to the selector is elided.
        """
        block = self.active_uefi_block()
        texts, tips = [], []
        if block:
            tips.append(gui_text(UEFI_BLOCK_TEXTS[block]))
        if not self._bios_grub_available:
            texts.append("Legacy nem elérhető: sudo pacman -S grub")
            tips.append(
                "A Legacy BIOS módhoz a GRUB (i386-pc) szükséges. "
                "Telepítsd: sudo pacman -S grub, majd indítsd újra a programot."
            )
        self.grub_hint.setText(" ".join(texts))
        self.grub_hint.setToolTip("\n\n".join(tips))
        self.update_boot_mode_hint_icon()
        uefi_item = self.boot_mode_combo.model().item(0)
        uefi_item.setToolTip(tips[0] if block else "")
        if tips:
            self.boot_mode_combo.setToolTip("\n\n".join(tips))
        else:
            self.boot_mode_combo.setToolTip(
                "UEFI (GPT): újabb gépekhez. Legacy BIOS (MBR): UEFI nélküli vagy CSM módú gépekhez."
            )
        self.request_relayout()

    def windows_iso_selected(self) -> bool:
        if not self._windows_iso_path:
            return False
        try:
            current = str(Path(self.iso_edit.text().strip()).expanduser().resolve())
        except (OSError, RuntimeError):
            return False
        return current == self._windows_iso_path

    def update_boot_mode_controls(self) -> None:
        """The boot mode selector is active only for a recognised Windows ISO.

        For Windows 7 and 32-bit Windows ISOs the UEFI item is disabled and
        Legacy BIOS is selected (T1); another ISO re-evaluates it.
        """
        active = self._selected_mode == "windows" and self.windows_iso_selected()
        block = self.active_uefi_block()
        self.boot_mode_combo.model().item(0).setEnabled(block is None)
        if block:
            if self.boot_mode_combo.currentIndex() != 1:
                self.boot_mode_combo.setCurrentIndex(1)
                self._legacy_forced = True
        else:
            if self._legacy_forced and self.boot_mode_combo.currentIndex() != 0:
                # Legacy was chosen for the previous ISO, not by the user.
                self.boot_mode_combo.setCurrentIndex(0)
            self._legacy_forced = False
            if not active and self.boot_mode_combo.currentIndex() != 0:
                # Without a Windows ISO the Windows mode always means UEFI.
                self.boot_mode_combo.setCurrentIndex(0)
        # With UEFI not offered and no GRUB nothing can be chosen: the whole
        # selector looks disabled, Legacy stays the (unusable) mode.
        selectable = active and (block is None or self._bios_grub_available)
        self.boot_mode_combo.setEnabled(selectable)
        self.boot_mode_label.setEnabled(selectable)
        self.apply_boot_mode_hint()
        if self._selected_mode == "windows":
            self.update_windows_description()
        else:
            self.set_description_warning(False)
        self.update_start_enabled()
        self.request_relayout()

    def boot_mode_changed(self, _index: int) -> None:
        if self._selected_mode == "windows":
            self.update_windows_description()
            self.request_relayout()

    def update_raw_description(self) -> None:
        """RAW mode text; the 32-bit UEFI hint is shown under the image."""
        self.mode_description.setText(
            "ISOHybrid Linux- és egyéb lemezképekhez. A teljes lemezkép közvetlenül "
            "az USB-re kerül; minden meglévő adat felülíródik. Opcionális visszaolvasás ellenőrzi a kiírást."
        )
        self.update_image_warning()

    def update_image_warning(self) -> None:
        """The 32-bit UEFI hint under the image, in RAW mode only.

        It sits in the image card: in the two-column layout that card is
        lower than the drive card beside it, so the hint costs no height."""
        show = self._ia32_only_image and self.raw_button.isChecked()
        self.image_warning.setText(gui_text("gui.mode.raw_ia32_only") if show else "")
        self.image_warning.setVisible(show)

    def set_description_warning(self, warning: bool) -> None:
        self.mode_description.setProperty("state", "warning" if warning else "")
        self.mode_description.style().unpolish(self.mode_description)
        self.mode_description.style().polish(self.mode_description)

    def update_windows_description(self) -> None:
        block = self.active_uefi_block()
        blocked = self.windows_mode_blocked()
        self.set_description_warning(blocked)
        if blocked:
            self.mode_description.setText(gui_text("gui.mode.windows_not_installer"))
        elif self.selected_boot_mode() == "bios" and block:
            self.mode_description.setText(
                gui_text(UEFI_BLOCK_TEXTS[block]) + " " + gui_text("gui.mode.windows_legacy_only")
            )
        elif self.selected_boot_mode() == "bios":
            self.mode_description.setText(
                "Windows Legacy BIOS: MBR, egy aktív NTFS partíció, GRUB láncbetöltő a /grub "
                "könyvtárban. Legacy BIOS / CSM indításhoz; UEFI-s géphez az UEFI (GPT) mód kell."
            )
        else:
            text = (
                "Windows x64 UEFI: nagy NTFS adatpartíció és BMK_EFI UEFI:NTFS segédpartíció. "
                "A nagy install.esd / install.wim fájlok változatlanul másolódnak."
            )
            if self.installer_state() == INSTALLER_UNKNOWN:
                text += " " + gui_text("gui.mode.windows_unverified")
            self.mode_description.setText(text)

    def selected_boot_mode(self) -> str:
        if self.boot_mode_combo.currentData() == "bios" and (
            self.boot_mode_combo.isEnabled() or self.active_uefi_block()
        ):
            return "bios"
        return "uefi"

    def selected_worker_mode(self) -> str:
        """Worker mode name: raw, windows (UEFI) or windows-bios."""
        if self.raw_button.isChecked():
            return "raw"
        return "windows-bios" if self.selected_boot_mode() == "bios" else "windows"

    def start_operation_clock(self) -> None:
        if self._operation_timer_started:
            return
        self._operation_elapsed.start()
        self._operation_timer_started = True
        self.elapsed_timer.start()
        self.update_elapsed_display()

    def update_elapsed_display(self) -> None:
        if self._operation_timer_started and self._operation_elapsed.isValid():
            elapsed = self._operation_elapsed.elapsed()
            self.elapsed_label.setText(f"Eltelt idő: {format_elapsed_time(elapsed)}")

    def stop_operation_clock(self) -> None:
        self.elapsed_timer.stop()
        self.update_elapsed_display()

    def append_log(self, text: str) -> None:
        if text:
            self.log.appendPlainText(text)

    def start_operation(self) -> None:
        image = Path(self.iso_edit.text().strip()).expanduser()
        if not image.is_file():
            QMessageBox.warning(self, "Hiányzó lemezkép", "Válassz ki egy létező ISO / IMG / BIN fájlt.")
            return
        if image.suffix.lower() not in {".iso", ".img", ".bin", ".raw"}:
            QMessageBox.warning(self, "Nem támogatott formátum", "Ebben a változatban ISO, IMG, BIN és RAW fájl használható.")
            return
        if not self.current_device:
            QMessageBox.warning(self, "Nincs USB-meghajtó", "Csatlakoztass és válassz ki egy USB-meghajtót.")
            return

        worker_mode = self.selected_worker_mode()
        mode = "raw" if worker_mode == "raw" else "windows"
        device = self.current_device
        if device.get("unsafe_reason"):
            QMessageBox.critical(self, "Védett meghajtó", str(device["unsafe_reason"]))
            return
        if mode == "raw" and image.suffix.lower() == ".iso" and is_windows_install_iso(image):
            QMessageBox.warning(
                self,
                "Windows ISO észlelve",
                "Ez Windows telepítő ISO-nak tűnik. Ne nyers lemezképként írd ki, mert így általában nem lesz bootolható. "
                "Válaszd a „Windows telepítő (NTFS)” módot.",
            )
            return
        try:
            image_size = image.stat().st_size
        except OSError as exc:
            QMessageBox.warning(self, "Forrásfájl", f"A forrásfájl nem olvasható:\n{exc}")
            return
        if mode == "raw" and image_size > device["size"]:
            QMessageBox.warning(self, "Kevés tárhely", "A lemezkép nagyobb, mint a kiválasztott USB-meghajtó.")
            return
        if mode == "windows" and image.suffix.lower() != ".iso":
            QMessageBox.warning(self, "Windows ISO szükséges", "A Windows telepítő módhoz ISO fájlt válassz.")
            return
        if self.windows_mode_blocked():
            # Before the password prompt: the worker would refuse it anyway.
            QMessageBox.warning(
                self, gui_text("gui.mode.windows_not_installer_title"), gui_text("gui.mode.windows_not_installer")
            )
            return
        uefi_block = self.active_uefi_block()
        if worker_mode == "windows" and uefi_block:
            QMessageBox.warning(
                self, gui_text("gui.boot_mode.uefi_unavailable_title"), gui_text(UEFI_BLOCK_TEXTS[uefi_block])
            )
            return
        if worker_mode == "windows-bios" and not bios_grub_available():
            if uefi_block:
                # UEFI is not offered for this ISO: do not suggest it.
                QMessageBox.warning(self, "Hiányzó GRUB", gui_text("gui.grub.missing_legacy_only"))
                return
            QMessageBox.warning(
                self,
                "Hiányzó GRUB",
                "A Legacy BIOS módhoz szükséges GRUB (i386-pc) nem található a gépen.\n\n"
                "Telepítsd a grub csomagot (sudo pacman -S grub), vagy válaszd az UEFI (GPT) indítási módot.",
            )
            return

        partition_lines = []
        for part in device.get("partitions") or []:
            fs = part.get("fstype") or part.get("type") or "ismeretlen fájlrendszer"
            label = part.get("label") or "nincs címke"
            size = human_size(int(part.get("size") or 0))
            mounts = part.get("mountpoints") or []
            if isinstance(mounts, str):
                mounts = [mounts]
            mount_text = ", ".join(str(x) for x in mounts if x) or "nincs csatolva"
            partition_lines.append(
                f"  {part.get('path')}  |  {fs}  |  {label}  |  {size}  |  {mount_text}"
            )
        partition_text = "\n".join(partition_lines) if partition_lines else "  Nincs felismert partíció."
        mounts = device.get("mounts") or []
        removable = bool(device.get("rm"))
        transport = str(device.get("tran") or "").lower()
        large_or_nonremovable = (
            int(device["size"]) >= 128 * 1024 * 1024 * 1024
            or (transport == "usb" and not removable)
        )
        identity_text = (
            f"Modell: {device.get('model') or 'ismeretlen'}\n"
            f"Sorozatszám/WWN: {device.get('serial') or device.get('wwn') or 'nincs'}\n"
            f"Disk sequence: {device.get('diskseq') or 'nincs'}\n"
            f"By-id: {device.get('by_id') or 'nincs'}\n"
            f"Kapacitás: {human_size(device['size'])}\n"
            f"Eszköz: {device['path']}"
        )
        details = (
            f"Forrás: {image} ({human_size(image_size)})\n\n"
            f"Cél fizikai meghajtó:\n{identity_text}\n\n"
            f"Partíciók és kötetek:\n{partition_text}\n\n"
            "A célmeghajtó MINDEN partíciója, fájlrendszere és adata törlődni fog."
        )
        if mounts:
            details += "\n\nCsatolt útvonalak, amelyeket leválasztunk:\n" + "\n".join(mounts)
        if worker_mode == "windows":
            details += (
                "\n\nÍrási mód: Windows telepítő, indítási mód: UEFI (GPT).\n"
                "A Windows mód GPT-t hoz létre: nagy NTFS telepítőpartíció és "
                "1 MiB BMK_EFI FAT UEFI:NTFS segédpartíció. A Windows ISO eredeti fájljai másolódnak."
            )
            details += "\n\n" + gui_text("gui.confirm.windows_uefi_not_on_legacy")
        elif worker_mode == "windows-bios" and uefi_block:
            details += "\n\n" + gui_text("gui.confirm.windows_bios_legacy_only")
        elif worker_mode == "windows-bios":
            details += (
                "\n\nÍrási mód: Windows telepítő, indítási mód: Legacy BIOS (MBR).\n"
                "MBR-t hoz létre egy aktív NTFS partícióval, és a GRUB láncbetöltőt a pendrive "
                "/grub könyvtárába telepíti. A Windows ISO eredeti fájljai másolódnak.\n\n"
                "FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül. UEFI módban csak "
                "NTFS-t olvasó firmware-en indulhat, erre ne számíts: UEFI-s géphez az "
                "UEFI (GPT) indítási módot használd."
            )
        if not self.confirm(
            "Végleges megerősítés szükséges",
            details,
            gui_text("gui.button.erase_and_write"),
            gui_text("gui.button.cancel"),
        ):
            return

        if large_or_nonremovable:
            if not self.confirm(
                "Második megerősítés – nagy vagy nem-removable meghajtó",
                f"Ez egy {human_size(device['size'])} méretű vagy nem-removable USB-eszköz.\n\n"
                f"Valóban ezt a teljes fizikai meghajtót akarod törölni?\n\n{device['path']} — "
                f"{device.get('model') or 'ismeretlen modell'}",
                gui_text("gui.button.erase_this_drive"),
                gui_text("gui.button.cancel"),
            ):
                return

        # The device list keeps refreshing behind a modal dialog: write only if
        # the confirmed drive is still the selected one, in the same plug-in
        # session (the worker checks its identity again before wiping).
        if not same_device_still_present(device, self.current_device):
            QMessageBox.warning(
                self, gui_text("gui.device.changed_title"), gui_text("gui.device.changed_during_confirmation")
            )
            return

        if not PRIVILEGED_WRAPPER.is_file():
            QMessageBox.critical(
                self,
                "Hiányzó biztonságos worker",
                f"Nem található a telepített root wrapper:\n{PRIVILEGED_WRAPPER}\n\n"
                "Telepítsd újra a BootMediaKit biztonsági kiadását.",
            )
            return
        if not shutil.which("pkexec"):
            QMessageBox.critical(self, "Hiányzó pkexec", "A pkexec / polkit nem található. Telepítsd a polkit csomagot.")
            return

        identity_json = json.dumps(
            {
                key: device.get(key, "")
                for key in (
                    "path", "size", "model", "serial", "wwn", "tran",
                    "rm", "maj_min", "diskseq", "by_id",
                )
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        # Prefer a persistent /dev/disk/by-id symlink so a hot-unplug/
        # replug cannot redirect the privileged worker to a newly assigned sdX.
        target_path = str(device.get("by_id") or device["path"])
        self._operation_target_path = target_path
        args = [
            str(PRIVILEGED_WRAPPER),
            worker_mode,
            str(image.resolve()),
            target_path,
            "1" if self.verify_checkbox.isChecked() else "0",
            identity_json,
        ]
        self.record_operation_start(worker_mode, image, device)
        # A new operation ends the lost/reselected notice in the status line.
        self._device_notice = ""
        self._device_status_shown = False

        self.progress.setValue(0)
        self.log.clear()
        self.status_label.setText("Rendszergazdai jogosultság kérése…")
        self.set_status_state("progress")
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.refresh_button.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.device_combo.setEnabled(False)
        self.raw_button.setEnabled(False)
        self.windows_button.setEnabled(False)
        self.boot_mode_combo.setEnabled(False)
        self.iso_edit.setEnabled(False)

        self.output_buffer = ""
        self._worker_started = False
        self._target_modified = False
        self._operation_cancelled = False
        self._final_event_received = False
        self._close_after_operation = False
        self.cancel_button.setText("Megszakítás")
        self.elapsed_timer.stop()
        self._operation_elapsed = QElapsedTimer()
        self._operation_timer_started = False
        self.elapsed_label.setText("Eltelt idő: 00:00")
        self.process = QProcess(self)
        self.process.setProgram("/usr/bin/pkexec")
        self.process.setArguments(args)
        self.process.readyReadStandardOutput.connect(self.read_stdout)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.finished.connect(self.operation_finished)
        self.process.errorOccurred.connect(self.process_error)
        self.process.start()

    def _send_cancel_request(self) -> None:
        if not self.process:
            return
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Megszakítás folyamatban…")
        if self._worker_started:
            self.status_label.setText("Biztonságos megszakítás kérése…")
        else:
            # pkexec is still authenticating: the cancel line waits in the
            # pipe and the worker reads it before it changes anything.
            self.status_label.setText(gui_text("gui.cancel.pending_authentication"))
            self.append_log(gui_text("gui.cancel.before_authentication"))
        self.process.write(b"cancel\n")
        self.process.closeWriteChannel()

    def cancel_operation(self) -> None:
        if not self.process:
            return
        if self._worker_started:
            text = (
                "A műveletet biztonságos írási határon állítjuk le. A pendrive részleges állapotban maradhat, "
                "ha a törlés vagy írás már elkezdődött.\n\nBiztosan megszakítod?"
            )
        else:
            text = gui_text("gui.cancel.confirm_before_start")
        if self.confirm(
            "Művelet megszakítása",
            text,
            gui_text("gui.button.stop"),
            gui_text("gui.button.continue"),
        ):
            self._send_cancel_request()

    def draw_status_icon(self) -> None:
        """Status icon from the current theme tokens and device pixel ratio."""
        ratio = self.devicePixelRatioF() if hasattr(self, "devicePixelRatioF") else 1.0
        self.status_icon.setPixmap(
            status_icon_pixmap(self._status_state, self.theme.tokens(), 16, ratio, self._status_phase)
        )

    def advance_status_spinner(self) -> None:
        if self._status_state != "progress":
            self.status_spin_timer.stop()
            return
        self._status_phase = (self._status_phase + STATUS_SPIN_STEP_DEGREES) % 360
        self.draw_status_icon()

    def closeEvent(self, event) -> None:
        if self.process is None:
            self.status_spin_timer.stop()
            event.accept()
            return
        if self._worker_started:
            text = (
                "Bezárás előtt biztonságosan megszakítjuk a pendrive készítését. "
                "A célmeghajtó részleges állapotban maradhat.\n\nMegszakítod és bezárod?"
            )
        else:
            text = gui_text("gui.close.before_start")
        if self.confirm(
            "A BootMediaKit művelete még fut",
            text,
            gui_text("gui.button.stop_and_close"),
            gui_text("gui.button.continue"),
        ):
            self.close_after_cancel()
        event.ignore()

    def confirmation_box(self, title: str, text: str, accept_text: str, reject_text: str) -> QMessageBox:
        """A warning with two buttons labelled in Hungarian (tr()).

        Qt's standard Yes/Cancel take their labels from Qt's own catalogue,
        which the program does not load, so they were English. The safe
        choice (reject) is the default button and the Escape answer.
        """
        box = QMessageBox(QMessageBox.Icon.Warning, title, text, QMessageBox.StandardButton.NoButton, self)
        box.addButton(accept_text, QMessageBox.ButtonRole.AcceptRole)
        reject = box.addButton(reject_text, QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(reject)
        box.setEscapeButton(reject)
        return box

    def confirm(self, title: str, text: str, accept_text: str, reject_text: str) -> bool:
        box = self.confirmation_box(title, text, accept_text, reject_text)
        box.exec()
        clicked = box.clickedButton()
        accepted = clicked is not None and box.buttonRole(clicked) == QMessageBox.ButtonRole.AcceptRole
        box.deleteLater()
        return accepted

    def terminal_interrupt_summary(self) -> str | None:
        """One line for the terminal after Ctrl+C, only if an operation ran.

        It says no more than the GUI knows (target_state): anything not
        reported by the worker is "may be partial".
        """
        if not self._interrupted_operation:
            return None
        msg_id = {
            "untouched": "gui.interrupt.untouched",
            "not_modified": "gui.interrupt.not_modified",
            "complete": "gui.interrupt.complete",
        }.get(self._last_target_state, "gui.interrupt.partial")
        return gui_text(msg_id)

    def close_after_cancel(self) -> None:
        """Cancel cooperatively and close when the worker has finished.

        The path of a confirmed window close; Ctrl+C in the terminal uses it too.
        """
        if self._close_after_operation:
            return
        self._close_after_operation = True
        self._send_cancel_request()

    def poll_terminal_interrupt(self) -> None:
        if self._interrupt_requested and not self._interrupt_handled:
            self._interrupt_handled = True
            self._interrupted_operation = self.process is not None
            if self.process is None:
                self.close()
            else:
                self.close_after_cancel()

    def read_stdout(self) -> None:
        if not self.process:
            return
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.output_buffer += data
        while "\n" in self.output_buffer:
            line, self.output_buffer = self.output_buffer.split("\n", 1)
            self.handle_worker_line(line)

    def read_stderr(self) -> None:
        if not self.process:
            return
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        if data:
            self.append_log(data)

    def handle_worker_line(self, line: str) -> None:
        if not line.strip():
            return
        # The first worker progress event marks the actual operation start.
        # Time spent waiting for the polkit password is intentionally excluded.
        self.start_operation_clock()
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self.append_log(line)
            return
        if event.get("worker_started"):
            self._worker_started = True
        if "target_modified" in event:
            self._target_modified = bool(event.get("target_modified"))
        if event.get("cancelled"):
            self._operation_cancelled = True
        self.record_operation_event(event)
        # The worker's closing events (cancelled, failed and the early errors)
        # carry "error"; only they report the target state at the end.
        if event.get("error") or event.get("cancelled"):
            self._final_event_received = True
        message = str(event.get("message", ""))
        if message:
            self.status_label.setText(message)
        if event.get("error"):
            self.set_status_state("warning" if event.get("cancelled") else "error")
        if "percent" in event:
            self.progress.setValue(max(0, min(100, int(event["percent"]))))
        if event.get("log"):
            self.append_log(str(event["log"]))
        if event.get("error"):
            self.append_log("HIBA: " + str(event["error"]))

    def process_error(self, error: QProcess.ProcessError) -> None:
        self.append_log(f"A háttérfolyamat indítási hibája: {error}")
        if error == QProcess.ProcessError.FailedToStart:
            self.stop_operation_clock()
            self.set_busy(False)
            self.status_label.setText("A privilegizált háttérfolyamat nem indult el; a céllemezt nem módosítottam.")
            self.set_status_state("error")
            self.process = None
            if self._close_after_operation:
                self.close()

    def operation_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        self.read_stdout()
        if self.output_buffer.strip():
            self.handle_worker_line(self.output_buffer.strip())
            self.output_buffer = ""
        self.stop_operation_clock()
        self.set_busy(False)
        # Ctrl+C may have stopped pkexec before the poll timer ran: no dialog then.
        was_closing = self._close_after_operation or self._interrupt_requested
        if self._interrupt_requested:
            self._interrupt_handled = True
            self._interrupted_operation = True

        state = self.target_state(exit_code, exit_status)
        self.record_operation_end(state, exit_code)
        if state == "complete":
            self.progress.setValue(100)
            self.status_label.setText("Sikeres befejezés.")
            self.set_status_state("success")
            self.append_log("Kész. Biztonságosan eltávolíthatod az USB-meghajtót.")
            if not was_closing:
                QMessageBox.information(self, "Elkészült", "Az USB-meghajtó elkészült. Biztonságosan eltávolíthatod.")
        elif self._operation_cancelled or exit_code == 130:
            self.status_label.setText("A művelet biztonságosan megszakítva.")
            self.set_status_state("warning")
            if state == "unknown":
                self.append_log(gui_text("gui.result.target_unknown"))
            else:
                self.append_log(
                    "A célmeghajtó részleges állapotban maradhat."
                    if self._target_modified
                    else "A megszakítás a célmeghajtó módosítása előtt történt; a lemez tartalmához nem nyúltunk."
                )
        elif not self._worker_started:
            # pkexec 126/127 and failures before the worker's first structured
            # event cannot have touched the target disk.
            status, title, text = describe_privilege_failure(exit_code)
            self.status_label.setText(status)
            self.set_status_state("warning" if exit_code == PKEXEC_DISMISSED else "error")
            self.append_log(f"A pkexec kilépési kódja: {exit_code}. A célmeghajtót nem módosítottuk.")
            if not was_closing:
                if exit_code == PKEXEC_NOT_AUTHORIZED:
                    QMessageBox.critical(self, title, text)
                else:
                    QMessageBox.information(self, title, text)
        else:
            self.status_label.setText("A művelet nem fejeződött be.")
            self.set_status_state("error")
            self.append_log(f"A háttérfolyamat kilépési kódja: {exit_code}")
            target_gone = self.target_gone(state)
            if state == "unknown":
                self.append_log(gui_text("gui.result.target_unknown"))
            elif target_gone:
                self.append_log(gui_text("gui.result.target_gone"))
            if not was_closing:
                if state == "unknown":
                    target_text = gui_text("gui.result.target_unknown")
                elif target_gone:
                    target_text = gui_text("gui.result.target_gone")
                elif self._target_modified:
                    target_text = "A célmeghajtó állapota részleges lehet; újrahasználat előtt készítsd el újra."
                else:
                    target_text = "A célmeghajtó tartalmát a worker nem módosította."
                QMessageBox.critical(
                    self,
                    "Sikertelen művelet",
                    "A művelet nem fejeződött be. A naplóban látható a hiba oka. " + target_text,
                )
        self._last_target_state = state
        self.process = None
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Megszakítás")
        self.refresh_devices(preserve_selection=True, quiet=True)
        if was_closing:
            self.close()

    def target_gone(self, state: str) -> bool:
        """The drive vanished before the worker touched it.

        Only after the worker's regular closing event with target_modified
        false and a normal exit ("not_modified", see target_state()), and only
        if the target path given to the worker no longer exists; every other
        end keeps the fail-closed texts (docs/LESSONS.md, INVARIANTS B3).
        """
        return (
            state == "not_modified"
            and not self._operation_cancelled
            and bool(self._operation_target_path)
            and not os.path.exists(self._operation_target_path)
        )

    def target_state(self, exit_code: int, exit_status: QProcess.ExitStatus) -> str:
        """What the GUI may say about the target after the worker ended.

        "complete": success. "untouched": the worker never started (it changes
        nothing before its first event). "not_modified" or "modified": the
        worker reported its end with a closing event and exited normally, so
        its target_modified field is final. "unknown": any other end (killed,
        crashed, no closing event); fail-closed (docs/INVARIANTS.md B3), the
        last target_modified is not proof that nothing was changed.
        """
        normal = exit_status == QProcess.ExitStatus.NormalExit
        if normal and exit_code == 0:
            return "complete"
        if not self._worker_started:
            return "untouched"
        if normal and self._final_event_received:
            return "modified" if self._target_modified else "not_modified"
        return "unknown"

    # -- diagnostics (T3) -----------------------------------------------------

    def record_operation_start(self, worker_mode: str, image: Path, device: dict[str, Any]) -> None:
        mode = {"raw": "raw", "windows": "windows-uefi", "windows-bios": "windows-legacy"}.get(worker_mode, worker_mode)
        self._diag_operation = diagnostics.OperationInfo(
            mode=mode, verify=self.verify_checkbox.isChecked(), result="running"
        )
        self._diag_events.clear()
        # The drive may be gone later (unplugged); keep what identifies it.
        partitions = device.get("partitions") or []
        self._diag_snapshot = {
            "image": [str(image), str(image.resolve())],
            "devices": [str(device.get("path") or ""), *(str(part.get("path") or "") for part in partitions)],
            "ids": [
                str(device.get(key) or "") for key in ("model", "serial", "wwn", "by_id", "model_display")
            ] + [str(part.get(key) or "") for part in partitions for key in ("label", "partlabel")],
            "mounts": [str(item) for part in partitions for item in (part.get("mountpoints") or []) if item],
        }

    def record_operation_event(self, event: dict[str, Any]) -> None:
        msg_id = event.get("msg_id")
        if isinstance(msg_id, str) and msg_id:
            percent = event.get("percent")
            self._diag_events.append((msg_id, int(percent) if isinstance(percent, (int, float)) else None))
        if event.get("error"):
            self._diag_operation.error_msg_id = str(msg_id or "")
            self._diag_operation.error_text = str(event.get("error"))

    def record_operation_end(self, state: str, exit_code: int) -> None:
        self._diag_operation.result = diagnostics.operation_result(
            state, cancelled=self._operation_cancelled, exit_code=exit_code, worker_started=self._worker_started
        )
        self._diag_operation.exit_code = exit_code
        self._diag_operation.target_state = state

    def diagnostics_input(self) -> diagnostics.ReportInput:
        ids: list[str] = list(self._diag_snapshot["ids"])
        mounts: list[str] = list(self._diag_snapshot["mounts"])
        devices: list[str] = list(self._diag_snapshot["devices"])

        def walk(node: dict[str, Any]) -> None:
            for key in ("model", "serial", "wwn", "label", "partlabel"):
                if node.get(key):
                    ids.append(str(node[key]).strip())
            for item in node.get("mountpoints") or []:
                if item:
                    mounts.append(str(item))
            if node.get("path"):
                devices.append(str(node["path"]))
            for child in node.get("children") or []:
                walk(child)

        for node in self._lsblk_devices:
            walk(node)
        target = None
        if self.current_device:
            device = self.current_device
            ids += [str(device.get(key) or "") for key in ("by_id", "model_display", "serial_display")]
            target = diagnostics.TargetInfo(
                size_bytes=int(device.get("size") or 0),
                tran=str(device.get("tran") or ""),
                removable=bool(device.get("rm")),
                partitions=len(device.get("partitions") or []),
                logical_sector=diagnostics.logical_sector_size(str(device.get("path") or "")),
            )
        operation = self._diag_operation
        operation.events = tuple(self._diag_events)
        image_text = self.iso_edit.text().strip()
        image_path = self._diag_snapshot["image"][0] if self._diag_snapshot["image"] else image_text
        if image_text and image_text != image_path:
            ids.append(image_text)
        ids += self._diag_snapshot["image"][1:]
        return diagnostics.ReportInput(
            app_version=APP_VERSION,
            app_dir=Path(__file__).resolve().parent,
            pyside_version=PySide6.__version__,
            qt_version=qVersion(),
            qt_platform=QGuiApplication.platformName(),
            operation=operation,
            target=target,
            image_path=image_path,
            device_paths=[item for item in devices if item],
            identifiers=[item for item in ids if item],
            mountpoints=mounts,
        )

    def open_diagnostics(self) -> None:
        if self.process is not None or self._diagnostics_collector is not None:
            return
        dialog = DiagnosticsDialog(self)
        collector = DiagnosticsCollector(self.diagnostics_input(), self)
        collector.report_ready.connect(dialog.show_report)
        collector.finished.connect(self._diagnostics_collector_finished)
        self._diagnostics_dialog = dialog
        self._diagnostics_collector = collector
        self.diagnostics_button.setEnabled(False)
        collector.start()
        dialog.show()

    def _diagnostics_collector_finished(self) -> None:
        collector = self._diagnostics_collector
        self._diagnostics_collector = None
        if collector is not None:
            collector.deleteLater()
        self.diagnostics_button.setEnabled(self.process is None)

    def set_busy(self, busy: bool) -> None:
        if busy and self._lsblk_request_active:
            self.lsblk_timeout_timer.stop()
            self._lsblk_request_active = False
            if self.lsblk_process.state() != QProcess.ProcessState.NotRunning:
                self.lsblk_process.kill()
        self._busy = busy
        self.update_start_enabled()
        self.cancel_button.setEnabled(busy)
        self.refresh_button.setEnabled(not busy)
        self.browse_button.setEnabled(not busy)
        self.device_combo.setEnabled(not busy)
        self.raw_button.setEnabled(not busy)
        self.windows_button.setEnabled(not busy)
        if busy:
            self.boot_mode_combo.setEnabled(False)
        else:
            self.update_boot_mode_controls()
        self.iso_edit.setEnabled(not busy)
        self.diagnostics_button.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy and not self._lsblk_request_active)
        if not busy:
            self.refresh_timer.start()
        else:
            self.refresh_timer.stop()


def shutdown_window(window: MainWindow) -> None:
    """Destroy the GUI object tree before PySide's interpreter-exit cleanup."""
    window.refresh_timer.stop()
    window.elapsed_timer.stop()
    window.lsblk_timeout_timer.stop()

    # Device discovery is non-destructive and may still be running if the
    # window is closed immediately after startup. Reap it before deleting its
    # owning MainWindow; the privileged writer is governed by closeEvent's
    # cooperative-cancellation flow and is deliberately not force-killed here.
    if window.lsblk_process.state() != QProcess.ProcessState.NotRunning:
        window.lsblk_process.kill()
        window.lsblk_process.waitForFinished(1000)

    # The diagnostics collector only runs version commands with a timeout
    # each; let it end before its parent window goes.
    collector = window._diagnostics_collector
    if collector is not None:
        collector.wait(int((diagnostics.TOOL_TIMEOUT * len(diagnostics.TOOLS) + 1) * 1000))

    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


def install_terminal_interrupt_handler(window: MainWindow) -> QTimer:
    """SIGINT only sets a flag; the window acts on it from a Qt timer."""

    def on_sigint(_signum, _frame) -> None:
        window._interrupt_requested = True

    signal.signal(signal.SIGINT, on_sigint)
    timer = QTimer(window)
    timer.setInterval(TERMINAL_INTERRUPT_POLL_MS)
    timer.timeout.connect(window.poll_terminal_interrupt)
    timer.start()
    return timer


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("BootMediaKit")
    theme_controller = ThemeController(app, open_settings())
    theme_controller.apply()
    if hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName("bootmediakit")
    if APP_ICON.is_file():
        app.setWindowIcon(QIcon(str(APP_ICON)))
    window = MainWindow(theme_controller)
    install_terminal_interrupt_handler(window)
    window.show()
    QTimer.singleShot(0, window.fit_window_to_screen)
    exit_code = app.exec()
    if window._interrupt_requested:
        exit_code = EXIT_INTERRUPTED
        summary = window.terminal_interrupt_summary()
        if summary:
            print(summary, file=sys.stderr, flush=True)

    # Explicitly destroy all widgets and child QObjects while QApplication is
    # still alive. This avoids leaving QObject wrappers for PySide's atexit
    # cleanup to destroy after Python has started finalizing.
    shutdown_window(window)
    del window
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
