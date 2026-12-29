# coding:utf-8
"""
M27.3 Public API Type Annotation Thresholds & Runtime Smoke Tests (offscreen, stdlib unittest).

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONUTF8='1'
    python -B -X faulthandler -m unittest tests/test_m27_typing_thresholds.py -v
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QUrl, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

import qfluentwidgets as q
from qfluentwidgets.common.icon import FluentIcon
from scripts import check_public_api

MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class TestM27TypingThresholds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def tearDown(self):
        _flush_events()

    def test_01_manifest_and_m27_typing_thresholds(self):
        report = check_public_api.verify_manifest(
            self.manifest,
            check_minimal=False,
            check_typing=True,
        )
        self.assertTrue(
            report["ok"],
            msg=f"verify_manifest failed: errors={report['errors']}, warnings={report['warnings']}",
        )
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["checkedTopLevel"], 731)
        self.assertEqual(report["checkedIdentity"], 27)

        typing_info = report["typing"]
        self.assertIsNotNone(typing_info)
        self.assertTrue(typing_info["ok"])
        self.assertTrue(typing_info["pyTyped"]["exists"])
        self.assertTrue(typing_info["pyTyped"]["packagedInSetupPy"])

        counts = typing_info["counts"]
        # M21 checks the manifest partition in detail. Some Python versions
        # expose an additional constructor for pathlib.Path.
        inspectable = typing_info["inspectableCount"]
        self.assertGreaterEqual(inspectable, 531)
        self.assertEqual(inspectable, sum(counts[k] for k in (
            "stubbed", "annotated_full", "annotated_partial", "unannotated"
        )))
        self.assertEqual(sum(counts.values()), report["checkedTopLevel"])
        self.assertGreaterEqual(counts["annotated_full"], 450)
        self.assertLessEqual(counts["unannotated"], 30)

        for dep in ("numpy", "vispy", "open3d", "PIL"):
            self.assertFalse(
                report["eagerLoadedOnBaseImport"].get(dep, False),
                f"Base import eagerly loaded optional dependency: {dep}",
            )

    def test_02_no_eager_optional_imports_on_package_import(self):
        code = (
            "import json, os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            "import qfluentwidgets\n"
            "optional = ('numpy', 'vispy', 'open3d', 'PIL')\n"
            "print(json.dumps({m: (m in sys.modules) for m in optional}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        loaded = json.loads(proc.stdout.strip().splitlines()[-1])
        for mod, is_loaded in loaded.items():
            self.assertFalse(is_loaded, f"Optional dependency eagerly imported on import qfluentwidgets: {mod}")

    def test_03_touched_widgets_and_singledispatch_smoke(self):
        parent = QWidget()
        try:
            # IconWidget (@singledispatchmethod)
            iw0 = q.IconWidget(parent)
            iw1 = q.IconWidget(FluentIcon.HOME, parent)
            iw2 = q.IconWidget(QIcon(), parent)
            self.assertIsNotNone(iw0)
            self.assertIsNotNone(iw1)
            self.assertIsNotNone(iw2)

            # SettingCard
            sc = q.SettingCard(FluentIcon.SETTING, "Title", "Content", parent)
            sc.setTitle("Updated")
            sc.setContent("Updated content")
            sc.setIconSize(20, 20)
            self.assertEqual(sc.titleLabel.text(), "Updated")

            # InfoBadge (@singledispatchmethod)
            ib0 = q.InfoBadge(parent)
            ib1 = q.InfoBadge("New", parent)
            ib2 = q.InfoBadge(5, parent)
            ib3 = q.InfoBadge(2.5, parent)
            dib = q.DotInfoBadge(parent)
            iib = q.IconInfoBadge(FluentIcon.INFO, parent)
            self.assertEqual(ib1.text(), "New")
            self.assertEqual(ib2.text(), "5")
            self.assertEqual(ib3.text(), "2.5")
            self.assertIsNotNone(ib0)
            self.assertIsNotNone(dib)
            self.assertIsNotNone(iib)

            # NavigationPushButton
            npb = q.NavigationPushButton(FluentIcon.HOME, "Home", True, parent)
            self.assertEqual(npb.text(), "Home")

            # TabBar
            tb = q.TabBar(parent)
            item = tb.addTab("tab1", "Tab 1")
            self.assertIs(tb.tab("tab1"), item)
            tb.setCurrentTab("tab1")
            self.assertIs(tb.currentTab(), item)
            tb.removeTab(0)
            self.assertIsNone(tb.currentTab())

            # ModelComboBox
            mcb = q.ModelComboBox(parent)
            self.assertEqual(mcb.count(), 0)
            self.assertEqual(mcb.currentIndex(), -1)
            self.assertEqual(mcb.currentText(), "")

            # Flyout
            fv = q.FlyoutView("Flyout Title", "Flyout Content", parent=parent)
            fo = q.Flyout(fv, parent, isDeleteOnClose=False)
            self.assertIsNotNone(fo)
            fo.close()

            # InfoBar
            bar = q.InfoBar.info("Info", "Message", duration=-1, parent=parent)
            self.assertIsNotNone(bar)
            bar.close()

            # Labels (including @singledispatchmethod HyperlinkLabel and PixmapLabel)
            lbl = q.BodyLabel("Hello", parent)
            pl = q.PixmapLabel(parent)
            pl.setPixmap(QPixmap(8, 8))
            hl0 = q.HyperlinkLabel(parent)
            hl1 = q.HyperlinkLabel("Docs", parent)
            hl2 = q.HyperlinkLabel(QUrl("https://example.com"), "Site", parent)
            self.assertEqual(lbl.text(), "Hello")
            self.assertFalse(pl.pixmap().isNull())
            self.assertIsNotNone(hl0)
            self.assertEqual(hl1.text(), "Docs")
            self.assertEqual(hl2.getUrl().toString(), "https://example.com")

            # ProgressBar & ProgressRing
            pb = q.ProgressBar(parent, useAni=False)
            ipb = q.IndeterminateProgressBar(parent, start=False)
            pr = q.ProgressRing(parent, useAni=False)
            ipr = q.IndeterminateProgressRing(parent, start=False)
            pb.setValue(42)
            pr.setValue(55)
            self.assertEqual(pb.value(), 42)
            self.assertEqual(pr.value(), 55)
            self.assertIsNotNone(ipb)
            self.assertIsNotNone(ipr)

            # ClickableSlider (@singledispatchmethod)
            cs0 = q.ClickableSlider(parent)
            cs1 = q.ClickableSlider(Qt.Orientation.Horizontal, parent)
            cs2 = q.ClickableSlider(Qt.Orientation.Vertical, parent)
            self.assertEqual(cs1.orientation(), Qt.Orientation.Horizontal)
            self.assertEqual(cs2.orientation(), Qt.Orientation.Vertical)
            self.assertIsNotNone(cs0)
        finally:
            parent.deleteLater()
            _flush_events()


if __name__ == "__main__":
    unittest.main()
