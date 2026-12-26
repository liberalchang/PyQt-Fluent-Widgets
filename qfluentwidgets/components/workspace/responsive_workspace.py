# coding:utf-8
"""M14.1 ResponsiveWorkspace coordinating navigation, document tabs, and inspector panes.

Reuses M5 Breakpoint / ResponsiveBreakpoints / AdaptivePanel so that:
  - EXPANDED (>= 1008): navigation, document, and inspector are shown side-by-side
    according to the user's wide-screen preset.
  - MEDIUM (641-1007): inspector automatically collapses to a toggleable rail
    (M5 AdaptivePanel with mediumMode=COLLAPSE) while preserving the wide-screen preset.
  - COMPACT (0-640): single-pane view with M5 AdaptivePanel SINGLE_PAGE detail view
    and optional navigation page; returning to the document list restores the
    pre-detail selection, scroll positions, and keyboard focus.
  - Breakpoint transitions reuse the exact same widget instances without discarding
    document state (filter text, draft, selection, scroll, focus).
"""
from copy import deepcopy
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import weakref

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import designMetric, designTokens
from ..layout._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    findFirstFocusable,
    isQtValid,
    normalizeBreakpoints,
    safeDisconnect,
)
from ..layout.adaptive_layout import (
    AdaptivePanel,
    AdaptivePanelCompactMode,
    AdaptivePanelMediumMode,
    AdaptivePanelMode,
)
from ._utils import themeTokensDict
from .document_tab_view import DocumentTabView


class CompactPane(Enum):
    """Active single-page pane while ResponsiveWorkspace is in COMPACT breakpoint."""

    DOCUMENT = "document"
    NAVIGATION = "navigation"
    INSPECTOR = "inspector"


class _WorkspaceInspectorPanel(AdaptivePanel):
    """AdaptivePanel subclass whose breakpoint follows the owning ResponsiveWorkspace."""

    def __init__(self, workspace: "ResponsiveWorkspace", **kwargs):
        self._workspace_ref = weakref.ref(workspace)
        super().__init__(**kwargs)

    def _computeBreakpoint(self) -> Breakpoint:
        ws = self._workspace_ref() if hasattr(self, "_workspace_ref") else None
        if ws is not None and isQtValid(ws):
            return ws._computeBreakpoint()
        return super()._computeBreakpoint()


class ResponsiveWorkspace(QFrame):
    """Three-region responsive M14.1 workspace built on M5 AdaptivePanel.

    Regions:
      - navigationWidget (left): directory tree / filters
      - documentWidget (center): DocumentTabView or data grid/list
      - inspectorWidget (right): PropertyInspector / detail form

    Wide-screen preset state is strictly isolated from temporary MEDIUM/COMPACT
    collapsing so narrowing the window never overwrites the expanded preset.
    """

    breakpointChanged = Signal(object)  # Breakpoint
    compactPaneChanged = Signal(object)  # CompactPane
    inspectorModeChanged = Signal(object)  # AdaptivePanelMode
    expandedPresetChanged = Signal(dict)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        navigationWidget: Optional[QWidget] = None,
        documentWidget: Optional[QWidget] = None,
        inspectorWidget: Optional[QWidget] = None,
        documentTabs: Optional[DocumentTabView] = None,
        navigationTitle: str = "目录与筛选",
        inspectorTitle: str = "属性与详情",
        breakpoints: Optional[BreakpointInput] = None,
        expandedNavigationWidth: int = 240,
        mediumNavigationWidth: int = 200,
        expandedInspectorWidth: int = 300,
        mediumInspectorWidth: int = 240,
        mediumCollapseNavigation: bool = False,
        compactInspectorMode: AdaptivePanelCompactMode = AdaptivePanelCompactMode.SINGLE_PAGE,
    ):
        super().__init__(parent)
        self.setObjectName("responsiveWorkspace")

        self._breakpoints: ResponsiveBreakpoints = normalizeBreakpoints(breakpoints)
        self._expandedNavWidth = max(140, int(expandedNavigationWidth))
        self._mediumNavWidth = max(120, int(mediumNavigationWidth))
        self._expandedInspectorWidth = max(160, int(expandedInspectorWidth))
        self._mediumInspectorWidth = max(140, int(mediumInspectorWidth))
        self._mediumCollapseNavigation = bool(mediumCollapseNavigation)
        self._navigationTitle = str(navigationTitle)
        self._inspectorTitle = str(inspectorTitle)

        # Wide-screen preset: only updated explicitly in EXPANDED mode or via restoreExpandedPreset()
        self._expandedPreset: Dict[str, Any] = {
            "navigationVisible": True,
            "inspectorVisible": True,
            "expandedNavigationWidth": self._expandedNavWidth,
            "mediumNavigationWidth": self._mediumNavWidth,
            "expandedInspectorWidth": self._expandedInspectorWidth,
            "mediumInspectorWidth": self._mediumInspectorWidth,
        }

        self._currentBreakpoint: Optional[Breakpoint] = None
        self._compactPane: CompactPane = CompactPane.DOCUMENT
        self._inSync = False
        self._disposed = False

        self._navigationWidget: Optional[QWidget] = None
        self._documentWidget: Optional[QWidget] = None
        self._inspectorWidget: Optional[QWidget] = None
        self._documentTabs: Optional[DocumentTabView] = (
            documentTabs
            if documentTabs is not None
            else (documentWidget if isinstance(documentWidget, DocumentTabView) else None)
        )

        # Optional application hooks for capturing/restoring selection & view state
        self._contextCaptureHandler: Optional[Callable[[], Dict[str, Any]]] = None
        self._contextRestoreHandler: Optional[Callable[[Dict[str, Any]], None]] = None
        self._savedPreDetailState: Optional[Dict[str, Any]] = None
        self._savedPreDetailFocusRef: Optional[weakref.ref] = None
        self._savedPreNavFocusRef: Optional[weakref.ref] = None

        self._buildUi(compactInspectorMode=compactInspectorMode)

        if navigationWidget is not None:
            self.setNavigationWidget(navigationWidget)
        if documentWidget is not None:
            self.setDocumentWidget(documentWidget)
        if inspectorWidget is not None:
            self.setInspectorWidget(inspectorWidget)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self._syncLayout(force=True)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _buildUi(self, *, compactInspectorMode: AdaptivePanelCompactMode):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._rootStack = QStackedWidget(self)
        root.addWidget(self._rootStack, 1)

        # Stack page 0: main workspace (optional nav side + AdaptivePanel for doc/inspector)
        self._mainPage = QWidget(self._rootStack)
        self._mainLayout = QHBoxLayout(self._mainPage)
        self._mainLayout.setContentsMargins(0, 0, 0, 0)
        self._mainLayout.setSpacing(0)

        self._navSideHost = QFrame(self._mainPage)
        self._navSideHost.setObjectName("responsiveWorkspaceNavHost")
        nav_side_layout = QVBoxLayout(self._navSideHost)
        nav_side_layout.setContentsMargins(0, 0, 0, 0)
        nav_side_layout.setSpacing(0)

        self._navSideHeader = QFrame(self._navSideHost)
        self._navSideHeader.setObjectName("responsiveWorkspaceNavHeader")
        nav_hdr_layout = QHBoxLayout(self._navSideHeader)
        nav_hdr_layout.setContentsMargins(10, 4, 8, 4)
        nav_hdr_layout.setSpacing(6)
        self._navSideTitle = QLabel(self._navigationTitle, self._navSideHeader)
        self._navSideTitle.setObjectName("responsiveWorkspaceNavTitle")
        self._navCollapseBtn = QPushButton("收起", self._navSideHeader)
        self._navCollapseBtn.setObjectName("responsiveWorkspaceNavToggleBtn")
        self._navCollapseBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._navCollapseBtn.setAccessibleName("收起目录与筛选面板")
        self._navCollapseBtn.setToolTip("收起左侧目录栏")
        self._navCollapseBtn.clicked.connect(self._onNavCollapseClicked)
        nav_hdr_layout.addWidget(self._navSideTitle, 1)
        nav_hdr_layout.addWidget(self._navCollapseBtn)

        self._navSideBody = QWidget(self._navSideHost)
        self._navSideBodyLayout = QVBoxLayout(self._navSideBody)
        self._navSideBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._navSideBodyLayout.setSpacing(0)

        nav_side_layout.addWidget(self._navSideHeader, 0)
        nav_side_layout.addWidget(self._navSideBody, 1)

        # M5 AdaptivePanel hosts document (content) + inspector (panel)
        self._inspectorPanel = _WorkspaceInspectorPanel(
            self,
            parent=self._mainPage,
            panelTitle=self._inspectorTitle,
            panelSide="right",
            breakpoints=self._breakpoints,
            compactMode=compactInspectorMode,
            mediumMode=AdaptivePanelMediumMode.COLLAPSE,
            expandedPanelWidth=self._expandedInspectorWidth,
            mediumPanelWidth=self._mediumInspectorWidth,
            drawerWidth=self._expandedInspectorWidth,
        )
        self._inspectorPanel.panelModeChanged.connect(self._onInspectorModeChanged)
        self._inspectorPanel.panelOpenChanged.connect(self._onInspectorOpenChanged)
        self._inspectorPanel.panelCollapsedChanged.connect(self._onInspectorCollapsedChanged)

        # Wrap document host with compact toolbar so users can switch to nav/details easily
        self._docContainer = QWidget(self._inspectorPanel)
        doc_container_layout = QVBoxLayout(self._docContainer)
        doc_container_layout.setContentsMargins(0, 0, 0, 0)
        doc_container_layout.setSpacing(0)

        self._compactBar = QFrame(self._docContainer)
        self._compactBar.setObjectName("responsiveWorkspaceCompactBar")
        cbar_layout = QHBoxLayout(self._compactBar)
        cbar_layout.setContentsMargins(8, 4, 8, 4)
        cbar_layout.setSpacing(6)

        self._openNavBtn = QPushButton("目录", self._compactBar)
        self._openNavBtn.setObjectName("responsiveWorkspaceOpenNavBtn")
        self._openNavBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._openNavBtn.setAccessibleName("打开目录与筛选")
        self._openNavBtn.setToolTip("打开目录与筛选面板")
        self._openNavBtn.clicked.connect(self.openNavigation)

        self._compactTitleLabel = QLabel("", self._compactBar)
        self._compactTitleLabel.setObjectName("responsiveWorkspaceCompactTitle")

        self._openDetailsBtn = QPushButton("属性详情", self._compactBar)
        self._openDetailsBtn.setObjectName("responsiveWorkspaceOpenDetailsBtn")
        self._openDetailsBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._openDetailsBtn.setAccessibleName("查看属性与详情")
        self._openDetailsBtn.setToolTip("打开属性与详情页")
        self._openDetailsBtn.clicked.connect(self.openDetails)

        cbar_layout.addWidget(self._openNavBtn, 0)
        cbar_layout.addWidget(self._compactTitleLabel, 1)
        cbar_layout.addWidget(self._openDetailsBtn, 0)
        self._compactBar.setVisible(False)

        self._docBody = QWidget(self._docContainer)
        self._docBodyLayout = QVBoxLayout(self._docBody)
        self._docBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._docBodyLayout.setSpacing(0)

        doc_container_layout.addWidget(self._compactBar, 0)
        doc_container_layout.addWidget(self._docBody, 1)
        self._inspectorPanel.setContentWidget(self._docContainer)

        # Customize back button handler in AdaptivePanel to also restore selection/scroll/focus
        self._navRestoreBtn = QPushButton("目录", self._mainPage)
        self._navRestoreBtn.setObjectName("responsiveWorkspaceNavExpandBtn")
        self._navRestoreBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._navRestoreBtn.setAccessibleName("展开目录与筛选面板")
        self._navRestoreBtn.setToolTip("展开左侧目录栏")
        self._navRestoreBtn.clicked.connect(lambda: self.setNavigationVisible(True))
        self._navRestoreBtn.setVisible(False)

        self._mainLayout.addWidget(self._navSideHost, 0)
        self._mainLayout.addWidget(self._inspectorPanel, 1)
        self._rootStack.addWidget(self._mainPage)

        # Stack page 1: COMPACT single-page navigation view
        self._navSinglePage = QFrame(self._rootStack)
        self._navSinglePage.setObjectName("responsiveWorkspaceNavSinglePage")
        nav_sp_layout = QVBoxLayout(self._navSinglePage)
        nav_sp_layout.setContentsMargins(0, 0, 0, 0)
        nav_sp_layout.setSpacing(0)

        self._navSingleHeader = QFrame(self._navSinglePage)
        self._navSingleHeader.setObjectName("responsiveWorkspaceNavSingleHeader")
        nav_sh_layout = QHBoxLayout(self._navSingleHeader)
        nav_sh_layout.setContentsMargins(8, 4, 8, 4)
        nav_sh_layout.setSpacing(6)

        self._navBackBtn = QPushButton("返回", self._navSingleHeader)
        self._navBackBtn.setObjectName("responsiveWorkspaceNavBackBtn")
        self._navBackBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._navBackBtn.setAccessibleName("返回文档列表")
        self._navBackBtn.setToolTip("返回文档列表（Esc）")
        self._navBackBtn.clicked.connect(self.closeNavigation)

        self._navSingleTitle = QLabel(self._navigationTitle, self._navSingleHeader)
        self._navSingleTitle.setObjectName("responsiveWorkspaceNavSingleTitle")
        nav_sh_layout.addWidget(self._navBackBtn, 0)
        nav_sh_layout.addWidget(self._navSingleTitle, 1)

        self._navSingleBody = QWidget(self._navSinglePage)
        self._navSingleBodyLayout = QVBoxLayout(self._navSingleBody)
        self._navSingleBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._navSingleBodyLayout.setSpacing(0)

        nav_sp_layout.addWidget(self._navSingleHeader, 0)
        nav_sp_layout.addWidget(self._navSingleBody, 1)
        self._rootStack.addWidget(self._navSinglePage)
        self._rootStack.setCurrentWidget(self._mainPage)

        # Install event filter on single-page back flows for Esc / Alt+Left
        self._inspectorPanel.installEventFilter(self)
        self._navSinglePage.installEventFilter(self)

    # ------------------------------------------------------------------
    # Region setters & getters
    # ------------------------------------------------------------------
    def navigationWidget(self) -> Optional[QWidget]:
        return self._navigationWidget

    def setNavigationWidget(self, widget: Optional[QWidget]):
        if widget is self._navigationWidget:
            return
        if self._navigationWidget is not None and isQtValid(self._navigationWidget):
            self._detachNavigationWidget(self._navigationWidget)
            self._navigationWidget.setParent(None)
        self._navigationWidget = widget
        if widget is not None:
            self._placeNavigationForState()
        self._updateCompactBarButtons()
        self._syncLayout(force=True)

    def documentWidget(self) -> Optional[QWidget]:
        return self._documentWidget

    def setDocumentWidget(self, widget: Optional[QWidget]):
        if widget is self._documentWidget:
            return
        if self._documentWidget is not None and isQtValid(self._documentWidget):
            self._docBodyLayout.removeWidget(self._documentWidget)
            self._documentWidget.setParent(None)
        self._documentWidget = widget
        if widget is not None:
            self._docBodyLayout.addWidget(widget, 1)
            widget.show()
            if self._documentTabs is None and isinstance(widget, DocumentTabView):
                self._documentTabs = widget
        self._syncLayout(force=True)

    def inspectorWidget(self) -> Optional[QWidget]:
        return self._inspectorWidget

    def setInspectorWidget(self, widget: Optional[QWidget]):
        if widget is self._inspectorWidget:
            return
        self._inspectorWidget = widget
        self._inspectorPanel.setPanelWidget(widget)
        self._updateCompactBarButtons()
        self._syncLayout(force=True)

    def inspectorPanel(self) -> AdaptivePanel:
        return self._inspectorPanel

    def documentTabs(self) -> Optional[DocumentTabView]:
        return self._documentTabs

    def setDocumentTabs(self, tabs: Optional[DocumentTabView]):
        self._documentTabs = tabs

    def setContextHandlers(
        self,
        *,
        capture: Optional[Callable[[], Dict[str, Any]]] = None,
        restore: Optional[Callable[[Dict[str, Any]], None]] = None,
    ):
        """Register optional callbacks to preserve selection/scroll/focus across detail views."""
        self._contextCaptureHandler = capture
        self._contextRestoreHandler = restore

    def breakpoints(self) -> ResponsiveBreakpoints:
        return self._breakpoints

    def setBreakpoints(
        self,
        compactMaxOrSpec: Union[BreakpointInput, int],
        mediumMax: Optional[int] = None,
    ):
        bp = (
            ResponsiveBreakpoints(int(compactMaxOrSpec), int(mediumMax))
            if mediumMax is not None
            else normalizeBreakpoints(compactMaxOrSpec)
        )
        if bp == self._breakpoints:
            return
        self._breakpoints = bp
        self._inspectorPanel.setBreakpoints(bp)
        self._syncLayout(force=True)

    def setCompactTitle(self, title: str):
        self._compactTitleLabel.setText(str(title))

    def navigationBackButton(self) -> QPushButton:
        return self._navBackBtn

    def inspectorBackButton(self) -> QPushButton:
        return self._inspectorPanel.backButton()

    def openNavigationButton(self) -> QPushButton:
        return self._openNavBtn

    def openDetailsButton(self) -> QPushButton:
        return self._openDetailsBtn

    # ------------------------------------------------------------------
    # State queries
    # ------------------------------------------------------------------
    def _computeBreakpoint(self) -> Breakpoint:
        m = self.contentsMargins()
        avail = max(0, self.width() - m.left() - m.right())
        return self._breakpoints.classify(avail)

    def breakpoint(self) -> Breakpoint:
        return self._currentBreakpoint or self._computeBreakpoint()

    def isNarrowMode(self) -> bool:
        """Return True when in MEDIUM or COMPACT (temporary collapse active)."""
        return self.breakpoint() != Breakpoint.EXPANDED

    def compactPane(self) -> CompactPane:
        return self._compactPane

    def inspectorMode(self) -> AdaptivePanelMode:
        return self._inspectorPanel.panelMode()

    def isNavigationVisible(self) -> bool:
        if self._navigationWidget is None or not isQtValid(self._navigationWidget):
            return False
        bp = self.breakpoint()
        if bp == Breakpoint.COMPACT:
            return self._compactPane == CompactPane.NAVIGATION
        return self._navSideHost.isVisible() and self._navSideBody.isVisible()

    def isInspectorVisible(self) -> bool:
        if self._inspectorWidget is None or not isQtValid(self._inspectorWidget):
            return False
        bp = self.breakpoint()
        if bp == Breakpoint.COMPACT:
            return (
                self._compactPane == CompactPane.INSPECTOR
                and self._inspectorPanel.isPanelOpen()
            )
        mode = self._inspectorPanel.panelMode()
        return mode in (AdaptivePanelMode.SIDE_BY_SIDE, AdaptivePanelMode.CONTRACTED)

    def expandedPreset(self) -> Dict[str, Any]:
        return deepcopy(self._expandedPreset)

    def exportExpandedPreset(self) -> Dict[str, Any]:
        """Export the wide-screen preset (never overwritten by temporary narrow collapse)."""
        return deepcopy(self._expandedPreset)

    def restoreExpandedPreset(self, preset: Dict[str, Any]) -> bool:
        """Restore a wide-screen preset; applies immediately if currently EXPANDED."""
        if not isinstance(preset, dict):
            return False
        changed = False
        for key in ("navigationVisible", "inspectorVisible"):
            if key in preset:
                val = bool(preset[key])
                if self._expandedPreset.get(key) != val:
                    self._expandedPreset[key] = val
                    changed = True
        for key, min_w in (
            ("expandedNavigationWidth", 140),
            ("mediumNavigationWidth", 120),
            ("expandedInspectorWidth", 160),
            ("mediumInspectorWidth", 140),
        ):
            if key in preset:
                val = max(min_w, int(preset[key]))
                if self._expandedPreset.get(key) != val:
                    self._expandedPreset[key] = val
                    changed = True
        self._expandedNavWidth = self._expandedPreset["expandedNavigationWidth"]
        self._mediumNavWidth = self._expandedPreset["mediumNavigationWidth"]
        self._expandedInspectorWidth = self._expandedPreset["expandedInspectorWidth"]
        self._mediumInspectorWidth = self._expandedPreset["mediumInspectorWidth"]
        self._inspectorPanel.setPanelWidths(
            expanded=self._expandedInspectorWidth,
            medium=self._mediumInspectorWidth,
            drawer=self._expandedInspectorWidth,
        )
        if self.breakpoint() == Breakpoint.EXPANDED:
            self._inspectorPanel.setPanelCollapsed(not self._expandedPreset["inspectorVisible"])
        self._syncLayout(force=True)
        if changed:
            self.expandedPresetChanged.emit(self.exportExpandedPreset())
        return True

    # ------------------------------------------------------------------
    # Interactive panel / detail navigation controls
    # ------------------------------------------------------------------
    def setNavigationVisible(self, visible: bool):
        visible = bool(visible)
        bp = self.breakpoint()
        if bp == Breakpoint.EXPANDED:
            if self._expandedPreset["navigationVisible"] != visible:
                self._expandedPreset["navigationVisible"] = visible
                self.expandedPresetChanged.emit(self.exportExpandedPreset())
            self._syncLayout(force=True)
        elif bp == Breakpoint.COMPACT:
            if visible:
                self.openNavigation()
            else:
                self.closeNavigation()
        else:
            # Temporary MEDIUM toggle does not overwrite wide-screen preset
            self._navSideBody.setVisible(visible)
            self._navSideTitle.setVisible(visible)
            self._navSideHost.setFixedWidth(
                self._mediumNavWidth
                if visible
                else int(designMetric("adaptivePanelCollapsedWidth", widget=self, default=48))
            )
            self._navCollapseBtn.setText("收起" if visible else "展开")
            self._navCollapseBtn.setAccessibleName(
                "收起目录与筛选面板" if visible else "展开目录与筛选面板"
            )

    def setInspectorVisible(self, visible: bool):
        visible = bool(visible)
        bp = self.breakpoint()
        if bp == Breakpoint.EXPANDED:
            if self._expandedPreset["inspectorVisible"] != visible:
                self._expandedPreset["inspectorVisible"] = visible
                self.expandedPresetChanged.emit(self.exportExpandedPreset())
            self._inspectorPanel.setPanelCollapsed(not visible)
            self._syncLayout(force=True)
        elif bp == Breakpoint.COMPACT:
            if visible:
                self.openDetails()
            else:
                self.closeDetails()
        else:
            # Temporary MEDIUM toggle does NOT modify _expandedPreset
            self._inspectorPanel.setPanelOpen(visible)

    def openNavigation(self):
        if self._navigationWidget is None or not isQtValid(self._navigationWidget):
            return
        if self.breakpoint() == Breakpoint.COMPACT:
            if self._compactPane == CompactPane.INSPECTOR:
                self._inspectorPanel.closePanel()
            self._captureFocusFor("_savedPreNavFocusRef")
            self._setCompactPane(CompactPane.NAVIGATION)
            focus_target = findFirstFocusable(self._navigationWidget) or self._navBackBtn
            focus_target.setFocus(Qt.FocusReason.OtherFocusReason)
        else:
            self.setNavigationVisible(True)

    def closeNavigation(self):
        if self.breakpoint() == Breakpoint.COMPACT:
            if self._compactPane != CompactPane.NAVIGATION:
                return
            self._setCompactPane(CompactPane.DOCUMENT)
            self._restoreFocusFrom("_savedPreNavFocusRef")
        else:
            self.setNavigationVisible(False)

    def openDetails(self):
        """Open inspector/detail pane (in COMPACT mode, saves selection/scroll/focus)."""
        if self._inspectorWidget is None or not isQtValid(self._inspectorWidget):
            return
        bp = self.breakpoint()
        if bp == Breakpoint.COMPACT:
            if self._compactPane == CompactPane.NAVIGATION:
                self._setCompactPane(CompactPane.DOCUMENT)
            self._capturePreDetailState()
            self._setCompactPane(CompactPane.INSPECTOR)
            self._inspectorPanel.openPanel()
        else:
            self.setInspectorVisible(True)

    def closeDetails(self):
        """Return from inspector/detail pane (restores pre-detail selection/scroll/focus)."""
        bp = self.breakpoint()
        if bp == Breakpoint.COMPACT:
            self._inspectorPanel.closePanel()
            # _onInspectorOpenChanged(False) handles the transition & restore when emitted;
            # handle the fallback case where _inspectorPanel was already closed.
            if self._compactPane == CompactPane.INSPECTOR:
                self._setCompactPane(CompactPane.DOCUMENT)
                self._restorePreDetailState()
        else:
            self.setInspectorVisible(False)

    def _onNavCollapseClicked(self):
        self.setNavigationVisible(not self._navSideBody.isVisible())

    def _onInspectorModeChanged(self, mode: AdaptivePanelMode):
        self.inspectorModeChanged.emit(mode)

    def _onInspectorOpenChanged(self, opened: bool):
        if self._inSync:
            return
        if self.breakpoint() == Breakpoint.COMPACT:
            if opened:
                if self._savedPreDetailState is None:
                    self._capturePreDetailState()
                self._setCompactPane(CompactPane.INSPECTOR)
            elif self._compactPane == CompactPane.INSPECTOR:
                self._setCompactPane(CompactPane.DOCUMENT)
                self._restorePreDetailState()

    def _onInspectorCollapsedChanged(self, collapsed: bool):
        if self._inSync:
            return
        # Only explicit user collapses in EXPANDED mode update the wide-screen preset
        if self.breakpoint() == Breakpoint.EXPANDED:
            visible = not bool(collapsed)
            if self._expandedPreset["inspectorVisible"] != visible:
                self._expandedPreset["inspectorVisible"] = visible
                self.expandedPresetChanged.emit(self.exportExpandedPreset())

    # ------------------------------------------------------------------
    # Pre-detail context & focus preservation
    # ------------------------------------------------------------------
    def _currentFocusWidget(self) -> Optional[QWidget]:
        fw = QApplication.focusWidget()
        if fw is not None and isQtValid(fw):
            return fw
        win = self.window()
        if isQtValid(win):
            wfw = win.focusWidget()
            if wfw is not None and isQtValid(wfw):
                return wfw
        return None

    def _captureFocusFor(self, attrName: str):
        fw = self._currentFocusWidget()
        if fw is not None and isQtValid(fw):
            setattr(self, attrName, weakref.ref(fw))
        else:
            setattr(self, attrName, None)

    def _restoreFocusFrom(self, attrName: str):
        ref = getattr(self, attrName, None)
        setattr(self, attrName, None)
        if ref is not None:
            w = ref()
            if w is not None and isQtValid(w):
                try:
                    if w.isEnabled() and w.isVisible():
                        w.setFocus(Qt.FocusReason.OtherFocusReason)
                        return
                except RuntimeError:
                    pass
        if self._documentWidget is not None and isQtValid(self._documentWidget):
            fallback = findFirstFocusable(self._documentWidget)
            if fallback is not None and isQtValid(fallback):
                fallback.setFocus(Qt.FocusReason.OtherFocusReason)

    def _snapshotScrollPositions(self) -> List[Tuple[str, int, int]]:
        positions: List[Tuple[str, int, int]] = []
        root = self._documentWidget
        if root is None or not isQtValid(root):
            return positions
        for idx, area in enumerate(root.findChildren(QAbstractScrollArea)):
            if not isQtValid(area):
                continue
            key = area.objectName() or f"__scroll_{idx}"
            vbar = area.verticalScrollBar()
            hbar = area.horizontalScrollBar()
            positions.append((
                key,
                int(vbar.value()) if vbar is not None else 0,
                int(hbar.value()) if hbar is not None else 0,
            ))
        return positions

    def _restoreScrollPositions(self, positions: List[Tuple[str, int, int]]):
        root = self._documentWidget
        if root is None or not isQtValid(root) or not positions:
            return
        areas = [a for a in root.findChildren(QAbstractScrollArea) if isQtValid(a)]
        by_name = {a.objectName(): a for a in areas if a.objectName()}
        for idx, (key, vval, hval) in enumerate(positions):
            area = by_name.get(key)
            if area is None and key.startswith("__scroll_") and idx < len(areas):
                area = areas[idx]
            if area is None:
                continue
            vbar = area.verticalScrollBar()
            hbar = area.horizontalScrollBar()
            if vbar is not None:
                vbar.setValue(min(max(vbar.minimum(), vval), vbar.maximum()))
            if hbar is not None:
                hbar.setValue(min(max(hbar.minimum(), hval), hbar.maximum()))

    def _capturePreDetailState(self):
        self._captureFocusFor("_savedPreDetailFocusRef")
        custom: Dict[str, Any] = {}
        if self._contextCaptureHandler is not None:
            try:
                res = self._contextCaptureHandler()
                if isinstance(res, dict):
                    custom = deepcopy(res)
            except Exception:
                custom = {}
        active_doc = (
            self._documentTabs.activeDocumentId()
            if self._documentTabs is not None and isQtValid(self._documentTabs)
            else None
        )
        self._savedPreDetailState = {
            "activeDocumentId": active_doc,
            "scrolls": self._snapshotScrollPositions(),
            "custom": custom,
        }

    def _restorePreDetailState(self):
        state = self._savedPreDetailState
        self._savedPreDetailState = None
        if state is not None:
            active_doc = state.get("activeDocumentId")
            if (
                active_doc
                and self._documentTabs is not None
                and isQtValid(self._documentTabs)
                and self._documentTabs.hasDocument(active_doc)
            ):
                self._documentTabs.activateDocument(active_doc)
            if self._contextRestoreHandler is not None and state.get("custom"):
                try:
                    self._contextRestoreHandler(deepcopy(state["custom"]))
                except Exception:
                    pass
            self._restoreScrollPositions(state.get("scrolls") or [])
        # Ensure AdaptivePanel does not overwrite our restored focus target
        if isQtValid(self._inspectorPanel):
            self._inspectorPanel._prevFocusRef = None
        self._restoreFocusFrom("_savedPreDetailFocusRef")

    def _setCompactPane(self, pane: CompactPane):
        if pane == self._compactPane:
            return
        self._compactPane = pane
        self._placeNavigationForState()
        if pane == CompactPane.NAVIGATION:
            self._rootStack.setCurrentWidget(self._navSinglePage)
        else:
            self._rootStack.setCurrentWidget(self._mainPage)
        self.compactPaneChanged.emit(pane)

    # ------------------------------------------------------------------
    # Internal layout sync
    # ------------------------------------------------------------------
    def _detachNavigationWidget(self, w: QWidget):
        if not isQtValid(w):
            return
        self._navSideBodyLayout.removeWidget(w)
        self._navSingleBodyLayout.removeWidget(w)

    def _placeNavigationForState(self):
        w = self._navigationWidget
        if w is None or not isQtValid(w):
            self._navSideHost.setVisible(False)
            return
        bp = self.breakpoint()
        if bp == Breakpoint.COMPACT and self._compactPane == CompactPane.NAVIGATION:
            if self._navSingleBodyLayout.indexOf(w) < 0:
                self._detachNavigationWidget(w)
                self._navSingleBodyLayout.addWidget(w, 1)
            w.show()
            self._navSideHost.setVisible(False)
        else:
            if self._navSideBodyLayout.indexOf(w) < 0:
                self._detachNavigationWidget(w)
                self._navSideBodyLayout.addWidget(w, 1)
            w.show()

    def _updateCompactBarButtons(self):
        has_nav = self._navigationWidget is not None and isQtValid(self._navigationWidget)
        has_ins = self._inspectorWidget is not None and isQtValid(self._inspectorWidget)
        self._openNavBtn.setVisible(has_nav)
        self._openDetailsBtn.setVisible(has_ins)

    def _syncLayout(self, force: bool = False):
        if self._disposed or self._inSync:
            return
        self._inSync = True
        try:
            bp = self._computeBreakpoint()
            bp_changed = bp != self._currentBreakpoint
            prev_bp = self._currentBreakpoint
            if bp_changed:
                self._currentBreakpoint = bp

            if not bp_changed and not force:
                return

            has_nav = self._navigationWidget is not None and isQtValid(self._navigationWidget)
            has_ins = self._inspectorWidget is not None and isQtValid(self._inspectorWidget)
            collapsed_w = int(designMetric("adaptivePanelCollapsedWidth", widget=self, default=48))

            self._updateCompactBarButtons()

            if bp == Breakpoint.EXPANDED:
                # Leaving narrow/medium restores the saved wide-screen preset untouched
                self._compactBar.setVisible(False)
                self._rootStack.setCurrentWidget(self._mainPage)
                self._compactPane = CompactPane.DOCUMENT
                self._placeNavigationForState()
                if has_nav:
                    nav_vis = bool(self._expandedPreset["navigationVisible"])
                    self._navSideHost.setVisible(True)
                    self._navSideBody.setVisible(nav_vis)
                    self._navSideTitle.setVisible(nav_vis)
                    self._navSideHost.setFixedWidth(
                        self._expandedNavWidth if nav_vis else collapsed_w
                    )
                    self._navCollapseBtn.setText("收起" if nav_vis else "展开")
                    self._navCollapseBtn.setAccessibleName(
                        "收起目录与筛选面板" if nav_vis else "展开目录与筛选面板"
                    )
                else:
                    self._navSideHost.setVisible(False)
                self._inspectorPanel.setVisible(has_ins or self._documentWidget is not None)
                self._inspectorPanel.setPanelCollapsed(
                    not bool(self._expandedPreset["inspectorVisible"])
                )
                self._inspectorPanel._syncLayout(force=True)
                if prev_bp == Breakpoint.COMPACT:
                    self._savedPreDetailState = None
                    self._savedPreDetailFocusRef = None
                    self._savedPreNavFocusRef = None

            elif bp == Breakpoint.MEDIUM:
                # MEDIUM: auto-collapse inspector rail; keep nav per preference (or collapsed)
                self._compactBar.setVisible(False)
                self._rootStack.setCurrentWidget(self._mainPage)
                self._compactPane = CompactPane.DOCUMENT
                self._placeNavigationForState()
                if has_nav:
                    nav_vis = (
                        False
                        if self._mediumCollapseNavigation
                        else bool(self._expandedPreset["navigationVisible"])
                    )
                    self._navSideHost.setVisible(True)
                    self._navSideBody.setVisible(nav_vis)
                    self._navSideTitle.setVisible(nav_vis)
                    self._navSideHost.setFixedWidth(
                        self._mediumNavWidth if nav_vis else collapsed_w
                    )
                    self._navCollapseBtn.setText("收起" if nav_vis else "展开")
                    self._navCollapseBtn.setAccessibleName(
                        "收起目录与筛选面板" if nav_vis else "展开目录与筛选面板"
                    )
                else:
                    self._navSideHost.setVisible(False)
                # Close temporary expanded state when entering MEDIUM without touching _expandedPreset
                if bp_changed:
                    self._inspectorPanel._panelOpen = False
                self._inspectorPanel._syncLayout(force=True)

            else:
                # COMPACT: single-pane with toggle bar + M5 AdaptivePanel SINGLE_PAGE
                self._compactBar.setVisible(has_nav or has_ins)
                self._navSideHost.setVisible(False)
                if bp_changed:
                    # Entering COMPACT defaults cleanly to DOCUMENT view without altering wide preset
                    self._compactPane = CompactPane.DOCUMENT
                    self._inspectorPanel._panelOpen = False
                self._placeNavigationForState()
                if self._compactPane == CompactPane.NAVIGATION:
                    self._rootStack.setCurrentWidget(self._navSinglePage)
                else:
                    self._rootStack.setCurrentWidget(self._mainPage)
                self._inspectorPanel._syncLayout(force=True)

            if bp_changed:
                self.breakpointChanged.emit(bp)
        finally:
            self._inSync = False

    # ------------------------------------------------------------------
    # Qt lifecycle & cleanup
    # ------------------------------------------------------------------
    def _applyDesignTokens(self):
        if self._disposed or not isQtValid(self):
            return
        t = themeTokensDict(self)
        header_h = int(designMetric("adaptivePanelHeaderHeight", widget=self, default=36))
        radius = int(designMetric("controlRadius", widget=self, default=4))
        self._navSideHeader.setMinimumHeight(header_h)
        self._navSingleHeader.setMinimumHeight(header_h)
        self._compactBar.setMinimumHeight(header_h)
        self.setStyleSheet(
            f"""
            QFrame#responsiveWorkspace {{
                background: {t['bgBase']};
                color: {t['text']};
            }}
            QFrame#responsiveWorkspaceNavHost {{
                background: {t['bgSurface']};
                border-right: 1px solid {t['border']};
            }}
            QFrame#responsiveWorkspaceNavHeader,
            QFrame#responsiveWorkspaceNavSingleHeader,
            QFrame#responsiveWorkspaceCompactBar {{
                background: {t['bgAlt']};
                border-bottom: 1px solid {t['border']};
            }}
            QLabel#responsiveWorkspaceNavTitle,
            QLabel#responsiveWorkspaceNavSingleTitle,
            QLabel#responsiveWorkspaceCompactTitle {{
                color: {t['text']};
                font-weight: 600;
            }}
            QPushButton#responsiveWorkspaceNavToggleBtn,
            QPushButton#responsiveWorkspaceNavBackBtn,
            QPushButton#responsiveWorkspaceOpenNavBtn,
            QPushButton#responsiveWorkspaceOpenDetailsBtn,
            QPushButton#responsiveWorkspaceNavExpandBtn {{
                color: {t['text']};
                background: transparent;
                border: 1px solid {t['border']};
                border-radius: {radius}px;
                padding: 2px 8px;
            }}
            QPushButton#responsiveWorkspaceNavToggleBtn:hover,
            QPushButton#responsiveWorkspaceNavBackBtn:hover,
            QPushButton#responsiveWorkspaceOpenNavBtn:hover,
            QPushButton#responsiveWorkspaceOpenDetailsBtn:hover,
            QPushButton#responsiveWorkspaceNavExpandBtn:hover {{
                background: {t['bgHover']};
            }}
            QPushButton#responsiveWorkspaceNavToggleBtn:focus,
            QPushButton#responsiveWorkspaceNavBackBtn:focus,
            QPushButton#responsiveWorkspaceOpenNavBtn:focus,
            QPushButton#responsiveWorkspaceOpenDetailsBtn:focus,
            QPushButton#responsiveWorkspaceNavExpandBtn:focus {{
                border: 2px solid {t['focusRing']};
            }}
            """
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._syncLayout(force=False)

    def showEvent(self, event):
        super().showEvent(event)
        self._syncLayout(force=True)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if not self._disposed and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            mods = event.modifiers()
            is_back_shortcut = (
                key == Qt.Key.Key_Escape
                or (key == Qt.Key.Key_Left and bool(mods & Qt.KeyboardModifier.AltModifier))
            )
            if is_back_shortcut and self.breakpoint() == Breakpoint.COMPACT:
                if obj is self._navSinglePage and self._compactPane == CompactPane.NAVIGATION:
                    self.closeNavigation()
                    return True
                if obj is self._inspectorPanel and self._compactPane == CompactPane.INSPECTOR:
                    self.closeDetails()
                    return True
        return super().eventFilter(obj, event)

    def dispose(self):
        """Release design token subscriptions, event filters, and weak references."""
        if self._disposed:
            return
        self._disposed = True
        try:
            designTokens.unsubscribe(self)
            designTokens.unsubscribe(self._inspectorPanel)
        except Exception:
            pass
        if isQtValid(self._inspectorPanel):
            safeDisconnect(self._inspectorPanel.panelModeChanged, self._onInspectorModeChanged)
            safeDisconnect(self._inspectorPanel.panelOpenChanged, self._onInspectorOpenChanged)
            safeDisconnect(
                self._inspectorPanel.panelCollapsedChanged, self._onInspectorCollapsedChanged
            )
            self._inspectorPanel.removeEventFilter(self)
        if isQtValid(self._navSinglePage):
            self._navSinglePage.removeEventFilter(self)
        self._contextCaptureHandler = None
        self._contextRestoreHandler = None
        self._savedPreDetailState = None
        self._savedPreDetailFocusRef = None
        self._savedPreNavFocusRef = None

    def closeEvent(self, event):
        self.dispose()
        super().closeEvent(event)
