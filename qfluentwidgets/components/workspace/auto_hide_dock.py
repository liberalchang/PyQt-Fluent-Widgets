# coding:utf-8
"""M14.4 D AutoHideDockManager: IDE-style edge-tab auto-hide docks with keyboard recovery."""
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import colorToQss, designTokens
from ..layout.fluent_dock_widget import FluentDockHost
from ..widgets.table_view import _resolve_effective_material, _resolve_surface_color, _subscribe_surface
from ._utils import findFirstFocusable, isQtValid, themeTokensDict


class AutoHideSide(Enum):
    """Edge strip location for an auto-hidden dock panel."""

    LEFT = "left"
    RIGHT = "right"
    BOTTOM = "bottom"


@dataclass
class AutoHideEntry:
    """Metadata for a panel managed by AutoHideDockManager."""

    dockId: str
    title: str
    side: AutoHideSide
    contentWidget: QWidget
    shortcut: str = ""
    pinned: bool = False
    expanded: bool = False
    popupSize: int = 280
    dockWidget: Optional[QDockWidget] = None
    stripButton: Optional[QPushButton] = None
    shortcutObj: Optional[QShortcut] = None


class _AutoHideStripButton(QPushButton):
    """Focusable edge tab button supporting Enter/Space activation."""

    def __init__(self, text: str, side: AutoHideSide, parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self._side = side
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCheckable(True)
        self.setProperty("autoHideSide", side.value)
        if side in (AutoHideSide.LEFT, AutoHideSide.RIGHT):
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        else:
            self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.click()
            event.accept()
            return
        super().keyPressEvent(event)


class AutoHideDockManager(QWidget):
    """Container providing IDE-style auto-hide dock strips around a central widget.

    Supports:
      - Edge strips on LEFT, RIGHT, and BOTTOM
      - Pin / unpin integration with native FluentDockWidget / FluentDockHost
      - Keyboard activation (Tab + Enter/Space or configured shortcut)
      - Esc to collapse and restore keyboard focus back to the strip tab button
      - Snapshot export/restore for WorkspaceManager integration
    """

    dockExpanded = Signal(str)
    dockCollapsed = Signal(str)
    dockPinnedChanged = Signal(str, bool)

    def __init__(
        self,
        centralWidget: Optional[QWidget] = None,
        parent: Optional[QWidget] = None,
        *,
        dockHost: Optional[FluentDockHost] = None,
    ):
        super().__init__(parent)
        self.setObjectName("autoHideDockManager")
        self._dockHost = dockHost
        self._entries: Dict[str, AutoHideEntry] = {}
        self._activeDockId: Optional[str] = None
        self._lastTriggerWidget: Optional[QWidget] = None

        # Edge strips
        self._leftStrip = QFrame(self)
        self._leftStrip.setObjectName("autoHideLeftStrip")
        self._leftStripLayout = QVBoxLayout(self._leftStrip)
        self._leftStripLayout.setContentsMargins(2, 4, 2, 4)
        self._leftStripLayout.setSpacing(4)
        self._leftStripLayout.addStretch(1)
        self._leftStrip.setVisible(False)

        self._rightStrip = QFrame(self)
        self._rightStrip.setObjectName("autoHideRightStrip")
        self._rightStripLayout = QVBoxLayout(self._rightStrip)
        self._rightStripLayout.setContentsMargins(2, 4, 2, 4)
        self._rightStripLayout.setSpacing(4)
        self._rightStripLayout.addStretch(1)
        self._rightStrip.setVisible(False)

        self._bottomStrip = QFrame(self)
        self._bottomStrip.setObjectName("autoHideBottomStrip")
        self._bottomStripLayout = QHBoxLayout(self._bottomStrip)
        self._bottomStripLayout.setContentsMargins(4, 2, 4, 2)
        self._bottomStripLayout.setSpacing(4)
        self._bottomStripLayout.addStretch(1)
        self._bottomStrip.setVisible(False)

        # Central container
        self._centralContainer = QWidget(self)
        self._centralLayout = QVBoxLayout(self._centralContainer)
        self._centralLayout.setContentsMargins(0, 0, 0, 0)
        self._centralLayout.setSpacing(0)
        self._centralWidget: Optional[QWidget] = None
        if centralWidget is not None:
            self.setCentralWidget(centralWidget)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)
        mid.addWidget(self._leftStrip, 0)
        mid.addWidget(self._centralContainer, 1)
        mid.addWidget(self._rightStrip, 0)

        root.addLayout(mid, 1)
        root.addWidget(self._bottomStrip, 0)

        # Floating overlay drawer inside this container
        self._popup = QFrame(self)
        self._popup.setObjectName("autoHidePopup")
        self._popup.setVisible(False)
        self._popup.installEventFilter(self)

        popup_layout = QVBoxLayout(self._popup)
        popup_layout.setContentsMargins(0, 0, 0, 0)
        popup_layout.setSpacing(0)

        self._popupHeader = QFrame(self._popup)
        self._popupHeader.setObjectName("autoHidePopupHeader")
        hdr_layout = QHBoxLayout(self._popupHeader)
        hdr_layout.setContentsMargins(10, 4, 6, 4)
        hdr_layout.setSpacing(4)

        self._popupTitle = QLabel("", self._popupHeader)
        self._popupTitle.setObjectName("autoHidePopupTitle")

        self._pinBtn = QPushButton("固定", self._popupHeader)
        self._pinBtn.setObjectName("autoHidePinBtn")
        self._pinBtn.setAccessibleName("固定停靠面板")
        self._pinBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._pinBtn.clicked.connect(self._onPinClicked)

        self._collapseBtn = QPushButton("收起", self._popupHeader)
        self._collapseBtn.setObjectName("autoHideCollapseBtn")
        self._collapseBtn.setAccessibleName("收起自动隐藏面板")
        self._collapseBtn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._collapseBtn.clicked.connect(lambda: self.collapseActive(restoreFocus=True))

        hdr_layout.addWidget(self._popupTitle, 1)
        hdr_layout.addWidget(self._pinBtn)
        hdr_layout.addWidget(self._collapseBtn)

        self._popupBody = QWidget(self._popup)
        self._popupBodyLayout = QVBoxLayout(self._popupBody)
        self._popupBodyLayout.setContentsMargins(0, 0, 0, 0)
        self._popupBodyLayout.setSpacing(0)

        popup_layout.addWidget(self._popupHeader, 0)
        popup_layout.addWidget(self._popupBody, 1)

        # Hidden parking container so unpinned collapsed widgets stay alive & parented
        self._parking = QWidget(self)
        self._parking.setVisible(False)
        self._parkingLayout = QVBoxLayout(self._parking)
        self._parkingLayout.setContentsMargins(0, 0, 0, 0)

        # Escape shortcut scoped to popup subtree
        self._escShortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self._popup)
        self._escShortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._escShortcut.activated.connect(lambda: self.collapseActive(restoreFocus=True))

        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def showEvent(self, event):
        super().showEvent(event)
        _subscribe_surface(self, self._applyDesignTokens)
        self._applyDesignTokens()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event is not None and event.type() in (
            QEvent.Type.ParentChange,
            QEvent.Type.DynamicPropertyChange,
        ):
            if event.type() == QEvent.Type.ParentChange:
                _subscribe_surface(self, self._applyDesignTokens)
            self._applyDesignTokens()

    def setCentralWidget(self, widget: QWidget):
        if self._centralWidget is not None and isQtValid(self._centralWidget):
            self._centralLayout.removeWidget(self._centralWidget)
        self._centralWidget = widget
        if widget is not None:
            self._centralLayout.addWidget(widget, 1)

    def centralWidget(self) -> Optional[QWidget]:
        return self._centralWidget

    def setDockHost(self, host: Optional[FluentDockHost]):
        self._dockHost = host

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def _stripForSide(self, side: AutoHideSide):
        if side == AutoHideSide.LEFT:
            return self._leftStrip, self._leftStripLayout
        if side == AutoHideSide.RIGHT:
            return self._rightStrip, self._rightStripLayout
        return self._bottomStrip, self._bottomStripLayout

    def _updateStripVisibility(self):
        for side in (AutoHideSide.LEFT, AutoHideSide.RIGHT, AutoHideSide.BOTTOM):
            strip, _layout = self._stripForSide(side)
            has_visible = any(
                (e.side == side and not e.pinned) for e in self._entries.values()
            )
            strip.setVisible(has_visible)

    def registerDock(
        self,
        dockId: str,
        title: str,
        widget: QWidget,
        *,
        side: AutoHideSide = AutoHideSide.LEFT,
        shortcut: str = "",
        popupSize: int = 280,
        pinned: bool = False,
        dockWidget: Optional[QDockWidget] = None,
    ) -> AutoHideEntry:
        did = str(dockId).strip()
        if not did:
            raise ValueError("dockId 不能为空。")
        if did in self._entries:
            raise ValueError(f"AutoHideDock {did!r} 已注册。")

        strip, strip_layout = self._stripForSide(side)
        btn = _AutoHideStripButton(str(title), side, strip)
        btn.setObjectName(f"autoHideTab_{did}")
        btn.setAccessibleName(f"展开 {title} 面板")
        btn.setToolTip(f"{title} ({shortcut})" if shortcut else str(title))
        btn.clicked.connect(lambda _checked=False, d=did: self.toggleDock(d))
        btn.setVisible(not pinned)
        strip_layout.insertWidget(max(0, strip_layout.count() - 1), btn)

        shortcut_obj: Optional[QShortcut] = None
        if shortcut:
            shortcut_obj = QShortcut(QKeySequence(shortcut), self)
            shortcut_obj.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut_obj.activated.connect(lambda d=did: self.toggleDock(d))

        entry = AutoHideEntry(
            dockId=did,
            title=str(title),
            side=side,
            contentWidget=widget,
            shortcut=str(shortcut),
            pinned=bool(pinned),
            expanded=False,
            popupSize=max(120, int(popupSize)),
            dockWidget=dockWidget,
            stripButton=btn,
            shortcutObj=shortcut_obj,
        )
        self._entries[did] = entry

        if not pinned:
            self._parkWidget(widget)
        self._updateStripVisibility()
        return entry

    def attachFluentDock(
        self,
        dock: QDockWidget,
        *,
        side: AutoHideSide = AutoHideSide.LEFT,
        shortcut: str = "",
        popupSize: int = 280,
        autoHide: bool = False,
    ) -> AutoHideEntry:
        """Attach a native FluentDockWidget/QDockWidget so it can pin/unpin cleanly."""
        did = dock.objectName().strip()
        if not did:
            raise ValueError("停靠面板必须有非空 objectName 才能接入 AutoHideDockManager。")
        content = dock.widget()
        if content is None:
            raise ValueError(f"停靠面板 {did!r} 没有内容控件。")
        entry = self.registerDock(
            did,
            dock.windowTitle() or did,
            content,
            side=side,
            shortcut=shortcut,
            popupSize=popupSize,
            pinned=not autoHide,
            dockWidget=dock,
        )
        if autoHide:
            self._detachFromNativeDock(entry)
        return entry

    def _parkWidget(self, widget: QWidget):
        if not isQtValid(widget):
            return
        self._popupBodyLayout.removeWidget(widget)
        self._parkingLayout.addWidget(widget)
        widget.setVisible(False)

    def _detachFromNativeDock(self, entry: AutoHideEntry):
        dock = entry.dockWidget
        if dock is not None and isQtValid(dock):
            dock.setWidget(None)
            dock.hide()
        self._parkWidget(entry.contentWidget)

    def _reattachToNativeDock(self, entry: AutoHideEntry):
        dock = entry.dockWidget
        if dock is not None and isQtValid(dock):
            self._popupBodyLayout.removeWidget(entry.contentWidget)
            self._parkingLayout.removeWidget(entry.contentWidget)
            entry.contentWidget.setVisible(True)
            dock.setWidget(entry.contentWidget)
            dock.show()
            dock.raise_()

    # ------------------------------------------------------------------
    # Expand / collapse / pin
    # ------------------------------------------------------------------
    def _positionPopup(self, entry: AutoHideEntry):
        rect = self.rect()
        left_w = self._leftStrip.width() if self._leftStrip.isVisible() else 0
        right_w = self._rightStrip.width() if self._rightStrip.isVisible() else 0
        bottom_h = self._bottomStrip.height() if self._bottomStrip.isVisible() else 0

        inner_w = max(120, rect.width() - left_w - right_w)
        inner_h = max(100, rect.height() - bottom_h)

        if entry.side == AutoHideSide.LEFT:
            pw = min(entry.popupSize, max(120, inner_w - 40))
            self._popup.setGeometry(left_w, 0, pw, inner_h)
        elif entry.side == AutoHideSide.RIGHT:
            pw = min(entry.popupSize, max(120, inner_w - 40))
            self._popup.setGeometry(left_w + inner_w - pw, 0, pw, inner_h)
        else:
            ph = min(entry.popupSize, max(100, inner_h - 40))
            self._popup.setGeometry(left_w, inner_h - ph, inner_w, ph)
        self._popup.raise_()

    def expandDock(self, dockId: str, *, focusContent: bool = True) -> bool:
        entry = self._entries.get(str(dockId))
        if entry is None or entry.pinned:
            return False

        # Remember focus trigger so Esc restores keyboard focus accurately
        fw = self.window().focusWidget() if isQtValid(self.window()) else None
        if fw is not None and fw is not entry.contentWidget and not self._popup.isAncestorOf(fw):
            self._lastTriggerWidget = fw
        elif entry.stripButton is not None:
            self._lastTriggerWidget = entry.stripButton

        if self._activeDockId is not None and self._activeDockId != entry.dockId:
            self.collapseActive(restoreFocus=False)

        self._popupTitle.setText(entry.title)
        self._pinBtn.setText("固定")
        self._parkingLayout.removeWidget(entry.contentWidget)
        while self._popupBodyLayout.count():
            item = self._popupBodyLayout.takeAt(0)
            if item.widget() is not None and item.widget() is not entry.contentWidget:
                self._parkWidget(item.widget())
        self._popupBodyLayout.addWidget(entry.contentWidget, 1)
        entry.contentWidget.setVisible(True)
        entry.contentWidget.installEventFilter(self)

        entry.expanded = True
        self._activeDockId = entry.dockId
        for e in self._entries.values():
            if e.stripButton is not None and isQtValid(e.stripButton):
                e.stripButton.setChecked(e.dockId == entry.dockId)

        self._positionPopup(entry)
        self._popup.setVisible(True)
        self._popup.raise_()

        if focusContent:
            target = findFirstFocusable(entry.contentWidget) or self._collapseBtn
            target.setFocus()

        self.dockExpanded.emit(entry.dockId)
        return True

    def collapseActive(self, *, restoreFocus: bool = False) -> bool:
        did = self._activeDockId
        if did is None:
            return False
        entry = self._entries.get(did)
        self._activeDockId = None
        self._popup.setVisible(False)
        if entry is not None:
            entry.expanded = False
            if entry.stripButton is not None and isQtValid(entry.stripButton):
                entry.stripButton.setChecked(False)
            self._parkWidget(entry.contentWidget)
            if restoreFocus:
                target = entry.stripButton or self._lastTriggerWidget
                if target is not None and isQtValid(target) and target.isVisible():
                    target.setFocus()
        self.dockCollapsed.emit(did)
        return True

    def toggleDock(self, dockId: str) -> bool:
        entry = self._entries.get(str(dockId))
        if entry is None:
            return False
        if entry.pinned:
            # Already pinned; toggle visibility on native dock if attached
            if entry.dockWidget is not None and isQtValid(entry.dockWidget):
                if entry.dockWidget.isVisible():
                    entry.dockWidget.hide()
                else:
                    entry.dockWidget.show()
                    entry.dockWidget.raise_()
                return True
            return False
        if self._activeDockId == entry.dockId:
            return self.collapseActive(restoreFocus=True)
        return self.expandDock(entry.dockId, focusContent=True)

    def setPinned(self, dockId: str, pinned: bool) -> bool:
        entry = self._entries.get(str(dockId))
        if entry is None:
            return False
        new_pinned = bool(pinned)
        if entry.pinned == new_pinned:
            return True

        if self._activeDockId == entry.dockId:
            self.collapseActive(restoreFocus=False)

        entry.pinned = new_pinned
        if entry.stripButton is not None and isQtValid(entry.stripButton):
            entry.stripButton.setVisible(not new_pinned)
            entry.stripButton.setChecked(False)

        if new_pinned:
            if entry.dockWidget is not None:
                self._reattachToNativeDock(entry)
        else:
            if entry.dockWidget is not None:
                self._detachFromNativeDock(entry)
            else:
                self._parkWidget(entry.contentWidget)

        self._updateStripVisibility()
        self.dockPinnedChanged.emit(entry.dockId, new_pinned)
        return True

    def isPinned(self, dockId: str) -> bool:
        entry = self._entries.get(str(dockId))
        return bool(entry.pinned) if entry is not None else False

    def activeDockId(self) -> Optional[str]:
        return self._activeDockId

    def entry(self, dockId: str) -> Optional[AutoHideEntry]:
        return self._entries.get(str(dockId))

    def dockIds(self) -> List[str]:
        return list(self._entries.keys())

    def stripButton(self, dockId: str) -> Optional[QPushButton]:
        entry = self._entries.get(str(dockId))
        return entry.stripButton if entry is not None else None

    def _onPinClicked(self):
        if self._activeDockId is not None:
            self.setPinned(self._activeDockId, True)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def exportState(self) -> Dict[str, Any]:
        return {
            did: {
                "pinned": e.pinned,
                "side": e.side.value,
                "popupSize": e.popupSize,
            }
            for did, e in self._entries.items()
        }

    def restoreState(self, state: Dict[str, Any]):
        if not isinstance(state, dict):
            return
        for did, cfg in state.items():
            entry = self._entries.get(str(did))
            if entry is None or not isinstance(cfg, dict):
                continue
            if "popupSize" in cfg:
                entry.popupSize = max(120, int(cfg["popupSize"]))
            if "pinned" in cfg:
                self.setPinned(entry.dockId, bool(cfg["pinned"]))

    # ------------------------------------------------------------------
    # Qt events
    # ------------------------------------------------------------------
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and self._activeDockId is not None:
            if getattr(event, "key", lambda: None)() == Qt.Key.Key_Escape:
                self.collapseActive(restoreFocus=True)
                return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._activeDockId is not None:
            entry = self._entries.get(self._activeDockId)
            if entry is not None:
                self._positionPopup(entry)

    def _applyDesignTokens(self):
        if not isQtValid(self):
            return
        t = themeTokensDict(self)
        hc = _resolve_effective_material(self) == "high_contrast"
        popup_bg = colorToQss(_resolve_surface_color(self, "popup", "normal"))
        bw = 2 if hc else 1
        self.setStyleSheet(
            f"""
            QFrame#autoHideLeftStrip, QFrame#autoHideRightStrip, QFrame#autoHideBottomStrip {{
                background: {t['bgAlt']};
                border: {bw}px solid {t['borderSubtle']};
            }}
            QFrame#autoHideLeftStrip QPushButton, QFrame#autoHideRightStrip QPushButton,
            QFrame#autoHideBottomStrip QPushButton {{
                background: transparent;
                color: {t['text']};
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 4px 6px;
                font-size: 12px;
            }}
            QFrame#autoHideLeftStrip QPushButton:hover, QFrame#autoHideRightStrip QPushButton:hover,
            QFrame#autoHideBottomStrip QPushButton:hover {{
                background: {t['bgHover']};
            }}
            QFrame#autoHideLeftStrip QPushButton:checked, QFrame#autoHideRightStrip QPushButton:checked,
            QFrame#autoHideBottomStrip QPushButton:checked {{
                background: {t['bgSelected']};
                border-color: {t['accent']};
            }}
            QFrame#autoHideLeftStrip QPushButton:focus, QFrame#autoHideRightStrip QPushButton:focus,
            QFrame#autoHideBottomStrip QPushButton:focus {{
                border: 2px solid {t['focusRing']};
            }}
            QFrame#autoHidePopup {{
                background: {popup_bg};
                border: {bw}px solid {t['borderStrong']};
            }}
            QFrame#autoHidePopupHeader {{
                background: {t['bgAlt']};
                border-bottom: {bw}px solid {t['border']};
            }}
            QLabel#autoHidePopupTitle {{
                color: {t['text']};
                font-weight: 600;
                font-size: 13px;
            }}
            QPushButton#autoHidePinBtn, QPushButton#autoHideCollapseBtn {{
                background: transparent;
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 12px;
            }}
            QPushButton#autoHidePinBtn:hover, QPushButton#autoHideCollapseBtn:hover {{
                background: {t['bgHover']};
            }}
            """
        )
