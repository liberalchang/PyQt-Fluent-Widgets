# coding:utf-8
"""Additional runnable preview factories for unified Liber Gallery.

Covers:
- AntDesignIcon (600) / DrawIcon (9) / FluentIcon (174) browser with search & paging
- Enhanced inputs (LabelLineEdit, ClickableSlider, ToolTipSlider)
- Color pickers (CircleColorPicker, ScreenColorPicker, ColorButton, ColorPalette, DropDownColorPalette)
- Windows & navigation (TopNavigationFluentWindow, DrawerWindow/Drawer, FluentHybridWindow, MenuBar)
- Command & tool panel variants (Vertical/Responsive/MovableCommandBar, VerticalToolPanel & views)
- Layout splitters (FluentSplitter, DragOnlySplitter)
- Vispy 2D/3D & DrawingView / InteractiveDrawingWidget
- StreamingChatView (WebEngine manual mount) & native ChatConversationView
- Official missing demos (FluentWindow family, SettingCards, MediaPlayer, Labels & Avatars)
"""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from fluentkit import (
    Action,
    AntDesignIcon,
    AvatarWidget,
    BodyLabel,
    CaptionLabel,
    CardWidget,
    ChatBubble,
    ChatConversationView,
    ChatMessageWidget,
    ChatRole,
    CircleColorPicker,
    ClickableSlider,
    CodeBlockWidget,
    ColorButton,
    ColorConfigItem,
    ColorPalette,
    ColorSettingCard,
    ComboBox,
    ComboBoxSettingCard,
    ConfigItem,
    DisplayLabel,
    DragOnlySplitter,
    DrawIcon,
    Drawer,
    DropDownColorPalette,
    EmptyState,
    FluentIcon,
    FluentSplitter,
    HyperlinkLabel,
    IconWidget,
    ImageLabel,
    LabelLineEdit,
    MenuBar,
    MovableCommandBar,
    OptionsConfigItem,
    OptionsValidator,
    OptionsSettingCard,
    PrimaryPushButton,
    PushButton,
    PushSettingCard,
    RangeConfigItem,
    RangeSettingCard,
    RangeValidator,
    ResponsiveCommandBar,
    ScreenColorPicker,
    ScrollArea,
    SearchLineEdit,
    SettingCardGroup,
    SimpleCardWidget,
    StrongBodyLabel,
    SubtitleLabel,
    SwitchSettingCard,
    TabWidget,
    TitleLabel,
    ToolButton,
    ToolTipSlider,
    TopNavigationBar,
    VerticalCommandBar,
    VerticalToolPanel,
    BoolValidator,
)
from .preview_i18n import is_english, t


def _preview_page(
    parent: Optional[QWidget] = None,
    *,
    margins=(16, 16, 16, 16),
    spacing: int = 12,
    orientation: str = "vertical",
):
    """Create a theme-aware FluentKit card surface for a preview page."""
    root = SimpleCardWidget(parent)
    root.setObjectName("GalleryPreviewPage")
    lay = QHBoxLayout(root) if orientation == "horizontal" else QVBoxLayout(root)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return root, lay


def _fallback(title: str, description: str, hint: str = "", parent: Optional[QWidget] = None) -> QWidget:
    wrap, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=0)
    msg = description if not hint else f"{description}\n{hint}"
    state = EmptyState(title=title, description=msg, icon=FluentIcon.INFO, parent=wrap)
    lay.addStretch(1)
    lay.addWidget(state)
    lay.addStretch(1)
    return wrap


def _attach_window_cleanup(outer: QWidget, windows: List[QWidget]) -> None:
    outer._cleaned = False
    outer._spawned_windows = windows

    def _cleanup():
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


# ---------------- Icons (AntDesignIcon / DrawIcon / FluentIcon) ----------------
def _preview_extra_icons(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    ant_items = list(AntDesignIcon)
    draw_items = list(DrawIcon)
    fluent_items = list(FluentIcon)
    page_size = 60

    bar = QHBoxLayout()
    lib_combo = ComboBox(outer)
    lib_combo.addItem(f"AntDesignIcon ({len(ant_items)})", userData="ant")
    lib_combo.addItem(f"DrawIcon ({len(draw_items)})", userData="draw")
    lib_combo.addItem(f"FluentIcon ({len(fluent_items)})", userData="fluent")
    search = SearchLineEdit(outer)
    search.setPlaceholderText("按图标名搜索（如 HOME / EDIT / PLUS / ARROW）…")
    search.setClearButtonEnabled(True)
    prev_btn = PushButton("上一页", outer)
    page_label = CaptionLabel("", outer)
    next_btn = PushButton("下一页", outer)
    copied_label = CaptionLabel(f"{len(ant_items) + len(draw_items) + len(fluent_items)} icons", outer)
    bar.addWidget(lib_combo)
    bar.addWidget(search, 1)
    bar.addWidget(prev_btn)
    bar.addWidget(page_label)
    bar.addWidget(next_btn)
    lay.addLayout(bar)

    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.enableTransparentBackground()
    grid_host = QWidget(scroll)
    grid_host.setObjectName("extraIconGridHost")
    grid_host.setStyleSheet("#extraIconGridHost { background: transparent; }")
    grid = QGridLayout(grid_host)
    grid.setSpacing(6)
    scroll.setWidget(grid_host)
    lay.addWidget(scroll, 1)
    lay.addWidget(copied_label)

    state = {"page": 0, "lib": "ant", "query": ""}

    def _source_list(lib_key: str):
        if lib_key == "draw":
            return ("DrawIcon", draw_items)
        if lib_key == "fluent":
            return ("FluentIcon", fluent_items)
        return ("AntDesignIcon", ant_items)

    def _render_grid():
        while grid.count():
            it = grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        cls_name, all_items = _source_list(state["lib"])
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
            grid.addWidget(EmptyState(title="未匹配图标", description="请调整搜索词或切换图标库。", icon=FluentIcon.SEARCH, parent=grid_host), 0, 0)
            return

        cols = 6
        for idx, ic in enumerate(slice_items):
            card = CardWidget(grid_host)
            card.setFixedHeight(76)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(6, 6, 6, 6)
            cl.setSpacing(2)
            btn = ToolButton(ic, card)
            btn.setToolTip(f"{cls_name}.{ic.name}（点击复制）")
            ref_str = f"{cls_name}.{ic.name}"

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

    def _on_lib_changed(idx: int):
        state["lib"] = str(lib_combo.itemData(idx) or "ant")
        state["page"] = 0
        _render_grid()

    def _on_search_changed(txt: str):
        state["query"] = txt
        state["page"] = 0
        _render_grid()

    def _go_prev():
        state["page"] -= 1
        _render_grid()

    def _go_next():
        state["page"] += 1
        _render_grid()

    lib_combo.currentIndexChanged.connect(_on_lib_changed)
    search.textChanged.connect(_on_search_changed)
    prev_btn.clicked.connect(_go_prev)
    next_btn.clicked.connect(_go_next)
    _render_grid()

    outer.libCombo = lib_combo
    outer.searchEdit = search
    outer.iconGrid = grid
    outer.antCount = len(ant_items)
    outer.drawCount = len(draw_items)
    outer.fluentCount = len(fluent_items)
    return outer


# ---------------- Enhanced Inputs & Color Pickers ----------------
def _preview_label_line_edit(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=10)
    lay.addWidget(StrongBodyLabel("LabelLineEdit 前后缀标签输入框", outer))
    sub = CaptionLabel("支持固定前缀与后缀显示，适合域名、端口、单位录入。", outer)
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)
    le_url = LabelLineEdit(outer, prefix="https://", suffix=".com")
    le_url.setPlaceholderText("输入域名")
    le_url.setText("github")
    le_port = LabelLineEdit(outer, prefix="端口", suffix="TCP")
    le_port.setText("8080")
    readout = CaptionLabel("当前值：github / 8080", outer)
    readout.setObjectName("GalleryCardCaption")

    def _upd(*_a):
        readout.setText(f"当前值：{le_url.text()} / {le_port.text()}")

    le_url.textChanged.connect(_upd)
    le_port.textChanged.connect(_upd)
    lay.addWidget(le_url)
    lay.addWidget(le_port)
    lay.addWidget(readout)
    outer.labelLineEdit = le_url
    return outer


def _preview_clickable_slider(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=10)
    lay.addWidget(StrongBodyLabel("ClickableSlider 可点击跳转滑动条", outer))
    sub = CaptionLabel("点击轨道任意位置可直接跳转至对应数值。", outer)
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)
    slider = ClickableSlider(Qt.Horizontal, outer)
    slider.setRange(0, 100)
    slider.setValue(35)
    readout = CaptionLabel("当前值：35", outer)
    readout.setObjectName("GalleryCardCaption")
    slider.valueChanged.connect(lambda v: readout.setText(f"当前值：{v}"))
    lay.addWidget(slider)
    lay.addWidget(readout)
    outer.slider = slider
    return outer


def _preview_tool_tip_slider(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=10)
    lay.addWidget(StrongBodyLabel("ToolTipSlider 浮标提示滑动条", outer))
    sub = CaptionLabel("拖动或悬停时在滑块上方显示实时数值浮标。", outer)
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)
    slider = ToolTipSlider(Qt.Horizontal, outer)
    slider.setRange(0, 100)
    slider.setValue(60)
    readout = CaptionLabel("当前值：60", outer)
    readout.setObjectName("GalleryCardCaption")
    slider.valueChanged.connect(lambda v: readout.setText(f"当前值：{v}"))
    lay.addWidget(slider)
    lay.addWidget(readout)
    outer.slider = slider
    return outer


def _preview_enhanced_inputs(parent=None) -> QWidget:
    """Combined overview page kept for legacy entry-level screenshots."""
    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=12)
    lay.addWidget(StrongBodyLabel("Enhanced Inputs 增强输入总览", outer))
    sub = CaptionLabel("LabelLineEdit、ClickableSlider 与 ToolTipSlider 组合预览；逐控件预览请使用各自独立工厂。", outer)
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)

    lay.addWidget(CaptionLabel("LabelLineEdit（前后缀标签输入框）", outer))
    le_url = LabelLineEdit(outer, prefix="https://", suffix=".com")
    le_url.setPlaceholderText("输入域名")
    le_url.setText("github")
    le_port = LabelLineEdit(outer, prefix="端口", suffix="TCP")
    le_port.setText("8080")
    lay.addWidget(le_url)
    lay.addWidget(le_port)

    lay.addWidget(CaptionLabel("ClickableSlider（可点击跳转）", outer))
    s_click = ClickableSlider(Qt.Horizontal, outer)
    s_click.setRange(0, 100)
    s_click.setValue(35)
    lay.addWidget(s_click)

    lay.addWidget(CaptionLabel("ToolTipSlider（数值浮标提示）", outer))
    s_tip = ToolTipSlider(Qt.Horizontal, outer)
    s_tip.setRange(0, 100)
    s_tip.setValue(60)
    lay.addWidget(s_tip)

    readout = CaptionLabel("ClickableSlider: 35 · ToolTipSlider: 60", outer)
    readout.setObjectName("GalleryCardCaption")

    def _upd():
        readout.setText(f"ClickableSlider: {s_click.value()} · ToolTipSlider: {s_tip.value()}")

    s_click.valueChanged.connect(lambda _v: _upd())
    s_tip.valueChanged.connect(lambda _v: _upd())
    lay.addWidget(readout)
    lay.addStretch(1)
    outer.labelLineEdit = le_url
    outer.clickableSlider = s_click
    outer.toolTipSlider = s_tip
    return outer


def _preview_color_pickers(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    status = StrongBodyLabel("当前颜色：#009faa", outer)

    def _set_color(c):
        qc = QColor(c)
        if qc.isValid():
            status.setText(f"当前颜色：{qc.name()}")

    lay.addWidget(status)

    row1 = QHBoxLayout()
    cb_btn = ColorButton("#009faa", "选择主色调", outer, icon=FluentIcon.PALETTE)
    cb_btn.colorChanged.connect(_set_color)
    scp = ScreenColorPicker(QColor("#0078d4"), outer)
    scp.colorChanged.connect(_set_color)
    dd_pal = DropDownColorPalette(FluentIcon.BRUSH, outer)
    if hasattr(dd_pal, "colorChanged"):
        dd_pal.colorChanged.connect(_set_color)
    row1.addWidget(cb_btn)
    row1.addWidget(scp)
    row1.addWidget(dd_pal)
    row1.addStretch(1)
    lay.addLayout(row1)

    card_c = CardWidget(outer)
    cc_lay = QVBoxLayout(card_c)
    cc_lay.addWidget(CaptionLabel("CircleColorPicker（预设色环）", card_c))
    circle = CircleColorPicker(
        ["#009faa", "#0078d4", "#107c10", "#d83b01", "#744da9", "#e81123"],
        parent=card_c,
    )
    circle.colorChanged.connect(_set_color)
    cc_lay.addWidget(circle)
    lay.addWidget(card_c)

    card_p = CardWidget(outer)
    cp_lay = QVBoxLayout(card_p)
    cp_lay.addWidget(CaptionLabel("ColorPalette（调色板）", card_p))
    pal = ColorPalette(parent=card_p)
    if hasattr(pal, "colorChanged"):
        pal.colorChanged.connect(_set_color)
    cp_lay.addWidget(pal)
    lay.addWidget(card_p)
    lay.addStretch(1)
    return outer


# ---------------- Windows / Navigation / MenuBar ----------------
def _preview_top_navigation_window(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    lay.addWidget(StrongBodyLabel("TopNavigationBar（card 默认 / light 轻量对比）", outer))
    for style_name in ("card", "light"):
        nav = TopNavigationBar(outer)
        nav.setItemStyle(style_name)
        nav.addItem("home", FluentIcon.HOME, "首页")
        nav.addItem("data", FluentIcon.VIEW, "数据")
        nav.addItem("settings", FluentIcon.SETTING, "设置")
        nav.setCurrentItem("home")
        lay.addWidget(CaptionLabel(f"itemStyle = '{style_name}'", outer))
        lay.addWidget(nav)

    spawned: List[QWidget] = []
    btn = PrimaryPushButton("启动独立 TopNavigationFluentWindow 示例", outer, FluentIcon.APPLICATION)

    def _launch():
        from fluentkit import TopNavigationFluentWindow

        w = TopNavigationFluentWindow()
        w.setWindowTitle("TopNavigationFluentWindow 示例")
        w.resize(860, 560)
        p1 = SimpleCardWidget()
        p1.setObjectName("topNavHome")
        QVBoxLayout(p1).addWidget(SubtitleLabel("顶部导航首页", p1))
        p2 = SimpleCardWidget()
        p2.setObjectName("topNavData")
        QVBoxLayout(p2).addWidget(SubtitleLabel("顶部导航数据页", p2))
        w.addSubInterface(p1, FluentIcon.HOME, "首页")
        w.addSubInterface(p2, FluentIcon.VIEW, "数据")
        spawned.append(w)
        w.show()

    btn.clicked.connect(_launch)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addStretch(1)
    _attach_window_cleanup(outer, spawned)
    return outer


def _preview_drawer_window(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=10)

    btns = QHBoxLayout()
    stage = CardWidget(outer)
    stage.setMinimumHeight(280)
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

    btn_l = PushButton("打开左侧 Drawer", outer)
    btn_r = PushButton("打开右侧 Drawer", outer)
    btn_win = PrimaryPushButton("启动独立 DrawerWindow", outer, FluentIcon.APPLICATION)
    btn_l.clicked.connect(lambda _checked=False: drawer_left.show_drawer())
    btn_r.clicked.connect(lambda _checked=False: drawer_right.show_drawer())

    spawned: List[QWidget] = []

    def _launch_win():
        from .custom_targets import _build_drawer_window_demo

        dw = _build_drawer_window_demo()
        spawned.append(dw)
        dw.show()
        return dw

    btn_win.clicked.connect(lambda _checked=False: _launch_win())
    btns.addWidget(btn_l)
    btns.addWidget(btn_r)
    btns.addWidget(btn_win)
    btns.addStretch(1)
    lay.addLayout(btns)
    lay.addWidget(stage, 1)
    outer.drawerLeft = drawer_left
    outer.drawerRight = drawer_right
    outer.openLeftButton = btn_l
    outer.openRightButton = btn_r
    outer._launch_window = _launch_win
    _attach_window_cleanup(outer, spawned)
    return outer


def _preview_hybrid_window(parent=None) -> QWidget:
    try:
        from PySide6 import QtQuick  # noqa: F401
        from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen  # noqa: F401
        from fluentkit.hybrid import resource_qml  # noqa: F401
    except Exception as exc:
        return _fallback(
            "QML Hybrid 依赖不可用",
            f"无法导入 FluentHybridWindow：{exc}",
            "请确认安装 PySide6 QtQuick / QtQml 相关组件。",
            parent,
        )

    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    card = SimpleCardWidget(outer)
    cl = QVBoxLayout(card)
    cl.addWidget(StrongBodyLabel("FluentHybridWindow / HybridSplashScreen", card))
    cl.addWidget(
        BodyLabel(
            "基于 QML 标题栏/动效启动屏与 QWidget 内容页混合的窗口框架（QmlSplashScreen 为别名）。点击下方按钮可在独立窗口体验。",
            card,
        )
    )
    spawned: List[QWidget] = []
    status = CaptionLabel("当前环境 QtQuick 与 QML 资源已就绪。", card)
    btn = PrimaryPushButton("启动 FluentHybridWindow 示例", card, FluentIcon.APPLICATION)

    def _launch():
        if spawned:
            w = spawned[0]
            try:
                w.show()
                w.raise_()
                w.activateWindow()
                status.setText("已置顶已打开的 FluentHybridWindow 窗口。")
                return
            except RuntimeError:
                spawned.clear()
        try:
            from PySide6.QtQuickControls2 import QQuickStyle

            QQuickStyle.setStyle("Basic")
        except Exception:
            pass
        try:
            hw = FluentHybridWindow()
            hw.setWindowTitle("FluentHybridWindow 示例")
            hw.resize(900, 580)
            p_home = SimpleCardWidget()
            p_home.setObjectName("hybridHome")
            hl = QVBoxLayout(p_home)
            hl.setContentsMargins(24, 24, 24, 24)
            hl.setSpacing(12)
            hl.addWidget(SubtitleLabel("Hybrid 首页内容", p_home))
            hl.addWidget(BodyLabel("当前窗口由 QML 标题栏、QML 侧栏与 QWidget 内容页混合构成，可点击右上角灯泡或侧栏切换。", p_home))
            hl.addStretch(1)

            p_set = SimpleCardWidget()
            p_set.setObjectName("hybridSettings")
            sl = QVBoxLayout(p_set)
            sl.setContentsMargins(24, 24, 24, 24)
            sl.setSpacing(12)
            sl.addWidget(SubtitleLabel("Hybrid 设置内容", p_set))
            sl.addWidget(BodyLabel("深浅主题会在 QML 标题栏/侧栏与 QWidget 内容页之间自动同步。", p_set))
            sl.addStretch(1)

            hw.addSubInterface(p_home, FluentIcon.HOME, "首页")
            hw.addSubInterface(p_set, FluentIcon.SETTING, "设置")
            spawned.append(hw)
            hw.show()
            btn.setText("置顶 FluentHybridWindow 示例")
            status.setText("已打开 FluentHybridWindow 独立窗口。")
        except Exception as exc:
            status.setText(f"启动失败：{exc}")

    btn.clicked.connect(_launch)
    cl.addWidget(btn, 0, Qt.AlignLeft)
    cl.addWidget(status)
    lay.addWidget(card)
    lay.addStretch(1)
    outer._launch_button = btn
    outer._launch_window = _launch
    outer._status_label = status
    _attach_window_cleanup(outer, spawned)
    return outer


def _preview_menu_bar(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    status = CaptionLabel("点击菜单项查看动作触发反馈", outer)
    menubar = MenuBar(outer)
    file_menu = menubar.addMenu("文件(&F)", FluentIcon.FOLDER)
    for label in ("新建", "打开", "保存"):
        act = Action(FluentIcon.DOCUMENT, label, menubar)
        act.triggered.connect(lambda _c=False, t=label: status.setText(f"已触发：文件 → {t}"))
        file_menu.addAction(act)

    edit_menu = menubar.addMenu("编辑(&E)", FluentIcon.EDIT)
    for label in ("撤销", "重做", "偏好设置"):
        act = Action(FluentIcon.EDIT, label, menubar)
        act.triggered.connect(lambda _c=False, t=label: status.setText(f"已触发：编辑 → {t}"))
        edit_menu.addAction(act)

    view_menu = menubar.addMenu("视图(&V)", FluentIcon.VIEW)
    for label in ("刷新", "全屏"):
        act = Action(FluentIcon.VIEW, label, menubar)
        act.triggered.connect(lambda _c=False, t=label: status.setText(f"已触发：视图 → {t}"))
        view_menu.addAction(act)

    lay.addWidget(StrongBodyLabel("MenuBar / MenuBarItem", outer))
    lay.addWidget(menubar)
    lay.addWidget(status)
    lay.addStretch(1)
    return outer


def _preview_menu_bar_item(parent=None) -> QWidget:
    from fluentkit import MenuBarItem, RoundMenu

    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=10)
    lay.addWidget(StrongBodyLabel("MenuBarItem 菜单栏项", outer))
    sub = CaptionLabel("菜单栏中的顶级触发按钮，点击后弹出关联的 RoundMenu 下拉菜单。", outer)
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)

    menu = RoundMenu("文件", outer)
    for label in ("新建", "打开", "保存"):
        menu.addAction(Action(FluentIcon.DOCUMENT, label, menu))
    item = MenuBarItem("文件", menu, outer)
    status = CaptionLabel("点击「文件」查看菜单触发反馈。", outer)
    status.setObjectName("GalleryCardCaption")
    item.clicked.connect(lambda: status.setText("已展开 MenuBarItem「文件」关联菜单。"))
    lay.addWidget(item, 0, Qt.AlignLeft)
    lay.addWidget(status)
    lay.addStretch(1)
    outer.menuBarItem = item
    return outer


def _preview_hybrid_splash_screen(parent=None) -> QWidget:
    try:
        from PySide6 import QtQuick  # noqa: F401
        from fluentkit.hybrid import HybridSplashScreen
    except Exception as exc:
        return _fallback(
            "QML Hybrid 依赖不可用",
            f"无法导入 HybridSplashScreen：{exc}",
            "请确认安装 PySide6 QtQuick / QtQml 相关组件。",
            parent,
        )

    outer, lay = _preview_page(parent, margins=(18, 16, 18, 16), spacing=10)
    lay.addWidget(StrongBodyLabel("HybridSplashScreen QML 启动屏", outer))
    sub = CaptionLabel(
        "基于 QML 渲染的居中图标与标题启动屏，支持 showFor(ms) 定时关闭；点击下方按钮可在独立窗口体验。",
        outer,
    )
    sub.setWordWrap(True)
    sub.setObjectName("GalleryCardCaption")
    lay.addWidget(sub)

    spawned: List[QWidget] = []
    status = CaptionLabel("当前环境 QtQuick 与 QML 资源已就绪。", outer)
    status.setObjectName("GalleryCardCaption")
    btn = PrimaryPushButton("预览 HybridSplashScreen（1.2s 自动关闭）", outer, FluentIcon.PLAY)

    def _launch():
        if spawned:
            w = spawned[0]
            try:
                w.show()
                w.raise_()
                status.setText("已重新展示 HybridSplashScreen。")
                return
            except RuntimeError:
                spawned.clear()
        try:
            splash = HybridSplashScreen()
            splash.setIcon(FluentIcon.APPLICATION)
            splash.setTitle("Fluent Hybrid Splash")
            splash.setDescription("QML 标题栏与内容页混合窗口启动屏")
            spawned.append(splash)
            splash.showFor(1200, lambda: spawned.remove(splash) if splash in spawned else None)
            status.setText("已展示 HybridSplashScreen（1.2 秒后自动关闭）。")
        except Exception as exc:
            status.setText(f"启动失败：{exc}")

    btn.clicked.connect(_launch)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    lay.addStretch(1)
    outer._launch_button = btn
    outer._launch_window = _launch
    outer._status_label = status
    _attach_window_cleanup(outer, spawned)
    return outer


# ---------------- Layout / Command / ToolPanel variants ----------------
def _preview_fluent_splitter(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(14, 14, 14, 14), spacing=10)

    lay.addWidget(StrongBodyLabel("FluentSplitter（带折叠按钮/样式）", outer))
    sp1 = FluentSplitter(Qt.Horizontal, outer)
    for title in ("左侧导航", "主工作区", "属性检查"):
        c = CardWidget(sp1)
        cl = QVBoxLayout(c)
        cl.addStretch(1)
        cl.addWidget(BodyLabel(title, c), 0, Qt.AlignHCenter)
        cl.addStretch(1)
        sp1.addWidget(c)
    sp1.setSizes([200, 460, 220])
    lay.addWidget(sp1, 1)

    lay.addWidget(StrongBodyLabel("DragOnlySplitter（极简拖拽手柄）", outer))
    sp2 = DragOnlySplitter(Qt.Horizontal, outer)
    for title in ("日志输出", "控制台"):
        c = CardWidget(sp2)
        cl = QVBoxLayout(c)
        cl.addStretch(1)
        cl.addWidget(BodyLabel(title, c), 0, Qt.AlignHCenter)
        cl.addStretch(1)
        sp2.addWidget(c)
    sp2.setSizes([380, 380])
    lay.addWidget(sp2, 1)
    return outer


def _preview_command_bar_variants(parent=None) -> QWidget:
    from fluentkit.components.widgets.command_bar_views import (
        MovableCommandBarView,
        ResponsiveCommandBarView,
        VerticalCommandBarView,
    )

    outer, lay = _preview_page(parent, margins=(14, 14, 14, 14), spacing=12)

    status = CaptionLabel("点击任意命令按钮测试响应", outer)

    def _fill(bar):
        for ic, text in (
            (FluentIcon.ADD, "新建"),
            (FluentIcon.EDIT, "编辑"),
            (FluentIcon.SAVE, "保存"),
            (FluentIcon.SHARE, "分享"),
            (FluentIcon.DELETE, "删除"),
        ):
            bar.addAction(Action(ic, text, triggered=lambda _c=False, t=text: status.setText(f"触发：{t}")))

    top = QHBoxLayout()
    v_card = CardWidget(outer)
    vl = QVBoxLayout(v_card)
    vl.addWidget(CaptionLabel("VerticalCommandBar", v_card))
    vbar = VerticalCommandBar(v_card)
    vbar.setMinimumHeight(260)
    _fill(vbar)
    vl.addWidget(vbar, 1, Qt.AlignHCenter)
    top.addWidget(v_card)

    vv_card = CardWidget(outer)
    vvl = QVBoxLayout(vv_card)
    vvl.addWidget(CaptionLabel("VerticalCommandBarView", vv_card))
    vview = VerticalCommandBarView(vv_card)
    _fill(vview)
    if hasattr(vview, "resizeToSuitableHeight"):
        vview.resizeToSuitableHeight()
    vview.setMinimumHeight(240)
    vvl.addWidget(vview, 1, Qt.AlignHCenter)
    top.addWidget(vv_card)

    right_col = QVBoxLayout()
    r_card = CardWidget(outer)
    rl = QVBoxLayout(r_card)
    rl.addWidget(CaptionLabel("ResponsiveCommandBar（自动溢出）", r_card))
    rbar = ResponsiveCommandBar(r_card)
    _fill(rbar)
    rl.addWidget(rbar)
    right_col.addWidget(r_card)

    rv_card = CardWidget(outer)
    rvl = QVBoxLayout(rv_card)
    rvl.addWidget(CaptionLabel("ResponsiveCommandBarView", rv_card))
    rview = ResponsiveCommandBarView(rv_card)
    _fill(rview)
    rvl.addWidget(rview)
    right_col.addWidget(rv_card)

    m_card = CardWidget(outer)
    ml = QVBoxLayout(m_card)
    ml.addWidget(CaptionLabel("MovableCommandBar（可拖拽排序）", m_card))
    mbar = MovableCommandBar(m_card)
    _fill(mbar)
    ml.addWidget(mbar)
    right_col.addWidget(m_card)

    mv_card = CardWidget(outer)
    mvl = QVBoxLayout(mv_card)
    mvl.addWidget(CaptionLabel("MovableCommandBarView", mv_card))
    mview = MovableCommandBarView(mv_card)
    _fill(mview)
    mvl.addWidget(mview)
    right_col.addWidget(mv_card)
    right_col.addStretch(1)

    top.addLayout(right_col, 1)
    lay.addLayout(top, 1)
    lay.addWidget(status)
    return outer


def _preview_tool_panel(parent=None) -> QWidget:
    from fluentkit.components.widgets.tool_panel_views import (
        HorizontalToolPanelView,
        ResponsiveToolPanelView,
        ScrollableToolPanelView,
        VerticalToolPanelView,
    )

    outer, lay = _preview_page(parent, margins=(14, 14, 14, 14), spacing=12, orientation="horizontal")

    status = BodyLabel("请选择工具按钮", outer)
    tool_defs = [
        {"icon": DrawIcon.CURSOR, "tooltip": "选择", "text": "选择"},
        {"icon": DrawIcon.LINE, "tooltip": "直线", "text": "直线"},
        {"icon": DrawIcon.RECTANGLE, "tooltip": "矩形", "text": "矩形"},
        {"icon": DrawIcon.CIRCLE, "tooltip": "圆形", "text": "圆形"},
        {"icon": DrawIcon.POLYGON, "tooltip": "多边形", "text": "多边形"},
        {"icon": FluentIcon.ZOOM_IN, "tooltip": "放大", "text": "放大"},
    ]

    def _populate_panel(panel, use_text: bool = False):
        if use_text and hasattr(panel, "setToolButtonStyle"):
            panel.setToolButtonStyle(Qt.ToolButtonIconOnly)
        for td in tool_defs:
            btn = panel.addTool(dict(td))
            tip = td["tooltip"]
            btn.clicked.connect(lambda _c=False, t=tip: status.setText(f"当前工具：{t}"))

    left_card = CardWidget(outer)
    ll = QVBoxLayout(left_card)
    ll.addWidget(CaptionLabel("VerticalToolPanel", left_card))
    vtp = VerticalToolPanel(left_card)
    _populate_panel(vtp)
    if hasattr(vtp, "resizeToSuitableHeight"):
        vtp.resizeToSuitableHeight()
    vtp_h = max(220, int(getattr(vtp, "suitableHeight", lambda: 240)()))
    vtp.setMinimumHeight(vtp_h)
    vtp.setMinimumWidth(52)
    ll.addWidget(vtp, 0, Qt.AlignHCenter)
    ll.addStretch(1)
    lay.addWidget(left_card)

    vview_card = CardWidget(outer)
    vvl = QVBoxLayout(vview_card)
    vvl.addWidget(CaptionLabel("VerticalToolPanelView", vview_card))
    vtv = VerticalToolPanelView(vview_card)
    _populate_panel(vtv)
    if hasattr(vtv, "resizeToSuitableHeight"):
        vtv.resizeToSuitableHeight()
    vtv.setMinimumHeight(max(220, vtv.sizeHint().height()))
    vvl.addWidget(vtv, 0, Qt.AlignHCenter)
    vvl.addStretch(1)
    lay.addWidget(vview_card)

    right = QVBoxLayout()
    h_card = CardWidget(outer)
    hl = QVBoxLayout(h_card)
    hl.addWidget(CaptionLabel("HorizontalToolPanelView", h_card))
    htv = HorizontalToolPanelView(h_card)
    _populate_panel(htv)
    if hasattr(htv, "resizeToSuitableWidth"):
        htv.resizeToSuitableWidth()
    htv.setMinimumHeight(56)
    hl.addWidget(htv)
    right.addWidget(h_card)

    s_card = CardWidget(outer)
    sl = QVBoxLayout(s_card)
    sl.addWidget(CaptionLabel("ScrollableToolPanelView", s_card))
    stv = ScrollableToolPanelView(Qt.Horizontal, s_card)
    _populate_panel(stv)
    if hasattr(stv, "resizeToSuitableSize"):
        stv.resizeToSuitableSize()
    stv.setMinimumHeight(56)
    sl.addWidget(stv)
    right.addWidget(s_card)

    r_card = CardWidget(outer)
    rl = QVBoxLayout(r_card)
    rl.addWidget(CaptionLabel("ResponsiveToolPanelView", r_card))
    rtv = ResponsiveToolPanelView(Qt.Horizontal, r_card)
    _populate_panel(rtv)
    if hasattr(rtv, "resizeToSuitableSize"):
        rtv.resizeToSuitableSize()
    rtv.setMinimumHeight(56)
    rl.addWidget(rtv)
    rl.addWidget(status)
    right.addWidget(r_card)
    right.addStretch(1)
    lay.addLayout(right, 1)

    outer.verticalToolPanel = vtp
    outer.verticalToolPanelView = vtv
    outer.horizontalToolPanelView = htv
    outer.scrollableToolPanelView = stv
    outer.responsiveToolPanelView = rtv
    return outer


# ---------------- Vispy 2D / 3D / Drawing ----------------
def _preview_vispy_2d_3d_drawing(parent=None) -> QWidget:
    try:
        import numpy as np
        import vispy  # noqa: F401
        from fluentkit import DrawingView, InteractiveDrawingWidget, VispyWidget2D, VispyWidget3D
    except Exception as exc:
        return _fallback(
            "缺少 Vispy / NumPy 依赖",
            f"无法加载 Vispy 绘图组件：{exc}",
            "请安装完整依赖：pip install -e \".[full]\"",
            parent,
        )

    outer, lay = _preview_page(parent, margins=(10, 10, 10, 10), spacing=8)

    view_split = FluentSplitter(Qt.Horizontal, outer)
    view_split.setHandleWidth(6)
    view_split.setChildrenCollapsible(False)

    w2d = VispyWidget2D(view_split)
    xs = np.linspace(0, 10, 120)
    pts2d = np.column_stack([xs, np.sin(xs)])
    w2d.add_line(pts2d, color="#009faa", width=2.5)
    w2d.add_line(np.column_stack([xs, np.cos(xs)]), color="#e11d48", width=2.0)
    rng2 = np.random.default_rng(11)
    sx = rng2.uniform(0.4, 9.6, 28)
    w2d.add_markers(np.column_stack([sx, np.sin(sx)]), colors="#16a34a", sizes=8.0)
    try:
        w2d.canvas.view.camera.set_range(x=(-0.6, 10.6), y=(-1.6, 1.6))
        w2d.canvas.update_grid()
    except Exception:
        pass
    view_split.addWidget(w2d)

    w3d = VispyWidget3D(view_split)
    t3 = np.linspace(0, 4 * np.pi, 180)
    helix = np.column_stack([np.cos(t3) * 2.0, np.sin(t3) * 2.0, np.linspace(-2.0, 2.0, 180)])
    w3d.add_axes(2.2)
    w3d.add_line3d(helix, color="#009faa", width=3.0)
    rng = np.random.default_rng(7)
    pts3 = rng.uniform(-2.2, 2.2, size=(60, 3))
    cols3 = np.column_stack([
        (pts3[:, 0] + 2.2) / 4.4,
        (pts3[:, 1] + 2.2) / 4.4,
        (pts3[:, 2] + 2.2) / 4.4,
        np.ones(len(pts3)),
    ])
    w3d.add_points(pts3, colors=cols3, sizes=7.0)
    w3d.auto_range()
    view_split.addWidget(w3d)
    view_split.setStretchFactor(0, 1)
    view_split.setStretchFactor(1, 1)
    view_split.setSizes([520, 520])
    lay.addWidget(view_split, 3)

    tabs = TabWidget(outer)
    dv = DrawingView(tabs)
    tabs.addTab(dv, "DrawingView")

    idw = InteractiveDrawingWidget(tabs)
    try:
        idw.addRectangle((-30.0, -20.0), (28.0, 20.0))
        idw.addCircle((22.0, 10.0), 12.0)
        idw.addLine(np.array([[-35.0, 25.0], [0.0, -5.0], [35.0, 25.0]], dtype=float))
        idw.addPolygon(np.array([[-10.0, -28.0], [10.0, -28.0], [0.0, -12.0]], dtype=float))
    except Exception:
        pass
    tabs.addTab(idw, "InteractiveDrawingWidget")

    outer.tabs = tabs
    outer.viewSplit = view_split
    outer.w2d = w2d
    outer.w3d = w3d
    outer.dv = dv
    outer.idw = idw

    lay.addWidget(tabs, 2)
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        for w in (w2d, w3d, dv, idw):
            for fn_name in ("shutdown", "close"):
                fn = getattr(w, fn_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass

    outer.cleanup = _cleanup
    return outer


# ---------------- Chat (WebEngine & Native Qt) ----------------
def _preview_chat_streaming_web(parent=None) -> QWidget:
    try:
        from fluentkit.components.chat_web import StreamingChatView
        from fluentkit.components.chat_web import streaming_chat_view as _sc_mod

        web_ok = bool(getattr(_sc_mod, "WEBENGINE_AVAILABLE", True))
    except Exception as exc:
        return _fallback(
            "StreamingChatView 依赖不可用",
            f"无法导入 WebEngine 流式对话组件：{exc}",
            "QtWebEngine 来自 PySide6-Addons。",
            parent,
        )

    if not web_ok:
        return _fallback(
            "缺少 QtWebEngine",
            "StreamingChatView 需要 QtWebEngine（PySide6-Addons）。",
            "无 WebEngine 时可使用原生 ChatConversationView 或 AssistantPanel。",
            parent,
        )

    outer, lay = _preview_page(parent, margins=(14, 14, 14, 14), spacing=10)

    from PySide6.QtWidgets import QSizePolicy

    is_offscreen = os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen"
    info = BodyLabel(
        "StreamingChatView 离屏预览模式（WebEngine Markdown / KaTeX 流式渲染）。"
        if is_offscreen
        else "StreamingChatView 使用 WebEngine 渲染 Markdown / KaTeX 流式消息。",
        outer,
    )
    info.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    info.setWordWrap(True)
    lay.addWidget(info)

    stage = CardWidget(outer)
    stage.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    holder = QVBoxLayout(stage)
    holder.setContentsMargins(6, 6, 6, 6)
    placeholder_tip = CaptionLabel("StreamingChatView 预览区", stage)
    placeholder_tip.setAlignment(Qt.AlignCenter)
    holder.addWidget(placeholder_tip, 1)
    lay.addWidget(stage, 1)

    state = {"view": None, "ready": False}
    btn = PrimaryPushButton("挂载 StreamingChatView", outer, FluentIcon.CHAT)

    def _mount():
        if state["view"] is not None:
            return
        try:
            view = StreamingChatView(stage)
            state["view"] = view
            state["ready"] = False
            try:
                view.pageReady.connect(lambda: state.__setitem__("ready", True))
            except Exception:
                pass
            placeholder_tip.hide()
            holder.removeWidget(placeholder_tip)
            holder.addWidget(view, 1)
            btn.setEnabled(False)
            info.setText(t("StreamingChatView 已挂载并写入示例消息。", "StreamingChatView mounted with sample messages."))
            try:
                view.setTheme(False, "#009faa")
            except Exception:
                pass
            if is_english() and hasattr(view, "setLanguage"):
                try:
                    view.setLanguage("en")
                except Exception:
                    pass
            if hasattr(view, "appendMessage"):
                if is_english():
                    view.appendMessage("user", "Please demonstrate Markdown, code highlighting, and KaTeX math.", msg_id="m1")
                    view.appendMessage(
                        "assistant",
                        "**Markdown**, fenced code blocks, and inline math `$E = mc^2$` are rendered natively:\n\n"
                        "```python\n"
                        "from fluentkit.components.chat_web import StreamingChatView\n\n"
                        "chat = StreamingChatView(parent)\n"
                        "chat.appendMessage('assistant', 'Streaming response ready.')\n"
                        "```",
                        msg_id="m2",
                        show_actions=True,
                    )
                else:
                    view.appendMessage("user", "请演示 Markdown 与公式。")
                    view.appendMessage("assistant", "已支持 **Markdown** 与代码块高亮。")
        except Exception as exc:
            info.setText(t(f"挂载失败：{exc}", f"Mount failed: {exc}"))

    btn.clicked.connect(_mount)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    outer._cleaned = False
    outer._mount_real = _mount
    outer._info_label = info
    outer._stage = stage
    outer._mounted_state = state

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        v = state["view"]
        state["view"] = None
        if v is not None:
            try:
                holder.removeWidget(v)
                v.close()
                v.deleteLater()
            except Exception:
                pass

    outer.cleanup = _cleanup
    return outer


def _preview_chat_native(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    conv = ChatConversationView(outer)
    conv.addMessage(ChatRole.USER, "请展示原生纯 Qt 对话控件。")
    conv.addMessage(
        ChatRole.ASSISTANT,
        [
            "以下是 `ChatConversationView` 内的代码块示例：",
            ("python", "from fluentkit import ChatConversationView, ChatRole\nconv = ChatConversationView()\n"),
        ],
        show_actions=True,
    )
    lay.addWidget(conv, 1)

    bottom = QHBoxLayout()
    bubble = ChatBubble(ChatRole.USER, outer)
    bubble.setMinimumWidth(180)
    bubble.addText("ChatBubble 气泡组件")
    code = CodeBlockWidget("python", "print('Hello Liber Gallery')", outer)
    bottom.addWidget(bubble)
    bottom.addWidget(code, 1)
    lay.addLayout(bottom)
    return outer


# ---------------- Official Missing Demos ----------------
def _preview_official_windows(parent=None) -> QWidget:
    from fluentkit import FluentWindow, MSFluentWindow, SplashScreen, SplitFluentWindow
    from ._adaptive_nav_window_demo import ADAPTIVE_NAV_WINDOW_NAMES, create_adaptive_nav_window_demo

    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    spawned: List[QWidget] = []
    status = CaptionLabel(
        "点击按钮体验各官方窗口形态（FluentWindow / SplitFluentWindow 示例默认启用三项自适应导航参数；预览释放或关闭窗口时自动清理）",
        outer,
    )
    status.setWordWrap(True)

    def _open_window(cls, title: str):
        if cls.__name__ in ADAPTIVE_NAV_WINDOW_NAMES:
            w = create_adaptive_nav_window_demo(cls, f"{title} · 自适应导航示例")
            w.setAttribute(Qt.WA_DeleteOnClose)
        else:
            w = cls()
            w.setWindowTitle(title)
            w.resize(820, 520)
            page = SimpleCardWidget()
            page.setObjectName(f"page_{cls.__name__}")
            QVBoxLayout(page).addWidget(SubtitleLabel(f"{title} 内容页", page))
            w.addSubInterface(page, FluentIcon.HOME, "首页")
        spawned.append(w)
        w.destroyed.connect(lambda _obj=None, win=w: spawned.remove(win) if win in spawned else None)
        w.show()
        status.setText(f"已启动：{title}")

    row = QHBoxLayout()
    for cls, label in (
        (FluentWindow, "FluentWindow"),
        (MSFluentWindow, "MSFluentWindow"),
        (SplitFluentWindow, "SplitFluentWindow"),
    ):
        b = PrimaryPushButton(f"启动 {label}", outer, FluentIcon.APPLICATION)
        b.clicked.connect(lambda _c=False, c=cls, t=label: _open_window(c, t))
        row.addWidget(b)
    row.addStretch(1)

    splash_card = CardWidget(outer)
    sl = QVBoxLayout(splash_card)
    sl.addWidget(StrongBodyLabel("SplashScreen 启动页", splash_card))
    sl.addWidget(BodyLabel("在窗口创建期间展示居中图标，初始化完成后调用 finish() 关闭。", splash_card))
    splash_btn = PushButton("预览 SplashScreen（1.2s 自动关闭）", splash_card, FluentIcon.PLAY)

    def _show_splash():
        from PySide6.QtCore import QTimer

        w = FluentWindow()
        w.setWindowTitle("SplashScreen 演示窗口")
        w.resize(760, 480)
        pg = SimpleCardWidget()
        pg.setObjectName("splashHome")
        QVBoxLayout(pg).addWidget(SubtitleLabel("启动完成，已进入主窗口", pg))
        w.addSubInterface(pg, FluentIcon.HOME, "首页")
        splash = SplashScreen(FluentIcon.APPLICATION, w)
        spawned.append(w)
        w.show()
        QTimer.singleShot(1200, lambda: splash.finish() if w in spawned else None)
        status.setText("已展示 SplashScreen（1.2 秒后自动关闭）。")

    splash_btn.clicked.connect(_show_splash)
    sl.addWidget(splash_btn, 0, Qt.AlignLeft)
    lay.addLayout(row)
    lay.addWidget(splash_card)
    lay.addWidget(status)
    lay.addStretch(1)
    _attach_window_cleanup(outer, spawned)
    return outer


def _preview_official_settings(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(12, 12, 12, 12), spacing=0)
    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.enableTransparentBackground()
    host = QWidget(scroll)
    host.setObjectName("officialSettingsHost")
    host.setStyleSheet("#officialSettingsHost { background: transparent; }")
    hl = QVBoxLayout(host)

    # In-memory config items (never touch disk)
    item_bool = ConfigItem("Demo", "AutoSave", True, BoolValidator())
    item_opt = OptionsConfigItem("Demo", "Mode", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
    item_range = RangeConfigItem("Demo", "Blur", 15, RangeValidator(0, 40))
    item_color = ColorConfigItem("Demo", "Accent", "#009faa")

    group = SettingCardGroup("设置卡片示例（内存配置，不写盘）", host)
    group.addSettingCard(SwitchSettingCard(FluentIcon.SAVE, "自动保存", "示例开关设置项", item_bool, group))
    group.addSettingCard(ComboBoxSettingCard(item_opt, FluentIcon.LAYOUT, "显示密度", "示例下拉选项", ["紧凑", "标准", "宽松"], group))
    group.addSettingCard(RangeSettingCard(item_range, FluentIcon.BRIGHTNESS, "模糊半径", "示例滑动条范围设置", group))
    group.addSettingCard(ColorSettingCard(item_color, FluentIcon.PALETTE, "强调色", "示例颜色设置项", group))
    group.addSettingCard(PushSettingCard("检查更新", FluentIcon.UPDATE, "软件版本", "当前为本地演示模式", group))
    group.addSettingCard(
        OptionsSettingCard(
            item_opt,
            FluentIcon.SETTING,
            "单选组设置",
            "示例 OptionsSettingCard",
            ["紧凑", "标准", "宽松"],
            group,
        )
    )
    hl.addWidget(group)
    hl.addStretch(1)
    scroll.setWidget(host)
    lay.addWidget(scroll, 1)
    return outer


def _preview_official_media(parent=None) -> QWidget:
    try:
        from PySide6 import QtMultimedia  # noqa: F401
        from fluentkit.multimedia import SimpleMediaPlayBar, StandardMediaPlayBar, VideoWidget
    except Exception as exc:
        return _fallback(
            "多媒体依赖不可用",
            f"无法导入 MediaPlayBar / VideoWidget：{exc}",
            "QtMultimedia 来自 PySide6-Addons。",
            parent,
        )

    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    lay.addWidget(StrongBodyLabel("SimpleMediaPlayBar", outer))
    simple = SimpleMediaPlayBar(outer)
    lay.addWidget(simple)

    lay.addWidget(StrongBodyLabel("StandardMediaPlayBar", outer))
    std = StandardMediaPlayBar(outer)
    lay.addWidget(std)

    lay.addWidget(StrongBodyLabel("VideoWidget 视口（当前未加载媒体文件，播放条可交互）", outer))
    vw = VideoWidget(outer)
    vw.setMinimumHeight(200)
    lay.addWidget(vw, 1)
    lay.addWidget(CaptionLabel("提示：未内置音视频示例文件；业务中调用 bar.player.setSource(QUrl.fromLocalFile(path)) 后即可播放。", outer))

    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        for bar in (simple, std):
            player = getattr(bar, "player", None)
            if player is not None and hasattr(player, "stop"):
                try:
                    player.stop()
                except Exception:
                    pass
        try:
            vw.close()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_official_labels_avatars(parent=None) -> QWidget:
    outer, lay = _preview_page(parent, margins=(16, 16, 16, 16), spacing=10)

    lay.addWidget(DisplayLabel("DisplayLabel", outer))
    lay.addWidget(TitleLabel("TitleLabel 标题", outer))
    lay.addWidget(SubtitleLabel("SubtitleLabel 副标题", outer))
    lay.addWidget(BodyLabel("BodyLabel 正文说明文字", outer))
    link = HyperlinkLabel(QUrl("https://github.com/liberalchang/PySide6-Fluent-Kit"), "HyperlinkLabel 仓库链接", outer)
    lay.addWidget(link)

    row = QHBoxLayout()
    pm = QPixmap(96, 96)
    pm.fill(QColor("#009faa"))
    av = AvatarWidget(outer)
    av.setImage(pm)
    av.setRadius(32)
    img_lbl = ImageLabel(outer)
    img_lbl.setImage(pm)
    img_lbl.setFixedSize(96, 64)
    img_lbl.setBorderRadius(8, 8, 8, 8)
    ic = IconWidget(FluentIcon.PALETTE, outer)
    ic.setFixedSize(36, 36)
    row.addWidget(av)
    row.addWidget(img_lbl)
    row.addWidget(ic)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addStretch(1)
    return outer


def _preview_official_supplement(parent=None) -> QWidget:
    """Interactive showcase for official controls not covered in examples/gallery/app/view."""
    from PySide6.QtCore import QStringListModel
    from fluentkit import (
        AdaptiveFlowLayout,
        DotInfoBadge,
        ElevatedCardWidget,
        FolderListDialog,
        HeaderCardWidget,
        IconInfoBadge,
        InfoLevel,
        ModelComboBox,
        NavigationInterface,
        NavigationItemPosition,
        NavigationPanel,
        PlainTextEdit,
        SystemTrayMenu,
        TextBrowser,
        TransitionStackedWidget,
    )
    from fluentkit.components.material import AcrylicComboBox, AcrylicLineEdit, AcrylicMenu

    outer, lay = _preview_page(parent, margins=(10, 10, 10, 10), spacing=0)
    tabs = TabWidget(outer)

    # Tab 1: Inputs & Cards
    t1 = QWidget(tabs)
    l1 = QVBoxLayout(t1)
    row_top = QHBoxLayout()
    mcb = ModelComboBox(t1)
    mcb.setModel(QStringListModel(["ModelComboBox A", "ModelComboBox B", "ModelComboBox C"]))
    mcb.setCurrentIndex(0)
    row_top.addWidget(CaptionLabel("ModelComboBox:", t1))
    row_top.addWidget(mcb, 1)
    l1.addLayout(row_top)

    pte = PlainTextEdit(t1)
    pte.setPlainText("PlainTextEdit 示例文本（支持纯文本编辑）。")
    pte.setMaximumHeight(80)
    tb = TextBrowser(t1)
    tb.setHtml("<b>TextBrowser</b> 示例：支持富文本 HTML 展示。")
    tb.setMaximumHeight(80)
    l1.addWidget(pte)
    l1.addWidget(tb)

    cards_row = QHBoxLayout()
    ec = ElevatedCardWidget(t1)
    QVBoxLayout(ec).addWidget(StrongBodyLabel("ElevatedCardWidget", ec))
    hc = HeaderCardWidget(t1)
    hc.setTitle("HeaderCardWidget")
    hc.viewLayout.addWidget(BodyLabel("带标题栏的官方卡片容器", hc))
    cards_row.addWidget(ec, 1)
    cards_row.addWidget(hc, 1)
    l1.addLayout(cards_row)
    l1.addStretch(1)
    tabs.addTab(t1, "输入与卡片")

    # Tab 2: AdaptiveFlowLayout / NavigationInterface / NavigationPanel
    t2 = QWidget(tabs)
    l2 = QVBoxLayout(t2)
    flow_host = CardWidget(t2)
    flow = AdaptiveFlowLayout(flow_host)
    for i in range(6):
        flow.addWidget(PushButton(f"流式项 {i + 1}", flow_host))
    l2.addWidget(CaptionLabel("AdaptiveFlowLayout", t2))
    l2.addWidget(flow_host)

    nav_row = QHBoxLayout()
    ni_box = CardWidget(t2)
    ni_box.setMinimumHeight(240)
    ni_lay = QVBoxLayout(ni_box)
    ni_lay.addWidget(CaptionLabel("NavigationInterface（展开态）", ni_box))
    ni = NavigationInterface(ni_box, showMenuButton=True, collapsible=True)
    ni.setExpandWidth(210)
    ni.addItem("ni_home", FluentIcon.HOME, "首页", position=NavigationItemPosition.TOP)
    ni.addItem("ni_set", FluentIcon.SETTING, "设置", position=NavigationItemPosition.BOTTOM)
    ni_lay.addWidget(ni, 1)

    np_box = CardWidget(t2)
    np_box.setMinimumHeight(240)
    np_lay = QVBoxLayout(np_box)
    np_lay.addWidget(CaptionLabel("NavigationPanel（展开态）", np_box))
    np_panel = NavigationPanel(np_box)
    np_panel.setExpandWidth(210)
    np_panel.setMenuButtonVisible(True)
    np_panel.addItem("np_home", FluentIcon.HOME, "面板项 A")
    np_panel.addItem("np_data", FluentIcon.VIEW, "面板项 B")
    np_lay.addWidget(np_panel, 1)

    nav_row.addWidget(ni_box, 1)
    nav_row.addWidget(np_box, 1)
    l2.addLayout(nav_row, 1)
    QTimer.singleShot(0, lambda: (ni.panel.expand(False), np_panel.expand(False)))
    tabs.addTab(t2, "布局与导航")

    # Tab 3: Badges, TransitionStackedWidget, SystemTrayMenu, FolderListDialog
    t3 = QWidget(tabs)
    l3 = QVBoxLayout(t3)
    b_row = QHBoxLayout()
    b_row.addWidget(BodyLabel("DotInfoBadge:", t3))
    b_row.addWidget(DotInfoBadge(t3, level=InfoLevel.SUCCESS))
    b_row.addWidget(DotInfoBadge(t3, level=InfoLevel.WARNING))
    b_row.addWidget(DotInfoBadge(t3, level=InfoLevel.ERROR))
    b_row.addSpacing(18)
    b_row.addWidget(BodyLabel("IconInfoBadge:", t3))
    b_row.addWidget(IconInfoBadge.attension(FluentIcon.ACCEPT, t3))
    b_row.addWidget(IconInfoBadge.error(FluentIcon.CANCEL, t3))
    b_row.addStretch(1)
    l3.addLayout(b_row)

    stack = TransitionStackedWidget(t3)
    s_a = CardWidget(stack)
    QVBoxLayout(s_a).addWidget(SubtitleLabel("TransitionStackedWidget 页 A", s_a))
    s_b = CardWidget(stack)
    QVBoxLayout(s_b).addWidget(SubtitleLabel("TransitionStackedWidget 页 B", s_b))
    stack.addWidget(s_a)
    stack.addWidget(s_b)
    sw_btn = PushButton("切换过渡页 A / B", t3)
    sw_btn.clicked.connect(lambda: stack.setCurrentIndex(1 - stack.currentIndex()))
    l3.addWidget(sw_btn, 0, Qt.AlignLeft)
    l3.addWidget(stack, 1)

    d_row = QHBoxLayout()
    tray_status = CaptionLabel("点击按钮演示菜单与对话框", t3)
    tray_btn = PushButton("弹出 SystemTrayMenu", t3)

    def _show_tray():
        menu = SystemTrayMenu("Tray", tray_btn)
        menu.addAction(Action(FluentIcon.HOME, "显示主窗口", triggered=lambda: tray_status.setText("SystemTrayMenu: 显示主窗口")))
        menu.addAction(Action(FluentIcon.CLOSE, "退出", triggered=lambda: tray_status.setText("SystemTrayMenu: 退出")))
        menu.exec(tray_btn.mapToGlobal(tray_btn.rect().bottomLeft()))

    folder_btn = PushButton("打开 FolderListDialog", t3)

    def _show_folders():
        dlg = FolderListDialog([], "文件夹列表", "示例 FolderListDialog", outer.window())
        dlg.exec()
        tray_status.setText(f"FolderListDialog 关闭，当前 {len(dlg.folderPaths)} 项")

    tray_btn.clicked.connect(_show_tray)
    folder_btn.clicked.connect(_show_folders)
    d_row.addWidget(tray_btn)
    d_row.addWidget(folder_btn)
    d_row.addWidget(tray_status, 1)
    l3.addLayout(d_row)
    tabs.addTab(t3, "徽标/过渡/菜单")

    # Tab 4: Acrylic controls
    t4 = QWidget(tabs)
    l4 = QVBoxLayout(t4)
    ale = AcrylicLineEdit(t4)
    ale.setPlaceholderText("AcrylicLineEdit 输入示例")
    acb = AcrylicComboBox(t4)
    acb.addItems(["AcrylicComboBox 项 1", "AcrylicComboBox 项 2", "AcrylicComboBox 项 3"])
    am_btn = PushButton("弹出 AcrylicMenu", t4)

    def _show_acrylic_menu():
        m = AcrylicMenu(parent=am_btn)
        m.addAction(Action(FluentIcon.EDIT, "亚克力菜单项 1"))
        m.addAction(Action(FluentIcon.SAVE, "亚克力菜单项 2"))
        m.exec(am_btn.mapToGlobal(am_btn.rect().bottomLeft()))

    am_btn.clicked.connect(_show_acrylic_menu)
    l4.addWidget(CaptionLabel("AcrylicLineEdit / AcrylicComboBox / AcrylicMenu", t4))
    l4.addWidget(ale)
    l4.addWidget(acb)
    l4.addWidget(am_btn, 0, Qt.AlignLeft)
    l4.addStretch(1)
    tabs.addTab(t4, "亚克力材质")

    lay.addWidget(tabs, 1)
    outer.tabs = tabs
    return outer


EXTRA_PREVIEW_FACTORIES: Dict[str, Callable[[Optional[QWidget]], QWidget]] = {
    "extra_icons": _preview_extra_icons,
    "enhanced_inputs": _preview_enhanced_inputs,
    "label_line_edit": _preview_label_line_edit,
    "clickable_slider": _preview_clickable_slider,
    "tool_tip_slider": _preview_tool_tip_slider,
    "color_pickers": _preview_color_pickers,
    "top_navigation_window": _preview_top_navigation_window,
    "drawer_window": _preview_drawer_window,
    "hybrid_window": _preview_hybrid_window,
    "hybrid_splash_screen": _preview_hybrid_splash_screen,
    "menu_bar": _preview_menu_bar,
    "menu_bar_item": _preview_menu_bar_item,
    "fluent_splitter": _preview_fluent_splitter,
    "command_bar_variants": _preview_command_bar_variants,
    "tool_panel": _preview_tool_panel,
    "vispy_2d_3d_drawing": _preview_vispy_2d_3d_drawing,
    "chat_streaming_web": _preview_chat_streaming_web,
    "chat_native": _preview_chat_native,
    "official_windows": _preview_official_windows,
    "official_settings": _preview_official_settings,
    "official_media": _preview_official_media,
    "official_labels_avatars": _preview_official_labels_avatars,
    "official_supplement": _preview_official_supplement,
}
