# coding:utf-8
"""Comprehensive automated tests for M13 Design System 2.0 & Theme Designer (A–D)."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from qfluentwidgets.common.config import Theme, qconfig
from qfluentwidgets.common.design_tokens import (
    DensityMode,
    MaterialMode,
    MotionToken,
    SemanticColor,
    batchTokenUpdates,
    clearMetricOverride,
    clearSemanticColorOverride,
    clearWidgetDesignOverrides,
    density,
    designMetric,
    designTokens,
    isReducedMotion,
    materialMode,
    motionDuration,
    resetDesignTokens,
    semanticColor,
    setDensity,
    setMaterialMode,
    setMetricOverride,
    setMotionDurationOverride,
    setReducedMotion,
    setSemanticColorOverride,
    setWidgetDensity,
    setWidgetMetric,
    setWidgetSemanticColor,
)
from qfluentwidgets.common.style_sheet import setTheme, setThemeColor
from qfluentwidgets.common.theme_a11y import (
    MaterialCapabilities,
    audit_theme_contrast,
    audit_widget_accessibility,
    build_token_audit_rows,
    contrast_ratio,
    detect_material_support,
    dpi_scale_snapshot,
    resolve_effective_material,
    token_catalog_summary,
    wcag_grade,
)
from qfluentwidgets.common.theme_draft import (
    SCHEMA_VERSION,
    DraftHistory,
    DraftValidationError,
    ThemeDraft,
    apply_draft_global,
    apply_draft_to_widget,
    diff_drafts,
    draft_from_current,
    draft_from_widget,
    load_draft_json,
    parse_color_string,
    parse_draft_json,
    save_draft_json,
    validate_draft,
)
from qfluentwidgets.common.theme_qss_adapter import (
    ThemeQssAdapter,
    build_design_system_qss,
    render_legacy_compat_qss,
)
from qfluentwidgets.components.theme_designer import (
    StateSpecimenPanel,
    ThemeDesignerDialog,
    ThemeDesignerWidget,
)


def _flush_events(ms: int = 0):
    if ms > 0:
        QTest.qWait(ms)
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


class TestM13ThemeSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        _flush_events()

    # ------------------------------------------------------------------
    # 1. version() monotonicity, batch coalescing & M11 cache invalidator
    # ------------------------------------------------------------------
    def test_version_counter_and_batch_invalidation_order(self):
        # Verify fresh manager starts at 0
        from qfluentwidgets.common.design_tokens import DesignTokensManager

        fresh = DesignTokensManager()
        self.assertEqual(fresh.version(), 0)
        fresh.deleteLater()

        observed = []

        def invalidator(reasons, scope):
            # version MUST already be incremented before callback executes
            observed.append((designTokens.version(), set(reasons), scope is None))

        designTokens.registerCacheInvalidator(invalidator)
        try:
            v0 = designTokens.version()
            # Global non-batch change -> +1
            setDensity(DensityMode.COMPACT)
            self.assertEqual(designTokens.version(), v0 + 1)
            self.assertEqual(observed[-1][0], v0 + 1)
            self.assertIn("density", observed[-1][1])

            # Local widget change -> +1
            w = QWidget()
            sub_hits = []
            designTokens.subscribe(w, lambda: sub_hits.append(designTokens.version()))
            setWidgetSemanticColor(w, SemanticColor.FOCUS_RING, light="#114488", dark="#76c9ff")
            self.assertEqual(designTokens.version(), v0 + 2)
            self.assertEqual(observed[-1][0], v0 + 2)
            self.assertFalse(observed[-1][2])
            self.assertEqual(sub_hits, [v0 + 2])

            # Theme change -> +1
            setTheme(Theme.DARK, save=False)
            self.assertEqual(designTokens.version(), v0 + 3)
            self.assertEqual(observed[-1][0], v0 + 3)

            # Theme color change -> +1
            setThemeColor("#d83b01", save=False)
            self.assertEqual(designTokens.version(), v0 + 4)
            self.assertEqual(observed[-1][0], v0 + 4)

            # Batch update with multiple mutations -> EXACTLY +1 and 1 subscriber refresh
            before_batch_hits = len(sub_hits)
            with batchTokenUpdates():
                setDensity(DensityMode.COMFORTABLE)
                setReducedMotion(True)
                setMaterialMode(MaterialMode.HIGH_CONTRAST)
                setSemanticColorOverride(SemanticColor.ACCENT, light="#005a9e", dark="#76c9ff")
                setMetricOverride("spacing", 14)
                setMotionDurationOverride(MotionToken.PAGE, 180)
                # Still not dispatched inside batch
                self.assertEqual(designTokens.version(), v0 + 4)
            self.assertEqual(designTokens.version(), v0 + 5)
            self.assertEqual(observed[-1][0], v0 + 5)
            self.assertEqual(len(sub_hits), before_batch_hits + 1)
            self.assertTrue({"density", "motion", "material", "colors", "metrics"}.issubset(observed[-1][1]))

            # Empty/no-op batch -> +0
            with batchTokenUpdates():
                setDensity(DensityMode.COMFORTABLE)  # unchanged
                setReducedMotion(True)  # unchanged
            self.assertEqual(designTokens.version(), v0 + 5)

            # Material local & global reset stays monotonic
            resetDesignTokens()
            self.assertGreater(designTokens.version(), v0 + 5)
            w.deleteLater()
        finally:
            designTokens.unregisterCacheInvalidator(invalidator)

    # ------------------------------------------------------------------
    # 2. Draft schema, validation, security & JSON round-trip
    # ------------------------------------------------------------------
    def test_draft_json_roundtrip_and_security_guards(self):
        with tempfile.TemporaryDirectory(prefix="m13_draft_") as tmp:
            draft = ThemeDraft(
                schemaVersion=SCHEMA_VERSION,
                name="高对比紧凑方案",
                baseTheme="dark",
                accentColor="#0078D4",
                density="compact",
                reducedMotion=True,
                materialMode="high_contrast",
                fontFamilies=["Segoe UI", "Microsoft YaHei"],
                colors={"FOCUS_RING": {"light": "#005A9E", "dark": "#76C9FF"}},
                metrics={"controlHeight": 30, "spacing": 6},
                motionMs={"PAGE": 180},
            )
            path = Path(tmp) / "draft.json"
            save_draft_json(draft, path)
            loaded, issues = load_draft_json(path)
            self.assertIsNotNone(loaded)
            self.assertEqual([i for i in issues if i.severity == "error"], [])
            self.assertEqual(loaded.toDict(sparse=True), draft.toDict(sparse=True))

            # Unknown fields produce warnings but remain valid
            raw_unknown = draft.toDict(sparse=True)
            raw_unknown["extraVendorKey"] = {"foo": "bar"}
            raw_unknown["colors"]["UNKNOWN_COLOR"] = {"light": "#123456"}
            raw_unknown["metrics"]["unknownMetric"] = 10
            loaded_u, issues_u = parse_draft_json(json.dumps(raw_unknown))
            self.assertIsNotNone(loaded_u)
            self.assertEqual([i for i in issues_u if i.severity == "error"], [])
            self.assertGreaterEqual(len([i for i in issues_u if i.severity == "warning"]), 3)

            # Future schemaVersion rejected
            future_raw = {"schemaVersion": SCHEMA_VERSION + 5, "density": "compact"}
            loaded_f, issues_f = parse_draft_json(json.dumps(future_raw))
            self.assertIsNone(loaded_f)
            self.assertTrue(any("未来版本" in i.message for i in issues_f))

            # Malformed JSON & missing file handled gracefully
            corrupt_path = Path(tmp) / "corrupt.json"
            corrupt_path.write_text("{broken json", encoding="utf-8")
            bad, bad_issues = load_draft_json(corrupt_path)
            self.assertIsNone(bad)
            self.assertTrue(any(i.severity == "error" for i in bad_issues))
            missing, miss_issues = load_draft_json(Path(tmp) / "nope.json")
            self.assertIsNone(missing)
            self.assertTrue(any(i.severity == "error" for i in miss_issues))

            # Script / arbitrary QSS injection rejected
            for payload in ("#fff; background: red", "url(http://evil)", "<script>alert(1)</script>", "@import 'x'"):
                with self.assertRaises(ValueError):
                    parse_color_string(payload)

            inj_draft = ThemeDraft(fontFamilies=["Segoe UI; color: red"])
            inj_issues = validate_draft(inj_draft)
            self.assertTrue(any(i.severity == "error" for i in inj_issues))

            # Out-of-range metric / duration rejected
            range_raw = {
                "schemaVersion": 1,
                "metrics": {"focusRingWidth": 99},
                "motionMs": {"PAGE": -10},
                "density": "ultra_dense",
            }
            _, range_issues = parse_draft_json(json.dumps(range_raw))
            self.assertGreaterEqual(len([i for i in range_issues if i.severity == "error"]), 3)

            # Atomic apply rejects invalid draft without touching globals
            v_before = designTokens.version()
            with self.assertRaises(DraftValidationError):
                apply_draft_global(inj_draft)
            self.assertEqual(designTokens.version(), v_before)

    # ------------------------------------------------------------------
    # 3. DraftHistory undo/redo coalescing & diff
    # ------------------------------------------------------------------
    def test_history_coalescing_and_diff(self):
        base = ThemeDraft(density="standard", metrics={"spacing": 8})
        hist = DraftHistory(base)
        for val in (9, 10, 11, 12):
            d = hist.current
            d.metrics["spacing"] = val
            hist.push(d, coalesceKey="metrics.spacing")
        # All 4 drag updates collapsed to 1 undo step
        self.assertEqual(hist.depth(), 2)
        self.assertEqual(hist.current.metrics["spacing"], 12)
        hist.commitBreak()

        d2 = hist.current
        d2.metrics["spacing"] = 16
        hist.push(d2, coalesceKey="metrics.spacing")
        self.assertEqual(hist.depth(), 3)

        u1 = hist.undo()
        self.assertEqual(u1.metrics["spacing"], 12)
        u2 = hist.undo()
        self.assertEqual(u2.metrics["spacing"], 8)
        self.assertFalse(hist.canUndo())
        r1 = hist.redo()
        self.assertEqual(r1.metrics["spacing"], 12)

        diffs = diff_drafts(base, r1)
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0].path, "metrics.spacing")

    # ------------------------------------------------------------------
    # 4. Theme Designer isolation, cancel rollback, apply & narrow drawer
    # ------------------------------------------------------------------
    def test_theme_designer_isolation_cancel_apply_and_responsive(self):
        # Set pre-existing caller override that Cancel MUST preserve
        setSemanticColorOverride(SemanticColor.INFO, light="#114477", dark="#66bbff")
        setDensity(DensityMode.STANDARD)
        setTheme(Theme.LIGHT, save=False)
        _flush_events()

        designer = ThemeDesignerWidget()
        designer.resize(1160, 720)
        designer.show()
        _flush_events()

        self.assertFalse(designer.isNarrowMode())
        self.assertTrue(designer.leftPane.isVisible())

        # Edit inside designer (preview container only)
        d = designer.draft()
        d.density = "compact"
        d.reducedMotion = True
        d.materialMode = "high_contrast"
        d.colors["FOCUS_RING"] = {"light": "#005A9E", "dark": "#76C9FF"}
        d.metrics["tableRowHeight"] = 30
        d.motionMs["PAGE"] = 150
        designer.setDraft(d)
        _flush_events()

        # Global state must NOT have been polluted during editing
        self.assertEqual(density(), DensityMode.STANDARD)
        self.assertFalse(isReducedMotion())
        self.assertEqual(materialMode(), MaterialMode.SOLID)
        # Isolated preview container reflects edits immediately
        self.assertEqual(designTokens.resolveDensity(designer.previewContainer), DensityMode.COMPACT)
        self.assertEqual(
            semanticColor(SemanticColor.FOCUS_RING, Theme.LIGHT, designer.previewContainer).name().lower(),
            "#005a9e",
        )

        # Cancel restores pre-open state & keeps caller's INFO override intact
        designer.cancel()
        _flush_events()
        self.assertEqual(density(), DensityMode.STANDARD)
        self.assertEqual(semanticColor(SemanticColor.INFO, Theme.LIGHT).name().lower(), "#114477")
        designer.cleanup()
        designer.close()
        designer.deleteLater()

        # Apply commits atomically in 1 batch and repeated Apply is safe
        dlg = ThemeDesignerDialog()
        w = dlg.designer
        dlg.resize(760, 680)  # Narrow mode (<860): single-page settings/preview switch
        dlg.show()
        _flush_events()
        self.assertTrue(w.isNarrowMode())
        self.assertTrue(w.narrowSwitchWrap.isVisible())
        self.assertTrue(w.narrowFeedbackBar.isVisible())
        # Default page is Settings
        self.assertTrue(w.leftPane.isVisible())
        self.assertFalse(w.rightPane.isVisible())
        # Switch to Preview and return -> restores edit focus & scroll position
        w.selectCategory("metrics")
        scroll = w._cat_scrolls["metrics"]
        scroll.verticalScrollBar().setValue(120)
        spin = w._metric_rows["metrics.tableRowHeight"][1]["spin"]
        spin.setFocus()
        _flush_events()
        saved_val = scroll.verticalScrollBar().value()
        w.showNarrowPage("preview")
        _flush_events()
        self.assertTrue(w.rightPane.isVisible())
        self.assertFalse(w.leftPane.isVisible())
        w.showNarrowPage("settings")
        _flush_events()
        self.assertTrue(w.leftPane.isVisible())
        self.assertFalse(w.rightPane.isVisible())
        self.assertEqual(scroll.verticalScrollBar().value(), saved_val)
        w.selectCategory("common")

        d2 = w.draft()
        d2.density = "comfortable"
        d2.colors["FOCUS_RING"] = {"light": "#005A9E", "dark": "#76C9FF"}
        d2.motionMs["PAGE"] = 180
        w.setDraft(d2)

        v_before_apply = designTokens.version()
        ok, issues = w.apply()
        self.assertTrue(ok, issues)
        self.assertEqual(designTokens.version(), v_before_apply + 1)
        self.assertEqual(density(), DensityMode.COMFORTABLE)
        self.assertEqual(semanticColor(SemanticColor.FOCUS_RING, Theme.LIGHT).name().lower(), "#005a9e")
        self.assertEqual(motionDuration(MotionToken.PAGE), 180)
        # Pre-existing INFO override still preserved
        self.assertEqual(semanticColor(SemanticColor.INFO, Theme.LIGHT).name().lower(), "#114477")

        # Repeated Apply succeeds without error
        ok2, _ = w.apply()
        self.assertTrue(ok2)

        # Single-token reset removes only FOCUS_RING override
        w._active_category = "colors"
        w._active_token_key = "FOCUS_RING"
        self.assertTrue(w.resetCurrentToken())
        self.assertNotIn("FOCUS_RING", w.draft().colors)
        self.assertEqual(w.draft().density, "comfortable")

        dlg.close()
        dlg.deleteLater()

        # Verify draft_from_widget round-trip
        box = QWidget()
        apply_draft_to_widget(box, ThemeDraft(density="compact", metrics={"spacing": 5}))
        exported = draft_from_widget(box)
        self.assertEqual(exported.density, "compact")
        self.assertEqual(exported.metrics["spacing"], 5)
        clearWidgetDesignOverrides(box)
        box.deleteLater()

    # ------------------------------------------------------------------
    # 5. Accessibility, contrast, high-contrast & material fallback
    # ------------------------------------------------------------------
    def test_wcag_contrast_high_contrast_and_material_fallback(self):
        self.assertAlmostEqual(contrast_ratio(QColor("#000000"), QColor("#ffffff")), 21.0, places=1)
        self.assertEqual(wcag_grade(21.0), "AAA")
        self.assertEqual(wcag_grade(4.6), "AA")
        self.assertEqual(wcag_grade(2.5), "FAIL")

        # High-contrast mode passes every core pair in both themes
        setMaterialMode(MaterialMode.HIGH_CONTRAST)
        for theme_enum in (Theme.LIGHT, Theme.DARK):
            results = audit_theme_contrast(theme_enum)
            failed = [r for r in results if not r.passed]
            self.assertEqual(failed, [], f"High contrast failures in {theme_enum}: {failed}")

        # Material fallback on offscreen / unsupported build
        caps = detect_material_support()
        self.assertTrue(caps.isOffscreen)
        fake_no_fx = MaterialCapabilities("offscreen", True, 0, False, False, False, "offscreen")
        eff_m, note_m = resolve_effective_material(MaterialMode.MICA, caps=fake_no_fx)
        self.assertEqual(eff_m, MaterialMode.SOLID)
        self.assertIn("降级", note_m)
        eff_a, _ = resolve_effective_material(MaterialMode.ACRYLIC, caps=fake_no_fx)
        self.assertEqual(eff_a, MaterialMode.SOLID)

        fake_win11 = MaterialCapabilities("windows", False, 22631, True, True, False, "win11")
        self.assertEqual(resolve_effective_material(MaterialMode.MICA, caps=fake_win11)[0], MaterialMode.MICA)
        self.assertEqual(resolve_effective_material(MaterialMode.ACRYLIC, caps=fake_win11)[0], MaterialMode.ACRYLIC)

        # Audit metadata non-empty
        self.assertGreaterEqual(len(build_token_audit_rows()), 8)
        summary = token_catalog_summary()
        self.assertGreaterEqual(summary["semanticColors"], 25)
        self.assertGreaterEqual(summary["metrics"], 50)

    # ------------------------------------------------------------------
    # 6. Old & new theme compatibility + QSS adapter refresh
    # ------------------------------------------------------------------
    def test_legacy_qss_compat_and_scoped_adapter(self):
        legacy = "QPushButton { color: white; background: --ThemeColorPrimary; border: 1px solid --ThemeColorDark1; font-family: --FontFamilies; }"
        setSemanticColorOverride(SemanticColor.ACCENT, light="#123456", dark="#78aaff")
        out_light = render_legacy_compat_qss(legacy, theme=Theme.LIGHT)
        out_dark = render_legacy_compat_qss(legacy, theme=Theme.DARK)
        self.assertIn("#123456", out_light.lower())
        self.assertIn("#78aaff", out_dark.lower())
        self.assertNotIn("--ThemeColor", out_light)
        self.assertNotIn("--FontFamilies", out_light)

        host = QWidget()
        host.setObjectName("ScopedHost")
        adapter = ThemeQssAdapter(host, scope="#ScopedHost")
        initial_count = adapter.refreshCount
        with batchTokenUpdates():
            setDensity(DensityMode.COMPACT)
            setMetricOverride("focusRingWidth", 3)
        self.assertEqual(adapter.refreshCount, initial_count + 1)
        self.assertIn("3px solid", host.styleSheet())
        adapter.detach()
        setDensity(DensityMode.STANDARD)
        self.assertEqual(adapter.refreshCount, initial_count + 1)
        host.deleteLater()

    # ------------------------------------------------------------------
    # 7. StateSpecimenPanel interactions & 24-combo screenshot matrix
    # ------------------------------------------------------------------
    def test_specimen_states_motion_and_24_combo_matrix(self):
        panel = StateSpecimenPanel(themeOverride=Theme.LIGHT)
        panel.resize(900, 760)
        panel.show()
        _flush_events()

        # Inline error linked to field and cleared on fix
        self.assertTrue(panel.errorField.property("m13Error"))
        self.assertTrue(bool(panel.errorField.accessibleDescription()))
        panel.errorField.setText("DEV-1001")
        _flush_events()
        self.assertFalse(panel.errorField.property("m13Error"))
        self.assertEqual(panel.errorField.accessibleDescription(), "")

        # Disabled items cannot be edited/clicked
        self.assertFalse(panel.disabledField.isEnabled())
        self.assertFalse(panel.navButtons[3].isEnabled())
        self.assertFalse(panel.cmdButtons[3].isEnabled())

        # Reduced motion reaches final state and fires callback EXACTLY ONCE
        setReducedMotion(True)
        callbacks = []
        dur = panel.triggerMotionProbe(on_finished=lambda: callbacks.append(1))
        self.assertEqual(dur, 0)
        self.assertEqual(panel.motionTrack.value(), 100)
        self.assertEqual(len(callbacks), 1)
        dur2 = panel.triggerMotionProbe(on_finished=lambda: callbacks.append(2))
        self.assertEqual(dur2, 0)
        self.assertEqual(panel.motionTrack.value(), 0)
        self.assertEqual(len(callbacks), 2)

        # Accessibility scan reports zero missing-name warnings on specimen controls
        a11y_issues = [i for i in audit_widget_accessibility(panel) if i.severity == "warning"]
        self.assertEqual(a11y_issues, [], f"Missing accessible labels: {a11y_issues}")

        # 24-combination matrix: 2 themes × 3 densities × 4 logical DPI scales
        # (offscreen logical DPR verification; native multi-monitor recorded as unverified boundary)
        combos = 0
        expected_row_h = {
            DensityMode.COMPACT: 28,
            DensityMode.STANDARD: 36,
            DensityMode.COMFORTABLE: 44,
        }
        for theme_enum in (Theme.LIGHT, Theme.DARK):
            panel.setThemeOverride(theme_enum)
            for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
                setDensity(mode)
                _flush_events()
                self.assertEqual(panel.dataGrid.rowHeight(0), expected_row_h[mode])
                for scale in (1.0, 1.25, 1.5, 2.0):
                    img = QImage(int(round(900 * scale)), int(round(700 * scale)), QImage.Format_ARGB32)
                    img.setDevicePixelRatio(scale)
                    img.fill(Qt.transparent)
                    painter = QPainter(img)
                    try:
                        panel.render(painter, QPoint(0, 0))
                    finally:
                        painter.end()
                    self.assertFalse(img.isNull())
                    self.assertGreater(img.width(), 0)
                    combos += 1
        self.assertEqual(combos, 24)
        snap = dpi_scale_snapshot(panel)
        self.assertGreater(snap.lineHeightPx, 0)

        panel.cleanup()
        panel.close()
        panel.deleteLater()

    # ------------------------------------------------------------------
    # 8. Gallery top bar entry & composite demo smoke + slim import check
    # ------------------------------------------------------------------
    def test_gallery_entry_demo_smoke_and_slim_imports(self):
        from examples.liber_gallery.gallery_window import LiberGalleryWindow

        win = LiberGalleryWindow()
        win.show()
        _flush_events()
        self.assertTrue(hasattr(win, "themeDesignerBtn"))
        dlg = win.openThemeDesigner()
        _flush_events()
        self.assertIsInstance(dlg, ThemeDesignerDialog)
        # Re-opening returns same active dialog
        self.assertIs(win.openThemeDesigner(), dlg)
        dlg.reject()
        _flush_events()
        win.close()
        win.deleteLater()

        from examples.layout.theme_designer_demo import ThemeDesignerDemoWindow

        demo = ThemeDesignerDemoWindow()
        demo.show()
        _flush_events()
        self.assertFalse(demo.grab().isNull())
        demo.close()
        demo.deleteLater()

        # Verify all M13 modules import cleanly without optional heavy dependencies
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = REPO_ROOT
        code = (
            "import sys; sys.path.insert(0, %r)\n"
            "class Block:\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if name.split('.')[0] in ('numpy','vispy','scipy','PIL','colorthief','OpenGL'):\n"
            "            raise ModuleNotFoundError(name)\n"
            "        return None\n"
            "sys.meta_path.insert(0, Block())\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "from qfluentwidgets.common import design_tokens, theme_draft, theme_a11y, theme_qss_adapter\n"
            "from qfluentwidgets.components.theme_designer import ThemeDesignerWidget, StateSpecimenPanel\n"
            "assert design_tokens.designTokens.version() >= 0\n"
            "print('SLIM_OK')\n"
        ) % REPO_ROOT
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("SLIM_OK", proc.stdout)

    # ------------------------------------------------------------------
    # 9. Unified catalog completeness, ranked search & non-destructive edits
    # ------------------------------------------------------------------
    def test_catalog_chinese_completeness_and_ranked_search(self):
        from qfluentwidgets.common.design_tokens import DENSITY_METRICS
        from qfluentwidgets.components.theme_designer.catalog import (
            COLOR_META,
            DENSITY_LABELS,
            MATERIAL_LABELS,
            METRIC_META,
            MOTION_LABELS,
            search_catalog,
        )

        # Zero missing Chinese labels across all enums & metrics
        self.assertEqual(set(SemanticColor) - set(COLOR_META.keys()), set())
        all_metrics = {k for d in DENSITY_METRICS.values() for k in d.keys()}
        self.assertEqual(all_metrics - set(METRIC_META.keys()), set())
        self.assertEqual(set(MotionToken) - set(MOTION_LABELS.keys()), set())
        self.assertEqual(set(MaterialMode) - set(MATERIAL_LABELS.keys()), set())
        self.assertEqual(set(DensityMode) - set(DENSITY_LABELS.keys()), set())

        # Exact/priority search ranking
        row_hits = search_catalog("行高")
        self.assertGreaterEqual(len(row_hits), 1)
        self.assertEqual(row_hits[0].key, "tableRowHeight")
        self.assertIn("表格", row_hits[0].fullPathLabel)

        press_hits = search_catalog("PRESS")
        press_keys = {e.key for e in press_hits}
        self.assertIn("PRESS", press_keys)
        self.assertIn("BG_PRESSED", press_keys)
        self.assertEqual(press_hits[0].key, "PRESS")

        # UI search flow, empty state, clear, and scroll/focus preservation
        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()

        w.tokenSearch.setText("不存在的设置XYZ")
        _flush_events()
        self.assertEqual(w.leftStack.currentIndex(), 5)
        self.assertTrue(w.searchEmptyFrame.isVisible())

        w.tokenSearch.clear()
        _flush_events()
        self.assertEqual(w.leftStack.currentIndex(), 0)

        w._jump_to_entry("metrics.tableRowHeight")
        _flush_events()
        scroll = w._cat_scrolls["metrics"]
        scroll.verticalScrollBar().setValue(80)
        spin = w._metric_rows["metrics.tableRowHeight"][1]["spin"]
        spin.setFocus()
        row_obj_before = w._metric_rows["metrics.tableRowHeight"][0]
        pos_before = scroll.verticalScrollBar().value()
        spin.setValue(44)
        _flush_events()
        self.assertIs(w._metric_rows["metrics.tableRowHeight"][0], row_obj_before)
        self.assertEqual(scroll.verticalScrollBar().value(), pos_before)
        self.assertEqual(w.draft().metrics["tableRowHeight"], 44)
        self.assertEqual(w.specimenPanel.dataGrid.rowHeight(0), 44)

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 10. All 7 motion tokens, reducedMotion 0ms/restore & no callback leak
    # ------------------------------------------------------------------
    def test_all_seven_motion_tokens_reduced_motion_and_replay_no_leak(self):
        from qfluentwidgets.components.theme_designer.catalog import MOTION_LABELS
        from qfluentwidgets.components.theme_designer.editors import NonLinearMotionSlider

        # Piecewise slider round-trip across full 0–5000 ms including skeleton 1200 ms
        for ms in (0, 80, 140, 250, 500, 1200, 2600, 5000):
            pos = NonLinearMotionSlider.msToSlider(ms)
            self.assertGreaterEqual(pos, 0)
            self.assertLessEqual(pos, NonLinearMotionSlider.SLIDER_MAX)
            back = NonLinearMotionSlider.sliderToMs(pos)
            self.assertAlmostEqual(back, ms, delta=10)

        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        w.selectCategory("motion")
        _flush_events()

        mp = w.specimenPanel.motionContextPreview
        # Verify all 7 tokens bind accurately and play button matches Chinese name
        for tok in MotionToken:
            zh = MOTION_LABELS[tok][0]
            w._jump_to_entry(f"motionMs.{tok.name}")
            _flush_events()
            self.assertIn(zh, mp.playBtn.text())
            self.assertIn(zh, w.previewScopeLabel.text())

        # Set PRESS=140ms while PAGE stays 250ms -> playing PRESS reads 140ms
        w._jump_to_entry("motionMs.PRESS")
        d = w.draft()
        d.motionMs["PRESS"] = 140
        d.motionMs["PAGE"] = 250
        w.setDraft(d)
        _flush_events()
        dur = mp.play()
        self.assertEqual(dur, 140)

        # Rapid repeated replay -> only the latest callback fires once
        cb_hits = []
        mp.play(on_finished=lambda: cb_hits.append("first"))
        mp.play(on_finished=lambda: cb_hits.append("second"))
        mp.play(on_finished=lambda: cb_hits.append("third"))
        # Wait past 140 ms for final animation to finish
        _flush_events(260)
        self.assertEqual(cb_hits, ["third"])

        # Reduced motion pauses at 0 ms, preserves 140 ms, shows recovery action
        d2 = w.draft()
        d2.reducedMotion = True
        w.setDraft(d2)
        _flush_events()
        self.assertEqual(mp.effectiveDuration(), 0)
        self.assertEqual(mp.play(), 0)
        self.assertTrue(mp.reducedBanner.isVisible())
        self.assertIn("140 ms", mp.reducedMsgLabel.text())
        self.assertEqual(w._motion_rows["motionMs.PRESS"][0].badgeLabel.text(), "已暂停")

        # Click "关闭减少动效" -> restores 140 ms
        mp.disableReducedBtn.click()
        _flush_events()
        self.assertFalse(w.draft().reducedMotion)
        self.assertEqual(mp.effectiveDuration(), 140)

        # Manual 0 ms shows "已设为立即完成"
        d3 = w.draft()
        d3.motionMs["PRESS"] = 0
        w.setDraft(d3)
        _flush_events()
        self.assertIn("立即完成", w._motion_rows["motionMs.PRESS"][0].badgeLabel.text())

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 11. Accent isolation, slot-only clear (dark intact), compare & font isolation
    # ------------------------------------------------------------------
    def test_accent_slot_clear_compare_original_and_font_isolation(self):
        # Pre-existing custom purple light & dark ACCENT overrides
        setSemanticColorOverride(SemanticColor.ACCENT, light="#744DA9", dark="#9966CC")
        setMetricOverride("tableRowHeight", 42)
        orig_fonts = list(qconfig.get(qconfig.fontFamilies))
        _flush_events()

        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()

        # Select blue accent: global unchanged, light preview still purple with warning
        w._set_accent_color("#0078D4")
        _flush_events()
        self.assertEqual(qconfig.get(qconfig.themeColor).name().lower(), "#009faa")
        self.assertEqual(
            semanticColor(SemanticColor.ACCENT, Theme.LIGHT, w.previewContainer).name().lower(),
            "#744da9",
        )
        self.assertTrue(w.commonAccentOverrideNote.isVisible())

        # Clear ONLY light slot -> light follows #0078D4, dark stays #9966CC
        w._clear_color_slot_for_path("colors.ACCENT", "light")
        _flush_events()
        self.assertEqual(
            semanticColor(SemanticColor.ACCENT, Theme.LIGHT, w.previewContainer).name().lower(),
            "#0078d4",
        )
        self.assertEqual(
            semanticColor(SemanticColor.ACCENT, Theme.DARK, w.previewContainer).name().lower(),
            "#9966cc",
        )
        # Global still purple until applied
        self.assertEqual(semanticColor(SemanticColor.ACCENT, Theme.LIGHT).name().lower(), "#744da9")

        # Undo restores light purple in 1 step
        self.assertTrue(w.undo())
        _flush_events()
        self.assertEqual(
            semanticColor(SemanticColor.ACCENT, Theme.LIGHT, w.previewContainer).name().lower(),
            "#744da9",
        )
        self.assertTrue(w.redo())
        _flush_events()

        # Apply commits light slot removal globally, keeps dark #9966CC!
        ok, _ = w.apply()
        self.assertTrue(ok)
        self.assertEqual(semanticColor(SemanticColor.ACCENT, Theme.LIGHT).name().lower(), "#0078d4")
        self.assertEqual(semanticColor(SemanticColor.ACCENT, Theme.DARK).name().lower(), "#9966cc")

        # Compare original & preview mode switcher add ZERO history entries
        depth_before = w.history().depth()
        w.compareBtn.setChecked(True)
        w.previewModeCombo.setCurrentIndex(2)  # 仅看深色
        _flush_events()
        self.assertTrue(w.originalBanner.isVisible())
        self.assertEqual(w.history().depth(), depth_before)
        self.assertEqual(w.draft().baseTheme, "light")

        # Font change stays local to preview until applied
        w._on_fonts_changed(["Consolas", "Microsoft YaHei"])
        _flush_events()
        # Editing automatically exits compare-original mode
        self.assertFalse(w.compareBtn.isChecked())
        self.assertEqual(list(qconfig.get(qconfig.fontFamilies)), orig_fonts)
        self.assertEqual(designTokens.resolveFontFamilies(w.previewContainer), ["Consolas", "Microsoft YaHei"])

        # Restore original vs Use default on custom metric (42 px)
        w._use_default_for_path("metrics.tableRowHeight")
        _flush_events()
        self.assertNotIn("tableRowHeight", w.draft().metrics)
        self.assertEqual(designTokens.resolveMetric("tableRowHeight", w.previewContainer), 36)
        w._restore_original_for_path("metrics.tableRowHeight")
        _flush_events()
        self.assertEqual(w.draft().metrics["tableRowHeight"], 42)

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 12. Invalid input guard, config save scope, save failure & conflicts
    # ------------------------------------------------------------------
    def test_validation_guard_config_scope_conflicts_and_merge(self):
        from qfluentwidgets.common.theme_draft import (
            detect_draft_conflicts,
            merge_drafts,
            resolve_three_way_draft,
        )

        # Merge preserves absent fields & untouched color slot
        base = ThemeDraft(
            accentColor="#009FAA",
            density="standard",
            colors={"FOCUS_RING": {"light": "#111111", "dark": "#222222"}},
            metrics={"spacing": 8},
        )
        partial = ThemeDraft(
            colors={"FOCUS_RING": {"light": "#334455"}},
            metrics={"tableRowHeight": 40},
        )
        merged = merge_drafts(base, partial)
        self.assertEqual(merged.accentColor, "#009FAA")
        self.assertEqual(merged.density, "standard")
        self.assertEqual(merged.colors["FOCUS_RING"], {"light": "#334455", "dark": "#222222"})
        self.assertEqual(merged.metrics, {"spacing": 8, "tableRowHeight": 40})

        # 3-way external edit conflict detection & preservation
        ext = base.copy()
        ext.density = "compact"  # independent external change
        ext.metrics["spacing"] = 10  # conflicting change
        user = base.copy()
        user.metrics["spacing"] = 14  # conflicting change
        user.motionMs["PRESS"] = 120  # independent user change
        conflicts = detect_draft_conflicts(base, ext, user)
        self.assertEqual([c.path for c in conflicts], ["metrics.spacing"])
        resolved = resolve_three_way_draft(base, ext, user, {"metrics.spacing": "external"})
        self.assertEqual(resolved.density, "compact")
        self.assertEqual(resolved.metrics["spacing"], 10)
        self.assertEqual(resolved.motionMs["PRESS"], 120)

        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()

        # Non-basic change disables saveConfigCheck with honest message
        d_m = w.draft()
        d_m.motionMs["PRESS"] = 150
        w.setDraft(d_m)
        _flush_events()
        self.assertFalse(w.saveConfigCheck.isEnabled())
        self.assertIn("导出草稿", w.validationLabel.text())

        # Mixed change re-enables saveConfigCheck with remainder hint
        d_mix = w.draft()
        d_mix.accentColor = "#0078D4"
        w.setDraft(d_mix)
        _flush_events()
        self.assertTrue(w.saveConfigCheck.isEnabled())
        self.assertIn("其余设置", w.validationLabel.text())

        # Cancel MUST preserve external global updates (no stale overwrite!)
        setDensity(DensityMode.COMFORTABLE)
        w.cancel()
        _flush_events()
        self.assertEqual(density(), DensityMode.COMFORTABLE)
        setDensity(DensityMode.STANDARD)

        # Invalid color keeps text, disables Apply & Export, shows Locate Error
        w._jump_to_entry("colors.ERROR")
        edit = w._color_rows["colors.ERROR"][1]["edit"]
        edit.setText("not-a-color")
        w._on_color_edit_finished("colors.ERROR")
        _flush_events()
        self.assertEqual(edit.text(), "not-a-color")
        self.assertFalse(w.applyBtn.isEnabled())
        self.assertFalse(w.exportBtn.isEnabled())
        self.assertTrue(w.locateErrorBtn.isVisible())
        edit.setText("")
        w._on_color_edit_finished("colors.ERROR")
        _flush_events()
        self.assertTrue(w.applyBtn.isEnabled())

        # Config save failure reports "已应用，配置未保存" without rolling back runtime
        w.saveConfigCheck.setChecked(True)
        orig_save = qconfig.save

        def _boom():
            raise OSError("模拟磁盘只读")

        qconfig.save = _boom
        try:
            ok, _ = w.apply()
            _flush_events()
            self.assertTrue(ok)
            self.assertEqual(qconfig.get(qconfig.themeColor).name().lower(), "#0078d4")
            self.assertIn("已应用，配置未保存", w.validationLabel.text())
            self.assertTrue(w.retrySaveBtn.isVisible())
        finally:
            qconfig.save = orig_save

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 13. Basic config save -> fresh subprocess reload & 24 design matrix
    # ------------------------------------------------------------------
    def test_basic_config_persists_new_process_and_24_mode_matrix(self):
        with tempfile.TemporaryDirectory(prefix="m13_cfg_") as tmp:
            cfg_path = Path(tmp) / "app_config.json"
            orig_file = qconfig._cfg.file
            try:
                qconfig._cfg.file = cfg_path
                apply_draft_global(
                    ThemeDraft(
                        baseTheme="dark",
                        accentColor="#0078D4",
                        fontFamilies=["Microsoft YaHei", "Segoe UI"],
                    ),
                    saveConfig=True,
                )
                self.assertTrue(cfg_path.exists())

                code = (
                    "import sys; sys.path.insert(0, %r)\n"
                    "from PySide6.QtWidgets import QApplication\n"
                    "app = QApplication([])\n"
                    "from qfluentwidgets.common.config import qconfig, Theme\n"
                    "qconfig.load(%r)\n"
                    "assert qconfig.get(qconfig.themeMode) == Theme.DARK\n"
                    "assert qconfig.get(qconfig.themeColor).name().lower() == '#0078d4'\n"
                    "assert qconfig.get(qconfig.fontFamilies) == ['Microsoft YaHei', 'Segoe UI']\n"
                    "print('PERSIST_OK')\n"
                ) % (REPO_ROOT, str(cfg_path))
                env = os.environ.copy()
                env["QT_QPA_PLATFORM"] = "offscreen"
                env["PYTHONPATH"] = REPO_ROOT
                proc = subprocess.run(
                    [sys.executable, "-B", "-c", code],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
                self.assertIn("PERSIST_OK", proc.stdout)
            finally:
                qconfig._cfg.file = orig_file

        # 24 combinations: 2 themes × 3 densities × 4 materials inside designer preview
        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()
        combos = 0
        for bt in ("light", "dark"):
            for dm in ("compact", "standard", "comfortable"):
                for mm in ("solid", "mica", "acrylic", "high_contrast"):
                    d = w.draft()
                    d.baseTheme = bt
                    d.density = dm
                    d.materialMode = mm
                    w.setDraft(d)
                    self.assertEqual(designTokens.resolveDensity(w.previewContainer), DensityMode(dm))
                    self.assertEqual(designTokens.resolveMaterialMode(w.previewContainer), MaterialMode(mm))
                    combos += 1
        self.assertEqual(combos, 24)

        # Responsive breakpoints: wide / medium / narrow
        w.resize(1440, 900); _flush_events()
        self.assertTrue(w.importBtn.isVisible())
        self.assertFalse(w.moreMenuBtn.isVisible())
        w.resize(960, 700); _flush_events()
        self.assertFalse(w.importBtn.isVisible())
        self.assertTrue(w.moreMenuBtn.isVisible())
        self.assertTrue(w.leftPane.isVisible() and w.rightPane.isVisible())
        w.resize(760, 680); _flush_events()
        self.assertTrue(w.narrowSwitchWrap.isVisible())

        # Esc clears search before cancelling
        w.tokenSearch.setText("圆角")
        _flush_events()
        w.handleEscape()
        _flush_events()
        self.assertEqual(w.tokenSearch.text(), "")

        # Ctrl+F focuses search
        w._focus_search()
        _flush_events()
        self.assertTrue(w.tokenSearch.hasFocus() or w.isActiveWindow() is False)

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 14. Dark-mode chrome semantic contrast & live theme-switch refresh
    # ------------------------------------------------------------------
    def test_dark_chrome_semantic_colors_and_live_theme_switch(self):
        from qfluentwidgets.components.theme_designer.editors import (
            ImportDiffDialog,
            chrome_palette,
        )

        # Verify every semantic foreground role passes WCAG AA (>=4.5:1) on both Light & Dark chrome
        for is_dark in (False, True):
            pal = chrome_palette(is_dark)
            panel = QColor(pal["panelBg"])
            for role in ("fg", "muted", "link", "success", "warning", "error"):
                ratio = contrast_ratio(QColor(pal[role]), panel)
                self.assertGreaterEqual(
                    ratio, 4.5, f"Role {role} ({pal[role]}) on {panel.name()} ratio={ratio:.2f}"
                )
            warn_ratio = contrast_ratio(QColor(pal["warningFgOnBg"]), QColor(pal["warningBg"]))
            self.assertGreaterEqual(warn_ratio, 4.5, f"Warning banner ratio={warn_ratio:.2f}")

        banned_hex = ("#666666", "#888888", "#707070", "#7a4b00", "#9a6700", "#fff8c5", "#c42b1c", "#107c10")

        setTheme(Theme.DARK, save=False)
        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()

        # Trigger dynamic search results & inspect drawer & warning banner under Dark host
        w.tokenSearch.setText("圆角")
        w.inspectBtn.setChecked(True)
        w.compareBtn.setChecked(True)
        _flush_events()

        dark_pal = chrome_palette(True)
        checked_widgets = [
            w.previewNoteLabel,
            w.previewSourceNote,
            w.accentHexLabel,
            w._ac_hint_label,
            w._rm_hint_label,
            w.materialStatusLabel,
            w.searchResultHeader,
            w.commonFontValueLabel,
            w.commonMaterialValueLabel,
            w.viewCustomMetricsBtn,
            w.locateErrorBtn,
            w.originalBanner,
            w.inspectionDrawer.techLabel,
            w.fontStackEditor.availabilityLabel,
            w.fontStackEditor.errorLabel,
            w.validationLabel,
        ]
        # Include an inline color row, metric row, motion row, and tick label
        color_row, color_ctx = w._color_rows["colors.ACCENT"]
        motion_row, motion_ctx = w._motion_rows["motionMs.PRESS"]
        checked_widgets.extend([
            color_row.valueLabel,
            color_row.descLabel,
            color_row.origLabel,
            color_row.moreToggleBtn,
            color_row.techInfoLabel,
            color_row.restoreOrigBtn,
            color_ctx["overrideBanner"],
            color_ctx["errLabel"],
            motion_row.badgeLabel,
            motion_ctx["note"],
            *motion_ctx["slider"]._tick_labels,
        ])

        for widget in checked_widgets:
            ss = widget.styleSheet().lower()
            for bad in banned_hex:
                self.assertNotIn(bad, ss, f"{widget} kept low-contrast color {bad}: {ss}")

        # Verify dark links/errors/muted use dark semantic palette values
        self.assertIn(dark_pal["muted"].lower(), w._ac_hint_label.styleSheet().lower())
        self.assertIn(dark_pal["link"].lower(), color_row.restoreOrigBtn.styleSheet().lower())
        self.assertIn(dark_pal["link"].lower(), w.viewCustomMetricsBtn.styleSheet().lower())
        self.assertIn(dark_pal["error"].lower(), color_ctx["errLabel"].styleSheet().lower())
        self.assertIn(dark_pal["warningbg"].lower() if "warningbg" in dark_pal else dark_pal["warningBg"].lower(), w.originalBanner.styleSheet().lower())

        # Search result button created while in Dark mode uses dark fg color
        self.assertGreater(len(w._search_result_buttons), 0)
        self.assertIn(dark_pal["fg"].lower(), w._search_result_buttons[0].styleSheet().lower())

        # ImportDiffDialog warning boxes obey current Dark host palette
        from qfluentwidgets.common.theme_draft import ValidationIssue

        dlg = ImportDiffDialog(
            w.draft(),
            ThemeDraft(metrics={"spacing": 12}),
            [ValidationIssue("warning", "extra", "未知字段")],
            [],
            w,
        )
        self.assertIn(dark_pal["warningBg"].lower(), dlg.removedWarnLabel.styleSheet().lower())
        self.assertNotIn("#fff8c5", dlg.removedWarnLabel.styleSheet().lower())
        self.assertNotIn("#9a6700", dlg.removedWarnLabel.styleSheet().lower())
        dlg.reject()
        dlg.deleteLater()

        # Live host theme switch Dark -> Light immediately updates existing controls
        light_pal = chrome_palette(False)
        setTheme(Theme.LIGHT, save=False)
        _flush_events()
        self.assertIn(light_pal["muted"].lower(), w._ac_hint_label.styleSheet().lower())
        self.assertIn(light_pal["link"].lower(), color_row.restoreOrigBtn.styleSheet().lower())
        self.assertIn(light_pal["warningBg"].lower(), w.originalBanner.styleSheet().lower())
        self.assertIn(light_pal["fg"].lower(), w._search_result_buttons[0].styleSheet().lower())

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 15. UI feedback fixes: Fluent SpinBox/ScrollArea/ComboBox/Menu,
    #     real window material contract & fallback, demo example clarity
    # ------------------------------------------------------------------
    def test_ui_feedback_fixes_fluent_controls_material_and_demo_clarity(self):
        from unittest import mock

        from qfluentwidgets.common.theme_a11y import (
            WindowMaterialApplyResult,
            apply_window_material_effect,
        )
        from qfluentwidgets.components.theme_designer.editors import ConflictResolveDialog
        from qfluentwidgets.common.theme_draft import DraftConflict
        from qfluentwidgets.components.widgets.button import DropDownPushButton
        from qfluentwidgets.components.widgets.combo_box import ComboBox
        from qfluentwidgets.components.widgets.menu import RoundMenu
        from qfluentwidgets.components.widgets.scroll_area import ScrollArea
        from qfluentwidgets.components.widgets.spin_box import SpinBox

        w = ThemeDesignerWidget()
        w.resize(1180, 740)
        w.show()
        _flush_events()

        # (1) All numeric spin boxes are Fluent SpinBox with proper step/range & buttons
        metric_spin = w._metric_rows["metrics.tableRowHeight"][1]["spin"]
        motion_spin = w._motion_rows["motionMs.PRESS"][1]["spin"]
        for sp in (metric_spin, motion_spin):
            self.assertIsInstance(sp, SpinBox)
            self.assertTrue(hasattr(sp, "upButton") and hasattr(sp, "downButton"))
        old_val = metric_spin.value()
        metric_spin.stepUp()
        self.assertEqual(metric_spin.value(), min(old_val + 1, metric_spin.maximum()))
        metric_spin.stepDown()
        self.assertEqual(metric_spin.value(), old_val)
        self.assertGreaterEqual(motion_spin.maximum(), 5000)

        # Survives host theme switch cleanly
        setTheme(Theme.DARK, save=False)
        _flush_events()
        self.assertIsInstance(metric_spin, SpinBox)
        setTheme(Theme.LIGHT, save=False)
        _flush_events()

        # (3) All scroll areas are Fluent ScrollArea (including specimen panel & tab strip)
        self.assertIsInstance(w.tabScroll, ScrollArea)
        for cid, sc in w._cat_scrolls.items():
            self.assertIsInstance(sc, ScrollArea, f"Category {cid} is not Fluent ScrollArea")
            self.assertTrue(hasattr(sc, "scrollDelagate"))
        self.assertIsInstance(w.specimenPanel, ScrollArea)
        self.assertTrue(hasattr(w.specimenPanel, "scrollDelagate"))
        # Scroll API compatibility preserved
        w.selectCategory("metrics")
        msc = w._cat_scrolls["metrics"]
        msc.verticalScrollBar().setValue(60)
        self.assertGreaterEqual(msc.verticalScrollBar().value(), 0)

        # (4) Preview mode ComboBox & More DropDownPushButton/RoundMenu are Fluent controls
        self.assertIsInstance(w.previewModeCombo, ComboBox)
        self.assertEqual(w.previewModeCombo.itemData(0), "follow")
        self.assertEqual(w.previewModeCombo.itemData(1), "light")
        self.assertEqual(w.previewModeCombo.itemData(2), "dark")
        w.previewModeCombo.setCurrentIndex(2)
        _flush_events()
        self.assertEqual(w._effective_preview_theme(), Theme.DARK)
        w.previewModeCombo.setCurrentIndex(0)
        _flush_events()

        self.assertIsInstance(w.moreMenuBtn, DropDownPushButton)
        self.assertIsInstance(w.moreMenuBtn.menu(), RoundMenu)
        action_texts = [a.text() for a in w.moreMenuBtn.menu().actions()]
        self.assertTrue(any("导入" in t for t in action_texts))
        self.assertTrue(any("导出" in t for t in action_texts))

        # ConflictResolveDialog combo is Fluent ComboBox
        cdlg = ConflictResolveDialog(
            [DraftConflict("metrics.spacing", "间距", "8", "10", "12")],
            preserved_count=1,
            parent=w,
        )
        self.assertEqual(len(cdlg._combos), 1)
        self.assertIsInstance(cdlg._combos[0][1], ComboBox)
        self.assertEqual(cdlg.choices()["metrics.spacing"], "draft")
        cdlg._combos[0][1].setCurrentIndex(1)
        self.assertEqual(cdlg.choices()["metrics.spacing"], "external")
        cdlg.reject()
        cdlg.deleteLater()

        # (2) Window material: offscreen honest fallback + mocked native enable & cancel restore
        res_off = apply_window_material_effect(w, MaterialMode.MICA, is_dark=False)
        self.assertEqual(res_off.requested, MaterialMode.MICA)
        self.assertEqual(res_off.effective, MaterialMode.SOLID)
        self.assertFalse(res_off.appliedToWindow)
        self.assertEqual(res_off.backend, "fallback")

        calls = []

        def _fake_apply(widget, mode, *, is_dark=False, **_kw):
            calls.append((mode, is_dark))
            if mode in (MaterialMode.MICA, MaterialMode.ACRYLIC):
                return WindowMaterialApplyResult(
                    requested=mode,
                    effective=mode,
                    appliedToWindow=True,
                    backend="dwm-systembackdrop",
                    note=f"已启用原生 {mode.value}",
                )
            return WindowMaterialApplyResult(
                requested=mode,
                effective=mode,
                appliedToWindow=False,
                backend="solid",
                note="使用标准实色分层背景",
            )

        with mock.patch(
            "qfluentwidgets.components.theme_designer.designer_window.apply_window_material_effect",
            side_effect=_fake_apply,
        ), mock.patch(
            "qfluentwidgets.components.theme_designer.designer_window.restore_window_material_effect",
            side_effect=lambda widget, prev, *, is_dark=False: _fake_apply(widget, prev, is_dark=is_dark),
        ):
            w._set_material(MaterialMode.MICA.value)
            _flush_events()
            self.assertEqual(calls[-1][0], MaterialMode.MICA)
            self.assertTrue(w._backdrop_translucent)
            self.assertIn("已作用于当前窗口", w.materialStatusLabel.text())

            w._set_material(MaterialMode.ACRYLIC.value)
            _flush_events()
            self.assertEqual(calls[-1][0], MaterialMode.ACRYLIC)
            self.assertTrue(w._backdrop_translucent)

            # Cancel restores pre-open SOLID material
            w.cancel()
            _flush_events()
            self.assertEqual(calls[-1][0], MaterialMode.SOLID)
            self.assertFalse(w._backdrop_translucent)

        # (5) Preview example explicitly marked as simulated demo, non-writing
        self.assertIn("预览示例", w.specimenPanel.bizTitleLabel.text())
        self.assertEqual(w.specimenPanel.bizDemoBadge.text(), "仅演示")
        self.assertIn("模拟示例", w.specimenPanel.bizDemoNoticeLabel.text())
        self.assertIn("不会读写", w.specimenPanel.bizDemoNoticeLabel.text())
        self.assertIn("不会写入文件", w.specimenPanel.bizSaveBtn.toolTip())
        self.assertIn("不会创建真实项目", w.specimenPanel.bizCreateBtn.toolTip())

        w.cleanup()
        w.close()
        w.deleteLater()

    # ------------------------------------------------------------------
    # 16. P1-5: config.py themeColorChanged forwarding (no double notify)
    # ------------------------------------------------------------------
    def test_config_load_forwards_theme_color_without_duplicates(self):
        from qfluentwidgets.common.config import QConfig

        orig_cfg = qconfig._cfg
        orig_fwd = getattr(qconfig, "_forwardedThemeColorCfg", None)
        orig_theme = qconfig.get(orig_cfg.themeMode)
        orig_color = QColor(qconfig.get(orig_cfg.themeColor))
        color_hits = []
        version_hits = []

        def _on_color(c):
            color_hits.append(QColor(c).name().lower())

        def _on_invalidated(reasons, _scope):
            if "themeColor" in reasons:
                version_hits.append(designTokens.version())

        qconfig.themeColorChanged.connect(_on_color)
        designTokens.registerCacheInvalidator(_on_invalidated)
        try:
            with tempfile.TemporaryDirectory(prefix="m13_cfg_fwd_") as tmp:
                cfg1 = QConfig()
                cfg2 = QConfig()
                qconfig.load(Path(tmp) / "c1.json", cfg1)
                self.assertIs(qconfig._forwardedThemeColorCfg, cfg1)

                # Calling load() again with same cfg must not double-connect
                qconfig.load(Path(tmp) / "c1.json", cfg1)
                qconfig.set(cfg1.themeColor, QColor("#1234ab"), save=False)
                self.assertEqual(color_hits, ["#1234ab"])
                self.assertEqual(len(version_hits), 1)

                # Switching to cfg2 disconnects cfg1 cleanly
                qconfig.load(Path(tmp) / "c2.json", cfg2)
                cfg1.themeColorChanged.emit(QColor("#abcdef"))
                self.assertEqual(color_hits, ["#1234ab"])
                qconfig.set(cfg2.themeColor, QColor("#0078d4"), save=False)
                self.assertEqual(color_hits, ["#1234ab", "#0078d4"])
                self.assertEqual(len(version_hits), 2)

                # Bypass load() by swapping _cfg directly -> designTokens fallback still works
                cfg3 = QConfig()
                qconfig._cfg = cfg3
                designTokens._ensureCfgSignalsConnected()
                cfg3.themeColorChanged.emit(QColor("#d83b01"))
                self.assertEqual(len(version_hits), 3)
        finally:
            try:
                qconfig.themeColorChanged.disconnect(_on_color)
            except (RuntimeError, TypeError):
                pass
            designTokens.unregisterCacheInvalidator(_on_invalidated)
            qconfig.load(orig_cfg.file, orig_cfg)
            qconfig._forwardedThemeColorCfg = orig_fwd
            qconfig.set(orig_cfg.themeMode, orig_theme, save=False)
            qconfig.set(orig_cfg.themeColor, orig_color, save=False)

    # ------------------------------------------------------------------
    # 17. P1-5: menu token migration, FluentForm a11y desc, DataGrid HC
    # ------------------------------------------------------------------
    def test_p1_5_control_migrations_menu_form_and_datagrid_hc(self):
        from PySide6.QtGui import QAction
        from qfluentwidgets.components.widgets.menu import RoundMenu
        from qfluentwidgets.components.widgets._menu.delegates import (
            MenuItemDelegate,
            RadioIndicatorMenuItemDelegate,
            ShortcutMenuItemDelegate,
        )
        from qfluentwidgets.components.widgets.fluent_form import (
            FluentForm,
            FormFieldSpec,
            FormFieldType,
        )
        from qfluentwidgets.components.widgets.data_grid import DataColumn, FluentDataGrid

        # RoundMenu default shadow derives from BG_MASK (no hardcoded QColor literal)
        menu = RoundMenu()
        default_shadow = menu.shadowEffect.color()
        expected_base = semanticColor(SemanticColor.BG_MASK, widget=menu)
        self.assertEqual(default_shadow.rgb(), expected_base.rgb())
        self.assertEqual(default_shadow.alpha(), max(0, min(255, round(expected_base.alpha() * 30 / 77))))

        # Transparent shadow disabling works as used by CommandBar
        menu.setShadowEffect(0, (0, 0), QColor(Qt.transparent))
        self.assertEqual(menu.shadowEffect.color().alpha(), 0)

        # Delegates source has no hardcoded QColor literals left
        del_path = Path(REPO_ROOT) / "qfluentwidgets" / "components" / "widgets" / "_menu" / "delegates.py"
        del_src = del_path.read_text(encoding="utf-8")
        self.assertNotIn("QColor(", del_src)
        menu_path = Path(REPO_ROOT) / "qfluentwidgets" / "components" / "widgets" / "menu.py"
        self.assertNotIn("QColor(0, 0, 0, 30)", menu_path.read_text(encoding="utf-8"))
        cmd_path = Path(REPO_ROOT) / "qfluentwidgets" / "components" / "widgets" / "command_bar.py"
        self.assertNotIn("QColor(0, 0, 0, 0)", cmd_path.read_text(encoding="utf-8"))

        # Confirm delegates paint cleanly under light/dark/custom overrides
        setSemanticColorOverride(SemanticColor.BORDER_SUBTLE, light="#aa2233", dark="#bb3344")
        setSemanticColorOverride(SemanticColor.TEXT_SECONDARY, light="#114422", dark="#66dd88")
        setSemanticColorOverride(SemanticColor.TEXT_PRIMARY, light="#101010", dark="#f0f0f0")
        img = QImage(200, 40, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        act = QAction("Copy", menu)
        act.setShortcut("Ctrl+C")
        act.setCheckable(True)
        act.setChecked(True)
        menu.addAction(act)
        menu.addSeparator()
        menu.view.setItemDelegate(RadioIndicatorMenuItemDelegate(menu.view))
        menu.resize(200, 100)
        menu.render(img)
        self.assertFalse(img.isNull())
        menu.deleteLater()
        self.assertTrue(MenuItemDelegate and ShortcutMenuItemDelegate)

        # FluentForm links error message to control accessibleDescription & restores base
        form = FluentForm(
            [FormFieldSpec(key="code", label="编码", fieldType=FormFieldType.TEXT, required=True, value="")]
        )
        ctrl = form.fieldWidget("code")
        ctrl.setAccessibleDescription("初始提示")
        # Rebuild row base description expectation for a field created with base desc
        form2 = FluentForm()
        from qfluentwidgets.components.widgets.line_edit import LineEdit
        custom_le = LineEdit()
        custom_le.setAccessibleDescription("原始说明")
        form2.addField(
            FormFieldSpec(
                key="custom_code",
                label="自定义编码",
                fieldType=FormFieldType.CUSTOM,
                widget=custom_le,
                getter=custom_le.text,
                setter=custom_le.setText,
                required=True,
                value="",
            )
        )
        self.assertFalse(form2.validate())
        self.assertIn("必填", custom_le.accessibleDescription())
        custom_le.setText("OK-1")
        form2.validateField("custom_code")
        self.assertEqual(custom_le.accessibleDescription(), "原始说明")
        form.deleteLater()
        form2.deleteLater()

        # FluentDataGrid high contrast thickens header border & applies FOCUS_RING indicator
        grid = FluentDataGrid(
            columns=[DataColumn(key="name", title="名称")],
            records=[{"name": "示例"}],
        )
        setMaterialMode(MaterialMode.HIGH_CONTRAST)
        _flush_events()
        self.assertIn("2px solid", grid._header.styleSheet())
        focus_hc = semanticColor(SemanticColor.FOCUS_RING, widget=grid)
        self.assertEqual(grid.view().itemDelegate().lightCheckedColor, focus_hc)
        setMaterialMode(MaterialMode.SOLID)
        _flush_events()
        self.assertIn("1px solid", grid._header.styleSheet())
        self.assertFalse(grid.view().itemDelegate().lightCheckedColor.isValid())
        grid.deleteLater()

    # ------------------------------------------------------------------
    # 18. P1-5: QSS color literal exemption manifest regression guard
    # ------------------------------------------------------------------
    def test_qss_color_exemption_manifest_no_regression(self):
        import re

        manifest_path = Path(REPO_ROOT) / "tests" / "m13_qss_color_exemptions.json"
        self.assertTrue(manifest_path.exists(), "Missing QSS exemption manifest")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = manifest["files"]

        rx_hex = re.compile(r"#[0-9a-fA-F]{3,8}\b")
        rx_rgba = re.compile(r"rgba\([^)]+\)")
        rx_rgb = re.compile(r"\brgb\([^)]+\)")

        qss_root = Path(REPO_ROOT) / "qfluentwidgets" / "_rc" / "qss"
        unregistered = []
        regressed = []
        missing_meta = []

        for p in sorted(qss_root.rglob("*.qss")):
            txt = p.read_text(encoding="utf-8")
            n_hex = len(rx_hex.findall(txt))
            n_rgba = len(rx_rgba.findall(txt))
            n_rgb = len(rx_rgb.findall(txt))
            if n_hex + n_rgba + n_rgb == 0:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            entry = files.get(rel)
            if entry is None:
                unregistered.append((rel, n_hex, n_rgba, n_rgb))
                continue
            if not entry.get("reason") or not entry.get("impact"):
                missing_meta.append(rel)
            if (
                n_hex > entry["hex"]
                or n_rgba > entry["rgba"]
                or n_rgb > entry["rgb"]
            ):
                regressed.append((rel, (n_hex, n_rgba, n_rgb), (entry["hex"], entry["rgba"], entry["rgb"])))

        self.assertEqual(unregistered, [], f"Unregistered QSS files with color literals: {unregistered}")
        self.assertEqual(regressed, [], f"QSS hardcoded color count increased: {regressed}")
        self.assertEqual(missing_meta, [], f"Exemption entries missing reason/impact: {missing_meta}")

    # ------------------------------------------------------------------
    # 19. 24-combo state matrix archive integrity
    # ------------------------------------------------------------------
    def test_state_matrix_archive_manifest_integrity(self):
        import hashlib

        archive_dir = Path(REPO_ROOT) / "docs" / "设计文档" / "assets" / "m13_state_matrix"
        manifest_path = archive_dir / "manifest.json"
        self.assertTrue(manifest_path.exists(), "Missing 24-combo state matrix manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["combinationCount"], 24)
        self.assertTrue(manifest["isLogicalDprOnly"])
        self.assertEqual(len(manifest["entries"]), 24)

        seen = set()
        for entry in manifest["entries"]:
            key = (entry["theme"], entry["density"], entry["dprPercent"])
            seen.add(key)
            fpath = archive_dir / entry["file"]
            self.assertTrue(fpath.exists(), f"Missing archived screenshot: {fpath}")
            raw = fpath.read_bytes()
            self.assertEqual(len(raw), entry["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"])
            self.assertTrue(entry["contrastPassed"], f"Contrast failed in {entry['file']}")
            self.assertEqual(entry["a11yWarningCount"], 0, f"A11y warnings in {entry['file']}")
        self.assertEqual(len(seen), 24)


if __name__ == "__main__":
    unittest.main()
