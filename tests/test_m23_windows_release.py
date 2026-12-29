# coding:utf-8
"""M23 Windows & offscreen release verification regression suite.

Exercises:
  1. Chinese IME composition (``QInputMethodEvent``) across LineEdit, SearchLineEdit,
     TokenLineEdit, CodeEdit, and PinBox.
  2. ``QAccessible`` checks on RangeSlider, PinBox, Pager, RoundTabBar,
     DropSingleFileWidget, and ProCalendarPicker.
  3. ``FluentWindow`` and ``FluentWidget`` maximize/restore transitions via
     ``WindowMaterialController`` with clean teardown.
  4. End-to-end subprocess multi-DPI harness run of ``scripts/verify_m23_release.py``
     across 1.0, 1.25, 1.5, and 2.0 scale factors.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import verify_m23_release as harness


class TestM23WindowsRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        harness._flush(3)

    def test_ime_composition_chinese_inputs(self):
        result = harness.run_ime_checks()
        self.assertTrue(result["ok"], f"IME checks failed: {result}")
        for name in ("LineEdit", "SearchLineEdit", "TokenLineEdit", "CodeEdit", "PinBox"):
            self.assertIn(name, result["controls"])
            self.assertTrue(result["controls"][name]["ok"], f"{name}: {result['controls'][name]}")
        self.assertIn("中文发布验证", result["controls"]["LineEdit"]["text"])
        self.assertEqual(result["controls"]["SearchLineEdit"]["text"], "筛选条件")
        self.assertIn("发布标签", result["controls"]["TokenLineEdit"]["tokens"])
        self.assertIn("中文注释", result["controls"]["CodeEdit"]["text"])
        self.assertEqual(result["controls"]["PinBox"]["text"], "5")
        self.assertTrue(result["controls"]["PinBox"]["echo_mode_password"])
        self.assertTrue(result["controls"]["PinBox"]["accessible_value_masked"])

    def test_qaccessible_key_controls(self):
        result = harness.run_a11y_checks()
        self.assertTrue(result["ok"], f"QAccessible checks failed: {result}")
        self.assertEqual(
            result["live_screen_reader_audio"],
            "not_automated_manual_required",
        )
        for name in (
            "RangeSlider",
            "PinBox",
            "Pager",
            "RoundTabBar",
            "DropSingleFileWidget",
            "ProCalendarPicker",
        ):
            self.assertIn(name, result["controls"])
            self.assertTrue(result["controls"][name]["ok"], f"{name}: {result['controls'][name]}")
        self.assertEqual(result["controls"]["RangeSlider"]["child_slider_count"], 2)
        self.assertEqual(result["controls"]["PinBox"]["leaks"], [])

    def test_maximize_restore_window_material_lifecycle(self):
        result = harness.run_maximize_restore_checks()
        self.assertTrue(result["ok"], f"Maximize/restore checks failed: {result}")
        for cls_name in ("FluentWidget", "FluentWindow"):
            self.assertIn(cls_name, result["windows"])
            self.assertTrue(
                result["windows"][cls_name]["ok"],
                f"{cls_name}: {result['windows'][cls_name]}",
            )

    def test_subprocess_multi_dpi_harness(self):
        current_platform = self.app.platformName() or os.environ.get("QT_QPA_PLATFORM", "offscreen")
        with tempfile.TemporaryDirectory(prefix="m23_release_test_") as tmp_dir:
            report_path = Path(tmp_dir) / "m23_report.json"
            script_path = REPO_ROOT / "scripts" / "verify_m23_release.py"
            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            env["QT_QPA_PLATFORM"] = current_platform
            existing_pp = env.get("PYTHONPATH", "")
            repo_str = str(REPO_ROOT)
            if repo_str not in existing_pp.split(os.pathsep):
                env["PYTHONPATH"] = (
                    f"{repo_str}{os.pathsep}{existing_pp}" if existing_pp else repo_str
                )

            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-X",
                    "faulthandler",
                    str(script_path),
                    "--scales",
                    "1.0,1.25,1.5,2.0",
                    "--platform",
                    current_platform,
                    "--output",
                    str(report_path),
                ],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Harness failed (exit={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertTrue(report_path.exists(), "Expected JSON report file to be created")
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertTrue(report["ok"])
        self.assertEqual(report["platform"], current_platform)
        self.assertEqual(len(report["dpi"]), 4)
        self.assertEqual(
            [e["requested_scale"] for e in report["dpi"]],
            [1.0, 1.25, 1.5, 2.0],
        )
        for entry in report["dpi"]:
            self.assertTrue(entry["ok"], f"DPI entry failed: {entry}")
        self.assertTrue(report["ime"]["ok"])
        self.assertTrue(report["accessibility"]["ok"])
        self.assertTrue(report["maximize_restore"]["ok"])
        boundaries = report["untested_boundaries"]
        for key in (
            "physical_mixed_dpi_drag",
            "live_screen_reader_audio",
            "linux_native_desktop_gui",
            "macos",
            "full_nuitka_inno_gui_install_uninstall",
        ):
            self.assertIn(key, boundaries)
            self.assertTrue(str(boundaries[key]).strip())


if __name__ == "__main__":
    unittest.main()
