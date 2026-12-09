#!/usr/bin/env python3
"""BootMediaKit - a native Linux bootable USB creator for Arch-based Linux.

The GUI deliberately runs unprivileged. Only the narrowly-scoped worker is
launched via pkexec when the user confirms a destructive operation.
"""

from __future__ import annotations

import signal
import sys
import time
from pathlib import Path
from typing import Any

import PySide6
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QSettings,
    Qt,
    QTimer,
    qVersion,
)
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QToolButton,
    QWidget,
)

import diagnostics
from bmk_gui import device_controller, devices, dialogs, operation_controller, texts, widgets
from iso_utils import (
    NOT_WINDOWS_INSTALLER,
    INSTALLER_UNKNOWN,
    UEFI_BLOCK_32_BIT,
    ia32_only_uefi_loader,
    is_windows_install_iso,
    windows_installer_state,
    windows_uefi_block,
)
from theme import (
    ThemeController,
    build_stylesheet,
    check_box_style,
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
    dynamic_minimum,
    initial_window_size,
    saved_maximized,
    saved_window_size,
    usable_work_area,
)
from version import __version__

APP_VERSION = __version__
APP_NAME = "BootMediaKit"
APP_ICON = Path(__file__).with_name("bootmediakit.svg")
# The saved window size (T9), in the theme's settings file (BootMediaKit.ini).
WINDOW_WIDTH_KEY = "window/width"
WINDOW_HEIGHT_KEY = "window/height"
WINDOW_MAXIMIZED_KEY = "window/maximized"


# The window minimum (T8, docs/progress.md): the worst case (the most text
# the window can show at once) with the current font, measured at run time
# on a hidden instance of the window (Qt.WA_DontShowOnScreen) with the same
# layout functions as the measuring tool (H25), by the M3 rule
# (ui_helpers.dynamic_minimum), and kept inside the work area. Measured at
# start, and again only when the font, the screen or its resolution changes;
# never on a state change.
#
# The states that lead the worst case at every measured width and font
# (T7(c); with the no-drive states of the fix before T8 and the lost-drive
# state with a name at the limit, devices.DEVICE_NAME_LIMIT): (mode, image,
# Windows installer recognised, UEFI restriction, installer state,
# 32-bit-only UEFI loader, GRUB i386-pc available, drive). The drive is
# "selected" (one drive, the worker's longest status line) or "lost" (the
# selected drive with a long name disappeared, the window's own notice).
# The measuring instance enters only these; tests/test_layout.py checks that
# their maximum is the maximum of every state the measuring tool knows.
LEADING_STATES = (
    ("windows", "image.iso", False, None, INSTALLER_UNKNOWN, False, True, "selected"),
    ("raw", "image.img", False, None, "", True, True, "selected"),
    ("raw", "image.img", False, None, "", True, False, "selected"),
    ("windows", "image.iso", False, None, NOT_WINDOWS_INSTALLER, False, True, "selected"),
    ("windows", "image.iso", True, UEFI_BLOCK_32_BIT, "windows", False, False, "lost"),
)
# The measuring instance's example image and drives (no file is read, no
# drive is listed), as the measuring tool sets them. The lost drive's model
# is longer than the name limit, so the notice shows a name of exactly the
# limit; the i18n scanner skips it by name (tests/text_scan.py): an example
# drive's model, not a GUI text.
MEASURED_IMAGE_SIZE = 1024 * 1024
MEASURED_DRIVE = {
    "path": "/dev/sdb", "name": "/dev/sdb", "type": "disk", "size": 16 * 1024 ** 3, "model": "Flash",
    "vendor": "Vendor", "serial": "WCL1", "wwn": "", "tran": "usb", "rm": True, "ro": False,
    "maj:min": "", "children": [],
}
MEASURED_LONG_MODEL = "Very Long Vendor Model Name USB 3.2 Flash Drive"
MEASURED_LOST_DRIVE = dict(MEASURED_DRIVE, path="/dev/sdc", name="/dev/sdc", model=MEASURED_LONG_MODEL, serial="WCL2")
# The longest status line the worker sends: the widest of its "message"
# texts with every tested font. A mirror (the GUI does not import the
# worker); tests/test_layout.py checks that it is the worker's text and the
# widest. The i18n scanner skips it by name (tests/text_scan.py).
WORKER_LONGEST_STATUS = (
    "A közvetlen gyorsmásolás itt nem érhető el; a program másik másolási módra vált. "
    "Ez normális, a másolás rendben folytatódik."
)
# The measuring instance's height while it measures: above every need.
MEASURING_HEIGHT = 1400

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
# dedicated setting for it (docs/history/, spinner fix).
STATUS_SPIN_INTERVAL_MS = 90
STATUS_SPIN_STEP_DEGREES = 30


class MainWindow(QMainWindow):
    def __init__(
        self,
        theme_controller: ThemeController | None = None,
        *,
        probe: bool = False,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__()
        # The hidden measuring instance of the minimum (T8): built by the
        # same code, but it lists no drive, starts no timer, checks nothing
        # on the system, watches no screen and has no minimum of its own.
        self._probe = probe
        if theme_controller is None:
            theme_controller = ThemeController(QApplication.instance(), open_settings())
            # Owned by this window, so it cannot outlive it and call into a
            # deleted window when the system palette changes.
            theme_controller.setParent(self)
            theme_controller.apply()
        self.theme = theme_controller
        # The saved window size and maximized state (T9): read from and saved
        # to the settings file the window is given (main(): the theme's
        # file). Without one nothing is read or saved: the tests' windows are
        # independent (H13), the measuring tools start from the fixed size
        # (H16).
        self._size_settings = settings
        self._saved_size: tuple[int, int] | None = None
        self._restore_maximized = False
        if settings is not None:
            self._saved_size = saved_window_size(settings.value(WINDOW_WIDTH_KEY), settings.value(WINDOW_HEIGHT_KEY))
            self._restore_maximized = saved_maximized(settings.value(WINDOW_MAXIMIZED_KEY))
        # The last normal (not maximized) client size, kept by the window
        # itself (T9): QWidget.normalGeometry() is the maximized geometry
        # when the window manager maximized the window (a double click on
        # the title bar does not go through QWidget.setWindowState; measured
        # offscreen). Noted one event loop turn after a resize or a state
        # change, and only if the window is still normal then: the resize a
        # maximize by the window manager sends before the state change
        # (offscreen) is never noted.
        self._normal_size: tuple[int, int] | None = None
        self._normal_size_timer = QTimer(self)
        self._normal_size_timer.setSingleShot(True)
        self._normal_size_timer.setInterval(0)
        self._normal_size_timer.timeout.connect(self.note_normal_size)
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
        # The image is on the selected drive (T11, devices.source_on_target):
        # only a certain collision blocks, the worker's own check stays.
        self._source_conflict = False
        self._legacy_forced = False
        self._bios_grub_available = False if probe else bios_grub_available()

        root = QWidget()
        root_layout = QVBoxLayout(root)
        self._root_layout = root_layout
        outer_margin = 12
        root_layout.setContentsMargins(
            outer_margin, outer_margin, outer_margin, outer_margin
        )
        root_layout.setSpacing(7)

        self._build_header(root_layout)
        image_layout = self._build_image_card()
        device_layout = self._build_device_card()
        # Drive handling (T3b): built right after the drive card, before
        # anything can use it; it owns the lsblk process and the selection.
        self.device_controller = device_controller.DeviceController(
            self,
            device_combo=self.device_combo,
            device_detail=self.device_detail,
            device_hint=self.device_hint,
            device_notice=self.device_notice,
            partition_info_label=self.partition_info_label,
            partition_info_button=self.partition_info_button,
            refresh_button=self.refresh_button,
        )
        mode_layout = self._build_mode_card()
        progress_layout = self._build_progress_card()
        self._build_card_grid(root_layout, image_layout, device_layout, mode_layout, progress_layout)
        self._build_footer(root_layout)
        # The worker process (T4): built when every widget it uses exists;
        # it owns the QProcess, the operation state and its timers.
        self.operation_controller = operation_controller.OperationController(
            self,
            status_label=self.status_label,
            progress=self.progress,
            log=self.log,
            cancel_button=self.cancel_button,
            start_button=self.start_button,
            refresh_button=self.refresh_button,
            browse_button=self.browse_button,
            device_combo=self.device_combo,
            raw_button=self.raw_button,
            windows_button=self.windows_button,
            boot_mode_combo=self.boot_mode_combo,
            iso_edit=self.iso_edit,
            elapsed_label=self.elapsed_label,
            verify_checkbox=self.verify_checkbox,
            device_controller=self.device_controller,
        )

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
        # A system font changed while running: the style sheet is set again
        # through the theme controller, then the layouts are measured again.
        self._styled_font = QApplication.font()
        self._font_restyle_timer = QTimer(self)
        self._font_restyle_timer.setSingleShot(True)
        self._font_restyle_timer.setInterval(0)
        self._font_restyle_timer.timeout.connect(self.restyle_for_application_font)
        self.measure_layout_profiles()
        self._own_resize = False
        self._diagnostics_dialog: dialogs.DiagnosticsDialog | None = None
        self._busy = False
        # No drive is selected until the first device list arrives.
        self.update_start_enabled()
        self._diagnostics_collector: dialogs.DiagnosticsCollector | None = None
        self._size_guard_corrections = 0
        self._size_guard_timer = QTimer(self)
        self._size_guard_timer.setSingleShot(True)
        self._size_guard_timer.timeout.connect(self.stop_size_guard)
        self._watched_screen = None
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(5000)
        self.refresh_timer.timeout.connect(self.refresh_devices_silently)
        # The measured minimum (T8): what it was measured for (font and
        # screen), the result, the number of measurements and the last run.
        self._minimum_key: tuple | None = None
        self._measured_minimum = (1, 1)
        self.minimum_measurements = 0
        self.minimum_probe_report: dict[str, Any] = {}
        if probe:
            return
        self.update_minimum()
        self.setup_initial_geometry()
        self.refresh_timer.start()
        self.refresh_devices()

    def _build_header(self, root_layout: QVBoxLayout) -> None:
        """Title, version, theme button and the warning panel."""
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
            tr("A kiválasztott meghajtó minden adata törlődik; írás előtt ellenőrizd a típusát és a méretét.")
        )
        warning_text.setWordWrap(True)
        warning_layout.addWidget(warning_icon)
        warning_layout.addWidget(warning_text, 1)
        self._warning_layout = warning_layout
        root_layout.addWidget(warning)

    def _build_image_card(self) -> QVBoxLayout:
        """Card 1: the source image."""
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
        self.iso_edit.setPlaceholderText(tr("Válassz ISO, IMG, BIN vagy RAW fájlt…"))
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
        # The supported formats, the image's size and kind, or why it cannot
        # be read: wraps and is never shortened (a message to the user, the
        # fix before T8); a change of its wrapped height chooses the layout
        # again (T6). The full description is in its tooltip.
        self.file_info = widgets.StatusLabel("Támogatott formátumok: ISO, IMG, BIN, RAW")
        self.file_info.setObjectName("muted")
        self.file_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        self.file_info.set_height_listener(self.request_relayout)
        image_layout.addWidget(self.file_info)
        self.image_warning = widgets.WrappingLabel()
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
        return image_layout

    def _build_device_card(self) -> QVBoxLayout:
        """Card 2: the target drive."""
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
        self.device_combo.setPlaceholderText(texts.gui_text("gui.device.choose"))
        self.device_combo.setAccessibleName(tr("Célmeghajtó"))
        device_layout.addWidget(self.device_combo)
        # The selected drive's capacity and identifier: only the identifier
        # value may be shortened ("…" and its last characters), the captions
        # stay whole; the full line, with the model, is in its tooltip (the
        # fix before T8, the Debian row of T14). Shown only with a drive selected.
        self.device_detail = widgets.ElidedLabel("")
        self.device_detail.setObjectName("muted")
        self.device_detail.setWordWrap(False)
        self.device_detail.setMinimumWidth(0)
        self.device_detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.device_detail.setVisible(False)
        device_layout.addWidget(self.device_detail)
        # The message while no drive is selected (connect one, none found,
        # none selected): wraps and is never shortened, in place of the
        # detail line; a change of its wrapped height chooses the layout
        # again (T6).
        self.device_hint = widgets.StatusLabel("Csatlakoztass egy USB-meghajtót, majd frissítsd a listát.")
        self.device_hint.setObjectName("muted")
        self.device_hint.set_height_listener(self.request_relayout)
        device_layout.addWidget(self.device_hint)
        # The lost-drive notice wraps instead of eliding; it replaces the
        # detail line while shown (the log gives up the height it needs).
        self.device_notice = widgets.WrappingLabel()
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
        # Shown only with a drive selected (the device controller decides).
        self.partition_info_label.setVisible(False)
        self.partition_info_button.setVisible(False)
        self.device_card = device_card
        return device_layout

    def _build_mode_card(self) -> QVBoxLayout:
        """Card 3: the write mode, the boot mode and the verify option."""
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

        self.raw_button = widgets.WrappingButton("Lemezkép közvetlen kiírása")
        self.raw_button.setCheckable(True)
        self.raw_button.setChecked(True)
        self.raw_button.setObjectName("modeButton")
        self.windows_button = widgets.WrappingButton("Windows telepítő (NTFS)")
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
            tr(
                "A Legacy BIOS mód régebbi gépekhez való; az újabb Windows telepítők "
                "régi gépen megtagadhatják a telepítést."
            )
        )
        self.boot_mode_note.setObjectName("muted")
        self.boot_mode_note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.boot_mode_note.setWordWrap(True)
        self.boot_mode_note.setMinimumWidth(0)
        self.boot_mode_note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        mode_layout.addWidget(self.boot_mode_note)
        self.apply_grub_availability()
        self.mode_description = QLabel(
            tr(
                "ISOHybrid Linux- és egyéb lemezképekhez: a lemezkép változatlanul a pendrive-ra kerül, "
                "a meglévő adatok elvesznek."
            )
        )
        self.mode_description.setObjectName("muted")
        self.mode_description.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.mode_description.setWordWrap(True)
        self.mode_description.setMinimumWidth(0)
        self.mode_description.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        mode_layout.addWidget(self.mode_description)
        self.verify_checkbox = widgets.WrappingCheckBox("Kiírás utáni teljes visszaolvasás és ellenőrzés")
        self.verify_checkbox.setChecked(True)
        verify_row = QHBoxLayout()
        verify_row.setSpacing(8)
        verify_row.addWidget(self.verify_checkbox, 0, Qt.AlignmentFlag.AlignTop)
        verify_row.addWidget(self.verify_checkbox.label, 1)
        mode_layout.addLayout(verify_row)
        # In the two-column layout this card shares its row with the
        # progress card and gets its height; the stretch keeps the contents
        # at the top instead of spreading the buttons and texts apart. Not
        # an AlignTop layout: that gives the contents only the size hint's
        # height, and the wrapped texts were cut in narrow two-column
        # windows (docs/progress.md, the fix before T6).
        mode_layout.addStretch(1)
        self.mode_card = mode_card
        self.update_boot_mode_controls()
        return mode_layout

    def _build_progress_card(self) -> QVBoxLayout:
        """Card 4: status, progress bar and log."""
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
        # The status line wraps and its natural width never widens the
        # column (T6); a change of its wrapped height chooses the layout again.
        self.status_label = widgets.StatusLabel("Készen áll.")
        self.status_label.setObjectName("status")
        self.status_label.setProperty("state", "idle")
        self.status_label.set_height_listener(self.request_relayout)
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
        self.diagnostics_button = QPushButton(texts.gui_text("gui.diagnostics.button"))
        self.diagnostics_button.setToolTip(texts.gui_text("gui.diagnostics.button_tooltip"))
        self.diagnostics_button.setAccessibleDescription(texts.gui_text("gui.diagnostics.button_tooltip"))
        self.diagnostics_button.clicked.connect(self.open_diagnostics)
        log_header.addWidget(self.log_title, 1)
        log_header.addWidget(self.diagnostics_button)
        progress_layout.addLayout(log_header)
        self.log = widgets.LogView()
        self.log.setReadOnly(True)
        self.log.setAccessibleName(tr("Folyamatnapló"))
        self.log.setMaximumBlockCount(500)
        self.log.setMinimumWidth(0)
        # The log takes the spare height; it scrolls inside, the window does not.
        self.log.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.log.setPlaceholderText("A műveletek és az ellenőrzés részletei itt jelennek meg.")
        progress_layout.addWidget(self.log)
        self.progress_card = progress_card
        return progress_layout

    def _build_card_grid(
        self,
        root_layout: QVBoxLayout,
        image_layout: QVBoxLayout,
        device_layout: QVBoxLayout,
        mode_layout: QVBoxLayout,
        progress_layout: QVBoxLayout,
    ) -> None:
        """The grid that holds the four cards (one or two columns)."""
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
        self.right_column = widgets.SpanningColumn(self.cards_widget)
        self.right_column.setVisible(False)
        self.right_column_layout = QVBoxLayout(self.right_column)
        self.right_column_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.addWidget(self.cards_widget, 1)

    def _build_footer(self, root_layout: QVBoxLayout) -> None:
        """About line, Cancel and Start buttons."""
        footer = QHBoxLayout()
        self.about_label = widgets.ElidedLabel("Linux • helyi, nyílt forráskódú projekt")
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
        """The measured minimum (T8), inside the work area."""
        _x, _y, width, height = self.available_area()
        frame_width, frame_height = self.frame_extra()
        return clamp_minimum_size(
            self._measured_minimum,
            (width - frame_width, height - frame_height),
        )

    def measured_minimum(self) -> tuple[int, int]:
        """The minimum client size the worst case needs with the current font
        (T8, M3), before the work area limits it."""
        return self._measured_minimum

    def minimum_key(self) -> tuple:
        """What the minimum depends on: the application font and the screen
        with its logical size (a resolution or scale change changes it). Not
        the window's state."""
        screen = self.screen() or QApplication.primaryScreen()
        screen_key = None if screen is None else (screen.name(), screen.geometry().getRect())
        return QApplication.font().toString(), screen_key

    def update_minimum(self) -> bool:
        """Measure the minimum again if the font or the screen changed since
        the last measurement; True if it was measured."""
        if self._probe:
            return False
        key = self.minimum_key()
        if key == self._minimum_key:
            return False
        self._minimum_key = key
        self._measured_minimum = self.measure_minimum()
        return True

    def measure_minimum(self) -> tuple[int, int]:
        """The M3 minimum on hidden instances of the window.

        Fresh instances with Qt.WA_DontShowOnScreen: shown, so their layout
        is the real one, but never on the screen; one with a selected drive,
        one whose selected drive disappeared. Each enters its leading states
        one after the other through the window's own functions and measures
        them as the measuring tool does (H25), at the robust width (the
        window width less the scroll bar's). Then they are closed and deleted.
        """
        started = time.perf_counter()
        self.minimum_measurements += 1
        report: dict[str, Any] = {"needs": {}, "native_visible": False}
        probes: dict[str, MainWindow] = {}
        try:
            for drive in ("selected", "lost"):
                probe = MainWindow(self.theme, probe=True)
                probes[drive] = probe
                probe.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
                probe.setMinimumSize(0, 0)
                screen = self.screen()
                if screen is not None:
                    probe.setScreen(screen)
                probe.show()
                # The layout chosen for the shown size, as the window's own
                # resize does it (its timer would run later): the measuring
                # tool's window has it too, and without it the needs differ.
                probe.update_layout_profile()
                if drive == "selected":
                    probe.device_controller.show_example_drive(MEASURED_DRIVE)
                else:
                    probe.device_controller.lose_example_drive([MEASURED_DRIVE, MEASURED_LOST_DRIVE], 1)
            bar = probes["selected"].scroll_area.verticalScrollBar().sizeHint().width()

            def visible() -> bool:
                handles = [probe.windowHandle() for probe in probes.values()]
                return any(handle is not None and (handle.isVisible() or handle.isExposed()) for handle in handles)

            def need(width: int) -> tuple[bool, int]:
                results = [probes[state[-1]].leading_state_need(state, width - bar) for state in LEADING_STATES]
                report["needs"][width] = [height for _fits, height in results]
                report["native_visible"] = report["native_visible"] or visible()
                return all(fits for fits, _height in results), max(height for _fits, height in results)

            minimum = dynamic_minimum(need)
        finally:
            for probe in probes.values():
                probe.close()
                probe.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        report["minimum"] = minimum
        report["ms"] = round((time.perf_counter() - started) * 1000, 1)
        self.minimum_probe_report = report
        return minimum

    def leading_state_need(self, state: tuple, width: int) -> tuple[bool, int]:
        """The measuring instance: enter one leading state through the
        window's own functions, then measure the two-column need at this
        window width (whether two columns fit, and the height)."""
        mode, image, is_windows, uefi_block, installer, ia32_only, grub, drive = state
        self._bios_grub_available = grub
        self.apply_grub_availability()
        self.iso_edit.setText(image)
        self.show_image_inspection(Path(image), MEASURED_IMAGE_SIZE, is_windows, uefi_block, installer, ia32_only)
        self.select_mode(mode)
        if drive == "selected":
            self.status_label.setText(WORKER_LONGEST_STATUS)
        self.resize(width, MEASURING_HEIGHT)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        viewport = self.scroll_area.maximumViewportSize()
        self.apply_layout_profile("normal")
        self.apply_layout_profile("wide")
        minimum_width, height = self.content_requirement(viewport.width())
        return minimum_width <= viewport.width(), height + self.height() - viewport.height()

    def start_client_size(self) -> tuple[int, int]:
        """The first client size (ui_helpers.initial_window_size, H14), never
        below the window's minimum."""
        _x, _y, width, height = self.available_area()
        start_width, start_height = initial_window_size(
            width, height, (self.minimumWidth(), self.minimumHeight()), self.frame_extra(), self._saved_size
        )
        return max(start_width, self.minimumWidth()), max(start_height, self.minimumHeight())

    def setup_initial_geometry(self) -> None:
        x, y, width, height = self.available_area()
        self.setMinimumSize(*self.minimum_client_size())
        self.resize_by_program(*self.start_client_size())
        self.move(
            x + max(0, (width - self.width()) // 2),
            y + max(0, (height - self.height()) // 2),
        )

    def fit_window_to_screen(self) -> None:
        """Fit the outer window frame inside the active screen's work area.

        Runs once after the first show, when the real window frame is known;
        the size is the same start size as the constructor's."""
        x, y, width, height = self.available_area()
        self.setMinimumSize(*self.minimum_client_size())
        self.resize_by_program(*self.start_client_size())
        frame = self.frameGeometry()
        self.move(
            x + max(0, (width - frame.width()) // 2),
            y + max(0, (height - frame.height()) // 2),
        )
        if self._restore_maximized:
            # After the fit, so the normal size under it is the start size
            # (the saved one, H14); the window keeps it as its normal size.
            self._restore_maximized = False
            self._normal_size = self.size().toTuple()
            self.showMaximized()

    def note_normal_size(self) -> None:
        """Keep the current client size as the normal size if the window is
        shown and neither maximized, full screen nor minimized (T9)."""
        states = Qt.WindowState.WindowMaximized | Qt.WindowState.WindowFullScreen | Qt.WindowState.WindowMinimized
        if not self._probe and self.isVisible() and not self.windowState() & states:
            self._normal_size = self.size().toTuple()

    def save_window_size(self) -> None:
        """Save the normal (not maximized) client size and whether the window
        is maximized (T9), into the settings file the window was given. Only
        the size: the position is the window manager's."""
        if self._size_settings is None:
            return
        maximized = self.isMaximized() or self.isFullScreen()
        if maximized and self._normal_size is not None:
            # The normal size the window kept, not normalGeometry(): after a
            # maximize by the window manager that is the maximized geometry.
            size = saved_window_size(*self._normal_size)
        else:
            normal = self.normalGeometry() if maximized else self.geometry()
            size = saved_window_size(normal.width(), normal.height())
        if size is not None:
            self._size_settings.setValue(WINDOW_WIDTH_KEY, size[0])
            self._size_settings.setValue(WINDOW_HEIGHT_KEY, size[1])
        self._size_settings.setValue(WINDOW_MAXIMIZED_KEY, self.isMaximized())
        self._size_settings.sync()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().showEvent(event)
        if self._probe:
            return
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
        """Keep the minimum and the window inside the current work area; on
        another screen or resolution the minimum is measured again."""
        self.update_minimum()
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
        self.log.update_line_minimum()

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

        It is taken at the classic 740 px window width and marks that the
        layouts are measured; the layout itself is chosen from live
        measurements, the first window size is fixed (initial_window_size).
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
        if hasattr(self, "_minimum_key"):
            # After a font change (this runs again then): the minimum too.
            self.apply_minimum_for_font()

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
        if hasattr(self, "_normal_size_timer"):
            self._normal_size_timer.start()
        if hasattr(self, "_size_guard_timer") and not self._own_resize:
            self.check_outside_resize()
        if hasattr(self, "_layout_timer"):
            self._layout_timer.start()

    def restyle_for_application_font(self) -> None:
        """The application font changed while running: the appearance is
        applied again through its only path (the theme controller, C4), which
        sets the style sheet and polishes every widget, so they get the new
        font. Once per font: the restyle's own events do not start it again."""
        if QApplication.font() != self._styled_font:
            self.theme.apply()
        if self._single_column_height:
            self._measure_timer.start()

    def apply_minimum_for_font(self) -> None:
        """Another font: measure the minimum again (once per font) and apply it."""
        if self.update_minimum():
            self.setMinimumSize(*self.minimum_client_size())

    def apply_style(self) -> None:
        """Style sheet from palette-derived tokens (theme.py); no fixed colours here.

        Always complete (docs/INVARIANTS.md C4): the style sheet is set and
        every widget is polished again even when the text is unchanged,
        because the palette or the style under it may have changed (a
        switch between manual dark and a dark automatic mode mixed the
        colours when this step was skipped)."""
        tokens = self.theme.tokens()
        stylesheet = build_stylesheet(tokens)
        self._styled_font = QApplication.font()
        self.setStyleSheet(stylesheet)
        # T10: the check box frame under Fusion (theme.check_box_style); the
        # new style is set before the old one is released. Named, not found:
        # at the first call the cards are not yet placed in the window.
        box_style = check_box_style(QApplication.instance(), tokens)
        for box in self.check_boxes():
            box.setStyle(box_style)
        self._check_box_style = box_style
        for widget in (self, *self.findChildren(QWidget)):
            style = widget.style()
            style.unpolish(widget)
            style.polish(widget)
            # QWidget's own update(): the item views (also the combo boxes'
            # internal list view) shadow it with update(index), which takes
            # no empty call on PySide6 6.8 (TypeError stopped this slot).
            QWidget.update(widget)
        # Polishing applies the style sheet's minimum sizes again (e.g. the
        # mode buttons' min-height); the layout profile's sizes are set after
        # it, as on a fresh start, so a switch matches a fresh start (C4).
        if self._layout_profile:
            self.apply_layout_profile(self._layout_profile, force=True)
        self.update_theme_button(tokens)
        self.set_status_state(self._status_state)
        self.update_boot_mode_hint_icon()

    def check_boxes(self) -> tuple[QCheckBox, ...]:
        """Every check box of the window (the T10 frame style is set on these)."""
        return (self.verify_checkbox,)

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
        if (event.type() in (QEvent.Type.FontChange, QEvent.Type.ApplicationFontChange)
                and hasattr(self, "_font_restyle_timer") and QApplication.font() != self._styled_font):
            # Measured (Qt 6.12.1): below a widget with a style sheet the
            # children keep the old font after QApplication.setFont until the
            # style sheet is set again; the window itself gets FontChange
            # (changeEvent never sees ApplicationFontChange). The timer belongs
            # to the window, so it dies with it; it measures the layouts again
            # after the restyle.
            self._font_restyle_timer.start()
        elif event.type() in (QEvent.Type.FontChange, QEvent.Type.ApplicationFontChange) and self._single_column_height:
            # A different system font size changes every layout's minimum.
            self._measure_timer.start()
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "_normal_size_timer"):
            # A restore can bring its resize before the state change (T9).
            self._normal_size_timer.start()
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
            # Decided before the password prompt: Windows 7 and 32-bit Windows
            # are Legacy BIOS only (T1). The worker's pre-check stays.
            uefi_block = windows_uefi_block(selected) if is_windows else None
            if selected.suffix.lower() != ".iso":
                state = ""
            elif is_windows:
                state = "windows"
            else:
                state = windows_installer_state(selected)
            # RAW hint only: a 32-bit-only UEFI image (no x64 loader).
            ia32_only = not is_windows and ia32_only_uefi_loader(selected)
            self.show_image_inspection(selected, size, is_windows, uefi_block, state, ia32_only)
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

    def show_image_inspection(self, selected: Path, size: int, is_windows: bool, uefi_block: str | None,
                              installer_state: str, ia32_only: bool) -> None:
        """Show what the inspection found about the image in the field. Also
        the measuring instance's way into a state (T8): it reads no file."""
        resolved = str(selected.resolve())
        self._windows_iso_path = resolved if is_windows else None
        self._uefi_block = uefi_block
        self._installer_state = installer_state
        self._installer_state_path = resolved
        self._ia32_only_image = ia32_only
        if self.raw_button.isChecked():
            self.update_raw_description()
        self.update_boot_mode_controls()
        description = f"{selected.name} • {devices.human_size(size)}"
        if is_windows:
            description += " • Windows telepítő ISO felismerve"
        short_description = (
            f"{devices.human_size(size)} • "
            + ("Windows telepítő ISO" if is_windows else "Lemezkép")
        )
        self.file_info.setText(short_description)
        self.file_info.setToolTip(description)

    def refresh_devices_silently(self) -> None:
        # Don't replace the list while a privileged operation is running.
        if self.operation_controller.process is None:
            self.refresh_devices(preserve_selection=True, quiet=True)

    def refresh_devices(self, preserve_selection: bool = False, quiet: bool = False) -> None:
        """Thin forwarder (T3b): no new drive list while an operation runs;
        the query itself is the device controller's."""
        if self.operation_controller.process is not None:
            return
        self.device_controller.refresh(preserve_selection, quiet)

    # -- device controller host (T3b, bmk_gui/device_controller.DeviceHost) -------
    def operation_running(self) -> bool:
        return self.operation_controller.process is not None

    def show_device_status(self, text: str, state: str) -> None:
        self.status_label.setText(text)
        self.set_status_state(state)
        if self._source_conflict:
            # The collision outranks the drive messages (a lost drive has no
            # collision): its text comes back (T11).
            self.update_source_conflict()

    def device_notice_layout_changed(self) -> None:
        """The notice changes the height the content needs: choose the
        layout again (one column may no longer fit), and in the wide layout
        switch between the 2x2 grid and the right column."""
        if self._layout_profile == "wide":
            self.apply_layout_profile("wide", force=True)
        self._last_viewport = None
        self.update_layout_profile()

    def update_start_enabled(self) -> None:
        """Writing needs a selected drive and, in Windows mode, an ISO that is
        not certainly something else; while busy the button stays off."""
        if not hasattr(self, "start_button") or not hasattr(self, "_busy"):
            return  # still being built; the constructor calls this at its end
        self.update_source_conflict()
        self.start_button.setEnabled(
            not self._busy
            and self.device_controller.current_device is not None
            and not self.windows_mode_blocked()
            and not self._source_conflict
        )

    def source_on_target(self) -> bool:
        """The image in the field is certainly on the selected drive (T11)."""
        device = self.device_controller.current_device
        image = self.iso_edit.text().strip()
        if not device or not image:
            return False
        state = devices.source_on_target(image, device, self.device_controller.lsblk_devices)
        return state == devices.SOURCE_ON_TARGET

    def update_source_conflict(self) -> None:
        """Evaluate the collision again (source or drive change, every drive
        refresh, every Start state update) and keep its text in the status
        line while it lasts; an overwritten text is restored here. Not while
        an operation runs: the status line is the operation's then."""
        if self._busy:
            return
        conflict = self.source_on_target()
        text = texts.gui_text("gui.source.on_target")
        if conflict:
            if not self._source_conflict:
                self.append_log(text)
            if self.status_label.text() != text or self._status_state != "warning":
                self.status_label.setText(text)
                self.set_status_state("warning")
        elif self._source_conflict and self.status_label.text() == text:
            self.status_label.setText("Készen áll.")
            self.set_status_state("idle")
        self._source_conflict = conflict

    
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
        hint_parts, tips = [], []
        if block:
            tips.append(texts.gui_text(texts.UEFI_BLOCK_TEXTS[block]))
        if not self._bios_grub_available:
            hint_parts.append("Legacy nem elérhető: sudo pacman -S grub")
            tips.append(
                "A Legacy BIOS módhoz a GRUB (i386-pc) szükséges. "
                "Telepítsd: sudo pacman -S grub, majd indítsd újra a programot."
            )
        self.grub_hint.setText(" ".join(hint_parts))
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
            tr(
                "ISOHybrid Linux- és egyéb lemezképekhez: a lemezkép változatlanul a pendrive-ra kerül, "
                "a meglévő adatok elvesznek."
            )
        )
        self.update_image_warning()

    def update_image_warning(self) -> None:
        """The 32-bit UEFI hint under the image, in RAW mode only.

        It sits in the image card: in the two-column layout that card is
        lower than the drive card beside it, so the hint costs no height."""
        show = self._ia32_only_image and self.raw_button.isChecked()
        self.image_warning.setText(texts.gui_text("gui.mode.raw_ia32_only") if show else "")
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
            self.mode_description.setText(texts.gui_text("gui.mode.windows_not_installer"))
        elif self.selected_boot_mode() == "bios" and block:
            self.mode_description.setText(
                texts.gui_text(texts.UEFI_BLOCK_TEXTS[block]) + " " + texts.gui_text("gui.mode.windows_legacy_only")
            )
        elif self.selected_boot_mode() == "bios":
            self.mode_description.setText(
                tr("Legacy BIOS / CSM indításhoz: MBR, NTFS, GRUB. UEFI-s géphez az UEFI (GPT) mód való.")
            )
        else:
            text = tr(
                "64 bites UEFI-s gépekhez: GPT, NTFS adatpartíció és UEFI:NTFS segédpartíció; "
                "a nagy install.wim/.esd is változatlanul másolódik."
            )
            if self.installer_state() == INSTALLER_UNKNOWN:
                text += " " + texts.gui_text("gui.mode.windows_unverified")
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

    def append_log(self, text: str) -> None:
        if text:
            self.log.appendPlainText(text)

    def start_operation(self) -> None:
        image = Path(self.iso_edit.text().strip()).expanduser()
        if not image.is_file():
            QMessageBox.warning(self, "Hiányzó lemezkép", tr("Válassz ki egy létező ISO, IMG, BIN vagy RAW fájlt."))
            return
        if image.suffix.lower() not in {".iso", ".img", ".bin", ".raw"}:
            QMessageBox.warning(self, "Nem támogatott formátum", tr("Csak ISO, IMG, BIN és RAW fájl használható."))
            return
        if not self.device_controller.current_device:
            QMessageBox.warning(self, "Nincs USB-meghajtó", "Csatlakoztass és válassz ki egy USB-meghajtót.")
            return

        worker_mode = self.selected_worker_mode()
        mode = "raw" if worker_mode == "raw" else "windows"
        device = self.device_controller.current_device
        if device.get("unsafe_reason"):
            QMessageBox.critical(self, "Védett meghajtó", str(device["unsafe_reason"]))
            return
        if self.source_on_target():
            # Checked again now, before the password prompt (T11); the
            # worker's fail-closed check stays the final one.
            self.update_start_enabled()
            QMessageBox.warning(
                self, texts.gui_text("gui.source.on_target_title"), texts.gui_text("gui.source.on_target")
            )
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
                self, texts.gui_text("gui.mode.windows_not_installer_title"), texts.gui_text("gui.mode.windows_not_installer")
            )
            return
        uefi_block = self.active_uefi_block()
        if worker_mode == "windows" and uefi_block:
            QMessageBox.warning(
                self, texts.gui_text("gui.boot_mode.uefi_unavailable_title"), texts.gui_text(texts.UEFI_BLOCK_TEXTS[uefi_block])
            )
            return
        if worker_mode == "windows-bios" and not bios_grub_available():
            if uefi_block:
                # UEFI is not offered for this ISO: do not suggest it.
                QMessageBox.warning(self, "Hiányzó GRUB", texts.gui_text("gui.grub.missing_legacy_only"))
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
            size = devices.human_size(int(part.get("size") or 0))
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
            f"Kapacitás: {devices.human_size(device['size'])}\n"
            f"Eszköz: {device['path']}"
        )
        details = tr(
            "Forrás: {image} ({size})\n\n"
            "Célmeghajtó:\n{identity}\n\n"
            "Partíciók és kötetek:\n{partitions}\n\n"
            "A célmeghajtón MINDEN partíció és adat törlődik."
        ).format(
            image=image, size=devices.human_size(image_size), identity=identity_text, partitions=partition_text
        )
        if mounts:
            details += "\n\nCsatolt útvonalak, amelyeket leválasztunk:\n" + "\n".join(mounts)
        if worker_mode == "windows":
            details += "\n\n" + tr("Írási mód: Windows telepítő, indítási mód: UEFI (GPT).")
            details += "\n\n" + texts.gui_text("gui.confirm.windows_uefi_not_on_legacy")
        elif worker_mode == "windows-bios" and uefi_block:
            details += "\n\n" + texts.gui_text("gui.confirm.windows_bios_legacy_only")
        elif worker_mode == "windows-bios":
            details += "\n\n" + tr(
                "Írási mód: Windows telepítő, indítási mód: Legacy BIOS (MBR).\n\n"
                "FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül; UEFI-s géphez az "
                "UEFI (GPT) indítási módot használd."
            )
        if not self.confirm(
            "Végleges megerősítés szükséges",
            details,
            texts.gui_text("gui.button.erase_and_write"),
            texts.gui_text("gui.button.cancel"),
        ):
            return

        if large_or_nonremovable:
            if not self.confirm(
                tr("Második megerősítés – nagy vagy nem eltávolítható meghajtó"),
                tr(
                    "Ez a {size} méretű meghajtó nagy (legalább 128 GiB), "
                    "vagy a rendszer nem eltávolíthatóként jelenti.\n\n"
                    "Biztosan ezt a teljes meghajtót törlöd?\n\n{path} — {model}"
                ).format(
                    size=devices.human_size(device["size"]),
                    path=device["path"],
                    model=device.get("model") or "ismeretlen modell",
                ),
                texts.gui_text("gui.button.erase_this_drive"),
                texts.gui_text("gui.button.cancel"),
            ):
                return

        # The device list keeps refreshing behind a modal dialog: write only if
        # the confirmed drive is still the selected one, in the same plug-in
        # session (the worker checks its identity again before wiping).
        if not devices.same_device_still_present(device, self.device_controller.current_device):
            QMessageBox.warning(
                self, texts.gui_text("gui.device.changed_title"), texts.gui_text("gui.device.changed_during_confirmation")
            )
            return

        self.operation_controller.start(worker_mode, image, device)

    def cancel_operation(self) -> None:
        """Thin forwarder (T4): the Cancel button and the tests call the window."""
        self.operation_controller.cancel_operation()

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
        """Thin (T4): the controller asks and cancels; the window only accepts
        or ignores the event."""
        if self.operation_controller.process is None:
            self.status_spin_timer.stop()
            self.save_window_size()
            event.accept()
            return
        self.operation_controller.close_requested()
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

    # -- diagnostics (T3) -----------------------------------------------------

    def diagnostics_input(self) -> diagnostics.ReportInput:
        ids: list[str] = list(self.operation_controller.diag_snapshot["ids"])
        mounts: list[str] = list(self.operation_controller.diag_snapshot["mounts"])
        disks: list[str] = list(self.operation_controller.diag_snapshot["devices"])

        def walk(node: dict[str, Any]) -> None:
            for key in ("model", "serial", "wwn", "label", "partlabel"):
                if node.get(key):
                    ids.append(str(node[key]).strip())
            for item in node.get("mountpoints") or []:
                if item:
                    mounts.append(str(item))
            if node.get("path"):
                disks.append(str(node["path"]))
            for child in node.get("children") or []:
                walk(child)

        for node in self.device_controller.lsblk_devices:
            walk(node)
        target = None
        if self.device_controller.current_device:
            device = self.device_controller.current_device
            ids += [str(device.get(key) or "") for key in ("by_id", "model_display", "serial_display")]
            target = diagnostics.TargetInfo(
                size_bytes=int(device.get("size") or 0),
                tran=str(device.get("tran") or ""),
                removable=bool(device.get("rm")),
                partitions=len(device.get("partitions") or []),
                logical_sector=diagnostics.logical_sector_size(str(device.get("path") or "")),
            )
        operation = self.operation_controller.diag_operation
        operation.events = tuple(self.operation_controller.diag_events)
        image_text = self.iso_edit.text().strip()
        image_path = self.operation_controller.diag_snapshot["image"][0] if self.operation_controller.diag_snapshot["image"] else image_text
        if image_text and image_text != image_path:
            ids.append(image_text)
        ids += self.operation_controller.diag_snapshot["image"][1:]
        return diagnostics.ReportInput(
            app_version=APP_VERSION,
            app_dir=Path(__file__).resolve().parent,
            pyside_version=PySide6.__version__,
            qt_version=qVersion(),
            qt_platform=QGuiApplication.platformName(),
            operation=operation,
            target=target,
            image_path=image_path,
            device_paths=[item for item in disks if item],
            identifiers=[item for item in ids if item],
            mountpoints=mounts,
        )

    def open_diagnostics(self) -> None:
        if self.operation_controller.process is not None or self._diagnostics_collector is not None:
            return
        dialog = dialogs.DiagnosticsDialog(self)
        collector = dialogs.DiagnosticsCollector(self.diagnostics_input(), self)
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
        self.diagnostics_button.setEnabled(self.operation_controller.process is None)

    def set_busy(self, busy: bool) -> None:
        if busy:
            self.device_controller.abort_refresh()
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
        self.refresh_button.setEnabled(not busy and not self.device_controller.refresh_in_progress())
        if not busy:
            self.refresh_timer.start()
        else:
            self.refresh_timer.stop()


def shutdown_window(window: MainWindow) -> None:
    """Destroy the GUI object tree before PySide's interpreter-exit cleanup."""
    window.refresh_timer.stop()
    window.operation_controller.elapsed_timer.stop()
    # The device controller stops its lsblk timeout and reaps a running
    # query (in this order, as before T3b).
    window.device_controller.shutdown()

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
        window.operation_controller._interrupt_requested = True

    signal.signal(signal.SIGINT, on_sigint)
    timer = QTimer(window.operation_controller)
    timer.setInterval(TERMINAL_INTERRUPT_POLL_MS)
    timer.timeout.connect(window.operation_controller.poll_terminal_interrupt)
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
    window = MainWindow(theme_controller, settings=theme_controller.settings)
    install_terminal_interrupt_handler(window)
    window.show()
    QTimer.singleShot(0, window.fit_window_to_screen)
    exit_code = app.exec()
    if window.operation_controller._interrupt_requested:
        exit_code = EXIT_INTERRUPTED
        summary = window.operation_controller.terminal_interrupt_summary()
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
