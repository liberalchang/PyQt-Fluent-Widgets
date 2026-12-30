# coding:utf-8
"""Compact shared adaptive-navigation window demo for Liber Gallery."""

from __future__ import annotations

from typing import Optional, Type

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from shiboken6 import isValid as _is_valid_qobject

from fluentkit import (
    BodyLabel, CaptionLabel, CardWidget, FluentIcon, LineEdit, NavigationDisplayMode,
    PushButton, ScrollArea, Slider, SplitFluentWindow, StrongBodyLabel, SubtitleLabel, SwitchButton,
)

ADAPTIVE_NAV_WINDOW_NAMES = frozenset({
    "FluentWindow",
    "SplitFluentWindow",
    "FilledFluentWindow",
    "FilledSplitFluentWindow",
})

SHORT_NAV_TEXT = "详情"
DEFAULT_NAV_TEXT = "自适应详情"
LONG_NAV_TEXT = "自适应侧栏与内容宽度联动详情页"
CONTENT_MIN_WIDTH_DEFAULT = 360
CONTENT_MIN_WIDTH_RANGE = (300, 820)

_MODE_LABELS = {
    NavigationDisplayMode.EXPAND: "并排展开 (EXPAND)",
    NavigationDisplayMode.COMPACT: "紧凑折叠 (COMPACT)",
    NavigationDisplayMode.MENU: "窄窗覆盖 (MENU)",
    NavigationDisplayMode.MINIMAL: "极简模式 (MINIMAL)",
}


class _CoalescedRefreshFilter(QObject):
    """Event-driven observer that coalesces feedback updates without polling."""

    def __init__(self, window: QWidget, panel: QWidget, refresh_cb):
        super().__init__(window)
        self._window, self._panel, self._refresh_cb, self._pending = window, panel, refresh_cb, False

    def schedule(self) -> None:
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._flush)

    def _flush(self) -> None:
        self._pending = False
        if _is_valid_qobject(self._window):
            self._refresh_cb()

    def eventFilter(self, obj, event: QEvent) -> bool:
        et = event.type()
        if obj is self._window and et in (
            QEvent.Resize, QEvent.Show, QEvent.LayoutRequest, QEvent.FontChange, QEvent.ApplicationFontChange,
        ):
            self.schedule()
        elif obj is self._panel and et in (QEvent.Resize, QEvent.Show):
            self.schedule()
        return super().eventFilter(obj, event)


def _make_scroll_page(object_name: str, top_margin: int) -> tuple[ScrollArea, QWidget, QVBoxLayout]:
    scroll = ScrollArea()
    scroll.setObjectName(object_name)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.enableTransparentBackground()
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    host = QWidget(scroll)
    host.setObjectName(f"{object_name}_content")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(14, top_margin, 14, 12)
    lay.setSpacing(8)
    scroll.setWidget(host)
    return scroll, host, lay


def _wrap_label(lbl: QWidget) -> QWidget:
    lbl.setWordWrap(True)
    lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return lbl


def _make_switch_row(label: str, tip: str, obj_name: str, parent: QWidget) -> tuple[QHBoxLayout, SwitchButton]:
    row = QHBoxLayout()
    row.setSpacing(8)
    lbl = _wrap_label(BodyLabel(label, parent))
    lbl.setToolTip(tip)
    sw = SwitchButton(parent)
    sw.setObjectName(obj_name)
    sw.setOnText("开")
    sw.setOffText("关")
    sw.setChecked(True)
    sw.setToolTip(tip)
    row.addWidget(lbl, 1)
    row.addWidget(sw, 0, Qt.AlignRight | Qt.AlignVCenter)
    return row, sw


def create_adaptive_nav_window_demo(window_cls: Type[QWidget], title: Optional[str] = None) -> QWidget:
    """Create a standalone sidebar Fluent window demo with all 3 adaptive options enabled."""
    cls_name = window_cls.__name__
    window = window_cls(
        autoExpandWidth=True,
        autoResizeNavigation=True,
        autoDetectContentMinimumWidth=True,
    )
    window.setWindowTitle(title or f"{cls_name} · 自适应导航示例")
    window.resize(960, 620)
    window.setMinimumHeight(400)

    uid = id(window)
    top_margin = 40 if isinstance(window, SplitFluentWindow) else 10
    nav = window.navigationInterface

    # ---- Page 1: Overview ----
    overview_page, ov_host, ov_lay = _make_scroll_page(f"adaptiveNavOverview_{uid}", top_margin)
    overview_page.setMinimumWidth(CONTENT_MIN_WIDTH_DEFAULT)
    ov_lay.addWidget(_wrap_label(SubtitleLabel("自适应导航", ov_host)))

    status_card = CardWidget(ov_host)
    grid = QGridLayout(status_card)
    grid.setContentsMargins(12, 8, 12, 8)
    grid.setHorizontalSpacing(14)
    grid.setVerticalSpacing(2)

    mode_lbl = _wrap_label(StrongBodyLabel("", status_card))
    mode_lbl.setObjectName("adaptiveNavModeValue")
    width_lbl = _wrap_label(StrongBodyLabel("", status_card))
    width_lbl.setObjectName("adaptiveNavWidthValue")
    range_lbl = _wrap_label(StrongBodyLabel("", status_card))
    range_lbl.setObjectName("adaptiveNavRangeValue")

    grid.addWidget(CaptionLabel("当前模式", status_card), 0, 0)
    grid.addWidget(CaptionLabel("窗口 / 展开宽度", status_card), 0, 1)
    grid.addWidget(mode_lbl, 1, 0)
    grid.addWidget(width_lbl, 1, 1)
    range_cap = CaptionLabel("折叠 / 展开阈值", status_card)
    range_cap.setContentsMargins(0, 4, 0, 0)
    grid.addWidget(range_cap, 2, 0, 1, 2)
    grid.addWidget(range_lbl, 3, 0, 1, 2)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    ov_lay.addWidget(status_card)

    ctrl_card = CardWidget(ov_host)
    cc_lay = QVBoxLayout(ctrl_card)
    cc_lay.setContentsMargins(12, 10, 12, 10)
    cc_lay.setSpacing(6)

    switches = (
        ("自动展开宽度", "autoExpandWidth", "按导航文本计算展开宽度", "autoExpandSwitch", nav.setAutoExpandWidthEnabled),
        ("自动伸缩导航", "autoResizeNavigation", "关闭后窄窗仍会折叠，放宽时需手动展开", "autoResizeSwitch", nav.setAutoResizeEnabled),
        ("内容区最小宽度感知", "autoDetectContentMinimumWidth", "将内容区最小宽度纳入阈值", "autoDetectSwitch", nav.setAutoDetectContentMinimumWidthEnabled),
    )
    controls = []
    for label, option, tip, name, setter in switches:
        row, sw = _make_switch_row(label, f"{option}（库默认 False） · {tip}", name, ctrl_card)
        sw.checkedChanged.connect(setter)
        controls.append(sw)
        cc_lay.addLayout(row)

    nav_row = QHBoxLayout()
    nav_row.setSpacing(6)
    nav_row.addWidget(BodyLabel("导航文本", ctrl_card))
    nav_text_edit = LineEdit(ctrl_card)
    nav_text_edit.setObjectName("navTextEdit")
    nav_text_edit.setMinimumWidth(0)
    nav_text_edit.setPlaceholderText("输入第 2 项导航文本…")
    nav_text_edit.setText(DEFAULT_NAV_TEXT)
    short_btn = PushButton("短", ctrl_card)
    short_btn.setObjectName("shortNavTextBtn")
    short_btn.setToolTip(f"切换为短文本「{SHORT_NAV_TEXT}」")
    long_btn = PushButton("长", ctrl_card)
    long_btn.setObjectName("longNavTextBtn")
    long_btn.setToolTip(f"切换为长文本「{LONG_NAV_TEXT}」")
    nav_row.addWidget(nav_text_edit, 1)
    nav_row.addWidget(short_btn)
    nav_row.addWidget(long_btn)
    cc_lay.addLayout(nav_row)

    cmin_row = QHBoxLayout()
    cmin_row.setSpacing(8)
    cmin_row.addWidget(BodyLabel("内容下限", ctrl_card))
    cmin_slider = Slider(Qt.Horizontal, ctrl_card)
    cmin_slider.setObjectName("contentMinWidthSlider")
    cmin_slider.setRange(*CONTENT_MIN_WIDTH_RANGE)
    cmin_slider.setSingleStep(20)
    cmin_slider.setPageStep(40)
    cmin_slider.setValue(CONTENT_MIN_WIDTH_DEFAULT)
    cmin_slider.setMinimumWidth(60)
    cmin_val_lbl = CaptionLabel(f"{CONTENT_MIN_WIDTH_DEFAULT} px", ctrl_card)
    cmin_val_lbl.setObjectName("contentMinWidthValue")
    cmin_val_lbl.setMinimumWidth(44)
    cmin_row.addWidget(cmin_slider, 1)
    cmin_row.addWidget(cmin_val_lbl)
    cc_lay.addLayout(cmin_row)

    cc_lay.addWidget(_wrap_label(CaptionLabel("拖动窗口边缘观察自动伸缩。窄窗折叠后，点击左上角菜单按钮查看浮层。", ctrl_card)))
    ov_lay.addWidget(ctrl_card)
    ov_lay.addStretch(1)

    # ---- Page 2: Detail ----
    detail_page, dt_host, dt_lay = _make_scroll_page(f"adaptiveNavDetail_{uid}", top_margin)
    dt_lay.addWidget(_wrap_label(SubtitleLabel("详情内容页", dt_host)))
    dt_card = CardWidget(dt_host)
    dtc_lay = QVBoxLayout(dt_card)
    dtc_lay.setContentsMargins(12, 10, 12, 10)
    dtc_lay.setSpacing(8)
    detail_status = _wrap_label(BodyLabel("", dt_card))
    detail_status.setTextFormat(Qt.PlainText)
    detail_status.setObjectName("adaptiveNavDetailStatus")
    back_btn = PushButton("返回概览页", dt_card, FluentIcon.HOME)
    back_btn.setObjectName("backToOverviewBtn")
    back_btn.clicked.connect(lambda _c=False: window.switchTo(overview_page))
    dtc_lay.addWidget(detail_status)
    dtc_lay.addWidget(back_btn, 0, Qt.AlignLeft)
    dt_lay.addWidget(dt_card)
    dt_lay.addStretch(1)

    window.addSubInterface(overview_page, FluentIcon.HOME, "概览")
    detail_item = window.addSubInterface(detail_page, FluentIcon.DOCUMENT, DEFAULT_NAV_TEXT)

    def refresh_feedback() -> None:
        if not _is_valid_qobject(window) or not _is_valid_qobject(nav):
            return
        mode_text = _MODE_LABELS.get(nav.panel.displayMode, str(nav.panel.displayMode))
        eff_w = nav.effectiveExpandWidth()
        collapse_w, expand_w = nav.getAutoResizeRange()
        cmin = cmin_slider.value()
        auto_tag = "自动" if nav.isAutoExpandWidthEnabled() else "固定"
        detect_tag = "含内容下限" if nav.isAutoDetectContentMinimumWidthEnabled() else "不含内容下限"

        mode_lbl.setText(mode_text)
        width_lbl.setText(f"窗口 {window.width()} · 展开 {eff_w} px（{auto_tag}）")
        if nav.isAutoResizeEnabled():
            range_lbl.setText(f"折叠 < {collapse_w} px · 展开 ≥ {expand_w} px（{detect_tag}）")
        else:
            range_lbl.setText(f"自动伸缩已关（参考 {collapse_w} / {expand_w} px，{detect_tag}）")
        cmin_val_lbl.setText(f"{cmin} px")
        detail_status.setText(
            f"导航项：「{detail_item.text()}」 · 模式：{mode_text}\n"
            f"窗口 {window.width()} px · 展开 {eff_w} px · 阈值 {collapse_w}/{expand_w} px · 内容下限 {cmin} px"
        )

    observer = _CoalescedRefreshFilter(window, nav.panel, refresh_feedback)
    window.installEventFilter(observer)
    nav.panel.installEventFilter(observer)

    def _on_text_changed(raw: str) -> None:
        text = raw.strip() or SHORT_NAV_TEXT
        detail_item.setText(text)
        detail_item.setToolTip(text)
        observer.schedule()

    def _on_content_min_changed(val: int) -> None:
        overview_page.setMinimumWidth(int(val))
        overview_page.updateGeometry()
        window.stackedWidget.updateGeometry()
        observer.schedule()

    for sw in controls:
        sw.checkedChanged.connect(observer.schedule)
    nav_text_edit.textChanged.connect(_on_text_changed)
    short_btn.clicked.connect(lambda _c=False: nav_text_edit.setText(SHORT_NAV_TEXT))
    long_btn.clicked.connect(lambda _c=False: nav_text_edit.setText(LONG_NAV_TEXT))
    cmin_slider.valueChanged.connect(_on_content_min_changed)
    nav.displayModeChanged.connect(observer.schedule)
    window.stackedWidget.currentChanged.connect(observer.schedule)

    refresh_feedback()
    window._adaptiveNavObserver = observer
    return window
