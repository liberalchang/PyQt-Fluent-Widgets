# coding:utf-8
"""Unit tests for Gallery standalone/installer packaging script consistency."""

from __future__ import annotations

import ast
from pathlib import Path
import re
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGING_DIR = REPO_ROOT / "packaging"
if str(PACKAGING_DIR) not in sys.path:
    sys.path.insert(0, str(PACKAGING_DIR))

import build_gallery_installer as bgi  # noqa: E402


def _read_static_version(version_file: Path) -> str:
    tree = ast.parse(version_file.read_text(encoding="utf-8"), filename=str(version_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__version__":
                    value = ast.literal_eval(node.value)
                    if isinstance(value, str):
                        return value.strip()
    raise AssertionError(f"__version__ not found in {version_file}")


class TestGalleryPackagingConfig(unittest.TestCase):
    def test_version_alignment_with_package_and_iss_defaults(self):
        pkg_version = _read_static_version(REPO_ROOT / "fluentkit" / "_version.py")
        self.assertEqual(bgi.APP_DISPLAY_VERSION, pkg_version)

        iss_text = (PACKAGING_DIR / "installer" / "gallery.iss").read_text(encoding="utf-8")
        m_disp = re.search(r'#define\s+MyAppDisplayVersion\s+"([^"]+)"', iss_text)
        m_num = re.search(r'#define\s+MyAppNumericVersion\s+"([^"]+)"', iss_text)
        m_base = re.search(r'#define\s+MyOutputBaseFilename\s+"([^"]+)"', iss_text)
        self.assertIsNotNone(m_disp)
        self.assertIsNotNone(m_num)
        self.assertIsNotNone(m_base)
        self.assertEqual(m_disp.group(1), pkg_version)
        self.assertEqual(m_num.group(1), bgi.APP_NUMERIC_VERSION)
        self.assertIn(pkg_version, m_base.group(1))

    def test_exe_and_installer_use_new_liber_gallery_icon(self):
        expected_icon = REPO_ROOT / "examples" / "liber_gallery" / "assets" / "gallery_icon.ico"
        self.assertEqual(bgi.ICON_FILE, expected_icon)
        self.assertTrue(expected_icon.is_file())
        data = expected_icon.read_bytes()
        self.assertEqual(data[:4], b"\x00\x00\x01\x00")
        count = int.from_bytes(data[4:6], "little")
        self.assertGreaterEqual(count, 7)
        widths = [data[6 + i * 16] for i in range(count)]
        self.assertIn(0, widths, "ICO should include a 256px entry")
        iss_text = (PACKAGING_DIR / "installer" / "gallery.iss").read_text(encoding="utf-8")
        self.assertIn("gallery_icon.ico", iss_text)
        self.assertNotIn(r"assets\gallery.ico", iss_text)
        entry_src = (PACKAGING_DIR / "gallery_entry.py").read_text(encoding="utf-8")
        self.assertIn("icon = liber_gallery_icon()", entry_src)
        self.assertNotIn("icon = official_logo_icon()", entry_src)

    def test_copied_example_subdirs_cover_all_gallery_imports(self):
        imported_subdirs = set()
        for py_file in (REPO_ROOT / "examples" / "liber_gallery").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("examples."):
                    parts = node.module.split(".")
                    if len(parts) >= 2:
                        imported_subdirs.add(parts[1])
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith("examples."):
                            parts = alias.name.split(".")
                            if len(parts) >= 2:
                                imported_subdirs.add(parts[1])

        self.assertIn("app_workflows", imported_subdirs)
        missing = sorted(imported_subdirs - set(bgi._COPIED_EXAMPLE_SUBDIRS))
        self.assertEqual(
            missing,
            [],
            f"examples subdirectories imported by liber_gallery but missing from packaging copy list: {missing}",
        )

    def test_required_stdlib_modules_include_runtime_m28_and_winreg(self):
        mods = set(bgi._REQUIRED_STDLIB_MODULES)
        self.assertIn("statistics", mods)
        self.assertIn("winreg", mods)
        self.assertIn("concurrent.futures", mods)

    def test_uninstall_delete_forbids_recursive_directory_removal(self):
        iss_text = (PACKAGING_DIR / "installer" / "gallery.iss").read_text(encoding="utf-8")
        section_match = re.search(
            r"(?ims)^\[UninstallDelete\]\s*\r?\n(.*?)(?=^\[|\Z)",
            iss_text,
        )
        self.assertIsNotNone(section_match, "Expected [UninstallDelete] section in gallery.iss")
        entries = [
            line.strip()
            for line in section_match.group(1).splitlines()
            if line.strip() and not line.strip().startswith(";")
        ]
        self.assertTrue(entries, "Expected safe dirifempty entries in [UninstallDelete]")
        for line in entries:
            lowered = line.lower()
            self.assertNotIn(
                "filesandordirs",
                lowered,
                f"Recursive filesandordirs deletion is forbidden in [UninstallDelete]: {line}",
            )
            self.assertTrue(
                lowered.startswith("type: dirifempty;"),
                f"[UninstallDelete] must only use dirifempty to preserve user files: {line}",
            )

        protected_dirs = (
            "examples",
            "packaging",
            "fluentkit",
            "framelesskit",
            *tuple(p for p in bgi._COPIED_RUNTIME_PACKAGES if not p.endswith(".py")),
        )
        joined = "\n".join(entries).lower()
        for name in protected_dirs:
            self.assertNotIn(
                f'name: "{{app}}\\{name.lower()}"',
                joined,
                f"[UninstallDelete] must not target package/user directory {{app}}\\{name}",
            )

    def test_gallery_entry_disables_bytecode_before_app_imports(self):
        entry_path = PACKAGING_DIR / "gallery_entry.py"
        source = entry_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(entry_path))

        dont_write_line = None
        env_set_line = None
        first_non_stdlib_import_line = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (
                        isinstance(target, ast.Attribute)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == "sys"
                        and target.attr == "dont_write_bytecode"
                        and isinstance(node.value, ast.Constant)
                        and node.value.value is True
                    ):
                        dont_write_line = node.lineno
            elif (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Attribute)
                and node.value.func.attr == "setdefault"
                and len(node.value.args) == 2
                and isinstance(node.value.args[0], ast.Constant)
                and node.value.args[0].value == "PYTHONDONTWRITEBYTECODE"
                and isinstance(node.value.args[1], ast.Constant)
                and node.value.args[1].value == "1"
            ):
                env_set_line = node.lineno
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                mod_name = ""
                if isinstance(node, ast.ImportFrom) and node.module:
                    mod_name = node.module.split(".")[0]
                elif isinstance(node, ast.Import) and node.names:
                    mod_name = node.names[0].name.split(".")[0]
                if mod_name in ("fluentkit", "examples", "PySide6", "shiboken6"):
                    if first_non_stdlib_import_line is None:
                        first_non_stdlib_import_line = node.lineno

        self.assertIsNotNone(dont_write_line, "gallery_entry.py must set sys.dont_write_bytecode = True at module top")
        self.assertIsNotNone(env_set_line, "gallery_entry.py must set PYTHONDONTWRITEBYTECODE=1 at module top")
        if first_non_stdlib_import_line is not None:
            self.assertLess(dont_write_line, first_non_stdlib_import_line)
            self.assertLess(env_set_line, first_non_stdlib_import_line)

    def test_verify_dist_layout_detects_missing_m28_m22_and_m14_assets(self):
        with tempfile.TemporaryDirectory(prefix="qfw_pkg_layout_") as tmp:
            dist = Path(tmp)
            required_files = [
                dist / bgi.EXE_NAME,
                dist / "fluentkit" / "_version.py",
                dist / "fluentkit" / "components" / "data_workspace" / "remote_selector.py",
                dist / "fluentkit" / "components" / "data_workspace" / "_remote_selector_views.py",
                dist / "fluentkit" / "components" / "data_workspace" / "async_wizard.py",
                dist / "framelesskit" / "__init__.py",
                dist / "framelesskit" / "titlebar" / "__init__.py",
                dist / "framelesskit" / "windows" / "backdrop.py",
                dist / "framelesskit" / "windows" / "window_effect.py",
                dist / "framelesskit" / "_rc" / "resource.py",
                dist / "numpy" / "__init__.py",
                dist / "scipy" / "__init__.py",
                dist / "PIL" / "__init__.py",
                dist / "vispy" / "__init__.py",
                dist / "examples" / "liber_gallery" / "gallery_window.py",
                dist / "examples" / "gallery" / "app" / "common" / "resource.py",
                dist / "examples" / "app_workflows" / "remote_selector_app.py",
                dist / "examples" / "app_workflows" / "async_form_wizard_app.py",
                dist / "examples" / "app_workflows" / "filter_batch_edit_app.py",
                dist / "examples" / "app_workflows" / "drop_import_pipeline_app.py",
                dist / "examples" / "data_workspace" / "m14_data_workspace_demo.py",
                dist / "examples" / "workspace" / "m14_workspace_demo.py",
                dist / "PySide6" / "QtWebEngineProcess.exe",
            ]
            for f in required_files:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("", encoding="utf-8")
            (dist / "fluentkit" / "_rc" / "html").mkdir(parents=True, exist_ok=True)
            (dist / "PySide6" / "resources").mkdir(parents=True, exist_ok=True)

            self.assertEqual(bgi.verify_dist_layout(dist), [])

            for rel in (
                "fluentkit/components/data_workspace/_remote_selector_views.py",
                "framelesskit/__init__.py",
                "framelesskit/windows/backdrop.py",
                "examples/app_workflows/remote_selector_app.py",
                "examples/app_workflows/async_form_wizard_app.py",
                "examples/app_workflows/filter_batch_edit_app.py",
                "examples/app_workflows/drop_import_pipeline_app.py",
                "examples/data_workspace/m14_data_workspace_demo.py",
                "examples/workspace/m14_workspace_demo.py",
            ):
                target = dist / rel
                target.unlink()
                missing = bgi.verify_dist_layout(dist)
                self.assertTrue(
                    any(target.name in m for m in missing),
                    f"Expected missing report for {rel}, got {missing}",
                )
                target.write_text("", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
