# coding:utf-8
"""Regression tests for packaging isolation, wheel identity audits, QConfig migration, and locale fallback."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QFile, QLocale
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from fluentkit.common.config import QConfig, Theme, WindowEffect
from fluentkit.common.translator import FluentTranslator
from scripts import (
    build_and_verify_wheel as wheel_tool,
    check_resources as res_tool,
    verify_m29_release_candidate as rc_tool,
)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


installer_tool = _load_module(
    "local_build_gallery_installer",
    REPO_ROOT / "packaging" / "build_gallery_installer.py",
)


def _load_setup_module():
    captured = {}
    spec = importlib.util.spec_from_file_location("local_setup_under_test", REPO_ROOT / "setup.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    with mock.patch("setuptools.setup", side_effect=lambda **kw: captured.update(kw)):
        spec.loader.exec_module(mod)
    return mod, captured


def _create_wheel(
    dest: Path,
    version: str,
    *,
    dist_info_dir: str | None = None,
    meta_name: str = "PySide6-Fluent-Kit",
    extra_entries: list[tuple[str, str]] | None = None,
    include_dir_entries: bool = False,
) -> Path:
    info_dir = dist_info_dir or f"PySide6_Fluent_Kit-{version}.dist-info"
    metadata = "\n".join([
        "Metadata-Version: 2.1",
        f"Name: {meta_name}",
        f"Version: {version}",
        "Requires-Python: >=3.9",
        "Requires-Dist: PySide6>=6.5.0",
        "Requires-Dist: PySide6-Frameless-Kit==1.0.1",
        "Requires-Dist: darkdetect",
    ]) + "\n"
    with zipfile.ZipFile(dest, "w") as zf:
        if include_dir_entries:
            zf.writestr("fluentkit/", b"")
            zf.writestr("fluentkit/components/", b"")
            zf.writestr(f"{info_dir}/", b"")
        zf.writestr(f"{info_dir}/METADATA", metadata)
        zf.writestr("fluentkit/__init__.py", "")
        zf.writestr("fluentkit/_version.py", f'__version__ = "{version}"\n')
        zf.writestr("fluentkit/py.typed", "")
        zf.writestr("fluentkit/_rc/resource.py", "")
        zf.writestr("fluentkit/hybrid/resource_qml.py", "")
        for subpkg in rc_tool.M27_SUBPACKAGES:
            zf.writestr(f"{subpkg}/__init__.py", "")
        for mod in rc_tool.M28_MODULES:
            zf.writestr(mod, "")
        for idx in range(31):
            zf.writestr(f"fluentkit/components/chat_web/web/f{idx}.js", "")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for entry_name, entry_data in extra_entries or ():
                zf.writestr(entry_name, entry_data)
    return dest


def _copy_minimal_build_inputs(src_root: Path, dst_root: Path) -> None:
    """Copy only minimal package build inputs so wheel-isolation tests stay fast and clean."""
    dst_root.mkdir(parents=True, exist_ok=True)
    for fname in ("setup.py", "LICENSE", "README.md"):
        shutil.copy2(src_root / fname, dst_root / fname)
    shutil.copytree(
        src_root / "fluentkit",
        dst_root / "fluentkit",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )


class TestWheelAuditsAndDirtyCacheIsolation(unittest.TestCase):
    """Ensure all wheel auditors validate orig_filename strictly and setup.py isolates builds."""

    def setUp(self) -> None:
        self.version = wheel_tool.read_static_version()
        self.chat_web_files = [f"web/f{i}.js" for i in range(31)]
        self.setup_mod, _ = _load_setup_module()

    def test_all_auditors_accept_valid_canonical_mixed_case_and_dir_entries(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_audit_ok_") as tmp:
            tmp_path = Path(tmp)
            for label, dist_dir, with_dirs in (
                ("lower", f"pyside6_fluent_kit-{self.version}.dist-info", False),
                ("mixed", f"PySide6_Fluent_Kit-{self.version}.dist-info", False),
                ("with_dirs", f"PySide6_Fluent_Kit-{self.version}.dist-info", True),
            ):
                whl = _create_wheel(
                    tmp_path / f"{label}.whl",
                    self.version,
                    dist_info_dir=dist_dir,
                    include_dir_entries=with_dirs,
                )
                r1 = wheel_tool.inspect_wheel(whl, expected_version=self.version)
                r2 = rc_tool.inspect_wheel_artifact(whl, expected_version=self.version)
                r3 = res_tool.check_wheel_resources(whl, self.chat_web_files)
                self.assertTrue(r1["ok"], f"{label} build_and_verify: {r1}")
                self.assertTrue(r1["allowlist_ok"])
                self.assertTrue(r2["ok"], f"{label} m29: {r2}")
                self.assertTrue(r2["allowlistOk"])
                self.assertTrue(r3["ok"], f"{label} check_resources: {r3}")
                self.assertTrue(r3["allowlist_ok"])
                self.setup_mod._verify_built_wheel_archive(whl, "PySide6-Fluent-Kit", self.version)

    def test_all_auditors_reject_polluted_invalid_and_real_backslash_wheels(self) -> None:
        cases = [
            ("legacy_qfw", {"extra_entries": [("qfluentwidgets/__init__.py", "# stale\n")]}),
            ("legacy_qflw", {"extra_entries": [("qframelesswindow_liber/__init__.py", "# stale\n")]}),
            ("stray_root_file", {"extra_entries": [("stray.py", "x = 1\n")]}),
            ("bare_root_fluentkit_file", {"extra_entries": [("fluentkit", "not a dir")]}),
            ("double_slash", {"extra_entries": [("fluentkit//bad.py", "x = 1\n")]}),
            ("dot_segment", {"extra_entries": [("fluentkit/./bad.py", "x = 1\n")]}),
            ("duplicate_member", {"extra_entries": [("fluentkit/_version.py", '__version__ = "0.0.0"\n')]}),
            ("wrong_dist_info", {"dist_info_dir": f"other_pkg-{self.version}.dist-info"}),
            ("multi_dist_info", {"extra_entries": [(f"other-{self.version}.dist-info/METADATA", "Name: other\n")]}),
            ("wrong_meta_name", {"meta_name": "PySide6-Fluent-Widgets"}),
            ("path_traversal", {"extra_entries": [("../evil.py", "bad\n")]}),
            ("abs_path", {"extra_entries": [("/etc/passwd", "bad\n")]}),
        ]
        with tempfile.TemporaryDirectory(prefix="fk_audit_bad_") as tmp:
            tmp_path = Path(tmp)
            for label, kwargs in cases:
                whl = _create_wheel(tmp_path / f"{label}.whl", self.version, **kwargs)
                r1 = wheel_tool.inspect_wheel(whl, expected_version=self.version)
                r2 = rc_tool.inspect_wheel_artifact(whl, expected_version=self.version)
                r3 = res_tool.check_wheel_resources(whl, self.chat_web_files)
                self.assertFalse(r1["ok"], f"{label} should fail build_and_verify_wheel: {r1}")
                self.assertFalse(r2["ok"], f"{label} should fail verify_m29_release_candidate: {r2}")
                self.assertFalse(r3["ok"], f"{label} should fail check_resources: {r3}")
                if label != "wrong_meta_name":
                    with self.assertRaises(RuntimeError, msg=f"{label} should fail setup.py archive check"):
                        self.setup_mod._verify_built_wheel_archive(whl, "PySide6-Fluent-Kit", self.version)

            # Real Windows ZIP bytes with raw backslash preserved in ZipInfo.orig_filename (no mock).
            bs_whl = _create_wheel(tmp_path / "real_backslash.whl", self.version, extra_entries=[("fluentkit/bad.py", "")])
            bs_whl.write_bytes(bs_whl.read_bytes().replace(b"fluentkit/bad.py", b"fluentkit\\bad.py"))
            with zipfile.ZipFile(bs_whl, "r") as zf:
                orig_bad = [zi.orig_filename for zi in zf.infolist() if "bad.py" in zi.orig_filename]
            self.assertEqual(orig_bad, ["fluentkit\\bad.py"])

            r1 = wheel_tool.inspect_wheel(bs_whl, expected_version=self.version)
            r2 = rc_tool.inspect_wheel_artifact(bs_whl, expected_version=self.version)
            r3 = res_tool.check_wheel_resources(bs_whl, self.chat_web_files)
            self.assertFalse(r1["ok"], f"real_backslash should fail build_and_verify_wheel: {r1}")
            self.assertFalse(r2["ok"], f"real_backslash should fail verify_m29_release_candidate: {r2}")
            self.assertFalse(r3["ok"], f"real_backslash should fail check_resources: {r3}")
            with self.assertRaises(RuntimeError, msg="real_backslash should fail setup.py archive check"):
                self.setup_mod._verify_built_wheel_archive(bs_whl, "PySide6-Fluent-Kit", self.version)

    def test_dirty_build_lib_cache_overwrite_and_unrelated_wheel_preservation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_dirty_build_") as tmp:
            t = Path(tmp)
            copy_dir = t / "repo"
            _copy_minimal_build_inputs(REPO_ROOT, copy_dir)

            dirty_file = copy_dir / "build" / "lib" / "qfluentwidgets" / "__init__.py"
            dirty_file.parent.mkdir(parents=True, exist_ok=True)
            dirty_file.write_text("# stale cache marker\n", encoding="utf-8")

            out_dir = t / "out"
            out_dir.mkdir()
            unrelated_whl = out_dir / "unrelated-1.0.0-py3-none-any.whl"
            unrelated_bytes = b"unrelated-wheel-sentinel"
            unrelated_whl.write_bytes(unrelated_bytes)

            same_name_whl = out_dir / f"pyside6_fluent_kit-{self.version}-py3-none-any.whl"
            stale_bytes = b"stale-same-name-placeholder"
            same_name_whl.write_bytes(stale_bytes)

            proc = subprocess.run(
                [sys.executable, "-m", "build", "--wheel", "--no-isolation", "--outdir", str(out_dir)],
                cwd=str(copy_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout[-1500:] + "\n" + proc.stderr[-1500:])
            self.assertTrue(dirty_file.is_file(), "Stale user cache in build/lib must not be deleted")
            self.assertEqual(unrelated_whl.read_bytes(), unrelated_bytes, "Unrelated wheel must remain untouched")

            built_candidates = [p for p in out_dir.glob("*.whl") if p != unrelated_whl]
            self.assertEqual(len(built_candidates), 1)
            built_whl = built_candidates[0]
            self.assertNotEqual(built_whl.read_bytes(), stale_bytes, "Same-name wheel should be replaced with fresh build")
            insp = wheel_tool.inspect_wheel(built_whl, expected_version=self.version)
            self.assertTrue(insp["ok"], json.dumps(insp, ensure_ascii=False, indent=2))
            self.assertEqual(insp["unexpected_top_level"], [])
            self.assertEqual(insp["duplicate_members"], [])
            self.assertNotIn("qfluentwidgets", insp["top_level_entries"])

    def test_installer_verify_dist_layout_checks_framelesskit_files(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_dist_layout_") as tmp:
            dist = Path(tmp)
            missing = installer_tool.verify_dist_layout(dist)
            for rel in (
                "framelesskit/__init__.py",
                "framelesskit/titlebar/__init__.py",
                "framelesskit/windows/backdrop.py",
                "framelesskit/windows/window_effect.py",
                "framelesskit/_rc/resource.py",
            ):
                self.assertTrue(
                    any(item.replace("\\", "/").endswith(rel) for item in missing),
                    f"Missing framelesskit check for {rel} in {missing}",
                )


class TestQConfigLegacyMigration(unittest.TestCase):
    """Verify QFluentWidgets -> FluentKit migration preserves data and creates safe backups."""

    def test_legacy_only_migrates_on_load_and_backs_up_on_save(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_cfg_legacy_") as tmp:
            cfg_path = Path(tmp) / "config.json"
            original = {
                "QFluentWidgets": {
                    "ThemeMode": "Dark",
                    "ThemeColor": "#ff123456",
                    "WindowMaterial": "acrylic",
                    "FontFamilies": ["Arial"],
                }
            }
            cfg_path.write_text(json.dumps(original, indent=4), encoding="utf-8")

            cfg = QConfig()
            cfg.load(cfg_path)
            self.assertEqual(cfg.get(cfg.themeMode), Theme.DARK)
            self.assertEqual(cfg.get(cfg.themeColor), QColor("#ff123456"))
            self.assertEqual(cfg.get(cfg.windowMaterial), "acrylic")
            self.assertEqual(cfg.get(cfg.fontFamilies), ["Arial"])
            self.assertTrue(cfg.hasExplicitWindowMaterial())
            self.assertTrue(cfg.hasPendingLegacyMigration())
            # load() must not write back or create backup before explicit save()
            self.assertEqual(json.loads(cfg_path.read_text(encoding="utf-8")), original)
            backup_path = cfg_path.with_name(f"{cfg_path.name}.legacy-backup")
            self.assertFalse(backup_path.exists())

            cfg.save()
            self.assertTrue(backup_path.is_file())
            self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), original)
            saved = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertIn("FluentKit", saved)
            self.assertNotIn("QFluentWidgets", saved)
            self.assertEqual(saved["FluentKit"]["ThemeMode"], "Dark")
            self.assertEqual(saved["FluentKit"]["ThemeColor"], "#ff123456")
            self.assertEqual(saved["FluentKit"]["WindowMaterial"], "acrylic")
            self.assertFalse(cfg.hasPendingLegacyMigration())

            # Second save must not clobber the original backup
            cfg.set(cfg.themeMode, Theme.LIGHT, save=True)
            self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), original)

            # Reloading migrated config reflects updated values
            reloaded = QConfig()
            reloaded.load(cfg_path)
            self.assertEqual(reloaded.get(reloaded.themeMode), Theme.LIGHT)
            self.assertEqual(reloaded.get(reloaded.themeColor), QColor("#ff123456"))
            self.assertEqual(reloaded.get(reloaded.windowMaterial), "acrylic")
            self.assertFalse(reloaded.hasPendingLegacyMigration())

    def test_backup_occupied_by_directory_or_copy_failure_preserves_original(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_cfg_backup_fail_") as tmp:
            cfg_path = Path(tmp) / "config.json"
            original = {"QFluentWidgets": {"ThemeMode": "Dark", "ThemeColor": "#ff112233"}}
            original_text = json.dumps(original, indent=4)
            cfg_path.write_text(original_text, encoding="utf-8")

            # Case 1: backup path occupied by a directory must fail loudly and preserve original
            backup_dir = cfg_path.with_name(f"{cfg_path.name}.legacy-backup")
            backup_dir.mkdir()
            cfg = QConfig()
            cfg.load(cfg_path)
            with self.assertRaises(IsADirectoryError):
                cfg.save()
            self.assertEqual(cfg_path.read_text(encoding="utf-8"), original_text)
            self.assertTrue(cfg.hasPendingLegacyMigration())

            # Case 2: backup write failure must abort save and preserve original
            backup_dir.rmdir()
            with mock.patch("shutil.copy2", side_effect=OSError("simulated backup write failure")):
                with self.assertRaises(OSError):
                    cfg.save()
            self.assertEqual(cfg_path.read_text(encoding="utf-8"), original_text)
            self.assertTrue(cfg.hasPendingLegacyMigration())
            self.assertFalse(backup_dir.exists())

    def test_new_group_wins_per_key_and_window_effect_precedence(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_cfg_mixed_") as tmp:
            cfg_path = Path(tmp) / "config.json"
            mixed = {
                "FluentKit": {
                    "ThemeMode": "Light",
                    "WindowMaterial": "mica_alt",
                },
                "QFluentWidgets": {
                    "ThemeMode": "Dark",
                    "ThemeColor": "#ff654321",
                    "WindowEffect": "Acrylic",
                },
            }
            cfg_path.write_text(json.dumps(mixed, indent=4), encoding="utf-8")

            cfg = QConfig()
            cfg.load(cfg_path)
            self.assertEqual(cfg.get(cfg.themeMode), Theme.LIGHT)
            self.assertEqual(cfg.get(cfg.themeColor), QColor("#ff654321"))
            self.assertEqual(cfg.get(cfg.windowMaterial), "mica_alt")
            self.assertTrue(cfg.hasExplicitWindowMaterial())

            # Legacy WindowEffect alone migrates cleanly to mirrored windowMaterial
            legacy_we = {"QFluentWidgets": {"WindowEffect": "Acrylic"}}
            cfg_path2 = Path(tmp) / "config_we.json"
            cfg_path2.write_text(json.dumps(legacy_we, indent=4), encoding="utf-8")
            cfg2 = QConfig()
            cfg2.load(cfg_path2)
            self.assertEqual(cfg2.get(cfg2.windowEffect), WindowEffect.ACRYLIC)
            self.assertEqual(cfg2.get(cfg2.windowMaterial), "acrylic")
            self.assertFalse(cfg2.hasExplicitWindowMaterial())

    def test_current_only_config_creates_no_backup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fk_cfg_clean_") as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(
                json.dumps({"FluentKit": {"ThemeMode": "Dark"}}, indent=4),
                encoding="utf-8",
            )
            cfg = QConfig()
            cfg.load(cfg_path)
            self.assertFalse(cfg.hasPendingLegacyMigration())
            cfg.save()
            self.assertFalse(cfg_path.with_name(f"{cfg_path.name}.legacy-backup").exists())


class TestFluentTranslatorLocales(unittest.TestCase):
    """Verify all 8 built-in translations load, Arabic falls back, and failed reload clears state."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_all_eight_builtin_qm_files_load(self) -> None:
        import fluentkit  # noqa: F401

        locales = ("ar_AR", "en_US", "es_ES", "pl_PL", "ru_RU", "zh_CN", "zh_HK", "zh_TW")
        for tag in locales:
            res_path = f":/qm/i18n/fluentkit.{tag}.qm"
            self.assertTrue(QFile.exists(res_path), f"Missing translation resource: {res_path}")
            tr = FluentTranslator(QLocale(tag))
            self.assertFalse(tr.isEmpty(), f"Failed to load translation for {tag}")

    def test_arabic_regional_locales_fallback_to_ar_ar(self) -> None:
        import fluentkit  # noqa: F401

        for loc in (
            QLocale("ar_AR"),
            QLocale("ar_EG"),
            QLocale("ar_SA"),
            QLocale(QLocale.Language.Arabic),
            QLocale(QLocale.Language.Arabic, QLocale.Country.SaudiArabia),
            QLocale(QLocale.Language.Arabic, QLocale.Country.Egypt),
        ):
            tr = FluentTranslator()
            loaded = tr.load(loc)
            self.assertTrue(loaded, f"FluentTranslator.load failed for {loc.name()}")
            self.assertFalse(tr.isEmpty(), f"FluentTranslator empty for {loc.name()}")
            self.assertIn("ar_AR", tr.filePath())

    def test_failed_load_clears_previous_translation_and_can_reload(self) -> None:
        import fluentkit  # noqa: F401

        tr = FluentTranslator(QLocale("ar_SA"))
        self.assertFalse(tr.isEmpty())
        self.assertIn("ar_AR", tr.filePath())

        ok_fail = tr.load(QLocale("de_DE"))
        self.assertFalse(ok_fail)
        self.assertTrue(tr.isEmpty())
        self.assertEqual(tr.filePath(), "")

        ok_reload = tr.load(QLocale("zh_CN"))
        self.assertTrue(ok_reload)
        self.assertFalse(tr.isEmpty())
        self.assertIn("zh_CN", tr.filePath())


if __name__ == "__main__":
    unittest.main()
