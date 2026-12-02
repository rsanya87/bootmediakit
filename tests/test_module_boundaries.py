"""Module boundaries of the split GUI (T2; the worker part follows in T7).

The bmk_gui package never imports app.py back and never imports the worker:
the JSON protocol is the only link between GUI and worker. app.py and the
package import bmk_gui modules as modules and call them qualified
(devices.human_size(...)), so a test patch at the definition reaches every
caller; there is no dynamic import and no sys.path change in the package.
"""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui_sources import GUI_PACKAGE, gui_code_files, gui_package_files  # noqa: E402

FORBIDDEN_MODULES = {"app", "worker", "bmk_worker"}
# Drive data without Qt (T2 plan: the Qt-free drive data module).
QT_FREE = {"bmk_gui/devices.py"}


def tree(name: str) -> ast.Module:
    return ast.parse((ROOT / name).read_text(encoding="utf-8"), filename=name)


def imports(module: ast.Module) -> list[tuple[str, list[str], int]]:
    """(module, imported names, line) for every import statement, at any depth."""
    found = []
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            found += [(alias.name, [], node.lineno) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append(("." * node.level + (node.module or ""), [a.name for a in node.names], node.lineno))
    return found


def package_modules() -> set[str]:
    return {Path(name).stem for name in gui_package_files() if not name.endswith("__init__.py")}


class GuiPackageBoundaryTests(unittest.TestCase):
    def test_the_package_exists_and_app_uses_it(self):
        self.assertIn(f"{GUI_PACKAGE}/__init__.py", gui_package_files())
        self.assertTrue(package_modules())
        used = {name for module, names, _line in imports(tree("app.py")) if module == GUI_PACKAGE for name in names}
        self.assertEqual(used, package_modules(), msg="app.py imports every bmk_gui module, and only those")

    def test_package_never_imports_app_or_the_worker(self):
        for name in gui_package_files():
            for module, _names, line in imports(tree(name)):
                with self.subTest(file=name, line=line):
                    self.assertNotIn(module.split(".")[0], FORBIDDEN_MODULES)
                    self.assertFalse(module.startswith("."), msg="relative import")

    def test_bmk_gui_is_imported_as_modules_only(self):
        # "from bmk_gui import devices" is allowed; "from bmk_gui.devices import
        # human_size" or "import bmk_gui.devices as x" would make a patch at the
        # definition miss the caller.
        modules = package_modules()
        for name in gui_code_files():
            for module, names, line in imports(tree(name)):
                if module.split(".")[0] != GUI_PACKAGE:
                    continue
                with self.subTest(file=name, line=line):
                    self.assertEqual(module, GUI_PACKAGE)
                    self.assertTrue(names)
                    self.assertTrue(set(names) <= modules, msg=f"not a bmk_gui module: {set(names) - modules}")

    def test_no_dynamic_loading_in_the_package(self):
        for name in gui_package_files():
            module = tree(name)
            with self.subTest(file=name):
                self.assertNotIn("importlib", {m.split(".")[0] for m, _n, _l in imports(module)})
                calls = {node.func.id for node in ast.walk(module)
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
                self.assertFalse(calls & {"__import__", "exec", "eval", "compile"})
                touched = [node.lineno for node in ast.walk(module)
                           if isinstance(node, ast.Attribute) and node.attr == "path"
                           and isinstance(node.value, ast.Name) and node.value.id == "sys"]
                self.assertEqual(touched, [], msg="sys.path in the package")

    def test_package_imports_are_acyclic(self):
        modules = package_modules()
        edges = {}
        for module in modules:
            edges[module] = {name for imported, names, _l in imports(tree(f"{GUI_PACKAGE}/{module}.py"))
                             if imported == GUI_PACKAGE for name in names}
        visiting, done = set(), set()

        def visit(module, path):
            self.assertNotIn(module, visiting, msg=f"import cycle: {' -> '.join(path + [module])}")
            if module in done:
                return
            visiting.add(module)
            for other in sorted(edges[module]):
                visit(other, path + [module])
            visiting.discard(module)
            done.add(module)

        for module in sorted(modules):
            visit(module, [])

    def test_drive_data_module_has_no_qt(self):
        for name in sorted(QT_FREE):
            with self.subTest(file=name):
                roots = {module.split(".")[0] for module, _n, _l in imports(tree(name))}
                self.assertNotIn("PySide6", roots)
                self.assertNotIn("shiboken6", roots)


if __name__ == "__main__":
    unittest.main()
