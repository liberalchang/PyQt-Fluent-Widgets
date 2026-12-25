# coding:utf-8
"""AdaptivePanel and lazy drawer host adapter (M12.3)."""
from typing import Optional, Union
import weakref

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ....common.config import qconfig
from ....common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from .._m5_utils import (
    Breakpoint,
    BreakpointInput,
    ResponsiveBreakpoints,
    findFirstFocusable,
    isQtValid,
    normalizeBreakpoints,
    safeDisconnect,
)
from .geometry import resolvePanelMode
from .types import (
    AdaptivePanelCompactMode,
    AdaptivePanelMediumMode,
    AdaptivePanelMode,
)


class _EmbeddedPanelDrawer(QFrame):
    """Lightweight drawer wrapper reusing M2 Drawer lazily to avoid circular imports."""

    closed = Signal()

    def __init__(self, parent: QWidget, side: str = "right"):
        super().__init__(parent)
        self._side = "left" if side == "left" else "right"
        self._drawer = None
        self._initError = False
        self.hide()

    def _ensureDrawer(self):
        if self._drawer is not None:
            return self._drawer
        from ....window.drawer_window import Drawer

        outer = self

        class _HookedDrawer(Drawer):
            def hide_drawer(self, _restore_focus: bool = True):
                was_visible = self.is_visible
                super().hide_drawer(_restore_focus=_restore_focus)
                if was_visible and not self.is_visible:
                    outer.closed.emit()

        self._drawer = _HookedDrawer(self.parentWidget(), self._side)
        return self._drawer

    def drawer(self):
        return self._ensureDrawer()

    def setSide(self, side: str):
        new_side = "left" if side == "left" else "right"
        if new_side == self._side:
            return
        self._side = new_side
        if self._drawer is not None:
            self._drawer.direction = new_side
            self._drawer.update_geometry()

    def setTitle(self, title: str):
        if self._drawer is not None:
            self._drawer.set_title(title)

    def attachContent(self, widget: QWidget):
        d = self._ensureDrawer()
        while d.content_layout.count():
            item = d.content_layout.takeAt(0)
            if item is not None:
                del item
        d.content_layout.addWidget(widget)
        widget.show()

    def detachContent(self, widget: QWidget):
        if self._drawer is None:
            return
        d = self._drawer
        for i in range(d.content_layout.count()):
            item = d.content_layout.itemAt(i)
            if item is not None and item.widget() is widget:
                taken = d.content_layout.takeAt(i)
                if taken is not None:
                    del taken
                break

    def showDrawer(self, width: int, title: str, previousFocusRef=None):
        d = self._ensureDrawer()
        d.set_title(title)
        d.show_drawer(size=max(160, int(width)), _previous_focus_ref=previousFocusRef)

    def hideDrawer(self, restoreFocus: bool = True):
        if self._drawer is not None and self._drawer.is_visible:
            self._drawer.hide_drawer(_restore_focus=restoreFocus)

    def isOpen(self) -> bool:
        return bool(self._drawer is not None and self._drawer.is_visible)

    def raiseDrawer(self):
        if self._drawer is not None:
            self._drawer.raise_()

    def updateGeometry(self):
        if self._drawer is not None and self._drawer.is_visible:
            self._drawer.update_geometry()


class AdaptivePanel(QFrame):
    """Responsive container pairing primary content with a secondary panel.

    Default behavior by available logical width:
      - EXPANDED (>=1008): side-by-side (panel can be collapsed)
      - MEDIUM (641-1007): contracted width (configurable: CONTRACT / COLLAPSE / DRAWER)
      - COMPACT (0-640):   overlay drawer (configurable: DRAWER / SINGLE_PAGE)
    """

    breakpointChanged = Signal(object)
    panelModeChanged = Signal(object)
    panelOpenChanged = Signal(bool)
    panelCollapsedChanged = Signal(bool)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        panelTitle: str = "面板",
        panelSide: str = "right",
        breakpoints: Optional[BreakpointInput] = None,
        compactMode: AdaptivePanelCompactMode = AdaptivePanelCompactMode.DRAWER,
        mediumMode: AdaptivePanelMediumMode = AdaptivePanelMediumMode.CONTRACT,
        expandedPanelWidth: int = 320,
        mediumPanelWidth: int = 240,
        drawerWidth: int = 300,
    ):
        super().__init__(parent)
        self._breakpoints = normalizeBreakpoints(breakpoints)
        self._panelSide = "left" if panelSide == "left" else "right"
        self._compactMode = compactMode
        self._mediumMode = mediumMode
        self._expandedPanelWidth = max(120, int(expandedPanelWidth))
        self._mediumPanelWidth = max(120, int(mediumPanelWidth))
        self._drawerWidth = max(160, int(drawerWidth))
        self._panelTitle = str(panelTitle)

        self._currentBreakpoint: Optional[Breakpoint] = None
        self._currentMode: Optional[AdaptivePanelMode] = None
        self._panelCollapsed = False
        self._panelOpen = False
        self._inSync = False
        self._prevFocusRef = None

        self._contentWidget: Optional[QWidget] = None
        self._panelWidget: Optional[QWidget] = None

        self._rootLayout = QVBoxLayout(self)
        self._rootLayout.setContentsMargins(0, 0, 0, 0)
        self._rootLayout.setSpacing(0)

        self._stack = QStackedWidget(self)
        self._rootLayout.addWidget(self._stack)

        # Page 0: horizontal content + optional side panel host
        self._mainPage = QWidget(self._stack)
        self._mainLayout = QHBoxLayout(self._mainPage)
        self._mainLayout.setContentsMargins(0, 0, 0, 0)
        self._mainLayout.setSpacing(0)

        self._contentHost = QWidget(self._mainPage)
        self._contentHostLayout = QVBoxLayout(self._contentHost)
        self._contentHostLayout.setContentsMargins(0, 0, 0, 0)
        self._contentHostLayout.setSpacing(0)

        self._sideHost = QFrame(self._mainPage)
        self._sideHost.setObjectName("adaptivePanelSideHost")
        self._sideHostLayout = QVBoxLayout(self._sideHost)
        self._sideHostLayout.setContentsMargins(0, 0, 0, 0)
        self._sideHostLayout.setSpacing(0)

        self._sideHeader = QFrame(self._sideHost)
        self._sideHeader.setObjectName("adaptivePanelHeader")
        self._sideHeaderLayout = QHBoxLayout(self._sideHeader)
        self._sideHeaderLayout.setContentsMargins(10, 4, 8, 4)
        self._sideHeaderLayout.setSpacing(6)

        self._sideTitleLabel = QLabel(self._panelTitle, self._sideHeader)
        self._sideTitleLabel.setObjectName("adaptivePanelTitle")
        self._collapseBtn = QPushButton("收起", self._sideHeader)
        self._collapseBtn.setObjectName("adaptivePanelToggleBtn")
        self._collapseBtn.setFocusPolicy(Qt.StrongFocus)
        self._collapseBtn.setAccessibleName("切换面板")
        self._collapseBtn.setToolTip("折叠或展开侧边面板")
        self._collapseBtn.clicked.connect(self._onCollapseButtonClicked)

        self._sideHeaderLayout.addWidget(self._sideTitleLabel, 1)
        self._sideHeaderLayout.addWidget(self._collapseBtn)

        self._sideBody = QWidget(self._sideHost)
        self._sideBodyLayout = QVBoxLayout(self._sideBody)
        self._sideBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._sideBodyLayout.setSpacing(0)

        self._sideHostLayout.addWidget(self._sideHeader)
        self._sideHostLayout.addWidget(self._sideBody, 1)

        self._arrangeMainSides()
        self._stack.addWidget(self._mainPage)

        # Page 1: single-page panel view (used in COMPACT + SINGLE_PAGE)
        self._singlePage = QFrame(self._stack)
        self._singlePage.setObjectName("adaptivePanelSinglePage")
        self._singlePageLayout = QVBoxLayout(self._singlePage)
        self._singlePageLayout.setContentsMargins(0, 0, 0, 0)
        self._singlePageLayout.setSpacing(0)

        self._singleHeader = QFrame(self._singlePage)
        self._singleHeader.setObjectName("adaptivePanelSingleHeader")
        self._singleHeaderLayout = QHBoxLayout(self._singleHeader)
        self._singleHeaderLayout.setContentsMargins(8, 4, 8, 4)
        self._singleHeaderLayout.setSpacing(6)

        self._backBtn = QPushButton("返回", self._singleHeader)
        self._backBtn.setObjectName("adaptivePanelBackBtn")
        self._backBtn.setFocusPolicy(Qt.StrongFocus)
        self._backBtn.setAccessibleName("返回主内容")
        self._backBtn.setToolTip("返回主内容（Esc）")
        self._backBtn.clicked.connect(self.closePanel)

        self._singleTitleLabel = QLabel(self._panelTitle, self._singleHeader)
        self._singleTitleLabel.setObjectName("adaptivePanelSingleTitle")
        self._singleHeaderLayout.addWidget(self._backBtn)
        self._singleHeaderLayout.addWidget(self._singleTitleLabel, 1)

        self._singleBody = QWidget(self._singlePage)
        self._singleBodyLayout = QVBoxLayout(self._singleBody)
        self._singleBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._singleBodyLayout.setSpacing(0)

        self._singlePageLayout.addWidget(self._singleHeader)
        self._singlePageLayout.addWidget(self._singleBody, 1)
        self._stack.addWidget(self._singlePage)

        # Scrim mask + lazy M2 Drawer adapter for DRAWER mode
        self._scrim = QFrame(self)
        self._scrim.setObjectName("adaptivePanelScrim")
        self._scrim.hide()
        self._scrim.installEventFilter(self)

        self._drawerHost = _EmbeddedPanelDrawer(self, side=self._panelSide)
        self._drawerHost.closed.connect(self._onDrawerClosed)

        designTokens.subscribe(self, self._applyDesignTokens)
        self._applyDesignTokens()
        self._syncLayout(force=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def contentWidget(self) -> Optional[QWidget]:
        return self._contentWidget

    def setContentWidget(self, widget: Optional[QWidget]):
        if widget is self._contentWidget:
            return
        if self._contentWidget is not None and isQtValid(self._contentWidget):
            self._contentHostLayout.removeWidget(self._contentWidget)
            self._contentWidget.setParent(None)
        self._contentWidget = widget
        if widget is not None:
            self._contentHostLayout.addWidget(widget)
            widget.show()

    def panelWidget(self) -> Optional[QWidget]:
        return self._panelWidget

    def setPanelWidget(self, widget: Optional[QWidget]):
        if widget is self._panelWidget:
            return
        if self._panelWidget is not None and isQtValid(self._panelWidget):
            self._detachPanelWidget(self._panelWidget)
            self._panelWidget.setParent(None)
        self._panelWidget = widget
        if widget is not None:
            self._placePanelWidgetForMode(self._currentMode or self._resolveMode(self._computeBreakpoint()))

    def contentLayout(self) -> QVBoxLayout:
        return self._contentHostLayout

    def panelLayout(self) -> QVBoxLayout:
        return self._sideBodyLayout

    def panelTitle(self) -> str:
        return self._panelTitle

    def setPanelTitle(self, title: str):
        self._panelTitle = str(title)
        self._sideTitleLabel.setText(self._panelTitle)
        self._singleTitleLabel.setText(self._panelTitle)
        self._drawerHost.setTitle(self._panelTitle)

    def panelSide(self) -> str:
        return self._panelSide

    def setPanelSide(self, side: str):
        s = "left" if side == "left" else "right"
        if s == self._panelSide:
            return
        self._panelSide = s
        self._drawerHost.setSide(s)
        self._arrangeMainSides()
        self._applyDesignTokens()
        self._syncLayout(force=True)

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
        self._syncLayout(force=True)

    def compactMode(self) -> AdaptivePanelCompactMode:
        return self._compactMode

    def setCompactMode(self, mode: AdaptivePanelCompactMode):
        if mode == self._compactMode:
            return
        self._compactMode = mode
        self._syncLayout(force=True)

    def mediumMode(self) -> AdaptivePanelMediumMode:
        return self._mediumMode

    def setMediumMode(self, mode: AdaptivePanelMediumMode):
        if mode == self._mediumMode:
            return
        self._mediumMode = mode
        self._syncLayout(force=True)

    def setPanelWidths(
        self,
        expanded: Optional[int] = None,
        medium: Optional[int] = None,
        drawer: Optional[int] = None,
    ):
        if expanded is not None:
            self._expandedPanelWidth = max(120, int(expanded))
        if medium is not None:
            self._mediumPanelWidth = max(120, int(medium))
        if drawer is not None:
            self._drawerWidth = max(160, int(drawer))
        self._syncLayout(force=True)

    def breakpoint(self) -> Breakpoint:
        return self._currentBreakpoint or self._computeBreakpoint()

    def panelMode(self) -> AdaptivePanelMode:
        return self._currentMode or self._resolveMode(self.breakpoint())

    def isPanelCollapsed(self) -> bool:
        return self._panelCollapsed

    def setPanelCollapsed(self, collapsed: bool):
        collapsed = bool(collapsed)
        if collapsed == self._panelCollapsed:
            return
        self._panelCollapsed = collapsed
        self.panelCollapsedChanged.emit(collapsed)
        self._syncLayout(force=True)

    def _usesOpenFlag(self, mode: Optional[AdaptivePanelMode] = None) -> bool:
        m = mode if mode is not None else self.panelMode()
        if m in (AdaptivePanelMode.DRAWER, AdaptivePanelMode.SINGLE_PAGE):
            return True
        return (
            self.breakpoint() == Breakpoint.MEDIUM
            and self._mediumMode == AdaptivePanelMediumMode.COLLAPSE
        )

    def isPanelOpen(self) -> bool:
        if self._usesOpenFlag():
            return self._panelOpen
        return not self._panelCollapsed

    def openPanel(self):
        self.setPanelOpen(True)

    def closePanel(self):
        self.setPanelOpen(False)

    def setPanelOpen(self, opened: bool):
        opened = bool(opened)
        mode = self.panelMode()
        if self._usesOpenFlag(mode):
            if opened == self._panelOpen:
                return
            if mode in (AdaptivePanelMode.DRAWER, AdaptivePanelMode.SINGLE_PAGE):
                if opened:
                    self._captureTriggerFocus()
                self._panelOpen = opened
                self._syncLayout(force=True)
                self.panelOpenChanged.emit(opened)
                if not opened:
                    self._restoreTriggerFocus()
            else:
                self._panelOpen = opened
                self._syncLayout(force=True)
                self.panelOpenChanged.emit(opened)
        else:
            target_collapsed = not opened
            if target_collapsed == self._panelCollapsed:
                return
            self.setPanelCollapsed(target_collapsed)
            self.panelOpenChanged.emit(opened)

    def togglePanel(self):
        self.setPanelOpen(not self.isPanelOpen())

    def backButton(self) -> QPushButton:
        return self._backBtn

    def collapseButton(self) -> QPushButton:
        return self._collapseBtn

    # ------------------------------------------------------------------
    # Internal layout & lifecycle
    # ------------------------------------------------------------------
    def _arrangeMainSides(self):
        while self._mainLayout.count():
            item = self._mainLayout.takeAt(0)
            if item is not None:
                del item
        if self._panelSide == "left":
            self._mainLayout.addWidget(self._sideHost)
            self._mainLayout.addWidget(self._contentHost, 1)
        else:
            self._mainLayout.addWidget(self._contentHost, 1)
            self._mainLayout.addWidget(self._sideHost)

    def _computeBreakpoint(self) -> Breakpoint:
        m = self.contentsMargins()
        avail = max(0, self.width() - m.left() - m.right())
        return self._breakpoints.classify(avail)

    def _resolveMode(self, bp: Breakpoint) -> AdaptivePanelMode:
        return resolvePanelMode(
            bp,
            self._compactMode,
            self._mediumMode,
            self._panelCollapsed,
            self._panelOpen,
        )

    def _detachPanelWidget(self, w: QWidget):
        if not isQtValid(w):
            return
        self._sideBodyLayout.removeWidget(w)
        self._singleBodyLayout.removeWidget(w)
        self._drawerHost.detachContent(w)

    def _placePanelWidgetForMode(self, mode: AdaptivePanelMode):
        w = self._panelWidget
        if w is None or not isQtValid(w):
            return
        if mode == AdaptivePanelMode.DRAWER:
            drawer = self._drawerHost.drawer()
            if drawer.content_layout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._drawerHost.attachContent(w)
        elif mode == AdaptivePanelMode.SINGLE_PAGE:
            if self._singleBodyLayout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._singleBodyLayout.addWidget(w)
                w.show()
        else:
            if self._sideBodyLayout.indexOf(w) < 0:
                self._detachPanelWidget(w)
                self._sideBodyLayout.addWidget(w)
                w.show()

    def _applyOpenState(self, mode: AdaptivePanelMode):
        if mode == AdaptivePanelMode.DRAWER:
            self._stack.setCurrentWidget(self._mainPage)
            self._sideHost.hide()
            if self._panelOpen:
                self._placePanelWidgetForMode(mode)
                self._scrim.setGeometry(self.rect())
                self._scrim.show()
                self._scrim.raise_()
                self._drawerHost.showDrawer(
                    width=min(self._drawerWidth, max(160, self.width() - 24)),
                    title=self._panelTitle,
                    previousFocusRef=self._prevFocusRef,
                )
                self._drawerHost.raiseDrawer()
            else:
                self._drawerHost.hideDrawer(restoreFocus=False)
                self._scrim.hide()
        elif mode == AdaptivePanelMode.SINGLE_PAGE:
            self._drawerHost.hideDrawer(restoreFocus=False)
            self._scrim.hide()
            self._sideHost.hide()
            if self._panelOpen:
                self._placePanelWidgetForMode(mode)
                self._stack.setCurrentWidget(self._singlePage)
                focus_target = findFirstFocusable(self._panelWidget) or self._backBtn
                focus_target.setFocus(Qt.OtherFocusReason)
            else:
                self._stack.setCurrentWidget(self._mainPage)
        else:
            self._drawerHost.hideDrawer(restoreFocus=False)
            self._scrim.hide()
            self._stack.setCurrentWidget(self._mainPage)
            self._placePanelWidgetForMode(mode)
            self._sideHost.show()
            if mode == AdaptivePanelMode.COLLAPSED:
                collapsed_w = int(designMetric("adaptivePanelCollapsedWidth", widget=self, default=48))
                self._sideHost.setFixedWidth(collapsed_w)
                self._sideTitleLabel.hide()
                self._sideBody.hide()
                self._collapseBtn.setText("展开")
                self._collapseBtn.setAccessibleName("展开面板")
            elif mode == AdaptivePanelMode.CONTRACTED:
                self._sideHost.setFixedWidth(self._mediumPanelWidth)
                self._sideTitleLabel.show()
                self._sideBody.show()
                self._collapseBtn.setText("收起")
                self._collapseBtn.setAccessibleName("收起面板")
            else:
                self._sideHost.setFixedWidth(self._expandedPanelWidth)
                self._sideTitleLabel.show()
                self._sideBody.show()
                self._collapseBtn.setText("收起")
                self._collapseBtn.setAccessibleName("收起面板")

    def _syncLayout(self, force: bool = False):
        if self._inSync:
            return
        self._inSync = True
        try:
            bp = self._computeBreakpoint()
            bp_changed = bp != self._currentBreakpoint
            if bp_changed:
                self._currentBreakpoint = bp

            mode = self._resolveMode(bp)
            mode_changed = mode != self._currentMode
            if mode_changed:
                self._currentMode = mode

            if bp_changed or mode_changed or force:
                self._applyOpenState(mode)
            elif mode == AdaptivePanelMode.DRAWER and self._panelOpen:
                self._scrim.setGeometry(self.rect())
                self._drawerHost.updateGeometry()

            if bp_changed:
                self.breakpointChanged.emit(bp)
            if mode_changed:
                self.panelModeChanged.emit(mode)
        finally:
            self._inSync = False

    def _onCollapseButtonClicked(self):
        self.togglePanel()

    def _onDrawerClosed(self):
        if self._panelOpen:
            self._panelOpen = False
            self._scrim.hide()
            self.panelOpenChanged.emit(False)
            self._restoreTriggerFocus()

    def _captureTriggerFocus(self):
        fw = QApplication.focusWidget()
        if fw is not None and fw is not self and not (
            self._panelWidget is not None and (fw is self._panelWidget or self._panelWidget.isAncestorOf(fw))
        ):
            self._prevFocusRef = weakref.ref(fw)

    def _restoreTriggerFocus(self):
        ref = self._prevFocusRef
        self._prevFocusRef = None
        if ref is None:
            return
        w = ref()
        if w is not None and isQtValid(w):
            try:
                if w.isEnabled() and w.isVisible():
                    w.setFocus(Qt.OtherFocusReason)
            except RuntimeError:
                pass

    def _applyDesignTokens(self):
        theme = qconfig.theme
        bg_surface = colorToQss(semanticColor(SemanticColor.BG_SURFACE, theme=theme, widget=self))
        bg_base = colorToQss(semanticColor(SemanticColor.BG_BASE, theme=theme, widget=self))
        bg_hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=self))
        bg_pressed = colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=self))
        text = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=self))
        focus_ring = colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=self))
        scrim_bg = colorToQss(semanticColor(SemanticColor.BG_MASK, theme=theme, widget=self))

        header_h = int(designMetric("adaptivePanelHeaderHeight", widget=self, default=36))
        focus_w = int(designMetric("focusRingWidth", widget=self, default=2))
        radius = int(designMetric("controlRadius", widget=self, default=4))
        border_side = "border-right" if self._panelSide == "left" else "border-left"

        self._sideHeader.setMinimumHeight(header_h)
        self._singleHeader.setMinimumHeight(header_h)
        self._scrim.setStyleSheet(f"QFrame#adaptivePanelScrim {{ background: {scrim_bg}; }}")
        self.setStyleSheet(
            f"""
            AdaptivePanel {{
                background: {bg_base};
            }}
            QFrame#adaptivePanelSideHost {{
                background: {bg_surface};
                {border_side}: 1px solid {border};
            }}
            QFrame#adaptivePanelHeader, QFrame#adaptivePanelSingleHeader {{
                background: {bg_surface};
                border-bottom: 1px solid {border};
            }}
            QLabel#adaptivePanelTitle, QLabel#adaptivePanelSingleTitle {{
                color: {text};
                font-weight: 600;
            }}
            QPushButton#adaptivePanelToggleBtn, QPushButton#adaptivePanelBackBtn {{
                color: {text};
                background: transparent;
                border: 1px solid {border};
                border-radius: {radius}px;
                padding: 2px 8px;
            }}
            QPushButton#adaptivePanelToggleBtn:hover, QPushButton#adaptivePanelBackBtn:hover {{
                background: {bg_hover};
            }}
            QPushButton#adaptivePanelToggleBtn:pressed, QPushButton#adaptivePanelBackBtn:pressed {{
                background: {bg_pressed};
            }}
            QPushButton#adaptivePanelToggleBtn:focus, QPushButton#adaptivePanelBackBtn:focus {{
                border: {focus_w}px solid {focus_ring};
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
        if obj is self._scrim and event.type() == QEvent.Type.MouseButtonPress:
            self.closePanel()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self._panelOpen and self.panelMode() in (
            AdaptivePanelMode.DRAWER,
            AdaptivePanelMode.SINGLE_PAGE,
        ):
            self.closePanel()
            event.accept()
            return
        super().keyPressEvent(event)

    def __del__(self):
        try:
            safeDisconnect(self._drawerHost.closed, self._onDrawerClosed)
        except Exception:
            pass
