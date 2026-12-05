"""The GUI's own code files (T2 test helper).

app.py is the entry point; the rest of the GUI code lives in the bmk_gui
package. Source guards (no sudo, no fixed colours, no fixed font, ...) look at
all of them, so code moved out of app.py stays under the same guards.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI_PACKAGE = "bmk_gui"


def gui_package_files() -> list[str]:
    """Every .py file of the bmk_gui package, relative to the repository."""
    return sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / GUI_PACKAGE).rglob("*.py"))


def gui_code_files() -> list[str]:
    """app.py and the bmk_gui package."""
    return ["app.py", *gui_package_files()]


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def gui_code_text() -> str:
    """All GUI code files, joined (for guards that forbid a text anywhere)."""
    return "\n".join(read(name) for name in gui_code_files())
