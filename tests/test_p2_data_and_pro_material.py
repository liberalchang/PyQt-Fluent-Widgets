# coding:utf-8
"""P2 regression tests: Data widgets (Table/Tree/List/DataGrid/Frozen) &
Professional modules (Hybrid, ECharts, VisPy, DrawingView, Floating Dock)
material surface & controller integration.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsBlurEffect,
    QLabel,
    QTableWidgetItem,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

import qfluentwidgets
from qfluentwidgets.common.config import Theme, WindowEffect, qconfig
from qfluentwidgets.common.design_tokens import MaterialMode, designTokens
from qfluentwidgets.common.style_sheet import setTheme
from qfluentwidgets.components.charts.echarts_widget import (
    EChartsWidget,
    _build_echarts_theme_js,
    _build_echarts_theme_payload,
)
from qfluentwidgets.components.charts.echarts_widget_strict import EChartsWidgetStrict
from qfluentwidgets.components.data_workspace.frozen_grouping import FrozenColumnTableView
from qfluentwidgets.components.layout.fluent_dock_widget import (
    FluentDockHost,
    FluentDockWidget,
)
from qfluentwidgets.components.vispy.drawing_view import DrawingView
from qfluentwidgets.components.vispy.scene_view import VispySceneView
from qfluentwidgets.components.vispy.vispy_widget import VispyWidget2D, VispyWidget3D
from qfluentwidgets.components.widgets.data_grid import (
    DataColumn,
    DataColumnType,
    FluentDataGrid,
)
from qfluentwidgets.components.widgets.list_view import ListWidget
from qfluentwidgets.components.widgets.table_view import (
    SortableTableWidget,
    TableWidget,
    _resolve_surface_color,
)
from qfluentwidgets.components.widgets.tree_view import TreeWidget
from qfluentwidgets.components.workspace.auto_hide_dock import (
    AutoHideDockManager,
    AutoHideSide,
)
from qfluentwidgets.hybrid.fluent_hybrid_window import FluentHybridWindow


def _pump(rounds: int = 4):
    app = QApplication.instance()
    if app is None:
        return
    for _ in range(rounds):
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@dataclass
class _StubMaterialResult:
    requested: str = "solid"
    effective: str = "solid"
    appliedToWindow: bool = False
    backend: str = "solid"
    apiAccepted: bool = True
    readback: object = None
    fallbackReason: str = ""
    status: str = "solid"


class _StubMaterialController(QObject):
    """Contract-compatible stand-in for window.material_controller.WindowMaterialController."""

    resultChanged = Signal(object)

    def __init__(self, window: QWidget, default_effective: str = "solid"):
        super().__init__(window)
        self._window = window
        self._requested = None
        self.refresh_calls = 0
        self.request_history = []
        self._result = _StubMaterialResult(
            requested=default_effective,
            effective=default_effective,
            appliedToWindow=default_effective in ("mica", "mica_alt", "acrylic"),
            backend="dwm" if default_effective in ("mica", "mica_alt", "acrylic") else "solid",
            status="verified" if default_effective in ("mica", "mica_alt", "acrylic") else "solid",
        )
        self._window.setProperty("fluentMaterial", default_effective)

    @property
    def result(self):
        return self._result

    def set_request(self, mode):
        self._requested = mode
        norm = (
            mode.value
            if hasattr(mode, "value")
            else (str(mode).lower() if mode is not None else "solid")
        )
        self.request_history.append(norm)
        self._apply_effective(norm)

    def refresh(self):
        self.refresh_calls += 1
        eff = self._result.effective
        self._window.setProperty("fluentMaterial", eff)
        self.resultChanged.emit(self._result)

    def emit_effective(self, effective: str, *, fallback_reason: str = ""):
        self._apply_effective(effective, fallback_reason=fallback_reason)

    def _apply_effective(self, effective: str, *, fallback_reason: str = ""):
        self._result = _StubMaterialResult(
            requested=self._result.requested,
            effective=effective,
            appliedToWindow=effective in ("mica", "mica_alt", "acrylic"),
            backend="dwm" if effective in ("mica", "mica_alt", "acrylic") else "solid",
            apiAccepted=not bool(fallback_reason),
            fallbackReason=fallback_reason,
            status="solid_fallback" if fallback_reason else effective,
        )
        self._window.setProperty("fluentMaterial", effective)
        self.resultChanged.emit(self._result)


class _InjectedMaterialControllerContext:
    """Temporarily inject a stub qfluentwidgets.window.material_controller module."""

    def __init__(self, default_effective: str = "mica"):
        self._default_effective = default_effective
        self.controllers = {}
        self._prev_mod = None
        self._prev_attr = None
        self._had_attr = False

    def __enter__(self):
        import qfluentwidgets.window as window_pkg

        mod_name = "qfluentwidgets.window.material_controller"
        self._prev_mod = sys.modules.get(mod_name)
        self._had_attr = hasattr(window_pkg, "material_controller")
        self._prev_attr = getattr(window_pkg, "material_controller", None)

        stub_mod = types.ModuleType(mod_name)

        def controller_for(window: QWidget, **_kwargs):
            target = window.window() if hasattr(window, "window") else window
            key = id(target)
            ctrl = self.controllers.get(key)
            if ctrl is None:
                ctrl = _StubMaterialController(target, default_effective=self._default_effective)
                self.controllers[key] = ctrl
            return ctrl

        stub_mod.controller_for = controller_for
        sys.modules[mod_name] = stub_mod
        setattr(window_pkg, "material_controller", stub_mod)
        return self

    def __exit__(self, exc_type, exc, tb):
        import qfluentwidgets.window as window_pkg

        mod_name = "qfluentwidgets.window.material_controller"
        if self._prev_mod is None:
            sys.modules.pop(mod_name, None)
        else:
            sys.modules[mod_name] = self._prev_mod
        if self._had_attr:
            setattr(window_pkg, "material_controller", self._prev_attr)
        elif hasattr(window_pkg, "material_controller"):
            delattr(window_pkg, "material_controller")


class TestP2DataAndProfessionalMaterial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls._orig_theme = qconfig.theme
        cls._orig_material = designTokens.materialMode()

    def setUp(self):
        setTheme(Theme.LIGHT, save=False)
        designTokens.setMaterialMode(MaterialMode.SOLID)
        _pump(2)

    def tearDown(self):
        setTheme(self._orig_theme, save=False)
        designTokens.setMaterialMode(self._orig_material)
        _pump(2)

    # ------------------------------------------------------------------
    # 1. Data widgets: Table / Tree / List / DataGrid / FrozenColumn
    # ------------------------------------------------------------------
    def test_table_tree_list_surface_selection_editing_and_no_row_blur(self):
        host = QWidget()
        host.setProperty("fluentMaterial", "mica")
        lay = QVBoxLayout(host)

        table = TableWidget(host)
        table.setRowCount(3)
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["Name", "Value"])
        custom_bg = QColor("#E8F4FD")
        custom_fg = QColor("#0B5394")
        for r in range(3):
            it0 = QTableWidgetItem(f"Row {r}")
            it1 = QTableWidgetItem(str(r * 10))
            if r == 2:
                it0.setBackground(QBrush(custom_bg))
                it0.setForeground(QBrush(custom_fg))
            table.setItem(r, 0, it0)
            table.setItem(r, 1, it1)

        tree = TreeWidget(host)
        tree.setHeaderLabels(["Node", "Kind"])
        root = QTreeWidgetItem(["Root", "Group"])
        root.setFlags(root.flags() | Qt.ItemIsEditable)
        child = QTreeWidgetItem(["Child", "Leaf"])
        child.setFlags(child.flags() | Qt.ItemIsEditable)
        root.addChild(child)
        tree.addTopLevelItem(root)
        tree.expandAll()

        lw = ListWidget(host)
        lw.addItems(["Alpha", "Beta", "Gamma"])
        lw.item(0).setFlags(lw.item(0).flags() | Qt.ItemIsEditable)

        lay.addWidget(table)
        lay.addWidget(tree)
        lay.addWidget(lw)
        host.resize(640, 560)
        host.show()
        _pump(4)

        try:
            # Viewport uses readable surface fill, no per-row blur effects
            for view in (table, tree, lw):
                self.assertTrue(view.viewport().autoFillBackground())
                self.assertIsNone(view.graphicsEffect())
                self.assertIsNone(view.viewport().graphicsEffect())
                self.assertFalse(view.findChildren(QGraphicsBlurEffect))

            # Selection + custom item role preservation
            table.selectRow(1)
            tree.setCurrentItem(child)
            lw.setCurrentRow(1)
            _pump(2)
            self.assertEqual(table.item(2, 0).background().color(), custom_bg)
            self.assertEqual(table.item(2, 0).foreground().color(), custom_fg)

            # Inline editors have opaque readable input background
            t_idx = table.model().index(0, 0)
            t_editor = table.itemDelegate().createEditor(
                table.viewport(), table.viewOptions() if hasattr(table, "viewOptions") else MagicMock(text="Row 0"), t_idx
            )
            self.assertTrue(t_editor.autoFillBackground())
            self.assertEqual(t_editor.palette().base().color().alpha(), 255)
            t_editor.deleteLater()

            tr_idx = tree.model().index(0, 0)
            tr_editor = tree.itemDelegate().createEditor(
                tree.viewport(), MagicMock(text="Root"), tr_idx
            )
            self.assertTrue(tr_editor.autoFillBackground())
            self.assertEqual(tr_editor.palette().base().color().alpha(), 255)
            tr_editor.deleteLater()

            # Switch across dark + solid + high_contrast + mica_alt without crash
            for theme, mat in (
                (Theme.DARK, "mica"),
                (Theme.DARK, "mica_alt"),
                (Theme.DARK, "acrylic"),
                (Theme.LIGHT, "solid"),
                (Theme.DARK, "high_contrast"),
            ):
                host.setProperty("fluentMaterial", mat)
                setTheme(theme, save=False)
                _pump(3)
                px = host.grab()
                self.assertFalse(px.isNull())
                expected_base = _resolve_surface_color(table, "data", "normal")
                self.assertEqual(table.viewport().palette().base().color(), expected_base)
        finally:
            host.close()
            host.deleteLater()
            _pump(2)

    def test_data_grid_and_frozen_column_selection_editing_and_fallback(self):
        host = QWidget()
        host.setProperty("fluentMaterial", "mica")
        lay = QVBoxLayout(host)

        cols = [
            DataColumn("name", "名称", DataColumnType.TEXT, editable=True),
            DataColumn("score", "分值", DataColumnType.NUMBER, editable=True),
            DataColumn("status", "状态", DataColumnType.STATUS, editable=False),
        ]
        rows = [
            {"id": 1, "name": "Alpha", "score": 92.5, "status": "ok"},
            {"id": 2, "name": "Beta", "score": 81.0, "status": "warning"},
            {"id": 3, "name": "Gamma", "score": 64.0, "status": "error"},
        ]
        grid = FluentDataGrid(columns=cols, records=rows, parent=host)

        model = QStandardItemModel(4, 3, host)
        model.setHorizontalHeaderLabels(["Key", "Metric", "Note"])
        for r in range(4):
            for c in range(3):
                model.setItem(r, c, QStandardItem(f"R{r}C{c}"))
        frozen = FrozenColumnTableView(model, frozenColumnCount=1, parent=host)

        lay.addWidget(grid, 2)
        lay.addWidget(frozen, 1)
        host.resize(760, 580)
        host.show()
        _pump(4)

        try:
            # Select + edit via DataGrid model & inline delegate
            self.assertTrue(grid.selectRecordById(1))
            ok, _err = grid.updateRecord(1, {"name": "Alpha-Edited", "score": 98.0})
            self.assertTrue(ok)
            self.assertEqual(grid.recordById(1)["name"], "Alpha-Edited")

            # Number editor is opaque
            proxy_idx = grid.proxyModel().index(0, 2)  # score col (0=check, 1=name, 2=score)
            num_editor = grid.view().itemDelegate().createEditor(
                grid.view().viewport(), MagicMock(text="98.0"), proxy_idx
            )
            self.assertTrue(num_editor.autoFillBackground())
            self.assertEqual(num_editor.palette().base().color().alpha(), 255)
            num_editor.deleteLater()

            # Frozen table selection sync
            frozen.frozenView().selectRow(2)
            _pump(2)
            sel_rows = {i.row() for i in frozen.mainView().selectionModel().selectedRows()}
            self.assertIn(2, sel_rows)

            # Fallback to solid & high_contrast
            host.setProperty("fluentEffectsAllowed", False)
            host.setProperty("fluentMaterial", "solid")
            _pump(3)
            self.assertEqual(grid.view().viewport().palette().base().color().alpha(), 255)

            host.setProperty("fluentMaterial", "high_contrast")
            setTheme(Theme.DARK, save=False)
            _pump(3)
            self.assertIn("2px solid", frozen.mainView().styleSheet())
            self.assertFalse(host.grab().isNull())
        finally:
            host.close()
            host.deleteLater()
            _pump(2)

    # ------------------------------------------------------------------
    # 2. Hybrid: no direct windowEffect.setMicaEffect; controller refresh
    # ------------------------------------------------------------------
    def test_hybrid_window_uses_material_controller_and_no_direct_set_mica(self):
        hybrid_src = Path(qfluentwidgets.__file__).parent / "hybrid" / "fluent_hybrid_window.py"
        src_text = hybrid_src.read_text(encoding="utf-8")
        self.assertNotIn("setMicaEffect", src_text)

        with _InjectedMaterialControllerContext(default_effective="mica") as ctx:
            win = FluentHybridWindow()
            spy_mica = MagicMock(side_effect=AssertionError("direct windowEffect.setMicaEffect must not be called"))
            win.windowEffect.setMicaEffect = spy_mica
            win.setWindowTitle("Hybrid P2 Test")
            win.show()
            _pump(4)
            try:
                ctrl = ctx.controllers[id(win)]
                before_refresh = ctrl.refresh_calls

                # Theme switch must coordinate controller.refresh() without direct setMicaEffect
                setTheme(Theme.DARK, save=False)
                _pump(4)
                self.assertGreater(ctrl.refresh_calls, before_refresh)
                self.assertEqual(spy_mica.call_count, 0)
                self.assertEqual(win.bridge.theme, "Dark")
                self.assertEqual(win.bridge.materialMode, "mica")
                self.assertEqual(win.bridge.windowEffect, "Mica")

                # Controller emits mica_alt -> bridge syncs MicaAlt
                ctrl.emit_effective("mica_alt")
                _pump(2)
                self.assertEqual(win.bridge.materialMode, "mica_alt")
                self.assertEqual(win.bridge.windowEffect, "MicaAlt")

                # Controller falls back to solid -> QML bridge receives "None" so solid backdrop paints
                ctrl.emit_effective("solid", fallback_reason="transparency_disabled")
                _pump(2)
                self.assertEqual(win.bridge.materialMode, "solid")
                self.assertEqual(win.bridge.windowEffect, "None")

                # setWindowEffect delegates through controller.set_request
                win.setWindowEffect(WindowEffect.ACRYLIC)
                _pump(2)
                self.assertIn("acrylic", ctrl.request_history)
                self.assertEqual(win.bridge.windowEffect, "Acrylic")
                self.assertEqual(spy_mica.call_count, 0)

                # QML style colors remain valid hex (#RRGGBB or #AARRGGBB)
                for key in ("background", "surface"):
                    val = win.bridge.style.get(key, "")
                    self.assertTrue(val.startswith("#"), f"style[{key!r}]={val!r} must be QML hex color")
            finally:
                win.close()
                win.deleteLater()
                _pump(3)

    # ------------------------------------------------------------------
    # 3. ECharts: Web CSS variables, theme event, opaque canvas & custom opt
    # ------------------------------------------------------------------
    def test_echarts_css_vars_theme_event_opaque_canvas_and_business_override(self):
        host = QWidget()
        host.setProperty("fluentMaterial", "mica")
        lay = QVBoxLayout(host)

        chart = None
        try:
            for cls in (EChartsWidget, EChartsWidgetStrict):
                setTheme(Theme.LIGHT, save=False)
                host.setProperty("fluentMaterial", "mica")
                _pump(2)
                with patch.object(cls, "setUrl") as set_url_mock:
                    chart = cls(host)
                self.assertTrue(set_url_mock.called)
                lay.addWidget(chart)

                js_calls = []
                bg_calls = []
                fake_page = MagicMock()
                fake_page.runJavaScript.side_effect = lambda code: js_calls.append(code)
                fake_page.setBackgroundColor.side_effect = lambda c: bg_calls.append(QColor(c))
                with patch.object(chart, "page", return_value=fake_page):
                    chart.isLoaded = True

                    # Default canvas is explicitly opaque
                    payload_light = chart.syncTheme()
                    self.assertEqual(payload_light["theme"], "light")
                    self.assertEqual(payload_light["material"], "mica")
                    self.assertEqual(chart.canvasBackgroundColor().alpha(), 255)
                    self.assertIn("--fluent-surface-data", payload_light["cssVars"])
                    self.assertIn("--fluent-surface-popup", payload_light["cssVars"])
                    self.assertIn("--fluent-accent", payload_light["cssVars"])
                    self.assertTrue(any("fluent-theme-change" in s for s in js_calls))
                    self.assertTrue(any("--fluent-surface-data" in s for s in js_calls))

                    # Switch to dark + solid fallback updates CSS vars & event
                    setTheme(Theme.DARK, save=False)
                    host.setProperty("fluentMaterial", "solid")
                    payload_dark = chart.syncTheme()
                    self.assertEqual(payload_dark["theme"], "dark")
                    self.assertEqual(payload_dark["material"], "solid")
                    self.assertEqual(payload_dark["cssVars"]["--fluent-effects-allowed"], "0")
                    self.assertEqual(bg_calls[-1].alpha(), 255)

                    # Business custom canvas background survives theme toggle
                    chart.setCanvasBackgroundColor("#102030")
                    setTheme(Theme.LIGHT, save=False)
                    payload_custom = chart.syncTheme()
                    self.assertTrue(payload_custom["customBackground"])
                    self.assertEqual(chart.canvasBackgroundColor().name().lower(), "#102030")

                    # Business chart option is never mutated and custom backgroundColor passes through verbatim
                    business_option = {
                        "backgroundColor": "#112233",
                        "series": [{"type": "line", "data": [1, 2, 3]}],
                    }
                    snapshot = dict(business_option)
                    chart.setOption(business_option)
                    self.assertEqual(business_option, snapshot)
                    self.assertTrue(any("#112233" in s for s in js_calls))

                    # Reset custom canvas background returns to Fluent data surface
                    chart.setCanvasBackgroundColor(None)
                    self.assertFalse(chart.themePayload()["customBackground"])
                chart.close()
                chart.deleteLater()
                chart = None
                _pump(2)
        finally:
            if chart is not None:
                chart.close()
            host.close()
            host.deleteLater()
            _pump(2)

    def test_echarts_strict_no_global_filter_and_local_context_menu_blocking(self):
        """Regression: real EChartsWidgetStrict must never install a QApplication eventFilter
        and must block right-click/context menu only on itself and owned descendants."""
        from PySide6.QtCore import QChildEvent, QPointF
        from PySide6.QtGui import QContextMenuEvent, QKeyEvent, QMouseEvent
        from qfluentwidgets.components.charts import echarts_widget_strict as strict_mod

        if not strict_mod.WEBENGINE_AVAILABLE:
            self.skipTest("QtWebEngine unavailable")

        app = QApplication.instance()
        host = QWidget()
        external = QWidget(host)
        external.setContextMenuPolicy(Qt.ContextMenuPolicy.DefaultContextMenu)
        chart = None
        try:
            with patch.object(strict_mod.EChartsWidgetStrict, "setUrl"), \
                    patch.object(app, "installEventFilter", side_effect=AssertionError("global installEventFilter forbidden")):
                chart = strict_mod.EChartsWidgetStrict(host)
                self.assertEqual(chart.contextMenuPolicy(), Qt.ContextMenuPolicy.CustomContextMenu)

                child = QWidget(chart)
                # External focusProxy must never receive NoContextMenu or local event filter
                child.setFocusProxy(external)
                chart._installSubtreeContextMenuFilters()
                self.assertEqual(child.contextMenuPolicy(), Qt.ContextMenuPolicy.NoContextMenu)
                self.assertEqual(external.contextMenuPolicy(), Qt.ContextMenuPolicy.DefaultContextMenu)
                self.assertNotIn(external, chart._filteredWidgets)

                # Delayed child registered via ChildPolished is guarded locally
                late_child = QWidget(chart)
                chart.eventFilter(chart, QChildEvent(QEvent.Type.ChildPolished, late_child))
                self.assertEqual(late_child.contextMenuPolicy(), Qt.ContextMenuPolicy.NoContextMenu)
                self.assertIn(late_child, chart._filteredWidgets)

                pt = QPointF(5, 5)
                ctx_ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pt.toPoint(), pt.toPoint())
                r_press = QMouseEvent(QEvent.Type.MouseButtonPress, pt, pt, Qt.MouseButton.RightButton, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier)
                l_press = QMouseEvent(QEvent.Type.MouseButtonPress, pt, pt, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
                k_press = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier, "a")

                # Right-click & ContextMenu on chart and owned child are blocked
                self.assertTrue(chart.eventFilter(chart, ctx_ev))
                self.assertTrue(chart.eventFilter(child, ctx_ev))
                self.assertTrue(chart.eventFilter(child, r_press))

                # Left-click, keyboard, external sibling, and reparented child pass through
                self.assertFalse(chart.eventFilter(child, l_press))
                self.assertFalse(chart.eventFilter(child, k_press))
                self.assertFalse(chart.eventFilter(external, ctx_ev))
                self.assertFalse(chart.eventFilter(external, r_press))

                late_child.setParent(host)
                self.assertFalse(chart.eventFilter(late_child, ctx_ev))
                self.assertFalse(chart.eventFilter(late_child, r_press))
        finally:
            if chart is not None:
                chart.close()
                chart.deleteLater()
            host.close()
            host.deleteLater()
            _pump(2)

    # ------------------------------------------------------------------
    # 4. VisPy & DrawingView: opaque canvas, custom color & export intact
    # ------------------------------------------------------------------
    def test_vispy_and_drawing_view_opaque_canvas_and_custom_color(self):
        host = QWidget()
        host.setProperty("fluentMaterial", "mica")
        lay = QVBoxLayout(host)

        v2d = VispyWidget2D(host)
        v3d = VispyWidget3D(host)
        scene = VispySceneView(host)
        drawing = DrawingView(host)
        lay.addWidget(v2d)
        lay.addWidget(v3d)
        lay.addWidget(scene)
        lay.addWidget(drawing)
        host.resize(820, 620)
        host.show()
        _pump(4)

        try:
            # Explicit opaque default canvas colors
            self.assertEqual(v2d.background_color(), "#F5F5F5")
            self.assertEqual(v3d.background_color(), "#F5F5F5")
            self.assertEqual(drawing.canvasBackgroundColor(), "#F5F5F5")
            if v2d.canvas and v2d.canvas.native_widget:
                self.assertFalse(v2d.canvas.native_widget.testAttribute(Qt.WA_TranslucentBackground))

            # Dark theme updates default opaque canvas
            setTheme(Theme.DARK, save=False)
            _pump(3)
            self.assertEqual(v2d.background_color(), "#202020")
            self.assertEqual(scene.background_color(), "#202020")
            self.assertEqual(drawing.canvasBackgroundColor(), "#202020")

            # Custom canvas color is forced opaque and survives Light/Dark + Mica/Solid switches
            v2d.set_background_color((18, 52, 86, 128))
            drawing.setCanvasBackgroundColor("#1A2B3C")
            self.assertEqual(v2d.background_color(), "#123456")
            self.assertEqual(drawing.canvasBackgroundColor(), "#1A2B3C")

            setTheme(Theme.LIGHT, save=False)
            host.setProperty("fluentMaterial", "solid")
            _pump(3)
            self.assertEqual(v2d.background_color(), "#123456")
            self.assertEqual(drawing.canvasBackgroundColor(), "#1A2B3C")

            # High contrast fallback applies when custom override is cleared
            v2d.set_background_color(None)
            drawing.setCanvasBackgroundColor(None)
            host.setProperty("fluentMaterial", "high_contrast")
            setTheme(Theme.DARK, save=False)
            _pump(3)
            self.assertTrue(v2d.background_color().startswith("#"))
            self.assertEqual(len(v2d.background_color()), 7)
            self.assertIn("2px solid", drawing.configPanel.styleSheet())

            # Drawing export paths remain untouched & functional
            from qfluentwidgets.components.vispy.drawing.workbench import DrawingViewWorkbench

            self.assertTrue(hasattr(drawing.drawingWidget, "exportMapSnapshot"))
            self.assertTrue(hasattr(DrawingViewWorkbench, "export_svg_string"))
            self.assertTrue(hasattr(DrawingViewWorkbench, "export_svg_to_file"))
        finally:
            drawing.shutdown()
            host.close()
            host.deleteLater()
            _pump(3)

    # ------------------------------------------------------------------
    # 5. Floating Dock: rebind top-level controller on float / redock
    # ------------------------------------------------------------------
    def test_floating_dock_rebinds_material_controller_and_auto_hide_surface(self):
        with _InjectedMaterialControllerContext(default_effective="mica") as ctx:
            host = FluentDockHost()
            host.setCentralWidget(QLabel("Central", host))
            dock = FluentDockWidget(
                "属性检查器",
                host,
                objectName="p2_floating_inspector",
                widget=QLabel("Inspector Content"),
            )
            rebound_events = []
            dock.materialHostRebound.connect(lambda w, fl: rebound_events.append((w, fl)))

            host.addDock(dock, Qt.DockWidgetArea.RightDockWidgetArea)
            host.resize(800, 500)
            host.show()
            _pump(4)

            try:
                # Docked -> bound to host top-level window & host controller
                self.assertFalse(dock.isFloating())
                self.assertIs(dock.boundMaterialWindow(), host)
                host_ctrl = ctx.controllers[id(host)]
                self.assertIs(dock.boundMaterialController(), host_ctrl)

                # Float -> becomes independent top-level window with its own controller & refresh
                dock.setFloating(True)
                _pump(4)
                self.assertTrue(dock.isFloating())
                self.assertIs(dock.boundMaterialWindow(), dock)
                self.assertIn(id(dock), ctx.controllers)
                float_ctrl = ctx.controllers[id(dock)]
                self.assertIs(dock.boundMaterialController(), float_ctrl)
                self.assertGreaterEqual(float_ctrl.refresh_calls, 1)
                self.assertTrue(any(w is dock and fl is True for w, fl in rebound_events))

                # Updating floating dock controller updates floating dock stylesheet directly
                float_ctrl.emit_effective("high_contrast")
                _pump(2)
                self.assertIn("2px solid", dock.styleSheet())

                # Re-dock -> unbinds floating controller and rebinds back to host
                dock.setFloating(False)
                _pump(4)
                self.assertFalse(dock.isFloating())
                self.assertIs(dock.boundMaterialWindow(), host)
                self.assertIs(dock.boundMaterialController(), host_ctrl)

                # AutoHideDockManager reacts to high contrast & dark theme cleanly
                auto_hide = AutoHideDockManager(QLabel("Work"), host, dockHost=host)
                auto_hide.registerDock("ah_log", "日志", QLabel("Log"), side=AutoHideSide.BOTTOM)
                host.setProperty("fluentMaterial", "high_contrast")
                setTheme(Theme.DARK, save=False)
                auto_hide._applyDesignTokens()
                self.assertIn("2px solid", auto_hide.styleSheet())
            finally:
                dock.close()
                host.close()
                host.deleteLater()
                _pump(3)

    # ------------------------------------------------------------------
    # 6. Screenshot verification to temp dir (never committed)
    # ------------------------------------------------------------------
    def test_capture_p2_representative_screenshots_to_temp_dir(self):
        out_dir = Path(os.environ.get("P2_SCREENSHOT_DIR") or (Path(tempfile.gettempdir()) / "p2_fluent_material_screenshots"))
        out_dir.mkdir(parents=True, exist_ok=True)

        host = QWidget()
        lay = QVBoxLayout(host)
        table = SortableTableWidget(host)
        table.setRowCount(3)
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["组件", "状态", "备注"])
        for r, (c0, c1, c2) in enumerate([
            ("TableView", "Ready", "高可读数据表面"),
            ("DataGrid", "Selected", "选中态与编辑"),
            ("VisPy", "Opaque", "明确不透明画布"),
        ]):
            table.setItem(r, 0, QTableWidgetItem(c0))
            table.setItem(r, 1, QTableWidgetItem(c1))
            table.setItem(r, 2, QTableWidgetItem(c2))
        table.selectRow(1)

        cols = [
            DataColumn("name", "模块", DataColumnType.TEXT),
            DataColumn("score", "帧率", DataColumnType.NUMBER),
            DataColumn("status", "状态", DataColumnType.STATUS),
        ]
        grid = FluentDataGrid(
            columns=cols,
            records=[
                {"id": 1, "name": "Hybrid", "score": 60, "status": "ok"},
                {"id": 2, "name": "ECharts", "score": 58, "status": "ok"},
                {"id": 3, "name": "FloatingDock", "score": 60, "status": "warning"},
            ],
            parent=host,
        )
        self.assertTrue(grid.selectRecordById(2))

        lay.addWidget(table)
        lay.addWidget(grid)
        host.resize(820, 620)
        host.show()
        _pump(4)

        try:
            for tag, theme, mat in (
                ("light_mica", Theme.LIGHT, "mica"),
                ("dark_mica", Theme.DARK, "mica"),
                ("dark_solid", Theme.DARK, "solid"),
                ("dark_high_contrast", Theme.DARK, "high_contrast"),
            ):
                setTheme(theme, save=False)
                host.setProperty("fluentMaterial", mat)
                _pump(3)
                path = out_dir / f"p2_data_{tag}.png"
                self.assertTrue(host.grab().save(str(path)))
                self.assertGreater(path.stat().st_size, 0)
        finally:
            host.close()
            host.deleteLater()
            _pump(2)


if __name__ == "__main__":
    unittest.main()
