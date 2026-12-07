"""Small presentation helpers that do not depend on Qt."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

# Mirror of worker.GRUB_PC_DIRECTORY / GRUB_PC_REQUIRED_FILES. The GUI cannot
# import the privileged worker; tests/test_app.py keeps the two in sync.
GRUB_PC_DIRECTORY = Path("/usr/lib/grub/i386-pc")
GRUB_PC_REQUIRED_FILES = ("boot.img", "biosdisk.mod", "part_msdos.mod", "ntfs.mod", "ntldr.mod")


def format_elapsed_time(elapsed_milliseconds: int) -> str:
    """Format a monotonic elapsed duration as MM:SS or HH:MM:SS."""
    total_seconds = max(0, int(elapsed_milliseconds) // 1000)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def bios_grub_available(
    which: Callable[[str], str | None] = shutil.which,
    directory: Path = GRUB_PC_DIRECTORY,
) -> bool:
    """True when grub-install and the i386-pc files the worker needs exist.

    This only decides whether the GUI offers the Legacy BIOS mode; the worker
    repeats the check before it touches the target.
    """
    if which("grub-install") is None:
        return False
    try:
        if not directory.is_dir():
            return False
        return all((directory / name).is_file() for name in GRUB_PC_REQUIRED_FILES)
    except OSError:
        return False


# -- Responsive layout (T3, layout work) ---------------------------------------
# All sizes are Qt logical pixels of the window's client area; Qt applies the
# device pixel ratio itself, so nothing here is multiplied by it.

LAYOUT_PROFILES = ("normal", "wide", "narrow")

# Spacing and control heights per density. "normal" is the single-column
# layout on tall screens; "wide" (two columns) and "narrow" (one column, the
# fallback below the minimum size) use the compact density.
DENSITY = {
    "normal": {
        "outer_margin": 12, "spacing": 7, "card_margin": (11, 7), "card_spacing": 5,
        "warning_margin": (10, 7), "line_edit": 32, "combo": 33, "mode_button": 34,
        "boot_combo": 30, "action_button": 38,
    },
    "compact": {
        "outer_margin": 6, "spacing": 4, "card_margin": (9, 4), "card_spacing": 2,
        "warning_margin": (8, 4), "line_edit": 29, "combo": 29, "mode_button": 30,
        "boot_combo": 28, "action_button": 34,
    },
}


def density_for(profile: str) -> dict[str, object]:
    if profile not in LAYOUT_PROFILES:
        raise ValueError(f"ismeretlen elrendezés: {profile!r}")
    return DENSITY["normal" if profile == "normal" else "compact"]


def choose_layout_profile(
    viewport: tuple[int, int],
    requirements: dict[str, tuple[int, int]],
) -> str:
    """Pick the layout from the measured (width, height) each one needs.

    One column when it fits; otherwise two columns when they fit. If neither
    fits (below the minimum size, e.g. very large fonts) the scroll area is
    the last resort: two columns when they are not too wide, since they need
    less scrolling, else the compact single column.
    """
    width, height = viewport
    for profile in ("normal", "wide"):
        need = requirements.get(profile)
        if need is not None and need[0] <= width and need[1] <= height:
            return profile
    wide = requirements.get("wide")
    if wide is not None and wide[0] <= width:
        return "wide"
    return "narrow"


# The first client size, logical pixels: the measured worst case (the most
# text the window can show at once) fits it in two columns without a scroll
# bar with the 15 px reference fonts; the maintainer's choice of the measured
# curve's points, T7(c) (docs/progress.md, approved deviations).
START_CLIENT_SIZE = (812, 605)
# Kept free around the first window inside the work area.
WORK_AREA_MARGIN = 24


# The saved window size (T9): whole logical pixels in this range are
# accepted; anything else is ignored and the fixed start size is used.
SAVED_SIZE_MIN = 200
SAVED_SIZE_MAX = 16384


def _saved_dimension(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        return None
    return number if SAVED_SIZE_MIN <= number <= SAVED_SIZE_MAX else None


def saved_window_size(width: object, height: object) -> tuple[int, int] | None:
    """The saved normal client size as read from the settings file (an INI
    file gives text), or None if either value is missing or not valid."""
    parsed = (_saved_dimension(width), _saved_dimension(height))
    if parsed[0] is None or parsed[1] is None:
        return None
    return parsed[0], parsed[1]


def saved_maximized(value: object) -> bool:
    """Whether the window was saved maximized: only a true value counts."""
    return value is True or (isinstance(value, str) and value.strip().lower() == "true")


def initial_window_size(
    available_width: int,
    available_height: int,
    minimum: tuple[int, int],
    frame: tuple[int, int] = (0, 0),
    saved: tuple[int, int] | None = None,
) -> tuple[int, int]:
    """The first client size: the saved size if there is a valid one (T9),
    otherwise the fixed start size; never below the minimum; inside the work
    area minus a 24 px margin and the window frame.

    The only start-size rule (H14): the constructor and the deferred fit after
    the first show both use it, so the second never overrides the first.
    """
    usable_width = max(1, int(available_width) - WORK_AREA_MARGIN - int(frame[0]))
    usable_height = max(1, int(available_height) - WORK_AREA_MARGIN - int(frame[1]))
    base = saved or START_CLIENT_SIZE
    width = max(base[0], int(minimum[0]))
    height = max(base[1], int(minimum[1]))
    return min(width, usable_width), min(height, usable_height)


# The minimum rule (T8, M3; T7(c) plan, D2, docs/progress.md): the
# reference work area's height (a 1366x768 screen at 100 % with a panel and
# a title bar), the reserve kept free in it, and the widest minimum searched.
REFERENCE_WORK_AREA_HEIGHT = 668
REFERENCE_RESERVE = 16
MINIMUM_WIDTH_CAP = 1100


def dynamic_minimum(
    need: Callable[[int], tuple[bool, int]],
    start_width: int = START_CLIENT_SIZE[0],
    budget: int = REFERENCE_WORK_AREA_HEIGHT - REFERENCE_RESERVE,
    cap: int = MINIMUM_WIDTH_CAP,
) -> tuple[int, int]:
    """The minimum client size by the M3 rule.

    ``need(width)`` gives, for a window width, whether the two-column layout
    fits it and the height the worst case needs there. The minimum is the
    start width with its need, if that fits the reference work area;
    otherwise the narrowest wider width where it fits (the need never grows
    with the width, so a binary search finds it), at most ``cap``; if even
    that does not fit, ``cap`` with its need (the page then scrolls, C3).
    """

    def fits(width: int) -> tuple[bool, int]:
        two_columns, height = need(width)
        return two_columns and height <= budget, height

    ok, height = fits(start_width)
    if ok or start_width >= cap:
        return start_width, height
    ok, cap_height = fits(cap)
    if not ok:
        return cap, cap_height
    low, high, high_height = start_width, cap, cap_height
    while high - low > 1:
        middle = (low + high) // 2
        ok, height = fits(middle)
        if ok:
            high, high_height = middle, height
        else:
            low = middle
    return high, high_height


def clamp_minimum_size(minimum: tuple[int, int], available: tuple[int, int]) -> tuple[int, int]:
    """The minimum window size never exceeds the screen's available area."""
    return min(int(minimum[0]), int(available[0])), min(int(minimum[1]), int(available[1]))


# Height kept free on Wayland when Qt reports the whole output as the work
# area (docs/TESTING.md; docs/history/, approved deviations of the layout work). Wayland gives Qt no
# work area: QScreen.availableGeometry() equals QScreen.geometry() even with
# panels (measured on GNOME 51.1 and on KDE Plasma). Measured on the
# maintainer's KDE Plasma: KWin's configure_bounds keep 58 logical px free
# (panel and title bar), sent only at start-up; 60 px covers that and GNOME's
# top bar (about 32 px in the maintainer's log). Raised to 100 px (E1,
# maintainer decision, T7(b)): room for a taller panel than the measured one;
# the maintainer reads the KDE panel height in R0. Still an estimate for
# other desktops and panel sizes (docs/TESTING.md).
WAYLAND_PANEL_RESERVE = 100


def usable_work_area(
    geometry: tuple[int, int, int, int],
    available: tuple[int, int, int, int],
    *,
    wayland: bool,
    reserve: int = WAYLAND_PANEL_RESERVE,
) -> tuple[int, int, int, int]:
    """The work area (x, y, width, height) the window may fill.

    Only on Wayland, and only when the available area is the whole output
    (the panels are unknown), ``reserve`` logical pixels of height are kept
    free; the compositor places the window, so only the height matters.
    Everywhere else (X11, or a Wayland compositor that reports a smaller
    available area) the available area is used unchanged.
    """
    available = tuple(int(value) for value in available)
    if wayland and available == tuple(int(value) for value in geometry):
        x, y, width, height = available
        return x, y, width, max(1, height - int(reserve))
    return available


def fit_rect_into_area(
    rect: tuple[int, int, int, int], area: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    """Shrink an outer window rectangle (x, y, width, height) to the work
    area if it is larger, then move it inside; unchanged if it already fits.

    Used when the window's screen or its available area changes after
    start-up (another monitor, undocking, a new resolution or scale).
    """
    x, y, width, height = (int(value) for value in rect)
    area_x, area_y, area_width, area_height = (int(value) for value in area)
    width = min(width, area_width)
    height = min(height, area_height)
    x = min(max(x, area_x), area_x + area_width - width)
    y = min(max(y, area_y), area_y + area_height - height)
    return x, y, width, height
