# coding:utf-8
"""Dedicated FluentKit-only preview factories for per-widget documentation shots.

Covers visual controls whose manifest ids do not map to a curated Gallery entry.
Each factory returns a real Qt-rendered FluentKit preview widget; no metadata or
API text panels are used here. Pure data models, enums, managers and functions
stay on the representative panel path in ``scripts/render_widget_screenshots.py``.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QListView,
    QTableView,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .preview_i18n import t


def _L(zh: str, en: str) -> str:
    return t(zh, en)


def _page(title_zh: str, title_en: str, desc_zh: str, desc_en: str, parent=None):
    from .previews import _wrap_card

    return _wrap_card(_L(title_zh, title_en), _L(desc_zh, desc_en), parent)


def _sample_pixmap(width: int = 320, height: int = 150, hue: str = "#009faa") -> QPixmap:
    pm = QPixmap(width, height)
    painter = QPainter(pm)
    grad = QLinearGradient(0, 0, width, height)
    grad.setColorAt(0.0, QColor(hue))
    grad.setColorAt(0.55, QColor("#4055b5"))
    grad.setColorAt(1.0, QColor("#162545"))
    painter.fillRect(pm.rect(), grad)
    painter.setBrush(QColor(255, 207, 130, 220))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(int(width * 0.62), int(height * 0.16), int(height * 0.46), int(height * 0.46))
    painter.end()
    return pm


def _menu_grab(menu):
    """Render a real QMenu/FluentKit menu into a FluentKit card."""
    from PySide6.QtWidgets import QApplication
    from fluentkit import CardWidget, PixmapLabel

    card = CardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    try:
        menu.ensurePolished()
        menu.adjustSize()
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        pm = menu.grab()
    except Exception:
        pm = QPixmap()
    if not pm.isNull():
        label = PixmapLabel(card)
        label.setPixmap(pm)
        label.setAlignment(Qt.AlignCenter)
        lay.addWidget(label, 0, Qt.AlignCenter)
    return card


# ---------------------------------------------------------------------------
# Card / layout / labels
# ---------------------------------------------------------------------------

def _preview_card_widget(parent=None):
    from fluentkit import BodyLabel, CardWidget, CaptionLabel, PushButton, StrongBodyLabel

    outer, lay = _page("CardWidget 卡片容器", "CardWidget Card Container", "官方卡片容器，可承载标题、说明与操作控件。", "Official card surface for titles, descriptions and actions.", parent)
    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(20, 18, 20, 18)
    cl.setSpacing(8)
    cl.addWidget(StrongBodyLabel(_L("卡片标题", "Card title"), card))
    body = BodyLabel(_L("卡片正文说明，支持主题适配与圆角背景。", "Card body copy with theme-aware rounded surface."), card)
    body.setWordWrap(True)
    cl.addWidget(body)
    cl.addWidget(CaptionLabel(_L("支持自定义内边距与组合控件。", "Supports custom padding and composed controls."), card))
    cl.addWidget(PushButton(_L("卡片操作", "Card action"), card), 0, Qt.AlignLeft)
    lay.addWidget(card)
    return outer


def _preview_card_separator(parent=None):
    from fluentkit import BodyLabel, CardWidget, StrongBodyLabel
    from fluentkit.components.widgets.card_widget import CardSeparator

    outer, lay = _page("CardSeparator 卡片分隔线", "CardSeparator Card Divider", "卡片内部分隔线，用于划分标题与内容区域。", "In-card divider separating header and content.", parent)
    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(20, 16, 20, 16)
    cl.setSpacing(8)
    cl.addWidget(StrongBodyLabel(_L("上半区内容", "Upper section"), card))
    cl.addWidget(CardSeparator(card))
    cl.addWidget(BodyLabel(_L("下半区说明文字。", "Lower section description."), card))
    cl.addWidget(CardSeparator(card))
    cl.addWidget(BodyLabel(_L("第二个分隔区。", "Second separated region."), card))
    lay.addWidget(card)
    return outer


def _preview_expand_layout(parent=None):
    from fluentkit import BodyLabel, CardWidget, ExpandLayout, StrongBodyLabel

    outer, lay = _page("ExpandLayout 展开布局", "ExpandLayout", "子项高度变化时自动扩展父容器高度。", "Automatically expands the parent height when a child resizes.", parent)
    host = CardWidget(outer)
    host.setMinimumHeight(210)
    el = ExpandLayout(host)
    el.setContentsMargins(16, 12, 16, 12)
    el.setSpacing(10)
    for idx in range(1, 4):
        item = CardWidget(host)
        item.setFixedHeight(54)
        il = QHBoxLayout(item)
        il.setContentsMargins(14, 8, 14, 8)
        il.addWidget(StrongBodyLabel(_L(f"可展开区块 {idx}", f"Expandable block {idx}"), item))
        il.addStretch(1)
        il.addWidget(BodyLabel(_L("高度自适应", "Auto height"), item))
        el.addWidget(item)
    lay.addWidget(host)
    return outer


def _preview_vbox_layout(parent=None):
    from fluentkit import BodyLabel, CardWidget, StrongBodyLabel, VBoxLayout

    outer, lay = _page("VBoxLayout 垂直布局", "VBoxLayout", "FluentKit 垂直布局容器，按顺序排列子控件并自动伸缩。", "FluentKit vertical layout arranging children with stretch.", parent)
    host = CardWidget(outer)
    host.setMinimumHeight(210)
    vb = VBoxLayout(host)
    vb.setContentsMargins(16, 14, 16, 14)
    vb.setSpacing(10)
    for idx, text in enumerate((_L("顶部区块", "Top block"), _L("中部区块", "Middle block"), _L("底部区块", "Bottom block"))):
        row = CardWidget(host)
        rl = QHBoxLayout(row)
        rl.setContentsMargins(14, 8, 14, 8)
        rl.addWidget(StrongBodyLabel(text, row))
        rl.addStretch(1)
        rl.addWidget(BodyLabel(f"{_L('权重', 'stretch')} {idx + 1}", row))
        vb.addWidget(row, idx + 1)
    lay.addWidget(host)
    return outer


def _preview_pixmap_label(parent=None):
    from fluentkit import CaptionLabel, PixmapLabel

    outer, lay = _page("PixmapLabel 高分 Pixmap 标签", "PixmapLabel", "面向高分屏的图片标签，按设备像素比渲染位图。", "High-DPI pixmap label rendering at device pixel ratio.", parent)
    lbl = PixmapLabel(outer)
    lbl.setPixmap(_sample_pixmap(420, 180))
    lbl.setFixedSize(420, 180)
    lay.addWidget(lbl, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("420×180 示例位图", "420×180 sample pixmap"), outer))
    return outer


def _preview_breadcrumb_widget(parent=None):
    from fluentkit import BreadcrumbItem, CaptionLabel

    outer, lay = _page("BreadcrumbWidget 面包屑节点", "BreadcrumbWidget", "面包屑条的组成节点，支持悬停、选中与分隔箭头绘制。", "Breadcrumb node with hover, selection and chevron separators.", parent)
    row = QHBoxLayout()
    row.setSpacing(4)
    items = []
    for idx, text in enumerate((_L("工作区", "Workspace"), _L("文档", "Documents"), _L("控件", "Widgets"))):
        item = BreadcrumbItem(f"r{idx}", text, idx, outer)
        item.setFont(outer.font())
        item.setSelected(idx == 2)
        items.append(item)
        row.addWidget(item)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("当前选中最后一级路径。", "Last path segment selected."), outer))
    outer.breadcrumbItems = items
    return outer


def _preview_breadcrumb_item(parent=None):
    from fluentkit import BreadcrumbItem

    outer, lay = _page("BreadcrumbItem 面包屑项", "BreadcrumbItem", "单个面包屑项：根节点无分隔符，子节点自动绘制右向箭头。", "Single breadcrumb item with automatic chevron for child nodes.", parent)
    row = QHBoxLayout()
    row.setSpacing(6)
    root = BreadcrumbItem("home", _L("首页", "Home"), 0, outer)
    child = BreadcrumbItem("widgets", _L("控件库", "Widgets"), 1, outer)
    root.setFont(outer.font())
    child.setFont(outer.font())
    child.setSelected(True)
    row.addWidget(root)
    row.addWidget(child)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _preview_date_picker_base(parent=None):
    from fluentkit import CaptionLabel, DatePicker

    outer, lay = _page("DatePickerBase 日期选择基类", "DatePickerBase", "日期选择器基类，子类共享日历弹层与格式化逻辑。", "Base date picker sharing calendar flyout and date formatting with subclasses.", parent)
    lay.addWidget(DatePicker(outer), 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("子类 DatePicker 实时预览", "Live DatePicker subclass preview"), outer))
    return outer


def _preview_time_picker_base(parent=None):
    from fluentkit import CaptionLabel, TimePicker

    outer, lay = _page("TimePickerBase 时间选择基类", "TimePickerBase", "时间选择器基类，支持时/分/秒列与滚轮弹层。", "Base time picker with hour/minute/second columns and spinner flyout.", parent)
    lay.addWidget(TimePicker(outer), 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("子类 TimePicker 实时预览", "Live TimePicker subclass preview"), outer))
    return outer


# ---------------------------------------------------------------------------
# Scroll / view helpers
# ---------------------------------------------------------------------------

def _scroll_demo_page(title_zh, title_en, desc_zh, desc_en, parent=None):
    from fluentkit import BodyLabel, CardWidget, ScrollArea

    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    area = ScrollArea(outer)
    area.setWidgetResizable(True)
    area.enableTransparentBackground()
    area.setMinimumHeight(260)
    body = QWidget(area)
    body.setObjectName("scrollDemoBody")
    body.setStyleSheet("#scrollDemoBody { background: transparent; }")
    bl = QVBoxLayout(body)
    bl.setContentsMargins(8, 8, 8, 8)
    bl.setSpacing(8)
    for i in range(1, 13):
        card = CardWidget(body)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 8, 14, 8)
        cl.addWidget(BodyLabel(_L(f"可滚动条目 {i}", f"Scrollable item {i}"), card))
        bl.addWidget(card)
    bl.addStretch(1)
    area.setWidget(body)
    lay.addWidget(area, 1)
    return outer, lay, area


def _preview_scroll_bar(parent=None):
    from fluentkit import CaptionLabel, ScrollBar

    outer, lay, area = _scroll_demo_page("ScrollBar 流畅滚动条", "ScrollBar", "替换原生滚动条的 FluentKit 主题化滚动条。", "Theme-aware Fluent scroll bar replacing the native scroll bar.", parent)
    bar = ScrollBar(Qt.Vertical, area)
    bar.setValue(30)
    lay.addWidget(CaptionLabel(_L("右侧为真实 ScrollBar 控件", "Real ScrollBar on the right"), outer))
    return outer


def _preview_smooth_scroll_bar(parent=None):
    from fluentkit import CaptionLabel, SmoothScrollBar

    outer, lay, area = _scroll_demo_page("SmoothScrollBar 平滑滚动条", "SmoothScrollBar", "带平滑动画与悬停展开的滚动条。", "Scroll bar with smooth animation and hover expansion.", parent)
    bar = SmoothScrollBar(Qt.Vertical, area)
    bar.setValue(40)
    lay.addWidget(CaptionLabel(_L("支持平滑滚动动画", "Smooth scroll animation enabled"), outer))
    return outer


def _preview_smooth_scroll(parent=None):
    from fluentkit import BodyLabel, CardWidget, SmoothMode, SmoothScroll, SmoothScrollArea

    outer, lay = _page("SmoothScroll 平滑滚动", "SmoothScroll", "为滚动区域注入平滑滚轮引擎，支持多种缓动模式。", "Injects a smooth wheel-scroll engine into a scroll area.", parent)
    area = SmoothScrollArea(outer)
    area.setWidgetResizable(True)
    area.setMinimumHeight(260)
    body = QWidget(area)
    body.setObjectName("smoothScrollBody")
    body.setStyleSheet("#smoothScrollBody { background: transparent; }")
    bl = QVBoxLayout(body)
    bl.setContentsMargins(8, 8, 8, 8)
    bl.setSpacing(8)
    for i in range(1, 13):
        card = CardWidget(body)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 8, 14, 8)
        cl.addWidget(BodyLabel(_L(f"平滑滚动条目 {i}", f"Smooth scroll item {i}"), card))
        bl.addWidget(card)
    bl.addStretch(1)
    area.setWidget(body)
    smooth = SmoothScroll(area, Qt.Vertical)
    smooth.setSmoothMode(SmoothMode.COSINE)
    area.smoothScroll = smooth
    lay.addWidget(area, 1)
    return outer


def _preview_smooth_scroll_delegate(parent=None):
    from fluentkit import BodyLabel, CardWidget, SmoothScrollDelegate, SmoothScrollArea

    outer, lay = _page("SmoothScrollDelegate 平滑滚动委托", "SmoothScrollDelegate", "为 ScrollArea 安装平滑滚动委托并托管水平/垂直滚动条。", "Installs a smooth-scroll delegate and manages both scroll bars.", parent)
    area = SmoothScrollArea(outer)
    area.setWidgetResizable(True)
    area.setMinimumHeight(260)
    body = QWidget(area)
    body.setObjectName("smoothDelegateBody")
    body.setStyleSheet("#smoothDelegateBody { background: transparent; }")
    bl = QVBoxLayout(body)
    bl.setContentsMargins(8, 8, 8, 8)
    bl.setSpacing(8)
    for i in range(1, 13):
        card = CardWidget(body)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 8, 14, 8)
        cl.addWidget(BodyLabel(_L(f"委托托管条目 {i}", f"Delegate-managed item {i}"), card))
        bl.addWidget(card)
    bl.addStretch(1)
    area.setWidget(body)
    delegate = SmoothScrollDelegate(area, useAni=True)
    area.scrollDelegate = delegate
    lay.addWidget(area, 1)
    return outer


def _preview_scroll_handle_mode(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, ScrollBarHandleDisplayMode, SmoothScrollArea

    outer, lay = _page("ScrollBarHandleDisplayMode 滚动条手柄模式", "ScrollBarHandleDisplayMode", "ALWAYS 始终显示手柄，ON_HOVER 悬停时展开显示。", "ALWAYS keeps the handle visible; ON_HOVER reveals it on hover.", parent)
    area = SmoothScrollArea(outer)
    area.setWidgetResizable(True)
    area.setMinimumHeight(260)
    try:
        area.delegate.vScrollBar.setHandleDisplayMode(ScrollBarHandleDisplayMode.ALWAYS)
        area.delegate.hScrollBar.setHandleDisplayMode(ScrollBarHandleDisplayMode.ALWAYS)
    except Exception:
        pass
    body = QWidget(area)
    body.setObjectName("handleModeBody")
    body.setStyleSheet("#handleModeBody { background: transparent; }")
    bl = QVBoxLayout(body)
    bl.setContentsMargins(8, 8, 8, 8)
    bl.setSpacing(8)
    for i in range(1, 13):
        card = CardWidget(body)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 8, 14, 8)
        cl.addWidget(BodyLabel(_L(f"滚动手柄条目 {i}", f"Handle mode item {i}"), card))
        bl.addWidget(card)
    bl.addStretch(1)
    area.setWidget(body)
    lay.addWidget(area, 1)
    lay.addWidget(CaptionLabel(_L("当前模式：ALWAYS", "Mode: ALWAYS"), outer))
    return outer


def _preview_pips_scroll_mode(parent=None):
    from fluentkit import HorizontalPipsPager, PipsScrollButtonDisplayMode, VerticalPipsPager

    outer, lay = _page("PipsScrollButtonDisplayMode 翻页按钮模式", "PipsScrollButtonDisplayMode", "控制 PipsPager 前后翻页按钮始终显示或按需隐藏。", "Controls whether pips pager scroll buttons are always visible.", parent)
    hp = HorizontalPipsPager(outer)
    hp.setPageNumber(12)
    hp.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
    hp.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
    try:
        hp.setCurrentIndex(3)
    except Exception:
        pass
    lay.addWidget(hp, 0, Qt.AlignLeft)
    vp = VerticalPipsPager(outer)
    vp.setPageNumber(8)
    vp.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ON_HOVER)
    vp.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
    try:
        vp.setCurrentIndex(1)
    except Exception:
        pass
    lay.addWidget(vp, 0, Qt.AlignLeft)
    return outer


def _preview_hollow_handle_style(parent=None):
    from fluentkit import HollowHandleStyle, Slider

    outer, lay = _page("HollowHandleStyle 空心手柄样式", "HollowHandleStyle", "继承 QProxyStyle，自定义滑块轨道与空心手柄绘制。", "QProxyStyle customizing slider groove and hollow handle painting.", parent)
    slider = Slider(Qt.Horizontal, outer)
    slider.setRange(0, 100)
    slider.setValue(55)
    try:
        slider.setStyle(HollowHandleStyle({"groove.height": 4, "handle.color": QColor("#009faa"), "handle.radius": 10}))
    except Exception:
        pass
    slider.setMinimumWidth(360)
    lay.addWidget(slider)
    return outer


# ---------------------------------------------------------------------------
# Menus / command palette / delegates
# ---------------------------------------------------------------------------

def _preview_combo_box_menu(parent=None):
    from fluentkit import Action, ComboBox, FluentIcon
    from fluentkit.components.widgets.combo_box import ComboBoxMenu

    outer, lay = _page("ComboBoxMenu 下拉菜单", "ComboBoxMenu", "下拉框展开的真实菜单视图，支持指示器与项高控制。", "Real drop-down menu view with indicator and item-height control.", parent)
    combo = ComboBox(outer)
    combo.addItems([_L("标准模式", "Standard"), _L("紧凑模式", "Compact"), _L("宽松模式", "Comfortable")])
    combo.setCurrentIndex(1)
    lay.addWidget(combo, 0, Qt.AlignLeft)
    menu = ComboBoxMenu(outer)
    menu.addAction(Action(FluentIcon.ACCEPT, _L("标准模式", "Standard")))
    menu.addAction(Action(FluentIcon.ACCEPT, _L("紧凑模式", "Compact")))
    menu.addAction(Action(FluentIcon.ACCEPT, _L("宽松模式", "Comfortable")))
    lay.addWidget(_menu_grab(menu), 0, Qt.AlignLeft)
    return outer


def _preview_completer_menu(parent=None):
    from fluentkit import LineEdit
    from fluentkit.components.widgets.line_edit import CompleterMenu

    outer, lay = _page("CompleterMenu 自动补全菜单", "CompleterMenu", "输入框自动补全候选列表菜单。", "Autocomplete candidate menu for a line edit.", parent)
    edit = LineEdit(outer)
    edit.setPlaceholderText(_L("输入关键词…", "Type a keyword…"))
    edit.setText("Py")
    lay.addWidget(edit, 0, Qt.AlignLeft)
    menu = CompleterMenu(edit)
    menu.setItems(["PySide6", "Python", "PySide6-Fluent-Kit", "PySide6-Fluent-Widgets"])
    lay.addWidget(_menu_grab(menu), 0, Qt.AlignLeft)
    return outer


def _preview_text_edit_menu(parent=None):
    from fluentkit import TextEdit
    from fluentkit.components.widgets.menu import TextEditMenu

    outer, lay = _page("TextEditMenu 文本编辑菜单", "TextEditMenu", "富文本编辑框的剪切、复制、粘贴上下文菜单。", "Context menu for rich text editing actions.", parent)
    edit = TextEdit(outer)
    edit.setPlainText(_L("示例文本：选中后右键可打开 TextEditMenu。", "Sample text: right-click to open TextEditMenu."))
    lay.addWidget(edit)
    menu = TextEditMenu(edit)
    lay.addWidget(_menu_grab(menu), 0, Qt.AlignLeft)
    return outer


def _preview_menu_bar(parent=None):
    from fluentkit import Action, FluentIcon, MenuBar

    outer, lay = _page("MenuBar 菜单栏", "MenuBar", "水平菜单栏组件，支持普通与带图标菜单。", "Horizontal menu bar with regular and icon menus.", parent)
    bar = MenuBar(outer)
    file_menu = bar.addMenu(_L("文件", "File"))
    file_menu.addAction(Action(FluentIcon.ADD, _L("新建", "New")))
    file_menu.addAction(Action(FluentIcon.SAVE, _L("保存", "Save")))
    edit_menu = bar.addMenu(_L("编辑", "Edit"), FluentIcon.EDIT)
    edit_menu.addAction(Action(FluentIcon.COPY, _L("复制", "Copy")))
    edit_menu.addAction(Action(FluentIcon.PASTE, _L("粘贴", "Paste")))
    view_menu = bar.addMenu(_L("视图", "View"))
    view_menu.addAction(Action(FluentIcon.VIEW, _L("概览", "Overview")))
    lay.addWidget(bar, 0, Qt.AlignLeft)
    return outer


def _preview_command_palette(parent=None):
    from fluentkit import Action, CommandManager, CommandPalette, FluentIcon

    outer, lay = _page("CommandPalette 命令面板", "CommandPalette", "与 CommandManager 同步的可搜索命令面板。", "Searchable command palette synced with CommandManager.", parent)
    mgr = CommandManager(outer)
    for key, icon, label, shortcut in (
        ("new", FluentIcon.ADD, _L("新建工程", "New Project"), "Ctrl+N"),
        ("open", FluentIcon.FOLDER, _L("打开文件", "Open File"), "Ctrl+O"),
        ("theme", FluentIcon.BRIGHTNESS, _L("切换主题", "Toggle Theme"), "Ctrl+T"),
    ):
        try:
            mgr.registerAction(key, Action(icon, label, shortcut=shortcut))
        except Exception:
            pass
    palette = CommandPalette(mgr, outer)
    palette.setMinimumHeight(260)
    palette.setMinimumWidth(420)
    lay.addWidget(palette, 0, Qt.AlignLeft)
    return outer


def _preview_menu_delegate(parent=None):
    from fluentkit import Action, FluentIcon, RoundMenu

    outer, lay = _page("MenuDelegate 菜单委托", "MenuDelegate", "菜单项绘制委托，统一图标、文本、快捷键与选中态。", "Menu item delegate unifying icon, text, shortcuts and selection state.", parent)
    menu = RoundMenu(_L("编辑", "Edit"), outer)
    menu.addAction(Action(FluentIcon.COPY, _L("复制", "Copy"), shortcut="Ctrl+C"))
    menu.addAction(Action(FluentIcon.PASTE, _L("粘贴", "Paste"), shortcut="Ctrl+V"))
    try:
        try:
            from fluentkit import MenuDelegate as _MenuDelegate
        except Exception:
            from fluentkit.components.widgets._menu.delegates import MenuItemDelegate as _MenuDelegate
        menu.view.setItemDelegate(_MenuDelegate(menu))
    except Exception:
        pass
    lay.addWidget(_menu_grab(menu), 0, Qt.AlignLeft)
    return outer


def _delegate_view_preview(cls_name: str, base_cls, kind: str, parent=None):
    from PySide6.QtGui import QStandardItem, QStandardItemModel
    from fluentkit import CaptionLabel

    outer, lay = _page(f"{cls_name} 视图委托", cls_name, "挂载真实委托的列表/表格/树视图渲染示例。", "Sample view rendering with the real item delegate attached.", parent)
    view = base_cls(outer)
    view.setMinimumHeight(260)
    model = QStandardItemModel(view)
    if kind == "list":
        for text in (_L("设计稿", "Design draft"), _L("交互原型", "Prototype"), _L("使用指南", "User guide")):
            model.appendRow([QStandardItem(text)])
    elif kind == "tree":
        model.setHorizontalHeaderLabels([_L("名称", "Name")])
        for i in range(1, 4):
            top = QStandardItem(_L(f"节点 {i}", f"Node {i}"))
            top.appendRow([QStandardItem(_L("子项", "Child item"))])
            model.appendRow([top])
    else:
        model.setHorizontalHeaderLabels([_L("名称", "Name"), _L("状态", "Status")])
        for i in range(1, 5):
            model.appendRow([QStandardItem(f"item_{i}.dat"), QStandardItem(_L("就绪", "Ready"))])
    view.setModel(model)
    if kind == "tree":
        view.expandAll()
    try:
        if cls_name == "ListItemDelegate":
            from fluentkit import ListItemDelegate

            view.setItemDelegate(ListItemDelegate(view))
        elif cls_name == "TreeItemDelegate":
            from fluentkit import TreeItemDelegate

            view.setItemDelegate(TreeItemDelegate(view))
        elif cls_name == "TableItemDelegate":
            from fluentkit import TableItemDelegate

            view.setItemDelegate(TableItemDelegate(view))
    except Exception:
        pass
    lay.addWidget(view, 1)
    lay.addWidget(CaptionLabel(cls_name, outer))
    return outer


def _preview_list_item_delegate(parent=None):
    return _delegate_view_preview("ListItemDelegate", QListView, "list", parent)


def _preview_tree_item_delegate(parent=None):
    return _delegate_view_preview("TreeItemDelegate", QTreeView, "tree", parent)


def _preview_table_item_delegate(parent=None):
    return _delegate_view_preview("TableItemDelegate", QTableView, "table", parent)


def _flip_view_preview(vertical: bool, parent=None):
    from PySide6.QtWidgets import QListWidgetItem
    from fluentkit import FlipImageDelegate, FlipView, VerticalFlipView

    from PySide6.QtCore import QSize
    if vertical:
        outer, lay = _page("VerticalFlipView 垂直轮播视图", "VerticalFlipView", "垂直方向的图片轮播视图，支持滚动按钮与指示器。", "Vertical image carousel with scroll buttons and indicators.", parent)
    else:
        outer, lay = _page("FlipImageDelegate 轮播图片委托", "FlipImageDelegate", "轮播视图图片委托，支持圆角裁剪与保持纵横比缩放。", "Carousel image delegate with rounded clipping and aspect scaling.", parent)
    view = VerticalFlipView(outer) if vertical else FlipView(outer)
    view.setFixedHeight(240)
    view.setItemDelegate(FlipImageDelegate(view))
    view.setItemSize(QSize(300, 150))
    pm = _sample_pixmap(300, 150)
    img = pm.toImage()
    for _ in range(3):
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, img)
        view.addItem(item)
    try:
        view.setCurrentIndex(1)
    except Exception:
        pass
    lay.addWidget(view)
    return outer


def _preview_flip_image_delegate(parent=None):
    return _flip_view_preview(False, parent)


def _preview_vertical_flip_view(parent=None):
    return _flip_view_preview(True, parent)


# ---------------------------------------------------------------------------
# Dialogs / flyouts / tooltips
# ---------------------------------------------------------------------------

def _preview_tool_tip(parent=None):
    from fluentkit import PushButton, ToolTip

    outer, lay = _page("ToolTip 悬浮提示", "ToolTip", "FluentKit 悬浮提示容器，支持阴影与淡入淡出。", "Fluent tooltip container with shadow and fade animation.", parent)
    tip = ToolTip(_L("这是一条 ToolTip 悬浮提示", "This is a ToolTip hover hint"), outer)
    tip.setDuration(-1)
    tip.setFixedWidth(280)
    lay.addWidget(tip, 0, Qt.AlignLeft)
    btn = PushButton(_L("安装 ToolTipFilter 的按钮", "Button with ToolTipFilter"), outer)
    btn.setToolTip(_L("悬停显示提示", "Hover to show tooltip"))
    lay.addWidget(btn, 0, Qt.AlignLeft)
    return outer


def _preview_teaching_tip_tail(parent=None):
    from fluentkit import FluentIcon, TeachingTipTailPosition, TeachingTipView

    outer, lay = _page("TeachingTipTailPosition 引导气泡尾部位置", "TeachingTipTailPosition", "控制 TeachingTip 气泡尾部朝向：上/下/左/右等 12 个位置。", "Controls the 12 possible TeachingTip bubble tail positions.", parent)
    row = QHBoxLayout()
    row.setSpacing(12)
    for pos, label in (
        (TeachingTipTailPosition.BOTTOM, "BOTTOM"),
        (TeachingTipTailPosition.TOP, "TOP"),
        (TeachingTipTailPosition.LEFT, "LEFT"),
        (TeachingTipTailPosition.RIGHT, "RIGHT"),
    ):
        view = TeachingTipView(_L("引导提示", "Guided tip"), _L("尾部位置：", "Tail: ") + label, FluentIcon.INFO, tailPosition=pos, parent=outer)
        view.setFixedSize(230, 116)
        row.addWidget(view)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _preview_flyout_animation(parent=None):
    from fluentkit import FlyoutAnimationType, FlyoutView

    outer, lay = _page("FlyoutAnimation 弹出动画", "FlyoutAnimation", "Flyout 支持上拉、下拉、左右滑入与淡入等动画类型。", "Flyout animation types: pull-up, drop-down, slide and fade.", parent)
    row = QHBoxLayout()
    row.setSpacing(12)
    for ani in (FlyoutAnimationType.PULL_UP, FlyoutAnimationType.DROP_DOWN, FlyoutAnimationType.SLIDE_LEFT, FlyoutAnimationType.FADE_IN):
        view = FlyoutView(_L("弹出面板", "Flyout"), ani.name, isClosable=True, parent=outer)
        view.setFixedSize(220, 110)
        row.addWidget(view)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _preview_mask_dialog_base(parent=None):
    from fluentkit import CaptionLabel, MaskDialogBase, PrimaryPushButton, PushButton, StrongBodyLabel

    outer, lay = _page("MaskDialogBase 遮罩对话框基类", "MaskDialogBase", "带半透明遮罩、圆角中心面板与阴影的对话框基类。", "Base masked dialog with translucent mask, rounded panel and shadow.", parent)
    try:
        dlg = MaskDialogBase(outer)
        dlg.setAttribute(Qt.WA_DontShowOnScreen, True)
        dlg.resize(640, 300)
        dlg.widget.setFixedSize(360, 170)
        wl = QVBoxLayout(dlg.widget)
        wl.setContentsMargins(20, 18, 20, 18)
        wl.setSpacing(10)
        wl.addWidget(StrongBodyLabel(_L("遮罩对话框内容", "Masked dialog content"), dlg.widget))
        row = QHBoxLayout()
        row.addWidget(PrimaryPushButton(_L("确定", "OK"), dlg.widget))
        row.addWidget(PushButton(_L("取消", "Cancel"), dlg.widget))
        wl.addLayout(row)
        dlg.show()
        dlg.raise_()
        preview = dlg.grab()
        from fluentkit import PixmapLabel

        lbl = PixmapLabel(outer)
        lbl.setPixmap(preview)
        lay.addWidget(lbl, 0, Qt.AlignLeft)
        dlg.hide()
    except Exception:
        lay.addWidget(CaptionLabel(_L("MaskDialogBase 预览不可用", "MaskDialogBase preview unavailable"), outer))
    return outer


def _preview_message_dialog(parent=None):
    from fluentkit import CaptionLabel, MessageDialog, PixmapLabel, PrimaryPushButton, PushButton

    outer, lay = _page("MessageDialog 消息对话框", "MessageDialog", "Win10 风格消息对话框：标题、正文与确定/取消按钮。", "Message dialog with title, content and OK/Cancel buttons.", parent)
    try:
        dlg = MessageDialog(_L("确认操作", "Confirm action"), _L("此操作将更新当前文档配置，是否继续？", "This will update the current document configuration. Continue?"), outer)
        dlg.setAttribute(Qt.WA_DontShowOnScreen, True)
        dlg.resize(560, 250)
        dlg.show()
        dlg.raise_()
        preview = dlg.grab()
        lbl = PixmapLabel(outer)
        lbl.setPixmap(preview)
        lay.addWidget(lbl, 0, Qt.AlignLeft)
        dlg.hide()
    except Exception:
        row = QHBoxLayout()
        row.addWidget(PrimaryPushButton(_L("确定", "OK"), outer))
        row.addWidget(PushButton(_L("取消", "Cancel"), outer))
        lay.addLayout(row)
        lay.addWidget(CaptionLabel(_L("MessageDialog 预览", "MessageDialog preview"), outer))
    return outer


# ---------------------------------------------------------------------------
# Acrylic material widgets
# ---------------------------------------------------------------------------

def _preview_acrylic_brush(parent=None):
    from fluentkit import BodyLabel
    from fluentkit.components.widgets.acrylic_label import AcrylicBrush

    outer, lay = _page("AcrylicBrush 亚克力模糊", "AcrylicBrush", "背景实时模糊、着色与亮度叠加绘制。", "Live background blur with tint and luminosity overlay.", parent)

    class _BrushPanel(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setFixedSize(360, 150)
            self.acrylicBrush = AcrylicBrush(self, 18)
            self.acrylicBrush.setImage(_sample_pixmap(360, 150))

        def paintEvent(self, event):
            try:
                self.acrylicBrush.paint()
            except Exception:
                pass
            super().paintEvent(event)

    lay.addWidget(_BrushPanel(outer), 0, Qt.AlignLeft)
    lay.addWidget(BodyLabel(_L("AcrylicBrush 绘制的模糊表面", "Blurred surface painted by AcrylicBrush"), outer))
    return outer


def _preview_acrylic_label(parent=None):
    from fluentkit.components.widgets.acrylic_label import AcrylicLabel

    outer, lay = _page("AcrylicLabel 亚克力标签", "AcrylicLabel", "带亚克力模糊背景的标签控件。", "Label widget with an acrylic blurred background.", parent)
    lbl = AcrylicLabel(20, QColor(105, 114, 168, 102))
    lbl.setImage(_sample_pixmap(300, 150))
    lbl.setFixedSize(300, 150)
    lay.addWidget(lbl, 0, Qt.AlignLeft)
    return outer


def _preview_acrylic_widget(parent=None):
    from fluentkit import BodyLabel, StrongBodyLabel
    from fluentkit.components.material import AcrylicWidget

    outer, lay = _page("AcrylicWidget 亚克力面板", "AcrylicWidget", "可混入任意 QWidget 的亚克力绘制能力。", "Acrylic painting mixin for any QWidget subclass.", parent)

    class _Panel(AcrylicWidget, QWidget):
        def __init__(self, parent=None):
            super().__init__(parent=parent)
            self.setFixedSize(380, 160)
            self.acrylicBrush.setImage(_sample_pixmap(380, 160))

        def paintEvent(self, event):
            painter = QPainter(self)
            painter.setRenderHints(QPainter.Antialiasing)
            try:
                self._drawAcrylic(painter)
            except Exception:
                pass
            painter.end()

    panel = _Panel(outer)
    overlay = QVBoxLayout(panel)
    overlay.setContentsMargins(18, 14, 18, 14)
    overlay.addWidget(StrongBodyLabel(_L("AcrylicWidget 面板", "AcrylicWidget panel"), panel))
    overlay.addWidget(BodyLabel(_L("混合 QWidget 即可获得亚克力背景。", "Mix into a QWidget to gain an acrylic surface."), panel))
    lay.addWidget(panel, 0, Qt.AlignLeft)
    return outer


def _preview_acrylic_line_edit_base(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.material import AcrylicLineEdit

    outer, lay = _page("AcrylicLineEditBase 亚克力输入框基类", "AcrylicLineEditBase", "为输入框提供亚克力补全菜单与右键上下文菜单。", "Provides acrylic completer and context menus to line edits.", parent)
    edit = AcrylicLineEdit(outer)
    edit.setPlaceholderText(_L("AcrylicLineEdit 输入示例", "AcrylicLineEdit sample input"))
    edit.setText("PySide6-Fluent-Kit")
    edit.setMinimumWidth(320)
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("右键或补全时使用亚克力菜单", "Acrylic menus on context/completion"), outer))
    return outer


def _preview_acrylic_flyout_view(parent=None):
    from fluentkit import FluentIcon, PrimaryPushButton
    from fluentkit.components.material import AcrylicFlyoutView

    outer, lay = _page("AcrylicFlyoutView 亚克力浮出视图", "AcrylicFlyoutView", "带亚克力模糊背景的标题+内容浮出视图。", "Flyout view with acrylic blurred background.", parent)
    view = AcrylicFlyoutView(_L("亚克力浮出", "Acrylic flyout"), _L("浮出内容区，可附加操作按钮。", "Flyout content area with action button."), FluentIcon.INFO, isClosable=True, parent=outer)
    view.addWidget(PrimaryPushButton(_L("操作", "Action"), view), align=Qt.AlignRight)
    view.setFixedSize(340, 150)
    lay.addWidget(view, 0, Qt.AlignLeft)
    return outer


def _preview_acrylic_flyout_view_base(parent=None):
    from fluentkit import BodyLabel, PrimaryPushButton
    from fluentkit.components.material import AcrylicFlyoutViewBase

    outer, lay = _page("AcrylicFlyoutViewBase 亚克力浮出基类", "AcrylicFlyoutViewBase", "自定义亚克力浮出视图的基类。", "Base class for custom acrylic flyout views.", parent)

    class _CustomView(AcrylicFlyoutViewBase):
        def __init__(self, parent=None):
            super().__init__(parent)
            vl = QVBoxLayout(self)
            vl.setContentsMargins(20, 16, 20, 16)
            vl.setSpacing(10)
            vl.addWidget(BodyLabel(_L("自定义 AcrylicFlyoutViewBase 内容", "Custom AcrylicFlyoutViewBase content"), self))
            vl.addWidget(PrimaryPushButton(_L("确认", "Confirm"), self), 0, Qt.AlignRight)

    view = _CustomView(outer)
    view.setFixedSize(340, 140)
    lay.addWidget(view, 0, Qt.AlignLeft)
    return outer


def _preview_acrylic_tool_tip_filter(parent=None):
    from fluentkit import PushButton, ToolTipPosition
    from fluentkit.components.material import AcrylicToolTipFilter

    outer, lay = _page("AcrylicToolTipFilter 亚克力提示过滤器", "AcrylicToolTipFilter", "为控件安装亚克力材质悬浮提示事件过滤器。", "Installs an acrylic-material tooltip event filter on a widget.", parent)
    row = QHBoxLayout()
    row.setSpacing(12)
    for text in (_L("顶部提示", "Top tip"), _L("底部提示", "Bottom tip"), _L("右侧提示", "Right tip")):
        btn = PushButton(text, outer)
        btn.setToolTip(text + " · AcrylicToolTip")
        btn.installEventFilter(AcrylicToolTipFilter(btn, 200, ToolTipPosition.TOP))
        row.addWidget(btn)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _preview_acrylic_menu_variant(kind: str, parent=None):
    from fluentkit import Action, FluentIcon, LineEdit
    from fluentkit.components.material.acrylic_menu import (
        AcrylicCheckableMenu,
        AcrylicCheckableSystemTrayMenu,
        AcrylicCompleterMenu,
        AcrylicLineEditMenu,
        AcrylicSystemTrayMenu,
    )

    titles = {
        "AcrylicCheckableMenu": ("AcrylicCheckableMenu 复选菜单", "AcrylicCheckableMenu", "带复选指示器的亚克力圆角菜单。", "Acrylic rounded menu with checkable indicators."),
        "AcrylicSystemTrayMenu": ("AcrylicSystemTrayMenu 托盘菜单", "AcrylicSystemTrayMenu", "适配系统托盘图标的亚克力菜单。", "Acrylic menu styled for system tray icons."),
        "AcrylicCheckableSystemTrayMenu": ("AcrylicCheckableSystemTrayMenu 复选托盘菜单", "AcrylicCheckableSystemTrayMenu", "托盘场景下的复选亚克力菜单。", "Checkable acrylic tray menu."),
        "AcrylicCompleterMenu": ("AcrylicCompleterMenu 亚克力补全菜单", "AcrylicCompleterMenu", "输入框自动补全的亚克力候选菜单。", "Acrylic autocomplete candidate menu."),
        "AcrylicLineEditMenu": ("AcrylicLineEditMenu 亚克力编辑菜单", "AcrylicLineEditMenu", "单行输入框右键菜单的亚克力材质版本。", "Acrylic context menu for line edits."),
    }[kind]
    outer, lay = _page(titles[0], titles[1], titles[2], titles[3], parent)
    if kind == "AcrylicCheckableMenu":
        menu = AcrylicCheckableMenu(parent=outer)
        menu.addAction(Action(FluentIcon.CHECKBOX, _L("显示网格", "Show grid"), checkable=True))
        menu.addAction(Action(FluentIcon.PIE_SINGLE, _L("自动保存", "Auto save"), checkable=True))
    elif kind == "AcrylicCheckableSystemTrayMenu":
        menu = AcrylicCheckableSystemTrayMenu(parent=outer)
        menu.addAction(Action(FluentIcon.CHECKBOX, _L("开机启动", "Start with system"), checkable=True))
        menu.addAction(Action(FluentIcon.SAVE, _L("自动保存", "Auto save"), checkable=True))
    elif kind == "AcrylicSystemTrayMenu":
        menu = AcrylicSystemTrayMenu(parent=outer)
        menu.addAction(Action(FluentIcon.HOME, _L("显示主窗口", "Show main window")))
        menu.addAction(Action(FluentIcon.CLOSE, _L("退出", "Exit")))
    elif kind == "AcrylicCompleterMenu":
        edit = LineEdit(outer)
        edit.setText("Py")
        lay.addWidget(edit, 0, Qt.AlignLeft)
        menu = AcrylicCompleterMenu(edit)
        menu.setItems(["PySide6", "Python", "PySide6-Fluent-Kit"])
    else:
        edit = LineEdit(outer)
        edit.setText(_L("右键打开 AcrylicLineEditMenu", "Right-click for AcrylicLineEditMenu"))
        lay.addWidget(edit, 0, Qt.AlignLeft)
        menu = AcrylicLineEditMenu(edit)
    lay.addWidget(_menu_grab(menu), 0, Qt.AlignLeft)
    return outer


def _preview_acrylic_combo_setting_card(parent=None):
    from fluentkit import FluentIcon, OptionsConfigItem, OptionsValidator
    from fluentkit.components.material import AcrylicComboBoxSettingCard

    outer, lay = _page("AcrylicComboBoxSettingCard 亚克力下拉设置卡", "AcrylicComboBoxSettingCard", "下拉列表使用亚克力材质的设置卡片。", "Setting card whose drop-down list uses acrylic material.", parent)
    config_item = OptionsConfigItem("Demo", "Mode", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
    card = AcrylicComboBoxSettingCard(config_item, FluentIcon.LAYOUT, _L("界面密度", "Interface density"), _L("选择界面密度", "Choose interface density"), ["Compact", "Standard", "Comfort"], outer)
    card.setMinimumWidth(420)
    lay.addWidget(card, 0, Qt.AlignLeft)
    return outer


# ---------------------------------------------------------------------------
# Navigation widgets
# ---------------------------------------------------------------------------

def _preview_navigation_widget(parent=None):
    from fluentkit import FluentIcon, NavigationItemHeader

    outer, lay = _page("NavigationWidget 导航项基类", "NavigationWidget", "侧栏导航项的基类，提供选中、悬停与指示器状态绘制。", "Base sidebar navigation item with hover/selection indicator painting.", parent)
    item = NavigationItemHeader(_L("导航分组标题", "Navigation group"), outer)
    try:
        item.setCompacted(False)
    except Exception:
        pass
    lay.addWidget(item, 0, Qt.AlignLeft)
    return outer


def _preview_navigation_bar(parent=None):
    from fluentkit import FluentIcon, NavigationBar, NavigationItemPosition

    outer, lay = _page("NavigationBar 侧栏导航栏", "NavigationBar", "可放置导航项与底部操作的垂直导航栏容器。", "Vertical navigation bar container for items and bottom actions.", parent)
    bar = NavigationBar(outer)
    bar.setFixedWidth(240)
    bar.setMinimumHeight(320)
    try:
        bar.addItem("home", FluentIcon.HOME, _L("首页", "Home"))
        bar.addItem("data", FluentIcon.FOLDER, _L("数据", "Data"))
        bar.addItem("settings", FluentIcon.SETTING, _L("设置", "Settings"), position=NavigationItemPosition.BOTTOM)
        bar.setCurrentItem("home")
        bar.expand(useAni=False)
    except Exception:
        pass
    lay.addWidget(bar, 0, Qt.AlignLeft)
    return outer


def _preview_navigation_tree_widget(parent=None):
    from fluentkit import FluentIcon, NavigationTreeWidget

    outer, lay = _page("NavigationTreeWidget 树形导航项", "NavigationTreeWidget", "支持展开/折叠与子项缩进的树形导航控件。", "Tree navigation item supporting expand/collapse and indented children.", parent)
    tree = NavigationTreeWidget(FluentIcon.FOLDER, _L("工程目录", "Project Folders"), True, outer)
    tree.setCompacted(False)
    try:
        child = NavigationTreeWidget(FluentIcon.FOLDER, _L("点云数据", "Point Cloud"), True, tree)
        tree.addChild(child)
        tree.setExpanded(True)
    except Exception:
        pass
    lay.addWidget(tree, 0, Qt.AlignLeft)
    return outer


def _preview_navigation_separator(parent=None):
    from fluentkit import NavigationSeparator

    outer, lay = _page("NavigationSeparator 导航分隔符", "NavigationSeparator", "导航栏中的分组分隔线。", "Group divider inside navigation panels.", parent)
    sep = NavigationSeparator(outer)
    sep.setCompacted(False)
    sep.setFixedWidth(260)
    lay.addWidget(sep, 0, Qt.AlignLeft)
    return outer


def _preview_navigation_display_mode(parent=None):
    from fluentkit import FluentIcon, NavigationDisplayMode, NavigationInterface

    outer, lay = _page("NavigationDisplayMode 导航显示模式", "NavigationDisplayMode", "MINIMAL / COMPACT / EXPAND / MENU 四种导航面板显示模式。", "Four navigation display modes: MINIMAL, COMPACT, EXPAND, MENU.", parent)
    row = QHBoxLayout()
    row.setSpacing(12)
    for mode in (NavigationDisplayMode.MINIMAL, NavigationDisplayMode.COMPACT, NavigationDisplayMode.EXPAND):
        nav = NavigationInterface(outer, showMenuButton=False, showReturnButton=False)
        nav.setFixedHeight(280)
        try:
            nav.addItem("home", FluentIcon.HOME, _L("首页", "Home"))
            nav.addItem("data", FluentIcon.FOLDER, _L("数据", "Data"))
            nav.setDisplayMode(mode)
            nav.setCurrentItem("home")
        except Exception:
            pass
        row.addWidget(nav)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


# ---------------------------------------------------------------------------
# Media
# ---------------------------------------------------------------------------

def _preview_media_player(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.multimedia import MediaPlayer, StandardMediaPlayBar

    outer, lay = _page("MediaPlayer 媒体播放器", "MediaPlayer", "基于 QMediaPlayer 的播放器封装，绑定标准播放控制条。", "QMediaPlayer wrapper bound to a real standard playback control bar.", parent)
    player = MediaPlayer(outer)
    bar = StandardMediaPlayBar(outer)
    try:
        player.setVolume(60)
        bar.setMediaPlayer(player)
        bar.setVolume(60)
    except Exception:
        pass
    bar.setFixedWidth(440)
    lay.addWidget(bar, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("真实 StandardMediaPlayBar 控制条 · 音量 60%", "Real StandardMediaPlayBar control · Volume 60%"), outer))

    def _cleanup():
        for obj in (bar, player):
            try:
                if hasattr(obj, "stop"):
                    obj.stop()
            except Exception:
                pass

    outer.cleanup = _cleanup
    outer.player = player
    outer.playBar = bar
    return outer


def _preview_media_player_base(parent=None):
    from fluentkit import BodyLabel, CaptionLabel
    from fluentkit.multimedia import MediaPlayer, SimpleMediaPlayBar

    outer, lay = _page("MediaPlayerBase 播放器基类", "MediaPlayerBase", "定义 play/pause/stop、音量与状态信号的抽象播放器接口。", "Abstract player interface: play/pause/stop, volume and status signals.", parent)
    player = MediaPlayer(outer)
    bar = SimpleMediaPlayBar(outer)
    try:
        bar.setMediaPlayer(player)
    except Exception:
        pass
    bar.setFixedWidth(420)
    lay.addWidget(bar, 0, Qt.AlignLeft)
    lay.addWidget(BodyLabel(_L("信号：mediaStatusChanged / positionChanged / volumeChanged", "Signals: mediaStatusChanged / positionChanged / volumeChanged"), outer))
    lay.addWidget(CaptionLabel(_L("真实 SimpleMediaPlayBar 绑定 MediaPlayerBase 子类", "Real SimpleMediaPlayBar bound to the MediaPlayerBase subclass"), outer))

    def _cleanup():
        for obj in (bar, player):
            try:
                if hasattr(obj, "stop"):
                    obj.stop()
            except Exception:
                pass

    outer.cleanup = _cleanup
    outer.player = player
    outer.playBar = bar
    return outer


def _preview_media_play_bar_base(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.multimedia import StandardMediaPlayBar

    outer, lay = _page("MediaPlayBarBase 播放条基类", "MediaPlayBarBase", "播放按钮、音量按钮与进度滑块的共享基类。", "Shared base for play/volume buttons and progress slider.", parent)
    bar = StandardMediaPlayBar(outer)
    bar.setFixedWidth(420)
    lay.addWidget(bar, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("子类 StandardMediaPlayBar 实时预览", "Live StandardMediaPlayBar subclass"), outer))

    def _cleanup():
        try:
            bar.player.stop()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_media_play_bar_button(parent=None):
    from fluentkit import CaptionLabel, FluentIcon
    from fluentkit.multimedia import MediaPlayBarButton

    outer, lay = _page("MediaPlayBarButton 播放条按钮", "MediaPlayBarButton", "30×30 透明工具按钮，统一播放条图标按钮样式与提示过滤。", "30×30 transparent tool button for media play bar controls.", parent)
    row = QHBoxLayout()
    row.setSpacing(10)
    for icon in (FluentIcon.PLAY_SOLID, FluentIcon.PAUSE_BOLD, FluentIcon.SKIP_BACK, FluentIcon.SKIP_FORWARD, FluentIcon.VOLUME):
        btn = MediaPlayBarButton(icon, outer)
        btn.setToolTip(icon.name.replace("_", " ").title())
        row.addWidget(btn)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("真实 MediaPlayBarButton 实例", "Real MediaPlayBarButton instances"), outer))
    return outer


def _preview_volume_view(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.multimedia.media_play_bar import VolumeView

    outer, lay = _page("VolumeView 音量浮出视图", "VolumeView", "静音按钮 + 音量滑块的紧凑浮出面板。", "Compact flyout panel with mute button and volume slider.", parent)
    view = VolumeView(outer)
    view.setVolume(64)
    lay.addWidget(view, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel(_L("真实 VolumeView 实例", "Real VolumeView instance"), outer))
    return outer


def _preview_graphics_video_item(parent=None):
    from fluentkit import BodyLabel, CaptionLabel
    from fluentkit.multimedia.video_widget import GraphicsVideoItem

    outer, lay = _page("GraphicsVideoItem 视频图元", "GraphicsVideoItem", "QGraphicsVideoItem 子类，以 Difference 混合模式绘制视频帧。", "QGraphicsVideoItem subclass painting video frames in Difference blend mode.", parent)
    scene = QGraphicsScene(outer)
    item = GraphicsVideoItem()
    scene.addItem(item)
    view = QGraphicsView(scene, outer)
    view.setMinimumHeight(220)
    view.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    lay.addWidget(view, 1)
    lay.addWidget(BodyLabel(_L("QGraphicsScene + GraphicsVideoItem 视口", "QGraphicsScene + GraphicsVideoItem viewport"), outer))
    lay.addWidget(CaptionLabel(_L("绑定 MediaPlayer.setVideoOutput(item) 后显示视频", "Bind MediaPlayer.setVideoOutput(item) to display video"), outer))
    outer.videoItem = item
    return outer


# ---------------------------------------------------------------------------
# AI / conversation cards
# ---------------------------------------------------------------------------

def _preview_attachment_chip(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.conversations import AttachmentChip, AttachmentRef

    outer, lay = _page("AttachmentChip 附件标签", "AttachmentChip", "展示附件图标、名称、大小与解析状态的紧凑标签。", "Compact chip showing attachment icon, name, size and resolve state.", parent)
    row = QHBoxLayout()
    row.setSpacing(8)
    for att in (
        AttachmentRef("att-1", "preview.png", "image/png", 512, kind="image"),
        AttachmentRef("att-2", "point_cloud.pcd", "application/octet-stream", 4_280_000, kind="data"),
    ):
        row.addWidget(AttachmentChip(att, parent=outer))
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("支持解析预览与移除回调", "Supports resolved previews and remove callbacks"), outer))
    return outer


def _preview_attachment_strip(parent=None):
    from fluentkit.components.conversations import AttachmentRef, AttachmentStrip

    outer, lay = _page("AttachmentStrip 附件条", "AttachmentStrip", "水平排列的附件标签条，支持聚合点击与移除事件。", "Horizontal strip of attachment chips with aggregate signals.", parent)
    strip = AttachmentStrip(removable=True, parent=outer)
    strip.setAttachments([
        AttachmentRef("att-1", "report.pdf", "application/pdf", 318_000, kind="file"),
        AttachmentRef("att-2", "scene.pcd", "application/octet-stream", 4_280_000, kind="data"),
        AttachmentRef("att-3", "preview.png", "image/png", 512, kind="image"),
    ])
    lay.addWidget(strip, 0, Qt.AlignLeft)
    return outer


def _preview_scene_citation_card(parent=None):
    from fluentkit.components.conversations import SceneCitationCard, SceneCitationRef

    outer, lay = _page("SceneCitationCard 三维引用卡片", "SceneCitationCard", "展示文档/图层/相机引用并支持定位与复制。", "Card for document/layer/camera citations with locate and copy actions.", parent)
    ref = SceneCitationRef(1, _L("点云图层 ground", "Point cloud layer ground"), citationId="c-1", source="warehouse_map.pcd", kind="layer", sceneId="s1", layerId="ground", revision=3)
    card = SceneCitationCard(ref, parent=outer)
    card.setFixedWidth(430)
    lay.addWidget(card, 0, Qt.AlignLeft)
    return outer


def _preview_scene_citation_list(parent=None):
    from fluentkit.components.conversations import SceneCitationList, SceneCitationRef

    outer, lay = _page("SceneCitationList 三维引用列表", "SceneCitationList", "聚合多个 SceneCitationCard，并统一处理定位结果。", "Groups SceneCitationCard items and applies locate results.", parent)
    lst = SceneCitationList(outer)
    lst.setCitations([
        SceneCitationRef(1, _L("有效图层", "Valid layer"), citationId="c-ok", kind="scene", sceneId="s1", layerId="ground", revision=3),
        SceneCitationRef(2, _L("过期图层", "Expired layer"), citationId="c-exp", source="warehouse_map.pcd", kind="layer", sceneId="s1", layerId="ground", revision=1),
        SceneCitationRef(3, _L("已删除图层", "Deleted layer"), citationId="c-del", source="mesh.stl", kind="layer", sceneId="s1", layerId="missing"),
    ])
    lay.addWidget(lst, 0, Qt.AlignLeft)
    return outer


def _preview_suggestion_card(parent=None):
    from fluentkit import SuggestionCard, SuggestionItem

    outer, lay = _page("SuggestionCard 建议卡片", "SuggestionCard", "展示单条建议标题与描述，可点击触发。", "Single suggestion card with title and description.", parent)
    card = SuggestionCard(SuggestionItem(title=_L("总结当前文档", "Summarize current document"), description=_L("提炼三条关键结论", "Extract three key takeaways")), parent=outer)
    card.setFixedWidth(380)
    lay.addWidget(card, 0, Qt.AlignLeft)
    return outer


def _preview_suggestion_card_group(parent=None):
    from fluentkit import SuggestionCardGroup, SuggestionItem

    outer, lay = _page("SuggestionCardGroup 建议卡片组", "SuggestionCardGroup", "网格排列的建议卡片组，支持行列数与点击信号。", "Grid of suggestion cards with columns and click signals.", parent)
    group = SuggestionCardGroup(
        [
            SuggestionItem(title=_L("总结规划", "Summarize plan"), description=_L("归纳当前阶段目标", "Summarize current goals")),
            SuggestionItem(title=_L("检查属性联动", "Check property binding"), description=_L("核对面板双向同步", "Verify two-way panel sync")),
            SuggestionItem(title=_L("生成发布说明", "Draft release notes"), description=_L("整理本次变更", "Collect recent changes")),
            SuggestionItem(title=_L("复盘性能", "Review performance"), description=_L("定位耗时热点", "Find hotspots")),
        ],
        columns=2,
        parent=outer,
    )
    lay.addWidget(group, 0, Qt.AlignLeft)
    return outer


def _preview_extended_tool_call_card(parent=None):
    from fluentkit.components.conversations import ExtendedToolCallCard, ToolCallRecord

    outer, lay = _page("ExtendedToolCallCard 扩展工具调用卡片", "ExtendedToolCallCard", "在 ToolCallCard 基础上增加调用 ID、进度条与历史标记。", "Extends ToolCallCard with call ID, progress bar and history badge.", parent)
    card = ExtendedToolCallCard(ToolCallRecord(callId="tc-1", toolName="build_mesh", status="running", progress=0.5, progressText="50%", historical=False), parent=outer)
    card.setFixedWidth(430)
    lay.addWidget(card, 0, Qt.AlignLeft)
    return outer


def _preview_editable_approval_card(parent=None):
    from fluentkit.components.conversations import ApprovalRecord, EditableApprovalCard, SAMPLE_DIFF

    outer, lay = _page("EditableApprovalCard 可编辑审批卡片", "EditableApprovalCard", "支持查看原 diff、编辑草稿与单次决策提交。", "Approval card with original diff, editable draft and single-submit decision.", parent)
    rec = ApprovalRecord("ap-1", 1, title=_L("更新配置", "Update configuration"), riskLevel="medium", diffText=SAMPLE_DIFF)
    card = EditableApprovalCard(rec, parent=outer)
    card.setFixedWidth(460)
    lay.addWidget(card, 0, Qt.AlignLeft)
    return outer


def _preview_virtual_message_row(parent=None):
    from fluentkit.components.conversations import ConversationMessage, MessageRole, VirtualMessageRowWidget

    outer, lay = _page("VirtualMessageRowWidget 虚拟消息行", "VirtualMessageRowWidget", "可回收复用的消息行控件，展示角色标签、正文与操作按钮。", "Recyclable message row with role label, content and actions.", parent)
    row = VirtualMessageRowWidget(outer)
    msg = ConversationMessage(messageId="m1", conversationId="c1", role=MessageRole.ASSISTANT, content=_L("这是一个虚拟化消息行的示例回复。", "This is a sample assistant reply in a virtualized row."), status="done")
    try:
        row.bindMessage(msg, 0)
    except Exception:
        try:
            row.setMessage(msg)
        except Exception:
            pass
    row.setFixedWidth(460)
    lay.addWidget(row, 0, Qt.AlignLeft)
    return outer


def _preview_scroll_anchor(parent=None):
    from fluentkit.components.conversations import ConversationMessage, ConversationRecord, MessageRole, ScrollAnchor, VirtualMessageList

    outer, lay = _page("ScrollAnchor 滚动锚点", "ScrollAnchor", "按消息 ID 与偏移量恢复视野，支持跟随底部开关。", "Restores viewport by message ID and offset with follow-bottom state.", parent)
    vlist = VirtualMessageList(outer)
    vlist.setMinimumHeight(240)
    rec = ConversationRecord(conversationId="c1", title=_L("滚动锚点", "Scroll anchor"))
    for i in range(1, 9):
        rec.messages.append(ConversationMessage(messageId=f"m{i}", conversationId="c1", role=MessageRole.USER if i % 2 else MessageRole.ASSISTANT, content=_L(f"消息 {i}：滚动定位示例", f"Message {i}: scroll anchor example")))
    anchor = ScrollAnchor("m6", 14, False)
    rec.scrollAnchor = anchor
    try:
        vlist.setMessages(rec.messages)
        if hasattr(vlist, "applyAnchor"):
            vlist.applyAnchor(anchor)
    except Exception:
        pass
    lay.addWidget(vlist, 1)
    return outer


def _preview_virtual_message_list(parent=None):
    from fluentkit.components.conversations import ConversationMessage, MessageRole, VirtualMessageList

    outer, lay = _page("VirtualMessageList 虚拟消息列表", "VirtualMessageList", "万级消息虚拟滚动列表，按需物化可见行并保持锚点。", "Virtualized list for 10k+ messages with row pooling and anchor restore.", parent)
    vlist = VirtualMessageList(outer)
    vlist.setMinimumHeight(280)
    msgs = [
        ConversationMessage(
            messageId=f"m{i}",
            conversationId="c1",
            role=MessageRole.USER if i % 2 else MessageRole.ASSISTANT,
            content=_L(f"第 {i} 条消息：虚拟化列表示例内容。", f"Message {i}: virtualized list sample content."),
        )
        for i in range(1, 21)
    ]
    try:
        vlist.setMessages(msgs)
    except Exception:
        pass
    lay.addWidget(vlist, 1)
    return outer


# ---------------------------------------------------------------------------
# Data workspace
# ---------------------------------------------------------------------------

def _preview_async_form_wizard(parent=None):
    from fluentkit.components.data_workspace import AsyncFormWizard, WizardStepSpec
    from fluentkit.components.widgets.fluent_form import FormFieldSpec, FormFieldType

    outer, lay = _page("AsyncFormWizard 异步表单向导", "AsyncFormWizard", "分步表单、异步校验、取消重入与幂等提交向导。", "Multi-step wizard with async validation, cancellation and idempotent submit.", parent)
    steps = [
        WizardStepSpec(
            key="basic",
            title=_L("基础信息", "Basic info"),
            description=_L("填写名称与负责人", "Enter name and owner"),
            fields=(
                FormFieldSpec("name", _L("名称", "Name"), FormFieldType.TEXT, required=True, default="liber"),
                FormFieldSpec("owner", _L("负责人", "Owner"), FormFieldType.TEXT, default="vision"),
            ),
        ),
        WizardStepSpec(
            key="confirm",
            title=_L("确认提交", "Confirm"),
            description=_L("核对配置后提交", "Review and submit"),
            fields=(FormFieldSpec("notes", _L("备注", "Notes"), FormFieldType.TEXT, default=""),),
        ),
    ]
    wizard = AsyncFormWizard(steps=steps, parent=outer, showInfoBars=False)
    wizard.setMinimumHeight(320)
    lay.addWidget(wizard, 1)
    return outer


def _local_remote_source(total: int = 120):
    from fluentkit.components.data_workspace.remote_selector import RemoteOption, RemoteOptionPage

    class _LocalSource:
        def fetchPage(self, query, page, pageSize, onSuccess, onError):
            q = str(query or "").lower()
            start = max(0, (int(page) - 1) * int(pageSize))
            ids = [i for i in range(1, total + 1) if not q or q in f"sensor {i}".lower()]
            page_ids = ids[start:start + int(pageSize)]
            items = [RemoteOption(id=f"opt-{i}", label=f"Sensor Option {i}", description=f"Group {i % 3}, ID opt-{i}") for i in page_ids]
            onSuccess(RemoteOptionPage(items, len(ids), int(page), int(pageSize), str(query or "")))
            return lambda: None

        def resolveByIds(self, ids, onSuccess, onError):
            items = {sid: RemoteOption(id=str(sid), label=f"Sensor Option {sid}") for sid in ids}
            onSuccess(items)
            return lambda: None

    return _LocalSource()


def _remote_selector_page(cls_name: str, mode: str, parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import RemoteMultiSelector, RemoteSearchSelector, RemoteSingleSelector

    titles = {
        "RemoteSearchSelector": ("RemoteSearchSelector 远程搜索选择器", "RemoteSearchSelector", "可搜索的远程选项选择器，支持分页与缓存。", "Searchable paged remote selector with caching."),
        "RemoteSingleSelector": ("RemoteSingleSelector 远程单选器", "RemoteSingleSelector", "按业务 ID 精确保存的远程单选选择器。", "Remote single selector keyed strictly by business ID."),
        "RemoteMultiSelector": ("RemoteMultiSelector 远程多选器", "RemoteMultiSelector", "支持跨页多选、搜索与失效项清理的远程选择器。", "Remote multi-selector with cross-page selection and search."),
    }[cls_name]
    outer, lay = _page(titles[0], titles[1], titles[2], titles[3], parent)
    source = _local_remote_source()
    language = "zh_CN" if _L("中文", "English") == "中文" else "en_US"
    if cls_name == "RemoteSearchSelector":
        widget = RemoteSearchSelector(source=source, mode=mode, pageSize=20, language=language)
    elif cls_name == "RemoteSingleSelector":
        widget = RemoteSingleSelector(source=source, pageSize=20, language=language)
    else:
        widget = RemoteMultiSelector(source=source, pageSize=20, language=language)
    widget.setMinimumHeight(280)
    lay.addWidget(widget, 1)
    lay.addWidget(CaptionLabel(cls_name, outer))
    outer.selector = widget
    outer.optionSource = source
    return outer


def _preview_remote_search_selector(parent=None):
    return _remote_selector_page("RemoteSearchSelector", "single", parent)


def _preview_remote_single_selector(parent=None):
    return _remote_selector_page("RemoteSingleSelector", "single", parent)


def _preview_remote_multi_selector(parent=None):
    return _remote_selector_page("RemoteMultiSelector", "multi", parent)


def _sample_data_columns():
    from fluentkit.components.widgets.data_grid import DataColumn, DataColumnType

    return [
        DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=70),
        DataColumn(key="name", title=_L("名称", "Name"), columnType=DataColumnType.TEXT, width=210),
        DataColumn(key="type_label", title=_L("类型", "Type"), columnType=DataColumnType.TEXT, width=110),
        DataColumn(key="owner", title=_L("负责人", "Owner"), columnType=DataColumnType.TEXT, width=110),
    ]


def _sample_records(count: int = 24):
    return [
        {
            "id": i + 1,
            "name": f"asset_{i + 1:03d}.pcd",
            "type_label": _L("点云", "Point cloud") if i % 2 == 0 else _L("文档", "Document"),
            "owner": "vision" if i % 3 == 0 else "qa",
        }
        for i in range(count)
    ]


def _preview_fluent_tree_grid(parent=None):
    from fluentkit.components.data_workspace import FluentTreeGrid, TreeGridNode

    outer, lay = _page("FluentTreeGrid 树形网格", "FluentTreeGrid", "多列树形网格，支持懒加载子节点与搜索工具栏。", "Multi-column tree grid with lazy child loading and search toolbar.", parent)
    roots = [
        TreeGridNode(nodeId=f"dir-{i}", data={"name": _L(f"工程目录_{i:02d}", f"Project_{i:02d}"), "kind": _L("目录", "Folder"), "count": f"{i * 12 + 5} {_L('项', 'items')}"}, hasChildren=True)
        for i in range(1, 5)
    ]

    def _loader(node_id, callback):
        callback([
            TreeGridNode(nodeId=f"{node_id}-sub-{j}", data={"name": f"{node_id}_asset_{j:02d}.pcd", "kind": _L("点云", "Point cloud"), "count": f"{j * 320} KB"})
            for j in range(1, 4)
        ])

    grid = FluentTreeGrid(columns=[("name", _L("名称", "Name")), ("kind", _L("类型", "Type")), ("count", _L("信息", "Info"))], roots=roots, loader=_loader, parent=outer)
    grid.setMinimumHeight(300)
    lay.addWidget(grid, 1)
    try:
        grid.expandNodeById("dir-1")
    except Exception:
        pass
    return outer


def _preview_lazy_tree_grid_model(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import LazyTreeGridModel, TreeGridNode

    outer, lay = _page("LazyTreeGridModel 懒加载树模型", "LazyTreeGridModel", "QAbstractItemModel 实现，支持按需加载子节点列。", "QAbstractItemModel implementation with on-demand child loading.", parent)
    model = LazyTreeGridModel(
        [("name", _L("名称", "Name")), ("kind", _L("类型", "Type"))],
        roots=[
            TreeGridNode("d1", {"name": _L("工程目录 01", "Project 01"), "kind": _L("目录", "Folder")}, hasChildren=True),
            TreeGridNode("d2", {"name": _L("工程目录 02", "Project 02"), "kind": _L("目录", "Folder")}, hasChildren=True),
        ],
        parent=outer,
    )
    view = QTreeView(outer)
    view.setModel(model)
    view.expandAll()
    view.setMinimumHeight(280)
    lay.addWidget(view, 1)
    lay.addWidget(CaptionLabel("LazyTreeGridModel", outer))
    return outer


def _preview_grouped_data_model(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import GroupedDataModel

    outer, lay = _page("GroupedDataModel 分组数据模型", "GroupedDataModel", "按字段折叠分组并保留稳定记录 ID。", "Collapsible record grouping model preserving stable record IDs.", parent)
    model = GroupedDataModel([("name", _L("名称", "Name")), ("owner", _L("负责人", "Owner"))], _sample_records(16), groupBy="type_label", idField="id")
    view = QTreeView(outer)
    view.setModel(model)
    view.expandAll()
    view.setMinimumHeight(280)
    lay.addWidget(view, 1)
    lay.addWidget(CaptionLabel("GroupedDataModel", outer))
    return outer


def _preview_paged_data_grid_model(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import PagedDataGridModel
    from fluentkit.components.widgets.data_grid import FluentDataGrid

    outer, lay = _page("PagedDataGridModel 分页数据网格模型", "PagedDataGridModel", "支持修订跟踪、LRU 页缓存与跨页勾选的网格模型。", "Grid model with revision tracking, LRU page cache and cross-page checks.", parent)
    cols = _sample_data_columns()
    model = PagedDataGridModel(columns=cols, parent=outer)
    grid = FluentDataGrid(columns=cols, records=[], idField="id", parent=outer)
    try:
        grid.setSourceModel(model)
        model.cachePage(1, None, _sample_records(8), {i: 1 for i in range(1, 9)}, None, None, 8)
    except Exception:
        pass
    grid.setMinimumHeight(280)
    lay.addWidget(grid, 1)
    lay.addWidget(CaptionLabel("PagedDataGridModel", outer))
    return outer


def _preview_paged_data_source_controller(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import MockPagedDataSource, PagedDataSourceController
    from fluentkit.components.widgets.data_grid import FluentDataGrid

    outer, lay = _page("PagedDataSourceController 分页数据控制器", "PagedDataSourceController", "协调分页数据源、异步请求与网格模型的生命周期。", "Coordinates paged data sources, async requests and grid model lifecycle.", parent)
    cols = _sample_data_columns()
    grid = FluentDataGrid(columns=cols, records=[], idField="id", parent=outer)
    source = MockPagedDataSource(totalSynthetic=240)
    controller = PagedDataSourceController(grid, source, columns=cols, pageSize=20, maxCachedPages=3)
    grid.setMinimumHeight(280)
    lay.addWidget(grid, 1)
    lay.addWidget(CaptionLabel("PagedDataSourceController", outer))
    try:
        controller.fetchCurrentPage()
    except Exception:
        pass
    outer.controller = controller
    return outer


def _preview_virtual_list_view(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import VirtualListView

    outer, lay = _page("VirtualListView 虚拟列表视图", "VirtualListView", "仅物化可见窗口的十万级虚拟滚动列表。", "Windowed virtual list keeping only visible pages resident.", parent)

    def _provider(offset: int, limit: int):
        return [{"id": offset + i + 1, "name": _L(f"记录 #{offset + i + 1:06d}", f"Record #{offset + i + 1:06d}")} for i in range(limit)]

    view = VirtualListView(totalCount=100_000, provider=_provider, pageSize=200, maxCachedPages=4, parent=outer)
    view.setMinimumHeight(300)
    lay.addWidget(view, 1)
    lay.addWidget(CaptionLabel("VirtualListView", outer))
    return outer


def _preview_data_form_binder(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import DataFormBinder
    from fluentkit.components.widgets.fluent_form import FluentForm, FormFieldSpec, FormFieldType

    outer, lay = _page("DataFormBinder 数据表单绑定器", "DataFormBinder", "FluentForm 与多文档草稿、异步校验及撤销历史的协调器。", "Coordinates FluentForm with per-document drafts, async validation and undo history.", parent)
    form = FluentForm(
        [
            FormFieldSpec("name", _L("名称", "Name"), FormFieldType.TEXT, required=True, default="alpha"),
            FormFieldSpec("owner", _L("负责人", "Owner"), FormFieldType.TEXT, default="vision"),
            FormFieldSpec("notes", _L("备注", "Notes"), FormFieldType.TEXT, default="sample"),
        ],
        parent=outer,
    )
    form.setMinimumHeight(250)
    binder = DataFormBinder(form, parent=outer)
    try:
        binder.openDocument("d1", {"name": "alpha", "owner": "vision", "notes": "sample"}, revision=1)
        form.setValue("name", "alpha-draft")
    except Exception:
        pass
    lay.addWidget(form, 1)
    lay.addWidget(CaptionLabel(_L("当前文档 d1 草稿已修改", "Document d1 draft modified"), outer))
    outer.binder = binder
    return outer


def _preview_data_edit_history(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, PushButton, StrongBodyLabel
    from fluentkit.components.data_workspace.contracts import DataEditEntry, DataEditHistory

    outer, lay = _page("DataEditHistory 数据编辑历史", "DataEditHistory", "按文档维护撤销/重做栈并防止过期条目提交。", "Per-document undo/redo stack guarding stale entry commits.", parent)
    hist = DataEditHistory()
    hist.push(DataEditEntry(rowId=1, before={"owner": "a"}, after={"owner": "b"}, beforeRevision=1, afterRevision=2))
    hist.push(DataEditEntry(rowId=1, before={"owner": "b"}, after={"owner": "c"}, beforeRevision=2, afterRevision=3))
    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 14, 18, 14)
    cl.setSpacing(8)
    cl.addWidget(StrongBodyLabel(_L("编辑历史栈", "Edit history stack"), card))
    cl.addWidget(BodyLabel(_L(f"可撤销 {hist.undoDepth()} 步 · 可重做 {hist.redoDepth()} 步", f"{hist.undoDepth()} undo · {hist.redoDepth()} redo"), card))
    top = hist.peekUndo()
    if top is not None:
        cl.addWidget(CaptionLabel(_L(f"栈顶：owner {top.before['owner']} → {top.after['owner']}（修订 {top.beforeRevision}→{top.afterRevision}）", f"Top: owner {top.before['owner']} -> {top.after['owner']} (rev {top.beforeRevision}->{top.afterRevision})"), card))
    hist.commitUndo(4)
    cl.addWidget(CaptionLabel(_L(f"执行撤销后：可撤销 {hist.undoDepth()} · 可重做 {hist.redoDepth()}", f"After undo: {hist.undoDepth()} undo · {hist.redoDepth()} redo"), card))
    row = QHBoxLayout()
    row.addWidget(PushButton(_L("撤销", "Undo"), card))
    row.addWidget(PushButton(_L("重做", "Redo"), card))
    row.addStretch(1)
    cl.addLayout(row)
    lay.addWidget(card)
    outer.history = hist
    return outer


# ---------------------------------------------------------------------------
# Workspace / composites
# ---------------------------------------------------------------------------

def _sample_panel(title: str, body: str, parent=None):
    from fluentkit import BodyLabel, CardWidget, StrongBodyLabel

    card = CardWidget(parent)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(4)
    lay.addWidget(StrongBodyLabel(title, card))
    bl = BodyLabel(body, card)
    bl.setWordWrap(True)
    lay.addWidget(bl)
    return card


def _preview_responsive_workspace(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import ResponsiveWorkspace

    outer, lay = _page("ResponsiveWorkspace 响应式工作区", "ResponsiveWorkspace", "三栏响应式布局：宽屏展开、窄屏折叠为紧凑单页。", "Three-region workspace that collapses to compact panes on narrow widths.", parent)
    ws = ResponsiveWorkspace(
        outer,
        navigationWidget=_sample_panel(_L("目录与筛选", "Catalog & filters"), _L("导航树与筛选条件", "Navigation tree and filters"), outer),
        documentWidget=_sample_panel(_L("文档区域", "Document area"), _L("主内容区", "Main content"), outer),
        inspectorWidget=_sample_panel(_L("属性与详情", "Properties"), _L("检查器面板", "Inspector panel"), outer),
    )
    ws.setMinimumHeight(320)
    lay.addWidget(ws, 1)
    lay.addWidget(CaptionLabel("ResponsiveWorkspace", outer))
    outer.workspace = ws
    return outer


def _preview_compact_pane(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import CompactPane, ResponsiveWorkspace

    outer, lay = _page("CompactPane 紧凑单页面", "CompactPane", "窄宽度下在 DOCUMENT / NAVIGATION / INSPECTOR 单页间切换。", "Switches between DOCUMENT, NAVIGATION and INSPECTOR panes in compact width.", parent)
    ws = ResponsiveWorkspace(
        outer,
        navigationWidget=_sample_panel(_L("导航", "Navigation"), _L("紧凑导航页", "Compact navigation pane"), outer),
        documentWidget=_sample_panel(_L("文档", "Document"), _L("紧凑文档页", "Compact document pane"), outer),
        inspectorWidget=_sample_panel(_L("检查器", "Inspector"), _L("紧凑属性页", "Compact inspector pane"), outer),
    )
    ws.setFixedWidth(520)
    ws.setMinimumHeight(300)
    try:
        if hasattr(ws, "setCompactPane"):
            ws.setCompactPane(CompactPane.INSPECTOR)
    except Exception:
        pass
    lay.addWidget(ws, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel("CompactPane.INSPECTOR", outer))
    outer.workspace = ws
    return outer


def _preview_fluent_dock_host(parent=None):
    from fluentkit import CaptionLabel, FluentDockHost, FluentDockWidget

    outer, lay = _page("FluentDockHost 停靠宿主", "FluentDockHost", "管理 FluentDockWidget 停靠区域、布局持久化与稳定 objectName 注册表。", "Dock host managing FluentDockWidget areas, layout persistence and object registry.", parent)
    host = FluentDockHost(outer)
    host.setMinimumHeight(320)
    try:
        host.setCentralWidget(_sample_panel(_L("主工作区", "Main workspace"), _L("中央内容区域", "Central content area"), host))
        dock = FluentDockWidget(_L("图层面板", "Layers"), host)
        dock.setWidget(_sample_panel(_L("图层", "Layer"), _L("图层列表内容", "Layer list content"), dock))
        host.addDockWidget(Qt.RightDockWidgetArea, dock)
    except Exception:
        pass
    lay.addWidget(host, 1)
    lay.addWidget(CaptionLabel("FluentDockHost", outer))
    outer.dockHost = host
    return outer


def _preview_multi_document_workspace(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import DocumentTabView

    outer, lay = _page("多文档工作区", "Multi-Document Workspace", "集成文档标签、停靠面板与响应式布局的多文档工作区。", "Multi-document workspace combining tabs, docks and responsive layout.", parent)
    tabs = DocumentTabView(outer, interactiveClosePrompt=False)
    tabs.setMinimumHeight(300)
    for i in range(1, 4):
        page = _sample_panel(_L(f"文档 {i}", f"Document {i}"), _L(f"文档 {i} 的编辑内容。", f"Editing content of document {i}."), tabs)
        added = False
        for method in ("addDocument", "openDocument", "addTab"):
            fn = getattr(tabs, method, None)
            if callable(fn):
                try:
                    fn(f"doc-{i}", _L(f"文档_{i}.md", f"document_{i}.md"), page)
                    added = True
                    break
                except Exception:
                    continue
        if not added:
            break
    lay.addWidget(tabs, 1)
    lay.addWidget(CaptionLabel(_L("DocumentTabView + 草稿/关闭保护", "DocumentTabView with draft/close protection"), outer))
    outer.documentTabs = tabs
    return outer


def _preview_paged_data_workspace(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import FluentTreeGrid, TreeGridNode, VirtualListView

    outer, lay = _page("分页数据工作区", "Paged Data Workspace", "组合 FluentTreeGrid 懒加载与 VirtualListView 虚拟滚动的数据工作区。", "Data workspace combining lazy FluentTreeGrid and virtualized VirtualListView.", parent)
    row = QHBoxLayout()
    row.setSpacing(10)
    roots = [
        TreeGridNode(f"dir-{i}", {"name": _L(f"工程目录_{i:02d}", f"Project_{i:02d}"), "kind": _L("目录", "Folder")}, hasChildren=True)
        for i in range(1, 4)
    ]
    tree = FluentTreeGrid(columns=[("name", _L("名称", "Name")), ("kind", _L("类型", "Type"))], roots=roots, parent=outer)
    tree.setMinimumHeight(300)

    def _provider(offset: int, limit: int):
        return [{"id": offset + i + 1, "name": _L(f"记录 #{offset + i + 1:06d}", f"Record #{offset + i + 1:06d}")} for i in range(limit)]

    vlist = VirtualListView(totalCount=100_000, provider=_provider, pageSize=200, maxCachedPages=4, parent=outer)
    vlist.setMinimumHeight(300)
    row.addWidget(tree, 1)
    row.addWidget(vlist, 1)
    lay.addLayout(row, 1)
    lay.addWidget(CaptionLabel(_L("FluentTreeGrid + VirtualListView + 分页数据", "FluentTreeGrid + VirtualListView + paged data"), outer))
    return outer


def _preview_drawing_workbench(parent=None, blank: bool = False):
    from ._custom_vispy_targets import _target_drawing_view_workbench, _target_drawing_view_workbench_blank

    return _target_drawing_view_workbench_blank(parent) if blank else _target_drawing_view_workbench(parent)


# ---------------------------------------------------------------------------
# Windows / title bars
# ---------------------------------------------------------------------------

def _preview_fluent_hybrid_window(parent=None):
    from .extra_previews import _preview_hybrid_window

    return _preview_hybrid_window(parent)


def _preview_hybrid_splash_screen(parent=None):
    from .extra_previews import _preview_hybrid_splash_screen

    return _preview_hybrid_splash_screen(parent)


def _preview_title_bar(kind: str, parent=None):
    from fluentkit import CaptionLabel, FluentIcon, FluentTitleBar, FluentTitleBarButton, FluentWidgetTitleBar, MSFluentTitleBar, SplitTitleBar

    titles = {
        "FluentTitleBar": ("FluentTitleBar 标题栏", "FluentTitleBar", "带返回按钮、图标、标题与窗口控制按钮的标题栏。", "Title bar with return button, icon, title and window buttons."),
        "MSFluentTitleBar": ("MSFluentTitleBar 微软商店标题栏", "MSFluentTitleBar", "微软商店风格紧凑标题栏。", "Compact Microsoft Store style title bar."),
        "SplitTitleBar": ("SplitTitleBar 分栏标题栏", "SplitTitleBar", "用于 SplitFluentWindow 的跨区标题栏。", "Split title bar used by SplitFluentWindow."),
        "FluentWidgetTitleBar": ("FluentWidgetTitleBar 通用标题栏", "FluentWidgetTitleBar", "无边框通用窗口的紧凑标题栏。", "Compact title bar for frameless FluentWidget."),
        "FluentTitleBarButton": ("FluentTitleBarButton 标题栏按钮", "FluentTitleBarButton", "标题栏窗口与导航图标按钮。", "Title bar icon button for window/navigation actions."),
    }[kind]
    outer, lay = _page(titles[0], titles[1], titles[2], titles[3], parent)
    from fluentkit import CardWidget

    frame = CardWidget(outer)
    frame.setMinimumWidth(640)
    frame.setMaximumWidth(660)
    fl = QVBoxLayout(frame)
    fl.setContentsMargins(12, 10, 12, 10)
    fl.setSpacing(8)

    class _TitleHost(QWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setObjectName("titleHost")
            self.setWindowTitle(_L("Fluent 示例窗口", "Fluent sample window"))

    if kind == "FluentTitleBarButton":
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        for icon in (FluentIcon.HOME, FluentIcon.SETTING, FluentIcon.MINIMIZE, FluentIcon.CLOSE):
            btn = FluentTitleBarButton(icon, frame)
            btn.setFixedSize(40, 32)
            row.addWidget(btn)
        row.addStretch(1)
        fl.addLayout(row)
    else:
        host = _TitleHost(frame)
        try:
            cls = {"FluentTitleBar": FluentTitleBar, "MSFluentTitleBar": MSFluentTitleBar, "SplitTitleBar": SplitTitleBar, "FluentWidgetTitleBar": FluentWidgetTitleBar}[kind]
            bar = cls(host)
            bar.setFixedWidth(620)
            if hasattr(bar, "setTitle"):
                bar.setTitle(_L("Fluent 示例窗口", "Fluent sample window"))
            fl.addWidget(bar, 0, Qt.AlignLeft)
        except Exception:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            for icon in (FluentIcon.HOME, FluentIcon.SETTING, FluentIcon.MINIMIZE, FluentIcon.CLOSE):
                btn = FluentTitleBarButton(icon, frame)
                btn.setFixedSize(40, 32)
                row.addWidget(btn)
            row.addStretch(1)
            fl.addLayout(row)
    fl.addWidget(CaptionLabel(kind, frame), 0, Qt.AlignLeft)
    lay.addWidget(frame, 0, Qt.AlignLeft)
    return outer


def _preview_fluent_title_bar(parent=None):
    return _preview_title_bar("FluentTitleBar", parent)


def _preview_msfluent_title_bar(parent=None):
    return _preview_title_bar("MSFluentTitleBar", parent)


def _preview_split_title_bar(parent=None):
    return _preview_title_bar("SplitTitleBar", parent)


def _preview_fluent_widget_title_bar(parent=None):
    return _preview_title_bar("FluentWidgetTitleBar", parent)


def _preview_fluent_title_bar_button(parent=None):
    return _preview_title_bar("FluentTitleBarButton", parent)


def _preview_fluent_widget(parent=None):
    from fluentkit import CaptionLabel, SimpleCardWidget, StrongBodyLabel

    outer, lay = _page("FluentWidget 窗口基类", "FluentWidget", "无边框 Fluent 窗口基类，统一标题栏、阴影与窗口效果。", "Frameless Fluent window base with title bar, shadow and window effects.", parent)
    card = SimpleCardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 14, 18, 14)
    cl.setSpacing(6)
    cl.addWidget(StrongBodyLabel(_L("FluentWindow 家族基类", "Base of the FluentWindow family"), card))
    cl.addWidget(CaptionLabel(_L("提供标题栏布局、窗口拖拽与主题同步。", "Provides title bar layout, window dragging and theme sync."), card))
    lay.addWidget(card)
    return outer


# ---------------------------------------------------------------------------
# Material / theme / icon guide previews
# ---------------------------------------------------------------------------

def _preview_window_material_acceptance(parent=None):
    from .custom_targets import _target_window_material

    return _target_window_material(parent)


def _preview_material_surface(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel
    from fluentkit.common.material_surface import SurfaceRole, SurfaceState, surface_spec

    outer, lay = _page("material_surface 材质表面解析", "material_surface", "解析控件表面积角色与状态对应的最终材质规范。", "Resolves the effective surface spec for a role and state.", parent)
    row = QHBoxLayout()
    row.setSpacing(10)
    for role in (SurfaceRole.BASE, SurfaceRole.CARD, SurfaceRole.POPUP, SurfaceRole.NAV):
        card = CardWidget(outer)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(4)
        cl.addWidget(StrongBodyLabel(str(role.name), card))
        try:
            spec = surface_spec(card, role, SurfaceState.NORMAL)
            cl.addWidget(BodyLabel(f"material={spec.material}", card))
            sw = BodyLabel(f"bg={spec.background.name()} · r={spec.radius}", card)
            sw.setStyleSheet(f"color: {spec.background.name()}; background: transparent;")
            cl.addWidget(sw)
        except Exception as exc:
            cl.addWidget(CaptionLabel(str(exc)[:42], card))
        row.addWidget(card, 1)
    lay.addLayout(row)
    return outer


def _preview_theme_designer(parent=None):
    from fluentkit import BodyLabel, CardWidget, ColorPickerButton, ComboBox, Slider, StrongBodyLabel

    outer, lay = _page("Theme Designer 主题设计器", "Theme Designer", "调整主题色、明暗模式与界面密度并实时预览。", "Adjust accent color, theme mode and density with live preview.", parent)
    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 14, 18, 14)
    cl.setSpacing(10)
    cl.addWidget(StrongBodyLabel(_L("主题设置", "Theme settings"), card))
    row = QHBoxLayout()
    picker = ColorPickerButton("#009faa", _L("主题色", "Accent"), card)
    picker.setFixedWidth(160)
    mode = ComboBox(card)
    mode.addItems([_L("浅色", "Light"), _L("深色", "Dark"), _L("跟随系统", "System")])
    mode.setCurrentIndex(0)
    density = Slider(Qt.Horizontal, card)
    density.setRange(0, 2)
    density.setValue(1)
    density.setFixedWidth(180)
    row.addWidget(picker)
    row.addWidget(mode)
    row.addWidget(density)
    row.addStretch(1)
    cl.addLayout(row)
    cl.addWidget(BodyLabel(_L("主题色 #009faa · 明暗模式：浅色 · 密度：标准", "Accent #009faa · Mode: Light · Density: Standard"), card))
    lay.addWidget(card)
    return outer


def _preview_theme_style_guide(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel
    from fluentkit.common.design_tokens import SemanticColor, semanticColor

    outer, lay = _page("主题与样式指南", "Theme & Styling Guide", "展示语义颜色令牌、排版层级与主题适配方式。", "Semantic color tokens, typography scale and theme adaptation.", parent)
    row = QHBoxLayout()
    row.setSpacing(8)
    for name in ("ACCENT", "SUCCESS", "WARNING", "ERROR", "INFO"):
        try:
            color = semanticColor(getattr(SemanticColor, name))
        except Exception:
            continue
        card = CardWidget(outer)
        card.setMinimumWidth(110)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.addWidget(StrongBodyLabel(name.title(), card))
        smp = BodyLabel(str(color), card)
        smp.setStyleSheet(f"color: {color}; background: transparent;")
        cl.addWidget(smp)
        row.addWidget(card)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(BodyLabel(_L("标题 / 正文 / 说明三级层级在前景层叠中保持一致。", "Heading / body / caption hierarchy stays consistent across surfaces."), outer))
    lay.addWidget(CaptionLabel(_L("通过 setTheme / setThemeColor / setDensity 实时切换。", "Switch live via setTheme / setThemeColor / setDensity."), outer))
    return outer


def _preview_icon_browser(parent=None):
    from .extra_previews import _preview_extra_icons

    return _preview_extra_icons(parent)


def _preview_icon_guide(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, IconWidget, StrongBodyLabel

    outer, lay = _page("图标指南", "Icon Guide", "FluentIcon 命名规则、尺寸与在按钮/导航中的使用方式。", "FluentIcon naming rules, sizes and usage in buttons/navigation.", parent)
    card = CardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 14, 18, 14)
    cl.setSpacing(10)
    cl.addWidget(StrongBodyLabel(_L("常用 FluentIcon 示例", "Common FluentIcon examples"), card))
    row = QHBoxLayout()
    row.setSpacing(14)
    for icon in (FluentIcon.HOME, FluentIcon.FOLDER, FluentIcon.EDIT, FluentIcon.SAVE, FluentIcon.SETTING, FluentIcon.ADD):
        w = IconWidget(icon, card)
        w.setFixedSize(36, 36)
        row.addWidget(w)
    row.addStretch(1)
    cl.addLayout(row)
    cl.addWidget(BodyLabel(_L("推荐尺寸：按钮 16px，导航 20px，展示 24–36px。", "Recommended sizes: buttons 16px, navigation 20px, display 24–36px."), card))
    cl.addWidget(CaptionLabel(_L("图标枚举支持主题色自动适配。", "Icon enums adapt automatically to theme colors."), card))
    lay.addWidget(card)
    return outer


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

WIDGET_SHOT_FACTORIES: Dict[str, Callable[[Optional[QWidget]], QWidget]] = {
    "CardWidget": _preview_card_widget,
    "CardSeparator": _preview_card_separator,
    "ExpandLayout": _preview_expand_layout,
    "VBoxLayout": _preview_vbox_layout,
    "PixmapLabel": _preview_pixmap_label,
    "BreadcrumbWidget": _preview_breadcrumb_widget,
    "BreadcrumbItem": _preview_breadcrumb_item,
    "DatePickerBase": _preview_date_picker_base,
    "TimePickerBase": _preview_time_picker_base,
    "ScrollBar": _preview_scroll_bar,
    "SmoothScrollBar": _preview_smooth_scroll_bar,
    "SmoothScroll": _preview_smooth_scroll,
    "SmoothScrollDelegate": _preview_smooth_scroll_delegate,
    "ScrollBarHandleDisplayMode": _preview_scroll_handle_mode,
    "PipsScrollButtonDisplayMode": _preview_pips_scroll_mode,
    "HollowHandleStyle": _preview_hollow_handle_style,
    "ComboBoxMenu": _preview_combo_box_menu,
    "CompleterMenu": _preview_completer_menu,
    "TextEditMenu": _preview_text_edit_menu,
    "MenuBar": _preview_menu_bar,
    "CommandPalette": _preview_command_palette,
    "MenuDelegate": _preview_menu_delegate,
    "ListItemDelegate": _preview_list_item_delegate,
    "TreeItemDelegate": _preview_tree_item_delegate,
    "TableItemDelegate": _preview_table_item_delegate,
    "FlipImageDelegate": _preview_flip_image_delegate,
    "VerticalFlipView": _preview_vertical_flip_view,
    "ToolTip": _preview_tool_tip,
    "TeachingTipTailPosition": _preview_teaching_tip_tail,
    "FlyoutAnimation": _preview_flyout_animation,
    "MaskDialogBase": _preview_mask_dialog_base,
    "MessageDialog": _preview_message_dialog,
    "AcrylicBrush": _preview_acrylic_brush,
    "AcrylicLabel": _preview_acrylic_label,
    "AcrylicWidget": _preview_acrylic_widget,
    "AcrylicLineEditBase": _preview_acrylic_line_edit_base,
    "AcrylicFlyoutView": _preview_acrylic_flyout_view,
    "AcrylicFlyoutViewBase": _preview_acrylic_flyout_view_base,
    "AcrylicToolTipFilter": _preview_acrylic_tool_tip_filter,
    "AcrylicCheckableMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicCheckableMenu", p),
    "AcrylicSystemTrayMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicSystemTrayMenu", p),
    "AcrylicCheckableSystemTrayMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicCheckableSystemTrayMenu", p),
    "AcrylicCompleterMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicCompleterMenu", p),
    "AcrylicLineEditMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicLineEditMenu", p),
    "AcrylicComboBoxSettingCard": _preview_acrylic_combo_setting_card,
    "NavigationWidget": _preview_navigation_widget,
    "NavigationBar": _preview_navigation_bar,
    "NavigationTreeWidget": _preview_navigation_tree_widget,
    "NavigationSeparator": _preview_navigation_separator,
    "NavigationDisplayMode": _preview_navigation_display_mode,
    "MediaPlayer": _preview_media_player,
    "MediaPlayerBase": _preview_media_player_base,
    "MediaPlayBarBase": _preview_media_play_bar_base,
    "MediaPlayBarButton": _preview_media_play_bar_button,
    "VolumeView": _preview_volume_view,
    "GraphicsVideoItem": _preview_graphics_video_item,
    "AttachmentChip": _preview_attachment_chip,
    "AttachmentStrip": _preview_attachment_strip,
    "SceneCitationCard": _preview_scene_citation_card,
    "SceneCitationList": _preview_scene_citation_list,
    "SuggestionCard": _preview_suggestion_card,
    "SuggestionCardGroup": _preview_suggestion_card_group,
    "ExtendedToolCallCard": _preview_extended_tool_call_card,
    "EditableApprovalCard": _preview_editable_approval_card,
    "VirtualMessageRowWidget": _preview_virtual_message_row,
    "ScrollAnchor": _preview_scroll_anchor,
    "VirtualMessageList": _preview_virtual_message_list,
    "AsyncFormWizard": _preview_async_form_wizard,
    "RemoteSearchSelector": _preview_remote_search_selector,
    "RemoteSingleSelector": _preview_remote_single_selector,
    "RemoteMultiSelector": _preview_remote_multi_selector,
    "FluentTreeGrid": _preview_fluent_tree_grid,
    "LazyTreeGridModel": _preview_lazy_tree_grid_model,
    "GroupedDataModel": _preview_grouped_data_model,
    "PagedDataGridModel": _preview_paged_data_grid_model,
    "PagedDataSourceController": _preview_paged_data_source_controller,
    "VirtualListView": _preview_virtual_list_view,
    "DataFormBinder": _preview_data_form_binder,
    "DataEditHistory": _preview_data_edit_history,
    "ResponsiveWorkspace": _preview_responsive_workspace,
    "CompactPane": _preview_compact_pane,
    "FluentDockHost": _preview_fluent_dock_host,
    "multi-document-workspace": _preview_multi_document_workspace,
    "paged-data-workspace": _preview_paged_data_workspace,
    "DrawingViewWorkbench": lambda p=None: _preview_drawing_workbench(p, False),
    "DrawingViewWorkbenchBlank": lambda p=None: _preview_drawing_workbench(p, True),
    "FluentHybridWindow": _preview_fluent_hybrid_window,
    "HybridSplashScreen": _preview_hybrid_splash_screen,
    "FluentWidget": _preview_fluent_widget,
    "FluentTitleBar": _preview_fluent_title_bar,
    "MSFluentTitleBar": _preview_msfluent_title_bar,
    "SplitTitleBar": _preview_split_title_bar,
    "FluentWidgetTitleBar": _preview_fluent_widget_title_bar,
    "FluentTitleBarButton": _preview_fluent_title_bar_button,
    "window-material-acceptance": _preview_window_material_acceptance,
    "material_surface": _preview_material_surface,
    "theme-designer": _preview_theme_designer,
    "theme-style-guide": _preview_theme_style_guide,
    "icon-browser": _preview_icon_browser,
    "icon-guide": _preview_icon_guide,
}


def get_preview_factory(widget_id: str) -> Optional[Callable[[Optional[QWidget]], QWidget]]:
    return WIDGET_SHOT_FACTORIES.get(str(widget_id))


__all__ = ["WIDGET_SHOT_FACTORIES", "get_preview_factory"]
