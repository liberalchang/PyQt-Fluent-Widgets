# coding:utf-8
"""Interactive M13 visual state specimens & 7-action contextual motion preview.

Supports both standalone StateSpecimenPanel (backwards-compatible with M13 tests)
and the Theme Designer's live business-page + contextual motion/overlay previews.
"""

from typing import Callable, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme
from ...common.design_tokens import (
    MOTION_DURATIONS,
    MaterialMode,
    MotionToken,
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    motionDuration,
    semanticColor,
)
from ...common.theme_a11y import (
    audit_theme_contrast,
    dpi_scale_snapshot,
    resolve_effective_material,
)
from ...common.theme_qss_adapter import ThemeQssAdapter, build_design_system_qss
from ..widgets.scroll_area import ScrollArea
from ..widgets.scroll_bar import SmoothScrollDelegate
from .catalog import MATERIAL_LABELS, MOTION_LABELS, material_mode_label
from .material_bridge import get_surface_color


def _preview_font(size_px: int, widget: Optional[QWidget], *, bold: bool = False) -> QFont:
    """Build a QFont using the widget's resolved local/global font family stack."""
    f = QFont()
    f.setFamilies(designTokens.resolveFontFamilies(widget))
    f.setPointSizeF(max(1.0, float(size_px) * 72.0 / 96.0))
    f.setBold(bold)
    return f


def _lerp_color(c1: QColor, c2: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    r = int(round(c1.red() + (c2.red() - c1.red()) * t))
    g = int(round(c1.green() + (c2.green() - c1.green()) * t))
    b = int(round(c1.blue() + (c2.blue() - c1.blue()) * t))
    a = int(round(c1.alpha() + (c2.alpha() - c1.alpha()) * t))
    return QColor(r, g, b, a)


class MotionContextPreview(QFrame):
    """Dedicated single-shot preview bound strictly to the selected MotionToken."""

    disableReducedMotionRequested = Signal()
    playbackCompleted = Signal(str, int)  # (token.name, run_count)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("M13MotionContextPreview")
        self.setProperty("m13Role", "surface")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._token: MotionToken = MotionToken.PRESS
        self._base_ms: int = MOTION_DURATIONS[MotionToken.PRESS]
        self._draft_ms: int = MOTION_DURATIONS[MotionToken.PRESS]
        self._theme: Theme = Theme.LIGHT
        self._anim: Optional[QVariantAnimation] = None
        self._runs: int = 0
        self._toggle_state: bool = False
        self._callback: Optional[Callable[[], None]] = None
        self._cleaned: bool = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        self.hintLabel = QLabel("", self)
        self.hintLabel.setWordWrap(True)
        root.addWidget(self.hintLabel)

        # Stage holding dedicated widget for each of the 7 MotionTokens
        self.stage = QFrame(self)
        self.stage.setObjectName("M13MotionStage")
        self.stage.setMinimumHeight(108)
        self.stage.setStyleSheet(
            "QFrame#M13MotionStage { border: 1px dashed rgba(128,128,128,0.4); border-radius: 6px; }"
        )
        stage_l = QVBoxLayout(self.stage)
        stage_l.setContentsMargins(14, 12, 14, 12)

        self.stageStack = QStackedWidget(self.stage)
        stage_l.addWidget(self.stageStack, 1)

        # 0: PRESS
        self._press_page = QWidget(self.stageStack)
        pl = QHBoxLayout(self._press_page)
        pl.addStretch(1)
        self.pressDemoBtn = QPushButton("保存修改", self._press_page)
        self.pressDemoBtn.setMinimumSize(140, 40)
        self.pressDemoBtn.setAccessibleName("按下反馈示例按钮")
        self.pressDemoBtn.setCursor(Qt.PointingHandCursor)
        self.pressDemoBtn.pressed.connect(lambda: self.play())
        pl.addWidget(self.pressDemoBtn)
        pl.addStretch(1)
        self.stageStack.addWidget(self._press_page)

        # 1: HOVER
        self._hover_page = QWidget(self.stageStack)
        hl = QHBoxLayout(self._hover_page)
        hl.addStretch(1)
        self.hoverDemoBtn = QPushButton("移入查看高亮", self._hover_page)
        self.hoverDemoBtn.setMinimumSize(160, 40)
        self.hoverDemoBtn.setAccessibleName("鼠标悬停示例按钮")
        self.hoverDemoBtn.setCursor(Qt.PointingHandCursor)
        hl.addWidget(self.hoverDemoBtn)
        hl.addStretch(1)
        self.stageStack.addWidget(self._hover_page)

        # 2: INDICATOR
        self._indicator_page = QWidget(self.stageStack)
        il = QVBoxLayout(self._indicator_page)
        il.setAlignment(Qt.AlignCenter)
        tab_box = QWidget(self._indicator_page)
        tab_box.setFixedSize(260, 44)
        self._tab_row = QWidget(tab_box)
        self._tab_row.setGeometry(0, 0, 260, 36)
        trl = QHBoxLayout(self._tab_row)
        trl.setContentsMargins(0, 0, 0, 0)
        self._ind_tab1 = QPushButton("全部项目", self._tab_row)
        self._ind_tab1.setFlat(True)
        self._ind_tab1.setAccessibleName("指示条示例标签一")
        self._ind_tab1.clicked.connect(lambda: self.play())
        self._ind_tab2 = QPushButton("我的收藏", self._tab_row)
        self._ind_tab2.setFlat(True)
        self._ind_tab2.setAccessibleName("指示条示例标签二")
        self._ind_tab2.clicked.connect(lambda: self.play())
        trl.addWidget(self._ind_tab1, 1)
        trl.addWidget(self._ind_tab2, 1)
        self.indicatorBar = QFrame(tab_box)
        self.indicatorBar.setGeometry(20, 38, 90, 4)
        il.addWidget(tab_box, 0, Qt.AlignCenter)
        self.stageStack.addWidget(self._indicator_page)

        # 3: MENU
        self._menu_page = QWidget(self.stageStack)
        ml = QVBoxLayout(self._menu_page)
        ml.setSpacing(4)
        ml.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.menuTriggerBtn = QPushButton("筛选 ▾", self._menu_page)
        self.menuTriggerBtn.setFixedWidth(160)
        self.menuTriggerBtn.setAccessibleName("菜单展开示例触发按钮")
        self.menuTriggerBtn.clicked.connect(lambda: self.play())
        ml.addWidget(self.menuTriggerBtn, 0, Qt.AlignHCenter)
        self.menuPopup = QFrame(self._menu_page)
        self.menuPopup.setFixedWidth(160)
        self.menuPopup.setMaximumHeight(0)
        mp_l = QVBoxLayout(self.menuPopup)
        mp_l.setContentsMargins(8, 4, 8, 4)
        mp_l.setSpacing(2)
        for txt in ("按更新时间排序", "仅看已同步", "仅看待确认"):
            mp_l.addWidget(QLabel(txt, self.menuPopup))
        ml.addWidget(self.menuPopup, 0, Qt.AlignHCenter)
        self.stageStack.addWidget(self._menu_page)

        # 4: PAGE
        self._page_page = QWidget(self.stageStack)
        pgl = QHBoxLayout(self._page_page)
        self._page_holder = QFrame(self._page_page)
        self._page_holder.setFixedSize(280, 68)
        self._page_a = QLabel("页面 A · 全部项目\n工程方案 A / 已同步", self._page_holder)
        self._page_a.setAlignment(Qt.AlignCenter)
        self._page_a.setGeometry(0, 0, 280, 68)
        self._page_b = QLabel("页面 B · 我的收藏\n工程方案 B / 待确认", self._page_holder)
        self._page_b.setAlignment(Qt.AlignCenter)
        self._page_b.setGeometry(280, 0, 280, 68)
        pgl.addWidget(self._page_holder, 0, Qt.AlignCenter)
        self.stageStack.addWidget(self._page_page)

        # 5: DRAWER
        self._drawer_page = QWidget(self.stageStack)
        dwl = QHBoxLayout(self._drawer_page)
        self._drawer_holder = QFrame(self._drawer_page)
        self._drawer_holder.setFixedSize(300, 72)
        bg_lbl = QLabel("主内容区", self._drawer_holder)
        bg_lbl.setGeometry(10, 18, 120, 36)
        self.drawerPanel = QFrame(self._drawer_holder)
        self.drawerPanel.setGeometry(300, 4, 150, 64)
        dp_l = QVBoxLayout(self.drawerPanel)
        dp_l.setContentsMargins(10, 6, 10, 6)
        dp_l.addWidget(QLabel("详情抽屉", self.drawerPanel))
        dp_l.addWidget(QLabel("状态：已同步", self.drawerPanel))
        dwl.addWidget(self._drawer_holder, 0, Qt.AlignCenter)
        self.stageStack.addWidget(self._drawer_page)

        # 6: SKELETON
        self._skeleton_page = QWidget(self.stageStack)
        skl = QVBoxLayout(self._skeleton_page)
        skl.setAlignment(Qt.AlignCenter)
        skl.setSpacing(8)
        self._skeleton_bars = []
        self._skeleton_effects = []
        for width in (260, 210, 180):
            bar = QFrame(self._skeleton_page)
            bar.setFixedSize(width, 14)
            eff = QGraphicsOpacityEffect(bar)
            eff.setOpacity(0.85)
            bar.setGraphicsEffect(eff)
            skl.addWidget(bar, 0, Qt.AlignHCenter)
            self._skeleton_bars.append(bar)
            self._skeleton_effects.append(eff)
        self.stageStack.addWidget(self._skeleton_page)

        root.addWidget(self.stage)

        # Controls row: Play button + duration readout
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        self.playBtn = QPushButton("播放按下反馈", self)
        self.playBtn.setAccessibleName("播放当前选中的动效")
        self.playBtn.clicked.connect(lambda: self.play())
        ctrl.addWidget(self.playBtn)

        self.schematicBadge = QLabel("时长示意", self)
        self.schematicBadge.setProperty("m13Status", "info")
        self.schematicBadge.setToolTip("当前控件未直接绑定原生动画，此处按选中动作时长进行等比示意")
        self.schematicBadge.setAccessibleName("时长示意标记")
        ctrl.addWidget(self.schematicBadge)

        ctrl.addStretch(1)
        self.durationReadout = QLabel("", self)
        self.durationReadout.setProperty("m13Role", "secondary")
        self.durationReadout.setWordWrap(False)
        self.durationReadout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        ctrl.addWidget(self.durationReadout)
        root.addLayout(ctrl)

        # Reduced-motion notice banner with one-click disable button
        self.reducedBanner = QFrame(self)
        self.reducedBanner.setStyleSheet(
            "background: rgba(154, 103, 0, 0.14); border: 1px solid rgba(154, 103, 0, 0.5); border-radius: 6px;"
        )
        rb_l = QHBoxLayout(self.reducedBanner)
        rb_l.setContentsMargins(10, 6, 10, 6)
        self.reducedMsgLabel = QLabel("", self.reducedBanner)
        self.reducedMsgLabel.setWordWrap(True)
        self.reducedMsgLabel.setStyleSheet("border: none; background: transparent;")
        rb_l.addWidget(self.reducedMsgLabel, 1)
        self.disableReducedBtn = QPushButton("关闭减少动效", self.reducedBanner)
        self.disableReducedBtn.setAccessibleName("关闭减少动效以恢复动画播放")
        self.disableReducedBtn.clicked.connect(self.disableReducedMotionRequested.emit)
        rb_l.addWidget(self.disableReducedBtn)
        self.reducedBanner.hide()
        root.addWidget(self.reducedBanner)

        self.statusLabel = QLabel("", self)
        self.statusLabel.setProperty("m13Role", "secondary")
        self.statusLabel.setWordWrap(True)
        root.addWidget(self.statusLabel)

        self._apply_stage_styles(0.0)
        self.setToken(
            MotionToken.PRESS,
            baseMs=MOTION_DURATIONS[MotionToken.PRESS],
            draftMs=MOTION_DURATIONS[MotionToken.PRESS],
        )

    def _token_index(self, tok: MotionToken) -> int:
        return [
            MotionToken.PRESS,
            MotionToken.HOVER,
            MotionToken.INDICATOR,
            MotionToken.MENU,
            MotionToken.PAGE,
            MotionToken.DRAWER,
            MotionToken.SKELETON,
        ].index(tok)

    def setThemeOverride(self, theme: Theme) -> None:
        self._theme = theme
        self._apply_stage_styles(1.0 if self._toggle_state else 0.0)

    def setToken(self, token: MotionToken, *, baseMs: int, draftMs: int) -> None:
        if token != self._token:
            self.stopAnimation()
            self._toggle_state = False
        self._token = token
        self._base_ms = int(baseMs)
        self._draft_ms = int(draftMs)
        zh, _desc, play_hint = MOTION_LABELS[token]
        self.hintLabel.setText(f"试着点击「播放{zh}」，观察：{play_hint}")
        self.playBtn.setText(f"播放{zh}")
        self.playBtn.setAccessibleName(f"播放{zh}")
        self.stageStack.setCurrentIndex(self._token_index(token))
        self.refreshReadout()
        self._apply_stage_styles(1.0 if self._toggle_state else 0.0)

    def refreshReadout(self) -> None:
        reduced = designTokens.resolveReducedMotion(self)
        eff = 0 if reduced else self._draft_ms
        self.durationReadout.setText(f"当前时长 {eff} ms   ·   原时长 {self._base_ms} ms")
        if reduced:
            self.reducedMsgLabel.setText(
                f"已开启减少动效，实际时长为 0 ms。关闭后恢复为 {self._draft_ms} ms"
            )
            self.reducedBanner.show()
            self.statusLabel.setText("已暂停（减少动效开启）")
        elif self._draft_ms == 0:
            self.reducedBanner.hide()
            self.statusLabel.setText("已设为立即完成（0 ms）")
        else:
            self.reducedBanner.hide()
            if not self._anim:
                self.statusLabel.setText(f"将按 {self._draft_ms} ms 播放一次")

    def effectiveDuration(self) -> int:
        return motionDuration(self._token, self)

    def stopAnimation(self) -> None:
        if self._anim is not None:
            try:
                self._anim.stop()
                self._anim.valueChanged.disconnect()
                self._anim.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            self._anim.deleteLater()
            self._anim = None
        self._callback = None

    def play(self, on_finished: Optional[Callable[[], None]] = None) -> int:
        """Play the currently selected motion token once; restarts cleanly on repeated clicks."""
        self.stopAnimation()
        self._callback = on_finished
        self._toggle_state = not self._toggle_state
        dur = self.effectiveDuration()
        self.refreshReadout()

        if dur <= 0:
            self._apply_stage_styles(1.0 if self._toggle_state else 0.0)
            self._finish_play(0)
            return 0

        anim = QVariantAnimation(self)
        anim.setDuration(dur)
        if self._token == MotionToken.SKELETON:
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setKeyValueAt(0.5, 1.0)
            anim.setKeyValueAt(1.0, 0.0)
        else:
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.valueChanged.connect(lambda v: self._apply_stage_styles(float(v)))
        anim.finished.connect(lambda d=dur: self._finish_play(d))
        self._anim = anim
        zh = MOTION_LABELS[self._token][0]
        self.statusLabel.setText(f"正在播放{zh}（{dur} ms）…")
        anim.start()
        return dur

    def _finish_play(self, dur: int) -> None:
        self._runs += 1
        cb = self._callback
        self._callback = None
        if self._anim is not None:
            self._anim.deleteLater()
            self._anim = None
        zh = MOTION_LABELS[self._token][0]
        reduced = designTokens.resolveReducedMotion(self)
        if reduced:
            self.statusLabel.setText(f"已暂停 · 实际时长 0 ms（第 #{self._runs} 次）")
        elif dur == 0:
            self.statusLabel.setText(f"已设为立即完成（0 ms，第 #{self._runs} 次）")
        else:
            self.statusLabel.setText(f"已完成{zh}（{dur} ms，第 #{self._runs} 次）")
        self.playbackCompleted.emit(self._token.name, self._runs)
        if cb is not None:
            cb()

    def _apply_stage_styles(self, t: float) -> None:
        accent = semanticColor(SemanticColor.ACCENT, self._theme, self)
        pressed = semanticColor(SemanticColor.ACCENT_PRESSED, self._theme, self)
        on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, self._theme, self)
        surface = semanticColor(SemanticColor.BG_SURFACE, self._theme, self)
        hover = semanticColor(SemanticColor.BG_HOVER, self._theme, self)
        elevated = semanticColor(SemanticColor.BG_ELEVATED, self._theme, self)
        border = semanticColor(SemanticColor.BORDER_DEFAULT, self._theme, self)
        fg = semanticColor(SemanticColor.TEXT_PRIMARY, self._theme, self)
        radius = int(designMetric("controlRadius", self, 4))
        overlay_r = int(designMetric("overlayRadius", self, 8))

        tok = self._token
        if tok == MotionToken.PRESS:
            cur_bg = _lerp_color(accent, pressed, t)
            self.pressDemoBtn.setStyleSheet(
                f"QPushButton {{ background-color: {colorToQss(cur_bg)}; color: {colorToQss(on_accent)}; "
                f"border: none; border-radius: {radius}px; font-weight: 600; }}"
            )
        elif tok == MotionToken.HOVER:
            cur_bg = _lerp_color(surface, _lerp_color(hover, accent, 0.25), t)
            self.hoverDemoBtn.setStyleSheet(
                f"QPushButton {{ background-color: {colorToQss(cur_bg)}; color: {colorToQss(fg)}; "
                f"border: 1px solid {colorToQss(border)}; border-radius: {radius}px; font-weight: 500; }}"
            )
        elif tok == MotionToken.INDICATOR:
            x = int(round(20 + (150 - 20) * (t if self._toggle_state else 1.0 - t)))
            ind_h = max(2, int(designMetric("navIndicatorHeight", self, 3)))
            self.indicatorBar.setGeometry(x, 38, 90, ind_h)
            self.indicatorBar.setStyleSheet(
                f"background-color: {colorToQss(accent)}; border-radius: {max(1, ind_h // 2)}px;"
            )
        elif tok == MotionToken.MENU:
            h = int(round(70 * t))
            self.menuPopup.setMaximumHeight(h)
            self.menuPopup.setMinimumHeight(h)
            self.menuPopup.setStyleSheet(
                f"background-color: {colorToQss(elevated)}; color: {colorToQss(fg)}; "
                f"border: 1px solid {colorToQss(border)}; border-radius: {overlay_r}px;"
            )
        elif tok == MotionToken.PAGE:
            shift = int(round(280 * t))
            if self._toggle_state:
                self._page_a.setGeometry(-shift, 0, 280, 68)
                self._page_b.setGeometry(280 - shift, 0, 280, 68)
            else:
                self._page_b.setGeometry(-shift, 0, 280, 68)
                self._page_a.setGeometry(280 - shift, 0, 280, 68)
            self._page_a.setStyleSheet(
                f"background: {colorToQss(surface)}; color: {colorToQss(fg)}; border: 1px solid {colorToQss(border)}; border-radius: {radius}px;"
            )
            self._page_b.setStyleSheet(
                f"background: {colorToQss(elevated)}; color: {colorToQss(accent)}; border: 1px solid {colorToQss(accent)}; border-radius: {radius}px;"
            )
        elif tok == MotionToken.DRAWER:
            pos = int(round(300 - 154 * t))
            self.drawerPanel.setGeometry(pos, 4, 150, 64)
            self.drawerPanel.setStyleSheet(
                f"background: {colorToQss(elevated)}; color: {colorToQss(fg)}; "
                f"border-left: 2px solid {colorToQss(accent)}; border-top: 1px solid {colorToQss(border)}; "
                f"border-bottom: 1px solid {colorToQss(border)};"
            )
        elif tok == MotionToken.SKELETON:
            op = 0.28 + 0.62 * t
            bar_color = colorToQss(border)
            for bar, eff in zip(self._skeleton_bars, self._skeleton_effects):
                bar.setStyleSheet(f"background: {bar_color}; border-radius: 5px;")
                eff.setOpacity(op)

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self.stopAnimation()


class StateSpecimenPanel(ScrollArea):
    """Interactive specimen showcasing the M13 business example page & visual states.

    Backwards compatible with M13 tests:
    - Standalone instantiation keeps initial inline error active (defaultExampleState="error").
    - Theme Designer embeds it with defaultExampleState="normal" and showTechnicalHeader=False.
    """

    motionCompleted = Signal(int)
    disableReducedMotionRequested = Signal()

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        themeOverride: Theme = Theme.AUTO,
        defaultExampleState: Optional[str] = None,
        showTechnicalHeader: bool = True,
    ):
        super().__init__(parent)
        self.setObjectName("M13StateSpecimenPanel")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        self._theme_override = themeOverride
        self._default_state = defaultExampleState if defaultExampleState is not None else "error"
        self._example_state = self._default_state
        self._show_tech_header = showTechnicalHeader
        self._host_backdrop_translucent = False
        self._motion_runs = 0
        self._motion_callback: Optional[Callable[[], None]] = None
        self._motion_anim: Optional[QPropertyAnimation] = None
        self._motion_target_right = True
        self._active_motion_token: MotionToken = MotionToken.PAGE
        self._cleaned = False
        self._highlight_timer: Optional[QTimer] = None
        self._highlighted_widget: Optional[QWidget] = None

        self.canvas = QWidget(self)
        self.canvas.setObjectName("M13SpecimenCanvas")
        self.canvas.setProperty("m13Role", "base")
        self.canvas.setAttribute(Qt.WA_StyledBackground, True)
        self.setWidget(self.canvas)

        root = QVBoxLayout(self.canvas)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # ---- Contextual banner (component-only / overlay sample / material note) ----
        self.contextBanner = QFrame(self.canvas)
        self.contextBanner.setObjectName("M13ContextBanner")
        self.contextBanner.setStyleSheet(
            "QFrame#M13ContextBanner { background: rgba(0,120,212,0.10); border: 1px solid rgba(0,120,212,0.35); border-radius: 6px; }"
        )
        cb_l = QHBoxLayout(self.contextBanner)
        cb_l.setContentsMargins(10, 6, 10, 6)
        self.contextBannerLabel = QLabel("", self.contextBanner)
        self.contextBannerLabel.setWordWrap(True)
        self.contextBannerLabel.setStyleSheet("border: none; background: transparent;")
        cb_l.addWidget(self.contextBannerLabel, 1)
        self.contextBanner.hide()
        root.addWidget(self.contextBanner)

        # ---- Contextual motion preview (shown when user selects motion tab/item) ----
        self.motionContextPreview = MotionContextPreview(self.canvas)
        self.motionContextPreview.disableReducedMotionRequested.connect(self.disableReducedMotionRequested.emit)
        self.motionContextPreview.hide()
        root.addWidget(self.motionContextPreview)

        # ---- Optional technical header (kept for standalone mode) ----
        self.surfaceCard = QFrame(self.canvas)
        self.surfaceCard.setProperty("m13Role", "surface")
        self.surfaceCard.setAttribute(Qt.WA_StyledBackground, True)
        sc_layout = QVBoxLayout(self.surfaceCard)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(6)

        hdr_row = QHBoxLayout()
        self.titleLabel = QLabel("标准状态样例 · M13 视觉契约", self.surfaceCard)
        hdr_row.addWidget(self.titleLabel)
        hdr_row.addStretch(1)
        self.materialLabel = QLabel("", self.surfaceCard)
        self.materialLabel.setProperty("m13Status", "info")
        self.materialLabel.setAccessibleName("当前材质模式")
        hdr_row.addWidget(self.materialLabel)
        sc_layout.addLayout(hdr_row)

        self.contrastSummaryLabel = QLabel("", self.surfaceCard)
        self.contrastSummaryLabel.setProperty("m13Role", "secondary")
        self.contrastSummaryLabel.setWordWrap(True)
        sc_layout.addWidget(self.contrastSummaryLabel)

        self.dpiSummaryLabel = QLabel("", self.surfaceCard)
        self.dpiSummaryLabel.setProperty("m13Role", "secondary")
        sc_layout.addWidget(self.dpiSummaryLabel)

        layer_row = QHBoxLayout()
        layer_row.setSpacing(8)
        for role, text in (
            ("base", "BG_BASE 页面"),
            ("alt", "BG_ALT 侧栏"),
            ("surface", "BG_SURFACE 卡片"),
            ("elevated", "BG_ELEVATED 浮层"),
        ):
            box = QFrame(self.surfaceCard)
            box.setProperty("m13Role", role)
            box.setAttribute(Qt.WA_StyledBackground, True)
            bl = QVBoxLayout(box)
            bl.setContentsMargins(8, 6, 8, 6)
            lbl = QLabel(text, box)
            lbl.setAlignment(Qt.AlignCenter)
            bl.addWidget(lbl)
            layer_row.addWidget(box, 1)
        sc_layout.addLayout(layer_row)
        self.surfaceCard.setVisible(self._show_tech_header)
        root.addWidget(self.surfaceCard)

        # ---- Main Business Example Page: 预览示例 · 项目管理（仅演示） ----
        self.businessCard = QFrame(self.canvas)
        self.businessCard.setObjectName("M13BusinessCard")
        self.businessCard.setProperty("m13Role", "surface")
        self.businessCard.setAttribute(Qt.WA_StyledBackground, True)
        bc_l = QVBoxLayout(self.businessCard)
        bc_l.setContentsMargins(14, 10, 14, 10)
        bc_l.setSpacing(7)

        # Header row: title + demo badge + primary create button
        page_hdr = QHBoxLayout()
        page_hdr.setSpacing(8)
        self.bizTitleLabel = QLabel("预览示例 · 项目管理", self.businessCard)
        page_hdr.addWidget(self.bizTitleLabel)
        self.bizDemoBadge = QLabel("仅演示", self.businessCard)
        self.bizDemoBadge.setProperty("m13Status", "info")
        self.bizDemoBadge.setToolTip("模拟示例页面：所有数据均为假数据，仅用于预览主题效果")
        self.bizDemoBadge.setAccessibleName("仅用于演示主题效果")
        page_hdr.addWidget(self.bizDemoBadge)
        page_hdr.addStretch(1)
        self.bizCreateBtn = QPushButton("＋ 新建", self.businessCard)
        self.bizCreateBtn.setAccessibleName("示例新建项目按钮（仅演示）")
        self.bizCreateBtn.setToolTip("仅演示主按钮样式，不会创建真实项目或写入文件")
        self.bizCreateBtn.setProperty("m13AccentBtn", True)
        self.bizCreateBtn.clicked.connect(lambda: self._show_demo_toast("演示操作：新建项目（不会写入文件）"))
        page_hdr.addWidget(self.bizCreateBtn)
        bc_l.addLayout(page_hdr)

        self.bizDemoNoticeLabel = QLabel(
            "以下为模拟示例界面（假数据），仅用于实时预览主题效果；按钮与表格不会读写你的项目或文件。",
            self.businessCard,
        )
        self.bizDemoNoticeLabel.setWordWrap(True)
        self.bizDemoNoticeLabel.setProperty("m13Role", "secondary")
        bc_l.addWidget(self.bizDemoNoticeLabel)

        # Navigation tabs
        self.navCard = QFrame(self.businessCard)
        self.navCard.setProperty("m13Role", "alt")
        nav_l = QHBoxLayout(self.navCard)
        nav_l.setContentsMargins(6, 4, 6, 4)
        nav_l.setSpacing(6)
        self.navButtons = []
        for label, checked, enabled in (
            ("全部项目", True, True),
            ("我的收藏", False, True),
            ("已归档", False, True),
            ("受限模块", False, False),
        ):
            btn = QPushButton(label, self.navCard)
            btn.setCheckable(True)
            btn.setChecked(checked)
            btn.setEnabled(enabled)
            btn.setProperty("m13NavItem", True)
            btn.setAccessibleName(label)
            if enabled:
                btn.clicked.connect(lambda _c=False, b=btn: self._select_nav_button(b))
            nav_l.addWidget(btn)
            self.navButtons.append(btn)
        nav_l.addStretch(1)
        bc_l.addWidget(self.navCard)

        # Search + filter + command bar row
        self.cmdCard = QWidget(self.businessCard)
        cmd_l = QHBoxLayout(self.cmdCard)
        cmd_l.setContentsMargins(0, 0, 0, 0)
        cmd_l.setSpacing(8)
        self.bizSearchEdit = QLineEdit(self.cmdCard)
        self.bizSearchEdit.setPlaceholderText("搜索项目…")
        self.bizSearchEdit.setProperty("m13Field", True)
        self.bizSearchEdit.setAccessibleName("示例搜索项目输入框")
        cmd_l.addWidget(self.bizSearchEdit, 1)

        self.commandBarFrame = QFrame(self.cmdCard)
        self.commandBarFrame.setProperty("m13Role", "commandBar")
        cbf_l = QHBoxLayout(self.commandBarFrame)
        cbf_l.setContentsMargins(4, 2, 4, 2)
        cbf_l.setSpacing(4)
        self.cmdButtons = []
        for label, checkable, enabled in (
            ("筛选", False, True),
            ("导出", False, True),
            ("锁定", True, True),
            ("删除", False, False),
        ):
            tb = QToolButton(self.commandBarFrame)
            tb.setText(label)
            tb.setCheckable(checkable)
            tb.setEnabled(enabled)
            tb.setProperty("m13CmdBtn", True)
            tb.setToolTip(f"示例「{label}」按钮：仅演示命令栏外观，不会修改数据")
            tb.setAccessibleName(f"示例命令：{label}")
            cbf_l.addWidget(tb)
            self.cmdButtons.append(tb)
        cmd_l.addWidget(self.commandBarFrame)
        bc_l.addWidget(self.cmdCard)

        # Data grid
        self.gridCard = QWidget(self.businessCard)
        gl = QVBoxLayout(self.gridCard)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(6)
        self.dataGrid = QTableWidget(4, 4, self.gridCard)
        self._grid_scroll_delegate = SmoothScrollDelegate(self.dataGrid)
        self.dataGrid.setObjectName("M13SpecimenDataGrid")
        self.dataGrid.setProperty("m13Grid", True)
        self.dataGrid.setAlternatingRowColors(True)
        self.dataGrid.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.dataGrid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dataGrid.setAccessibleName("主题预览数据表")
        headers = [
            ("项目名称", "项目名称与中文/英文混排"),
            ("数值", "右对齐数值列（含负数与单位）"),
            ("状态", "语义状态文本"),
            ("更新时间", "最近同步时间"),
        ]
        for col, (text, tip) in enumerate(headers):
            item = QTableWidgetItem(text)
            item.setToolTip(tip)
            self.dataGrid.setHorizontalHeaderItem(col, item)

        rows = [
            ("工程方案 A · Spindle", "42.35 °C", "✓ 已同步", "10:24"),
            ("工程方案 B · Offset", "-12.50 mm", "⚠ 待确认", "09:18"),
            ("工程方案 C · Torque", "1,280.00 N·m", "✕ 超限", "08:55"),
            ("工程方案 D · Pressure", "0.00 kPa", "ℹ 待机", "昨天"),
        ]
        for r, row_vals in enumerate(rows):
            for c, val in enumerate(row_vals):
                it = QTableWidgetItem(val)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if c in (1, 3) else Qt.AlignLeft | Qt.AlignVCenter)
                self.dataGrid.setItem(r, c, it)
        self.dataGrid.selectRow(0)
        self.dataGrid.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            self.dataGrid.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.dataGrid.verticalHeader().setVisible(False)
        gl.addWidget(self.dataGrid)
        bc_l.addWidget(self.gridCard)

        # Status chips
        self.statusRowWidget = QWidget(self.businessCard)
        status_row = QHBoxLayout(self.statusRowWidget)
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(6)
        for role, label in (
            ("success", "✓ 已同步"),
            ("warning", "⚠ 待确认"),
            ("error", "✕ 校验失败"),
            ("info", "ℹ 进行中"),
        ):
            chip = QLabel(label, self.statusRowWidget)
            chip.setProperty("m13Status", role)
            chip.setAccessibleName(label)
            status_row.addWidget(chip)
        status_row.addStretch(1)
        bc_l.addWidget(self.statusRowWidget)

        # Inline form fields (supports example state switching + backwards-compat tests)
        self.formCard = QFrame(self.businessCard)
        fl = QGridLayout(self.formCard)
        fl.setContentsMargins(0, 4, 0, 0)
        fl.setHorizontalSpacing(12)
        fl.setVerticalSpacing(6)

        self.normalField = QLineEdit("工程方案 A-01", self.formCard)
        self.normalField.setProperty("m13Field", True)
        self.normalField.setAccessibleName("方案名称")
        fl.addWidget(QLabel("方案名称：", self.formCard), 0, 0)
        fl.addWidget(self.normalField, 0, 1)

        self.errorField = QLineEdit("" if self._default_state == "error" else "DEV-1001", self.formCard)
        self.errorField.setPlaceholderText("必填：输入设备编号以清除错误")
        self.errorField.setProperty("m13Field", True)
        self.errorField.setAccessibleName("设备编号（必填）")
        self.errorField.textChanged.connect(self._on_error_field_changed)
        fl.addWidget(QLabel("设备编号：", self.formCard), 1, 0)
        fl.addWidget(self.errorField, 1, 1)

        self.errorHintLabel = QLabel("", self.formCard)
        self.errorHintLabel.setProperty("m13Role", "errorText")
        fl.addWidget(self.errorHintLabel, 2, 1)

        self.disabledField = QLineEdit("只读/禁用值 -42.0 mm", self.formCard)
        self.disabledField.setEnabled(False)
        self.disabledField.setProperty("m13Field", True)
        self.disabledField.setAccessibleName("禁用字段示例")
        fl.addWidget(QLabel("锁定参数：", self.formCard), 3, 0)
        fl.addWidget(self.disabledField, 3, 1)
        bc_l.addWidget(self.formCard)

        # Sample overlay popup (shown when user adjusts overlayRadius / BG_ELEVATED / MENU)
        self.overlaySample = QFrame(self.businessCard)
        self.overlaySample.setObjectName("M13OverlaySample")
        self.overlaySample.setProperty("m13Role", "elevated")
        os_l = QHBoxLayout(self.overlaySample)
        os_l.setContentsMargins(12, 8, 12, 8)
        os_l.addWidget(QLabel("示例弹层 · 当前使用「弹层圆角」与「浮层背景」", self.overlaySample))
        os_l.addStretch(1)
        close_ov = QPushButton("关闭示例", self.overlaySample)
        close_ov.setAccessibleName("关闭示例弹层")
        close_ov.clicked.connect(self.overlaySample.hide)
        os_l.addWidget(close_ov)
        self.overlaySample.hide()
        bc_l.addWidget(self.overlaySample)

        # Action footer inside example page (demo only — never saves or commits)
        action_row = QHBoxLayout()
        self.demoToastLabel = QLabel("", self.businessCard)
        self.demoToastLabel.setProperty("m13Role", "secondary")
        action_row.addWidget(self.demoToastLabel, 1)
        self.bizCancelBtn = QPushButton("取消", self.businessCard)
        self.bizCancelBtn.setAccessibleName("示例取消按钮（仅演示）")
        self.bizCancelBtn.setToolTip("仅演示次要按钮样式，不会撤销或提交设计器草稿")
        self.bizCancelBtn.clicked.connect(lambda: self._show_demo_toast("演示操作：已取消（不影响设计器草稿）"))
        action_row.addWidget(self.bizCancelBtn)
        self.bizSaveBtn = QPushButton("保存修改", self.businessCard)
        self.bizSaveBtn.setAccessibleName("示例保存修改按钮（仅演示）")
        self.bizSaveBtn.setToolTip("仅演示主按钮样式，不会写入文件或提交设计器")
        self.bizSaveBtn.setProperty("m13AccentBtn", True)
        self.bizSaveBtn.clicked.connect(lambda: self._show_demo_toast("演示操作：已模拟按钮反馈（不写入文件，不提交设计器）"))
        action_row.addWidget(self.bizSaveBtn)
        bc_l.addLayout(action_row)

        root.addWidget(self.businessCard)

        # Motion probe strip (kept for backwards compatibility with existing M13 API/tests)
        self.motionProbeRow = QWidget(self.canvas)
        motion_row = QHBoxLayout(self.motionProbeRow)
        motion_row.setContentsMargins(0, 0, 0, 0)
        self.motionBtn = QPushButton("测试动效 / 减少动效终态", self.motionProbeRow)
        self.motionBtn.setAccessibleName("触发动效测试")
        self.motionBtn.clicked.connect(lambda: self.triggerMotionProbe(token=self._active_motion_token))
        motion_row.addWidget(self.motionBtn)
        self.motionStatusLabel = QLabel("未触发", self.motionProbeRow)
        self.motionStatusLabel.setProperty("m13Role", "secondary")
        motion_row.addWidget(self.motionStatusLabel, 1)
        self.motionTrack = QProgressBar(self.motionProbeRow)
        self.motionTrack.setRange(0, 100)
        self.motionTrack.setValue(0)
        self.motionTrack.setTextVisible(False)
        self.motionTrack.setFixedHeight(8)
        self.motionTrack.setFixedWidth(120)
        self.motionTrack.setAccessibleName("动效进度指示")
        motion_row.addWidget(self.motionTrack)
        self.motionProbeRow.setVisible(self._show_tech_header)
        root.addWidget(self.motionProbeRow)

        root.addStretch(1)

        # Attach decoupled QSS adapter
        self._adapter = ThemeQssAdapter(
            self.canvas,
            scope="#M13SpecimenCanvas",
            builder=self._build_qss,
            theme=self._theme_override,
        )
        designTokens.subscribe(self, self._refresh_metrics)
        self._on_error_field_changed(self.errorField.text())
        self.setExampleState(self._default_state)
        self._refresh_metrics()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def setThemeOverride(self, theme: Theme) -> None:
        self._theme_override = theme
        self._adapter._theme = theme
        self._adapter.refresh()
        self.motionContextPreview.setThemeOverride(theme)
        self._refresh_metrics()

    def themeOverride(self) -> Theme:
        return self._theme_override

    def exampleState(self) -> str:
        return self._example_state

    def setExampleState(self, state: str) -> None:
        """Switch sample preview visual state ('normal'/'hover'/'focus'/'disabled'/'error')."""
        self._example_state = state
        is_disabled = state == "disabled"
        is_error = state == "error"
        self.bizSaveBtn.setEnabled(not is_disabled)
        self.bizCreateBtn.setEnabled(not is_disabled)
        self.normalField.setEnabled(not is_disabled)

        if is_error:
            if not self.errorField.text().strip():
                self._on_error_field_changed("")
            else:
                self.errorField.setProperty("m13Error", True)
                msg = "示例错误：设备编号格式不正确（仅示例，不影响设计器提交）"
                self.errorHintLabel.setText(msg)
                self.errorHintLabel.show()
                self.errorField.setAccessibleDescription(msg)
                self._repolish(self.errorField)
        else:
            if self._show_tech_header and not self.errorField.text().strip():
                self._on_error_field_changed("")
            else:
                self.errorField.setProperty("m13Error", False)
                self.errorHintLabel.clear()
                self.errorHintLabel.hide()
                self.errorField.setAccessibleDescription("")
                self._repolish(self.errorField)

        self.bizSaveBtn.setProperty("m13SampleState", state)
        self.normalField.setProperty("m13SampleState", state)
        self._repolish(self.bizSaveBtn)
        self._repolish(self.normalField)
        self._refresh_metrics()

    def showMotionContext(self, token: Optional[MotionToken], *, baseMs: int = 0, draftMs: int = 0) -> None:
        if token is None:
            self.motionContextPreview.hide()
            return
        self._active_motion_token = token
        self.motionContextPreview.setToken(token, baseMs=baseMs, draftMs=draftMs)
        self.motionContextPreview.show()

    def setOverlaySampleVisible(self, visible: bool) -> None:
        self.overlaySample.setVisible(bool(visible))

    def setContextNotice(self, text: str) -> None:
        if text:
            self.contextBannerLabel.setText(text)
            self.contextBanner.show()
        else:
            self.contextBanner.hide()

    def highlightTarget(self, target_key: str) -> None:
        """Briefly highlight the preview widget corresponding to `target_key` without stealing focus."""
        mapping = {
            "accent_btn": self.bizSaveBtn,
            "nav_item": self.navCard,
            "command_bar": self.commandBarFrame,
            "grid_row": self.dataGrid,
            "input_field": self.normalField,
            "error_state": self.errorField,
            "status_chips": self.statusRowWidget,
            "overlay_popup": self.overlaySample,
            "surface_layers": self.businessCard,
            "focus_ring": self.normalField,
            "disabled_ctrl": self.disabledField,
        }
        widget = mapping.get(target_key)
        if widget is None:
            return
        if self._highlighted_widget is not None and self._highlighted_widget is not widget:
            self._highlighted_widget.setProperty("m13Highlight", False)
            self._repolish(self._highlighted_widget)
        widget.setProperty("m13Highlight", True)
        self._repolish(widget)
        self._highlighted_widget = widget
        if self._highlight_timer is None:
            self._highlight_timer = QTimer(self)
            self._highlight_timer.setSingleShot(True)
            self._highlight_timer.timeout.connect(self._clear_highlight)
        self._highlight_timer.start(900)

    def _clear_highlight(self) -> None:
        if self._highlighted_widget is not None:
            try:
                self._highlighted_widget.setProperty("m13Highlight", False)
                self._repolish(self._highlighted_widget)
            except RuntimeError:
                pass
            self._highlighted_widget = None

    def _show_demo_toast(self, text: str) -> None:
        self.demoToastLabel.setText(text)

    def _repolish(self, w: QWidget) -> None:
        try:
            w.style().unpolish(w)
            w.style().polish(w)
        except RuntimeError:
            pass

    def setHostBackdropTranslucent(self, translucent: bool) -> None:
        """Let the canvas and surface cards turn semi-transparent when native Mica/Acrylic is active."""
        flag = bool(translucent)
        if flag == self._host_backdrop_translucent:
            return
        self._host_backdrop_translucent = flag
        if flag:
            self.setStyleSheet("#M13StateSpecimenPanel { background: transparent; border: none; }")
            self.viewport().setStyleSheet("background: transparent;")
        else:
            self.setStyleSheet("")
            self.viewport().setStyleSheet("")
        self._adapter.refresh()

    def _build_qss(self, widget: QWidget) -> str:
        eff_theme = self._theme_override
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, eff_theme, widget))
        accent_hover = colorToQss(semanticColor(SemanticColor.ACCENT_HOVER, eff_theme, widget))
        accent_pressed = colorToQss(semanticColor(SemanticColor.ACCENT_PRESSED, eff_theme, widget))
        on_accent = colorToQss(semanticColor(SemanticColor.TEXT_ON_ACCENT, eff_theme, widget))
        focus = colorToQss(semanticColor(SemanticColor.FOCUS_RING, eff_theme, widget))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, eff_theme, widget))
        radius = int(designMetric("controlRadius", widget, 4))
        ring_w = int(designMetric("focusRingWidth", widget, 2))
        overlay_r = int(designMetric("overlayRadius", widget, 8))
        ctrl_h = int(designMetric("controlHeight", widget, 32))
        fams = ",".join(f"'{f.replace(chr(39), '')}'" for f in designTokens.resolveFontFamilies(widget))
        eff_material, _ = resolve_effective_material(widget=widget)

        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, eff_theme, widget))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, eff_theme, widget))
        extra_rules = [
            f"#M13SpecimenCanvas, #M13SpecimenCanvas QWidget {{ font-family: {fams}; }}",
            f"#M13SpecimenCanvas QLabel {{ color: {fg}; background: transparent; }}",
            f"#M13SpecimenCanvas QLabel[m13Role=\"secondary\"] {{ color: {sec}; background: transparent; }}",
            f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"] {{ background-color: {accent}; color: {on_accent}; border: {ring_w}px solid transparent; border-radius: {radius}px; min-height: {max(24, ctrl_h - 4)}px; padding: 0 14px; font-weight: 600; }}",
            f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"]:hover, #M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"][m13SampleState=\"hover\"] {{ background-color: {accent_hover}; }}",
            f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"]:pressed {{ background-color: {accent_pressed}; }}",
            f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"]:focus, #M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"][m13SampleState=\"focus\"] {{ border: {ring_w}px solid {focus}; }}",
            f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"]:disabled {{ background-color: rgba(128,128,128,0.28); color: rgba(128,128,128,0.9); }}",
            f"#M13SpecimenCanvas QLineEdit[m13SampleState=\"focus\"] {{ border: {ring_w}px solid {focus}; }}",
            f"#M13SpecimenCanvas QFrame#M13OverlaySample {{ border-radius: {overlay_r}px; border: 1px solid {focus}; }}",
            f"#M13SpecimenCanvas [m13Highlight=\"true\"] {{ border: 2px solid {accent}; }}",
        ]
        if self._host_backdrop_translucent:
            surf_c, _ = get_surface_color(widget, "card", "normal", theme=eff_theme, effects_checker=lambda _w: True)
            alt_c, _ = get_surface_color(widget, "nav", "normal", theme=eff_theme, effects_checker=lambda _w: True)
            extra_rules.extend([
                "#M13SpecimenCanvas[m13Role=\"base\"] { background-color: transparent; }",
                f"#M13SpecimenCanvas [m13Role=\"surface\"] {{ background-color: {colorToQss(surf_c)}; }}",
                f"#M13SpecimenCanvas [m13Role=\"alt\"] {{ background-color: {colorToQss(alt_c)}; }}",
            ])
        if eff_material == MaterialMode.HIGH_CONTRAST:
            extra_rules.extend([
                f"#M13SpecimenCanvas QLineEdit[m13Field=\"true\"] {{ border: 2px solid {border}; }}",
                f"#M13SpecimenCanvas QFrame[m13Role=\"commandBar\"] {{ border: 2px solid {border}; }}",
                f"#M13SpecimenCanvas QTableWidget[m13Grid=\"true\"] {{ border: 2px solid {border}; }}",
                f"#M13SpecimenCanvas QPushButton[m13AccentBtn=\"true\"] {{ border: 2px solid {focus}; }}",
            ])
        return build_design_system_qss(widget, theme=eff_theme, scope="#M13SpecimenCanvas") + "\n" + "\n".join(extra_rules)

    def _select_nav_button(self, target: QPushButton) -> None:
        for btn in self.navButtons:
            if btn.isEnabled():
                btn.setChecked(btn is target)

    def _on_error_field_changed(self, text: str) -> None:
        has_err = not text.strip()
        self.errorField.setProperty("m13Error", has_err)
        if has_err:
            msg = "错误：设备编号不能为空"
            self.errorHintLabel.setText(msg)
            self.errorHintLabel.show()
            self.errorField.setAccessibleDescription(msg)
        else:
            self.errorHintLabel.clear()
            self.errorHintLabel.hide()
            self.errorField.setAccessibleDescription("")
        self._repolish(self.errorField)

    def _refresh_metrics(self) -> None:
        if self._cleaned:
            return
        title_sz = int(designMetric("stateTitleFontSize", self, 15))
        tf = _preview_font(title_sz, self, bold=True)
        self.titleLabel.setFont(tf)
        self.bizTitleLabel.setFont(_preview_font(max(15, title_sz), self, bold=True))

        body_font = _preview_font(int(designMetric("gridFontSize", self, 13)), self)
        self.dataGrid.setFont(body_font)
        self.normalField.setFont(body_font)
        self.errorField.setFont(body_font)
        self.bizSearchEdit.setFont(body_font)

        row_h = int(designMetric("tableRowHeight", self, 36))
        hdr_h = int(designMetric("gridHeaderHeight", self, 36))
        self.dataGrid.verticalHeader().setDefaultSectionSize(row_h)
        for r in range(self.dataGrid.rowCount()):
            self.dataGrid.setRowHeight(r, row_h)
        self.dataGrid.horizontalHeader().setFixedHeight(hdr_h)
        self.dataGrid.setMinimumHeight(hdr_h + row_h * self.dataGrid.rowCount() + 8)

        eff, note = resolve_effective_material(widget=self)
        eff_zh = material_mode_label(eff)[0]
        self.materialLabel.setText(f"材质：{eff_zh}")
        self.materialLabel.setToolTip(note)

        eff_theme = Theme.DARK if self._theme_override == Theme.DARK else Theme.LIGHT
        checks = audit_theme_contrast(eff_theme, widget=self)
        passed = sum(1 for c in checks if c.passed)
        total = len(checks)
        min_pair = min(checks, key=lambda c: c.ratio)
        self.contrastSummaryLabel.setText(
            f"对比度检查（{eff_theme.value}）：{passed}/{total} 通过 · 最低 {min_pair.label} = {min_pair.ratio}:1 ({min_pair.grade})"
        )

        snap = dpi_scale_snapshot(self)
        self.dpiSummaryLabel.setText(
            f"DPR={snap.dpr} · DPI={snap.logicalDpiX:.0f}×{snap.logicalDpiY:.0f} · {snap.sampleFontPx}px 行高={snap.lineHeightPx}px · 省略示例：{snap.elidedSample}"
        )

        if self.motionContextPreview.isVisible():
            self.motionContextPreview.setThemeOverride(eff_theme)
            self.motionContextPreview.refreshReadout()

    def triggerMotionProbe(
        self,
        on_finished: Optional[Callable[[], None]] = None,
        *,
        token: MotionToken = MotionToken.PAGE,
    ) -> int:
        """Run motion probe for the given MotionToken respecting reducedMotion; callback fires exactly once."""
        if self._motion_anim is not None:
            try:
                self._motion_anim.stop()
                self._motion_anim.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            self._motion_anim.deleteLater()
            self._motion_anim = None

        self._motion_callback = on_finished
        target = 100 if self._motion_target_right else 0
        self._motion_target_right = not self._motion_target_right
        dur = motionDuration(token, self)

        if dur <= 0:
            self.motionTrack.setValue(target)
            self._complete_motion_probe(dur)
            return 0

        anim = QPropertyAnimation(self.motionTrack, b"value", self)
        anim.setDuration(dur)
        anim.setStartValue(self.motionTrack.value())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda d=dur: self._complete_motion_probe(d))
        self._motion_anim = anim
        self.motionStatusLabel.setText(f"动画中 ({dur} ms)…")
        anim.start()
        return dur

    def _complete_motion_probe(self, dur: int) -> None:
        self._motion_runs += 1
        self.motionStatusLabel.setText(
            f"已达终态（{self.motionTrack.value()}%，耗时 {dur} ms，回调 #{self._motion_runs}）"
        )
        cb = self._motion_callback
        self._motion_callback = None
        if self._motion_anim is not None:
            self._motion_anim.deleteLater()
            self._motion_anim = None
        self.motionCompleted.emit(self._motion_runs)
        if cb is not None:
            cb()

    def refreshCount(self) -> int:
        return self._adapter.refreshCount

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        if self._highlight_timer is not None:
            self._highlight_timer.stop()
        if self._motion_anim is not None:
            try:
                self._motion_anim.stop()
                self._motion_anim.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            self._motion_anim.deleteLater()
            self._motion_anim = None
        self.motionContextPreview.cleanup()
        self._adapter.detach()
        designTokens.unsubscribe(self, self._refresh_metrics)

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)
