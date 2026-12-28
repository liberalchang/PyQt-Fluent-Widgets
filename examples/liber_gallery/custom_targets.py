# coding:utf-8
"""Target-level interactive preview factories for the 36 enhanced/custom Gallery entries.

Public contract:
    create_target(item: dict, parent: Optional[QWidget] = None) -> QWidget

- Unsplit single-control demos and leading ``targetKey == ""`` default entries
  delegate to ``previews.create_preview_widget(item['previewFactory'], parent)``.
- Split controls return focused, interactive widgets without wrapping the whole
  original multi-control page.
- Optional heavy dependencies (NumPy / Vispy / WebEngine / M14-M16 demos) are
  imported lazily inside each factory and degrade cleanly on ImportError.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    Action,
    BodyLabel,
    CaptionLabel,
    CardWidget,
    EmptyState,
    FluentIcon,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SearchLineEdit,
    StrongBodyLabel,
    SubtitleLabel,
    ToolButton,
)

from .previews import _wrap_card, build_dependency_fallback, create_preview_widget
from .extended_items import extensions

_EXTENSIONS = {
    (entry, spec["targetKey"]): (spec["displayName"], spec["summary"])
    for entry, spec in extensions()
}


def _attach_windows_cleanup(outer: QWidget, windows: List[QWidget]) -> None:
    outer._cleaned = False
    outer._spawned_windows = windows

    def _cleanup() -> None:
        if outer._cleaned:
            return
        outer._cleaned = True
        for w in list(windows):
            try:
                w.close()
                w.deleteLater()
            except Exception:
                pass
        windows.clear()

    outer.cleanup = _cleanup


# ---------------- enhanced-inputs ----------------
def _target_label_line_edit(parent=None) -> QWidget:
    from qfluentwidgets import LabelLineEdit

    outer, lay = _wrap_card("LabelLineEdit 前后缀标签输入框", "支持固定前缀与后缀显示，适合域名、端口、单位录入。", parent)
    le_url = LabelLineEdit(outer, prefix="https://", suffix=".com")
    le_url.setPlaceholderText("输入域名")
    le_url.setText("github")
    le_port = LabelLineEdit(outer, prefix="端口", suffix="TCP")
    le_port.setText("8080")
    readout = CaptionLabel("当前值：github / 8080", outer)

    def _upd(*_a):
        readout.setText(f"当前值：{le_url.text()} / {le_port.text()}")

    le_url.textChanged.connect(_upd)
    le_port.textChanged.connect(_upd)
    lay.addWidget(le_url)
    lay.addWidget(le_port)
    lay.addWidget(readout)
    outer.labelLineEdit = le_url
    return outer


def _target_clickable_slider(parent=None) -> QWidget:
    from qfluentwidgets import ClickableSlider

    outer, lay = _wrap_card("ClickableSlider 可点击跳转滑动条", "点击轨道任意位置可直接跳转至对应数值。", parent)
    slider = ClickableSlider(Qt.Horizontal, outer)
    slider.setRange(0, 100)
    slider.setValue(35)
    readout = BodyLabel("当前值：35", outer)
    slider.valueChanged.connect(lambda v: readout.setText(f"当前值：{v}"))
    lay.addWidget(slider)
    lay.addWidget(readout)
    outer.slider = slider
    return outer


def _target_tool_tip_slider(parent=None) -> QWidget:
    from qfluentwidgets import ToolTipSlider

    outer, lay = _wrap_card("ToolTipSlider 浮标提示滑动条", "拖动或悬停时在滑块上方显示实时数值浮标。", parent)
    slider = ToolTipSlider(Qt.Horizontal, outer)
    slider.setRange(0, 100)
    slider.setValue(60)
    readout = BodyLabel("当前值：60", outer)
    slider.valueChanged.connect(lambda v: readout.setText(f"当前值：{v}"))
    lay.addWidget(slider)
    lay.addWidget(readout)
    outer.slider = slider
    return outer


# ---------------- color-pickers ----------------
def _target_circle_color_picker(parent=None) -> QWidget:
    from qfluentwidgets import CircleColorPicker

    outer, lay = _wrap_card("CircleColorPicker 预设色环选择器", "点击圆形色块快速切换主题颜色。", parent)
    status = StrongBodyLabel("当前颜色：#009faa", outer)
    picker = CircleColorPicker(["#009faa", "#0078d4", "#107c10", "#d83b01", "#744da9", "#e81123"], parent=outer)
    picker.colorChanged.connect(lambda c: status.setText(f"当前颜色：{QColor(c).name()}"))
    lay.addWidget(picker)
    lay.addWidget(status)
    outer.picker = picker
    return outer


def _target_color_button(parent=None) -> QWidget:
    from qfluentwidgets import ColorButton

    outer, lay = _wrap_card("ColorButton 颜色按钮", "带当前色预览块的拾色按钮，点击弹出颜色对话框。", parent)
    status = StrongBodyLabel("当前颜色：#009faa", outer)
    btn = ColorButton("#009faa", "选择主色调", outer, icon=FluentIcon.PALETTE)
    btn.colorChanged.connect(lambda c: status.setText(f"当前颜色：{QColor(c).name()}"))
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    outer.colorButton = btn
    return outer


def _target_screen_color_picker(parent=None) -> QWidget:
    from qfluentwidgets import ScreenColorPicker

    outer, lay = _wrap_card("ScreenColorPicker 屏幕吸管", "点击启动屏幕像素采样（离屏环境下可交互验证状态）。", parent)
    status = StrongBodyLabel("当前颜色：#0078d4", outer)
    picker = ScreenColorPicker(QColor("#0078d4"), outer)
    picker.colorChanged.connect(lambda c: status.setText(f"当前颜色：{QColor(c).name()}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(status)
    outer.picker = picker
    return outer


def _target_color_palette(parent=None) -> QWidget:
    from qfluentwidgets import ColorPalette

    outer, lay = _wrap_card("ColorPalette 调色板", "内嵌展示主题色与扩展色块的调色面板。", parent)
    status = StrongBodyLabel("当前颜色：未选择", outer)
    palette = ColorPalette(parent=outer)
    palette.colorSelected.connect(lambda c: status.setText(f"当前颜色：{QColor(c).name()}"))
    lay.addWidget(palette)
    lay.addWidget(status)
    outer.palette = palette
    return outer


def _target_drop_down_color_palette(parent=None) -> QWidget:
    from qfluentwidgets import DropDownColorPalette

    outer, lay = _wrap_card("DropDownColorPalette 下拉调色板", "工具按钮形态的下拉调色板，适合紧凑工具栏。", parent)
    status = StrongBodyLabel("当前颜色：未选择", outer)
    btn = DropDownColorPalette(FluentIcon.BRUSH, outer)
    btn.colorSelected.connect(lambda c: status.setText(f"当前颜色：{QColor(c).name()}"))
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    outer.dropDownPalette = btn
    return outer


# ---------------- adaptive-layout ----------------
def _target_adaptive_layout(parent=None) -> QWidget:
    from qfluentwidgets import AdaptiveLayout

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 14, 16, 14)
    tip = CaptionLabel("AdaptiveLayout：根据容器宽度在宽/中/窄断点间自动重排。", outer)
    lay.addWidget(tip)

    host = QWidget(outer)
    al = AdaptiveLayout(host)
    for i in range(4):
        card = CardWidget(host)
        cl = QVBoxLayout(card)
        cl.addWidget(StrongBodyLabel(f"区块 #{i + 1}", card))
        cl.addWidget(CaptionLabel("自适应断点单元", card))
        al.addWidget(card)
    lay.addWidget(host, 1)
    outer.adaptiveLayout = al
    return outer


def _target_adaptive_grid_layout(parent=None) -> QWidget:
    from qfluentwidgets import AdaptiveGridLayout

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.addWidget(CaptionLabel("AdaptiveGridLayout：随容器宽度自动切换列数（等高卡片）。", outer))

    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setStyleSheet("ScrollArea, QScrollArea { border: none; background: transparent; }")
    scroll.viewport().setStyleSheet("background: transparent;")
    content = QWidget(scroll)
    content.setObjectName("adaptiveGridScrollHost")
    content.setStyleSheet("#adaptiveGridScrollHost { background: transparent; }")
    grid = AdaptiveGridLayout(content, minItemWidth=160, equalRowHeight=True)
    for i in range(6):
        card = CardWidget(content)
        cl = QVBoxLayout(card)
        cl.addWidget(StrongBodyLabel(f"卡片 #{i + 1}", card))
        cl.addWidget(CaptionLabel("响应式等高网格单元", card))
        grid.addWidget(card)
    scroll.setWidget(content)
    lay.addWidget(scroll, 1)
    outer.adaptiveGridLayout = grid
    return outer


def _target_adaptive_panel(parent=None) -> QWidget:
    from qfluentwidgets import AdaptivePanel

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(12, 12, 12, 12)
    panel = AdaptivePanel(outer, panelTitle="属性面板", panelSide="right")
    main_card = CardWidget(panel)
    ml = QVBoxLayout(main_card)
    ml.addStretch(1)
    ml.addWidget(SubtitleLabel("主内容区域", main_card), 0, Qt.AlignHCenter)
    ml.addWidget(CaptionLabel("窄屏下右侧面板自动收缩为抽屉。", main_card), 0, Qt.AlignHCenter)
    ml.addStretch(1)

    side_card = CardWidget(panel)
    sl = QVBoxLayout(side_card)
    sl.addWidget(StrongBodyLabel("AdaptivePanel 侧栏", side_card))
    sl.addWidget(BodyLabel("可放置过滤器、检查器或上下文属性。", side_card))
    sl.addStretch(1)

    panel.setContentWidget(main_card)
    panel.setPanelWidget(side_card)
    lay.addWidget(panel, 1)
    outer.adaptivePanel = panel
    return outer


# ---------------- fluent-splitter ----------------
def _target_fluent_splitter(parent=None) -> QWidget:
    from qfluentwidgets import FluentSplitter

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(14, 14, 14, 14)
    lay.addWidget(StrongBodyLabel("FluentSplitter（带折叠按钮与主题化手柄）", outer))
    sp = FluentSplitter(Qt.Horizontal, outer)
    for title in ("左侧导航", "主工作区", "属性检查"):
        c = CardWidget(sp)
        cl = QVBoxLayout(c)
        cl.addStretch(1)
        cl.addWidget(BodyLabel(title, c), 0, Qt.AlignHCenter)
        cl.addStretch(1)
        sp.addWidget(c)
    sp.setSizes([200, 460, 220])
    lay.addWidget(sp, 1)
    outer.splitter = sp
    return outer


def _target_drag_only_splitter(parent=None) -> QWidget:
    from qfluentwidgets import DragOnlySplitter

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(14, 14, 14, 14)
    lay.addWidget(StrongBodyLabel("DragOnlySplitter（极简拖拽手柄）", outer))
    sp = DragOnlySplitter(Qt.Horizontal, outer)
    for title in ("日志输出", "控制台"):
        c = CardWidget(sp)
        cl = QVBoxLayout(c)
        cl.addStretch(1)
        cl.addWidget(BodyLabel(title, c), 0, Qt.AlignHCenter)
        cl.addStretch(1)
        sp.addWidget(c)
    sp.setSizes([380, 380])
    lay.addWidget(sp, 1)
    outer.splitter = sp
    return outer


# ---------------- command-bar-variants ----------------
def _make_command_bar_card(title: str, cls_getter: Callable[[], type], *, vertical: bool = False, parent=None) -> QWidget:
    bar_cls = cls_getter()
    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 16, 16, 16)
    lay.setSpacing(10)

    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 16, 18, 16)
    cl.setSpacing(10)
    cl.addWidget(StrongBodyLabel(title, card))

    status = CaptionLabel("点击任意命令按钮测试响应", card)
    bar = bar_cls(card)
    for ic, text in (
        (FluentIcon.ADD, "新建"),
        (FluentIcon.EDIT, "编辑"),
        (FluentIcon.SAVE, "保存"),
        (FluentIcon.SHARE, "分享"),
        (FluentIcon.DELETE, "删除"),
    ):
        bar.addAction(Action(ic, text, triggered=lambda _c=False, t=text: status.setText(f"触发：{t}")))
    if vertical:
        if hasattr(bar, "resizeToSuitableHeight"):
            bar.resizeToSuitableHeight()
        bar.setMinimumHeight(240)
        cl.addWidget(bar, 0, Qt.AlignHCenter)
    else:
        cl.addWidget(bar)
    cl.addWidget(status)
    lay.addWidget(card)
    lay.addStretch(1)
    outer.commandBar = bar
    outer.statusLabel = status
    return outer


def _target_responsive_command_bar(parent=None) -> QWidget:
    from qfluentwidgets import ResponsiveCommandBar

    return _make_command_bar_card("ResponsiveCommandBar（自动溢出）", lambda: ResponsiveCommandBar, parent=parent)


def _target_vertical_command_bar(parent=None) -> QWidget:
    from qfluentwidgets import VerticalCommandBar

    return _make_command_bar_card("VerticalCommandBar（垂直命令栏）", lambda: VerticalCommandBar, vertical=True, parent=parent)


def _target_movable_command_bar(parent=None) -> QWidget:
    from qfluentwidgets import MovableCommandBar

    return _make_command_bar_card("MovableCommandBar（可拖拽排序）", lambda: MovableCommandBar, parent=parent)


def _target_vertical_command_bar_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.command_bar_views import VerticalCommandBarView

    return _make_command_bar_card("VerticalCommandBarView（垂直浮出命令栏）", lambda: VerticalCommandBarView, vertical=True, parent=parent)


def _target_responsive_command_bar_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.command_bar_views import ResponsiveCommandBarView

    return _make_command_bar_card("ResponsiveCommandBarView（响应式浮出命令栏）", lambda: ResponsiveCommandBarView, parent=parent)


def _target_movable_command_bar_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.command_bar_views import MovableCommandBarView

    return _make_command_bar_card("MovableCommandBarView（可拖拽浮出命令栏）", lambda: MovableCommandBarView, parent=parent)


# ---------------- tool-panel ----------------
def _make_tool_panel_card(
    title: str,
    panel_factory: Callable[[QWidget], QWidget],
    *,
    vertical: bool = False,
    parent=None,
) -> QWidget:
    from qfluentwidgets import DrawIcon

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 16, 16, 16)
    lay.setSpacing(10)

    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 16, 18, 16)
    cl.setSpacing(10)
    cl.addWidget(StrongBodyLabel(title, card))

    status = BodyLabel("请选择工具按钮", card)
    panel = panel_factory(card)
    tool_defs = [
        {"icon": DrawIcon.CURSOR, "tooltip": "选择", "text": "选择"},
        {"icon": DrawIcon.LINE, "tooltip": "直线", "text": "直线"},
        {"icon": DrawIcon.RECTANGLE, "tooltip": "矩形", "text": "矩形"},
        {"icon": DrawIcon.CIRCLE, "tooltip": "圆形", "text": "圆形"},
        {"icon": DrawIcon.POLYGON, "tooltip": "多边形", "text": "多边形"},
        {"icon": FluentIcon.ZOOM_IN, "tooltip": "放大", "text": "放大"},
    ]
    for td in tool_defs:
        btn = panel.addTool(dict(td))
        tip = td["tooltip"]
        btn.clicked.connect(lambda _c=False, t=tip: status.setText(f"当前工具：{t}"))

    if vertical:
        if hasattr(panel, "resizeToSuitableHeight"):
            panel.resizeToSuitableHeight()
        panel.setMinimumHeight(max(220, panel.sizeHint().height()))
        panel.setMinimumWidth(52)
        cl.addWidget(panel, 0, Qt.AlignHCenter)
    else:
        if hasattr(panel, "resizeToSuitableWidth"):
            panel.resizeToSuitableWidth()
        elif hasattr(panel, "resizeToSuitableSize"):
            panel.resizeToSuitableSize()
        panel.setMinimumHeight(56)
        cl.addWidget(panel)

    cl.addWidget(status)
    lay.addWidget(card)
    lay.addStretch(1)
    outer.toolPanel = panel
    outer.statusLabel = status
    return outer


def _target_vertical_tool_panel(parent=None) -> QWidget:
    from qfluentwidgets import VerticalToolPanel

    return _make_tool_panel_card("VerticalToolPanel", VerticalToolPanel, vertical=True, parent=parent)


def _target_vertical_tool_panel_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.tool_panel_views import VerticalToolPanelView

    return _make_tool_panel_card("VerticalToolPanelView", VerticalToolPanelView, vertical=True, parent=parent)


def _target_horizontal_tool_panel_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.tool_panel_views import HorizontalToolPanelView

    return _make_tool_panel_card("HorizontalToolPanelView", HorizontalToolPanelView, vertical=False, parent=parent)


def _target_scrollable_tool_panel_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.tool_panel_views import ScrollableToolPanelView

    return _make_tool_panel_card(
        "ScrollableToolPanelView",
        lambda p: ScrollableToolPanelView(Qt.Horizontal, p),
        vertical=False,
        parent=parent,
    )


def _target_responsive_tool_panel_view(parent=None) -> QWidget:
    from qfluentwidgets.components.widgets.tool_panel_views import ResponsiveToolPanelView

    return _make_tool_panel_card(
        "ResponsiveToolPanelView",
        lambda p: ResponsiveToolPanelView(Qt.Horizontal, p),
        vertical=False,
        parent=parent,
    )


# ---------------- drawer-window ----------------
def _target_drawer(parent=None) -> QWidget:
    from qfluentwidgets import Drawer

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 16, 16, 16)
    lay.setSpacing(10)

    stage = CardWidget(outer)
    stage.setMinimumHeight(260)
    sl = QVBoxLayout(stage)
    sl.addStretch(1)
    sl.addWidget(SubtitleLabel("Drawer 容器演示区（点击按钮滑出抽屉）", stage), 0, Qt.AlignHCenter)
    sl.addStretch(1)

    drawer_left = Drawer(stage, "left")
    drawer_left.set_title("左侧抽屉")
    drawer_left.content_layout.setContentsMargins(14, 10, 14, 14)
    drawer_left.content_layout.addWidget(BodyLabel("可放置导航或过滤条件。", drawer_left.content_widget))
    drawer_left.content_layout.addStretch(1)
    close_l = PushButton("收起", drawer_left.content_widget)
    close_l.clicked.connect(lambda _checked=False: drawer_left.hide_drawer())
    drawer_left.content_layout.addWidget(close_l)

    drawer_right = Drawer(stage, "right")
    drawer_right.set_title("右侧抽屉")
    drawer_right.content_layout.setContentsMargins(14, 10, 14, 14)
    drawer_right.content_layout.addWidget(BodyLabel("可放置属性或日志详情。", drawer_right.content_widget))
    drawer_right.content_layout.addStretch(1)
    close_r = PushButton("收起", drawer_right.content_widget)
    close_r.clicked.connect(lambda _checked=False: drawer_right.hide_drawer())
    drawer_right.content_layout.addWidget(close_r)

    btns = QHBoxLayout()
    btn_l = PushButton("打开左侧 Drawer", outer)
    btn_r = PushButton("打开右侧 Drawer", outer)
    btn_l.clicked.connect(lambda _checked=False: drawer_left.show_drawer())
    btn_r.clicked.connect(lambda _checked=False: drawer_right.show_drawer())
    btns.addWidget(btn_l)
    btns.addWidget(btn_r)
    btns.addStretch(1)
    lay.addLayout(btns)
    lay.addWidget(stage, 1)
    outer.drawerLeft = drawer_left
    outer.drawerRight = drawer_right
    outer.openLeftButton = btn_l
    outer.openRightButton = btn_r
    return outer


def _target_window_material(parent=None) -> QWidget:
    from .pages.window_material_page import WindowMaterialPage

    top = parent.window() if parent is not None else None
    ctrl_factory = getattr(top, "_controller_factory", None) if top is not None else None
    surface_resolver = getattr(top, "_surface_resolver", None) if top is not None else None
    effects_checker = getattr(top, "_effects_checker", None) if top is not None else None
    page = WindowMaterialPage(
        parent,
        controller_factory=ctrl_factory,
        surface_resolver=surface_resolver,
        effects_checker=effects_checker,
    )
    page._disable_gallery_cache = True
    return page


def _build_drawer_window_demo() -> QWidget:
    from qfluentwidgets import DrawerWindow

    dw = DrawerWindow()
    dw.setWindowTitle("DrawerWindow 示例")
    dw.resize(820, 520)

    central = QWidget(dw)
    cl = QVBoxLayout(central)
    cl.setContentsMargins(24, 24, 24, 24)
    cl.setSpacing(14)

    card = CardWidget(central)
    card_lay = QVBoxLayout(card)
    card_lay.setContentsMargins(20, 18, 20, 18)
    card_lay.setSpacing(10)
    card_lay.addWidget(SubtitleLabel("DrawerWindow 抽屉主窗口", card))
    card_lay.addWidget(BodyLabel("点击下方按钮从左侧或右侧滑出抽屉，点击遮罩、关闭按钮或按 Esc 收起。", card))

    btn_row = QHBoxLayout()
    open_l = PrimaryPushButton("打开左侧抽屉", card)
    open_r = PushButton("打开右侧抽屉", card)
    open_l.clicked.connect(lambda _checked=False: dw.show_drawer("left", 280, "左侧导航抽屉"))
    open_r.clicked.connect(lambda _checked=False: dw.show_drawer("right", 300, "右侧属性抽屉"))
    btn_row.addWidget(open_l)
    btn_row.addWidget(open_r)
    btn_row.addStretch(1)
    card_lay.addLayout(btn_row)
    cl.addWidget(card)
    cl.addStretch(1)

    for drawer, text, btn_text in (
        (dw.left_drawer, "左侧抽屉可放置导航菜单、筛选条件或快捷入口。", "关闭左侧抽屉"),
        (dw.right_drawer, "右侧抽屉可放置属性检查器、详情或日志面板。", "关闭右侧抽屉"),
    ):
        drawer.content_layout.setContentsMargins(16, 12, 16, 16)
        drawer.content_layout.setSpacing(10)
        desc = BodyLabel(text, drawer.content_widget)
        desc.setWordWrap(True)
        drawer.content_layout.addWidget(desc)
        drawer.content_layout.addStretch(1)
        close_btn = PushButton(btn_text, drawer.content_widget)
        close_btn.clicked.connect(lambda _checked=False, d=drawer: d.hide_drawer())
        drawer.content_layout.addWidget(close_btn)

    dw.set_central_widget(central)
    dw._open_left_btn = open_l
    dw._open_right_btn = open_r
    return dw


def _target_drawer_window(parent=None) -> QWidget:
    outer, lay = _wrap_card(
        "DrawerWindow 抽屉主窗口",
        "支持左右滑出抽屉容器的独立窗口框架。点击下方按钮按需启动独立窗口。",
        parent,
    )
    spawned: List[QWidget] = []
    status = CaptionLabel("尚未启动独立 DrawerWindow。", outer)
    btn = PrimaryPushButton("启动独立 DrawerWindow", outer, FluentIcon.APPLICATION)

    def _launch() -> QWidget:
        dw = _build_drawer_window_demo()
        spawned.append(dw)
        dw.show()
        status.setText("已启动 DrawerWindow（关闭或切换页面时自动清理）。")
        return dw

    btn.clicked.connect(lambda _checked=False: _launch())
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    outer._launch_button = btn
    outer._launch_window = _launch
    _attach_windows_cleanup(outer, spawned)
    return outer


# ---------------- state-feedback ----------------
def _target_state_view(parent=None) -> QWidget:
    from qfluentwidgets import StateView, ViewState

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)

    btns = QHBoxLayout()
    content = CardWidget(outer)
    cl = QVBoxLayout(content)
    cl.addWidget(StrongBodyLabel("正常数据内容已就绪。", content))
    cl.addWidget(CaptionLabel("点击上方按钮在五种状态间切换。", content))
    cl.addStretch(1)

    sv = StateView(content=content, state=ViewState.CONTENT, parent=outer)
    sv.configureState(ViewState.EMPTY, title="暂无数据", description="当前列表为空。", icon=FluentIcon.DOCUMENT)
    sv.configureState(ViewState.ERROR, title="加载失败", description="请点击重试恢复。", icon=FluentIcon.CANCEL)
    sv.setRetryCallback(lambda: sv.setState(ViewState.CONTENT))

    for st, label in (
        (ViewState.CONTENT, "正常"),
        (ViewState.LOADING, "加载中"),
        (ViewState.EMPTY, "空态"),
        (ViewState.ERROR, "错误"),
        (ViewState.OFFLINE, "离线"),
    ):
        b = PushButton(label, outer)
        b.clicked.connect(lambda _c=False, s=st: sv.setState(s))
        btns.addWidget(b)
    btns.addStretch(1)
    lay.addLayout(btns)
    lay.addWidget(sv, 1)
    outer.stateView = sv
    return outer


def _target_empty_state(parent=None) -> QWidget:
    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 14, 16, 14)
    status = CaptionLabel("点击缺省页操作按钮测试重试回调。", outer)
    empty = EmptyState(
        title="暂无匹配数据",
        description="当前筛选条件下没有记录，可点击下方按钮恢复。",
        icon=FluentIcon.DOCUMENT,
        parent=outer,
    )
    empty.setPrimaryAction("重新加载", lambda: status.setText("已触发 EmptyState 操作回调！"))
    lay.addWidget(empty, 1)
    lay.addWidget(status)
    outer.emptyState = empty
    return outer


def _target_skeleton(parent=None) -> QWidget:
    from qfluentwidgets import Skeleton, SkeletonShape

    outer, lay = _wrap_card("Skeleton 骨架屏", "在数据加载阶段提供文本、矩形与圆形占位反馈。", parent)
    row = QHBoxLayout()
    avatar_sk = Skeleton(SkeletonShape.CIRCLE, outer, width=48, height=48, animated=False)
    text_sk = Skeleton(SkeletonShape.TEXT, outer, lines=3, animated=False)
    row.addWidget(avatar_sk, 0, Qt.AlignTop)
    row.addWidget(text_sk, 1)
    rect_sk = Skeleton(SkeletonShape.RECT, outer, height=72, radius=8, animated=False)
    lay.addLayout(row)
    lay.addWidget(rect_sk)
    outer.skeleton = text_sk
    return outer


# ---------------- status-indicators ----------------
def _target_status_badge(parent=None) -> QWidget:
    from qfluentwidgets import StatusBadge, StatusLevel

    outer, lay = _wrap_card("StatusBadge 语义状态徽标", "带语义圆点与等级配色的轻量状态指示器。", parent)
    row = QHBoxLayout()
    for text, lvl in (
        ("就绪", StatusLevel.SUCCESS),
        ("进行中", StatusLevel.INFO),
        ("警告", StatusLevel.WARNING),
        ("错误", StatusLevel.ERROR),
        ("默认", StatusLevel.NEUTRAL),
    ):
        row.addWidget(StatusBadge(text, level=lvl, parent=outer, showDot=True))
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _target_tag(parent=None) -> QWidget:
    from qfluentwidgets import Tag, TagVariant

    outer, lay = _wrap_card("Tag 语义标签", "支持可勾选、可关闭与多种语义配色。", parent)
    status = CaptionLabel("点击标签可切换选中态，点击 × 可关闭。", outer)
    row = QHBoxLayout()
    for text, var in (
        ("PCD", TagVariant.INFO),
        ("GLB", TagVariant.SUCCESS),
        ("PLY", TagVariant.ACCENT),
        ("IMG", TagVariant.WARNING),
    ):
        tag = Tag(text, variant=var, parent=outer, checkable=True, closable=True)
        tag.toggled.connect(lambda on, t=text: status.setText(f"标签 {t} 选中：{on}"))
        tag.closed.connect(lambda t=text: status.setText(f"已关闭标签：{t}"))
        row.addWidget(tag)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(status)
    return outer


def _target_status_bar(parent=None) -> QWidget:
    from qfluentwidgets import StatusBadge, StatusBar, StatusLevel

    outer, lay = _wrap_card("StatusBar 底部状态栏", "支持持久消息、临时通知与右侧常驻状态控件。", parent)
    sb = StatusBar(outer)
    sb.setPersistentMessage("5 个图层 · 5 个可见 · 就绪")
    sb.addPermanentWidget(StatusBadge("在线", level=StatusLevel.SUCCESS, parent=sb, showDot=True))
    btn = PushButton("发送临时通知", outer)
    btn.clicked.connect(lambda: sb.showMessage("已保存 1 项修改", 2500))
    lay.addWidget(sb)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    outer.statusBar = sb
    return outer


# ---------------- extra-icons ----------------
def _build_single_icon_browser(cls_name: str, enum_cls, parent=None) -> QWidget:
    all_items = list(enum_cls)
    page_size = 60

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(12, 12, 12, 12)
    lay.setSpacing(8)

    bar = QHBoxLayout()
    title_lbl = StrongBodyLabel(f"{cls_name} ({len(all_items)})", outer)
    search = SearchLineEdit(outer)
    search.setPlaceholderText("按图标名搜索（如 HOME / EDIT / PLUS / ARROW）…")
    search.setClearButtonEnabled(True)
    prev_btn = PushButton("上一页", outer)
    page_label = CaptionLabel("", outer)
    next_btn = PushButton("下一页", outer)
    copied_label = CaptionLabel("点击任意图标可复制枚举名", outer)
    bar.addWidget(title_lbl)
    bar.addWidget(search, 1)
    bar.addWidget(prev_btn)
    bar.addWidget(page_label)
    bar.addWidget(next_btn)
    lay.addLayout(bar)

    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setStyleSheet("ScrollArea, QScrollArea { border: none; background: transparent; }")
    scroll.viewport().setStyleSheet("background: transparent;")
    grid_host = QWidget(scroll)
    grid_host.setObjectName("singleIconGridHost")
    grid_host.setStyleSheet("#singleIconGridHost { background: transparent; }")
    grid = QGridLayout(grid_host)
    grid.setSpacing(6)
    scroll.setWidget(grid_host)
    lay.addWidget(scroll, 1)
    lay.addWidget(copied_label)

    state = {"page": 0, "query": ""}

    def _render() -> None:
        while grid.count():
            it = grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        q = state["query"].strip().lower()
        items = [ic for ic in all_items if not q or q in ic.name.lower()]
        total = len(items)
        max_page = max(0, (total - 1) // page_size) if total else 0
        state["page"] = max(0, min(state["page"], max_page))
        start = state["page"] * page_size
        slice_items = items[start : start + page_size]

        prev_btn.setEnabled(state["page"] > 0)
        next_btn.setEnabled(state["page"] < max_page)
        page_label.setText(f"{state['page'] + 1}/{max_page + 1} · {total} 个" if total else "0 个")

        if not slice_items:
            grid.addWidget(
                EmptyState(title="未匹配图标", description="请调整搜索词。", icon=FluentIcon.SEARCH, parent=grid_host),
                0,
                0,
            )
            return

        cols = 6
        for idx, ic in enumerate(slice_items):
            card = CardWidget(grid_host)
            card.setFixedHeight(76)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(6, 6, 6, 6)
            cl.setSpacing(2)
            btn = ToolButton(ic, card)
            ref_str = f"{cls_name}.{ic.name}"
            btn.setToolTip(f"{ref_str}（点击复制）")

            def _copy(_checked=False, text=ref_str):
                cb = QApplication.clipboard()
                if cb is not None:
                    cb.setText(text)
                copied_label.setText(f"已复制：{text}")

            btn.clicked.connect(_copy)
            name_lbl = CaptionLabel(ic.name, card)
            name_lbl.setAlignment(Qt.AlignCenter)
            cl.addWidget(btn, 0, Qt.AlignHCenter)
            cl.addWidget(name_lbl)
            grid.addWidget(card, idx // cols, idx % cols)

    search.textChanged.connect(lambda txt: (state.update({"query": txt, "page": 0}), _render()))
    prev_btn.clicked.connect(lambda: (state.update({"page": state["page"] - 1}), _render()))
    next_btn.clicked.connect(lambda: (state.update({"page": state["page"] + 1}), _render()))
    _render()

    outer.searchEdit = search
    outer.iconGrid = grid
    outer.iconCount = len(all_items)
    return outer


def _target_ant_design_icon(parent=None) -> QWidget:
    from qfluentwidgets import AntDesignIcon

    return _build_single_icon_browser("AntDesignIcon", AntDesignIcon, parent)


def _target_draw_icon(parent=None) -> QWidget:
    from qfluentwidgets import DrawIcon

    return _build_single_icon_browser("DrawIcon", DrawIcon, parent)


def _target_fluent_icon(parent=None) -> QWidget:
    return _build_single_icon_browser("FluentIcon", FluentIcon, parent)


# ---------------- ai-cards-diff ----------------
def _target_tool_call_card(parent=None) -> QWidget:
    from qfluentwidgets import ToolCallCard, ToolCallStatus

    outer, lay = _wrap_card("ToolCallCard 工具调用卡片", "展示工具名称、状态、耗时、参数与结果。", parent)
    card = ToolCallCard(
        "sync_liber_docs.py",
        outer,
        status=ToolCallStatus.SUCCEEDED,
        durationMs=48,
        arguments={"mode": "check"},
        result={"entries": 53},
        expanded=True,
    )
    lay.addWidget(card)
    outer.toolCallCard = card
    return outer


def _target_diff_view(parent=None) -> QWidget:
    from qfluentwidgets import DiffView, DiffViewMode

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)

    diff_text = (
        "--- a/top_nav.py\n"
        "+++ b/top_nav.py\n"
        "@@ -1,3 +1,3 @@\n"
        " nav = TopNavigationBar()\n"
        "-nav.setItemStyle('card')\n"
        "+nav.setItemStyle('light')\n"
    )
    dv = DiffView(diff_text, outer, mode=DiffViewMode.UNIFIED, maxHeight=260)
    btns = QHBoxLayout()
    b_uni = PushButton("统一视图 (UNIFIED)", outer)
    b_sbs = PushButton("并排视图 (SPLIT)", outer)
    b_uni.clicked.connect(lambda: dv.setViewMode(DiffViewMode.UNIFIED))
    b_sbs.clicked.connect(lambda: dv.setViewMode(DiffViewMode.SPLIT))
    btns.addWidget(b_uni)
    btns.addWidget(b_sbs)
    btns.addStretch(1)
    lay.addLayout(btns)
    lay.addWidget(dv, 1)
    outer.diffView = dv
    return outer


def _target_approval_card(parent=None) -> QWidget:
    from qfluentwidgets import ApprovalCard

    outer, lay = _wrap_card("ApprovalCard 人工审批卡片", "用于确认或拒绝高风险操作。", parent)
    status = CaptionLabel("等待人工决策…", outer)
    card = ApprovalCard(
        "更新文档站导航",
        "向 docs/site/index.html 与 app.js 写入分组入口。",
        outer,
        riskLevel="low",
    )
    card.approved.connect(lambda: status.setText("已批准执行"))
    card.rejected.connect(lambda: status.setText("已拒绝执行"))
    lay.addWidget(card)
    lay.addWidget(status)
    outer.approvalCard = card
    return outer


def _target_citation_view(parent=None) -> QWidget:
    from qfluentwidgets import CitationItem, CitationView

    outer, lay = _wrap_card("CitationView 引用来源列表", "展示可点击的回答参考来源。", parent)
    status = CaptionLabel("点击任意引用条目查看编号。", outer)
    view = CitationView(
        [
            CitationItem(1, "项目分析与开发规划", "docs/项目分析与开发规划.md", "3.1 / 4.2 规划说明"),
            CitationItem(2, "Vispy 多格式三维场景组件方案", "docs/Vispy多格式三维场景组件方案.md", "2.3 界面与属性面板"),
        ],
        outer,
    )
    view.citationActivated.connect(lambda idx: status.setText(f"已激活引用 #{idx}"))
    lay.addWidget(view)
    lay.addWidget(status)
    outer.citationView = view
    return outer


# ---------------- chat-native ----------------
def _target_chat_conversation_view(parent=None) -> QWidget:
    from qfluentwidgets import ChatConversationView, ChatRole

    outer = QWidget(parent)
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(12, 12, 12, 12)
    conv = ChatConversationView(outer)
    conv.addMessage(ChatRole.USER, "请展示原生纯 Qt 对话控件。")
    conv.addMessage(
        ChatRole.ASSISTANT,
        [
            "以下是 `ChatConversationView` 内的代码块示例：",
            ("python", "from qfluentwidgets import ChatConversationView, ChatRole\nconv = ChatConversationView()\n"),
        ],
        show_actions=True,
    )
    lay.addWidget(conv, 1)
    outer.conversationView = conv
    return outer


def _target_chat_message_widget(parent=None) -> QWidget:
    from qfluentwidgets import ChatMessageWidget, ChatRole

    outer, lay = _wrap_card("ChatMessageWidget 单条对话消息", "承载单条用户或助手消息（含操作栏）。", parent)
    msg_user = ChatMessageWidget(ChatRole.USER, "请说明纯 Qt 对话组件的优点。", parent=outer)
    msg_asst = ChatMessageWidget(
        ChatRole.ASSISTANT,
        "无需 WebEngine 依赖，启动快、主题同步一致，适合轻量桌面工具。",
        show_actions=True,
        parent=outer,
    )
    lay.addWidget(msg_user)
    lay.addWidget(msg_asst)
    return outer


def _target_code_block_widget(parent=None) -> QWidget:
    from qfluentwidgets import CodeBlockWidget

    outer, lay = _wrap_card("CodeBlockWidget 代码块控件", "原生代码块容器，支持语言标识与一键复制。", parent)
    code = CodeBlockWidget(
        "python",
        "from qfluentwidgets import CodeBlockWidget\n\nblock = CodeBlockWidget('python', 'print(42)')\n",
        outer,
    )
    lay.addWidget(code)
    outer.codeBlock = code
    return outer


def _target_chat_bubble(parent=None) -> QWidget:
    from qfluentwidgets import ChatBubble, ChatRole

    outer, lay = _wrap_card("ChatBubble 对话气泡", "区分用户与助手语义配色的消息气泡。", parent)
    row = QHBoxLayout()
    b_user = ChatBubble(ChatRole.USER, outer)
    b_user.setMinimumWidth(200)
    b_user.addText("用户消息气泡示例")
    b_asst = ChatBubble(ChatRole.ASSISTANT, outer)
    b_asst.setMinimumWidth(200)
    b_asst.addText("助手消息气泡示例")
    row.addWidget(b_user)
    row.addWidget(b_asst)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


_SPLIT_FACTORIES: Dict[Tuple[str, str], Callable[[Optional[QWidget]], QWidget]] = {
    # enhanced-inputs
    ("enhanced-inputs", "label-line-edit"): _target_label_line_edit,
    ("enhanced-inputs", "clickable-slider"): _target_clickable_slider,
    ("enhanced-inputs", "tool-tip-slider"): _target_tool_tip_slider,
    # color-pickers
    ("color-pickers", "circle-color-picker"): _target_circle_color_picker,
    ("color-pickers", "color-button"): _target_color_button,
    ("color-pickers", "screen-color-picker"): _target_screen_color_picker,
    ("color-pickers", "color-palette"): _target_color_palette,
    ("color-pickers", "drop-down-color-palette"): _target_drop_down_color_palette,
    # adaptive-layout
    ("adaptive-layout", "adaptive-layout"): _target_adaptive_layout,
    ("adaptive-layout", "adaptive-grid-layout"): _target_adaptive_grid_layout,
    ("adaptive-layout", "adaptive-panel"): _target_adaptive_panel,
    # fluent-splitter
    ("fluent-splitter", "fluent-splitter"): _target_fluent_splitter,
    ("fluent-splitter", "drag-only-splitter"): _target_drag_only_splitter,
    # command-bar-variants
    ("command-bar-variants", "responsive-command-bar"): _target_responsive_command_bar,
    ("command-bar-variants", "vertical-command-bar"): _target_vertical_command_bar,
    ("command-bar-variants", "movable-command-bar"): _target_movable_command_bar,
    ("command-bar-variants", "vertical-command-bar-view"): _target_vertical_command_bar_view,
    ("command-bar-variants", "responsive-command-bar-view"): _target_responsive_command_bar_view,
    ("command-bar-variants", "movable-command-bar-view"): _target_movable_command_bar_view,
    # tool-panel
    ("tool-panel", "vertical-tool-panel"): _target_vertical_tool_panel,
    ("tool-panel", "vertical-tool-panel-view"): _target_vertical_tool_panel_view,
    ("tool-panel", "horizontal-tool-panel-view"): _target_horizontal_tool_panel_view,
    ("tool-panel", "scrollable-tool-panel-view"): _target_scrollable_tool_panel_view,
    ("tool-panel", "responsive-tool-panel-view"): _target_responsive_tool_panel_view,
    # drawer-window
    ("drawer-window", "drawer"): _target_drawer,
    ("drawer-window", "drawer-window"): _target_drawer_window,
    ("drawer-window", "window-material"): _target_window_material,
    # state-feedback
    ("state-feedback", "state-view"): _target_state_view,
    ("state-feedback", "empty-state"): _target_empty_state,
    ("state-feedback", "skeleton"): _target_skeleton,
    # status-indicators
    ("status-indicators", "status-badge"): _target_status_badge,
    ("status-indicators", "tag"): _target_tag,
    ("status-indicators", "status-bar"): _target_status_bar,
    # extra-icons
    ("extra-icons", "ant-design-icon"): _target_ant_design_icon,
    ("extra-icons", "draw-icon"): _target_draw_icon,
    ("extra-icons", "fluent-icon"): _target_fluent_icon,
    # ai-cards-diff
    ("ai-cards-diff", "tool-call-card"): _target_tool_call_card,
    ("ai-cards-diff", "diff-view"): _target_diff_view,
    ("ai-cards-diff", "approval-card"): _target_approval_card,
    ("ai-cards-diff", "citation-view"): _target_citation_view,
    # chat-native
    ("chat-native", "chat-conversation-view"): _target_chat_conversation_view,
    ("chat-native", "chat-message-widget"): _target_chat_message_widget,
    ("chat-native", "code-block-widget"): _target_code_block_widget,
    ("chat-native", "chat-bubble"): _target_chat_bubble,
}


def has_custom_target(entry_id: str, target_key: str) -> bool:
    if (entry_id, target_key) in _SPLIT_FACTORIES or (entry_id, target_key) in _EXTENSIONS:
        return True
    from ._custom_m14_m16_targets import M14_M16_FACTORIES
    from ._custom_vispy_targets import VISPY_TARGET_FACTORIES

    return (entry_id, target_key) in M14_M16_FACTORIES or (entry_id, target_key) in VISPY_TARGET_FACTORIES


def create_target(item: Dict[str, Any], parent: Optional[QWidget] = None) -> QWidget:
    """Create the interactive preview widget for a merged custom/enhanced gallery item."""
    entry_id = str(item.get("entryId") or item.get("id") or "")
    target_key = str(item.get("targetKey") or "")
    factory_key = str(item.get("previewFactory") or "")

    if not target_key:
        return create_preview_widget(factory_key, parent)

    if (entry_id, target_key) in _EXTENSIONS:
        from .extended_targets import create_extension
        return create_extension(*_EXTENSIONS[entry_id, target_key], parent)

    factory = _SPLIT_FACTORIES.get((entry_id, target_key))
    if factory is None:
        from ._custom_m14_m16_targets import M14_M16_FACTORIES

        factory = M14_M16_FACTORIES.get((entry_id, target_key))
    if factory is None:
        from ._custom_vispy_targets import VISPY_TARGET_FACTORIES

        factory = VISPY_TARGET_FACTORIES.get((entry_id, target_key))

    if factory is None:
        return build_dependency_fallback(
            "未注册控件目标",
            f"找不到目标预览：{entry_id}/{target_key}",
            "",
            parent,
        )

    try:
        return factory(parent)
    except ImportError as exc:
        return build_dependency_fallback(
            "缺少可选依赖",
            f"预览 {entry_id}/{target_key} 需要额外依赖：{exc}",
            str(item.get("extraDep") or ""),
            parent,
        )
    except Exception as exc:
        return build_dependency_fallback(
            "预览加载失败",
            f"{type(exc).__name__}: {exc}",
            "",
            parent,
        )
