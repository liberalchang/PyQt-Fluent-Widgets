# coding:utf-8
"""Section 5.2 Window & Material acceptance page for Liber Gallery.

Three-pane acceptance workbench:
- Left: material request, host window type, light/dark mode, accent color,
  standalone FluentWindow vs plain QWidget comparison launchers, diagnostic toggle.
- Center: reusable MaterialSurfaceShowcase (Navigation, Form, Table, Chart, Popup).
- Right: actual backend, property readback, apiAccepted/status/fallbackReason,
  multi-window independent status, system restrictions, local blur dependencies,
  and selected widget surface provenance & diagnostic tree.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
import weakref

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fluentkit import (
    BodyLabel,
    CaptionLabel,
    CardWidget,
    ComboBox,
    FluentIcon,
    FluentWindow,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SemanticColor,
    StrongBodyLabel,
    SwitchButton,
    Theme,
    ToolTipFilter,
    ToolTipPosition,
    colorToQss,
    designTokens,
    isDarkThemeMode,
    qconfig,
    semanticColor,
    setTheme,
    setThemeColor,
)
from fluentkit.common.material_surface import is_high_contrast
from fluentkit.common.theme_qss_adapter import build_scrollbar_qss
from fluentkit.components.theme_designer.catalog import (
    ACCENT_PRESETS,
    MATERIAL_MODE_LABELS,
    material_mode_label,
)
from fluentkit.components.theme_designer.material_bridge import (
    ALL_MATERIAL_MODE_VALUES,
    MaterialDiagnosticSnapshot,
    WidgetSurfaceDiagnosis,
    extract_material_snapshot,
    format_readback,
    get_controller_for,
    get_effects_allowed,
    get_surface_color,
    normalize_material_value,
    probe_local_blur_dependencies,
    probe_system_restrictions,
    to_baseline_material_mode,
    to_material_mode_or_str,
)
from fluentkit.components.theme_designer.material_preview import MaterialSurfaceShowcase


_REQUEST_CHOICES = ("inherit",) + ALL_MATERIAL_MODE_VALUES


def _fill_request_combo(combo: ComboBox) -> None:
    combo.clear()
    for val in _REQUEST_CHOICES:
        zh, _desc = MATERIAL_MODE_LABELS[val]
        combo.addItem(f"{zh} ({val})", userData=(None if val == "inherit" else val))


def _format_snapshot_line(snap: MaterialDiagnosticSnapshot) -> str:
    acc = "接受" if snap.apiAccepted is True else ("拒绝" if snap.apiAccepted is False else "未返回")
    rb = format_readback(snap.readback)
    reason = f" · {snap.fallbackReason}" if snap.fallbackReason else ""
    return (
        f"请求={snap.requested} · 实际={snap.effective} · 后端={snap.backend} "
        f"· 状态={snap.statusLabel} · 接口={acc} · 回读={rb}{reason}"
    )


class _ComparisonToolbar(QFrame):
    """Compact material switcher & live controller status bar inside comparison windows."""

    requestChosen = Signal(object)  # str or None
    refreshRequested = Signal()

    def __init__(self, host_desc: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("MaterialComparisonToolbar")
        self.setProperty("fluentSurfaceRole", "card")
        self.setAttribute(Qt.WA_StyledBackground, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.hostLabel = StrongBodyLabel(host_desc, self)
        row.addWidget(self.hostLabel)
        row.addStretch(1)

        row.addWidget(CaptionLabel("窗口请求：", self))
        self.requestCombo = ComboBox(self)
        self.requestCombo.setAccessibleName("选择对照窗口材质请求")
        _fill_request_combo(self.requestCombo)
        self.requestCombo.currentIndexChanged.connect(self._on_combo_changed)
        row.addWidget(self.requestCombo)

        self.refreshBtn = PushButton("刷新", self, FluentIcon.SYNC)
        self.refreshBtn.clicked.connect(self.refreshRequested.emit)
        row.addWidget(self.refreshBtn)
        root.addLayout(row)

        self.statusLabel = CaptionLabel("", self)
        self.statusLabel.setWordWrap(True)
        root.addWidget(self.statusLabel)

    def _on_combo_changed(self, idx: int) -> None:
        self.requestChosen.emit(self.requestCombo.itemData(idx))

    def setCurrentRequest(self, req: Optional[str]) -> None:
        norm = normalize_material_value(req)
        for i in range(self.requestCombo.count()):
            if self.requestCombo.itemData(i) == norm:
                self.requestCombo.blockSignals(True)
                self.requestCombo.setCurrentIndex(i)
                self.requestCombo.blockSignals(False)
                break

    def setSnapshot(self, snap: MaterialDiagnosticSnapshot) -> None:
        self.statusLabel.setText(_format_snapshot_line(snap))


class StandaloneFluentMaterialWindow(FluentWindow):
    """Standalone FluentWindow comparison host bound to the unified material controller."""

    statusUpdated = Signal(object)  # MaterialDiagnosticSnapshot

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        initialRequest: Optional[str] = None,
        controller_factory: Optional[Callable[[QWidget], Any]] = None,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ):
        super().__init__(
            parent,
            autoExpandWidth=True,
            autoResizeNavigation=True,
            autoDetectContentMinimumWidth=True,
        )
        self.setObjectName("StandaloneFluentMaterialWindow")
        self.setWindowTitle("窗口与材质对照 · 独立 FluentWindow")
        self.resize(980, 680)
        self._controller_factory = controller_factory
        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self._requested: Optional[str] = normalize_material_value(initialRequest)
        self._cleaned = False
        self._snapshot: Optional[MaterialDiagnosticSnapshot] = None

        self._page = QWidget(self)
        self._page.setObjectName("FluentComparisonPage")
        self._page.setProperty("fluentSurfaceRole", "content")
        pl = QVBoxLayout(self._page)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.setSpacing(8)

        self.toolbar = _ComparisonToolbar("宿主类型：FluentWindow（无边框标题栏 + 导航框架）", self._page)
        self.toolbar.setCurrentRequest(self._requested)
        self.toolbar.requestChosen.connect(self.setMaterialRequest)
        self.toolbar.refreshRequested.connect(self.refreshMaterial)
        pl.addWidget(self.toolbar)

        self.showcase = MaterialSurfaceShowcase(
            self._page,
            surface_resolver=surface_resolver,
            effects_checker=effects_checker,
        )
        pl.addWidget(self.showcase, 1)
        self.addSubInterface(self._page, FluentIcon.TRANSPARENT, "窗口与材质")

        self._controller = get_controller_for(self, factory=self._controller_factory)
        if self._controller is not None:
            sig = getattr(self._controller, "resultChanged", None)
            if sig is not None:
                sig.connect(self._on_controller_result)

        self.setMaterialRequest(self._requested)

    def materialController(self) -> Any:
        return self._controller

    def materialSnapshot(self) -> MaterialDiagnosticSnapshot:
        if self._snapshot is None:
            self._snapshot = extract_material_snapshot(
                self,
                controller=self._controller,
                requested_override=self._requested,
                effects_checker=self._effects_checker,
            )
        return self._snapshot

    def setMaterialRequest(self, mode_or_none: Optional[str]) -> MaterialDiagnosticSnapshot:
        self._requested = normalize_material_value(mode_or_none)
        self.toolbar.setCurrentRequest(self._requested)
        if self._controller is not None and hasattr(self._controller, "set_request"):
            self._controller.set_request(to_material_mode_or_str(self._requested))
        return self._render_snapshot()

    def refreshMaterial(self) -> MaterialDiagnosticSnapshot:
        if self._cleaned:
            return self.materialSnapshot()
        if self._controller is not None and hasattr(self._controller, "refresh"):
            self._controller.refresh()
        return self._render_snapshot()

    def _render_snapshot(self, result: Any = None) -> MaterialDiagnosticSnapshot:
        if self._cleaned:
            return self.materialSnapshot()
        snap = extract_material_snapshot(
            self,
            result=result,
            controller=self._controller,
            requested_override=self._requested,
            effects_checker=self._effects_checker,
        )
        self._snapshot = snap
        self.toolbar.setSnapshot(snap)
        self.showcase.refreshSurfaces()
        self.statusUpdated.emit(snap)
        return snap

    def _on_controller_result(self, result: Any) -> None:
        if self._cleaned:
            return
        self._render_snapshot(result=result)

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        if self._controller is not None:
            sig = getattr(self._controller, "resultChanged", None)
            if sig is not None:
                try:
                    sig.disconnect(self._on_controller_result)
                except (RuntimeError, TypeError):
                    pass
        self.showcase.cleanup()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)


class StandalonePlainMaterialWindow(QWidget):
    """Standalone plain QWidget comparison host bound to the unified material controller."""

    statusUpdated = Signal(object)  # MaterialDiagnosticSnapshot

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        initialRequest: Optional[str] = None,
        controller_factory: Optional[Callable[[QWidget], Any]] = None,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("StandalonePlainMaterialWindow")
        self.setWindowTitle("窗口与材质对照 · 普通 QWidget 窗口")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setProperty("fluentSurfaceRole", "base")
        self.resize(940, 650)
        self._controller_factory = controller_factory
        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self._requested: Optional[str] = normalize_material_value(initialRequest)
        self._cleaned = False
        self._snapshot: Optional[MaterialDiagnosticSnapshot] = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        self.toolbar = _ComparisonToolbar("宿主类型：普通 QWidget（原生系统边框对照）", self)
        self.toolbar.setCurrentRequest(self._requested)
        self.toolbar.requestChosen.connect(self.setMaterialRequest)
        self.toolbar.refreshRequested.connect(self.refreshMaterial)
        lay.addWidget(self.toolbar)

        self.showcase = MaterialSurfaceShowcase(
            self,
            surface_resolver=surface_resolver,
            effects_checker=effects_checker,
        )
        lay.addWidget(self.showcase, 1)

        self._controller = get_controller_for(self, factory=self._controller_factory)
        if self._controller is not None:
            sig = getattr(self._controller, "resultChanged", None)
            if sig is not None:
                sig.connect(self._on_controller_result)

        designTokens.subscribe(self, self._apply_style)
        self.setMaterialRequest(self._requested)

    def materialController(self) -> Any:
        return self._controller

    def materialSnapshot(self) -> MaterialDiagnosticSnapshot:
        if self._snapshot is None:
            self._snapshot = extract_material_snapshot(
                self,
                controller=self._controller,
                requested_override=self._requested,
                effects_checker=self._effects_checker,
            )
        return self._snapshot

    def setMaterialRequest(self, mode_or_none: Optional[str]) -> MaterialDiagnosticSnapshot:
        self._requested = normalize_material_value(mode_or_none)
        self.toolbar.setCurrentRequest(self._requested)
        if self._controller is not None and hasattr(self._controller, "set_request"):
            self._controller.set_request(to_material_mode_or_str(self._requested))
        return self._render_snapshot()

    def refreshMaterial(self) -> MaterialDiagnosticSnapshot:
        if self._cleaned:
            return self.materialSnapshot()
        if self._controller is not None and hasattr(self._controller, "refresh"):
            self._controller.refresh()
        return self._render_snapshot()

    def _render_snapshot(self, result: Any = None) -> MaterialDiagnosticSnapshot:
        if self._cleaned:
            return self.materialSnapshot()
        snap = extract_material_snapshot(
            self,
            result=result,
            controller=self._controller,
            requested_override=self._requested,
            effects_checker=self._effects_checker,
        )
        self._snapshot = snap
        self.toolbar.setSnapshot(snap)
        self._apply_style()
        self.showcase.refreshSurfaces()
        self.statusUpdated.emit(snap)
        return snap

    def _on_controller_result(self, result: Any) -> None:
        if self._cleaned:
            return
        self._render_snapshot(result=result)

    def _apply_style(self, *_args) -> None:
        if self._cleaned:
            return
        snap = self.materialSnapshot()
        base_c, _ = get_surface_color(
            self, "base", "normal",
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        win_bg = "transparent" if snap.isTranslucentBackdropActive() else colorToQss(base_c)
        self.setStyleSheet(f"#StandalonePlainMaterialWindow {{ background-color: {win_bg}; }}")

    def paintEvent(self, event) -> None:
        if self._snapshot is not None and self._snapshot.isTranslucentBackdropActive():
            painter = QPainter(self)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            painter.end()
        super().paintEvent(event)

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        if self._controller is not None:
            sig = getattr(self._controller, "resultChanged", None)
            if sig is not None:
                try:
                    sig.disconnect(self._on_controller_result)
                except (RuntimeError, TypeError):
                    pass
        try:
            designTokens.unsubscribe(self)
        except Exception:
            pass
        self.showcase.cleanup()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)


class WindowMaterialPage(QWidget):
    """Three-pane Window & Material acceptance workbench for Liber Gallery (Section 5.2)."""

    _COMPACT_BREAKPOINT = 820
    _SCROLLBAR_GUTTER = 14

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        controller_factory: Optional[Callable[[QWidget], Any]] = None,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("WindowMaterialPage")
        self.setProperty("fluentSurfaceRole", "content")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._controller_factory = controller_factory
        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self._host_controller: Any = None
        self._host_controller_window: Optional[QWidget] = None
        self._host_requested: Optional[str] = None
        self._spawned_windows: List[QWidget] = []
        self._tooltip_filters: List[ToolTipFilter] = []
        self._cleaned = False
        self._compact_mode: Optional[bool] = None
        self._gutter_syncing = False
        self._initial_splitter_applied = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        self._root_layout = root

        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)

        self.compactScroll = ScrollArea(self)
        self.compactScroll.setObjectName("WindowMaterialCompactScroll")
        self.compactScroll.setWidgetResizable(True)
        self.compactScroll.setFrameShape(QFrame.NoFrame)
        self.compactScroll.enableTransparentBackground()
        self.compactScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._compact_host = QWidget(self.compactScroll)
        self._compact_host.setObjectName("WindowMaterialCompactHost")
        self._compact_host.setAutoFillBackground(False)
        self._compact_layout = QVBoxLayout(self._compact_host)
        self._compact_layout.setContentsMargins(0, 0, 0, 0)
        self._compact_layout.setSpacing(8)
        self.compactScroll.setWidget(self._compact_host)
        self._bind_scroll_gutter(self.compactScroll)
        self.compactScroll.hide()

        # ---- Left pane: Request, Window type, Theme, Accent, Comparison, Diagnostics ----
        self.leftScroll = ScrollArea(self.splitter)
        self.leftScroll.setObjectName("WindowMaterialLeftScroll")
        self.leftScroll.setWidgetResizable(True)
        self.leftScroll.setFrameShape(QFrame.NoFrame)
        self.leftScroll.enableTransparentBackground()
        self.leftScroll.setMinimumWidth(205)
        self.leftScroll.setMaximumWidth(290)
        self._bind_scroll_gutter(self.leftScroll)

        left_host = QWidget(self.leftScroll)
        left_host.setObjectName("WindowMaterialLeftPane")
        left_host.setProperty("fluentSurfaceRole", "card")
        left_host.setAttribute(Qt.WA_StyledBackground, True)
        self._left_host = left_host
        ll = QVBoxLayout(left_host)
        ll.setContentsMargins(10, 10, 10, 10)
        ll.setSpacing(8)

        left_title = StrongBodyLabel("窗口与材质控制", left_host)
        left_title.setWordWrap(True)
        left_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        ll.addWidget(left_title)

        ll.addWidget(CaptionLabel("材质请求", left_host))
        self.requestCombo = ComboBox(left_host)
        self.requestCombo.setAccessibleName("选择材质请求")
        self.requestCombo.setMinimumWidth(0)
        self.requestCombo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        _fill_request_combo(self.requestCombo)
        self.requestCombo.currentIndexChanged.connect(self._on_request_combo_changed)
        ll.addWidget(self.requestCombo)

        self._reqBtnsLayout = QBoxLayout(QBoxLayout.LeftToRight)
        self._reqBtnsLayout.setSpacing(6)
        self.applyHostBtn = PushButton("仅当前窗口", left_host)
        self.applyHostBtn.setMinimumWidth(0)
        self.applyHostBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.applyHostBtn.setToolTip("仅对当前顶层窗口调用控制器 set_request，不改动全局偏好")
        self._install_fluent_tooltip(self.applyHostBtn, ToolTipPosition.BOTTOM)
        self.applyHostBtn.clicked.connect(self.applyRequestToHostWindow)
        self.resetHostBtn = PushButton("恢复继承", left_host)
        self.resetHostBtn.setMinimumWidth(0)
        self.resetHostBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.resetHostBtn.setToolTip("撤销当前窗口覆盖（set_request(None)），恢复继承全局")
        self._install_fluent_tooltip(self.resetHostBtn, ToolTipPosition.BOTTOM)
        self.resetHostBtn.clicked.connect(self.clearHostWindowRequest)
        self._reqBtnsLayout.addWidget(self.applyHostBtn, 1)
        self._reqBtnsLayout.addWidget(self.resetHostBtn, 1)
        ll.addLayout(self._reqBtnsLayout)

        self.applyGlobalBtn = PrimaryPushButton("显式应用为全局材质", left_host)
        self.applyGlobalBtn.setMinimumWidth(0)
        self.applyGlobalBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.applyGlobalBtn.setToolTip("更新全局 designTokens 材质偏好并刷新已接入窗口")
        self._install_fluent_tooltip(self.applyGlobalBtn, ToolTipPosition.BOTTOM)
        self.applyGlobalBtn.clicked.connect(self.applyRequestGlobally)
        ll.addWidget(self.applyGlobalBtn)

        ll.addWidget(CaptionLabel("当前宿主窗口类型", left_host))
        self.windowTypeLabel = BodyLabel("", left_host)
        self.windowTypeLabel.setWordWrap(True)
        self.windowTypeLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        ll.addWidget(self.windowTypeLabel)

        ll.addWidget(CaptionLabel("深浅模式", left_host))
        self.themeCombo = ComboBox(left_host)
        self.themeCombo.setAccessibleName("切换深浅模式")
        self.themeCombo.setMinimumWidth(0)
        self.themeCombo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.themeCombo.addItem("浅色 (Light)", userData=Theme.LIGHT)
        self.themeCombo.addItem("深色 (Dark)", userData=Theme.DARK)
        self.themeCombo.currentIndexChanged.connect(self._on_theme_changed)
        ll.addWidget(self.themeCombo)

        ll.addWidget(CaptionLabel("强调色", left_host))
        self.accentCombo = ComboBox(left_host)
        self.accentCombo.setAccessibleName("选择强调色")
        self.accentCombo.setMinimumWidth(0)
        self.accentCombo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for hex_val, name in ACCENT_PRESETS:
            self.accentCombo.addItem(f"{name} ({hex_val})", userData=hex_val)
        self.accentCombo.currentIndexChanged.connect(self._on_accent_changed)
        ll.addWidget(self.accentCombo)

        ll.addWidget(CaptionLabel("独立宿主对照", left_host))
        self.openFluentWindowBtn = PushButton("打开独立 FluentWindow", left_host, FluentIcon.APPLICATION)
        self.openFluentWindowBtn.setMinimumWidth(0)
        self.openFluentWindowBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.openFluentWindowBtn.clicked.connect(self.openStandaloneFluentWindow)
        ll.addWidget(self.openFluentWindowBtn)

        self.openPlainWindowBtn = PushButton("打开普通 QWidget 对照", left_host, FluentIcon.LAYOUT)
        self.openPlainWindowBtn.setMinimumWidth(0)
        self.openPlainWindowBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.openPlainWindowBtn.clicked.connect(self.openStandalonePlainWindow)
        ll.addWidget(self.openPlainWindowBtn)

        diag_row = QHBoxLayout()
        diag_row.setSpacing(6)
        diag_lbl = CaptionLabel("诊断模式（高亮覆盖层）", left_host)
        diag_lbl.setWordWrap(True)
        diag_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        diag_row.addWidget(diag_lbl, 1)
        self.diagnosticSwitch = SwitchButton(left_host)
        self.diagnosticSwitch.setAccessibleName("开关诊断模式")
        self.diagnosticSwitch.checkedChanged.connect(self.setDiagnosticMode)
        diag_row.addWidget(self.diagnosticSwitch)
        ll.addLayout(diag_row)

        self.refreshBtn = PushButton("刷新控制器与诊断", left_host, FluentIcon.SYNC)
        self.refreshBtn.setMinimumWidth(0)
        self.refreshBtn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.refreshBtn.clicked.connect(self.refreshDiagnostics)
        ll.addWidget(self.refreshBtn)
        ll.addStretch(1)
        self.leftScroll.setWidget(left_host)

        # ---- Center pane: Shared MaterialSurfaceShowcase ----
        self.showcase = MaterialSurfaceShowcase(
            self.splitter,
            surface_resolver=surface_resolver,
            effects_checker=effects_checker,
        )
        self.showcase.diagnosisChanged.connect(self._update_widget_diagnosis_panel)

        # ---- Right pane: Live Diagnostics ----
        self.rightScroll = ScrollArea(self.splitter)
        self.rightScroll.setObjectName("WindowMaterialRightScroll")
        self.rightScroll.setWidgetResizable(True)
        self.rightScroll.setFrameShape(QFrame.NoFrame)
        self.rightScroll.enableTransparentBackground()
        self.rightScroll.setMinimumWidth(245)
        self.rightScroll.setMaximumWidth(380)
        self._bind_scroll_gutter(self.rightScroll)

        right_host = QWidget(self.rightScroll)
        right_host.setObjectName("WindowMaterialRightPane")
        right_host.setProperty("fluentSurfaceRole", "card")
        right_host.setAttribute(Qt.WA_StyledBackground, True)
        self._right_host = right_host
        rl = QVBoxLayout(right_host)
        rl.setContentsMargins(10, 10, 10, 10)
        rl.setSpacing(8)

        right_title = StrongBodyLabel("实时材质与表面诊断", right_host)
        right_title.setWordWrap(True)
        right_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        rl.addWidget(right_title)

        self.backendCard = CardWidget(right_host)
        bc_l = QVBoxLayout(self.backendCard)
        bc_l.setContentsMargins(10, 8, 10, 8)
        bc_l.setSpacing(4)
        bc_title = StrongBodyLabel("1. 实际后端与属性回读", self.backendCard)
        bc_title.setWordWrap(True)
        bc_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bc_l.addWidget(bc_title)
        self.backendSummaryLabel = CaptionLabel("", self.backendCard)
        self.backendSummaryLabel.setWordWrap(True)
        self.backendSummaryLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.backendSummaryLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bc_l.addWidget(self.backendSummaryLabel)
        rl.addWidget(self.backendCard)

        self.windowsCard = CardWidget(right_host)
        wc_l = QVBoxLayout(self.windowsCard)
        wc_l.setContentsMargins(10, 8, 10, 8)
        wc_l.setSpacing(4)
        wc_title = StrongBodyLabel("2. 各窗口独立状态", self.windowsCard)
        wc_title.setWordWrap(True)
        wc_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        wc_l.addWidget(wc_title)
        self.windowsTable = QTableWidget(0, 4, self.windowsCard)
        self.windowsTable.setObjectName("WindowMaterialWindowsTable")
        self.windowsTable.setProperty("fluentSurfaceRole", "data")
        self.windowsTable.setAlternatingRowColors(True)
        self.windowsTable.setHorizontalHeaderLabels(["窗口", "实际", "状态", "降级/说明"])
        self.windowsTable.verticalHeader().setVisible(False)
        self.windowsTable.setEditTriggers(QTableWidget.NoEditTriggers)
        self.windowsTable.setWordWrap(False)
        self.windowsTable.setTextElideMode(Qt.ElideRight)
        self.windowsTable.setMinimumWidth(0)
        self.windowsTable.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.windowsTable.horizontalHeader().setMinimumSectionSize(44)
        self.windowsTable.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.windowsTable.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.windowsTable.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.windowsTable.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self.windowsTable.setMinimumHeight(104)
        self.windowsTable.setMaximumHeight(180)
        wc_l.addWidget(self.windowsTable)
        rl.addWidget(self.windowsCard)

        self.envCard = CardWidget(right_host)
        ec_l = QVBoxLayout(self.envCard)
        ec_l.setContentsMargins(10, 8, 10, 8)
        ec_l.setSpacing(4)
        ec_title = StrongBodyLabel("3. 系统限制与局部模糊依赖", self.envCard)
        ec_title.setWordWrap(True)
        ec_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        ec_l.addWidget(ec_title)
        self.restrictionsLabel = CaptionLabel("", self.envCard)
        self.restrictionsLabel.setWordWrap(True)
        self.restrictionsLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.localBlurLabel = CaptionLabel("", self.envCard)
        self.localBlurLabel.setWordWrap(True)
        self.localBlurLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        ec_l.addWidget(self.restrictionsLabel)
        ec_l.addWidget(self.localBlurLabel)
        rl.addWidget(self.envCard)

        self.surfaceCard = CardWidget(right_host)
        sc_l = QVBoxLayout(self.surfaceCard)
        sc_l.setContentsMargins(10, 8, 10, 8)
        sc_l.setSpacing(4)
        sc_title = StrongBodyLabel("4. 所选控件表面来源与遮挡诊断", self.surfaceCard)
        sc_title.setWordWrap(True)
        sc_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sc_l.addWidget(sc_title)
        self.surfaceDetailLabel = CaptionLabel("", self.surfaceCard)
        self.surfaceDetailLabel.setWordWrap(True)
        self.surfaceDetailLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.surfaceDetailLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sc_l.addWidget(self.surfaceDetailLabel)
        rl.addWidget(self.surfaceCard)

        rl.addStretch(1)
        self.rightScroll.setWidget(right_host)

        self.splitter.addWidget(self.leftScroll)
        self.splitter.addWidget(self.showcase)
        self.splitter.addWidget(self.rightScroll)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([225, 420, 275])
        root.addWidget(self.splitter, 1)
        root.addWidget(self.compactScroll, 1)

        designTokens.subscribe(self, self._render_diagnostics)
        qconfig.themeChanged.connect(self._sync_left_controls)
        qconfig.themeColorChanged.connect(self._sync_left_controls)

        self._bind_host_controller()
        self._sync_left_controls()
        self._render_diagnostics()
        self._apply_responsive_layout(force=True)

    # ------------------------------------------------------------------
    # Tooltip & responsive helpers
    # ------------------------------------------------------------------
    def _install_fluent_tooltip(self, widget: QWidget, position: ToolTipPosition = ToolTipPosition.BOTTOM) -> None:
        flt = ToolTipFilter(widget, showDelay=200, position=position)
        widget.installEventFilter(flt)
        self._tooltip_filters.append(flt)

    def _bind_scroll_gutter(self, scroll: ScrollArea) -> None:
        if not hasattr(scroll, "scrollDelagate"):
            return
        sd = scroll.scrollDelagate
        sd.vScrollBar.rangeChanged.connect(lambda *_a, s=scroll: self._sync_scroll_gutter(s))
        sd.hScrollBar.rangeChanged.connect(lambda *_a, s=scroll: self._sync_scroll_gutter(s))

    def _sync_scroll_gutter(self, scroll: ScrollArea) -> None:
        if self._cleaned or self._gutter_syncing:
            return
        if not hasattr(scroll, "scrollDelagate"):
            return
        if self._compact_mode and scroll in (self.leftScroll, self.rightScroll):
            scroll.setViewportMargins(0, 0, 0, 0)
            return
        sd = scroll.scrollDelagate
        right = self._SCROLLBAR_GUTTER if sd.vScrollBar.maximum() > 0 else 0
        bottom = self._SCROLLBAR_GUTTER if sd.hScrollBar.maximum() > 0 else 0
        cur = scroll.viewportMargins()
        if cur.right() == right and cur.bottom() == bottom:
            return
        self._gutter_syncing = True
        try:
            scroll.setViewportMargins(0, 0, right, bottom)
        finally:
            self._gutter_syncing = False

    def _sync_compact_heights(self) -> None:
        if not self._compact_mode or self._cleaned:
            return
        avail_w = max(220, self.width() - 32)
        for scroll, host in ((self.leftScroll, self._left_host), (self.rightScroll, self._right_host)):
            lay = host.layout()
            if lay is not None:
                lay.activate()
                h = lay.totalHeightForWidth(avail_w) if lay.hasHeightForWidth() else host.sizeHint().height()
            else:
                h = host.sizeHint().height()
            h = max(h, host.minimumSizeHint().height(), 120)
            scroll.setMinimumHeight(h + 4)
            scroll.setMaximumHeight(h + 4)
        self.showcase._sync_embedded_height()

    def _sync_windows_table_columns(self) -> None:
        hdr = self.windowsTable.horizontalHeader()
        if self._compact_mode or self.windowsTable.width() >= 420:
            hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
            hdr.setSectionResizeMode(3, QHeaderView.Stretch)
        else:
            hdr.setSectionResizeMode(0, QHeaderView.Interactive)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
            hdr.setSectionResizeMode(3, QHeaderView.Interactive)
            self.windowsTable.setColumnWidth(0, 96)
            self.windowsTable.setColumnWidth(3, 148)

    def _apply_responsive_layout(self, *, force: bool = False) -> None:
        if self._cleaned:
            return
        w = self.width()
        use_compact = w < self._COMPACT_BREAKPOINT

        if force or self._compact_mode != use_compact:
            self._compact_mode = use_compact
            if use_compact:
                self.splitter.hide()
                self.compactScroll.show()
                for wgt in (self.leftScroll, self.showcase, self.rightScroll):
                    wgt.setMinimumWidth(0)
                    wgt.setMaximumWidth(16777215)
                    self._compact_layout.addWidget(wgt)
                for sc in (self.leftScroll, self.rightScroll):
                    sc.setViewportMargins(0, 0, 0, 0)
                    sc.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                self.showcase.setCompactEmbedded(True)
                self._reqBtnsLayout.setDirection(QBoxLayout.LeftToRight)
                self._sync_compact_heights()
                self._sync_scroll_gutter(self.compactScroll)
            else:
                self.compactScroll.hide()
                self.splitter.show()
                for sc in (self.leftScroll, self.rightScroll):
                    sc.setMinimumHeight(0)
                    sc.setMaximumHeight(16777215)
                    sc.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
                    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
                self.showcase.setCompactEmbedded(False)
                self.leftScroll.setMinimumWidth(205)
                self.leftScroll.setMaximumWidth(290)
                self.showcase.setMinimumWidth(340)
                self.rightScroll.setMinimumWidth(245)
                self.rightScroll.setMaximumWidth(380)
                self.splitter.insertWidget(0, self.leftScroll)
                self.splitter.insertWidget(1, self.showcase)
                self.splitter.insertWidget(2, self.rightScroll)
                self.splitter.setStretchFactor(0, 0)
                self.splitter.setStretchFactor(1, 1)
                self.splitter.setStretchFactor(2, 0)
                self._sync_scroll_gutter(self.leftScroll)
                self._sync_scroll_gutter(self.rightScroll)
                self._initial_splitter_applied = False

        if use_compact:
            self._sync_windows_table_columns()
            self._sync_compact_heights()
            self._sync_scroll_gutter(self.compactScroll)
        else:
            if not self._initial_splitter_applied and w >= self._COMPACT_BREAKPOINT:
                inner_w = max(self._COMPACT_BREAKPOINT - 24, w - 24)
                left_w = min(235, max(205, int(inner_w * 0.23)))
                right_w = min(340, max(275, int(inner_w * 0.31)))
                mid_w = max(340, inner_w - left_w - right_w)
                self.splitter.setSizes([left_w, mid_w, right_w])
                self._initial_splitter_applied = True
            self._sync_windows_table_columns()
            self._reqBtnsLayout.setDirection(
                QBoxLayout.LeftToRight if self.leftScroll.width() >= 236 else QBoxLayout.TopToBottom
            )
            self._sync_scroll_gutter(self.leftScroll)
            self._sync_scroll_gutter(self.rightScroll)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_responsive_layout()

    # ------------------------------------------------------------------
    # Host controller binding
    # ------------------------------------------------------------------
    def _disconnect_host_controller(self) -> None:
        if self._host_controller is not None:
            sig = getattr(self._host_controller, "resultChanged", None)
            if sig is not None:
                try:
                    sig.disconnect(self._on_host_controller_result)
                except (RuntimeError, TypeError):
                    pass
        self._host_controller = None
        self._host_controller_window = None

    def _bind_host_controller(self) -> Any:
        if self._cleaned:
            return None
        top = self.window()
        if top is None:
            return None
        if self._host_controller is not None and self._host_controller_window is top:
            return self._host_controller
        self._disconnect_host_controller()
        ctrl = get_controller_for(top, factory=self._controller_factory)
        if ctrl is not None:
            self._host_controller = ctrl
            self._host_controller_window = top
            sig = getattr(ctrl, "resultChanged", None)
            if sig is not None:
                sig.connect(self._on_host_controller_result)
        return ctrl

    def _on_host_controller_result(self, _result: Any) -> None:
        if not self._cleaned:
            self._render_diagnostics()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._bind_host_controller()
        self._render_diagnostics()

    # ------------------------------------------------------------------
    # Public actions
    # ------------------------------------------------------------------
    def selectedRequest(self) -> Optional[str]:
        return normalize_material_value(self.requestCombo.currentData())

    def setSelectedRequest(self, mode_or_none: Optional[str]) -> None:
        norm = normalize_material_value(mode_or_none)
        for idx in range(self.requestCombo.count()):
            if self.requestCombo.itemData(idx) == norm:
                self.requestCombo.setCurrentIndex(idx)
                return

    def _on_request_combo_changed(self, _idx: int) -> None:
        self._host_requested = self.selectedRequest()

    def applyRequestToHostWindow(self) -> MaterialDiagnosticSnapshot:
        """Apply selected request ONLY to the current top-level host window (isolated)."""
        self._host_requested = self.selectedRequest()
        ctrl = self._bind_host_controller()
        if ctrl is not None and hasattr(ctrl, "set_request"):
            ctrl.set_request(to_material_mode_or_str(self._host_requested))
        return self._render_diagnostics()

    def clearHostWindowRequest(self) -> MaterialDiagnosticSnapshot:
        """Clear explicit host override so current window inherits active global preference."""
        self.setSelectedRequest(None)
        self._host_requested = None
        ctrl = self._bind_host_controller()
        if ctrl is not None and hasattr(ctrl, "set_request"):
            ctrl.set_request(None)
        return self._render_diagnostics()

    def applyRequestGlobally(self) -> MaterialDiagnosticSnapshot:
        """Explicitly commit selected request to global designTokens and refresh tracked windows."""
        req = self.selectedRequest()
        target_mode = to_material_mode_or_str(req)
        if isinstance(target_mode, type(designTokens.materialMode())):
            designTokens.setMaterialMode(target_mode)
        elif req is not None:
            designTokens.setMaterialMode(to_baseline_material_mode(req))

        ctrl = self._bind_host_controller()
        if ctrl is not None and hasattr(ctrl, "set_request"):
            ctrl.set_request(None)
        for win in list(self._alive_spawned_windows()):
            if hasattr(win, "refreshMaterial"):
                win.refreshMaterial()
        return self._render_diagnostics()

    def setDiagnosticMode(self, enabled: bool) -> None:
        flag = bool(enabled)
        if self.diagnosticSwitch.isChecked() != flag:
            self.diagnosticSwitch.blockSignals(True)
            self.diagnosticSwitch.setChecked(flag)
            self.diagnosticSwitch.blockSignals(False)
        self.showcase.setDiagnosticMode(flag)

    def _track_spawned_window(self, win: QWidget) -> None:
        win.statusUpdated.connect(self._render_diagnostics)
        page_ref = weakref.ref(self)
        win_ref = weakref.ref(win)

        def _on_destroyed():
            page = page_ref()
            window = win_ref()
            if page is not None and not page._cleaned and window is not None:
                page._on_spawned_closed(window)

        win.destroyed[()].connect(_on_destroyed)
        self._spawned_windows.append(win)

    def openStandaloneFluentWindow(self) -> StandaloneFluentMaterialWindow:
        win = StandaloneFluentMaterialWindow(
            initialRequest=self.selectedRequest(),
            controller_factory=self._controller_factory,
            surface_resolver=self._surface_resolver,
            effects_checker=self._effects_checker,
        )
        self._track_spawned_window(win)
        win.show()
        self._render_diagnostics()
        return win

    def openStandalonePlainWindow(self) -> StandalonePlainMaterialWindow:
        win = StandalonePlainMaterialWindow(
            initialRequest=self.selectedRequest(),
            controller_factory=self._controller_factory,
            surface_resolver=self._surface_resolver,
            effects_checker=self._effects_checker,
        )
        self._track_spawned_window(win)
        win.show()
        self._render_diagnostics()
        return win

    def spawnedWindows(self) -> List[QWidget]:
        return self._alive_spawned_windows()

    def _alive_spawned_windows(self) -> List[QWidget]:
        alive: List[QWidget] = []
        for w in self._spawned_windows:
            try:
                _ = w.windowTitle()
                alive.append(w)
            except RuntimeError:
                continue
        self._spawned_windows = alive
        return alive

    def _on_spawned_closed(self, win: QWidget) -> None:
        self._spawned_windows = [w for w in self._spawned_windows if w is not win]
        if not self._cleaned:
            self._render_diagnostics()

    def _sync_left_controls(self, *_args) -> None:
        if self._cleaned:
            return
        cur_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
        for i in range(self.themeCombo.count()):
            if self.themeCombo.itemData(i) == cur_theme:
                self.themeCombo.blockSignals(True)
                self.themeCombo.setCurrentIndex(i)
                self.themeCombo.blockSignals(False)
                break
        cur_accent = qconfig.themeColor.value.name().upper()
        for i in range(self.accentCombo.count()):
            if str(self.accentCombo.itemData(i)).upper() == cur_accent:
                self.accentCombo.blockSignals(True)
                self.accentCombo.setCurrentIndex(i)
                self.accentCombo.blockSignals(False)
                break

    def _on_theme_changed(self, idx: int) -> None:
        theme = self.themeCombo.itemData(idx)
        if isinstance(theme, Theme):
            setTheme(theme)

    def _on_accent_changed(self, idx: int) -> None:
        hex_val = self.accentCombo.itemData(idx)
        if isinstance(hex_val, str):
            setThemeColor(hex_val)

    # ------------------------------------------------------------------
    # Live diagnostic rendering (honest values, never hardcoded success)
    # ------------------------------------------------------------------
    def hostSnapshot(self) -> MaterialDiagnosticSnapshot:
        ctrl = self._bind_host_controller()
        return extract_material_snapshot(
            self.window() or self,
            controller=ctrl,
            requested_override=self._host_requested,
            effects_checker=self._effects_checker,
        )

    def refreshDiagnostics(self, *_args) -> MaterialDiagnosticSnapshot:
        """Explicit user-triggered refresh: re-resolves controller once then updates UI."""
        if self._cleaned:
            return self.hostSnapshot()
        ctrl = self._bind_host_controller()
        if ctrl is not None and hasattr(ctrl, "refresh"):
            ctrl.refresh()
        return self._render_diagnostics()

    def syncTheme(self, *_args) -> None:
        if not self._cleaned:
            self._sync_left_controls()
            self._render_diagnostics()

    def _apply_surface_style(self, *_args) -> None:
        if self._cleaned:
            return
        scope = self.window() or self
        eff_theme = Theme.DARK if isDarkThemeMode() else Theme.LIGHT
        hc = is_high_contrast(scope)
        bw = 2 if hc else 1

        from fluentkit.common.material_surface import SurfaceRole, SurfaceState, surface_spec

        card_spec = surface_spec(scope, SurfaceRole.CARD, SurfaceState.NORMAL, theme=eff_theme)
        data_spec = surface_spec(scope, SurfaceRole.DATA, SurfaceState.NORMAL, theme=eff_theme)
        content_c, _ = get_surface_color(
            scope, "content", "normal", theme=eff_theme,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        card_c, _ = get_surface_color(
            scope, "card", "normal", theme=eff_theme,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        nav_c, _ = get_surface_color(
            scope, "nav", "normal", theme=eff_theme,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        data_c, _ = get_surface_color(
            scope, "data", "normal", theme=eff_theme,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        allowed, _src = get_effects_allowed(scope, checker=self._effects_checker)
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, eff_theme, scope))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, eff_theme, scope))
        alt = colorToQss(semanticColor(SemanticColor.BG_ALT, eff_theme, scope))
        sel = colorToQss(semanticColor(SemanticColor.BG_SELECTED, eff_theme, scope))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, eff_theme, scope))
        border = colorToQss(card_spec.border if hc else semanticColor(SemanticColor.BORDER_SUBTLE, eff_theme, scope))
        data_border = colorToQss(data_spec.border if hc else semanticColor(SemanticColor.BORDER_SUBTLE, eff_theme, scope))
        page_bg = "transparent" if (allowed and not hc) else colorToQss(content_c)

        self.setStyleSheet(
            f"#WindowMaterialPage {{ background-color: {page_bg}; color: {fg}; }}\n"
            f"#WindowMaterialLeftPane, #WindowMaterialRightPane {{ background-color: {colorToQss(card_c)}; color: {fg}; border: {bw}px solid {border}; border-radius: 8px; }}\n"
            f"#WindowMaterialPage QLabel {{ color: {fg}; background: transparent; }}\n"
            f"#WindowMaterialPage QSplitter::handle {{ background: transparent; }}\n"
            f"#WindowMaterialPage QSplitter::handle:hover {{ background: {border}; }}\n"
            f"#WindowMaterialWindowsTable {{ background-color: {colorToQss(data_c)}; alternate-background-color: {alt}; color: {fg}; border: {bw}px solid {data_border}; border-radius: 6px; gridline-color: {data_border}; selection-background-color: {sel}; selection-color: {fg}; }}\n"
            f"#WindowMaterialWindowsTable::item {{ color: {fg}; padding: 2px 6px; }}\n"
            f"#WindowMaterialWindowsTable::item:hover {{ background-color: {hover}; }}\n"
            f"#WindowMaterialWindowsTable::item:selected {{ background-color: {sel}; color: {fg}; }}\n"
            f"#WindowMaterialWindowsTable QHeaderView::section {{ background-color: {colorToQss(nav_c)}; color: {fg}; border: none; border-bottom: 1px solid {border}; border-right: 1px solid {border}; padding: 4px 6px; }}\n"
            f"#WindowMaterialWindowsTable QTableCornerButton::section {{ background-color: {colorToQss(nav_c)}; border: none; border-bottom: 1px solid {border}; }}\n"
            + build_scrollbar_qss(scope, theme=eff_theme, scope="#WindowMaterialWindowsTable")
        )
        # Keep caption/secondary labels readable across Light/Dark/HC
        for lbl in (
            self.backendSummaryLabel,
            self.restrictionsLabel,
            self.localBlurLabel,
            self.surfaceDetailLabel,
        ):
            lbl.setStyleSheet(f"color: {fg if hc else sec}; background: transparent;")

    def _render_diagnostics(self, *_args) -> MaterialDiagnosticSnapshot:
        if self._cleaned:
            return self.hostSnapshot()
        self._apply_surface_style()
        snap = self.hostSnapshot()

        top = self.window() or self
        host_kind = "FluentWindow" if isinstance(top, FluentWindow) else type(top).__name__
        self.windowTypeLabel.setText(
            f"{host_kind}（顶层类：{type(top).__name__}，句柄已创建：{'是' if top.testAttribute(Qt.WA_WState_Created) else '否'}）"
        )

        acc_txt = "是" if snap.apiAccepted is True else ("否" if snap.apiAccepted is False else "未返回")
        ctrl_txt = "已接入统一控制器" if snap.controllerConnected else "控制器未附加（只读降级视图）"
        req_zh = material_mode_label(snap.requested)[0]
        eff_zh = material_mode_label(snap.effective)[0]
        self.backendSummaryLabel.setText(
            "\n".join(
                [
                    f"控制器：{ctrl_txt}",
                    f"请求模式：{req_zh} ({snap.requested})",
                    f"实际生效：{eff_zh} ({snap.effective})",
                    f"窗口属性 fluentMaterial：{snap.fluentMaterialProperty or '(未设置)'}",
                    f"实际后端：{snap.backend}",
                    f"状态：{snap.statusLabel} ({snap.status})",
                    f"接口接受 (apiAccepted)：{acc_txt}",
                    f"属性回读 (readback)：{format_readback(snap.readback)}",
                    f"说明/降级原因：{snap.fallbackReason or '无'}",
                ]
            )
        )

        # Multi-window status table (current host + all spawned FluentWindow / QWidget comparisons)
        snapshots: List[MaterialDiagnosticSnapshot] = [snap]
        for w in self._alive_spawned_windows():
            if hasattr(w, "materialSnapshot"):
                snapshots.append(w.materialSnapshot())
        self.windowsTable.setRowCount(len(snapshots))
        for r, s in enumerate(snapshots):
            vals = (s.windowClass, s.effective, s.statusLabel, s.fallbackReason or s.backend)
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setToolTip(val)
                self.windowsTable.setItem(r, c, item)
            self.windowsTable.setRowHeight(r, 28)
        self._sync_windows_table_columns()

        # System restrictions & local blur dependencies
        restrictions = probe_system_restrictions(
            top, snapshot=snap, effects_checker=self._effects_checker
        )
        self.restrictionsLabel.setText("系统限制：\n• " + "\n• ".join(restrictions))

        blur_info = probe_local_blur_dependencies()
        pkg_str = " / ".join(
            f"{k}:{'✓' if ok else '✗'}" for k, ok in blur_info["packages"].items()
        )
        self.localBlurLabel.setText(f"局部模糊依赖（{pkg_str}）：\n{blur_info['note']}")

        self.showcase.refreshSurfaces()
        if self._compact_mode:
            self._sync_compact_heights()
        return snap

    def _update_widget_diagnosis_panel(self, diag: WidgetSurfaceDiagnosis) -> None:
        if self._cleaned:
            return
        opaque_txt = (
            f"{diag.firstOpaqueAncestor.label}（{diag.firstOpaqueAncestor.fillReason}）"
            if diag.firstOpaqueAncestor is not None
            else "未发现不透明祖先"
        )
        vp_txt = (
            "、".join(
                f"{n.label}({n.fillReason or '透明'})" for n in diag.viewports
            )
            if diag.viewports
            else "链路中无 ScrollArea Viewport"
        )
        dup_txt = (
            f"检测到 {len(diag.duplicateFills)} 层叠加填充："
            + " → ".join(f"{n.label}({n.fillReason})" for n in diag.duplicateFills)
            if diag.duplicateFills
            else "未检测到重复填充"
        )
        custom_txt = (
            "、".join(f"{n.label}（自绘控件，需人工核对）" for n in diag.customPaintWidgets)
            if diag.customPaintWidgets
            else "无自绘控件"
        )
        c = diag.surfaceColor
        col_txt = c.name().upper() if c.alpha() == 255 else f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"
        self.surfaceDetailLabel.setText(
            "\n".join(
                [
                    f"目标控件：{diag.targetLabel}",
                    f"表面角色：{diag.surfaceRole}",
                    f"表面颜色：{col_txt}",
                    f"表面来源：{diag.surfaceSource}",
                    f"effects_allowed：{diag.effectsAllowed}（{diag.effectsSource}）",
                    f"首个不透明祖先：{opaque_txt}",
                    f"Viewport：{vp_txt}",
                    f"重复填充：{dup_txt}",
                    f"自绘检查：{custom_txt}",
                ]
            )
        )
        if self._compact_mode:
            self._sync_compact_heights()

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self._disconnect_host_controller()
        try:
            designTokens.unsubscribe(self)
        except Exception:
            pass
        try:
            qconfig.themeChanged.disconnect(self._sync_left_controls)
        except (RuntimeError, TypeError):
            pass
        try:
            qconfig.themeColorChanged.disconnect(self._sync_left_controls)
        except (RuntimeError, TypeError):
            pass
        for w in list(self._alive_spawned_windows()):
            try:
                if hasattr(w, "cleanup"):
                    w.cleanup()
                w.close()
                w.deleteLater()
            except RuntimeError:
                pass
        self._spawned_windows.clear()
        self.showcase.cleanup()

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)
