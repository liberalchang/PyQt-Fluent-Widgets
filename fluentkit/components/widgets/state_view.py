# coding:utf-8
"""EmptyState and StateView components for loading, empty, error, offline, no-permission, and content states."""
from enum import Enum
from typing import Callable, Dict, List, Optional, Union

from PySide6.QtCore import (
    QAbstractAnimation,
    QEvent,
    QObject,
    QPropertyAnimation,
    Qt,
    Signal,
)
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import (
    MotionToken,
    SemanticColor,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
    widgetReducedMotion,
)
from ...common.font import getFont
from ...common.icon import FluentIcon as FIF
from ...common.icon import FluentIconBase
from .button import PrimaryPushButton, PushButton
from .progress_ring import IndeterminateProgressRing
from ._m3_utils import isQtValid, paintIcon


_UNSET = object()


class ViewState(Enum):
    """States supported by StateView."""

    CONTENT = "content"
    LOADING = "loading"
    EMPTY = "empty"
    ERROR = "error"
    OFFLINE = "offline"
    NO_PERMISSION = "no_permission"


_STATE_ALIASES = {
    "content": ViewState.CONTENT,
    "normal": ViewState.CONTENT,
    "ready": ViewState.CONTENT,
    "loading": ViewState.LOADING,
    "empty": ViewState.EMPTY,
    "error": ViewState.ERROR,
    "offline": ViewState.OFFLINE,
    "no_permission": ViewState.NO_PERMISSION,
    "nopermission": ViewState.NO_PERMISSION,
    "forbidden": ViewState.NO_PERMISSION,
}

_STATE_LABELS = {
    ViewState.CONTENT: "正常内容",
    ViewState.LOADING: "加载中",
    ViewState.EMPTY: "空状态",
    ViewState.ERROR: "错误",
    ViewState.OFFLINE: "离线",
    ViewState.NO_PERMISSION: "无权限",
}


def _normalizeState(state: Union[ViewState, str]) -> ViewState:
    if isinstance(state, ViewState):
        return state
    if isinstance(state, str):
        key = state.strip().lower()
        if key in _STATE_ALIASES:
            return _STATE_ALIASES[key]
    raise ValueError(f"Unsupported ViewState: {state!r}")


class _StateIconWidget(QWidget):
    """Themed icon display used by EmptyState."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._icon = None
        self._tintToken: Optional[SemanticColor] = SemanticColor.TEXT_SECONDARY
        self._iconSize = 48
        self.setFixedSize(48, 48)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def setIcon(self, icon):
        self._icon = icon
        self.setVisible(icon is not None)
        self.update()

    def icon(self):
        return self._icon

    def setIconSize(self, size: int):
        s = max(16, int(size))
        self._iconSize = s
        self.setFixedSize(s, s)
        self.update()

    def setTintToken(self, token: Optional[SemanticColor]):
        self._tintToken = token
        self.update()

    def paintEvent(self, event):
        if self._icon is None:
            return
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainter
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        color = semanticColor(self._tintToken, widget=self) if self._tintToken is not None else None
        paintIcon(self._icon, painter, QRectF(self.rect()), color=color, enabled=self.isEnabled())


class EmptyState(QWidget):
    """Standalone empty/status state panel with icon, title, description, and 0/1/multiple actions."""

    def __init__(
        self,
        title: str = "",
        description: str = "",
        icon: Optional[Union[str, QIcon, FluentIconBase, QWidget]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent=parent)
        self._title = ""
        self._description = ""
        self._icon = None
        self._customIconWidget: Optional[QWidget] = None
        self._explicitAccessibleName: Optional[str] = None
        self._primaryBtn: Optional[PrimaryPushButton] = None
        self._secondaryBtn: Optional[PushButton] = None
        self._hasPrimaryAction = False
        self._hasSecondaryAction = False
        self._primaryCallback: Optional[Callable[[], None]] = None
        self._secondaryCallback: Optional[Callable[[], None]] = None
        self._extraButtons: List[QPushButton] = []
        self._actionsVisible = True
        self._tintToken: Optional[SemanticColor] = SemanticColor.TEXT_SECONDARY

        self._outerLayout = QVBoxLayout(self)
        self._outerLayout.setAlignment(Qt.AlignCenter)

        self._inner = QWidget(self)
        self._inner.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self._innerLayout = QVBoxLayout(self._inner)
        self._innerLayout.setContentsMargins(0, 0, 0, 0)
        self._innerLayout.setAlignment(Qt.AlignCenter)

        self._iconSlot = QHBoxLayout()
        self._iconSlot.setContentsMargins(0, 0, 0, 0)
        self._iconSlot.setAlignment(Qt.AlignCenter)
        self._iconWidget = _StateIconWidget(self._inner)
        self._iconSlot.addWidget(self._iconWidget)

        self._titleLabel = QLabel(self._inner)
        self._titleLabel.setAlignment(Qt.AlignCenter)
        self._titleLabel.setWordWrap(True)

        self._descLabel = QLabel(self._inner)
        self._descLabel.setAlignment(Qt.AlignCenter)
        self._descLabel.setWordWrap(True)

        self._actionsWidget = QWidget(self._inner)
        self._actionsLayout = QHBoxLayout(self._actionsWidget)
        self._actionsLayout.setContentsMargins(0, 0, 0, 0)
        self._actionsLayout.setAlignment(Qt.AlignCenter)
        self._actionsWidget.hide()

        self._innerLayout.addLayout(self._iconSlot)
        self._innerLayout.addWidget(self._titleLabel)
        self._innerLayout.addWidget(self._descLabel)
        self._innerLayout.addWidget(self._actionsWidget)
        self._outerLayout.addWidget(self._inner, 0, Qt.AlignCenter)

        designTokens.subscribe(self, self._onTokensChanged)
        self._applyMetrics()
        self._applyColors()

        self.setIcon(icon)
        self.setTitle(title)
        self.setDescription(description)

    # ------------------------------------------------------------------
    # Content setters / getters
    # ------------------------------------------------------------------
    def title(self) -> str:
        return self._title

    def setTitle(self, text: str):
        self._title = "" if text is None else str(text)
        self._titleLabel.setText(self._title)
        self._titleLabel.setVisible(bool(self._title))
        self._updateAccessibleName()

    def description(self) -> str:
        return self._description

    def setDescription(self, text: str):
        self._description = "" if text is None else str(text)
        self._descLabel.setText(self._description)
        self._descLabel.setVisible(bool(self._description))
        self._updateAccessibleName()

    def icon(self):
        return self._customIconWidget if self._customIconWidget is not None else self._icon

    def setIcon(self, icon: Optional[Union[str, QIcon, FluentIconBase, QWidget]]):
        if self._customIconWidget is not None and isQtValid(self._customIconWidget):
            self._iconSlot.removeWidget(self._customIconWidget)
            self._customIconWidget.hide()
            self._customIconWidget = None

        if isinstance(icon, QWidget):
            self._icon = None
            self._iconWidget.hide()
            self._customIconWidget = icon
            icon.setParent(self._inner)
            self._iconSlot.addWidget(icon)
            icon.show()
        else:
            self._icon = icon
            self._iconWidget.setIcon(icon)

    def setStateTone(self, token: Optional[SemanticColor]):
        self._tintToken = token
        self._iconWidget.setTintToken(token)

    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        if self._explicitAccessibleName is not None:
            super().setAccessibleName(self._explicitAccessibleName)
        else:
            self._updateAccessibleName()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName is not None:
            return
        name = self._title or self._description or "空状态"
        super().setAccessibleName(name)

    # ------------------------------------------------------------------
    # Actions management (0 / 1 / multiple)
    # ------------------------------------------------------------------
    def _refreshActionsVisibility(self):
        has_any = len(self.actions()) > 0
        self._actionsWidget.setVisible(self._actionsVisible and has_any)

    def setActionsVisible(self, visible: bool):
        self._actionsVisible = bool(visible)
        self._refreshActionsVisibility()

    def areActionsVisible(self) -> bool:
        return self._actionsVisible

    def _onPrimaryClicked(self):
        if self._primaryCallback is not None:
            self._primaryCallback()

    def _onSecondaryClicked(self):
        if self._secondaryCallback is not None:
            self._secondaryCallback()

    def setPrimaryAction(
        self,
        text: str,
        callback: Optional[Callable[[], None]] = None,
        icon=None,
    ) -> Optional[PrimaryPushButton]:
        if not text:
            self.clearPrimaryAction()
            return None
        if self._primaryBtn is None or not isQtValid(self._primaryBtn):
            btn = PrimaryPushButton(text, self._actionsWidget)
            btn.clicked.connect(self._onPrimaryClicked)
            self._primaryBtn = btn
            self._actionsLayout.insertWidget(0, btn)
        else:
            btn = self._primaryBtn
            btn.setText(text)
        self._primaryCallback = callback
        self._hasPrimaryAction = True
        if icon is not None:
            btn.setIcon(icon)
        else:
            btn.setIcon(QIcon())
        btn.setAccessibleName(text)
        btn.show()
        self._refreshActionsVisibility()
        return btn

    def clearPrimaryAction(self):
        self._primaryCallback = None
        self._hasPrimaryAction = False
        if self._primaryBtn is not None and isQtValid(self._primaryBtn):
            self._primaryBtn.hide()
        self._refreshActionsVisibility()

    def setSecondaryAction(
        self,
        text: str,
        callback: Optional[Callable[[], None]] = None,
        icon=None,
    ) -> Optional[PushButton]:
        if not text:
            self.clearSecondaryAction()
            return None
        if self._secondaryBtn is None or not isQtValid(self._secondaryBtn):
            btn = PushButton(text, self._actionsWidget)
            btn.clicked.connect(self._onSecondaryClicked)
            self._secondaryBtn = btn
            idx = 1 if (self._primaryBtn is not None and isQtValid(self._primaryBtn)) else 0
            self._actionsLayout.insertWidget(idx, btn)
        else:
            btn = self._secondaryBtn
            btn.setText(text)
        self._secondaryCallback = callback
        self._hasSecondaryAction = True
        if icon is not None:
            btn.setIcon(icon)
        else:
            btn.setIcon(QIcon())
        btn.setAccessibleName(text)
        btn.show()
        self._refreshActionsVisibility()
        return btn

    def clearSecondaryAction(self):
        self._secondaryCallback = None
        self._hasSecondaryAction = False
        if self._secondaryBtn is not None and isQtValid(self._secondaryBtn):
            self._secondaryBtn.hide()
        self._refreshActionsVisibility()

    def addAction(
        self,
        text: str,
        callback: Optional[Callable[[], None]] = None,
        *,
        primary: bool = False,
        icon=None,
    ) -> QPushButton:
        """Append an action button to support single or multiple actions."""
        btn = PrimaryPushButton(text, self._actionsWidget) if primary else PushButton(text, self._actionsWidget)
        if icon is not None:
            btn.setIcon(icon)
        btn.setAccessibleName(text)
        if callback is not None:
            btn.clicked.connect(callback)
        self._extraButtons.append(btn)
        self._actionsLayout.addWidget(btn)
        btn.show()
        self._refreshActionsVisibility()
        return btn

    def clearActions(self):
        """Remove primary, secondary, and all extra action buttons."""
        self.clearPrimaryAction()
        self.clearSecondaryAction()
        for btn in list(self._extraButtons):
            if isQtValid(btn):
                try:
                    btn.clicked.disconnect()
                except (RuntimeError, TypeError):
                    pass
                self._actionsLayout.removeWidget(btn)
                btn.setParent(None)
                btn.deleteLater()
        self._extraButtons.clear()
        self._refreshActionsVisibility()

    def primaryButton(self) -> Optional[PrimaryPushButton]:
        return self._primaryBtn if (self._hasPrimaryAction and isQtValid(self._primaryBtn)) else None

    def secondaryButton(self) -> Optional[PushButton]:
        return self._secondaryBtn if (self._hasSecondaryAction and isQtValid(self._secondaryBtn)) else None

    def actions(self) -> List[QPushButton]:
        btns: List[QPushButton] = []
        if self._hasPrimaryAction and self._primaryBtn is not None and isQtValid(self._primaryBtn):
            btns.append(self._primaryBtn)
        if self._hasSecondaryAction and self._secondaryBtn is not None and isQtValid(self._secondaryBtn):
            btns.append(self._secondaryBtn)
        for btn in self._extraButtons:
            if isQtValid(btn):
                btns.append(btn)
        return btns

    def firstFocusableAction(self) -> Optional[QPushButton]:
        for btn in self.actions():
            if btn.isEnabled() and btn.isVisibleTo(self):
                return btn
        return None

    def titleLabel(self) -> QLabel:
        return self._titleLabel

    def descriptionLabel(self) -> QLabel:
        return self._descLabel

    # ------------------------------------------------------------------
    # Design tokens sync
    # ------------------------------------------------------------------
    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        self._applyMetrics()
        self._applyColors()
        self.update()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, "_titleLabel"):
            self._onTokensChanged()
        elif event.type() == QEvent.EnabledChange and hasattr(self, "_iconWidget"):
            self._iconWidget.update()

    def _applyMetrics(self):
        pad = designMetric("statePadding", self, 24)
        spacing = designMetric("spacing", self, 8)
        icon_size = designMetric("stateIconSize", self, 48)
        title_size = designMetric("stateTitleFontSize", self, 16)
        desc_size = designMetric("stateDescFontSize", self, 13)
        max_w = designMetric("stateMaxWidth", self, 420)

        self._outerLayout.setContentsMargins(pad, pad, pad, pad)
        self._innerLayout.setSpacing(spacing)
        self._actionsLayout.setSpacing(spacing)
        self._inner.setMaximumWidth(max_w)
        self._iconWidget.setIconSize(icon_size)
        self._titleLabel.setFont(getFont(title_size, QFont.DemiBold))
        self._descLabel.setFont(getFont(desc_size))

    def _applyColors(self):
        t_pal = self._titleLabel.palette()
        t_pal.setColor(self._titleLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self._titleLabel.setPalette(t_pal)

        d_pal = self._descLabel.palette()
        d_pal.setColor(self._descLabel.foregroundRole(), semanticColor(SemanticColor.TEXT_SECONDARY, widget=self))
        self._descLabel.setPalette(d_pal)
        self._iconWidget.update()


def _defaultStateConfigs() -> Dict[ViewState, dict]:
    return {
        ViewState.LOADING: {
            "icon": None,
            "tone": SemanticColor.ACCENT,
            "title": "正在加载...",
            "description": "请稍候，正在获取数据。",
            "primaryText": "",
            "primaryCallback": None,
            "secondaryText": "",
            "secondaryCallback": None,
            "showActions": True,
        },
        ViewState.EMPTY: {
            "icon": FIF.DOCUMENT,
            "tone": SemanticColor.TEXT_SECONDARY,
            "title": "暂无数据",
            "description": "当前没有可显示的内容。",
            "primaryText": "",
            "primaryCallback": None,
            "secondaryText": "",
            "secondaryCallback": None,
            "showActions": True,
        },
        ViewState.ERROR: {
            "icon": FIF.CANCEL,
            "tone": SemanticColor.ERROR,
            "title": "加载失败",
            "description": "发生错误，请稍后重试。",
            "primaryText": "重试",
            "primaryCallback": None,
            "secondaryText": "",
            "secondaryCallback": None,
            "showActions": True,
        },
        ViewState.OFFLINE: {
            "icon": FIF.WIFI,
            "tone": SemanticColor.WARNING,
            "title": "网络已断开",
            "description": "请检查网络连接后重试。",
            "primaryText": "重试",
            "primaryCallback": None,
            "secondaryText": "",
            "secondaryCallback": None,
            "showActions": True,
        },
        ViewState.NO_PERMISSION: {
            "icon": FIF.HIDE,
            "tone": SemanticColor.WARNING,
            "title": "无访问权限",
            "description": "当前账号没有查看此内容的权限。",
            "primaryText": "",
            "primaryCallback": None,
            "secondaryText": "",
            "secondaryCallback": None,
            "showActions": True,
        },
    }


class StateView(QWidget):
    """Multi-state container switching cleanly between content, loading, empty, error, offline, and no-permission."""

    stateChanged = Signal(object)
    retryRequested = Signal()

    def __init__(
        self,
        content: Optional[QWidget] = None,
        state: Union[ViewState, str] = ViewState.CONTENT,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent=parent)
        self._state = ViewState.CONTENT
        self._contentWidget: Optional[QWidget] = None
        self._customLoadingWidget: Optional[QWidget] = None
        self._retryCallback: Optional[Callable[[], None]] = None
        self._configs = _defaultStateConfigs()
        self._opacityEffect: Optional[QGraphicsOpacityEffect] = None
        self._fadeAnimation: Optional[QPropertyAnimation] = None
        self._explicitAccessibleName: Optional[str] = None

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

        self._stack = QStackedWidget(self)
        self._layout.addWidget(self._stack)

        # Page 0: content placeholder
        self._contentPlaceholder = QWidget(self._stack)
        self._stack.addWidget(self._contentPlaceholder)

        # Page 1: reusable status panel (never rebuilt on state change)
        self._statusPage = EmptyState(parent=self._stack)
        self._stack.addWidget(self._statusPage)

        # Default spinner for LOADING state (starts only when visible & motion enabled)
        self._loadingSpinner = IndeterminateProgressRing(self._statusPage, start=False)
        self._loadingSpinner.setFixedSize(40, 40)
        self._loadingSpinner.setStrokeWidth(4)
        self._loadingSpinner.hide()

        if content is not None:
            self.setContentWidget(content)

        designTokens.subscribe(self, self._onTokensChanged)
        self.destroyed.connect(self._cleanup)

        initial = _normalizeState(state)
        self._applyState(initial, emit=False, animate=False, preserveFocus=False)

    # ------------------------------------------------------------------
    # Content & loading widget
    # ------------------------------------------------------------------
    def contentWidget(self) -> Optional[QWidget]:
        return self._contentWidget if isQtValid(self._contentWidget) else None

    def setContentWidget(self, widget: Optional[QWidget]):
        if self._contentWidget is widget:
            return
        if self._contentWidget is not None and isQtValid(self._contentWidget):
            self._stack.removeWidget(self._contentWidget)
            self._contentWidget.setParent(None)
        self._contentWidget = widget
        if widget is not None:
            self._stack.insertWidget(0, widget)
        if self._state == ViewState.CONTENT:
            self._stack.setCurrentWidget(widget if widget is not None else self._contentPlaceholder)

    def setLoadingWidget(self, widget: Optional[QWidget]):
        """Provide a custom loading widget (e.g. Skeleton) instead of the default progress ring."""
        if self._customLoadingWidget is not None and isQtValid(self._customLoadingWidget):
            self._stack.removeWidget(self._customLoadingWidget)
        self._customLoadingWidget = widget
        if widget is not None:
            self._stack.addWidget(widget)
        if self._state == ViewState.LOADING:
            self._applyState(ViewState.LOADING, emit=False, animate=False, preserveFocus=False)

    def statusPanel(self) -> EmptyState:
        return self._statusPage

    # ------------------------------------------------------------------
    # State configuration
    # ------------------------------------------------------------------
    def configureState(
        self,
        state: Union[ViewState, str],
        *,
        icon=_UNSET,
        title=_UNSET,
        description=_UNSET,
        tone=_UNSET,
        primaryText=_UNSET,
        primaryCallback=_UNSET,
        secondaryText=_UNSET,
        secondaryCallback=_UNSET,
        showActions=_UNSET,
    ):
        """Update metadata/actions for a non-content state without rebuilding widgets."""
        st = _normalizeState(state)
        if st == ViewState.CONTENT:
            raise ValueError("Cannot configure metadata for ViewState.CONTENT")
        cfg = self._configs[st]
        if icon is not _UNSET:
            cfg["icon"] = icon
        if title is not _UNSET:
            cfg["title"] = "" if title is None else str(title)
        if description is not _UNSET:
            cfg["description"] = "" if description is None else str(description)
        if tone is not _UNSET:
            cfg["tone"] = tone
        if primaryText is not _UNSET:
            cfg["primaryText"] = "" if primaryText is None else str(primaryText)
        if primaryCallback is not _UNSET:
            cfg["primaryCallback"] = primaryCallback
        if secondaryText is not _UNSET:
            cfg["secondaryText"] = "" if secondaryText is None else str(secondaryText)
        if secondaryCallback is not _UNSET:
            cfg["secondaryCallback"] = secondaryCallback
        if showActions is not _UNSET:
            cfg["showActions"] = bool(showActions)

        if self._state == st:
            self._populateStatusPanel(st)
            self._updateAccessibleName()

    def stateConfig(self, state: Union[ViewState, str]) -> dict:
        st = _normalizeState(state)
        if st == ViewState.CONTENT:
            return {}
        return dict(self._configs[st])

    def setRetryCallback(self, callback: Optional[Callable[[], None]]):
        """Set default retry handler invoked by ERROR and OFFLINE primary actions."""
        self._retryCallback = callback
        if self._state in (ViewState.ERROR, ViewState.OFFLINE):
            self._populateStatusPanel(self._state)

    def setStateActionsVisible(self, state: Union[ViewState, str], visible: bool):
        st = _normalizeState(state)
        if st == ViewState.CONTENT:
            return
        self._configs[st]["showActions"] = bool(visible)
        if self._state == st:
            self._statusPage.setActionsVisible(bool(visible))

    def clearStateActions(self, state: Union[ViewState, str]):
        st = _normalizeState(state)
        if st == ViewState.CONTENT:
            return
        cfg = self._configs[st]
        cfg["primaryText"] = ""
        cfg["primaryCallback"] = None
        cfg["secondaryText"] = ""
        cfg["secondaryCallback"] = None
        if self._state == st:
            self._statusPage.clearActions()

    # ------------------------------------------------------------------
    # State switching
    # ------------------------------------------------------------------
    def state(self) -> ViewState:
        return self._state

    def setState(
        self,
        state: Union[ViewState, str],
        *,
        title=_UNSET,
        description=_UNSET,
        icon=_UNSET,
        animate: Optional[bool] = None,
    ):
        """Switch view state at runtime without rebuilding widgets."""
        st = _normalizeState(state)
        if st != ViewState.CONTENT:
            if title is not _UNSET or description is not _UNSET or icon is not _UNSET:
                self.configureState(st, title=title, description=description, icon=icon)
        changed = st != self._state
        self._applyState(st, emit=changed, animate=animate, preserveFocus=True)

    def isTransitionAnimating(self) -> bool:
        return (
            self._fadeAnimation is not None
            and isQtValid(self._fadeAnimation)
            and self._fadeAnimation.state() == QAbstractAnimation.Running
        )

    def _handleRetry(self):
        if self._retryCallback is not None:
            self._retryCallback()
        self.retryRequested.emit()

    def _populateStatusPanel(self, state: ViewState):
        cfg = self._configs[state]
        self._statusPage.setStateTone(cfg.get("tone"))
        if state == ViewState.LOADING:
            icon = cfg["icon"] if cfg["icon"] is not None else self._loadingSpinner
            if icon is self._loadingSpinner:
                icon_size = max(24, int(designMetric("stateIconSize", self, 48) * 0.8))
                self._loadingSpinner.setFixedSize(icon_size, icon_size)
                self._syncLoadingSpinner()
            else:
                self._loadingSpinner.stop()
            self._statusPage.setIcon(icon)
        else:
            self._loadingSpinner.stop()
            self._statusPage.setIcon(cfg["icon"])

        self._statusPage.setTitle(cfg["title"])
        self._statusPage.setDescription(cfg["description"])

        primary_text = cfg["primaryText"]
        primary_cb = cfg["primaryCallback"]
        if primary_text:
            if primary_cb is not None:
                cb = primary_cb
            elif state in (ViewState.ERROR, ViewState.OFFLINE):
                cb = self._handleRetry
            else:
                cb = None
            self._statusPage.setPrimaryAction(primary_text, cb)
        else:
            self._statusPage.clearPrimaryAction()

        secondary_text = cfg["secondaryText"]
        secondary_cb = cfg["secondaryCallback"]
        if secondary_text:
            self._statusPage.setSecondaryAction(secondary_text, secondary_cb)
        else:
            self._statusPage.clearSecondaryAction()

        self._statusPage.setActionsVisible(cfg["showActions"])

    def _hasInternalFocus(self) -> bool:
        fw = QApplication.focusWidget()
        if fw is None or not isQtValid(fw):
            return False
        return fw is self or self.isAncestorOf(fw)

    def _restoreFocusAfterSwitch(self, state: ViewState):
        if state == ViewState.CONTENT:
            target = self.contentWidget()
            if target is not None and target.isEnabled():
                if target.focusPolicy() != Qt.NoFocus:
                    target.setFocus(Qt.OtherFocusReason)
                    return
                for child in target.findChildren(QWidget):
                    if child.isEnabled() and child.isVisibleTo(target) and child.focusPolicy() != Qt.NoFocus:
                        child.setFocus(Qt.OtherFocusReason)
                        return
        elif state == ViewState.LOADING and self._customLoadingWidget is not None:
            return
        else:
            btn = self._statusPage.firstFocusableAction()
            if btn is not None:
                btn.setFocus(Qt.OtherFocusReason)

    def _applyState(
        self,
        state: ViewState,
        *,
        emit: bool,
        animate: Optional[bool],
        preserveFocus: bool,
    ):
        had_focus = preserveFocus and self._hasInternalFocus()
        self._stopFadeAnimation()
        self._state = state

        if state == ViewState.CONTENT:
            self._loadingSpinner.stop()
            target = self.contentWidget() or self._contentPlaceholder
        elif state == ViewState.LOADING and self._customLoadingWidget is not None and isQtValid(self._customLoadingWidget):
            self._loadingSpinner.stop()
            target = self._customLoadingWidget
        else:
            self._populateStatusPanel(state)
            target = self._statusPage

        self._stack.setCurrentWidget(target)
        self._updateAccessibleName()

        duration = motionDuration(MotionToken.PAGE, self)
        use_anim = (
            (animate if animate is not None else True)
            and not widgetReducedMotion(self)
            and duration > 0
            and self.isVisible()
            and emit
        )
        if use_anim:
            self._startFadeAnimation(target, duration)
        else:
            self._ensureOpacityFinal(target)

        if had_focus:
            self._restoreFocusAfterSwitch(state)

        if emit:
            self.stateChanged.emit(state)

    def _ensureOpacityFinal(self, widget: QWidget):
        if self._opacityEffect is not None and isQtValid(self._opacityEffect):
            self._opacityEffect.setOpacity(1.0)
        if widget is not None and isQtValid(widget):
            if widget.graphicsEffect() is not None and widget.graphicsEffect() is self._opacityEffect:
                widget.setGraphicsEffect(None)
                self._opacityEffect = None

    def _startFadeAnimation(self, target: QWidget, duration: int):
        if not isQtValid(target):
            return
        if self._opacityEffect is not None and isQtValid(self._opacityEffect):
            self._opacityEffect = None
        effect = QGraphicsOpacityEffect(target)
        effect.setOpacity(0.0)
        target.setGraphicsEffect(effect)
        self._opacityEffect = effect

        if self._fadeAnimation is None or not isQtValid(self._fadeAnimation):
            self._fadeAnimation = QPropertyAnimation(effect, b"opacity", self)
            self._fadeAnimation.finished.connect(self._onFadeFinished)
        else:
            self._fadeAnimation.setTargetObject(effect)

        self._fadeAnimation.setDuration(duration)
        self._fadeAnimation.setStartValue(0.0)
        self._fadeAnimation.setEndValue(1.0)
        self._fadeAnimation.start()

    def _onFadeFinished(self):
        if not isQtValid(self):
            return
        cur = self._stack.currentWidget() if isQtValid(self._stack) else None
        if cur is not None:
            self._ensureOpacityFinal(cur)

    def _stopFadeAnimation(self):
        if self._fadeAnimation is not None and isQtValid(self._fadeAnimation):
            if self._fadeAnimation.state() != QAbstractAnimation.Stopped:
                self._fadeAnimation.stop()
        cur = self._stack.currentWidget() if isQtValid(self._stack) else None
        if cur is not None:
            self._ensureOpacityFinal(cur)

    # ------------------------------------------------------------------
    # Accessibility & lifecycle
    # ------------------------------------------------------------------
    def setAccessibleName(self, name: str):
        self._explicitAccessibleName = name if name else None
        if self._explicitAccessibleName is not None:
            super().setAccessibleName(self._explicitAccessibleName)
        else:
            self._updateAccessibleName()

    def _updateAccessibleName(self):
        if self._explicitAccessibleName is not None:
            return
        label = _STATE_LABELS[self._state]
        if self._state != ViewState.CONTENT:
            title = self._configs[self._state].get("title", "")
            super().setAccessibleName(f"{label}：{title}" if title else label)
        else:
            super().setAccessibleName(label)

    def _syncLoadingSpinner(self):
        if not isQtValid(self._loadingSpinner):
            return
        should_spin = (
            self._state == ViewState.LOADING
            and self._customLoadingWidget is None
            and self._configs[ViewState.LOADING]["icon"] is None
            and self.isVisible()
            and not widgetReducedMotion(self)
            and motionDuration(MotionToken.PAGE, self) > 0
        )
        if should_spin:
            if self._loadingSpinner.aniGroup.state() != QAbstractAnimation.Running:
                self._loadingSpinner.start()
        else:
            self._loadingSpinner.stop()
            if self._state == ViewState.LOADING and self._configs[ViewState.LOADING]["icon"] is None:
                # Show calm static partial ring when reduced motion is active
                self._loadingSpinner.startAngle = 90
                self._loadingSpinner.spanAngle = 220

    def _onTokensChanged(self):
        if not isQtValid(self):
            return
        if widgetReducedMotion(self) or motionDuration(MotionToken.PAGE, self) <= 0:
            self._stopFadeAnimation()
        if hasattr(self, "_statusPage") and isQtValid(self._statusPage):
            self._statusPage._onTokensChanged()
        if self._state == ViewState.LOADING and self._customLoadingWidget is None and isQtValid(self._loadingSpinner):
            icon_size = max(24, int(designMetric("stateIconSize", self, 48) * 0.8))
            self._loadingSpinner.setFixedSize(icon_size, icon_size)
            self._syncLoadingSpinner()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ParentChange and hasattr(self, "_stack"):
            self._onTokensChanged()
            designTokens._dispatch(scope=self)

    def _cleanup(self, _obj=None):
        designTokens.unsubscribe(self)
        self._stopFadeAnimation()
        if isQtValid(self._loadingSpinner):
            self._loadingSpinner.stop()
        self._retryCallback = None

    def hideEvent(self, event):
        self._stopFadeAnimation()
        if isQtValid(self._loadingSpinner):
            self._loadingSpinner.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._syncLoadingSpinner()
