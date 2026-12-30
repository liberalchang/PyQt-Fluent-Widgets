# coding:utf-8
"""Stage 5 acceptance & regression tests for Window & Material Gallery page and Theme Designer.

Tests use injected contract-aligned doubles for parallel-developed modules:
- window.material_controller.controller_for(window)
- common.material_surface.surface_color(widget, role, state='normal')
- common.material_surface.effects_allowed(widget)
All config tests operate on temporary files only; zero writes to user global config.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from typing import Any, Callable, Dict, List, Optional, Set

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout, QWidget

from examples.liber_gallery.catalog import ALL_ENTRIES, CATALOG
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from examples.liber_gallery.pages.window_material_page import (
    StandaloneFluentMaterialWindow,
    StandalonePlainMaterialWindow,
    WindowMaterialPage,
)
from fluentkit import (
    DensityMode,
    FluentWindow,
    Theme,
    designTokens,
    resetDesignTokens,
    setDensity,
    setTheme,
    setThemeColor,
)
from fluentkit.common.design_tokens import MaterialMode, materialMode, setMaterialMode
from fluentkit.common.theme_draft import ThemeDraft
from fluentkit.components.theme_designer import ThemeDesignerDialog, ThemeDesignerWidget
from fluentkit.components.theme_designer.designer_window import parse_compat_draft_json
from fluentkit.components.theme_designer.material_bridge import (
    diagnose_widget_surface,
    normalize_material_value,
)
from fluentkit.components.theme_designer.material_preview import (
    FluentMiniChartWidget,
    MaterialSurfaceShowcase,
)


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app = QApplication.instance()
    if app is not None:
        app.processEvents()


@dataclass(frozen=True)
class _FakeMaterialResult:
    requested: str
    effective: str
    appliedToWindow: bool
    backend: str
    note: str
    apiAccepted: bool
    readback: Optional[int]
    fallbackReason: str
    status: str


class _FakeMaterialController(QObject):
    """Contract-aligned double for window.material_controller.controller_for(window)."""

    resultChanged = Signal(object)

    def __init__(
        self,
        window: QWidget,
        *,
        backend_for_mode: Optional[Callable[[QWidget, str], _FakeMaterialResult]] = None,
    ):
        super().__init__(window)
        self._window = window
        self._request: Optional[str] = None
        self._backend_for_mode = backend_for_mode
        self.request_history: List[Optional[str]] = []
        self.refresh_count: int = 0
        self.result: _FakeMaterialResult = self._resolve()

    def _effective_request_str(self) -> str:
        if self._request is not None:
            return self._request
        return designTokens.materialMode().value

    def _resolve(self) -> _FakeMaterialResult:
        req = self._effective_request_str()
        if self._backend_for_mode is not None:
            res = self._backend_for_mode(self._window, req)
        else:
            readback_map = {"solid": 1, "mica": 2, "acrylic": 3, "mica_alt": 4, "auto": 2}
            if req == "high_contrast":
                res = _FakeMaterialResult(
                    requested=req,
                    effective="high_contrast",
                    appliedToWindow=False,
                    backend="high_contrast",
                    note="高对比度实色模式",
                    apiAccepted=True,
                    readback=1,
                    fallbackReason="",
                    status="high_contrast",
                )
            elif req == "solid":
                res = _FakeMaterialResult(
                    requested=req,
                    effective="solid",
                    appliedToWindow=False,
                    backend="solid",
                    note="标准实色分层背景",
                    apiAccepted=True,
                    readback=1,
                    fallbackReason="",
                    status="solid",
                )
            else:
                eff = "mica" if req == "auto" else req
                res = _FakeMaterialResult(
                    requested=req,
                    effective=eff,
                    appliedToWindow=True,
                    backend="dwm-systembackdrop",
                    note=f"DWM SystemBackdrop ({eff})",
                    apiAccepted=True,
                    readback=readback_map.get(eff, 2),
                    fallbackReason="",
                    status="verified",
                )
        try:
            self._window.setProperty("fluentMaterial", res.effective)
        except RuntimeError:
            pass
        return res

    def set_request(self, mode_or_none: Any) -> _FakeMaterialResult:
        self._request = normalize_material_value(mode_or_none)
        self.request_history.append(self._request)
        self.result = self._resolve()
        self.resultChanged.emit(self.result)
        return self.result

    def refresh(self) -> _FakeMaterialResult:
        self.refresh_count += 1
        self.result = self._resolve()
        self.resultChanged.emit(self.result)
        return self.result


class _ControllerHub:
    """Per-window controller registry matching controller_for(window) singleton-per-window contract."""

    def __init__(self, backend_for_mode: Optional[Callable[[QWidget, str], _FakeMaterialResult]] = None):
        self.backend_for_mode = backend_for_mode
        self.controllers: Dict[int, _FakeMaterialController] = {}

    def __call__(self, window: QWidget) -> _FakeMaterialController:
        top = window.window() or window
        wid = id(top)
        ctrl = self.controllers.get(wid)
        if ctrl is None:
            ctrl = _FakeMaterialController(top, backend_for_mode=self.backend_for_mode)
            self.controllers[wid] = ctrl
        return ctrl


def _fake_effects_allowed(widget: Optional[QWidget]) -> bool:
    if widget is None:
        return False
    top = widget.window() or widget
    prop = str(top.property("fluentMaterial") or "").lower()
    return prop in ("mica", "mica_alt", "acrylic")


def _fake_surface_color(widget: Optional[QWidget], role: str, state: str = "normal") -> QColor:
    palette = {
        "base": QColor(243, 243, 243, 0 if _fake_effects_allowed(widget) else 255),
        "nav": QColor(238, 241, 246, 172 if _fake_effects_allowed(widget) else 255),
        "content": QColor(248, 249, 251, 148 if _fake_effects_allowed(widget) else 255),
        "card": QColor(255, 255, 255, 190 if _fake_effects_allowed(widget) else 255),
        "input": QColor(255, 255, 255, 224 if _fake_effects_allowed(widget) else 255),
        "popup": QColor(250, 250, 252, 236 if _fake_effects_allowed(widget) else 255),
        "data": QColor(246, 248, 252, 215 if _fake_effects_allowed(widget) else 255),
    }
    return QColor(palette.get(role, QColor("#FFFFFF")))


class TestWindowMaterialAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setMaterialMode(MaterialMode.SOLID)
        _flush()

    def tearDown(self) -> None:
        resetDesignTokens()
        setTheme(Theme.LIGHT)
        setThemeColor("#009faa")
        setDensity(DensityMode.STANDARD)
        setMaterialMode(MaterialMode.SOLID)
        _flush()

    # ------------------------------------------------------------------
    # 1. Gallery reachability, 53-entry catalog preservation & unified controller
    # ------------------------------------------------------------------
    def test_gallery_window_material_reachability_and_catalog_preserved(self) -> None:
        self.assertEqual(len(CATALOG), 36)
        self.assertEqual(len(ALL_ENTRIES), 53)

        hub = _ControllerHub()
        win = LiberGalleryWindow(
            initialEntryId="number-box",
            controllerFactory=hub,
            surfaceResolver=_fake_surface_color,
            effectsChecker=_fake_effects_allowed,
        )
        try:
            win.show()
            _flush()
            self.assertIsNotNone(win.materialController())
            self.assertTrue(hasattr(win, "windowMaterialBtn"))

            # Even under a conflicting filter/search, top bar button reaches Window & Material page directly
            win.setCategory("input")
            win.setSearchText("NumberBox")
            _flush()
            self.assertTrue(win.openWindowMaterialPage())
            _flush()
            self.assertEqual(win.activeItemId(), "drawer-window/window-material")
            page = win.currentPreview()
            self.assertIsInstance(page, WindowMaterialPage)

            # Sidebar search also locates the Window & Material acceptance page
            win.resetFilters()
            win.setSearchText("窗口与材质")
            _flush()
            self.assertIn("drawer-window/window-material", win.visibleItemIds())
        finally:
            win.cleanup()
            win.close()
            win.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 2. Honest diagnostics (accepted DWM readback vs simulated failure fallback)
    # ------------------------------------------------------------------
    def test_window_material_page_honest_diagnostics_and_no_hardcoded_success(self) -> None:
        fail_modes: Set[str] = set()

        def _backend(_w: QWidget, req: str) -> _FakeMaterialResult:
            if req in fail_modes:
                return _FakeMaterialResult(
                    requested=req,
                    effective="solid",
                    appliedToWindow=False,
                    backend="fallback",
                    note="模拟 DWM 拒绝",
                    apiAccepted=False,
                    readback=1,
                    fallbackReason="模拟 DWM_E_COMPOSITIONDISABLED (0x80263001)",
                    status="solid_fallback",
                )
            rb_map = {"solid": 1, "mica": 2, "acrylic": 3, "mica_alt": 4, "auto": 2}
            eff = "mica" if req == "auto" else req
            accepted = eff in ("mica", "mica_alt", "acrylic")
            return _FakeMaterialResult(
                requested=req,
                effective=eff,
                appliedToWindow=accepted,
                backend="dwm-systembackdrop" if accepted else "solid",
                note=f"DWM {eff}" if accepted else "实色",
                apiAccepted=True,
                readback=rb_map.get(eff, 1),
                fallbackReason="",
                status="verified" if accepted else "solid",
            )

        hub = _ControllerHub(backend_for_mode=_backend)
        page = WindowMaterialPage(
            controller_factory=hub,
            surface_resolver=_fake_surface_color,
            effects_checker=_fake_effects_allowed,
        )
        try:
            page.resize(1160, 740)
            page.show()
            _flush()

            # Center simultaneously hosts Navigation, Form, Table, Chart, Popup
            sc = page.showcase
            self.assertTrue(sc.navPanel.isVisible())
            self.assertTrue(sc.formCard.isVisible())
            self.assertTrue(sc.sampleTable.isVisible())
            self.assertIsInstance(sc.chartWidget, FluentMiniChartWidget)
            self.assertTrue(sc.chartWidget.isVisible())
            self.assertTrue(sc.popupCard.isVisible())

            # Request mica_alt -> verified readback=4, fluentMaterial="mica_alt"
            page.setSelectedRequest("mica_alt")
            snap_ok = page.applyRequestToHostWindow()
            _flush()
            self.assertEqual(snap_ok.requested, "mica_alt")
            self.assertEqual(snap_ok.effective, "mica_alt")
            self.assertTrue(snap_ok.apiAccepted)
            self.assertEqual(snap_ok.readback, 4)
            self.assertEqual(page.property("fluentMaterial"), "mica_alt")
            self.assertIn("DWMSBT_TABBEDWINDOW", page.backendSummaryLabel.text())
            self.assertIn("属性已核对", page.backendSummaryLabel.text())

            # Simulated failure for acrylic -> MUST report fallback honestly, NEVER success!
            fail_modes.add("acrylic")
            page.setSelectedRequest("acrylic")
            snap_fail = page.applyRequestToHostWindow()
            _flush()
            self.assertEqual(snap_fail.requested, "acrylic")
            self.assertEqual(snap_fail.effective, "solid")
            self.assertFalse(snap_fail.apiAccepted)
            self.assertFalse(snap_fail.isTranslucentBackdropActive())
            self.assertEqual(snap_fail.status, "solid_fallback")
            self.assertIn("0x80263001", page.backendSummaryLabel.text())
            self.assertIn("实色回退", page.backendSummaryLabel.text())
            self.assertIn("局部模糊依赖", page.localBlurLabel.text())
            self.assertIn("系统限制", page.restrictionsLabel.text())

            # Surface provenance inspection across roles
            diag_chart = page.showcase.selectInspectTarget("data_chart")
            self.assertEqual(diag_chart.surfaceRole, "data")
            self.assertIn("material_surface.surface_color", diag_chart.surfaceSource)
            self.assertIn("自绘控件，需人工核对", page.surfaceDetailLabel.text())
        finally:
            page.cleanup()
            page.close()
            page.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 3. Diagnostic mode: first opaque ancestor, viewport, duplicate fills, custom paint
    # ------------------------------------------------------------------
    def test_diagnostic_mode_detects_opaque_ancestor_viewport_duplicate_and_custom_paint(self) -> None:
        hub = _ControllerHub()
        page = WindowMaterialPage(
            controller_factory=hub,
            surface_resolver=_fake_surface_color,
            effects_checker=_fake_effects_allowed,
        )
        try:
            page.resize(1120, 720)
            page.show()
            _flush()

            # Build an explicit overdraw test chain inside showcase canvas:
            # opaque outer frame -> translucent inner frame -> custom-painted child
            opaque_parent = QFrame(page.showcase.canvas)
            opaque_parent.setObjectName("TestOpaqueAncestor")
            opaque_parent.setStyleSheet("#TestOpaqueAncestor { background-color: #ffffff; }")
            op_l = QVBoxLayout(opaque_parent)

            dup_child = QFrame(opaque_parent)
            dup_child.setObjectName("TestDuplicateFillChild")
            dup_child.setStyleSheet("#TestDuplicateFillChild { background-color: rgba(255, 255, 255, 200); }")
            dc_l = QVBoxLayout(dup_child)

            custom_leaf = FluentMiniChartWidget(dup_child)
            custom_leaf.setObjectName("TestCustomLeaf")
            dc_l.addWidget(custom_leaf)
            op_l.addWidget(dup_child)
            page.showcase.canvas.layout().addWidget(opaque_parent)
            _flush()

            page.setDiagnosticMode(True)
            _flush()
            self.assertTrue(page.showcase.isDiagnosticMode())
            self.assertTrue(page.showcase.diagnosticOverlay.isVisible())

            diag = page.showcase.selectInspectTarget(custom_leaf)
            self.assertIsNotNone(diag.firstOpaqueAncestor)
            self.assertEqual(diag.firstOpaqueAncestor.widget, opaque_parent)
            self.assertTrue(any(n.widget is page.showcase.scrollArea.viewport() for n in diag.viewports))
            self.assertGreaterEqual(len(diag.duplicateFills), 2)
            self.assertTrue(any(n.widget is custom_leaf for n in diag.customPaintWidgets))

            detail_txt = page.surfaceDetailLabel.text()
            self.assertIn("TestOpaqueAncestor", detail_txt)
            self.assertIn("重复填充", detail_txt)
            self.assertIn("自绘控件，需人工核对", detail_txt)

            # Disabling diagnostic mode hides overlay cleanly without mutating target QSS
            page.setDiagnosticMode(False)
            _flush()
            self.assertFalse(page.showcase.diagnosticOverlay.isVisible())
            self.assertEqual(opaque_parent.styleSheet(), "#TestOpaqueAncestor { background-color: #ffffff; }")
        finally:
            page.cleanup()
            page.close()
            page.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 4. Standalone FluentWindow vs plain QWidget comparison windows
    # ------------------------------------------------------------------
    def test_standalone_fluent_window_vs_plain_qwidget_comparison(self) -> None:
        def _per_host_backend(win: QWidget, req: str) -> _FakeMaterialResult:
            if isinstance(win, StandalonePlainMaterialWindow) and req in ("mica", "mica_alt"):
                return _FakeMaterialResult(
                    requested=req,
                    effective="solid",
                    appliedToWindow=False,
                    backend="fallback",
                    note="普通窗口模拟不支持云母",
                    apiAccepted=False,
                    readback=1,
                    fallbackReason="普通 QWidget 模拟策略降级为实色",
                    status="solid_fallback",
                )
            eff = "mica" if req == "auto" else req
            accepted = eff in ("mica", "mica_alt", "acrylic")
            rb = {"mica": 2, "acrylic": 3, "mica_alt": 4}.get(eff, 1)
            return _FakeMaterialResult(
                requested=req,
                effective=eff,
                appliedToWindow=accepted,
                backend="dwm-systembackdrop" if accepted else "solid",
                note=f"DWM {eff}",
                apiAccepted=True,
                readback=rb,
                fallbackReason="",
                status="verified" if accepted else "solid",
            )

        hub = _ControllerHub(backend_for_mode=_per_host_backend)
        page = WindowMaterialPage(
            controller_factory=hub,
            surface_resolver=_fake_surface_color,
            effects_checker=_fake_effects_allowed,
        )
        try:
            page.show()
            page.setSelectedRequest("mica_alt")
            _flush()

            fluent_win = page.openStandaloneFluentWindow()
            plain_win = page.openStandalonePlainWindow()
            _flush()

            self.assertIsInstance(fluent_win, FluentWindow)
            self.assertIsInstance(fluent_win, StandaloneFluentMaterialWindow)
            self.assertIsInstance(plain_win, StandalonePlainMaterialWindow)
            self.assertNotIsInstance(plain_win, FluentWindow)
            nav = fluent_win.navigationInterface
            self.assertTrue(nav.isAutoExpandWidthEnabled())
            self.assertTrue(nav.isAutoResizeEnabled())
            self.assertTrue(nav.isAutoDetectContentMinimumWidthEnabled())

            f_snap = fluent_win.materialSnapshot()
            p_snap = plain_win.materialSnapshot()
            self.assertEqual(f_snap.effective, "mica_alt")
            self.assertTrue(f_snap.apiAccepted)
            self.assertEqual(f_snap.readback, 4)

            self.assertEqual(p_snap.effective, "solid")
            self.assertFalse(p_snap.apiAccepted)
            self.assertIn("普通 QWidget 模拟策略降级", p_snap.fallbackReason)

            # Multi-window status table reports host + both comparison windows independently
            self.assertEqual(page.windowsTable.rowCount(), 3)
            table_texts = [
                " ".join(
                    page.windowsTable.item(r, c).text() if page.windowsTable.item(r, c) else ""
                    for c in range(page.windowsTable.columnCount())
                )
                for r in range(page.windowsTable.rowCount())
            ]
            joined = "\n".join(table_texts)
            self.assertIn("StandaloneFluentMaterialWindow", joined)
            self.assertIn("StandalonePlainMaterialWindow", joined)
            self.assertIn("mica_alt", joined)
            self.assertIn("普通 QWidget 模拟策略降级", joined)
        finally:
            page.cleanup()
            page.cleanup()  # idempotent
            page.close()
            page.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 5. Theme Designer: unified controller, isolation, undo, cancel, global apply, opacity guard
    # ------------------------------------------------------------------
    def test_theme_designer_isolation_undo_cancel_explicit_apply_and_opacity_guard(self) -> None:
        acrylic_backend = ["dwm-systembackdrop"]
        reject_gallery_mica = [False]

        def _backend(win: QWidget, req: str) -> _FakeMaterialResult:
            if reject_gallery_mica[0] and isinstance(win, LiberGalleryWindow) and req == "mica":
                return _FakeMaterialResult(
                    requested="mica",
                    effective="solid",
                    appliedToWindow=False,
                    backend="fallback",
                    note="Gallery 窗口降级",
                    apiAccepted=False,
                    readback=1,
                    fallbackReason="Gallery 宿主被策略限制降级实色",
                    status="solid_fallback",
                )
            if req == "acrylic":
                return _FakeMaterialResult(
                    requested="acrylic",
                    effective="acrylic",
                    appliedToWindow=True,
                    backend=acrylic_backend[0],
                    note=f"Acrylic ({acrylic_backend[0]})",
                    apiAccepted=True,
                    readback=3 if "dwm" in acrylic_backend[0] else None,
                    fallbackReason="",
                    status="verified" if "dwm" in acrylic_backend[0] else "requested",
                )
            if req in ("mica", "mica_alt", "auto"):
                eff = "mica" if req == "auto" else req
                return _FakeMaterialResult(
                    requested=req,
                    effective=eff,
                    appliedToWindow=True,
                    backend="dwm-systembackdrop",
                    note=f"DWM {eff}",
                    apiAccepted=True,
                    readback=4 if eff == "mica_alt" else 2,
                    fallbackReason="",
                    status="verified",
                )
            return _FakeMaterialResult(
                requested=req,
                effective=req,
                appliedToWindow=False,
                backend=req,
                note="实色",
                apiAccepted=True,
                readback=1,
                fallbackReason="",
                status=req,
            )

        hub = _ControllerHub(backend_for_mode=_backend)
        gallery = LiberGalleryWindow(
            initialEntryId="number-box",
            controllerFactory=hub,
            surfaceResolver=_fake_surface_color,
            effectsChecker=_fake_effects_allowed,
        )
        try:
            gallery.show()
            _flush()
            gallery_ctrl = gallery.materialController()
            self.assertIsNotNone(gallery_ctrl)
            self.assertEqual(gallery_ctrl.result.effective, "solid")

            dlg = gallery.openThemeDesigner()
            _flush()
            designer = dlg.designer
            designer_ctrl = designer.materialController()
            self.assertIsNotNone(designer_ctrl)
            self.assertIsNot(designer_ctrl, gallery_ctrl)

            # Reused MaterialSurfaceShowcase is present in Theme Designer preview stack
            self.assertIsInstance(designer.materialShowcase, MaterialSurfaceShowcase)
            designer.materialPreviewBtn.click()
            _flush()
            self.assertIs(designer.previewStack.currentWidget(), designer.materialShowcase)

            # Preview isolation: changing material in Designer does NOT mutate Gallery or global
            designer._set_material("mica_alt")
            _flush()
            self.assertEqual(designer_ctrl.result.effective, "mica_alt")
            self.assertEqual(materialMode(), MaterialMode.SOLID)
            self.assertEqual(gallery_ctrl.result.effective, "solid")

            # Acrylic opacity slider disabled on DWM SystemBackdrop with explanation
            designer._set_material("acrylic")
            _flush()
            self.assertFalse(designer.acrylicOpacitySlider.isEnabled())
            self.assertIn("DWM", designer.acrylicOpacityHintLabel.text())

            # Acrylic opacity slider enabled on WCA backend
            acrylic_backend[0] = "window-effect-acrylic"
            designer._sync_window_material_preview()
            _flush()
            self.assertTrue(designer.acrylicOpacitySlider.isEnabled())

            # Undo restores mica_alt preview; Gallery still untouched
            self.assertTrue(designer.undo())
            _flush()
            self.assertEqual(designer.draft().materialMode, "mica_alt")
            self.assertEqual(designer_ctrl.result.effective, "mica_alt")
            self.assertEqual(materialMode(), MaterialMode.SOLID)

            # Cancel removes temporary preview override (set_request(None)) -> restores ACTIVE global
            setMaterialMode(MaterialMode.HIGH_CONTRAST)
            designer.cancel()
            _flush()
            self.assertIsNone(designer_ctrl.request_history[-1])
            self.assertEqual(designer_ctrl.result.effective, "high_contrast")
            self.assertEqual(materialMode(), MaterialMode.HIGH_CONTRAST)

            # Re-open designer and test explicit global Apply with per-window independent degradation
            setMaterialMode(MaterialMode.SOLID)
            reject_gallery_mica[0] = True
            dlg2 = gallery.openThemeDesigner()
            _flush()
            d2 = dlg2.designer
            d2.saveConfigCheck.setChecked(False)  # never touch user global config
            d2._set_material("mica")
            _flush()
            ok, issues = d2.apply()
            _flush()
            self.assertTrue(ok, [i.format() for i in issues])
            self.assertEqual(materialMode(), MaterialMode.MICA)

            reports = d2.windowMaterialReports()
            self.assertGreaterEqual(len(reports), 2)
            by_cls = {r.windowClass: r for r in reports}
            self.assertIn("ThemeDesignerDialog", by_cls)
            self.assertIn("LiberGalleryWindow", by_cls)
            self.assertEqual(by_cls["ThemeDesignerDialog"].effective, "mica")
            self.assertEqual(by_cls["LiberGalleryWindow"].effective, "solid")
            self.assertIn("Gallery 宿主被策略限制降级实色", by_cls["LiberGalleryWindow"].fallbackReason)
        finally:
            gallery.cleanup()
            gallery.close()
            gallery.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 6. Legacy draft compatibility & clean declarative JSON export
    # ------------------------------------------------------------------
    def test_legacy_draft_compat_inherit_and_clean_export_json(self) -> None:
        # (a) Old draft without materialMode -> preserves None (inherit), does NOT force solid
        old_json_no_mat = json.dumps(
            {"schemaVersion": 1, "name": "旧版草稿", "baseTheme": "dark", "accentColor": "#0078D4"}
        )
        draft, issues = parse_compat_draft_json(old_json_no_mat)
        self.assertIsNotNone(draft)
        self.assertFalse(any(i.severity == "error" for i in issues))
        self.assertIsNone(draft.materialMode)

        # (b) Legacy windowEffect: "Mica" and capitalized "Disable" normalize cleanly
        legacy_mica_json = json.dumps({"schemaVersion": 1, "windowEffect": "Mica"})
        d_mica, issues_m = parse_compat_draft_json(legacy_mica_json)
        self.assertIsNotNone(d_mica)
        self.assertEqual(d_mica.materialMode, "mica")
        self.assertTrue(any(i.severity == "warning" for i in issues_m))

        legacy_dis_json = json.dumps({"schemaVersion": 1, "materialMode": "Disable"})
        d_dis, _ = parse_compat_draft_json(legacy_dis_json)
        self.assertIsNotNone(d_dis)
        self.assertEqual(d_dis.materialMode, "solid")

        # (c) Extended modes auto / mica_alt round-trip safely
        ext_json = json.dumps({"schemaVersion": 1, "materialMode": "mica_alt"})
        d_ext, issues_ext = parse_compat_draft_json(ext_json)
        self.assertIsNotNone(d_ext)
        self.assertFalse(any(i.severity == "error" for i in issues_ext))
        self.assertEqual(d_ext.materialMode, "mica_alt")

        # (d) Importing inherit draft into ThemeDesigner calls controller.set_request(None)
        #     and exportDraftJson() contains ONLY declarative fields (no HWND/readback/cache/fallback)
        hub = _ControllerHub()
        w = ThemeDesignerWidget(
            controllerFactory=hub,
            surfaceResolver=_fake_surface_color,
            effectsChecker=_fake_effects_allowed,
        )
        try:
            w.show()
            _flush()
            ctrl = w.materialController()
            w.importDraftObject(draft, confirm=False, mode="replace")
            _flush()
            self.assertIsNone(w.draft().materialMode)
            self.assertIsNone(ctrl.request_history[-1])

            w._set_material("mica_alt")
            _flush()
            exported_text = w.exportDraftJson()
            exported = json.loads(exported_text)
            self.assertEqual(exported.get("materialMode"), "mica_alt")
            for forbidden in ("hwnd", "readback", "backend", "apiAccepted", "fallbackReason", "capabilities", "cache"):
                self.assertNotIn(forbidden, exported)
        finally:
            w.cleanup()
            w.close()
            w.deleteLater()
            _flush()

    # ------------------------------------------------------------------
    # 7. Real offscreen screenshot capture to temporary directory (no repo artifacts)
    # ------------------------------------------------------------------
    def test_capture_acceptance_screenshots_in_temp_dir(self) -> None:
        hub = _ControllerHub()
        gallery = LiberGalleryWindow(
            initialEntryId="drawer-window/window-material",
            controllerFactory=hub,
            surfaceResolver=_fake_surface_color,
            effectsChecker=_fake_effects_allowed,
        )
        try:
            gallery.resize(1280, 820)
            gallery.show()
            _flush()
            page = gallery.currentPreview()
            self.assertIsInstance(page, WindowMaterialPage)

            with tempfile.TemporaryDirectory(prefix="fl_gallery_stage5_shots_") as tmpdir:
                out_dir = Path(tmpdir)
                shots = []

                p1 = out_dir / "gallery_window_material.png"
                self.assertTrue(gallery.grab().save(str(p1)))
                shots.append(p1)

                page.setDiagnosticMode(True)
                page.showcase.selectInspectTarget("data_chart")
                _flush()
                p2 = out_dir / "gallery_window_material_diag.png"
                self.assertTrue(gallery.grab().save(str(p2)))
                shots.append(p2)

                f_win = page.openStandaloneFluentWindow()
                p_win = page.openStandalonePlainWindow()
                _flush()
                p3 = out_dir / "standalone_fluent_window.png"
                p4 = out_dir / "standalone_plain_window.png"
                self.assertTrue(f_win.grab().save(str(p3)))
                self.assertTrue(p_win.grab().save(str(p4)))
                shots.extend([p3, p4])

                dlg = gallery.openThemeDesigner()
                dlg.designer.materialPreviewBtn.click()
                _flush()
                p5 = out_dir / "theme_designer_material_preview.png"
                self.assertTrue(dlg.grab().save(str(p5)))
                shots.append(p5)

                for shot in shots:
                    raw = shot.read_bytes()
                    self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG: {shot}")
                    w_px, h_px = struct.unpack(">II", raw[16:24])
                    self.assertGreater(w_px, 200)
                    self.assertGreater(h_px, 200)
        finally:
            gallery.cleanup()
            gallery.close()
            gallery.deleteLater()
            _flush()


if __name__ == "__main__":
    unittest.main()
