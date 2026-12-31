# coding:utf-8
"""Runnable preview widget factories for Liber Gallery.

Each factory returns a QWidget (optionally defining a cleanup() method for
safe resource release when switching pages or closing the Gallery).
Missing optional dependencies (numpy / vispy / WebEngine) degrade cleanly
with an informative EmptyState instead of crashing.
"""

import os
from typing import Callable, Dict, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fluentkit import (
    Action,
    AdaptiveGridLayout,
    ApprovalCard,
    AssistantPanel,
    BodyLabel,
    CaptionLabel,
    CardWidget,
    ChatInput,
    CheckBox,
    CitationItem,
    CitationView,
    CodeBlockWidget,
    ComboBox,
    CommandBar,
    CommandManager,
    CommandPalette,
    DataColumn,
    DataColumnType,
    DiffView,
    DiffViewMode,
    DragOnlySplitter,
    EmptyState,
    FluentDataGrid,
    FluentDockWidget,
    FluentForm,
    FluentIcon,
    FormFieldSpec,
    FormFieldType,
    ListDetailsView,
    ListWidget,
    NumberBox,
    PathMode,
    PathPicker,
    PrimaryPushButton,
    PropertyGrid,
    PropertySpec,
    PropertyType,
    PushButton,
    ScrollArea,
    SemanticColor,
    SendShortcutMode,
    SimpleCardWidget,
    Skeleton,
    SkeletonShape,
    Slider,
    SortableTableWidget,
    StateView,
    StatusBadge,
    StatusBar,
    StatusLevel,
    StrongBodyLabel,
    SuggestionCardGroup,
    SuggestionItem,
    Tag,
    TagVariant,
    ToolCallCard,
    ToolCallStatus,
    TopNavigationBar,
    UnitSpinBox,
    ViewState,
    colorToQss,
    designTokens,
    semanticColor,
)
from .preview_i18n import is_english, t


def preview_root(parent: Optional[QWidget] = None, *, object_name: str = "GalleryPreviewPage") -> SimpleCardWidget:
    """Create a theme-aware FluentKit card surface used as a preview root."""
    root = SimpleCardWidget(parent)
    root.setObjectName(object_name)
    return root


def preview_page(
    parent: Optional[QWidget] = None,
    *,
    margins=(18, 16, 18, 16),
    spacing: int = 12,
    object_name: str = "GalleryPreviewPage",
    orientation: str = "vertical",
):
    """Create a themed preview card with a vertical (default) or horizontal layout."""
    root = preview_root(parent, object_name=object_name)
    lay = QHBoxLayout(root) if orientation == "horizontal" else QVBoxLayout(root)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return root, lay


def _wrap_card(title: str, subtitle: str = "", parent: Optional[QWidget] = None):
    outer, lay = preview_page(parent, margins=(18, 16, 18, 16), spacing=12)

    head = StrongBodyLabel(title, outer)
    head.setStyleSheet("font-weight: 600; font-size: 14px; background: transparent;")
    lay.addWidget(head)
    if subtitle:
        sub = CaptionLabel(subtitle, outer)
        sub.setWordWrap(True)
        sub.setObjectName("GalleryCardCaption")
        sub.setStyleSheet("font-size: 13px; background: transparent;")
        lay.addWidget(sub)

    return outer, lay


def build_dependency_fallback(title: str, reason: str, hint: str = "", parent: Optional[QWidget] = None) -> QWidget:
    box, lay = preview_page(parent, margins=(20, 20, 20, 20), spacing=0, object_name="GalleryDependencyFallback")
    desc = f"{reason}\n{hint}".strip()
    empty = EmptyState(
        title=title,
        description=desc,
        icon=FluentIcon.INFO,
        parent=box,
    )
    lay.addWidget(empty, 1)
    return box


# ---------------- 输入 ----------------
def _preview_number_box(parent=None) -> QWidget:
    outer, lay = _wrap_card("NumberBox 数值输入", "支持范围限制、步进与小数位数。", parent)
    row = QHBoxLayout()
    box = NumberBox(outer, value=42, minimum=0, maximum=200, step=2, decimals=0)
    dec_box = NumberBox(outer, value=3.14, minimum=-10, maximum=10, step=0.25, decimals=2)
    for editor in (box.lineEdit(), dec_box.lineEdit()):
        editor.setObjectName("GalleryNumberEditor")
    status = CaptionLabel("当前值：42 / 3.14", outer)
    box.valueChanged.connect(lambda v: status.setText(f"当前值：{v:g} / {dec_box.value():.2f}"))
    dec_box.valueChanged.connect(lambda v: status.setText(f"当前值：{box.value():g} / {v:.2f}"))
    row.addWidget(BodyLabel("整数：", outer))
    row.addWidget(box)
    row.addSpacing(16)
    row.addWidget(BodyLabel("浮点：", outer))
    row.addWidget(dec_box)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(status)
    return outer


def _preview_unit_spin_box(parent=None) -> QWidget:
    outer, lay = _wrap_card("UnitSpinBox 单位换算", "切换单位时自动按系数换算并保持 baseValue() 一致。", parent)
    spin = UnitSpinBox(
        outer,
        value=1250.0,
        units=[("mm", 1.0), ("cm", 10.0), ("m", 1000.0)],
        minimum=0.0,
        maximum=100000.0,
        decimals=3,
    )
    info = CaptionLabel("", outer)

    def _refresh(*_a):
        info.setText(f"显示值：{spin.value():.3f} {spin.unit()} · 基准值：{spin.baseValue():.3f} mm")

    spin.valueChanged.connect(_refresh)
    spin.unitChanged.connect(_refresh)
    _refresh()
    lay.addWidget(spin)
    lay.addWidget(info)
    return outer


def _preview_path_picker(parent=None) -> QWidget:
    outer, lay = _wrap_card("PathPicker 路径选择", "支持文件/目录模式、过滤、清空与存在性校验。", parent)
    picker = PathPicker(
        outer,
        mode=PathMode.FILE,
        filter="三维资源 (*.pcd *.stl *.ply *.glb *.png)",
        placeholder="请选择或输入本地路径…",
        dialogHandler=lambda _p, _m, _cap, _d, _f: "demo/warehouse_map.pcd",
    )
    info = CaptionLabel("当前路径：未选择", outer)
    picker.pathChanged.connect(lambda p: info.setText(f"当前路径：{p or '未选择'}"))
    lay.addWidget(picker)
    lay.addWidget(info)
    return outer


def _preview_chat_input(parent=None) -> QWidget:
    outer, lay = _wrap_card("ChatInput 对话输入", "支持 Enter / Ctrl+Enter 发送模式、字数限制与流式停止态。", parent)
    inp = ChatInput("输入问题，Enter 发送 / Shift+Enter 换行…", outer, maxLength=2000)
    log = CaptionLabel("最近发送：暂无", outer)
    inp.sendRequested.connect(lambda t: log.setText(f"最近发送：{t}"))
    toggle_btn = PushButton("切换流式停止态", outer)
    toggle_btn.setCheckable(True)
    toggle_btn.toggled.connect(lambda on: inp.setStopping(on))
    lay.addWidget(inp)
    lay.addWidget(toggle_btn)
    lay.addWidget(log)
    return outer


# ---------------- 数据 ----------------
def _preview_file_manager_page(parent=None) -> QWidget:
    from .pages.file_manager_page import FileManagerPage

    return FileManagerPage(parent=parent, totalItems=128, pageSize=20)


def _preview_sortable_table(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=10)

    tip = CaptionLabel("点击表头进行三态排序（降序 / 升序 / 恢复默认顺序），UserRole 与稀疏行数据完整保留。", outer)
    tip.setWordWrap(True)
    lay.addWidget(tip)

    table = SortableTableWidget(outer)
    table.setColumnCount(4)
    table.setHorizontalHeaderLabels(["名称", "大小(KB)", "修改时间", "状态"])
    rows = [
        ("config.json", "12.5", "2026-12-22 18:10", "已就绪", {"id": 101}),
        ("warehouse_map.pcd", "4280.0", "2026-12-23 10:30", "同步中", {"id": 102}),
        ("calibration_report.pdf", "318.2", "2026-12-21 09:45", "已锁定", {"id": 103}),
        ("frame_0042.png", "956.8", "2026-12-23 14:15", "已就绪", {"id": 104}),
        ("nav_runtime.log", "88.0", "2026-12-24 08:05", "异常", {"id": 105}),
    ]
    table.setRowCount(len(rows))
    for r, (name, size, mtime, st, meta) in enumerate(rows):
        it_name = QTableWidgetItem(name)
        it_name.setData(Qt.UserRole, meta)
        it_name.setCheckState(Qt.Checked if r == 0 else Qt.Unchecked)
        table.setItem(r, 0, it_name)
        table.setItem(r, 1, QTableWidgetItem(size))
        table.setItem(r, 2, QTableWidgetItem(mtime))
        table.setItem(r, 3, QTableWidgetItem(st))
    table.resizeColumnsToContents()
    lay.addWidget(table, 1)

    status = CaptionLabel("", outer)

    def _inspect():
        row = table.currentRow()
        if row >= 0 and table.item(row, 0):
            status.setText(f"当前行 {row} UserRole = {table.item(row, 0).data(Qt.UserRole)}")

    table.itemSelectionChanged.connect(_inspect)
    status.setText("提示：选中任意行可核对 UserRole 未在排序后丢失。")
    lay.addWidget(status)
    return outer


def _preview_fluent_data_grid(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=0)
    cols = [
        DataColumn("name", t("名称", "Name"), DataColumnType.TEXT, stretch=True, editable=True),
        DataColumn("size_kb", t("大小", "Size"), DataColumnType.NUMBER, width=100, unit="KB", decimals=1, editable=True),
        DataColumn(
            "status",
            t("状态", "Status"),
            DataColumnType.STATUS,
            width=96,
            statusMap={"ready": t("已就绪", "Ready"), "syncing": t("同步中", "Syncing"), "error": t("异常", "Error")},
            statusLevelMap={"ready": StatusLevel.SUCCESS, "syncing": StatusLevel.INFO, "error": StatusLevel.ERROR},
        ),
    ]
    recs = [
        {"id": 1, "name": "config.json", "size_kb": 12.5, "status": "ready"},
        {"id": 2, "name": "map.pcd", "size_kb": 4280.0, "status": "syncing"},
        {"id": 3, "name": "runtime.log", "size_kb": 88.0, "status": "error"},
    ]
    grid = FluentDataGrid(columns=cols, records=recs, idField="id", checkable=True, editable=True, parent=outer)
    lay.addWidget(grid, 1)
    return outer


def _preview_property_grid(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=0)
    specs = [
        PropertySpec("host", "主机", group="连接", valueType=PropertyType.TEXT, default="127.0.0.1"),
        PropertySpec("port", "端口", group="连接", valueType=PropertyType.INT, default=8080, minimum=1, maximum=65535),
        PropertySpec("timeout", "超时", group="高级", valueType=PropertyType.FLOAT, default=5.0, minimum=0.1, maximum=120.0, unit="s"),
        PropertySpec("tls", "启用 TLS", group="高级", valueType=PropertyType.BOOL, default=True),
        PropertySpec("log_level", "日志级别", group="高级", valueType=PropertyType.ENUM, default="info", options=[("debug", "Debug"), ("info", "Info"), ("warn", "Warn")]),
    ]
    pg = PropertyGrid(properties=specs, parent=outer)
    lay.addWidget(pg, 1)
    return outer


def _preview_fluent_form(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=10)

    form = FluentForm(
        fields=[
            FormFieldSpec("name", "名称", FormFieldType.TEXT, required=True, placeholder="必填：请输入名称"),
            FormFieldSpec("count", "数量", FormFieldType.INT, default=10, minimum=1, maximum=999),
            FormFieldSpec("readonly", "启用只读", FormFieldType.BOOL, default=False),
            FormFieldSpec("reason", "锁定原因", FormFieldType.TEXT, visibleWhen=lambda v: bool(v.get("readonly")), requiredWhen=lambda v: bool(v.get("readonly"))),
        ],
        parent=outer,
    )
    lay.addWidget(form, 1)
    btns = QHBoxLayout()
    result = CaptionLabel("", outer)
    submit = PrimaryPushButton("校验提交", outer)
    submit.clicked.connect(lambda: result.setText("校验通过！" if form.validate(focusFirstError=True) else "存在必填项未填写，已定位错误。"))
    reset = PushButton("重置", outer)
    reset.clicked.connect(form.reset)
    btns.addWidget(result, 1)
    btns.addWidget(reset)
    btns.addWidget(submit)
    lay.addLayout(btns)
    return outer


# ---------------- 导航 ----------------
def _preview_top_navigation_bar(parent=None) -> QWidget:
    outer, lay = _wrap_card(
        "TopNavigationBar 轻量模式与响应式折叠",
        "默认保持卡片模式（card）；开启 light 后以底部指示条为主、弱化选中背景。拖动滑块模拟窗口宽度。",
        parent,
    )

    controls = QHBoxLayout()
    style_combo = ComboBox(outer)
    style_combo.addItem("轻量模式 (light)", userData="light")
    style_combo.addItem("卡片模式 (card - 默认)", userData="card")
    controls.addWidget(BodyLabel("样式：", outer))
    controls.addWidget(style_combo)
    controls.addSpacing(16)
    controls.addWidget(BodyLabel("模拟宽度：", outer))
    width_slider = Slider(Qt.Horizontal, outer)
    width_slider.setRange(320, 920)
    width_slider.setValue(860)
    width_val = CaptionLabel("860 px（显示文字）", outer)
    controls.addWidget(width_slider, 1)
    controls.addWidget(width_val)
    lay.addLayout(controls)

    nav_host = CardWidget(outer)
    nh_lay = QVBoxLayout(nav_host)
    nh_lay.setContentsMargins(8, 8, 8, 8)
    nav = TopNavigationBar(nav_host, showReturnButton=False)
    nav.setItemStyle("light")
    nav.setResponsiveWidth(620, 720)
    for key, icon, label in (
        ("overview", FluentIcon.HOME, "概览"),
        ("data", FluentIcon.DOCUMENT, "数据管理"),
        ("scene", FluentIcon.VIEW, "三维视图"),
        ("settings", FluentIcon.SETTING, "系统设置"),
    ):
        nav.addItem(key, icon, label)
    nav.setCurrentItem("data")
    nh_lay.addWidget(nav)
    lay.addWidget(nav_host)

    state_label = CaptionLabel("当前样式：light · 当前项：data · 键盘：Tab 进入后 ←/→ 移动、Enter 激活", outer)
    lay.addWidget(state_label)

    def _on_style(idx: int):
        st = style_combo.itemData(idx)
        nav.setItemStyle(st)
        state_label.setText(f"当前样式：{st} · 文字可见：{nav.isTextVisible()} · 键盘：Tab 进入后 ←/→ 移动、Enter 激活")

    def _on_width(w: int):
        if w < 620 and nav.isTextVisible():
            nav.setTextVisible(False)
        elif w >= 720 and not nav.isTextVisible():
            nav.setTextVisible(True)
        nav_host.setMaximumWidth(w)
        width_val.setText(f"{w} px（{'显示文字' if nav.isTextVisible() else '仅图标+提示'}）")
        state_label.setText(f"当前样式：{nav.itemStyle()} · 文字可见：{nav.isTextVisible()}")

    style_combo.currentIndexChanged.connect(_on_style)
    width_slider.valueChanged.connect(_on_width)
    outer.topNavBar = nav
    outer.widthSlider = width_slider
    outer.styleCombo = style_combo
    return outer


# ---------------- 命令 ----------------
def _preview_command_bar(parent=None) -> QWidget:
    outer, lay = _wrap_card(
        "CommandBar 命令栏与响应式溢出",
        "共享 Qt QAction，宽窗口显示图标与文字，窄窗口收入更多菜单并避免孤立分隔符。",
        parent,
    )
    bar = CommandBar(outer)
    log = CaptionLabel("点击任意命令查看触发记录…", outer)
    for icon, text in (
        (FluentIcon.ADD, "新建"),
        (FluentIcon.SAVE, "保存"),
        (FluentIcon.SYNC, "刷新"),
    ):
        bar.addAction(Action(icon, text, triggered=lambda _c=False, t=text: log.setText(f"触发命令：{t}")))
    bar.addSeparator()
    for icon, text in (
        (FluentIcon.EDIT, "重命名"),
        (FluentIcon.DELETE, "删除"),
    ):
        bar.addAction(Action(icon, text, triggered=lambda _c=False, t=text: log.setText(f"触发命令：{t}")))
    bar.addHiddenAction(Action(FluentIcon.SETTING, "高级设置", triggered=lambda: log.setText("触发溢出命令：高级设置")))
    bar.addHiddenAction(Action(FluentIcon.INFO, "关于", triggered=lambda: log.setText("触发溢出命令：关于")))
    lay.addWidget(bar)
    lay.addWidget(log)
    return outer


def _preview_command_palette(parent=None) -> QWidget:
    outer, lay = _wrap_card(
        "CommandManager / CommandPalette",
        "单一真实 QAction 同步菜单、快捷键与命令搜索面板。",
        parent,
    )
    mgr = CommandManager(outer)
    log = CaptionLabel(t("已注册 4 条命令，点击下方按钮或直接搜索执行。", "4 commands registered; click a button or search to execute."), outer)
    cmds = [
        ("file.new", t("新建工程", "New Project"), t("文件", "File"), "Ctrl+N"),
        ("file.open", t("打开文件", "Open File"), t("文件", "File"), "Ctrl+O"),
        ("view.fit", t("适配三维视角", "Fit 3D View"), t("视图", "View"), "F"),
        ("theme.toggle", t("切换深浅主题", "Toggle Theme"), t("外观", "Appearance"), "Ctrl+T"),
    ]
    for cid, text, grp, shortcut in cmds:
        act = QAction(text, outer)
        if shortcut:
            act.setShortcut(shortcut)
        act.triggered.connect(lambda _c=False, txt=text, c=cid: log.setText(f"执行命令：{txt} ({c})"))
        mgr.registerAction(cid, act, group=grp, keywords=[cid, text])

    palette = CommandPalette(mgr, outer, language="en" if is_english() else "zh", closeOnDeactivate=False)
    open_btn = PrimaryPushButton(t("打开命令面板", "Open Command Palette"), outer, FluentIcon.SEARCH)
    open_btn.clicked.connect(lambda: palette.showPalette())
    run_btn = PushButton(t("通过管理器执行「适配三维视角」", 'Run "Fit 3D View" via manager'), outer)
    run_btn.clicked.connect(lambda: mgr.execute("view.fit"))
    row = QHBoxLayout()
    row.addWidget(open_btn)
    row.addWidget(run_btn)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(log)
    outer.commandManager = mgr
    outer.commandPalette = palette
    return outer


def _preview_command_manager(parent=None) -> QWidget:
    outer, lay = _wrap_card(
        "CommandManager 命令管理器",
        "集中注册、绑定与执行 QAction 命令，统一维护分组、关键词、快捷键与最近命令。",
        parent,
    )
    mgr = CommandManager(outer)
    log = CaptionLabel(t("已注册 3 条命令，点击按钮通过管理器执行。", "3 commands registered; click a button to execute via the manager."), outer)
    log.setObjectName("GalleryCardCaption")
    row = QHBoxLayout()
    for cid, text, grp in (
        ("file.new", t("新建工程", "New Project"), t("文件", "File")),
        ("file.save", t("保存", "Save"), t("文件", "File")),
        ("view.fit", t("适配三维视角", "Fit 3D View"), t("视图", "View")),
    ):
        act = QAction(text, outer)
        act.triggered.connect(lambda _c=False, txt=text, c=cid: log.setText(f"执行命令：{txt} ({c})"))
        mgr.registerAction(cid, act, group=grp, keywords=[cid, text])
        btn = PushButton(text, outer)
        btn.clicked.connect(lambda _c=False, c=cid: mgr.execute(c))
        row.addWidget(btn)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(log)
    outer.commandManager = mgr
    return outer


# ---------------- 布局 ----------------
def _preview_adaptive_layout(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=0)
    tip = CaptionLabel("AdaptiveGridLayout：随容器宽度自动切换列数（等高卡片）。", outer)
    lay.addWidget(tip)

    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.enableTransparentBackground()
    content = QWidget(scroll)
    content.setObjectName("adaptiveScrollContent")
    content.setStyleSheet("#adaptiveScrollContent { background: transparent; }")
    grid = AdaptiveGridLayout(content, minItemWidth=160, equalRowHeight=True)
    for i in range(6):
        card = CardWidget(content)
        cl = QVBoxLayout(card)
        cl.addWidget(StrongBodyLabel(f"卡片 #{i + 1}", card))
        cl.addWidget(CaptionLabel("响应式自适应单元", card))
        grid.addWidget(card)
    scroll.setWidget(content)
    lay.addWidget(scroll, 1)
    return outer


def _preview_list_details_view(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=0)
    view = ListDetailsView(outer)
    lst = ListWidget(view)
    detail_label = BodyLabel("选择左侧条目查看详情。", view)
    detail_label.setAlignment(Qt.AlignCenter)
    items = ["config.json", "warehouse_map.pcd", "calibration_report.pdf", "scene.glb"]
    lst.addItems(items)
    lst.currentTextChanged.connect(lambda t: detail_label.setText(f"详情：{t}\n\n在窄屏下自动切换为单页下钻视图。"))
    view.setListWidget(lst)
    view.setDetailWidget(detail_label)
    lst.setCurrentRow(0)
    lay.addWidget(view, 1)
    return outer


def _preview_fluent_dock_widget(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=0)
    main = QMainWindow(outer)
    main.setObjectName("galleryDockPreviewMain")
    main.setWindowFlags(Qt.Widget)
    center = BodyLabel("主工作区内容（支持左右/上下四向停靠与标签合并）", main)
    center.setAlignment(Qt.AlignCenter)
    main.setCentralWidget(center)
    left_dock = FluentDockWidget("图层面板", main, objectName="galleryLeftDock", widget=CaptionLabel("左侧停靠区", main))
    right_dock = FluentDockWidget("属性面板", main, objectName="galleryRightDock", widget=CaptionLabel("右侧停靠区", main))
    main.addDockWidget(Qt.LeftDockWidgetArea, left_dock)
    main.addDockWidget(Qt.RightDockWidgetArea, right_dock)

    def _style_dock_main(*_args):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=main))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=main))
        main.setStyleSheet(f"#galleryDockPreviewMain {{ background-color: {bg}; color: {fg}; }}")

    designTokens.subscribe(main, _style_dock_main)
    _style_dock_main()
    lay.addWidget(main, 1)
    return outer


# ---------------- 反馈 ----------------
def _preview_state_feedback(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(16, 14, 16, 14), spacing=10)

    btns = QHBoxLayout()
    content = QWidget(outer)
    cl = QVBoxLayout(content)
    cl.addWidget(BodyLabel("正常数据内容已就绪。", content))
    cl.addWidget(Skeleton(SkeletonShape.TEXT, content, lines=3, animated=False))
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
    return outer


def _preview_status_indicators(parent=None) -> QWidget:
    outer, lay = _wrap_card("StatusBadge / Tag / StatusBar", "语义状态徽标、可关闭/可勾选标签与底部状态栏。", parent)
    row1 = QHBoxLayout()
    for text, lvl in (
        ("就绪", StatusLevel.SUCCESS),
        ("进行中", StatusLevel.INFO),
        ("警告", StatusLevel.WARNING),
        ("错误", StatusLevel.ERROR),
        ("默认", StatusLevel.NEUTRAL),
    ):
        row1.addWidget(StatusBadge(text, level=lvl, parent=outer, showDot=True))
    row1.addStretch(1)
    lay.addLayout(row1)

    row2 = QHBoxLayout()
    for text, var in (
        ("PCD", TagVariant.INFO),
        ("GLB", TagVariant.SUCCESS),
        ("PLY", TagVariant.ACCENT),
        ("IMG", TagVariant.WARNING),
    ):
        row2.addWidget(Tag(text, variant=var, parent=outer, checkable=True))
    row2.addStretch(1)
    lay.addLayout(row2)

    sb = StatusBar(outer)
    sb.setPersistentMessage("5 个图层 · 5 个可见 · 就绪")
    sb.addPermanentWidget(StatusBadge("在线", level=StatusLevel.SUCCESS, parent=sb, showDot=True))
    lay.addWidget(sb)
    return outer


# ---------------- 绘图 ----------------
def _preview_scene_viewer_page(parent=None) -> QWidget:
    from .pages.scene_viewer_page import SceneViewerPage

    return SceneViewerPage(parent=parent, autoLoadSamples=True)


def _preview_scene_property_panel(parent=None) -> QWidget:
    import tempfile
    from pathlib import Path
    from fluentkit import LayerTransform, ReadOptions, ScenePropertyPanel, VispySceneView, read_asset
    from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples

    outer = preview_root(parent, object_name="GalleryScenePropertyPreview")
    tmp = tempfile.TemporaryDirectory(prefix="qfw_gallery_prop_")
    samples = generate_synthetic_samples(Path(tmp.name))

    lay = QHBoxLayout(outer)
    lay.setContentsMargins(12, 12, 12, 12)
    lay.setSpacing(10)

    scene = VispySceneView(outer)
    pcd_asset = read_asset(samples["pcd"], ReadOptions(sample_step=1))
    scene.add_asset(pcd_asset, transform=LayerTransform(position=(1.0, 2.0, 0.5)), fit=True)

    panel = ScenePropertyPanel(scene, outer)
    panel.setMinimumWidth(300)
    lay.addWidget(scene, 1)
    lay.addWidget(panel, 1)

    outer.sceneView = scene
    outer.propertyPanel = panel
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        panel.shutdown()
        scene.shutdown()
        tmp.cleanup()

    outer.cleanup = _cleanup
    return outer


def _preview_scene_overlays_measure(parent=None) -> QWidget:
    import tempfile
    from pathlib import Path

    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import (
            AxisIndicator,
            LayerPanel,
            MeasureTool,
            ReadOptions,
            ScaleBar,
            ViewCube,
            VispySceneView,
            read_asset,
        )
        from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
    except Exception as exc:
        return build_dependency_fallback(
            "缺少三维可视化依赖",
            f"无法加载 LayerPanel / 视角辅助 / 测量工具：{exc}",
            "请安装完整依赖：pip install -e \".[full]\"",
            parent,
        )

    outer, root = preview_page(parent, margins=(10, 10, 10, 10), spacing=8)

    tmp = tempfile.TemporaryDirectory(prefix="liber_overlays_")
    scene = VispySceneView(outer)
    layers = LayerPanel(scene, outer)
    layers.setMinimumWidth(260)
    layers.setMaximumWidth(340)

    # Load lightweight synthetic samples so LayerPanel has real rows & viewport renders 3D content
    first_lid = ""
    try:
        samples = generate_synthetic_samples(Path(tmp.name))
        if "pcd" in samples:
            first_lid = scene.add_asset(read_asset(samples["pcd"], ReadOptions(sample_step=4)))
        if "stl" in samples:
            lid = scene.add_asset(read_asset(samples["stl"]))
            first_lid = first_lid or lid
        if "ply" in samples:
            lid = scene.add_asset(read_asset(samples["ply"]))
            first_lid = first_lid or lid
    except Exception:
        pass

    splitter = DragOnlySplitter(Qt.Horizontal, outer)
    splitter.setHandleWidth(6)
    splitter.setChildrenCollapsible(False)
    splitter.addWidget(layers)

    right = QWidget(splitter)
    rl = QVBoxLayout(right)
    rl.setContentsMargins(0, 0, 0, 0)
    rl.setSpacing(6)
    rl.addWidget(scene, 1)

    hud = QHBoxLayout()
    hud.setContentsMargins(4, 0, 4, 0)
    hud.setSpacing(8)
    axis = AxisIndicator(scene, right)
    cube = ViewCube(scene, right)
    scale = ScaleBar(scene, unit="m", parent=right)
    hud.addWidget(axis)
    hud.addWidget(cube)
    hud.addStretch(1)
    hud.addWidget(scale)
    rl.addLayout(hud)

    measure = MeasureTool(scene, unit="m", parent=right)
    measure.add_point((0.0, 0.0, 0.0))
    measure.add_point((3.0, 4.0, 0.0))

    mbar = QHBoxLayout()
    summary = CaptionLabel("示例测距：2 点 · 5.000 m", right)

    def _on_measure(data: dict):
        summary.setText(f"测距：{data['point_count']} 点 · {data['formatted_total']}")

    measure.measurementChanged.connect(_on_measure)

    add_btn = PushButton("添加测距点", right)
    clear_btn = PushButton("清除测距", right)
    add_btn.clicked.connect(lambda: measure.add_point((3.0, 4.0, 2.0)))
    clear_btn.clicked.connect(measure.clear)
    mbar.addWidget(summary, 1)
    mbar.addWidget(add_btn)
    mbar.addWidget(clear_btn)
    rl.addLayout(mbar)

    splitter.addWidget(right)
    splitter.setStretchFactor(0, 0)
    splitter.setStretchFactor(1, 1)
    splitter.setSizes([280, 760])
    root.addWidget(splitter, 1)

    def _deferred_fit():
        if not outer._cleaned:
            try:
                scene.set_camera_state(center=(1.5, 1.5, 0.5), distance=13.5, elevation=28.0, azimuth=42.0)
            except Exception:
                if first_lid:
                    try:
                        scene.fit_layer(first_lid)
                    except Exception:
                        pass

    QTimer.singleShot(0, _deferred_fit)

    outer.sceneView = scene
    outer.layerPanel = layers
    outer.axisIndicator = axis
    outer.viewCube = cube
    outer.scaleBar = scale
    outer.measureTool = measure
    outer.summaryLabel = summary
    outer.splitter = splitter
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        try:
            layers.unbind_scene()
        except Exception:
            pass
        try:
            measure.destroy()
        except Exception:
            pass
        try:
            scene.shutdown()
        except Exception:
            pass
        try:
            tmp.cleanup()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_scene_property_binder(parent=None) -> QWidget:
    import tempfile
    from pathlib import Path

    try:
        from fluentkit import PropertyGrid, ReadOptions, ScenePropertyBinder, VispySceneView, read_asset
        from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
    except Exception as exc:
        return build_dependency_fallback(
            "缺少三维可视化依赖",
            f"无法加载 ScenePropertyBinder：{exc}",
            '请安装完整依赖：pip install -e ".[full]"',
            parent,
        )

    outer = preview_root(parent, object_name="GallerySceneBinderPreview")
    lay = QHBoxLayout(outer)
    lay.setContentsMargins(12, 12, 12, 12)
    lay.setSpacing(10)

    tmp = tempfile.TemporaryDirectory(prefix="liber_prop_binder_")
    scene = VispySceneView(outer)
    grid = PropertyGrid(parent=outer, showSearch=True, searchPlaceholder="搜索图层属性…")
    grid.setMinimumWidth(300)
    binder = ScenePropertyBinder(scene=None, property_grid=grid, parent=outer)

    first_lid = ""
    try:
        samples = generate_synthetic_samples(Path(tmp.name))
        if "pcd" in samples:
            first_lid = scene.add_asset(read_asset(samples["pcd"], ReadOptions(sample_step=2)))
    except Exception:
        first_lid = ""

    binder.bindScene(scene)
    if first_lid:
        try:
            scene.select_layer(first_lid)
        except Exception:
            pass
    binder.refresh()

    status = CaptionLabel("模型选中图层后会与左侧属性表双向同步。", outer)
    status.setObjectName("GalleryCardCaption")
    binder.boundLayerChanged.connect(
        lambda lid: status.setText(f"当前绑定图层：{lid}" if lid else "当前未选中图层")
    )
    lay.addWidget(scene, 1)
    lay.addWidget(grid, 1)

    outer.sceneView = scene
    outer.propertyGrid = grid
    outer.binder = binder
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        try:
            binder.destroy()
        except Exception:
            pass
        try:
            scene.shutdown()
        except Exception:
            pass
        try:
            tmp.cleanup()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


# ---------------- 图表 ----------------
def _build_demo_echarts_option(is_dark: bool = False) -> dict:
    """Build a valid ECharts demo option adapting text/grid colors to theme."""
    fg = "#e6e6e6" if is_dark else "#262626"
    sub = "#a6a6a6" if is_dark else "#666666"
    line_c = "rgba(255,255,255,0.14)" if is_dark else "rgba(0,0,0,0.10)"
    accent = "#2bd6e0" if is_dark else "#009faa"
    return {
        "title": {
            "text": t("Liber 组件月度示例趋势", "Liber Component Monthly Demo Trend"),
            "left": "center",
            "textStyle": {"color": fg, "fontSize": 14},
        },
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 48, "right": 24, "top": 48, "bottom": 36},
        "xAxis": {
            "type": "category",
            "data": ["M3", "M4", "M5", "M6", "M7", "M8", "M9"],
            "axisLabel": {"color": sub},
            "axisLine": {"lineStyle": {"color": line_c}},
        },
        "yAxis": {
            "type": "value",
            "axisLabel": {"color": sub},
            "splitLine": {"lineStyle": {"color": line_c}},
        },
        "series": [
            {
                "name": t("回归用例", "Regression Cases"),
                "type": "bar",
                "data": [52, 70, 90, 103, 118, 122, 134],
                "itemStyle": {"color": accent, "borderRadius": [4, 4, 0, 0]},
            }
        ],
    }


def _preview_echarts_chart(parent=None) -> QWidget:
    from fluentkit import isDarkThemeMode

    try:
        from fluentkit.components.charts import ChartManager, EChartsWidget
        from fluentkit.components.charts import echarts_widget as _ec_mod
        webengine_ok = bool(getattr(_ec_mod, "WEBENGINE_AVAILABLE", False))
    except Exception as exc:
        return build_dependency_fallback(
            "图表依赖不可用",
            f"无法导入图表模块：{exc}",
            "请安装可选依赖：pip install PySide6-Fluent-Kit[charts]",
            parent,
        )

    outer, lay = _wrap_card(
        "EChartsWidget / ChartManager",
        "统一管理 ECharts 实例生命周期（已修复 P2-01 注销信号泄漏）。",
        parent,
    )
    mgr = ChartManager()
    status_badge = StatusBadge(
        "WebEngine 可用" if webengine_ok else "缺少 WebEngine（已降级）",
        level=StatusLevel.SUCCESS if webengine_ok else StatusLevel.WARNING,
        parent=outer,
        showDot=True,
    )
    lay.addWidget(status_badge)

    outer._cleaned = False
    outer._chart_manager = mgr

    if not webengine_ok:
        lay.addWidget(
            build_dependency_fallback(
                "未检测到 QtWebEngine（PySide6-Addons）",
                "EChartsWidget 需要 QtWebEngine 渲染环境，当前环境已优雅降级。",
                "安装提示：pip install PySide6-Addons numpy",
                outer,
            )
        )
        return outer

    # In offscreen mode avoid spawning Chromium process automatically; offer manual mount button
    is_offscreen = os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen"
    info = CaptionLabel(
        "当前运行于离屏环境，已跳过 Chromium 子进程挂载以保证稳定与秒开；桌面环境下点击下方按钮可挂载真实 EChartsWidget。"
        if is_offscreen
        else "WebEngine 环境就绪，点击按钮可挂载真实 ECharts 交互图表。",
        outer,
    )
    info.setWordWrap(True)
    lay.addWidget(info)

    holder = QVBoxLayout()
    lay.addLayout(holder)

    mounted = {"chart": None}

    def _apply_theme_to_chart(*_args):
        if outer._cleaned or mounted["chart"] is None:
            return
        try:
            opt = _build_demo_echarts_option(isDarkThemeMode())
            mgr.update_chart("gallery_demo", opt)
        except Exception:
            pass

    btn = PushButton("挂载真实 EChartsWidget", outer)

    def _mount_real():
        if outer._cleaned or mounted["chart"] is not None:
            return
        chart = None
        try:
            chart = EChartsWidget(outer)
            chart.setMinimumHeight(300)
            config = _build_demo_echarts_option(isDarkThemeMode())
            mgr.register_chart("gallery_demo", chart, config)
            chart.setOption(config)
            holder.addWidget(chart)
            mounted["chart"] = chart
            btn.setEnabled(False)
            btn.setText("已挂载 EChartsWidget")
            info.setText("已挂载 EChartsWidget、注册到 ChartManager 并应用示例配置。")
        except Exception as exc:
            if chart is not None:
                try:
                    mgr.unregister_chart("gallery_demo")
                except Exception:
                    pass
                try:
                    chart.close()
                    chart.deleteLater()
                except Exception:
                    pass
            info.setText(f"挂载 EChartsWidget 失败：{exc}")

    btn.clicked.connect(_mount_real)
    lay.addWidget(btn)
    designTokens.subscribe(outer, _apply_theme_to_chart)

    outer._mount_real = _mount_real
    outer._mount_button = btn
    outer._info_label = info
    outer._mounted_state = mounted

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        chart = mounted["chart"]
        mounted["chart"] = None
        try:
            mgr.unregister_chart("gallery_demo")
            mgr.clear_all()
        except Exception:
            pass
        if chart is not None:
            try:
                holder.removeWidget(chart)
            except Exception:
                pass
            try:
                chart.close()
                chart.deleteLater()
            except Exception:
                pass

    outer.cleanup = _cleanup
    return outer


class _ChartManagerDemoCanvas(SimpleCardWidget):
    """Lightweight FluentKit card standing in for a chart widget in ChartManager demos."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(160)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(6)
        lay.addWidget(StrongBodyLabel("ChartManager 托管图表占位", self))
        self._value_label = CaptionLabel("尚未应用配置", self)
        self._value_label.setObjectName("GalleryCardCaption")
        lay.addWidget(self._value_label)

    def setOption(self, option: dict) -> None:
        series = option.get("series", []) if isinstance(option, dict) else []
        points = series[0].get("data", []) if series and isinstance(series[0], dict) else []
        self._value_label.setText(f"已应用配置：{len(points)} 个数据点 · 系列 {len(series)} 个")


def _preview_chart_manager(parent=None) -> QWidget:
    from fluentkit.components.charts import ChartManager

    outer, lay = _wrap_card(
        "ChartManager 图表管理器",
        "统一注册、更新、重新加载与注销图表实例，自动清理信号连接与生命周期。",
        parent,
    )
    mgr = ChartManager(outer)
    canvas = _ChartManagerDemoCanvas(outer)
    lay.addWidget(canvas)
    log = CaptionLabel("尚未注册图表。", outer)
    log.setObjectName("GalleryCardCaption")

    def _register():
        config = {
            "title": {"text": "演示配置"},
            "series": [{"name": "示例", "type": "bar", "data": [12, 24, 36, 48]}],
        }
        mgr.register_chart("demo", canvas, config)
        canvas.setOption(config)
        log.setText(f"已注册图表：{', '.join(mgr.get_registered_charts())}")

    def _update():
        config = {
            "title": {"text": "更新后的配置"},
            "series": [{"name": "示例", "type": "bar", "data": [20, 30, 40, 50, 60]}],
        }
        mgr.update_chart("demo", config)
        canvas.setOption(config)
        log.setText("已更新图表配置并触发 dataUpdated。")

    def _reload():
        mgr.reload_chart("demo")
        log.setText("已触发 reload_chart 重新加载配置。")

    def _clear():
        mgr.clear_all()
        log.setText("已清空全部图表注册。")

    row = QHBoxLayout()
    for text, handler in (
        ("注册图表", _register),
        ("更新配置", _update),
        ("重新加载", _reload),
        ("清空注册", _clear),
    ):
        btn = PushButton(text, outer)
        btn.clicked.connect(lambda _c=False, fn=handler: fn())
        row.addWidget(btn)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(log)
    lay.addStretch(1)
    outer.chartManager = mgr
    outer.demoCanvas = canvas
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        try:
            mgr.clear_all()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


# ---------------- AI ----------------
def _preview_assistant_panel(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=0)
    panel = AssistantPanel(
        outer,
        title="AI 助手（模拟流式）",
        suggestions=[
            SuggestionItem("总结规划 3.1", "回顾表格与导航改进要点", "请总结规划 3.1 改进要点"),
            SuggestionItem("检查属性联动", "说明 ScenePropertyPanel 同步机制", "请说明 ScenePropertyPanel"),
        ],
    )
    msg_id = panel.beginStream(prompt="请简要说明 M9 补齐内容")
    panel.appendStream(
        "已补齐：\n1. 统一桌面 Gallery 与文档站元数据同步\n2. 3.1 文件管理组合页（分页 + 筛选 + 状态切换）\n3. `ScenePropertyPanel` 三维图层属性双向联动",
        msg_id=msg_id,
    )
    panel.endStream(msg_id=msg_id)
    panel.addToolCall(
        "read_asset",
        status=ToolCallStatus.SUCCEEDED,
        arguments={"path": "warehouse_map.pcd"},
        result={"points": 100, "format": "pcd"},
        durationMs=12,
    )
    lay.addWidget(panel, 1)
    return outer


def _preview_ai_cards_diff(parent=None) -> QWidget:
    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=0)
    scroll = ScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.enableTransparentBackground()
    body = QWidget(scroll)
    body.setObjectName("aiCardsBody")
    body.setStyleSheet("#aiCardsBody { background: transparent; }")
    bl = QVBoxLayout(body)
    bl.setSpacing(10)

    bl.addWidget(ToolCallCard("sync_liber_docs.py", body, status=ToolCallStatus.SUCCEEDED, durationMs=48, result={"entries": 23}))
    bl.addWidget(
        DiffView(
            "--- a/top_nav.py\n+++ b/top_nav.py\n@@ -1,2 +1,2 @@\n-nav.setItemStyle('card')\n+nav.setItemStyle('light')\n",
            body,
            mode=DiffViewMode.UNIFIED,
            maxHeight=130,
        )
    )
    bl.addWidget(
        ApprovalCard(
            "更新文档站导航",
            "向 docs/site/index.html 与 app.js 写入 M9 分组入口。",
            body,
            riskLevel="low",
        )
    )
    bl.addWidget(
        CitationView(
            [
                CitationItem(1, "项目分析与开发规划", "docs/项目分析与开发规划.md", "3.1 / 4.2 规划说明"),
                CitationItem(2, "Vispy 多格式三维场景组件方案", "docs/Vispy多格式三维场景组件方案.md", "2.3 界面与属性面板"),
            ],
            body,
        )
    )
    bl.addStretch(1)
    scroll.setWidget(body)
    lay.addWidget(scroll, 1)
    return outer


PREVIEW_FACTORIES: Dict[str, Callable[[Optional[QWidget]], QWidget]] = {
    "number_box": _preview_number_box,
    "unit_spin_box": _preview_unit_spin_box,
    "path_picker": _preview_path_picker,
    "chat_input": _preview_chat_input,
    "file_manager_page": _preview_file_manager_page,
    "sortable_table": _preview_sortable_table,
    "fluent_data_grid": _preview_fluent_data_grid,
    "property_grid": _preview_property_grid,
    "fluent_form": _preview_fluent_form,
    "top_navigation_bar": _preview_top_navigation_bar,
    "command_bar": _preview_command_bar,
    "command_palette": _preview_command_palette,
    "command_manager": _preview_command_manager,
    "adaptive_layout": _preview_adaptive_layout,
    "list_details_view": _preview_list_details_view,
    "fluent_dock_widget": _preview_fluent_dock_widget,
    "state_feedback": _preview_state_feedback,
    "status_indicators": _preview_status_indicators,
    "scene_viewer_page": _preview_scene_viewer_page,
    "scene_property_panel": _preview_scene_property_panel,
    "scene_property_binder": _preview_scene_property_binder,
    "scene_overlays_measure": _preview_scene_overlays_measure,
    "echarts_chart": _preview_echarts_chart,
    "chart_manager": _preview_chart_manager,
    "assistant_panel": _preview_assistant_panel,
    "ai_cards_diff": _preview_ai_cards_diff,
}

from .extra_previews import EXTRA_PREVIEW_FACTORIES as _EXTRA_PREVIEW_FACTORIES

PREVIEW_FACTORIES.update(_EXTRA_PREVIEW_FACTORIES)


def _resolve_navigation_preview(key: str, parent: Optional[QWidget] = None) -> Optional[QWidget]:
    """Resolve a Gallery navigation ``itemId`` (split child or entry) to its preview widget."""
    try:
        from .gallery_navigation import BY_ID
    except Exception:
        return None
    item = BY_ID.get(key)
    if item is None:
        return None
    if item.get("targetKey"):
        origin = str(item.get("origin", "custom"))
        if origin == "official":
            from .official_targets import create_target
        else:
            from .custom_targets import create_target
        return create_target(item, parent)
    factory_key = str(item.get("previewFactory") or "")
    if factory_key and factory_key != key and factory_key in PREVIEW_FACTORIES:
        return PREVIEW_FACTORIES[factory_key](parent)
    return None


def create_preview_widget(factory_key: str, parent: Optional[QWidget] = None) -> QWidget:
    """Create a preview widget safely, returning a fallback EmptyState on missing optional deps."""
    from .official_loader import create_official_preview, is_official_factory

    if is_official_factory(factory_key):
        try:
            return create_official_preview(factory_key, parent)
        except ImportError as exc:
            return build_dependency_fallback(
                "缺少可选依赖",
                f"官方演示 {factory_key} 需要额外依赖：{exc}",
                "请确认已安装完整 Qt 资源与依赖。",
                parent,
            )
        except Exception as exc:
            return build_dependency_fallback(
                "预览加载失败",
                f"{type(exc).__name__}: {exc}",
                "",
                parent,
            )

    factory = PREVIEW_FACTORIES.get(factory_key)
    if factory is None:
        resolved = _resolve_navigation_preview(factory_key, parent)
        if resolved is not None:
            return resolved
        return build_dependency_fallback("未注册预览", f"找不到预览工厂：{factory_key}", "", parent)
    try:
        return factory(parent)
    except ImportError as exc:
        return build_dependency_fallback(
            "缺少可选依赖",
            f"预览 {factory_key} 需要额外依赖：{exc}",
            "请参考安装文档安装对应扩展依赖组。",
            parent,
        )
    except Exception as exc:
        return build_dependency_fallback(
            "预览加载失败",
            f"{type(exc).__name__}: {exc}",
            "",
            parent,
        )
