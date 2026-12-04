"""Module boundaries of the split GUI (T2; the worker part follows in T7).

The bmk_gui package never imports app.py back and never imports the worker:
the JSON protocol is the only link between GUI and worker. app.py and the
package import bmk_gui modules as modules and call them qualified
(devices.human_size(...)), so a test patch at the definition reaches every
caller; there is no dynamic import and no sys.path change in the package.

The device controller (T3b) reaches the window only by direct calls to the
DeviceHost protocol methods: with PySide6 an exception raised in a slot on
the same thread never reaches the emitter (docs/LESSONS.md), so a signal of
its own would change the error path. The five drive signals are connected
once, in the controller. The operation controller (T4) follows the same
rules with its OperationHost protocol; its five signals are connected once,
in the controller, and the terminal poll timer once, in app.py.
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
DEVICE_CONTROLLER = "bmk_gui/device_controller.py"
OPERATION_CONTROLLER = "bmk_gui/operation_controller.py"
# (object attribute, signal) -> the controller method it runs (T4): connected
# exactly once, in the operation controller.
OPERATION_SIGNALS = {
    ("process", "readyReadStandardOutput"): "read_stdout",
    ("process", "readyReadStandardError"): "read_stderr",
    ("process", "finished"): "operation_finished",
    ("process", "errorOccurred"): "process_error",
    ("elapsed_timer", "timeout"): "update_elapsed_display",
}
# (object attribute, signal): connected exactly once, in the device controller.
DRIVE_SIGNALS = {
    ("lsblk_process", "finished"),
    ("lsblk_process", "errorOccurred"),
    ("lsblk_timeout_timer", "timeout"),
    ("device_combo", "currentIndexChanged"),
    ("device_combo", "activated"),
}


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


def is_self_host(node: ast.AST) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr == "host"
            and isinstance(node.value, ast.Name) and node.value.id == "self")


class DeviceControllerBoundaryTests(unittest.TestCase):
    def test_the_controller_does_not_import_app_or_the_worker(self):
        self.assertIn(DEVICE_CONTROLLER, gui_package_files())
        roots = {module.split(".")[0] for module, _n, _l in imports(tree(DEVICE_CONTROLLER))}
        self.assertFalse(roots & FORBIDDEN_MODULES)

    def test_the_controller_calls_the_host_only_through_the_protocol(self):
        module = tree(DEVICE_CONTROLLER)
        protocol = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "DeviceHost")
        allowed = {node.name for node in protocol.body if isinstance(node, ast.FunctionDef)}
        self.assertEqual(allowed, {"operation_running", "append_log", "update_start_enabled",
                                   "show_device_status", "device_notice_layout_changed"})
        called = set()
        for node in ast.walk(module):
            if isinstance(node, ast.Attribute) and is_self_host(node.value):
                with self.subTest(line=node.lineno, name=node.attr):
                    self.assertIn(node.attr, allowed)
                called.add(node.attr)
            if isinstance(node, ast.Call):
                # self.host.<method>(...) is a call; a bare self.host may only be
                # a message box parent.
                for arg in node.args:
                    if is_self_host(arg):
                        with self.subTest(line=node.lineno):
                            self.assertEqual(ast.unparse(node.func).split(".")[0], "QMessageBox")
        self.assertEqual(called, allowed, msg="every protocol method is used")
        for node in ast.walk(module):
            if isinstance(node, ast.Attribute) and is_self_host(node.value):
                parent_calls = [call for call in ast.walk(module) if isinstance(call, ast.Call) and call.func is node]
                with self.subTest(line=node.lineno, name=node.attr):
                    self.assertTrue(parent_calls, msg="host attributes are only called, never read or set")
        # No other way to the window: no parent() and no signal of its own.
        names = {node.attr for node in ast.walk(module) if isinstance(node, ast.Attribute)}
        self.assertNotIn("parent", names)
        self.assertNotIn("Signal", {name for _m, imported, _l in imports(module) for name in imported})

    def test_drive_signals_are_connected_once_in_the_controller(self):
        found: dict[tuple[str, str], list[str]] = {}
        for name in gui_code_files():
            for node in ast.walk(tree(name)):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "connect" and isinstance(node.func.value, ast.Attribute)):
                    continue
                signal = node.func.value
                owner = signal.value
                owner_name = owner.attr if isinstance(owner, ast.Attribute) else getattr(owner, "id", "")
                if (owner_name, signal.attr) in DRIVE_SIGNALS:
                    found.setdefault((owner_name, signal.attr), []).append(f"{name}:{node.lineno}")
        for key in sorted(DRIVE_SIGNALS):
            with self.subTest(signal=".".join(key)):
                places = found.get(key, [])
                self.assertEqual(len(places), 1, msg=places)
                self.assertTrue(places[0].startswith(DEVICE_CONTROLLER + ":"), msg=places)



def connections(names) -> list[tuple[str, str, str, str]]:
    """(file:line, owner attribute or name, signal, connected callable) of every
    <owner>.<signal>.connect(<callable>) in the given files."""
    found = []
    for name in names:
        for node in ast.walk(tree(name)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "connect" and isinstance(node.func.value, ast.Attribute)):
                continue
            signal = node.func.value
            owner = signal.value
            owner_name = owner.attr if isinstance(owner, ast.Attribute) else getattr(owner, "id", "")
            target = ast.unparse(node.args[0]) if node.args else ""
            found.append((f"{name}:{node.lineno}", owner_name, signal.attr, target))
    return found


class OperationControllerBoundaryTests(unittest.TestCase):
    def test_the_controller_does_not_import_app_or_the_worker(self):
        self.assertIn(OPERATION_CONTROLLER, gui_package_files())
        roots = {module.split(".")[0] for module, _n, _l in imports(tree(OPERATION_CONTROLLER))}
        self.assertFalse(roots & FORBIDDEN_MODULES)

    def test_the_controller_calls_the_host_only_through_the_protocol(self):
        module = tree(OPERATION_CONTROLLER)
        protocol = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "OperationHost")
        allowed = {node.name for node in protocol.body if isinstance(node, ast.FunctionDef)}
        self.assertEqual(allowed, {"append_log", "set_status_state", "set_busy", "confirm", "refresh_devices", "close"})
        called = set()
        for node in ast.walk(module):
            if isinstance(node, ast.Attribute) and is_self_host(node.value):
                with self.subTest(line=node.lineno, name=node.attr):
                    self.assertIn(node.attr, allowed)
                    parent_calls = [call for call in ast.walk(module) if isinstance(call, ast.Call) and call.func is node]
                    self.assertTrue(parent_calls, msg="host attributes are only called, never read or set")
                called.add(node.attr)
            if isinstance(node, ast.Call):
                # A bare self.host may only be a message box parent.
                for arg in [*node.args, *(keyword.value for keyword in node.keywords)]:
                    if is_self_host(arg):
                        with self.subTest(line=node.lineno):
                            self.assertEqual(ast.unparse(node.func).split(".")[0], "QMessageBox")
        self.assertEqual(called, allowed, msg="every protocol method is used")
        # No other way to the window: no parent() and no signal of its own.
        names = {node.attr for node in ast.walk(module) if isinstance(node, ast.Attribute)}
        self.assertNotIn("parent", names)
        self.assertNotIn("Signal", {name for _m, imported, _l in imports(module) for name in imported})

    def test_operation_signals_are_connected_once_in_the_controller(self):
        found = connections(gui_code_files())
        for (owner, signal), method in sorted(OPERATION_SIGNALS.items()):
            with self.subTest(signal=f"{owner}.{signal}"):
                places = [(place, target) for place, o, s, target in found if (o, s) == (owner, signal)]
                self.assertEqual(places, [(places[0][0], f"self.{method}")] if places else ["missing"])
                self.assertTrue(places[0][0].startswith(OPERATION_CONTROLLER + ":"), msg=places)
        polls = [(place, target) for place, _o, _s, target in found if target.endswith("poll_terminal_interrupt")]
        self.assertEqual(len(polls), 1, msg=polls)
        self.assertTrue(polls[0][0].startswith("app.py:"), msg=polls)
        self.assertEqual(polls[0][1], "window.operation_controller.poll_terminal_interrupt")


if __name__ == "__main__":
    unittest.main()
