from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import version
from gui_sources import GUI_PACKAGE, gui_code_files, gui_package_files

GUI_PACKAGE_DIR_LINE = f'install -d -o root -g root -m 0755 "$APP_DIR/{GUI_PACKAGE}"'


def gui_install_lines() -> dict[str, str]:
    """What install.sh must contain for the GUI's own code (H8, T2):
    every top-level module app.py or the bmk_gui package imports, the
    package directory and every file of the package. Keyed by a short name."""
    local_modules = {path.stem for path in ROOT.glob("*.py")}
    imported = set()
    for name in gui_code_files():
        imported |= set(re.findall(r"^(?:from|import) (\w+)", (ROOT / name).read_text(encoding="utf-8"),
                                   flags=re.MULTILINE))
    lines = {f"{module}.py": f'"$SCRIPT_DIR/{module}.py" "$APP_DIR/{module}.py"'
             for module in sorted(imported & local_modules)}
    package_files = gui_package_files()
    if package_files:
        lines[f"{GUI_PACKAGE}/"] = GUI_PACKAGE_DIR_LINE
    for relative in package_files:
        lines[relative] = f'install -m 0644 "$SCRIPT_DIR/{relative}" "$APP_DIR/{relative}"'
    return lines


def missing_gui_install_lines(installer: str) -> list[str]:
    return [name for name, line in gui_install_lines().items() if line not in installer]


class PrivilegedPackagingTests(unittest.TestCase):
    def test_polkit_action_is_scoped_to_the_fixed_worker_wrapper(self):
        policy = ET.parse(ROOT / "org.bootmediakit.policy").getroot()
        action = policy.find("./action[@id='org.bootmediakit.write']")
        self.assertIsNotNone(action)
        assert action is not None
        annotation = action.find("./annotate[@key='org.freedesktop.policykit.exec.path']")
        self.assertIsNotNone(annotation)
        assert annotation is not None
        self.assertEqual(
            annotation.text,
            "/usr/libexec/bootmediakit/bootmediakit-worker",
        )
        defaults = action.find("./defaults")
        self.assertIsNotNone(defaults)
        assert defaults is not None
        self.assertEqual(defaults.findtext("allow_any"), "no")
        self.assertEqual(defaults.findtext("allow_active"), "auth_admin")

    def test_root_wrapper_uses_isolated_python_and_installed_worker(self):
        wrapper = (ROOT / "bootmediakit-worker").read_text(encoding="utf-8")
        self.assertIn("/usr/bin/python3 -I /usr/lib/bootmediakit/worker.py", wrapper)
        self.assertNotIn("python3 " + str(ROOT), wrapper)

    def test_installer_places_wrapper_and_policy_in_root_owned_paths(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('install -o root -g root -m 0755 "$SCRIPT_DIR/bootmediakit-worker" "$WRAPPER_PATH"', installer)
        self.assertIn('install -o root -g root -m 0644 "$SCRIPT_DIR/org.bootmediakit.policy" "$POLICY_PATH"', installer)
        self.assertIn('chown -R root:root "$APP_DIR"', installer)
        self.assertIn('chmod -R go-w "$APP_DIR"', installer)

    def test_gui_invokes_the_dedicated_polkit_wrapper_not_python_worker(self):
        # The privileged start moved to the operation controller (T4).
        start = (ROOT / "bmk_gui/operation_controller.py").read_text(encoding="utf-8")
        self.assertIn('PRIVILEGED_WRAPPER = Path("/usr/libexec/bootmediakit/bootmediakit-worker")', start)
        self.assertIn('self.process.setProgram("/usr/bin/pkexec")', start)
        for name in gui_code_files():
            with self.subTest(file=name):
                self.assertNotIn('args = ["/usr/bin/python3", str(WORKER)', (ROOT / name).read_text(encoding="utf-8"))

    def test_gui_only_looks_up_grub_and_leaves_grub_install_to_the_worker(self):
        # Rule 8: grub-install runs only in the worker, on the validated target.
        for name in (*gui_code_files(), "ui_helpers.py"):
            source = (ROOT / name).read_text(encoding="utf-8")
            for line in source.splitlines():
                if '"grub-install"' in line:
                    self.assertRegex(line, r'which\("grub-install"\)', msg=f"{name}: {line.strip()}")
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('self.boot_mode_combo.addItem("Legacy BIOS (MBR)", "bios")', app)
        self.assertIn('return "windows-bios" if self.selected_boot_mode() == "bios" else "windows"', app)

    def test_worker_refuses_direct_checkout_or_missing_polkit_context(self):
        worker = (ROOT / "worker.py").read_text(encoding="utf-8")
        self.assertIn('expected_worker = Path("/usr/lib/bootmediakit/worker.py")', worker)
        self.assertIn('expected_wrapper = Path("/usr/libexec/bootmediakit/bootmediakit-worker")', worker)
        self.assertIn('os.environ.get("PKEXEC_UID", "")', worker)
        self.assertIn("Forráskönyvtárból történő közvetlen root indítás tiltott.", worker)

    def test_device_summary_is_compact_and_partition_list_is_in_hover_info_tooltip(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        # T3b: the window builds the partition row; device_changed, which
        # fills the summary and the tooltip, is in the device controller.
        controller = (ROOT / "bmk_gui/device_controller.py").read_text(encoding="utf-8")
        self.assertIn('self.partition_info_label = QLabel("Partíció információk:")', app)
        self.assertIn('self.partition_info_button.setText("i")', app)
        self.assertIn("self.partition_info_button.setToolTip(tooltip)", controller)
        self.assertIn("self.partition_info_button.setToolTipDuration(15000)", controller)
        # The detail line: capacity and identifier, only the identifier value
        # may be shortened; the model is in the tooltip (T14, Debian row).
        self.assertIn('captions = f"Kapacitás: {capacity} • Azonosító: "', controller)
        self.assertIn("self.device_detail.set_identifier_text(captions, serial)", controller)
        self.assertIn('f"{captions}{serial} • Eszköz: {model}\\n"', controller)
        self.assertIn('f"Fájlrendszer: {fs}<br>"', controller)
        self.assertIn('f"Címke: {label}<br>"', controller)
        self.assertIn('f"Méret: {size}<br>"', controller)
        self.assertIn('f"Csatolás: {mount_text}"', controller)
        self.assertIn("import html", controller)
        self.assertIn("html.escape(str(part.get", controller)
        for source in (app, controller):
            self.assertNotIn('lines.append(\n                f"{part.get(\'path\')}', source)

    def test_elapsed_timer_cannot_expand_progress_header_vertically(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        # T2 (theme work): the style sheet moved to theme.py (STYLE_TEMPLATE).
        style = app + (ROOT / "theme.py").read_text(encoding="utf-8")
        self.assertIn("self.elapsed_label.setFixedHeight(30)", app)
        self.assertIn("QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed", app)
        self.assertIn("QLabel#elapsed", style)
        self.assertIn("QToolButton#infoButton", style)

    def test_gui_displays_safety_version_under_title_with_readable_secondary_text(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("from version import __version__", app)
        self.assertIn("APP_VERSION = __version__", app)
        self.assertIn("version = QLabel(APP_VERSION)", app)
        self.assertIn('meta_row.addWidget(version', app)
        # T2 (theme work): the fixed #83bde2/#b7c1cb colours became palette-derived
        # tokens; tests/test_theme.py checks their contrast on light, dark and
        # high-contrast palettes.
        style = (ROOT / "theme.py").read_text(encoding="utf-8")
        self.assertIn("QLabel#version {{ color: {accent_text};", style)
        self.assertIn("QLabel#muted {{ color: {secondary_text}; }}", style)
        self.assertIn("build_stylesheet(tokens)", app)

    def test_gui_disables_horizontal_scrollbar_and_wraps_long_iso_metadata(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        # The file line wraps (a message to the user is never shortened, the
        # fix before T8) and never widens its column (ignored width).
        self.assertIn("self.file_info = widgets.StatusLabel(", app)
        self.assertIn("self.file_info.setSizePolicy(QSizePolicy.Policy.Ignored", app)
        self.assertIn("Qt.ScrollBarPolicy.ScrollBarAlwaysOff", app)
        self.assertIn("root.setSizePolicy(QSizePolicy.Policy.Ignored", app)
        # T3 (layout work) replaced the 740x900 cap, the screen-height compact flag
        # and the fixed log height with a measured minimum size, layout
        # profiles chosen from the real content size and a log that takes the
        # spare height. tests/test_layout.py checks the behaviour itself (no
        # scrollbar at the tested sizes, no lost or overlapping control).
        self.assertIn("initial_window_size(", app)
        # T8: the fixed minimum became a measured one.
        self.assertIn("def measure_minimum(self)", app)
        self.assertNotIn("MIN_WINDOW_WIDTH", app)
        self.assertIn("def update_layout_profile(self)", app)
        self.assertIn("def fit_window_to_screen(self)", app)
        self.assertIn("QTimer.singleShot(0, window.fit_window_to_screen)", app)
        self.assertIn("self.log = widgets.LogView()", app)
        # A change of the file line's wrapped height chooses the layout again.
        self.assertIn("self.file_info.set_height_listener(self.request_relayout)", app)


class SingleVersionSourceTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def first_heading(self, relative: str, *, skip: tuple[str, ...] = ()) -> str:
        for line in self.read(relative).splitlines():
            if line.startswith("## ") and line[3:].strip() not in skip:
                return line
        self.fail(f"{relative}: nincs '## ' szakaszcím")

    def test_version_module_is_a_single_assignment_of_a_semantic_version(self):
        text = self.read("version.py")
        self.assertRegex(text, r'\A__version__ = "\d+\.\d+\.\d+"\n\Z')
        self.assertEqual(text, f'__version__ = "{version.__version__}"\n')

    def test_gui_and_fetcher_read_the_version_module(self):
        self.assertIn("APP_VERSION = __version__", self.read("app.py"))
        fetcher = self.read("fetch_uefi_ntfs.py")
        self.assertIn("from version import __version__", fetcher)
        self.assertIn('"User-Agent": f"BootMediaKit/{__version__}"', fetcher)

    def test_installer_installs_the_version_module_next_to_the_app(self):
        self.assertIn(
            'install -m 0644 "$SCRIPT_DIR/version.py" "$APP_DIR/version.py"',
            self.read("install.sh"),
        )

    def test_installer_installs_every_module_the_gui_imports(self):
        installer = self.read("install.sh")
        self.assertEqual(missing_gui_install_lines(installer), [], msg="az install.sh nem telepíti")
        # Not vacuous (H8): the GUI imports the package, and the package's
        # modules exist, so the check above really looked at them.
        self.assertRegex(self.read("app.py"), rf"(?m)^from {GUI_PACKAGE} import \w")
        imported = set()
        for name in gui_code_files():
            for group in re.findall(rf"(?m)^from {GUI_PACKAGE} import (.+)$", self.read(name)):
                imported |= {module.strip() for module in group.split(",")}
        self.assertTrue(imported)
        for module in sorted(imported):
            self.assertIn(f"{GUI_PACKAGE}/{module}.py", gui_package_files(), msg=module)
        self.assertIn(f"{GUI_PACKAGE}/__init__.py", gui_install_lines())

    def test_a_missing_install_line_of_the_gui_fails_the_check(self):
        # H8, T2: removing any one GUI line from install.sh is found.
        installer = self.read("install.sh")
        lines = gui_install_lines()
        self.assertIn("version.py", lines)
        self.assertIn(f"{GUI_PACKAGE}/", lines)
        for name, line in lines.items():
            with self.subTest(name=name):
                kept = [text for text in installer.splitlines() if line not in text]
                self.assertEqual(len(kept), len(installer.splitlines()) - 1, msg=line)
                self.assertEqual(missing_gui_install_lines("\n".join(kept)), [name])

    def test_privileged_worker_does_not_import_the_version_module(self):
        worker = self.read("worker.py")
        self.assertNotRegex(worker, r"(?m)^\s*(from|import)\s+version\b")

    def test_documents_state_the_current_version(self):
        current = version.__version__
        self.assertRegex(
            self.read("README.md"), rf"(?m)^\*\*Version:\*\* `{re.escape(current)}`"
        )
        self.assertRegex(
            self.read("README.hu.md"), rf"(?m)^\*\*Verzió:\*\* `{re.escape(current)}`"
        )
        # During development CHANGELOG.md starts with "## Unreleased"; the
        # topmost released section must then match the current version.
        self.assertIn(current, self.first_heading("CHANGELOG.md", skip=("Unreleased",)))
        self.assertIn(current, self.first_heading("docs/TESTING.md"))
        self.assertIn(current, self.first_heading("docs/TESTING.hu.md"))

    def test_no_other_python_file_hardcodes_the_version(self):
        current = version.__version__
        offenders = [
            str(path.relative_to(ROOT))
            for path in sorted(ROOT.rglob("*.py"))
            if path.name != "version.py"
            and re.search(rf"(?<![\d.]){re.escape(current)}(?![\d.])", path.read_text(encoding="utf-8"))
        ]
        self.assertEqual(offenders, [], msg="kódolt verziószöveg a version.py-n kívül")


class TestCommandDocumentationTests(unittest.TestCase):
    COMPILE = "-m py_compile app.py worker.py iso_utils.py ui_helpers.py theme.py diagnostics.py fetch_uefi_ntfs.py version.py bmk_gui/__init__.py bmk_gui/devices.py bmk_gui/dialogs.py bmk_gui/widgets.py bmk_gui/texts.py bmk_gui/device_controller.py bmk_gui/operation_controller.py"
    SHELL_SYNTAX = "bash -n install.sh uninstall.sh bootmediakit-worker"
    UNIT = "QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v"
    SHELLCHECK = "shellcheck -S warning install.sh uninstall.sh bootmediakit-worker"
    INTEGRATION = (
        "sudo -E env BMK_INTEGRATION=1 QT_QPA_PLATFORM=offscreen "
        "python3 -m unittest discover -s tests/integration -v"
    )
    # CI cannot rely on "sudo -E" (the runner's sudo drops the step's env:
    # block), so it passes its variables to env after sudo and then runs the
    # same command as the documented one.
    CI_ROOT_ENV = (
        'sudo env BMK_INTEGRATION_REQUIRED=1 BMK_QEMU=1 '
        'BMK_UEFI_NTFS_IMAGE="$RUNNER_TEMP/uefi-ntfs.img" '
    )
    CI_INTEGRATION = CI_ROOT_ENV + INTEGRATION.removeprefix("sudo -E env ")
    DOCUMENTS = (
        "README.md", "README.hu.md", "CONTRIBUTING.md", "CONTRIBUTING.hu.md",
        "docs/TESTING.md", "docs/TESTING.hu.md",
    )

    def test_documented_test_commands_match_ci(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        for command in (self.COMPILE, self.SHELL_SYNTAX, self.SHELLCHECK, self.CI_INTEGRATION):
            self.assertIn(command, workflow)
        self.assertTrue(self.INTEGRATION.startswith("sudo -E env BMK_INTEGRATION=1 "))
        self.assertIn("unittest discover -s tests -v", workflow)
        self.assertIn("QT_QPA_PLATFORM: offscreen", workflow)
        for document in self.DOCUMENTS:
            text = (ROOT / document).read_text(encoding="utf-8")
            for command in (
                "python3 " + self.COMPILE, self.SHELL_SYNTAX, self.UNIT,
                self.SHELLCHECK, self.INTEGRATION,
            ):
                self.assertIn(command, text, msg=f"{document}: hiányzik: {command}")
            self.assertIn("PySide6", text)

    def test_qemu_integration_command_is_documented_and_matches_ci(self):
        qemu_command = self.INTEGRATION.replace("BMK_INTEGRATION=1 ", "BMK_INTEGRATION=1 BMK_QEMU=1 ", 1)
        self.assertIn("BMK_QEMU=1", self.CI_ROOT_ENV)
        for document in ("CONTRIBUTING.md", "CONTRIBUTING.hu.md", "docs/TESTING.md", "docs/TESTING.hu.md"):
            text = (ROOT / document).read_text(encoding="utf-8")
            self.assertIn(qemu_command, text, msg=f"{document}: hiányzik: {qemu_command}")

    def test_manual_qemu_check_never_writes_to_the_usb_drive(self):
        testing = (ROOT / "docs/TESTING.md").read_text(encoding="utf-8")
        self.assertIn("### Manual QEMU boot check of a finished USB drive", testing)
        device_lines = [line for line in testing.splitlines() if "/dev/sdX" in line]
        qemu_lines = [line for line in device_lines if "qemu-system" in line]
        self.assertTrue(qemu_lines)
        for line in qemu_lines:
            self.assertIn("snapshot=on", line)
            self.assertNotIn("sudo", line, msg="a kézi QEMU-próba ne fusson rootként")
        acl_lines = [line for line in device_lines if "setfacl -m" in line]
        self.assertEqual(len(acl_lines), 1)
        self.assertIn(':r /dev/sdX', acl_lines[0])
        self.assertIn('setfacl -x u:"$USER" /dev/sdX', testing)
        self.assertIn("`disk` group", testing)
        for line in device_lines:
            self.assertNotRegex(line, r"\b(dd|wipefs|mkfs|sfdisk|parted|grub-install)\b", msg=line)

    def test_manual_qemu_check_in_the_hungarian_guide_never_writes_to_the_usb_drive(self):
        testing = (ROOT / "docs/TESTING.hu.md").read_text(encoding="utf-8")
        self.assertIn("### Egy kész pendrive kézi QEMU-indítási próbája", testing)
        device_lines = [line for line in testing.splitlines() if "/dev/sdX" in line]
        qemu_lines = [line for line in device_lines if "qemu-system" in line]
        self.assertTrue(qemu_lines)
        for line in qemu_lines:
            self.assertIn("snapshot=on", line)
            self.assertNotIn("sudo", line, msg="a kézi QEMU-próba ne fusson rootként")
        acl_lines = [line for line in device_lines if "setfacl -m" in line]
        self.assertEqual(len(acl_lines), 1)
        self.assertIn(':r /dev/sdX', acl_lines[0])
        self.assertIn('setfacl -x u:"$USER" /dev/sdX', testing)
        self.assertIn("`disk` csoport", testing)
        for line in device_lines:
            self.assertNotRegex(line, r"\b(dd|wipefs|mkfs|sfdisk|parted|grub-install)\b", msg=line)

    def test_compile_command_lists_every_application_module(self):
        listed = set(self.COMPILE.split()[2:])
        self.assertEqual(listed, {path.name for path in ROOT.glob("*.py")} | set(gui_package_files()))

    def test_ci_cannot_pass_the_integration_step_by_skipping(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        # BMK_INTEGRATION_REQUIRED must reach the root process: it is given to
        # env after sudo, both in the test run and in a preceding check step.
        root_lines = [line for line in workflow.splitlines() if "sudo " in line and "BMK_" in line]
        self.assertTrue(root_lines)
        for line in root_lines:
            self.assertNotIn("sudo -E", line)
            self.assertIn(self.CI_ROOT_ENV.strip(), line)
        check = workflow.split("name: Check that the root test process receives the integration variables", 1)
        self.assertEqual(len(check), 2, msg="hiányzik a root környezetet ellenőrző CI-lépés")
        check_step, after = check[1].split("- name:", 1)[0], check[1]
        self.assertIn(self.CI_ROOT_ENV.strip(), check_step)
        self.assertIn("sys.exit(", check_step)
        self.assertLess(after.index("python3 -I -c"), after.index(self.CI_INTEGRATION))

    def test_ci_integration_step_fails_on_any_skip_and_is_summarised(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        step = workflow.split("- name: Run loop-device integration tests as root", 1)[1].split("- name:", 1)[0]
        self.assertIn("set -o pipefail", step)
        self.assertIn(self.CI_INTEGRATION + ' 2>&1 | tee "$RUNNER_TEMP/integration-tests.log"', step)
        self.assertIn("skipped=", step)
        self.assertIn("exit 1", step)
        self.assertNotRegex(step, r"discover[^\n]*(-k|-p|--pattern)")
        summary = workflow.split("- name: Summarise loop-device integration tests", 1)
        self.assertEqual(len(summary), 2, msg="hiányzik az integrációs tesztek összegzése")
        summary_step = summary[1].split("- name:", 1)[0]
        self.assertIn("if: always()", summary_step)
        self.assertIn('tests/ci_test_summary.py "$RUNNER_TEMP/integration-tests.log"', summary_step)
        self.assertIn("--fail-on-skip", summary_step)
        unit_summary = workflow.split("- name: Summarise unit and offscreen GUI tests", 1)
        self.assertEqual(len(unit_summary), 2, msg="hiányzik az egységtesztek összegzése")
        self.assertIn('tests/ci_test_summary.py "$RUNNER_TEMP/unit-tests.log"', unit_summary[1].split("- name:", 1)[0])

    def test_ci_installs_ovmf_and_lists_its_firmware_files(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        install = workflow.split("- name: Install system and Python test dependencies", 1)[1].split("- name:", 1)[0]
        self.assertRegex(install, r"packages=\"[^\"]*\bovmf\b")
        self.assertRegex(install, r"packages=\"[^\"]*\bqemu-system-x86\b")
        listing = workflow.split("- name: Show the OVMF firmware chosen by the boot test and its package", 1)
        self.assertEqual(len(listing), 2)
        step = listing[1].split("- name:", 1)[0]
        # The same selection as the test, the owner of its files, and a
        # failure when nothing is found.
        self.assertIn("tests/integration/test_loop_windows_uefi_ovmf.py --print-firmware", step)
        self.assertIn('test -n "$chosen"', step)
        self.assertIn("dpkg -S $chosen", step)
        self.assertIn('dpkg -L "$owner"', step)
        self.assertLess(workflow.index("- name: Show the OVMF firmware chosen by the boot test and its package"),
                        workflow.index("- name: Run loop-device integration tests as root"))

    def test_ci_also_runs_the_unit_tests_with_the_qt_of_debian_13(self):
        # Seen on Debian 13 (PySide6 6.8.2.1): a call that newer PySide6
        # accepts raised TypeError in apply_style. A second job runs the same
        # unit test step with Debian 13's Python and PySide6, from PyPI as
        # published for that Python (no --ignore-requires-python).
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        jobs = workflow.split("\njobs:\n", 1)[1]
        main, debian = jobs.split("\n  unit-debian-13-qt:\n", 1)
        self.assertIn("name: Python and shell checks", main)
        self.assertNotIn("PySide6==", main)
        self.assertIn("name: Unit tests with the Qt of Debian 13 (Python 3.13, PySide6 6.8.2.1)", debian)
        self.assertIn('python-version: "3.13"', debian)
        self.assertIn("python -m pip install --disable-pip-version-check PySide6==6.8.2.1", debian)
        self.assertNotIn("--ignore-requires-python", workflow)
        self.assertRegex(debian, r"\n    timeout-minutes: \d+\n    steps:")
        self.assertIn('python -c "import PySide6, PySide6.QtCore as c; print(PySide6.__version__, c.qVersion())"',
                      debian)
        unit = debian.split("- name: Run unit and offscreen GUI tests", 1)[1].split("- name:", 1)[0]
        self.assertIn("QT_QPA_PLATFORM: offscreen", unit)
        self.assertIn("set -o pipefail", unit)
        self.assertIn('python -m unittest discover -s tests -v 2>&1 | tee "$RUNNER_TEMP/unit-tests.log"', unit)
        self.assertIn("skipped=", unit)
        self.assertIn("exit 1", unit)
        self.assertNotRegex(unit, r"discover[^\n]*(-k|-p|--pattern)")
        summary = debian.split("- name: Summarise unit and offscreen GUI tests", 1)[1].split("- name:", 1)[0]
        self.assertIn("if: always()", summary)
        self.assertIn('tests/ci_test_summary.py "$RUNNER_TEMP/unit-tests.log"', summary)
        packages = re.findall(r'packages="([^"]+)"', workflow)
        self.assertEqual(len(packages), 2)
        self.assertEqual(packages[0], packages[1], msg="the two jobs install the same system packages")
        self.assertIn('for family in "DejaVu Sans" "Noto Sans" "Adwaita Sans"; do', debian)
        self.assertNotIn("sudo env BMK_", debian)

    def test_ci_retries_package_installs_but_still_fails_closed(self):
        workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        self.assertRegex(workflow, r"\n    timeout-minutes: \d+\n    steps:")
        install = workflow.split("- name: Install system and Python test dependencies", 1)[1].split("- name:", 1)[0]
        self.assertIn("timeout-minutes:", install)
        self.assertIn("for attempt in 1 2 3; do", install)
        self.assertIn("sudo apt-get update && sudo apt-get install -y $packages", install)
        self.assertIn("exit 1", install)
        # A missing package must fail the step, never be skipped silently.
        self.assertNotIn("--fix-missing", workflow)
        self.assertNotIn("|| true", install)
        for package in ("grub-pc-bin", "grub2-common", "qemu-system-x86", "ntfs-3g", "p7zip-full"):
            self.assertIn(package, install)

    def test_integration_tests_are_opt_in_and_never_run_for_non_root(self):
        helper = (ROOT / "tests/integration/loop_helpers.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("BMK_INTEGRATION") != "1"', helper)
        self.assertIn("os.geteuid() != 0", helper)
        self.assertIn("unittest.SkipTest", helper)
        for program in ("losetup", "sfdisk", "wipefs", "mkfs.ext4", "mkfs.ntfs", "fatlabel"):
            self.assertIn(f'"{program}"', helper)

    def test_loop_stand_in_exists_only_in_the_test_helper(self):
        for name in ("worker.py", *gui_code_files()):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("BMK_INTEGRATION", text)
            self.assertNotIn('"loop"', text)


class NoVersionNumberInPythonFilesTests(unittest.TestCase):
    """INVARIANTS D8 / CLAUDE.md rule 13: no "0.x.y" anywhere in a .py file
    except version.py, in code, comments and docstrings alike.

    SingleVersionSourceTests only looks for the current version; this guard
    also catches older and future ones (a comment once named an old release).
    Longer number sequences such as 0.0.0.0 or 10.0.1.0 are not matched, but
    a version followed by a dot and a non-digit is (a file name such as
    docs/history/<version>.md, or a version at the end of a sentence): a
    comment once named a history file that the earlier boundary (no dot of
    any kind after the version) let through.
    """

    PATTERN = re.compile(r"(?<![\d.])v?0\.\d+\.\d+(?!\d|\.\d)")
    # Justified exceptions only: (path relative to the repository, exact
    # matched text, reason). The list may only shrink: MAX_EXCEPTIONS is the
    # length it had when the guard was added, and a stale entry fails.
    EXCEPTIONS: tuple[tuple[str, str, str], ...] = ()
    MAX_EXCEPTIONS = 0

    def found(self):
        hits = []
        for path in sorted(ROOT.rglob("*.py")):
            relative = path.relative_to(ROOT).as_posix()
            if relative == "version.py" or relative.startswith(".git/"):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                for match in self.PATTERN.finditer(line):
                    hits.append((relative, number, match.group(0)))
        return hits

    def test_no_version_number_outside_version_py(self):
        allowed = {(path, text) for path, text, _reason in self.EXCEPTIONS}
        offenders = [f"{path}:{line}: {text}" for path, line, text in self.found() if (path, text) not in allowed]
        self.assertEqual(
            offenders,
            [],
            msg="Verziószám egy .py fájlban a version.py-n kívül (INVARIANTS D8). Hivatkozz feladatszámra "
            "(pl. T3) vagy a CHANGELOG.md/docs/progress.md megfelelő részére; a verzióhoz kötött információ ott él. "
            "Kivétel csak indoklással, a gazda jóváhagyásával kerülhet az EXCEPTIONS listára.",
        )

    def test_exception_list_only_shrinks_and_has_no_stale_entry(self):
        self.assertLessEqual(len(self.EXCEPTIONS), self.MAX_EXCEPTIONS, msg="a kivétellista nem bővíthető")
        present = {(path, text) for path, _line, text in self.found()}
        for path, text, reason in self.EXCEPTIONS:
            self.assertTrue(reason.strip(), msg=f"indoklás nélküli kivétel: {path} {text}")
            self.assertIn((path, text), present, msg=f"elavult kivétel, töröld: {path} {text}")

    def test_pattern_boundaries(self):
        # Built from parts, so this file holds no version-like text itself.
        def v(*parts):
            return ".".join(parts)

        for text in (f"({v('0', '4', '0')} T3)", "v" + v("0", "3", "0"), v("0", "1", "2") + ";",
                     f"a {v('0', '8', '0')}-tól", "docs/history/" + v("0", "5", "0") + ".md",
                     v("0", "4", "0") + ".md):", "release " + v("0", "6", "0") + ".", v("0", "2", "1") + ".txt"):
            self.assertRegex(text, self.PATTERN)
        for text in (v("0", "0", "0", "0"), v("10", "0", "1", "0"), v("10", "3", "0"), v("192", "0", "2", "1"),
                     v("1", "0", "0"), v("0", "3"), "PySide6 " + v("6", "12", "0"),
                     v("0", "0", "0", "0") + ".md", "//" + v("10", "0", "0", "5") + "/Kozos", v("0", "1", "2", "3") + "."):
            self.assertNotRegex(text, self.PATTERN)


class GuiTestCoverageTests(unittest.TestCase):
    """T7: the theme, layout, contrast, pseudo-locale and message tests run in
    CI, offscreen, and cannot drop out silently."""

    WORKFLOW = ROOT / ".github/workflows/tests.yml"
    # Test classes that carry the GUI quality checks; renaming or removing
    # one must be a visible change here.
    REQUIRED_SUITES = {
        "test_theme": ("ContrastTests", "ClassificationTests", "ThemeControllerTests", "WindowThemeTests",
                       "FixedColourTests"),
        "test_layout": ("ResponsiveLayoutTests", "FontAndDpiTests", "MeasuredMinimumTests",
                        "TestFontRequirementTests", "StartSizeTests"),
        "test_i18n": ("TrSourceTests", "PseudoHelperTests", "PseudoLocaleLayoutTests"),
        "test_messages": ("MessageSourceTests", "EmitTests", "WriterMessageTests", "GuiIgnoresIdentifierTests"),
        "test_writer_fingerprint": ("WriterFingerprintTests", "CancellationBoundaryTests", "RawByteExactnessTests"),
        "test_desktop_polkit": (),
        "test_terminal_interrupt": ("TerminalInterruptTests", "TerminalInterruptPathTests"),
        "test_target_state": ("FailClosedTargetStateTests", "GuiTextIdentifierTests"),
    }

    def discovered(self):
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests"))
        found = set()

        def walk(item):
            if isinstance(item, unittest.TestSuite):
                for child in item:
                    walk(child)
            else:
                found.add((type(item).__module__, type(item).__name__))

        walk(suite)
        return found

    def test_required_gui_suites_are_discovered(self):
        found = self.discovered()
        failed_imports = sorted(name for module, name in found if module == "unittest.loader")
        self.assertEqual(failed_imports, [], msg="importálhatatlan tesztmodul")
        modules = {module for module, _name in found}
        for module, classes in self.REQUIRED_SUITES.items():
            self.assertIn(module, modules)
            for name in classes:
                self.assertIn((module, name), found, msg=f"hiányzó tesztosztály: {module}.{name}")

    def test_ci_runs_them_offscreen_and_fails_on_any_skip(self):
        workflow = self.WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("- name: Run unit and offscreen GUI tests", 1)[1].split("- name:", 1)[0]
        self.assertIn("QT_QPA_PLATFORM: offscreen", step)
        self.assertIn("set -o pipefail", step)
        self.assertIn('python -m unittest discover -s tests -v 2>&1 | tee "$RUNNER_TEMP/unit-tests.log"', step)
        self.assertIn("skipped=", step)
        self.assertIn("exit 1", step)
        self.assertNotRegex(step, r"discover[^\n]*(-k|-p|--pattern)")
        # The fonts are checked before the tests run.
        self.assertLess(workflow.index("- name: Check layout test fonts"),
                        workflow.index("- name: Run unit and offscreen GUI tests"))

    def test_every_test_module_is_described_in_testing_md(self):
        for guide in ("docs/TESTING.md", "docs/TESTING.hu.md"):
            testing = (ROOT / guide).read_text(encoding="utf-8")
            for path in sorted((ROOT / "tests").glob("test_*.py")) + sorted((ROOT / "tests/integration").glob("test_*.py")):
                self.assertTrue(path.name in testing, msg=f"{guide} nem írja le: {path.relative_to(ROOT)}")

    def test_installer_installs_every_local_gui_module_and_no_test_helper(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        local = {path.stem for path in ROOT.glob("*.py")}
        pending, needed = ["app"], set()
        while pending:
            module = pending.pop()
            if module in needed:
                continue
            needed.add(module)
            source = (ROOT / f"{module}.py").read_text(encoding="utf-8")
            pending.extend(set(re.findall(r"^(?:from|import) (\w+)", source, flags=re.MULTILINE)) & local)
        for module in sorted(needed - {"app"}):
            self.assertIn(f'"$SCRIPT_DIR/{module}.py" "$APP_DIR/{module}.py"', installer,
                          msg=f"az install.sh nem telepíti: {module}.py")
        # Test helpers stay in the source tree (INVARIANTS D7).
        self.assertNotIn("tests/", installer)
        for helper in ("pseudo_locale", "text_scan", "loop_helpers"):
            self.assertNotIn(helper, installer)


class DependencyDocumentationTests(unittest.TestCase):
    """T8: install.sh, both READMEs, CONTRIBUTING.md and docs/TESTING.md
    name the same runtime packages (INVARIANTS D5)."""

    def installed_packages(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        match = re.search(r"^pacman -S --needed (.+)$", installer, flags=re.MULTILINE)
        self.assertIsNotNone(match)
        return match.group(1).split()

    def test_readmes_list_exactly_the_installed_packages(self):
        packages = self.installed_packages()
        self.assertIn("pyside6", packages)
        for readme in ("README.md", "README.hu.md"):
            text = (ROOT / readme).read_text(encoding="utf-8")
            listed = re.findall(r"^- `([a-z0-9-]+)` — ", text, flags=re.MULTILINE)
            self.assertEqual(listed, packages, msg=readme)

    def test_contributing_and_testing_name_every_runtime_package(self):
        packages = self.installed_packages()
        for document in ("CONTRIBUTING.md", "CONTRIBUTING.hu.md", "docs/TESTING.md", "docs/TESTING.hu.md"):
            text = (ROOT / document).read_text(encoding="utf-8")
            for package in packages:
                self.assertIn(f"`{package}`", text, msg=f"{document}: hiányzik: {package}")

    # -- the dependency table in docs/TESTING (T4) ------------------------
    SUBSECTIONS = {"docs/TESTING.md": ("Dependencies", "Runtime", "Tests", "CI"),
                   "docs/TESTING.hu.md": ("Függőségek", "Futásidő", "Tesztek", "CI")}
    BASE_SYSTEM = {"systemd", "coreutils", "python"}

    def dependency_section(self, document):
        title = self.SUBSECTIONS[document][0]
        text = (ROOT / document).read_text(encoding="utf-8")
        self.assertIn(f"### {title}\n", text, msg=document)
        return text.split(f"### {title}\n", 1)[1].split("\n### ", 1)[0]

    def table(self, document, block):
        names = self.SUBSECTIONS[document]
        section = self.dependency_section(document)
        part = section.split(f"#### {names[block]}\n", 1)[1].split("\n#### ", 1)[0]
        rows = [line for line in part.splitlines() if line.startswith("| ") and not line.startswith("|---")]
        return [[re.findall(r"`([^`]+)`", cell) for cell in row.strip("|").split("|")] for row in rows[1:]]

    def code_programs(self):
        """Programs the code requires: require_programs, WINDOWS_BIOS_PROGRAMS,
        GRUB, pkexec for the GUI and the interpreter."""
        import ast

        tree = ast.parse((ROOT / "worker.py").read_text(encoding="utf-8"))
        programs = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "require_programs":
                programs.update(n.value for n in ast.walk(node.args[0])
                                if isinstance(n, ast.Constant) and isinstance(n.value, str))
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "WINDOWS_BIOS_PROGRAMS" for t in node.targets):
                programs.update(n.value for n in ast.walk(node.value) if isinstance(n, ast.Constant))
        self.assertIn('"/usr/bin/pkexec"', (ROOT / "bmk_gui/operation_controller.py").read_text(encoding="utf-8"))
        self.assertIn('"grub-install"', (ROOT / "ui_helpers.py").read_text(encoding="utf-8"))
        return programs | {"grub-install", "pkexec", "python3", "mount -t ntfs-3g"}

    def test_runtime_table_covers_every_program_the_code_requires(self):
        listed = {program for row in self.table("docs/TESTING.md", 1) for program in row[0]}
        self.assertEqual(self.code_programs() - listed, set())

    def test_runtime_table_packages_are_the_installer_s_plus_the_base_system(self):
        rows = self.table("docs/TESTING.md", 1)
        installed = {row[1][0] for row in rows if row[2] == ["install.sh"]}
        base = {row[1][0] for row in rows if row[2] == []}
        self.assertEqual(installed, set(self.installed_packages()))
        self.assertEqual(base, self.BASE_SYSTEM)

    def test_ci_block_is_the_workflow_s_package_list(self):
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        packages = re.search(r'packages="([^"]+)"', workflow).group(1).split()
        for document in self.SUBSECTIONS:
            with self.subTest(document=document):
                block = self.dependency_section(document).split("```text\n", 1)[1].split("```", 1)[0]
                self.assertEqual(block.split(), packages)
                ubuntu = {name for row in self.table(document, 2) for name in row[2]}
                self.assertEqual(set(packages) - {"PySide6"} - ubuntu, set(),
                                 msg="CI-csomag a teszttáblázat Ubuntu-oszlopa nélkül")

    def test_dependency_tables_match_in_both_languages(self):
        for block in (1, 2):
            english = [[cell for cell in row if cell] for row in self.table("docs/TESTING.md", block)]
            hungarian = [[cell for cell in row if cell] for row in self.table("docs/TESTING.hu.md", block)]
            self.assertEqual(english, hungarian, msg=f"blokk {block}")

    def test_contributing_names_every_test_package(self):
        packages = {name for row in self.table("docs/TESTING.md", 2) for name in row[1]}
        for document in ("CONTRIBUTING.md", "CONTRIBUTING.hu.md"):
            text = (ROOT / document).read_text(encoding="utf-8")
            for package in sorted(packages):
                self.assertIn(f"`{package}`", text, msg=f"{document}: hiányzik: {package}")

    def test_manual_check_tools_are_not_dependencies(self):
        for name in ("install.sh", ".github/workflows/tests.yml", "README.md", "README.hu.md",
                     "CONTRIBUTING.md", "CONTRIBUTING.hu.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for tool in ("mtools", "sbsigntools"):
                self.assertNotIn(tool, text, msg=name)
        for document in self.SUBSECTIONS:
            for block in (1, 2):
                cells = {name for row in self.table(document, block) for cell in row for name in cell}
                self.assertEqual(cells & {"mtools", "sbsigntools"}, set())

    def test_readmes_and_contributing_link_the_table(self):
        for name, target in (("README.md", "docs/TESTING.md#dependencies"),
                             ("README.hu.md", "docs/TESTING.hu.md#függőségek"),
                             ("CONTRIBUTING.md", "docs/TESTING.md#dependencies"),
                             ("CONTRIBUTING.hu.md", "docs/TESTING.hu.md#függőségek")):
            self.assertIn(f"]({target})", (ROOT / name).read_text(encoding="utf-8"), msg=name)

    def test_wimlib_is_not_a_dependency(self):
        # Removed together with the WIM splitting (see CHANGELOG.md); CONTRIBUTING.md says so.
        for name in ("install.sh", "README.md", "README.hu.md", "docs/TESTING.md", "docs/TESTING.hu.md"):
            self.assertNotIn("wimlib", (ROOT / name).read_text(encoding="utf-8"), msg=name)
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertEqual(contributing.count("wimlib"), 1)
        self.assertIn("`wimlib` is not used", contributing)
        contributing_hu = (ROOT / "CONTRIBUTING.hu.md").read_text(encoding="utf-8")
        self.assertEqual(contributing_hu.count("wimlib"), 1)
        self.assertIn("óta nincs használatban (nincs WIM-darabolás)", contributing_hu)
        for name in ("worker.py", *gui_code_files(), "iso_utils.py"):
            self.assertNotIn("wimlib", (ROOT / name).read_text(encoding="utf-8"))


class LegacyBiosPackagingTests(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding="utf-8")

    def test_installer_installs_the_grub_package(self):
        pacman_lines = [line.split() for line in self.read("install.sh").splitlines() if line.startswith("pacman -S ")]
        self.assertEqual(len(pacman_lines), 1)
        self.assertIn("grub", pacman_lines[0])
        # The installer must never run GRUB against the host itself.
        for line in self.read("install.sh").splitlines():
            if line.lstrip().startswith(("printf", "echo", "#")):
                continue
            self.assertNotRegex(line, r"\b(grub-install|grub-mkconfig|efibootmgr)\b", msg=line)

    def test_installer_is_stored_as_executable(self):
        if not (ROOT / ".git").exists() or shutil.which("git") is None:
            self.skipTest("nem git munkapéldány")
        result = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--stage", "install.sh"],
            capture_output=True, text=True, check=True,
        )
        self.assertTrue(result.stdout.startswith("100755 "), msg=result.stdout)

    def test_uninstaller_is_stored_as_executable(self):
        # T1: it used to be 100644, so ./uninstall.sh did not run.
        if not (ROOT / ".git").exists() or shutil.which("git") is None:
            self.skipTest("nem git munkapéldány")
        result = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--stage", "uninstall.sh"],
            capture_output=True, text=True, check=True,
        )
        self.assertTrue(result.stdout.startswith("100755 "), msg=result.stdout)

    def test_readmes_describe_the_uninstall_and_the_kept_packages(self):
        sections = {"README.md": "## Uninstall", "README.hu.md": "## Eltávolítás"}
        for readme, heading in sections.items():
            with self.subTest(readme=readme):
                text = self.read(readme)
                self.assertIn(heading + "\n", text)
                section = text.split(heading, 1)[1].split("\n## ", 1)[0]
                for needle in ("./uninstall.sh", "bash uninstall.sh", "~/.config/BootMediaKit",
                               "sudo pacman -D --asdeps 7zip", "pacman -Qdtq"):
                    self.assertIn(needle, section)
                self.assertIn("pacman -D --asexplicit", text.split(heading, 1)[0])

    def test_installer_marks_the_installed_packages_explicit(self):
        lines = self.read("install.sh").splitlines()
        install = [index for index, line in enumerate(lines) if line.startswith("pacman -S --needed ")]
        explicit = [index for index, line in enumerate(lines) if line.startswith("pacman -D -q --asexplicit ")]
        self.assertEqual((len(install), len(explicit)), (1, 1))
        self.assertLess(install[0], explicit[0])
        self.assertEqual(
            lines[install[0]].split()[3:], lines[explicit[0]].split()[4:],
            msg="a --asexplicit listának a telepített csomaglistával kell egyeznie",
        )

    def test_readmes_list_grub_with_the_host_boot_loader_note(self):
        english = self.read("README.md")
        hungarian = self.read("README.hu.md")
        self.assertIn("- `grub` — `grub-install` and the i386-pc modules", english)
        self.assertIn("does **not** change your computer's own boot loader", english)
        self.assertIn("runs `grub-install` exclusively on the selected USB drive", english)
        self.assertIn("- `grub` — a `grub-install` és az i386-pc modulok", hungarian)
        self.assertIn("**nem** módosítja a gép saját rendszerbetöltőjét", hungarian)
        self.assertIn("kizárólag a kiválasztott pendrive-ra futtatja", hungarian)

    def test_readmes_document_the_legacy_mode_and_its_limits(self):
        english = self.read("README.md")
        hungarian = self.read("README.hu.md")
        self.assertIn("## Windows Legacy BIOS/MBR workflow", english)
        self.assertIn("## Windows Legacy BIOS/MBR – hogyan működik?", hungarian)
        for text in (english, hungarian):
            self.assertIn("Legacy BIOS (MBR)", text)
            self.assertIn("ntldr /bootmgr", text)
            self.assertIn("--target=i386-pc", text)
        self.assertIn("It does **not** boot on UEFI firmware without an NTFS driver", english)
        self.assertIn("whose UEFI firmware reads NTFS it may also start in UEFI mode", english)
        self.assertIn("NTFS-driver nélküli UEFI firmware-en (például a QEMU OVMF-en) **nem** indul", hungarian)
        self.assertIn("amelynek UEFI firmware-e olvassa az NTFS-t, UEFI módban is elindulhat", hungarian)
        self.assertNotIn("it does **not** boot in UEFI mode", english)
        self.assertNotIn("Windows target: **UEFI x64 only**", english)
        self.assertNotIn("Windows Legacy BIOS/CSM, Windows To Go", english)
        self.assertNotIn("Windows Legacy BIOS/CSM, Windows To Go", hungarian)


class SafetyDocumentationTests(unittest.TestCase):
    def test_both_readmes_document_the_partially_written_state(self):
        english = (ROOT / "README.md").read_text(encoding="utf-8")
        hungarian = (ROOT / "README.hu.md").read_text(encoding="utf-8")
        self.assertIn("may be left partially written", english)
        self.assertIn("részlegesen írt állapotban maradhat", hungarian)


class ProjectRuleDocumentTests(unittest.TestCase):
    DOCUMENTS = (
        "docs/INVARIANTS.md",
        "docs/LESSONS.md",
        "docs/REGRESSION_CHECKLIST.md",
    )

    def test_rule_documents_exist_and_are_not_empty(self):
        for relative in self.DOCUMENTS:
            path = ROOT / relative
            self.assertTrue(path.is_file(), msg=f"hiányzik: {relative}")
            self.assertTrue(path.read_text(encoding="utf-8").strip(), msg=f"üres: {relative}")

    def test_contributing_and_readmes_link_the_rule_documents(self):
        for document in ("CONTRIBUTING.md", "CONTRIBUTING.hu.md", "README.md", "README.hu.md"):
            text = (ROOT / document).read_text(encoding="utf-8")
            for relative in self.DOCUMENTS:
                self.assertIn(f"({relative})", text, msg=f"{document} nem hivatkozik rá: {relative}")

    def test_invariants_keep_the_frozen_writer_rules(self):
        text = (ROOT / "docs/INVARIANTS.md").read_text(encoding="utf-8")
        for writer in ("write_raw()", "write_windows_uefi()", "write_windows_bios()"):
            self.assertIn(writer, text)
        self.assertIn("wipefs --all --force", text)
        self.assertIn("130-as kilépési kóddal", text)


MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def markdown_lines_outside_code(text: str) -> list[str]:
    """The lines of a Markdown text outside fenced code blocks."""
    lines, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            lines.append(line)
    return lines


def github_heading_anchors(text: str) -> set[str]:
    """Anchors GitHub generates for the headings of a Markdown text: lower
    case, punctuation removed (letters with accents stay), spaces become
    hyphens; a repeated heading gets -1, -2, ..."""
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    for line in markdown_lines_outside_code(text):
        match = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line)
        if not match:
            continue
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", match.group(1))
        slug = re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return anchors


def broken_markdown_links(path: Path) -> list[str]:
    """Relative links and anchors in a Markdown file that do not resolve.
    External links (any URI scheme, e.g. https) are not checked, so this
    needs no network."""
    text = path.read_text(encoding="utf-8")
    broken = []
    for line in markdown_lines_outside_code(text):
        for target in MARKDOWN_LINK.findall(line):
            if URI_SCHEME.match(target):
                continue
            file_part, _, anchor = target.partition("#")
            linked = (path.parent / file_part) if file_part else path
            if not linked.exists():
                broken.append(target)
                continue
            if anchor and linked.is_file() and linked.suffix == ".md":
                if anchor not in github_heading_anchors(linked.read_text(encoding="utf-8")):
                    broken.append(target)
    return broken


class RoadmapDocumentTests(unittest.TestCase):
    """The public ROADMAP.md, the internal docs/progress.md and the closed
    release sections in docs/history/ (document reorganisation; the old
    ROADMAP.md became docs/progress.md)."""

    def markdown_files(self) -> list[Path]:
        return sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").rglob("*.md"))

    def history_files(self) -> list[Path]:
        return sorted((ROOT / "docs" / "history").glob("*.md"))

    def test_roadmap_progress_and_history_exist(self):
        for relative in ("ROADMAP.md", "ROADMAP.hu.md", "docs/progress.md"):
            path = ROOT / relative
            self.assertTrue(path.is_file(), msg=f"hiányzik: {relative}")
            self.assertTrue(path.read_text(encoding="utf-8").strip(), msg=f"üres: {relative}")
        history = self.history_files()
        self.assertTrue(history, msg="a docs/history/ üres vagy hiányzik")
        for path in history:
            self.assertTrue(path.read_text(encoding="utf-8").strip(), msg=f"üres: {path.relative_to(ROOT)}")

    def test_history_files_are_released_versions(self):
        # Version numbers are not written into .py files (INVARIANTS D8); the
        # released versions come from the CHANGELOG headings instead.
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        released = set(re.findall(r"(?m)^## (\d+\.\d+\.\d+) — \d{4}-\d{2}-\d{2}$", changelog))
        self.assertTrue(released)
        for path in self.history_files():
            self.assertIn(path.stem, released, msg=f"nem kiadott verzió: {path.relative_to(ROOT)}")

    def test_roadmap_and_progress_name_no_file_outside_the_repository(self):
        # The per-version work descriptions (roadmap/<version>.md) are not in
        # the repository; a reader of these documents must not meet a dead
        # reference.
        for relative in ("ROADMAP.md", "ROADMAP.hu.md", "docs/progress.md"):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertNotIn("roadmap/", text, msg=f"{relative} a repón kívüli roadmap/ fájlra hivatkozik")

    def test_roadmap_links_progress_history_and_changelog(self):
        text = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        for target in ("(docs/progress.md)", "(docs/history/)", "(CHANGELOG.md)", "(CONTRIBUTING.md)"):
            self.assertIn(target, text)
        text_hu = (ROOT / "ROADMAP.hu.md").read_text(encoding="utf-8")
        for target in ("(docs/progress.md)", "(docs/history/)", "(CHANGELOG.md)", "(CONTRIBUTING.hu.md)"):
            self.assertIn(target, text_hu)

    def test_relative_markdown_links_and_anchors_resolve(self):
        files = self.markdown_files()
        for required in ("ROADMAP.md", "docs/progress.md", "CHANGELOG.md", "README.md"):
            self.assertIn(ROOT / required, files)
        for path in self.history_files():
            self.assertIn(path, files)
        for path in files:
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertEqual(broken_markdown_links(path), [], msg="érvénytelen relatív hivatkozás vagy horgony")

    def test_link_check_finds_broken_links_and_anchors(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "sub").mkdir()
            (base / "sub" / "other.md").write_text("# Címsor – ékezettel?\n\n## Kettő\n## Kettő\n", encoding="utf-8")
            page = base / "page.md"
            page.write_text(
                "# Saját\n"
                "[ok](sub/other.md) [ok](sub/other.md#címsor--ékezettel) [ok](sub/other.md#kettő-1) "
                "[ok](#saját) [ok](sub/) [ext](https://example.invalid/nothing)\n"
                "[rossz](missing.md) [rossz](sub/other.md#nincs) [rossz](#nincs-ilyen)\n"
                "```\n[kódban](not-checked.md)\n# nem címsor\n```\n",
                encoding="utf-8",
            )
            self.assertEqual(
                broken_markdown_links(page),
                ["missing.md", "sub/other.md#nincs", "#nincs-ilyen"],
            )



def markdown_structure(text: str) -> tuple[list[int], list[str], list[str]]:
    """Heading levels, fenced code block contents and relative link targets
    (file part only, without anchors and external links) of a Markdown text."""
    levels, blocks, links, fenced, block = [], [], [], False, []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            if fenced:
                blocks.append("\n".join(block))
                block = []
            fenced = not fenced
            continue
        if fenced:
            block.append(line)
            continue
        heading = re.match(r"^(#{1,6})\s", line)
        if heading:
            levels.append(len(heading.group(1)))
        for target in MARKDOWN_LINK.findall(line):
            if URI_SCHEME.match(target) or target.startswith("#"):
                continue
            links.append(target.partition("#")[0])
    return levels, blocks, links


class BilingualDocumentTests(unittest.TestCase):
    """User and contributor documents exist in English (the original name)
    and Hungarian (".hu.md") with the same structure (CONTRIBUTING.md,
    "Maintainer documents")."""

    PAIRS = (
        ("README.md", "README.hu.md"),
        ("CONTRIBUTING.md", "CONTRIBUTING.hu.md"),
        ("ROADMAP.md", "ROADMAP.hu.md"),
        ("docs/TESTING.md", "docs/TESTING.hu.md"),
    )

    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_both_language_versions_exist(self):
        for english, hungarian in self.PAIRS:
            for relative in (english, hungarian):
                self.assertTrue((ROOT / relative).is_file(), msg=f"hiányzik: {relative}")

    def test_each_version_starts_with_a_language_line(self):
        for english, hungarian in self.PAIRS:
            en_name, hu_name = Path(english).name, Path(hungarian).name
            self.assertEqual(self.read(english).splitlines()[0], f"English | [Magyar]({hu_name})", msg=english)
            self.assertEqual(self.read(hungarian).splitlines()[0], f"[English]({en_name}) | Magyar", msg=hungarian)

    def test_headings_code_blocks_and_link_targets_match(self):
        for english, hungarian in self.PAIRS:
            with self.subTest(pair=english):
                en_levels, en_blocks, en_links = markdown_structure(self.read(english))
                hu_levels, hu_blocks, hu_links = markdown_structure(self.read(hungarian))
                self.assertEqual(en_levels, hu_levels, msg="a fejlécek száma vagy szintje eltér")
                self.assertEqual(en_blocks, hu_blocks, msg="a kódblokkok eltérnek")
                self.assertEqual(
                    sorted(link.replace(".hu.md", ".md") for link in en_links),
                    sorted(link.replace(".hu.md", ".md") for link in hu_links),
                    msg="a relatív hivatkozások célpontjai eltérnek (a .hu jelzőt figyelmen kívül hagyva)",
                )

    def test_hungarian_versions_link_the_hungarian_pairs(self):
        english_documents = {(ROOT / english).resolve() for english, _ in self.PAIRS}
        for _, hungarian in self.PAIRS:
            path = ROOT / hungarian
            body = "\n".join(self.read(hungarian).splitlines()[1:])  # without the language line
            for link in markdown_structure(body)[2]:
                target = (path.parent / link).resolve()
                self.assertNotIn(target, english_documents, msg=f"{hungarian}: a magyar pár helyett az angolra mutat: {link}")

    def test_link_check_covers_the_hungarian_versions(self):
        files = RoadmapDocumentTests().markdown_files()
        for _, hungarian in self.PAIRS:
            self.assertIn(ROOT / hungarian, files)

if __name__ == "__main__":
    unittest.main()
