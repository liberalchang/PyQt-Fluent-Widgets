# coding:utf-8
"""Reusable Fluent window-material & surface-role showcase shared by Gallery and Theme Designer.

Per architecture spec Section 5.2:
- Center simultaneously renders Navigation, Form, Table, Chart, and Overlay/Popup surfaces.
- All fills resolve through ``material_bridge.get_surface_color`` and ``get_effects_allowed``
  so no separate hardcoded RGBA palette is maintained.
- Diagnostic mode overlays highlights for first opaque ancestor, viewports, duplicate fills,
  and explicitly flags custom-painted widgets as requiring manual visual verification.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme, isDarkThemeMode
from ...common.design_tokens import (
    SemanticColor,
    colorToQss,
    designMetric,
    designTokens,
    semanticColor,
)
from ...common.icon import FluentIcon
from ...common.material_surface import is_high_contrast
from ...common.theme_qss_adapter import build_scrollbar_qss
from ..widgets.button import PrimaryPushButton, PushButton
from ..widgets.card_widget import CardWidget
from ..widgets.check_box import CheckBox
from ..widgets.combo_box import ComboBox
from ..widgets.flyout import Flyout
from ..widgets.info_bar import InfoBarIcon
from ..widgets.line_edit import LineEdit
from ..widgets.menu import Action, RoundMenu
from ..widgets.scroll_area import ScrollArea
from ..widgets.switch_button import SwitchButton
from .material_bridge import (
    WidgetSurfaceDiagnosis,
    diagnose_widget_surface,
    get_effects_allowed,
    get_surface_color,
)


def _qcolor_hex_rgba(color: QColor) -> str:
    if color.alpha() == 255:
        return color.name().upper()
    return f"rgba({color.red()},{color.green()},{color.blue()},{color.alpha()})"


class FluentMiniChartWidget(QWidget):
    """Lightweight native Fluent data-canvas chart (custom paintEvent, zero heavy deps)."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("MaterialShowcaseChart")
        self.setProperty("fluentSurfaceRole", "data")
        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self._theme_override: Optional[Theme] = None
        self._token_scope: Optional[QWidget] = None
        self._values: List[Tuple[str, float]] = [
            ("T1", 42.0),
            ("T2", 68.0),
            ("T3", 55.0),
            ("T4", 84.0),
            ("T5", 73.0),
            ("T6", 91.0),
        ]
        self.setMinimumHeight(148)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setThemeOverride(self, theme: Optional[Theme]) -> None:
        self._theme_override = theme
        self.update()

    def setTokenScopeWidget(self, scope: Optional[QWidget]) -> None:
        self._token_scope = scope
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        scope = self._token_scope or self
        eff_theme = self._theme_override or (Theme.DARK if isDarkThemeMode() else Theme.LIGHT)

        bg_color, _ = get_surface_color(
            scope,
            "data",
            "normal",
            theme=self._theme_override,
            resolver=self._surface_resolver,
            effects_checker=self._effects_checker,
        )
        accent = semanticColor(SemanticColor.ACCENT, eff_theme, scope)
        border = semanticColor(SemanticColor.BORDER_SUBTLE, eff_theme, scope)
        text_sec = semanticColor(SemanticColor.TEXT_SECONDARY, eff_theme, scope)
        text_pri = semanticColor(SemanticColor.TEXT_PRIMARY, eff_theme, scope)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg_color)
        painter.drawRoundedRect(rect, 6.0, 6.0)

        # Header text
        painter.setPen(text_pri)
        painter.drawText(QRectF(12, 8, rect.width() - 24, 18), Qt.AlignLeft | Qt.AlignVCenter, "帧时延 / 合成采样 (data 画布)")

        plot = rect.adjusted(32, 32, -16, -24)
        if plot.width() <= 20 or plot.height() <= 20:
            painter.end()
            return

        # Horizontal grid lines
        grid_pen = QPen(border, 1.0, Qt.DashLine)
        painter.setPen(grid_pen)
        for step in range(4):
            y = plot.top() + plot.height() * (step / 3.0)
            painter.drawLine(plot.left(), y, plot.right(), y)

        # Area + line curve
        pts = []
        n = len(self._values)
        for idx, (label, val) in enumerate(self._values):
            x = plot.left() + (plot.width() * idx / max(1, n - 1))
            y = plot.bottom() - (plot.height() * max(0.0, min(100.0, val)) / 100.0)
            pts.append((x, y, label, val))

        if len(pts) >= 2:
            area = QPainterPath()
            area.moveTo(pts[0][0], plot.bottom())
            for x, y, _l, _v in pts:
                area.lineTo(x, y)
            area.lineTo(pts[-1][0], plot.bottom())
            area.closeSubpath()

            grad = QLinearGradient(plot.left(), plot.top(), plot.left(), plot.bottom())
            c_top = QColor(accent)
            c_top.setAlpha(95)
            c_bot = QColor(accent)
            c_bot.setAlpha(10)
            grad.setColorAt(0.0, c_top)
            grad.setColorAt(1.0, c_bot)
            painter.fillPath(area, grad)

            line_path = QPainterPath()
            line_path.moveTo(pts[0][0], pts[0][1])
            for x, y, _l, _v in pts[1:]:
                line_path.lineTo(x, y)
            painter.setPen(QPen(accent, 2.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(line_path)

        # Points & X-axis labels
        for x, y, label, _val in pts:
            painter.setPen(QPen(bg_color, 1.5))
            painter.setBrush(accent)
            painter.drawEllipse(QRectF(x - 3.5, y - 3.5, 7.0, 7.0))
            painter.setPen(text_sec)
            painter.drawText(QRectF(x - 16, plot.bottom() + 4, 32, 16), Qt.AlignCenter, label)

        painter.end()


class DiagnosticOverlay(QWidget):
    """Non-invasive transparent overlay painting diagnostic borders over flagged widgets."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setObjectName("MaterialDiagnosticOverlay")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._diagnosis: Optional[WidgetSurfaceDiagnosis] = None
        self.hide()

    def setDiagnosis(self, diagnosis: Optional[WidgetSurfaceDiagnosis]) -> None:
        self._diagnosis = diagnosis
        if self.isVisible():
            self.update()

    def _map_rect(self, widget: QWidget) -> Optional[QRect]:
        parent = self.parentWidget()
        if parent is None or widget is None:
            return None
        try:
            if not widget.isVisible():
                return None
            tl = widget.mapTo(parent, QPoint(0, 0))
            return QRect(tl, widget.size())
        except RuntimeError:
            return None

    def paintEvent(self, event) -> None:
        if self._diagnosis is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        drawn: List[Tuple[QWidget, QColor, str]] = []

        if self._diagnosis.firstOpaqueAncestor is not None:
            drawn.append((self._diagnosis.firstOpaqueAncestor.widget, QColor("#D83B01"), "不透明祖先"))
        for vp in self._diagnosis.viewports:
            drawn.append((vp.widget, QColor("#0078D4"), "Viewport"))
        for dup in self._diagnosis.duplicateFills:
            drawn.append((dup.widget, QColor("#C239B3"), "重复填充"))
        for cp in self._diagnosis.customPaintWidgets[:3]:
            drawn.append((cp.widget, QColor("#8764B8"), "自绘·需人工核对"))

        # Always frame selected target widget cleanly
        drawn.append((self._diagnosis.targetWidget, QColor("#107C10"), f"已选:{self._diagnosis.surfaceRole}"))

        for idx, (w, color, tag) in enumerate(drawn):
            rect = self._map_rect(w)
            if rect is None or not rect.isValid():
                continue
            inset = min(idx, 3)
            r = rect.adjusted(inset, inset, -inset - 1, -inset - 1)
            pen = QPen(color, 2.0, Qt.DashLine if tag != f"已选:{self._diagnosis.surfaceRole}" else Qt.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(r)

            badge_w = max(72, len(tag) * 10 + 12)
            badge_rect = QRect(max(2, r.left() + 2), max(2, r.top() + 2 + idx * 18), badge_w, 17)
            badge_bg = QColor(color)
            badge_bg.setAlpha(215)
            painter.fillRect(badge_rect, badge_bg)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(badge_rect.adjusted(4, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, tag)

        painter.end()


class MaterialSurfaceShowcase(QWidget):
    """Reusable center showcase displaying Navigation, Form, Table, Chart, and Popup surfaces."""

    inspectTargetChanged = Signal(object)  # QWidget
    diagnosisChanged = Signal(object)      # WidgetSurfaceDiagnosis

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
        token_scope_widget: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("MaterialSurfaceShowcase")
        self.setProperty("fluentSurfaceRole", "base")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self._token_scope: Optional[QWidget] = token_scope_widget
        self._theme_override: Optional[Theme] = None
        self._diagnostic_mode = False
        self._cleaned = False
        self._active_flyout = None
        self._active_menu = None
        self._inspect_targets: Dict[str, QWidget] = {}
        self._selected_target: Optional[QWidget] = None
        self._last_diagnosis: Optional[WidgetSurfaceDiagnosis] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # Compact target-selection & surface summary bar
        self._barLayout = QBoxLayout(QBoxLayout.LeftToRight, )
        self._barLayout.setContentsMargins(4, 2, 4, 2)
        self._barLayout.setSpacing(6)
        self._barHeadRow = QHBoxLayout()
        self._barHeadRow.setContentsMargins(0, 0, 0, 0)
        self._barHeadRow.setSpacing(6)
        self.inspectHintLabel = QLabel("点击或选择控件以核查表面来源：", self)
        self.inspectHintLabel.setWordWrap(True)
        self.inspectHintLabel.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self._barHeadRow.addWidget(self.inspectHintLabel)

        self.surfaceSummaryBadge = QLabel("", self)
        self.surfaceSummaryBadge.setObjectName("MaterialShowcaseBadge")
        self.surfaceSummaryBadge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._barHeadRow.addWidget(self.surfaceSummaryBadge)
        self._barHeadRow.addStretch(1)
        self._barLayout.addLayout(self._barHeadRow)

        self.targetCombo = ComboBox(self)
        self.targetCombo.setAccessibleName("选择待诊断控件表面")
        self.targetCombo.setMinimumWidth(0)
        self.targetCombo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self._barLayout.addWidget(self.targetCombo, 1)
        root.addLayout(self._barLayout)

        # Scrollable main showcase area (transparent viewport when backdrop active)
        self.scrollArea = ScrollArea(self)
        self.scrollArea.setObjectName("MaterialShowcaseScroll")
        self.scrollArea.setProperty("fluentSurfaceRole", "content")
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setFrameShape(QFrame.NoFrame)
        self._compact_embedded = False
        self._in_gutter_sync = False

        if hasattr(self.scrollArea, "scrollDelagate"):
            sd = self.scrollArea.scrollDelagate
            sd.vScrollBar.rangeChanged.connect(self._sync_scroll_gutter)
            sd.hScrollBar.rangeChanged.connect(self._sync_scroll_gutter)

        self.canvas = QWidget(self.scrollArea)
        self.canvas.setObjectName("MaterialShowcaseCanvas")
        self.canvas.setProperty("fluentSurfaceRole", "content")
        self.canvas.setAttribute(Qt.WA_StyledBackground, True)

        self._bodyLayout = QBoxLayout(QBoxLayout.LeftToRight, self.canvas)
        self._bodyLayout.setContentsMargins(10, 10, 10, 10)
        self._bodyLayout.setSpacing(10)

        # ---- 1. Navigation rail (nav role) ----
        self.navPanel = QFrame(self.canvas)
        self.navPanel.setObjectName("MaterialShowcaseNav")
        self.navPanel.setProperty("fluentSurfaceRole", "nav")
        self.navPanel.setAttribute(Qt.WA_StyledBackground, True)
        self.navPanel.setFixedWidth(138)
        self._navOuterLayout = QVBoxLayout(self.navPanel)
        self._navOuterLayout.setContentsMargins(8, 8, 8, 8)
        self._navOuterLayout.setSpacing(4)
        self.navTitleLabel = QLabel("常驻导航 (nav)", self.navPanel)
        nf = self.navTitleLabel.font()
        nf.setBold(True)
        self.navTitleLabel.setFont(nf)
        self.navTitleLabel.setWordWrap(True)
        self._navOuterLayout.addWidget(self.navTitleLabel)

        self._navBtnsLayout = QBoxLayout(QBoxLayout.TopToBottom)
        self._navBtnsLayout.setContentsMargins(0, 0, 0, 0)
        self._navBtnsLayout.setSpacing(4)
        self.navButtons: List[QPushButton] = []
        for idx, text in enumerate(("总览", "表单输入", "数据表格", "图表与弹层")):
            btn = QPushButton(text, self.navPanel)
            btn.setCheckable(True)
            btn.setChecked(idx == 0)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("fluentSurfaceRole", "nav")
            btn.setMinimumWidth(0)
            btn.clicked.connect(lambda _c=False, b=btn: self._select_nav_btn(b))
            self._navBtnsLayout.addWidget(btn)
            self.navButtons.append(btn)
        self._navOuterLayout.addLayout(self._navBtnsLayout)
        self._navOuterLayout.addStretch(1)
        self.navModeHint = QLabel("底板连续 · 弱遮盖", self.navPanel)
        self.navModeHint.setWordWrap(True)
        self._navOuterLayout.addWidget(self.navModeHint)
        self._bodyLayout.addWidget(self.navPanel)

        # ---- Right content column: Form + Table + Chart + Popup ----
        content_col = QVBoxLayout()
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(10)

        # ---- 2. Form Card (card + input roles) ----
        self.formCard = CardWidget(self.canvas)
        self.formCard.setObjectName("MaterialShowcaseFormCard")
        self.formCard.setProperty("fluentSurfaceRole", "card")
        form_lay = QVBoxLayout(self.formCard)
        form_lay.setContentsMargins(12, 10, 12, 10)
        form_lay.setSpacing(8)

        form_hdr = QHBoxLayout()
        self.formTitleLabel = QLabel("表单与操作控件 (card / input)", self.formCard)
        ff = self.formTitleLabel.font()
        ff.setBold(True)
        self.formTitleLabel.setFont(ff)
        self.formTitleLabel.setWordWrap(True)
        self.formTitleLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        form_hdr.addWidget(self.formTitleLabel, 1)
        self.formStateSwitch = SwitchButton(self.formCard)
        self.formStateSwitch.setOnText("启用")
        self.formStateSwitch.setOffText("禁用")
        self.formStateSwitch.setChecked(True)
        form_hdr.addWidget(self.formStateSwitch)
        form_lay.addLayout(form_hdr)

        self._inpRowLayout = QBoxLayout(QBoxLayout.LeftToRight)
        self._inpRowLayout.setSpacing(8)
        self.sampleLineEdit = LineEdit(self.formCard)
        self.sampleLineEdit.setObjectName("MaterialShowcaseLineEdit")
        self.sampleLineEdit.setProperty("fluentSurfaceRole", "input")
        self.sampleLineEdit.setMinimumWidth(0)
        self.sampleLineEdit.setPlaceholderText("输入示例（核对焦点环与输入底色）")
        self.sampleLineEdit.setText("Fluent Surface Token")
        self._inpRowLayout.addWidget(self.sampleLineEdit, 1)

        self.sampleCombo = ComboBox(self.formCard)
        self.sampleCombo.setObjectName("MaterialShowcaseCombo")
        self.sampleCombo.setProperty("fluentSurfaceRole", "input")
        self.sampleCombo.setMinimumWidth(0)
        self.sampleCombo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.sampleCombo.addItems(["标准层 (card)", "浮层 (popup)", "数据画布 (data)"])
        self._inpRowLayout.addWidget(self.sampleCombo, 1)
        form_lay.addLayout(self._inpRowLayout)

        self._actRowLayout = QBoxLayout(QBoxLayout.LeftToRight)
        self._actRowLayout.setSpacing(8)
        self.sampleCheckBox = CheckBox("保留对比度边界", self.formCard)
        self.sampleCheckBox.setChecked(True)
        self.sampleCheckBox.setMinimumWidth(0)
        self._actRowLayout.addWidget(self.sampleCheckBox)
        self._actRowLayout.addStretch(1)
        self._actBtnsRow = QHBoxLayout()
        self._actBtnsRow.setSpacing(8)
        self.sampleSecondaryBtn = PushButton("次要按钮", self.formCard)
        self.sampleSecondaryBtn.setMinimumWidth(68)
        self.sampleSecondaryBtn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.samplePrimaryBtn = PrimaryPushButton("强调操作", self.formCard)
        self.samplePrimaryBtn.setMinimumWidth(68)
        self.samplePrimaryBtn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._actBtnsRow.addWidget(self.sampleSecondaryBtn, 1)
        self._actBtnsRow.addWidget(self.samplePrimaryBtn, 1)
        self._actRowLayout.addLayout(self._actBtnsRow)
        form_lay.addLayout(self._actRowLayout)
        content_col.addWidget(self.formCard)

        # ---- 3. Table + Chart side by side ----
        self._midRowLayout = QBoxLayout(QBoxLayout.LeftToRight)
        self._midRowLayout.setSpacing(10)

        self.tableCard = CardWidget(self.canvas)
        self.tableCard.setObjectName("MaterialShowcaseTableCard")
        self.tableCard.setProperty("fluentSurfaceRole", "card")
        tbl_lay = QVBoxLayout(self.tableCard)
        tbl_lay.setContentsMargins(10, 8, 10, 8)
        tbl_lay.setSpacing(6)
        self.tableTitleLabel = QLabel("数据表格 (data)", self.tableCard)
        tf = self.tableTitleLabel.font()
        tf.setBold(True)
        self.tableTitleLabel.setFont(tf)
        tbl_lay.addWidget(self.tableTitleLabel)

        self.sampleTable = QTableWidget(4, 3, self.tableCard)
        self.sampleTable.setObjectName("MaterialShowcaseTable")
        self.sampleTable.setProperty("fluentSurfaceRole", "data")
        self.sampleTable.setHorizontalHeaderLabels(["角色", "解析颜色", "用途"])
        self.sampleTable.verticalHeader().setVisible(False)
        self.sampleTable.setAlternatingRowColors(True)
        self.sampleTable.setSelectionBehavior(QTableWidget.SelectRows)
        self.sampleTable.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sampleTable.setWordWrap(True)
        self.sampleTable.setTextElideMode(Qt.ElideRight)
        self.sampleTable.setMinimumWidth(0)
        self.sampleTable.horizontalHeader().setMinimumSectionSize(38)
        self.sampleTable.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.sampleTable.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.sampleTable.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.sampleTable.setMinimumHeight(176)
        tbl_lay.addWidget(self.sampleTable)
        self._midRowLayout.addWidget(self.tableCard, 1)

        self.chartCard = CardWidget(self.canvas)
        self.chartCard.setObjectName("MaterialShowcaseChartCard")
        self.chartCard.setProperty("fluentSurfaceRole", "card")
        ch_lay = QVBoxLayout(self.chartCard)
        ch_lay.setContentsMargins(10, 8, 10, 8)
        ch_lay.setSpacing(6)
        self.chartTitleLabel = QLabel("图表画布 (data)", self.chartCard)
        cf = self.chartTitleLabel.font()
        cf.setBold(True)
        self.chartTitleLabel.setFont(cf)
        ch_lay.addWidget(self.chartTitleLabel)

        self.chartWidget = FluentMiniChartWidget(
            self.chartCard,
            surface_resolver=surface_resolver,
            effects_checker=effects_checker,
        )
        ch_lay.addWidget(self.chartWidget)
        self._midRowLayout.addWidget(self.chartCard, 1)
        content_col.addLayout(self._midRowLayout)

        # ---- 4. Overlay / Popup section (popup role) ----
        self.popupCard = QFrame(self.canvas)
        self.popupCard.setObjectName("MaterialShowcasePopupCard")
        self.popupCard.setProperty("fluentSurfaceRole", "popup")
        self.popupCard.setAttribute(Qt.WA_StyledBackground, True)
        self._popupLayout = QBoxLayout(QBoxLayout.LeftToRight, self.popupCard)
        self._popupLayout.setContentsMargins(12, 10, 12, 10)
        self._popupLayout.setSpacing(8)

        pop_txt = QVBoxLayout()
        pop_txt.setSpacing(2)
        self.popupTitleLabel = QLabel("弹层与浮出表面 (popup)", self.popupCard)
        pf = self.popupTitleLabel.font()
        pf.setBold(True)
        self.popupTitleLabel.setFont(pf)
        self.popupTitleLabel.setWordWrap(True)
        self.popupTitleLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.popupDescLabel = QLabel("圆角 8 px + 独立描边；实色偏好关闭所有模糊。", self.popupCard)
        self.popupDescLabel.setWordWrap(True)
        self.popupDescLabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        pop_txt.addWidget(self.popupTitleLabel)
        pop_txt.addWidget(self.popupDescLabel)
        self._popupLayout.addLayout(pop_txt, 1)

        self._popupBtnsRow = QHBoxLayout()
        self._popupBtnsRow.setSpacing(8)
        self.openMenuBtn = PushButton("弹出菜单", self.popupCard, FluentIcon.MENU)
        self.openMenuBtn.setAccessibleName("弹出 RoundMenu 示例")
        self.openMenuBtn.setMinimumWidth(88)
        self.openMenuBtn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.openMenuBtn.clicked.connect(self._open_sample_menu)
        self._popupBtnsRow.addWidget(self.openMenuBtn)

        self.openFlyoutBtn = PushButton("弹出 Flyout", self.popupCard, FluentIcon.INFO)
        self.openFlyoutBtn.setAccessibleName("弹出 Flyout 示例")
        self.openFlyoutBtn.setMinimumWidth(96)
        self.openFlyoutBtn.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.openFlyoutBtn.clicked.connect(self._open_sample_flyout)
        self._popupBtnsRow.addWidget(self.openFlyoutBtn)
        self._popupLayout.addLayout(self._popupBtnsRow)
        content_col.addWidget(self.popupCard)

        self._bodyLayout.addLayout(content_col, 1)
        self.scrollArea.setWidget(self.canvas)
        root.addWidget(self.scrollArea, 1)

        # Register named inspect targets
        self._register_targets()
        self.targetCombo.currentIndexChanged.connect(self._on_target_combo_changed)

        # Install lightweight click-to-inspect filter on named widgets
        for w in self._inspect_targets.values():
            w.installEventFilter(self)

        # Non-invasive diagnostic overlay
        self.diagnosticOverlay = DiagnosticOverlay(self)
        self._selected_target = self.formCard

        designTokens.subscribe(self, self.refreshSurfaces)
        self.refreshSurfaces()
        self._update_responsive_layout()

    def _register_targets(self) -> None:
        ordered = [
            ("card", "表单卡片 (card)", self.formCard),
            ("nav", "常驻导航 (nav)", self.navPanel),
            ("input", "输入框 (input)", self.sampleLineEdit),
            ("data_table", "数据表格 (data)", self.sampleTable),
            ("data_chart", "图表画布 (data)", self.chartWidget),
            ("popup", "弹层表面 (popup)", self.popupCard),
            ("content", "滚动内容区 (content)", self.canvas),
            ("viewport", "滚动 Viewport", self.scrollArea.viewport()),
            ("base", "页面底板 (base)", self),
        ]
        self._inspect_targets.clear()
        self.targetCombo.clear()
        for key, label, widget in ordered:
            self._inspect_targets[key] = widget
            self.targetCombo.addItem(label, userData=key)

    def inspectTargets(self) -> Dict[str, QWidget]:
        return dict(self._inspect_targets)

    def selectedInspectTarget(self) -> QWidget:
        return self._selected_target or self.formCard

    def lastDiagnosis(self) -> Optional[WidgetSurfaceDiagnosis]:
        return self._last_diagnosis

    def setResolvers(
        self,
        *,
        surface_resolver: Optional[Callable[..., QColor]] = None,
        effects_checker: Optional[Callable[[Optional[QWidget]], bool]] = None,
    ) -> None:
        self._surface_resolver = surface_resolver
        self._effects_checker = effects_checker
        self.chartWidget._surface_resolver = surface_resolver
        self.chartWidget._effects_checker = effects_checker
        self.refreshSurfaces()

    def setThemeOverride(self, theme: Optional[Theme]) -> None:
        self._theme_override = theme
        self.chartWidget.setThemeOverride(theme)
        self.refreshSurfaces()

    def setTokenScopeWidget(self, scope: Optional[QWidget]) -> None:
        self._token_scope = scope
        self.chartWidget.setTokenScopeWidget(scope)
        self.refreshSurfaces()

    def setDiagnosticMode(self, enabled: bool) -> None:
        flag = bool(enabled)
        self._diagnostic_mode = flag
        self.diagnosticOverlay.setGeometry(self.rect())
        self.diagnosticOverlay.setVisible(flag)
        if flag:
            self.diagnosticOverlay.raise_()
        self._run_diagnosis()

    def isDiagnosticMode(self) -> bool:
        return self._diagnostic_mode

    def selectInspectTarget(self, key_or_widget) -> WidgetSurfaceDiagnosis:
        target: Optional[QWidget] = None
        if isinstance(key_or_widget, str):
            target = self._inspect_targets.get(key_or_widget)
        elif isinstance(key_or_widget, QWidget):
            target = key_or_widget
        if target is None:
            target = self.formCard

        self._selected_target = target
        for idx in range(self.targetCombo.count()):
            key = str(self.targetCombo.itemData(idx))
            if self._inspect_targets.get(key) is target:
                if self.targetCombo.currentIndex() != idx:
                    self.targetCombo.blockSignals(True)
                    self.targetCombo.setCurrentIndex(idx)
                    self.targetCombo.blockSignals(False)
                break
        self.inspectTargetChanged.emit(target)
        return self._run_diagnosis()

    def _on_target_combo_changed(self, idx: int) -> None:
        key = str(self.targetCombo.itemData(idx) or "")
        target = self._inspect_targets.get(key)
        if target is not None:
            self.selectInspectTarget(target)

    def _select_nav_btn(self, target: QPushButton) -> None:
        for b in self.navButtons:
            b.setChecked(b is target)

    def _open_sample_menu(self) -> None:
        if self._cleaned:
            return
        self._close_popups()
        menu = RoundMenu(parent=self)
        menu.addAction(Action(FluentIcon.SYNC, "刷新表面诊断", triggered=self.refreshSurfaces))
        menu.addAction(Action(FluentIcon.VIEW, "核查弹层表面", triggered=lambda: self.selectInspectTarget("popup")))
        self._active_menu = menu
        menu.exec(self.openMenuBtn.mapToGlobal(QPoint(0, self.openMenuBtn.height())))

    def _open_sample_flyout(self) -> None:
        if self._cleaned:
            return
        self._close_popups()
        allowed, src = get_effects_allowed(self._token_scope or self, checker=self._effects_checker)
        msg = (
            f"effects_allowed={allowed}（{src}）。"
            + ("允许浮层材质表现。" if allowed else "当前受限于实色或宿主策略，使用高可读实色浮层。")
        )
        self._active_flyout = Flyout.create(
            icon=InfoBarIcon.INFORMATION,
            title="浮层材质检查 (popup)",
            content=msg,
            target=self.openFlyoutBtn,
            parent=self,
            isClosable=True,
        )

    def _close_popups(self) -> None:
        if self._active_flyout is not None:
            try:
                self._active_flyout.close()
            except RuntimeError:
                pass
            self._active_flyout = None
        if self._active_menu is not None:
            try:
                self._active_menu.close()
            except RuntimeError:
                pass
            self._active_menu = None

    def eventFilter(self, obj, event) -> bool:
        if not self._cleaned and event.type() == QEvent.MouseButtonPress and isinstance(obj, QWidget):
            if self._diagnostic_mode:
                self.selectInspectTarget(obj)
        return super().eventFilter(obj, event)

    def setCompactEmbedded(self, enabled: bool) -> None:
        """When embedded in an outer vertical scroll container, expand to content height."""
        flag = bool(enabled)
        if self._compact_embedded == flag:
            return
        self._compact_embedded = flag
        if flag:
            self.scrollArea.setViewportMargins(0, 0, 0, 0)
            self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self._sync_embedded_height()
        else:
            self.scrollArea.setMinimumHeight(0)
            self.scrollArea.setMaximumHeight(16777215)
            self.scrollArea.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self._sync_scroll_gutter()
        self._update_responsive_layout()

    def _sync_embedded_height(self) -> None:
        if not self._compact_embedded or self._cleaned:
            return
        lay = self.canvas.layout()
        if lay is not None:
            lay.activate()
        w = max(220, self.width() - 4)
        h = lay.totalHeightForWidth(w) if (lay is not None and lay.hasHeightForWidth()) else self.canvas.sizeHint().height()
        h = max(h, self.canvas.minimumSizeHint().height(), 260)
        self.scrollArea.setMinimumHeight(h + 6)
        self.scrollArea.setMaximumHeight(h + 6)

    def _sync_scroll_gutter(self, *_args) -> None:
        if self._cleaned or self._in_gutter_sync or self._compact_embedded:
            return
        if not hasattr(self.scrollArea, "scrollDelagate"):
            return
        sd = self.scrollArea.scrollDelagate
        right = 14 if sd.vScrollBar.maximum() > 0 else 0
        bottom = 14 if sd.hScrollBar.maximum() > 0 else 0
        cur = self.scrollArea.viewportMargins()
        if cur.right() == right and cur.bottom() == bottom:
            return
        self._in_gutter_sync = True
        try:
            self.scrollArea.setViewportMargins(0, 0, right, bottom)
        finally:
            self._in_gutter_sync = False

    def _update_responsive_layout(self) -> None:
        if self._cleaned:
            return
        w = self.width()
        # Top inspect bar wraps cleanly on narrow widths
        self._barLayout.setDirection(QBoxLayout.LeftToRight if w >= 520 else QBoxLayout.TopToBottom)

        avail = max(180, w - (0 if self._compact_embedded else 14))
        stack_nav = avail < 520
        if stack_nav:
            self._bodyLayout.setDirection(QBoxLayout.TopToBottom)
            self.navPanel.setMinimumWidth(0)
            self.navPanel.setMaximumWidth(16777215)
            self._navBtnsLayout.setDirection(QBoxLayout.LeftToRight)
            self.navModeHint.setVisible(False)
            content_w = avail - 20
        else:
            self._bodyLayout.setDirection(QBoxLayout.LeftToRight)
            self.navPanel.setFixedWidth(138)
            self._navBtnsLayout.setDirection(QBoxLayout.TopToBottom)
            self.navModeHint.setVisible(True)
            content_w = avail - 138 - 30

        self._inpRowLayout.setDirection(QBoxLayout.LeftToRight if content_w >= 390 else QBoxLayout.TopToBottom)
        self._actRowLayout.setDirection(QBoxLayout.LeftToRight if content_w >= 390 else QBoxLayout.TopToBottom)
        self._midRowLayout.setDirection(QBoxLayout.LeftToRight if content_w >= 460 else QBoxLayout.TopToBottom)
        self._popupLayout.setDirection(QBoxLayout.LeftToRight if content_w >= 460 else QBoxLayout.TopToBottom)

        if self._compact_embedded:
            self._sync_embedded_height()
        else:
            self._sync_scroll_gutter()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()
        self.diagnosticOverlay.setGeometry(self.rect())
        if self._diagnostic_mode:
            self.diagnosticOverlay.raise_()
            self.diagnosticOverlay.update()

    def _run_diagnosis(self) -> WidgetSurfaceDiagnosis:
        target = self.selectedInspectTarget()
        diag = diagnose_widget_surface(
            target,
            root=self.window() or self,
            theme=self._theme_override,
            surface_resolver=self._surface_resolver,
            effects_checker=self._effects_checker,
        )
        self._last_diagnosis = diag
        self.diagnosticOverlay.setDiagnosis(diag)
        self.diagnosisChanged.emit(diag)
        return diag

    def syncTheme(self, *_args) -> None:
        self.refreshSurfaces()

    def refreshSurfaces(self, *_args) -> None:
        if self._cleaned:
            return
        scope = self._token_scope or self
        eff_theme = self._theme_override or (Theme.DARK if isDarkThemeMode() else Theme.LIGHT)

        base_c, _ = get_surface_color(
            scope, "base", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        nav_c, _ = get_surface_color(
            scope, "nav", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        content_c, _ = get_surface_color(
            scope, "content", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        card_c, _ = get_surface_color(
            scope, "card", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        input_c, _ = get_surface_color(
            scope, "input", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        popup_c, _ = get_surface_color(
            scope, "popup", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )
        data_c, _ = get_surface_color(
            scope, "data", "normal", theme=self._theme_override,
            resolver=self._surface_resolver, effects_checker=self._effects_checker,
        )

        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, eff_theme, scope))
        sec = colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, eff_theme, scope))
        accent = colorToQss(semanticColor(SemanticColor.ACCENT, eff_theme, scope))
        on_accent = colorToQss(semanticColor(SemanticColor.TEXT_ON_ACCENT, eff_theme, scope))
        border = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, eff_theme, scope))
        subtle = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, eff_theme, scope))
        hover = colorToQss(semanticColor(SemanticColor.BG_HOVER, eff_theme, scope))
        overlay_r = int(designMetric("overlayRadius", scope, 8))
        ctrl_r = int(designMetric("controlRadius", scope, 4))

        allowed, _asrc = get_effects_allowed(scope, checker=self._effects_checker)
        hc = is_high_contrast(scope)
        bw = 2 if hc else 1
        base_qss = "transparent" if (allowed and not hc) else colorToQss(base_c)
        canvas_qss = "transparent" if (allowed and not hc) else colorToQss(content_c)
        alt_data_c = semanticColor(SemanticColor.BG_ALT, eff_theme, scope)
        sel_c = semanticColor(SemanticColor.BG_SELECTED, eff_theme, scope)
        focus_c = semanticColor(SemanticColor.FOCUS_RING, eff_theme, scope)

        self.scrollArea.setStyleSheet(
            "#MaterialShowcaseScroll { background: transparent; border: none; }\n"
            + build_scrollbar_qss(scope, theme=eff_theme, scope="#MaterialShowcaseScroll")
        )
        vp = self.scrollArea.viewport()
        vp_name = vp.objectName() or "qt_scrollarea_viewport"
        if not vp.objectName():
            vp.setObjectName(vp_name)
        vp.setStyleSheet(f"QWidget#{vp_name}{{background: transparent;}}")

        self.setStyleSheet(
            f"#MaterialSurfaceShowcase {{ background-color: {base_qss}; color: {fg}; }}"
            f"#MaterialShowcaseCanvas {{ background-color: {canvas_qss}; color: {fg}; }}"
            f"#MaterialShowcaseNav {{ background-color: {colorToQss(nav_c)}; border: {bw}px solid {border if hc else subtle}; border-radius: 8px; }}"
            f"#MaterialShowcaseNav QPushButton {{ text-align: left; padding: 6px 10px; border: none; border-radius: {ctrl_r}px; background: transparent; color: {fg}; }}"
            f"#MaterialShowcaseNav QPushButton:hover {{ background-color: {hover}; }}"
            f"#MaterialShowcaseNav QPushButton:checked {{ background-color: {hover}; border-left: 3px solid {accent}; font-weight: 600; }}"
            f"#MaterialShowcaseNav QPushButton:focus {{ border: 2px solid {colorToQss(focus_c)}; }}"
            f"#MaterialShowcasePopupCard {{ background-color: {colorToQss(popup_c)}; border: {bw}px solid {border}; border-radius: {overlay_r}px; }}"
            f"#MaterialShowcaseTable {{ background-color: {colorToQss(data_c)}; alternate-background-color: {colorToQss(alt_data_c)}; color: {fg}; border: {bw}px solid {border if hc else subtle}; border-radius: 6px; gridline-color: {border if hc else subtle}; selection-background-color: {colorToQss(sel_c)}; selection-color: {fg}; }}"
            f"#MaterialShowcaseTable::item {{ color: {fg}; padding: 2px 6px; }}"
            f"#MaterialShowcaseTable::item:hover {{ background-color: {hover}; }}"
            f"#MaterialShowcaseTable::item:selected {{ background-color: {colorToQss(sel_c)}; color: {fg}; }}"
            f"#MaterialShowcaseTable QHeaderView::section {{ background-color: {colorToQss(nav_c)}; color: {fg}; border: none; border-bottom: 1px solid {border if hc else subtle}; border-right: 1px solid {border if hc else subtle}; padding: 4px 6px; }}"
            f"#MaterialShowcaseTable QTableCornerButton::section {{ background-color: {colorToQss(nav_c)}; border: none; border-bottom: 1px solid {border if hc else subtle}; }}"
            f"#MaterialShowcaseBadge {{ background-color: {accent}; color: {on_accent}; border-radius: 4px; padding: 2px 8px; font-size: 11px; }}"
            f"#MaterialSurfaceShowcase QLabel {{ color: {fg}; background: transparent; }}\n"
            + build_scrollbar_qss(scope, theme=eff_theme, scope="#MaterialShowcaseTable")
        )
        self.navModeHint.setStyleSheet(f"color: {sec}; font-size: 11px; background: transparent;")
        self.popupDescLabel.setStyleSheet(f"color: {sec}; font-size: 12px; background: transparent;")
        self.inspectHintLabel.setStyleSheet(f"color: {sec}; font-size: 12px; background: transparent;")
        self.surfaceSummaryBadge.setText("高对比度实色" if hc else ("透明合成允许" if allowed else "实色模式"))

        # Refresh live surface table rows
        rows = [
            ("nav", _qcolor_hex_rgba(nav_c), "常驻导航底板"),
            ("card", _qcolor_hex_rgba(card_c), "内容与表单卡片"),
            ("input", _qcolor_hex_rgba(input_c), "编辑框与下拉"),
            ("popup", _qcolor_hex_rgba(popup_c), "菜单与浮出面板"),
        ]
        self.sampleTable.setRowCount(len(rows))
        for r, (role_name, col_txt, usage) in enumerate(rows):
            self.sampleTable.setItem(r, 0, QTableWidgetItem(role_name))
            self.sampleTable.setItem(r, 1, QTableWidgetItem(col_txt))
            self.sampleTable.setItem(r, 2, QTableWidgetItem(usage))
            self.sampleTable.setRowHeight(r, int(designMetric("tableRowHeight", scope, 32)))

        self.chartWidget.update()
        if self._compact_embedded:
            self._sync_embedded_height()
        self._run_diagnosis()

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self._close_popups()
        for w in self._inspect_targets.values():
            try:
                w.removeEventFilter(self)
            except RuntimeError:
                pass
        try:
            designTokens.unsubscribe(self)
        except Exception:
            pass
