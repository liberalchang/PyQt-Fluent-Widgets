# coding:utf-8
"""M27.2 regression tests for hotspot module splits: feedback_progress, inputs_combos, feedback_notification."""

from __future__ import annotations

import ast
import gc
import importlib
import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, Qt
from PySide6.QtWidgets import QApplication

import qfluentwidgets as q
from qfluentwidgets import DensityMode, Theme, setTheme, designTokens
from qfluentwidgets.common import material_surface
from qfluentwidgets.components.widgets import (
    feedback_notification as fn_mod,
    feedback_progress as fp_mod,
    inputs_combos as ic_mod,
)


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


_PUBLIC_MODULES = {
    "feedback_progress": (
        fp_mod,
        [
            "FilledProgressBar",
            "IndeterminateProgressPushButton",
            "IndeterminateProgressRingDialog",
            "MultiSegmentProgressRing",
            "ProgressPushButton",
            "RadialGauge",
            "StepProgressBar",
        ],
    ),
    "inputs_combos": (
        ic_mod,
        [
            "FontComboBox",
            "MultiSelectionComboBox",
            "MultiSelectionTreeComboBox",
            "TransparentComboBox",
            "TreeComboBox",
        ],
    ),
    "feedback_notification": (
        fn_mod,
        [
            "IndeterminateProgressToast",
            "Pager",
            "ProgressInfoBar",
            "ProgressToast",
            "RoundProgressInfoBar",
            "SimpleToastView",
            "Toast",
        ],
    ),
}

_EXPECTED_SIGNALS = {
    "ProgressPushButton": ("valueChanged", "progressChanged", "finished"),
    "IndeterminateProgressPushButton": ("loadingChanged",),
    "StepProgressBar": ("currentStepChanged", "stepClicked"),
    "MultiSegmentProgressRing": ("segmentsChanged", "segmentClicked", "segmentHovered"),
    "RadialGauge": ("valueChanged",),
    "IndeterminateProgressRingDialog": ("canceled",),
    "FontComboBox": ("currentFontChanged",),
    "MultiSelectionComboBox": ("selectedItemsChanged", "selectionChanged", "itemSelectionChanged"),
    "TreeComboBox": ("currentItemChanged", "currentTextChanged", "currentPathChanged"),
    "MultiSelectionTreeComboBox": ("checkedItemsChanged", "selectionChanged"),
    "ProgressInfoBar": ("valueChanged", "finished"),
    "RoundProgressInfoBar": ("valueChanged", "finished"),
    "SimpleToastView": ("closed",),
    "Toast": ("closed", "clicked", "timedOut"),
    "ProgressToast": ("valueChanged", "finished", "closed", "clicked", "timedOut"),
    "IndeterminateProgressToast": ("closed", "clicked", "timedOut"),
    "Pager": ("currentPageChanged",),
}


class TestM27HotspotSplit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self) -> None:
        designTokens.setDensity(DensityMode.STANDARD)
        setTheme(Theme.LIGHT)
        material_surface.clear_surface_cache()
        _flush()
        gc.collect()

    def test_hotspot_files_under_1000_lines(self) -> None:
        for mod_name in _PUBLIC_MODULES:
            path = REPO_ROOT / "qfluentwidgets" / "components" / "widgets" / f"{mod_name}.py"
            line_count = len(path.read_text(encoding="utf-8").splitlines())
            self.assertLess(
                line_count,
                1000,
                f"{path.name} has {line_count} lines (must be < 1000)",
            )

    def test_new_subpackages_have_init_and_zero_arg_destroyed_safety(self) -> None:
        widgets_dir = REPO_ROOT / "qfluentwidgets" / "components" / "widgets"
        audited: list[Path] = [
            widgets_dir / f"{mod_name}.py" for mod_name in _PUBLIC_MODULES
        ]
        for subpkg in ("_feedback_progress", "_inputs_combos", "_feedback_notification"):
            pkg_dir = widgets_dir / subpkg
            self.assertTrue((pkg_dir / "__init__.py").is_file(), f"Missing __init__.py in {subpkg}")
            audited.extend(sorted(pkg_dir.glob("*.py")))

        violations: list[str] = []
        for path in audited:
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            funcs = {
                node.name: node
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            for node in ast.walk(tree):
                if not (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "connect"
                ):
                    continue
                target = node.func.value
                is_zero_arg = (
                    isinstance(target, ast.Subscript)
                    and isinstance(target.value, ast.Attribute)
                    and target.value.attr == "destroyed"
                    and isinstance(target.slice, ast.Tuple)
                    and len(target.slice.elts) == 0
                )
                is_plain = isinstance(target, ast.Attribute) and target.attr == "destroyed"
                if not (is_zero_arg or is_plain):
                    continue
                if not is_zero_arg:
                    violations.append(f"{rel}:{node.lineno}: use destroyed[()].connect(...)")
                    continue
                arg = node.args[0] if node.args else None
                if isinstance(arg, ast.Lambda):
                    n_pos = len(arg.args.posonlyargs) + len(arg.args.args)
                    if n_pos != 0 or arg.args.vararg is not None:
                        violations.append(f"{rel}:{node.lineno}: lambda accepts positional args")
                elif isinstance(arg, ast.Name) and arg.id in funcs:
                    fn = funcs[arg.id]
                    n_pos = len(fn.args.posonlyargs) + len(fn.args.args)
                    if n_pos != 0 or fn.args.vararg is not None:
                        violations.append(f"{rel}:{node.lineno}: {arg.id} accepts positional args")
                else:
                    violations.append(f"{rel}:{node.lineno}: unexpected destroyed callback {ast.unparse(arg)!r}")

        self.assertEqual(violations, [], "\n".join(violations))

    def test_public_class_identity_module_and_signals(self) -> None:
        manifest_path = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        top_level = manifest["topLevel"]

        total = 0
        for mod_name, (mod, names) in _PUBLIC_MODULES.items():
            expected_mod = f"qfluentwidgets.components.widgets.{mod_name}"
            for name in names:
                total += 1
                top_cls = getattr(q, name)
                mod_cls = getattr(mod, name)
                self.assertIs(top_cls, mod_cls, f"Identity mismatch for {name}")
                self.assertEqual(mod_cls.__module__, expected_mod, f"__module__ changed for {name}")
                self.assertEqual(top_level[name]["module"], expected_mod)
                for sig_name in _EXPECTED_SIGNALS.get(name, ()):
                    self.assertTrue(hasattr(mod_cls, sig_name), f"{name} missing Signal {sig_name}")

        self.assertEqual(total, 19)
        self.assertFalse(hasattr(ic_mod, "__all__") and any(n.startswith("_") for n in ic_mod.__all__))
        self.assertTrue(callable(fp_mod._bestForeground))
        self.assertTrue(callable(fn_mod._bestForeground))

    def test_toast_progress_constructors_fully_annotated(self) -> None:
        checker = importlib.import_module("scripts.check_public_api")
        manifest_path = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        report = checker.check_typing_coverage(manifest, include_details=True)
        for name in ("ProgressToast", "IndeterminateProgressToast"):
            self.assertEqual(
                report["details"][name]["status"],
                "annotated_full",
                f"{name} expected annotated_full, got {report['details'][name]}",
            )

    def test_feedback_progress_widgets_smoke_theme_density_a11y(self) -> None:
        step = q.StepProgressBar([("One", "First"), ("Two", "Second"), ("Three", "Third")])
        step.setClickable(True)
        step.setCurrentStep(1)
        self.assertEqual(step.stepStatus(0), fp_mod.StepStatus.COMPLETED)
        self.assertEqual(step.stepStatus(1), fp_mod.StepStatus.ACTIVE)

        ppb = q.ProgressPushButton("Upload", minimum=0, maximum=100, useAni=False)
        ppb.setProgressTextVisible(True)
        ppb.setValue(45)
        ppb.pause()
        self.assertTrue(ppb.isPaused())
        ppb.resume()
        ppb.setError(True)
        self.assertTrue(ppb.isError())

        ippb = q.IndeterminateProgressPushButton("Sync", loadingText="Syncing")
        ippb.start()
        self.assertTrue(ippb.isLoading())
        ippb.stop()

        fpb = q.FilledProgressBar(useAni=False)
        fpb.setValue(60)
        self.assertEqual(fpb.valText(), "60%")

        ring = q.MultiSegmentProgressRing(useAni=False)
        ring.setSegments([(30, "#0078d4", "A"), (70, "#107c10", "B")])
        ring.setCenterText("100", "Total")

        gauge = q.RadialGauge(minimum=0, maximum=100, unit="%", title="CPU", useAni=False)
        gauge.setShowNeedle(True)
        gauge.setZones([(50, "#107c10"), (80, "#ff8c00"), (100, "#d13438")])
        gauge.setValue(72)
        self.assertEqual(gauge.value(), 72.0)

        dlg = q.IndeterminateProgressRingDialog("Working", "Please wait")
        dlg.stop()

        widgets = [step, ppb, ippb, fpb, ring, gauge]
        for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(density)
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for w in widgets:
                    w.setLocale(QLocale("zh_CN"))
                    w.repaint()
                    w.setLocale(QLocale("en_US"))
                    w.repaint()

        self.assertTrue(bool(step.accessibleName()))
        self.assertTrue(bool(ppb.accessibleDescription()))

        for w in [*widgets, dlg]:
            w.deleteLater()
        _flush()

    def test_combos_widgets_smoke_theme_density_a11y(self) -> None:
        tc = q.TransparentComboBox()
        tc.addItems(["Alpha", "Beta"])
        tc.setCurrentIndex(1)

        fc = q.FontComboBox(populate=False)
        fc.reloadFonts(["Arial", "Consolas"])
        fc.setCurrentFont("Consolas")
        self.assertEqual(fc.currentText(), "Consolas")

        mc = q.MultiSelectionComboBox()
        mc.setPlaceholderText("Select items")
        mc.addItems(["A", "B", "C"])
        mc.setSelectedTexts(["A", "C"])
        self.assertEqual(mc.selectedTexts(), ["A", "C"])

        tree = q.TreeComboBox()
        root = tree.addTopLevelItem("Root")
        child = tree.addChildItem(root, "Leaf", userData=42)
        tree.setCurrentItem(child)
        self.assertEqual(tree.currentPath(), "Root / Leaf")
        self.assertEqual(tree.currentData(), 42)

        mtree = q.MultiSelectionTreeComboBox()
        r2 = mtree.addTopLevelItem("Group")
        c1 = mtree.addChildItem(r2, "One")
        c2 = mtree.addChildItem(r2, "Two")
        mtree.setItemChecked(c1, True)
        self.assertEqual(r2.checkState(0), Qt.CheckState.PartiallyChecked)
        mtree.setItemChecked(c2, True)
        self.assertEqual(r2.checkState(0), Qt.CheckState.Checked)

        widgets = [tc, fc, mc, tree, mtree]
        for theme in (Theme.LIGHT, Theme.DARK):
            setTheme(theme)
            for w in widgets:
                w.repaint()

        self.assertTrue(bool(tc.accessibleName()))
        self.assertTrue(bool(mc.accessibleName()))

        for w in widgets:
            w.deleteLater()
        _flush()

    def test_notification_widgets_smoke_theme_density_a11y(self) -> None:
        pager = q.Pager(pageCount=20, showJumpInput=True, showTotalText=True)
        pager.setCurrentPage(10)
        self.assertIn(10, pager.pageNumbers())
        self.assertEqual(pager.currentPage(), 10)

        toast = q.Toast("Info", "Body", duration=0)
        simple = q.SimpleToastView("Saved", title="Done", isClosable=True)

        ptoast = q.ProgressToast("Download", "File.zip", minimum=0, maximum=100)
        ptoast.setValue(50)
        self.assertEqual(ptoast.percentLabel.text(), "50%")

        itoast = q.IndeterminateProgressToast("Sync", "Working...", start=False)
        itoast.complete("Done", "All synced", autoCloseDelay=0)

        pib = q.ProgressInfoBar(q.InfoBarIcon.INFORMATION, "Task", "Running", duration=-1)
        pib.setProgressTextVisible(True)
        pib.setValue(80)
        self.assertEqual(pib.progressTextLabel.text(), "80%")

        rpib = q.RoundProgressInfoBar(q.InfoBarIcon.SUCCESS, "Round", "Almost", duration=-1)
        rpib.setValue(65)
        self.assertEqual(rpib.progressRing.value(), 65)

        widgets = [pager, toast, simple, ptoast, itoast, pib, rpib]
        for density in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            designTokens.setDensity(density)
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for w in widgets:
                    w.repaint()

        self.assertTrue(bool(pager.accessibleName()))
        self.assertTrue(bool(toast.accessibleName()))
        self.assertTrue(bool(ptoast.accessibleDescription()))

        for w in widgets:
            w.deleteLater()
        _flush()


if __name__ == "__main__":
    unittest.main()
