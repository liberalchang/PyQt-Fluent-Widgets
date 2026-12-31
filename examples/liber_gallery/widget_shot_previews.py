# coding:utf-8
"""Dedicated FluentKit-only preview factories for per-widget documentation shots.

Covers visual controls whose manifest ids do not map to a curated Gallery entry,
including data models, enums, managers and helper APIs. Each factory returns a
real Qt-rendered FluentKit visual widget; no metadata or API code-block panels
are used anywhere.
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

from .preview_i18n import is_english, t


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


def _wait_ui(ms: int = 80) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    if app is not None:
        app.processEvents()


def _capture_offscreen(widget, size=None, *, wait_ms: int = 160, before_grab=None, keep_shown: bool = False):
    """Show a widget offscreen, optionally run a callback, and grab its pixmap."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap

    if size is not None:
        widget.resize(int(size[0]), int(size[1]))
    widget.setAttribute(Qt.WA_DontShowOnScreen, True)
    widget.show()
    _wait_ui(max(40, wait_ms // 3))
    if callable(before_grab):
        before_grab(widget)
        _wait_ui(wait_ms)
    else:
        _wait_ui(wait_ms)
    pm = widget.grab()
    if not keep_shown:
        try:
            widget.hide()
        except Exception:
            pass
    return pm if pm is not None else QPixmap()


def _normalize_pm(pm, *, max_width=None, scale=None):
    from PySide6.QtCore import Qt

    if pm is None or pm.isNull():
        return pm
    dpr = float(pm.devicePixelRatio() or 1.0)
    if abs(dpr - 1.0) > 0.01:
        pm = pm.scaled(
            max(1, int(round(pm.width() / dpr))),
            max(1, int(round(pm.height() / dpr))),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pm.setDevicePixelRatio(1.0)
    if scale:
        pm = pm.scaled(
            max(1, int(round(pm.width() * scale))),
            max(1, int(round(pm.height() * scale))),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    if max_width and pm.width() > int(max_width):
        pm = pm.scaled(
            int(max_width),
            max(1, int(round(pm.height() * float(max_width) / max(1, pm.width())))),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return pm


def _pm_label(parent, pm, *, max_width=None, scale=None):
    from fluentkit import PixmapLabel

    pm = _normalize_pm(pm, max_width=max_width, scale=scale)
    label = PixmapLabel(parent)
    if pm is not None and not pm.isNull():
        label.setPixmap(pm)
        label.setFixedSize(pm.width(), pm.height())
    return label


def _capture_page(parent, title_zh, title_en, desc_zh, desc_en, builder, *,
                  size=None, max_width=880, wait_ms=180, before_grab=None,
                  align_center=True, scale=None, extra=None):
    """Render a real widget/popup offscreen and embed its pixmap in a FluentKit page."""
    from PySide6.QtCore import Qt

    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    holder = builder()
    try:
        pm = _capture_offscreen(holder, size, wait_ms=wait_ms, before_grab=before_grab)
    finally:
        try:
            if holder is not None:
                holder.close()
        except Exception:
            pass
        try:
            if holder is not None:
                holder.deleteLater()
        except Exception:
            pass
    if pm is not None and not pm.isNull():
        label = _pm_label(outer, pm, max_width=max_width, scale=scale)
        lay.addWidget(label, 0, Qt.AlignmentFlag.AlignHCenter if align_center else Qt.AlignmentFlag.AlignLeft)
    if callable(extra):
        extra(outer, lay)
    return outer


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
    records = [
        {
            "id": idx + 1,
            "name": (f"folder_{idx + 1:03d}" if idx % 5 == 0 else f"asset_{idx + 1:03d}.pcd"),
            "type_label": _L("文件夹", "Folder") if idx % 5 == 0 else _L("点云", "Point cloud"),
            "owner": "vision" if idx % 3 == 0 else "qa",
            "status": "ready" if idx % 4 else "processing",
            "size_kb": 128.0 + idx * 36.5,
            "readonly": idx % 9 == 0,
        }
        for idx in range(60)
    ]
    source = MockPagedDataSource(records=records, totalSynthetic=len(records))
    controller = PagedDataSourceController(grid, source, columns=cols, pageSize=20, maxCachedPages=3)
    grid.setMinimumHeight(280)
    lay.addWidget(grid, 1)
    lay.addWidget(CaptionLabel(_L("PagedDataSourceController · 60 条分页数据", "PagedDataSourceController · 60 paged records"), outer))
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
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        ColorPickerButton,
        ComboBox,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        Slider,
        StrongBodyLabel,
        SwitchButton,
        Tag,
        TagVariant,
    )

    outer, lay = _page(
        "Theme Designer 主题设计器",
        "Theme Designer",
        "调整主题色、明暗模式、界面密度与模糊半径，并在预览区实时查看控件效果。",
        "Adjust accent color, theme mode, density and blur radius with a live control preview.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)

    settings = CardWidget(outer)
    sl = QVBoxLayout(settings)
    sl.setContentsMargins(18, 14, 18, 14)
    sl.setSpacing(10)
    sl.addWidget(StrongBodyLabel(_L("主题设置", "Theme Settings"), settings))
    r1 = QHBoxLayout()
    r1.setSpacing(10)
    picker = ColorPickerButton("#009faa", _L("主题色", "Accent"), settings)
    picker.setFixedWidth(170)
    mode = ComboBox(settings)
    mode.addItems([_L("浅色", "Light"), _L("深色", "Dark"), _L("跟随系统", "System")])
    mode.setCurrentIndex(0)
    mode.setFixedWidth(150)
    r1.addWidget(CaptionLabel(_L("强调色", "Accent"), settings))
    r1.addWidget(picker)
    r1.addSpacing(8)
    r1.addWidget(CaptionLabel(_L("明暗模式", "Mode"), settings))
    r1.addWidget(mode)
    r1.addStretch(1)
    sl.addLayout(r1)

    r2 = QHBoxLayout()
    r2.setSpacing(10)
    density = ComboBox(settings)
    density.addItems([_L("紧凑", "Compact"), _L("标准", "Standard"), _L("宽松", "Comfortable")])
    density.setCurrentIndex(1)
    density.setFixedWidth(160)
    blur = Slider(Qt.Orientation.Horizontal, settings)
    blur.setRange(0, 60)
    blur.setValue(24)
    blur.setFixedWidth(180)
    r2.addWidget(CaptionLabel(_L("界面密度", "Density"), settings))
    r2.addWidget(density)
    r2.addSpacing(8)
    r2.addWidget(CaptionLabel(_L("模糊半径", "Blur radius"), settings))
    r2.addWidget(blur)
    r2.addStretch(1)
    sl.addLayout(r2)
    sl.addWidget(CaptionLabel(_L("主题色 #009faa · 明暗模式：浅色 · 密度：标准 · 模糊半径 24", "Accent #009faa · Mode: Light · Density: Standard · Blur radius 24"), settings))
    row.addWidget(settings, 1)

    preview = CardWidget(outer)
    pl = QVBoxLayout(preview)
    pl.setContentsMargins(18, 14, 18, 14)
    pl.setSpacing(10)
    pl.addWidget(StrongBodyLabel(_L("组件预览", "Component Preview"), preview))
    pl.addWidget(PrimaryPushButton(_L("主要操作", "Primary Action"), preview, FluentIcon.ACCEPT), 0, Qt.AlignmentFlag.AlignLeft)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    btn_row.addWidget(PushButton(_L("次要操作", "Secondary"), preview))
    btn_row.addWidget(Tag(_L("已启用", "Enabled"), variant=TagVariant.SUCCESS, parent=preview))
    btn_row.addWidget(Tag(_L("待审核", "Pending"), variant=TagVariant.WARNING, parent=preview))
    btn_row.addStretch(1)
    pl.addLayout(btn_row)
    edit = LineEdit(preview)
    edit.setPlaceholderText(_L("输入文本预览主题外观…", "Type text to preview theme styling…"))
    edit.setText(_L("Fluent 主题预览", "Fluent Theme Preview"))
    pl.addWidget(edit)
    sw_row = QHBoxLayout()
    sw_row.addWidget(CaptionLabel(_L("自动保存", "Auto save"), preview))
    sw = SwitchButton(preview)
    sw.setChecked(True)
    sw_row.addWidget(sw)
    sw_row.addStretch(1)
    pl.addLayout(sw_row)
    bar = ProgressBar(preview)
    bar.setValue(64)
    pl.addWidget(bar)
    pl.addStretch(1)
    row.addWidget(preview, 1)

    lay.addLayout(row)
    return outer


def _preview_theme_style_guide(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel
    from fluentkit.common.design_tokens import SemanticColor, semanticColor

    outer, lay = _page(
        "主题与样式指南",
        "Theme & Styling Guide",
        "展示语义颜色令牌、排版层级与主题适配方式。",
        "Semantic color tokens, typography scale and theme adaptation.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(10)
    for name in ("ACCENT", "SUCCESS", "WARNING", "ERROR", "INFO"):
        try:
            color = semanticColor(getattr(SemanticColor, name))
        except Exception:
            continue
        card = CardWidget(outer)
        card.setMinimumHeight(128)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        swatch = CardWidget(card)
        swatch.setFixedHeight(34)
        swatch.setStyleSheet(f"background: {color.name()}; border-radius: 6px;")
        cl.addWidget(swatch)
        cl.addWidget(StrongBodyLabel(name.title(), card))
        cl.addWidget(CaptionLabel(color.name(), card))
        row.addWidget(card, 1)
    lay.addLayout(row)

    typo = CardWidget(outer)
    tl = QVBoxLayout(typo)
    tl.setContentsMargins(16, 12, 16, 12)
    tl.setSpacing(6)
    tl.addWidget(StrongBodyLabel(_L("标题层级示例", "Heading Sample"), typo))
    tl.addWidget(BodyLabel(_L("正文说明文字，展示当前主题的前景与背景搭配。", "Body copy showing the active theme foreground and background pairing."), typo))
    tl.addWidget(CaptionLabel(_L("说明文字：通过 setTheme / setThemeColor / setDensity 实时切换。", "Caption: switch live via setTheme / setThemeColor / setDensity."), typo))
    lay.addWidget(typo)
    return outer


def _preview_icon_browser(parent=None):
    from .extra_previews import _preview_extra_icons

    return _preview_extra_icons(parent)


def _preview_icon_guide(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        FluentIcon,
        IconWidget,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        ToolButton,
    )

    outer, lay = _page(
        "图标指南",
        "Icon Guide",
        "FluentIcon 命名规则、尺寸与在按钮、导航和工具栏中的使用方式。",
        "FluentIcon naming rules, sizes and usage in buttons, navigation and toolbars.",
        parent,
    )
    sizes = CardWidget(outer)
    sl = QVBoxLayout(sizes)
    sl.setContentsMargins(18, 14, 18, 14)
    sl.setSpacing(10)
    sl.addWidget(StrongBodyLabel(_L("图标尺寸阶梯", "Icon Size Scale"), sizes))
    row = QHBoxLayout()
    row.setSpacing(18)
    for px in (16, 20, 24, 32, 40):
        col = QVBoxLayout()
        w = IconWidget(FluentIcon.HOME, sizes)
        w.setFixedSize(px, px)
        col.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        cap = CaptionLabel(f"{px}px", sizes)
        cap.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(cap)
        row.addLayout(col)
    row.addStretch(1)
    sl.addLayout(row)
    sl.addWidget(BodyLabel(_L("推荐尺寸：按钮 16px，导航 20px，展示 24–40px。", "Recommended sizes: buttons 16px, navigation 20px, display 24–40px."), sizes))
    lay.addWidget(sizes)

    usage = CardWidget(outer)
    ul = QVBoxLayout(usage)
    ul.setContentsMargins(18, 14, 18, 14)
    ul.setSpacing(10)
    ul.addWidget(StrongBodyLabel(_L("在控件中的用法", "Usage in Controls"), usage))
    urow = QHBoxLayout()
    urow.setSpacing(12)
    urow.addWidget(PrimaryPushButton(_L("保存", "Save"), usage, FluentIcon.SAVE))
    urow.addWidget(PushButton(_L("设置", "Settings"), usage, FluentIcon.SETTING))
    for icon in (FluentIcon.FOLDER, FluentIcon.EDIT, FluentIcon.SHARE, FluentIcon.DELETE):
        tb = ToolButton(icon, usage)
        tb.setFixedSize(36, 36)
        urow.addWidget(tb)
    urow.addStretch(1)
    ul.addLayout(urow)
    ul.addWidget(CaptionLabel(_L("图标枚举支持主题色自动适配，覆盖 FluentIcon / AntDesignIcon / DrawIcon。", "Icon enums adapt to theme colors and cover FluentIcon / AntDesignIcon / DrawIcon."), usage))
    lay.addWidget(usage)
    return outer


# ---------------------------------------------------------------------------
# Real opened windows (captured live offscreen)
# ---------------------------------------------------------------------------

_SHOT_PAGE_SERIAL = 0


def _shot_page_name(prefix: str) -> str:
    global _SHOT_PAGE_SERIAL
    _SHOT_PAGE_SERIAL += 1
    return f"shotPreview{prefix}{_SHOT_PAGE_SERIAL}"


def _window_content_page(key: str, title_zh: str, title_en: str, desc_zh: str, desc_en: str):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        ComboBox,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        SimpleCardWidget,
        StrongBodyLabel,
        SubtitleLabel,
    )

    page = SimpleCardWidget()
    page.setObjectName(_shot_page_name(key))
    lay = QVBoxLayout(page)
    lay.setContentsMargins(28, 26, 28, 26)
    lay.setSpacing(14)

    lay.addWidget(SubtitleLabel(_L(title_zh, title_en), page))
    body = BodyLabel(_L(desc_zh, desc_en), page)
    body.setWordWrap(True)
    lay.addWidget(body)

    cards = QHBoxLayout()
    cards.setSpacing(12)
    for cap_zh, cap_en, value in (
        ("本周任务", "Weekly tasks", "18 / 24"),
        ("已同步文档", "Synced documents", "12"),
        ("活跃会话", "Active sessions", "3"),
    ):
        card = CardWidget(page)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(4)
        cl.addWidget(CaptionLabel(_L(cap_zh, cap_en), card))
        cl.addWidget(StrongBodyLabel(value, card))
        cards.addWidget(card, 1)
    lay.addLayout(cards)

    panel = CardWidget(page)
    pl = QVBoxLayout(panel)
    pl.setContentsMargins(18, 14, 18, 14)
    pl.setSpacing(10)
    pl.addWidget(StrongBodyLabel(_L("当前工作区", "Current workspace"), panel))
    row = QHBoxLayout()
    row.setSpacing(10)
    combo = ComboBox(panel)
    combo.addItems([_L("标准视图", "Standard view"), _L("聚焦视图", "Focus view"), _L("紧凑视图", "Compact view")])
    combo.setCurrentIndex(1)
    row.addWidget(combo, 0)
    edit = LineEdit(panel)
    edit.setPlaceholderText(_L("输入项目名称…", "Enter project name…"))
    edit.setText(_L("仓库布局工程", "Warehouse Layout Project"))
    row.addWidget(edit, 1)
    row.addWidget(PrimaryPushButton(_L("应用", "Apply"), panel))
    pl.addLayout(row)
    bar = ProgressBar(panel)
    bar.setValue(68)
    pl.addWidget(bar)
    lay.addWidget(panel)

    recent = CardWidget(page)
    rl = QVBoxLayout(recent)
    rl.setContentsMargins(18, 14, 18, 14)
    rl.setSpacing(8)
    rl.addWidget(StrongBodyLabel(_L("最近项目", "Recent projects"), recent))
    for zh, en, meta_zh, meta_en in (
        ("仓库布局工程", "Warehouse Layout Project", "2 分钟前", "2 minutes ago"),
        ("点云清洗任务", "Point Cloud Cleanup", "1 小时前", "1 hour ago"),
        ("批量导出配置", "Batch Export Config", "昨天", "Yesterday"),
    ):
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(BodyLabel(_L(zh, en), recent), 1)
        row.addWidget(CaptionLabel(_L(meta_zh, meta_en), recent), 0)
        rl.addLayout(row)
    lay.addWidget(recent)
    lay.addStretch(1)
    return page


def _populate_sidebar_window(window, *, adapt: bool = False, current_index: int = 0):
    from fluentkit import FluentIcon

    window.setWindowTitle(_L("Fluent 桌面应用示例", "Fluent Desktop App Demo"))
    pages = (
        ("home", "首页", "Home", FluentIcon.HOME, "概览", "Overview",
         "欢迎回到 Fluent 工作台，这里是应用的主页内容。", "Welcome to the Fluent workspace; this is the home page content."),
        ("data", "数据", "Data", FluentIcon.FOLDER, "数据管理", "Data Manager",
         "管理项目文件、数据集与同步状态。", "Manage project files, datasets and sync state."),
        ("settings", "设置", "Settings", FluentIcon.SETTING, "系统设置", "Settings",
         "调整主题、界面密度与窗口材质。", "Adjust theme, interface density and window material."),
    )
    added = []
    for key, nav_zh, nav_en, icon, t_zh, t_en, d_zh, d_en in pages:
        page = _window_content_page(key, t_zh, t_en, d_zh, d_en)
        added.append(window.addSubInterface(page, icon, _L(nav_zh, nav_en)))
    if 0 <= current_index < len(added):
        try:
            window.switchTo(window.stackedWidget.widget(current_index))
        except Exception:
            pass
    return window


def _expand_sidebar(window):
    try:
        nav = getattr(window, "navigationInterface", None)
        if nav is not None:
            if hasattr(nav, "expand"):
                nav.expand(useAni=False)
            elif hasattr(nav, "panel") and hasattr(nav.panel, "expand"):
                nav.panel.expand(useAni=False)
    except Exception:
        pass


def _build_sidebar_window(cls):
    kwargs = {}
    if cls.__name__ in ("FluentWindow", "SplitFluentWindow", "FilledFluentWindow", "FilledSplitFluentWindow"):
        kwargs = dict(autoExpandWidth=True, autoResizeNavigation=True, autoDetectContentMinimumWidth=True)
    try:
        window = cls(**kwargs)
    except TypeError:
        window = cls()
    _populate_sidebar_window(window)
    return window, _expand_sidebar


def _window_shot_body(widget_id: str, parent=None):
    from fluentkit import (
        Action,
        CommandBar,
        FluentIcon,
        FluentMainWindow,
        FluentWidget,
        FluentTitleBar,
        GuideWindow,
        MSFluentWindow,
        PrimaryPushButton,
        PushButton,
        SimpleCardWidget,
        SplitFluentWindow,
        StrongBodyLabel,
    )
    from fluentkit.window.fluent_window import FluentWindow, TopNavigationFluentWindow

    specs = {
        "FluentWindow": ("FluentWindow 主窗口", "FluentWindow", "标准侧栏导航 Fluent 主窗口，包含标题栏、导航栏与内容页。", "Standard sidebar Fluent window with title bar, navigation and content pages."),
        "MSFluentWindow": ("MSFluentWindow 微软商店风格窗口", "MSFluentWindow", "Microsoft Store 风格紧凑图标侧栏窗口。", "Microsoft Store style window with compact icon sidebar."),
        "SplitFluentWindow": ("SplitFluentWindow 分栏窗口", "SplitFluentWindow", "标题栏横跨右侧内容区的分栏式 Fluent 主窗口。", "Split-style Fluent window whose title bar spans the content area."),
        "FilledFluentWindow": ("FilledFluentWindow 填充侧栏窗口", "FilledFluentWindow", "采用实心强调色选中项的填充侧栏窗口。", "Filled sidebar window with solid accent selection."),
        "FilledMSFluentWindow": ("FilledMSFluentWindow 填充图标窗口", "FilledMSFluentWindow", "使用填充胶囊图标的紧凑窗口。", "Compact window using filled capsule icon buttons."),
        "FilledSplitFluentWindow": ("FilledSplitFluentWindow 填充分栏窗口", "FilledSplitFluentWindow", "结合填充侧栏与分栏标题栏的窗口形态。", "Combines the filled sidebar with a split title bar."),
        "FluentMainWindow": ("FluentMainWindow 主窗口", "FluentMainWindow", "带菜单栏、工具栏、中央内容区与状态栏的主窗口。", "Main window with menu bar, toolbar, central content and status bar."),
        "TopNavigationFluentWindow": ("TopNavigationFluentWindow 顶部导航窗口", "TopNavigationFluentWindow", "使用顶部导航栏切换页面的 Fluent 窗口。", "Fluent window switching pages through a top navigation bar."),
        "GuideWindow": ("GuideWindow 步骤向导窗口", "GuideWindow", "带步骤指示、上一步/下一步与完成操作的分步向导窗口。", "Stepped guide window with step indicator, Previous/Next and Finish actions."),
        "DrawerWindow": ("DrawerWindow 抽屉窗口", "DrawerWindow", "支持左右滑出抽屉并带遮罩的窗口框架。", "Window frame with sliding side drawers and mask overlay."),
        "FluentWidget": ("FluentWidget 无边框窗口基类", "FluentWidget", "无边框 Fluent 窗口基类，提供标题栏与主题化背景。", "Frameless Fluent window base providing a title bar and themed background."),
    }
    title_zh, title_en, desc_zh, desc_en = specs[widget_id]
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)

    if widget_id in ("FluentWindow", "MSFluentWindow", "SplitFluentWindow", "FilledFluentWindow", "FilledMSFluentWindow", "FilledSplitFluentWindow"):
        def builder():
            from fluentkit import (
                FilledFluentWindow,
                FilledMSFluentWindow,
                FilledSplitFluentWindow,
            )

            cls = {
                "FluentWindow": FluentWindow,
                "MSFluentWindow": MSFluentWindow,
                "SplitFluentWindow": SplitFluentWindow,
                "FilledFluentWindow": FilledFluentWindow,
                "FilledMSFluentWindow": FilledMSFluentWindow,
                "FilledSplitFluentWindow": FilledSplitFluentWindow,
            }[widget_id]
            window, hook = _build_sidebar_window(cls)
            return window
    elif widget_id == "FluentMainWindow":
        def builder():
            window = FluentMainWindow()
            window.setWindowTitle(_L("FluentMainWindow 示例", "FluentMainWindow Demo"))
            file_menu = window.addMenu(_L("文件", "File"), FluentIcon.FOLDER)
            for icon, zh, en, shortcut in (
                (FluentIcon.ADD, "新建", "New", "Ctrl+N"),
                (FluentIcon.SAVE, "保存", "Save", "Ctrl+S"),
                (FluentIcon.CLOSE, "退出", "Exit", ""),
            ):
                action = Action(icon, _L(zh, en))
                if shortcut:
                    action.setShortcut(shortcut)
                file_menu.addAction(action)
            view_menu = window.addMenu(_L("视图", "View"), FluentIcon.VIEW)
            view_menu.addAction(Action(FluentIcon.ZOOM_IN, _L("放大", "Zoom in")))
            view_menu.addAction(Action(FluentIcon.ZOOM_OUT, _L("缩小", "Zoom out")))
            bar = window.addToolBar(_L("主工具栏", "Main Toolbar"))
            bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            for icon, zh, en in (
                (FluentIcon.ADD, "新建", "New"),
                (FluentIcon.SAVE, "保存", "Save"),
                (FluentIcon.SYNC, "刷新", "Refresh"),
                (FluentIcon.SHARE, "分享", "Share"),
            ):
                bar.addAction(Action(icon, _L(zh, en)))
            window.setCentralWidget(
                _window_content_page(
                    "main",
                    "写作工作区", "Authoring Workspace",
                    "在主窗口中组合菜单、工具栏与中央内容区。",
                    "Combines menus, toolbars and the central content area in one main window.",
                )
            )
            window.showStatusMessage(_L("就绪", "Ready"))
            return window
    elif widget_id == "TopNavigationFluentWindow":
        def builder():
            window = TopNavigationFluentWindow(showReturnButton=False)
            window.setWindowTitle(_L("顶部导航窗口示例", "Top Navigation Window Demo"))
            pages = (
                ("home", "首页", "Home", FluentIcon.HOME, "首页", "Home", "顶部导航首页内容。", "Top navigation home content."),
                ("data", "数据", "Data", FluentIcon.FOLDER, "数据管理", "Data Manager", "顶部导航数据页面。", "Top navigation data page."),
                ("settings", "设置", "Settings", FluentIcon.SETTING, "系统设置", "Settings", "顶部导航设置页面。", "Top navigation settings page."),
            )
            for key, nav_zh, nav_en, icon, t_zh, t_en, d_zh, d_en in pages:
                page = _window_content_page(key, t_zh, t_en, d_zh, d_en)
                window.addSubInterface(page, icon, _L(nav_zh, nav_en))
            return window
    elif widget_id == "GuideWindow":
        def builder():
            window = GuideWindow(
                showReturnButton=False,
                prevText=_L("上一步", "Previous"),
                nextText=_L("下一步", "Next"),
                finishText=_L("完成", "Finish"),
            )
            window.setWindowTitle(_L("引导向导示例", "Guided Setup Window"))
            steps = (
                ("welcome", "欢迎", "Welcome", FluentIcon.HOME, "欢迎使用向导", "Welcome",
                 "向导会分步骤引导完成初始化配置。", "The guide walks through initial setup step by step."),
                ("config", "配置", "Configure", FluentIcon.EDIT, "配置工作区", "Configure Workspace",
                 "选择工作区视图与同步选项。", "Choose workspace view and sync options."),
                ("done", "完成", "Finish", FluentIcon.ACCEPT, "完成设置", "Finish Setup",
                 "确认设置并进入主工作区。", "Review the settings and enter the workspace."),
            )
            for key, nav_zh, nav_en, icon, t_zh, t_en, d_zh, d_en in steps:
                page = _window_content_page(key, t_zh, t_en, d_zh, d_en)
                window.addStep(page, icon, _L(nav_zh, nav_en))
            window.setCurrentIndex(1)
            return window
    elif widget_id == "FluentWidget":
        def builder():
            window = FluentWidget()
            window.setWindowTitle(_L("FluentWidget 示例", "FluentWidget Demo"))
            lay_inner = QVBoxLayout(window)
            lay_inner.setContentsMargins(0, 48, 0, 0)
            lay_inner.setSpacing(0)
            lay_inner.addWidget(
                _window_content_page(
                    "base",
                    "无边框基类内容", "Frameless Base Content",
                    "FluentWidget 提供标题栏、主题背景与窗口拖拽能力。",
                    "FluentWidget provides the title bar, themed background and window dragging.",
                )
            )
            return window
    else:
        raise KeyError(widget_id)

    window = builder()
    is_guide = widget_id == "GuideWindow"

    def before_grab(win):
        if widget_id in ("FluentWindow", "SplitFluentWindow", "FilledFluentWindow", "FilledSplitFluentWindow"):
            _expand_sidebar(win)
        if is_guide:
            _expand_top_nav(win)
            if is_english():
                try:
                    win.stepLabel.setText(f"Step {win.currentIndex() + 1} / {win.stepCount()}")
                except Exception:
                    pass
            _wait_ui(40)

    holder = window
    pm = _capture_offscreen(holder, (1040, 600), wait_ms=240, before_grab=before_grab)
    lbl = _pm_label(outer, pm, max_width=920)
    lay.addWidget(lbl, 0, Qt.AlignmentFlag.AlignHCenter)
    try:
        holder.close()
        holder.deleteLater()
    except Exception:
        pass
    return outer


def _expand_top_nav(window):
    try:
        bar = getattr(window, "navigationBar", None)
        if bar is not None and hasattr(bar, "setTextVisible"):
            bar.setTextVisible(True)
    except Exception:
        pass


def _preview_fluent_window_real(parent=None):
    return _window_shot_body("FluentWindow", parent)


def _preview_msfluent_window_real(parent=None):
    return _window_shot_body("MSFluentWindow", parent)


def _preview_split_fluent_window_real(parent=None):
    return _window_shot_body("SplitFluentWindow", parent)


def _preview_filled_fluent_window_real(parent=None):
    return _window_shot_body("FilledFluentWindow", parent)


def _preview_filled_msfluent_window_real(parent=None):
    return _window_shot_body("FilledMSFluentWindow", parent)


def _preview_filled_split_fluent_window_real(parent=None):
    return _window_shot_body("FilledSplitFluentWindow", parent)


def _preview_fluent_main_window_real(parent=None):
    return _window_shot_body("FluentMainWindow", parent)


def _preview_top_navigation_window_real(parent=None):
    return _window_shot_body("TopNavigationFluentWindow", parent)


def _preview_guide_window_real(parent=None):
    return _window_shot_body("GuideWindow", parent)


def _preview_fluent_widget_real(parent=None):
    return _window_shot_body("FluentWidget", parent)


def _preview_drawer_window_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CardWidget,
        DrawerWindow,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        SimpleCardWidget,
        SubtitleLabel,
    )

    outer, lay = _page(
        "DrawerWindow 抽屉窗口",
        "DrawerWindow",
        "真实 DrawerWindow 窗口，展示左侧抽屉展开并与主内容叠加的界面。",
        "Real DrawerWindow with the left drawer opened over the main content.",
        parent,
    )

    def builder():
        dw = DrawerWindow()
        dw.setWindowTitle(_L("DrawerWindow 示例", "DrawerWindow Demo"))
        dw.resize(1000, 580)
        central = SimpleCardWidget(dw)
        cl = QVBoxLayout(central)
        cl.setContentsMargins(26, 24, 26, 24)
        cl.setSpacing(14)
        card = CardWidget(central)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(20, 18, 20, 18)
        card_lay.setSpacing(10)
        card_lay.addWidget(SubtitleLabel(_L("DrawerWindow 抽屉主窗口", "DrawerWindow Main Window"), card))
        card_lay.addWidget(
            BodyLabel(
                _L(
                    "左侧与右侧抽屉可在主内容之上滑出，并显示遮罩层。",
                    "Left and right drawers slide over the main content with a mask overlay.",
                ),
                card,
            )
        )
        btn_row = QHBoxLayout()
        open_l = PrimaryPushButton(_L("打开左侧抽屉", "Open Left Drawer"), card)
        open_r = PushButton(_L("打开右侧抽屉", "Open Right Drawer"), card)
        open_l.clicked.connect(lambda _checked=False: dw.show_drawer("left", 280, _L("左侧导航抽屉", "Left Navigation Drawer")))
        open_r.clicked.connect(lambda _checked=False: dw.show_drawer("right", 300, _L("右侧属性抽屉", "Right Property Drawer")))
        btn_row.addWidget(open_l)
        btn_row.addWidget(open_r)
        btn_row.addStretch(1)
        card_lay.addLayout(btn_row)
        cl.addWidget(card)
        cl.addStretch(1)

        for drawer, text, btn_text in (
            (
                dw.left_drawer,
                _L("左侧抽屉可放置导航菜单、筛选条件或快捷入口。", "The left drawer holds navigation, filters or shortcuts."),
                _L("关闭左侧抽屉", "Close Left Drawer"),
            ),
            (
                dw.right_drawer,
                _L("右侧抽屉可放置属性检查器、详情或日志面板。", "The right drawer holds the property inspector, details or logs."),
                _L("关闭右侧抽屉", "Close Right Drawer"),
            ),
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
        return dw

    def open_drawer(win):
        win.show_drawer("left", 280, _L("左侧导航抽屉", "Left Navigation Drawer"))
        _wait_ui(120)

    holder = builder()
    pm = _capture_offscreen(holder, (1000, 580), wait_ms=380, before_grab=open_drawer)
    try:
        holder.close()
        holder.deleteLater()
    except Exception:
        pass
    lbl = _pm_label(outer, pm, max_width=920)
    lay.addWidget(lbl, 0, Qt.AlignmentFlag.AlignHCenter)
    return outer


def _preview_drawer_real(parent=None):
    from fluentkit import BodyLabel, CardWidget, Drawer, PrimaryPushButton, PushButton, StrongBodyLabel, SubtitleLabel

    outer, lay = _page(
        "Drawer 抽屉容器",
        "Drawer",
        "真实 Drawer 容器，展示从左侧展开后的抽屉面板与内容区。",
        "Real Drawer container shown opened from the left over its content stage.",
        parent,
    )

    stage = CardWidget(outer)
    stage.setObjectName(_shot_page_name("DrawerStage"))
    stage.setMinimumHeight(340)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(28, 24, 28, 24)
    sl.setSpacing(12)
    sl.addWidget(SubtitleLabel(_L("文档工作区", "Document Workspace"), stage))
    body = BodyLabel(
        _L(
            "Drawer 在父容器内部滑出，可用于导航、筛选或属性面板。",
            "Drawer slides inside its parent container for navigation, filters or properties.",
        ),
        stage,
    )
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)

    drawer_left = Drawer(stage, "left")
    drawer_left.set_title(_L("左侧抽屉", "Left Drawer"))
    drawer_left.content_layout.setContentsMargins(16, 12, 16, 16)
    drawer_left.content_layout.setSpacing(10)
    drawer_left.content_layout.addWidget(StrongBodyLabel(_L("导航菜单", "Navigation"), drawer_left.content_widget))
    for zh, en in (("项目概览", "Project Overview"), ("数据管理", "Data Manager"), ("系统设置", "Settings")):
        drawer_left.content_layout.addWidget(BodyLabel(_L(zh, en), drawer_left.content_widget))
    drawer_left.content_layout.addStretch(1)
    close_btn = PushButton(_L("收起抽屉", "Collapse Drawer"), drawer_left.content_widget)
    close_btn.clicked.connect(lambda _checked=False: drawer_left.hide_drawer())
    drawer_left.content_layout.addWidget(close_btn)

    stage._shotDrawer = drawer_left
    stage._shotOpened = False

    def _show_stage_event(obj, event):
        from PySide6.QtCore import QEvent, QTimer

        if event.type() == QEvent.Type.Show and not getattr(obj, "_shotOpened", False):
            obj._shotOpened = True

            def _open():
                try:
                    from fluentkit import setReducedMotion

                    setReducedMotion(True)
                except Exception:
                    pass
                try:
                    obj._shotDrawer.show_drawer(250)
                except Exception:
                    pass
                try:
                    from fluentkit import setReducedMotion

                    setReducedMotion(False)
                except Exception:
                    pass

            QTimer.singleShot(10, _open)
        return False

    from PySide6.QtCore import QObject

    class _DrawerStageFilter(QObject):
        def eventFilter(self, obj, event):
            if obj is stage:
                return _show_stage_event(obj, event)
            return super().eventFilter(obj, event)

    _filter = _DrawerStageFilter(stage)
    stage.installEventFilter(_filter)
    stage._shotFilter = _filter
    lay.addWidget(stage, 1)
    return outer


def _preview_splash_screen_real(parent=None):
    from fluentkit import FluentIcon, SplashScreen

    def builder():
        splash = SplashScreen(FluentIcon.APPLICATION)
        splash.setWindowTitle(_L("Fluent 应用启动中", "Fluent App Splash"))
        return splash

    return _capture_page(
        parent,
        "SplashScreen 启动屏",
        "SplashScreen",
        "真实 SplashScreen 启动界面，展示居中图标与无边框标题栏。",
        "Real SplashScreen showing the centered icon and frameless title bar.",
        builder,
        size=(860, 500),
        max_width=860,
        wait_ms=180,
    )


def _preview_hybrid_splash_real(parent=None):
    from fluentkit import FluentIcon

    def builder():
        from fluentkit.hybrid import HybridSplashScreen

        splash = HybridSplashScreen()
        splash.setIcon(FluentIcon.APPLICATION)
        splash.setTitle(_L("Fluent Hybrid Splash", "Fluent Hybrid Splash"))
        splash.setDescription(_L("QML 标题栏与内容页混合窗口启动屏", "QML splash screen for hybrid window startup"))
        splash.setDark(False)
        return splash

    return _capture_page(
        parent,
        "HybridSplashScreen QML 启动屏",
        "HybridSplashScreen",
        "基于 QML 渲染的启动屏界面，展示图标、标题与说明文字。",
        "QML-rendered splash screen with icon, title and description.",
        builder,
        size=(640, 420),
        max_width=640,
        wait_ms=260,
    )


def _preview_hybrid_window_real(parent=None):
    from fluentkit import FluentIcon

    def builder():
        from fluentkit.hybrid import FluentHybridWindow

        window = FluentHybridWindow()
        window.setWindowTitle(_L("FluentHybridWindow 示例", "FluentHybridWindow Demo"))
        pages = (
            ("home", "首页", "Home", FluentIcon.HOME, "首页", "Home",
             "QML 标题栏与侧栏包裹 QWidget 内容页。", "QML title bar and sidebar wrap QWidget content pages."),
            ("settings", "设置", "Settings", FluentIcon.SETTING, "设置", "Settings",
             "深浅主题会在 QML 外壳与内容页之间同步。", "Theme changes sync between the QML shell and content pages."),
        )
        for key, nav_zh, nav_en, icon, t_zh, t_en, d_zh, d_en in pages:
            page = _window_content_page(key, t_zh, t_en, d_zh, d_en)
            window.addSubInterface(page, icon, _L(nav_zh, nav_en))
        return window

    return _capture_page(
        parent,
        "FluentHybridWindow 混合窗口",
        "FluentHybridWindow",
        "QML 标题栏/侧栏与 QWidget 内容页混合的真实窗口界面。",
        "Real hybrid window combining a QML title bar/sidebar with QWidget content.",
        builder,
        size=(960, 600),
        max_width=920,
        wait_ms=320,
    )


# ---------------------------------------------------------------------------
# Real opened dialogs / popups / tooltips (captured live offscreen)
# ---------------------------------------------------------------------------

def _preview_message_box_real(parent=None):
    from fluentkit import MessageBox

    def builder():
        dlg = MessageBox(
            _L("带遮罩的消息对话框", "Message Dialog with Mask"),
            _L("确定要继续执行此操作吗？内容支持复制。", "Continue with this operation? The content is copyable."),
        )
        dlg.setContentCopyable(True)
        dlg.yesButton.setText(_L("确定", "OK"))
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "MessageBox 带遮罩消息框",
        "MessageBox",
        "真实 MessageBox 界面，展示半透明遮罩、标题、正文与确认/取消按钮。",
        "Real MessageBox with translucent mask, title, body and OK/Cancel buttons.",
        builder,
        size=(520, 300),
        max_width=680,
        wait_ms=320,
    )


def _preview_dialog_real(parent=None):
    from fluentkit import Dialog

    def builder():
        dlg = Dialog(
            _L("无边框消息对话框", "Frameless Message Dialog"),
            _L("如果内容非常长，对话框会自动换行并支持选中复制。", "Long content wraps automatically and can be selected and copied."),
        )
        dlg.setContentCopyable(True)
        dlg.yesButton.setText(_L("确定", "OK"))
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "Dialog 无边框对话框",
        "Dialog",
        "真实无边框 Dialog 界面，包含标题栏、正文与确认/取消按钮。",
        "Real frameless Dialog with title bar, content and OK/Cancel buttons.",
        builder,
        size=(520, 260),
        max_width=640,
        wait_ms=260,
    )


def _preview_message_dialog_real(parent=None):
    from fluentkit import MessageDialog

    def builder():
        dlg = MessageDialog(
            _L("确认操作", "Confirm Action"),
            _L("此操作将更新当前文档配置，是否继续？", "This will update the current document configuration. Continue?"),
            None,
        )
        dlg.yesButton.setText(_L("确定", "OK"))
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "MessageDialog 消息对话框",
        "MessageDialog",
        "真实 MessageDialog 界面，展示标题、正文与确定/取消按钮。",
        "Real MessageDialog with title, body and OK/Cancel buttons.",
        builder,
        size=(520, 260),
        max_width=640,
        wait_ms=260,
    )


def _preview_message_box_base_real(parent=None):
    from fluentkit import LineEdit, MessageBoxBase, SubtitleLabel

    class _ShotMessageBox(MessageBoxBase):
        def __init__(self, p=None):
            super().__init__(p)
            self.viewLayout.addWidget(SubtitleLabel(_L("打开 URL", "Open URL"), self))
            self.urlLineEdit = LineEdit(self)
            self.urlLineEdit.setPlaceholderText(_L("输入文件、流或播放列表 URL", "Enter a file, stream or playlist URL"))
            self.urlLineEdit.setClearButtonEnabled(True)
            self.viewLayout.addWidget(self.urlLineEdit)
            self.yesButton.setText(_L("打开", "Open"))
            self.cancelButton.setText(_L("取消", "Cancel"))
            self.widget.setMinimumWidth(360)

    def builder():
        dlg = _ShotMessageBox()
        dlg.urlLineEdit.setText("https://example.com/stream.m3u8")
        return dlg

    return _capture_page(
        parent,
        "MessageBoxBase 自定义对话框基类",
        "MessageBoxBase",
        "基于 MessageBoxBase 的真实自定义对话框，展示表单内容与操作按钮。",
        "Real custom dialog built on MessageBoxBase with form content and actions.",
        builder,
        size=(480, 280),
        max_width=640,
        wait_ms=300,
    )


def _preview_mask_dialog_base_real(parent=None):
    from fluentkit import BodyLabel, MaskDialogBase, PrimaryPushButton, PushButton, StrongBodyLabel

    class _ShotMaskDialog(MaskDialogBase):
        def __init__(self, p=None):
            super().__init__(p)
            self.widget.setFixedSize(400, 190)
            wl = QVBoxLayout(self.widget)
            wl.setContentsMargins(22, 20, 22, 18)
            wl.setSpacing(10)
            wl.addWidget(StrongBodyLabel(_L("遮罩对话框内容", "Masked Dialog Content"), self.widget))
            body = BodyLabel(_L("半透明遮罩覆盖内容，中心面板支持标题、表单与操作按钮。", "Translucent mask dims the content while the centered panel hosts title, form and actions."), self.widget)
            body.setWordWrap(True)
            wl.addWidget(body)
            wl.addStretch(1)
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(PushButton(_L("取消", "Cancel"), self.widget))
            row.addWidget(PrimaryPushButton(_L("确定", "OK"), self.widget))
            wl.addLayout(row)

    def builder():
        return _ShotMaskDialog()

    return _capture_page(
        parent,
        "MaskDialogBase 遮罩对话框基类",
        "MaskDialogBase",
        "真实遮罩对话框界面，展示半透明遮罩、圆角中心面板与按钮。",
        "Real masked dialog showing translucent mask, rounded panel and buttons.",
        builder,
        size=(640, 360),
        max_width=680,
        wait_ms=320,
    )


def _preview_folder_list_dialog_real(parent=None):
    from fluentkit import FolderListDialog

    def builder():
        dlg = FolderListDialog(
            [r"C:\Projects\warehouse", r"D:\Datasets\pointcloud"],
            _L("文件夹列表", "Folder List"),
            _L("管理需要扫描或监视的本地文件夹。", "Manage local folders to scan or watch."),
            None,
        )
        dlg.completeButton.setText(_L("完成", "Done"))
        return dlg

    return _capture_page(
        parent,
        "FolderListDialog 文件夹列表对话框",
        "FolderListDialog",
        "真实 FolderListDialog 界面，展示文件夹卡片、添加区域与完成按钮。",
        "Real FolderListDialog with folder cards, add area and Done button.",
        builder,
        size=(760, 480),
        max_width=680,
        wait_ms=320,
    )


def _preview_color_dialog_real(parent=None):
    from fluentkit import ColorDialog

    def builder():
        dlg = ColorDialog(QColor("#009faa"), _L("选择颜色", "Choose Color"), None)
        dlg.yesButton.setText(_L("确定", "OK"))
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "ColorDialog 颜色选择对话框",
        "ColorDialog",
        "真实 ColorDialog 界面，展示色板、色相/透明度滑条、数值输入与确认按钮。",
        "Real ColorDialog with palette, hue/alpha sliders, numeric inputs and buttons.",
        builder,
        size=(760, 620),
        max_width=620,
        wait_ms=340,
    )


def _preview_flyout_dialog_real(parent=None):
    from fluentkit import FluentIcon, FlyoutDialog

    def builder():
        return FlyoutDialog(
            title=_L("批量导出完成", "Batch Export Complete"),
            content=_L("已将 12 个项目导出到目标目录，可在文件管理器中查看。", "Exported 12 items to the target folder; open File Manager to review."),
            icon=FluentIcon.ACCEPT,
            parent=None,
            yesText=_L("确定", "OK"),
            cancelText=_L("取消", "Cancel"),
        )

    return _capture_page(
        parent,
        "FlyoutDialog 浮出对话框",
        "FlyoutDialog",
        "真实 FlyoutDialog 界面，展示遮罩、图标、标题、正文与操作按钮。",
        "Real FlyoutDialog with mask, icon, title, content and action buttons.",
        builder,
        size=(560, 320),
        max_width=680,
        wait_ms=320,
    )


def _preview_top_navigation_dialog_real(parent=None):
    from fluentkit import FluentIcon, SimpleCardWidget, SubtitleLabel, TopNavigationDialog

    def builder():
        dlg = TopNavigationDialog(
            title=_L("导入设置", "Import Settings"),
            parent=None,
            yesText=_L("确定", "OK"),
            cancelText=_L("取消", "Cancel"),
        )
        for key, nav_zh, nav_en, icon, t_zh, t_en in (
            ("source", "来源", "Source", FluentIcon.FOLDER, "选择数据来源", "Choose Data Source"),
            ("options", "选项", "Options", FluentIcon.SETTING, "导入选项", "Import Options"),
            ("preview", "预览", "Preview", FluentIcon.VIEW, "导入预览", "Import Preview"),
        ):
            page = SimpleCardWidget(dlg)
            page.setObjectName(_shot_page_name("DialogPage"))
            pl = QVBoxLayout(page)
            pl.setContentsMargins(20, 16, 20, 16)
            pl.addWidget(SubtitleLabel(_L(t_zh, t_en), page))
            pl.addStretch(1)
            dlg.addSubInterface(page, icon, _L(nav_zh, nav_en))
        return dlg

    return _capture_page(
        parent,
        "TopNavigationDialog 顶部导航对话框",
        "TopNavigationDialog",
        "真实 TopNavigationDialog 界面，展示顶部导航栏切换页签与底部按钮。",
        "Real TopNavigationDialog with top navigation tabs and bottom actions.",
        builder,
        size=(700, 460),
        max_width=740,
        wait_ms=340,
    )


def _preview_indeterminate_progress_ring_dialog_real(parent=None):
    from fluentkit import IndeterminateProgressRingDialog

    def builder():
        dlg = IndeterminateProgressRingDialog(
            title=_L("正在加载模型", "Loading Model"),
            content=_L("正在读取点云数据并构建缓存，请稍候…", "Reading point cloud data and building cache, please wait…"),
        )
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "IndeterminateProgressRingDialog 进度等待对话框",
        "IndeterminateProgressRingDialog",
        "真实等待对话框界面，展示环形进度动画、标题、说明与取消按钮。",
        "Real waiting dialog with indeterminate ring, title, message and Cancel button.",
        builder,
        size=(500, 260),
        max_width=680,
        wait_ms=320,
    )


def _preview_shortcut_dialog_real(parent=None):
    from fluentkit import ShortcutDialog

    def builder():
        dlg = ShortcutDialog(
            title=_L("设置快捷键", "Set Shortcut"),
            content=_L("按下要绑定的按键组合。", "Press the key combination you want to assign."),
            shortcut="Ctrl+K",
        )
        dlg.yesButton.setText(_L("确定", "OK"))
        dlg.cancelButton.setText(_L("取消", "Cancel"))
        return dlg

    return _capture_page(
        parent,
        "ShortcutDialog 快捷键对话框",
        "ShortcutDialog",
        "真实快捷键设置对话框，展示快捷键录入控件与确认/取消按钮。",
        "Real shortcut dialog with shortcut picker and OK/Cancel buttons.",
        builder,
        size=(500, 280),
        max_width=680,
        wait_ms=300,
    )


def _capture_tooltip_pm(text: str, parent=None):
    from fluentkit import ToolTip

    tip = ToolTip(text, parent)
    tip.setDuration(-1)
    tip.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    tip.show()
    _wait_ui(80)
    tip.adjustSize()
    _wait_ui(60)
    pm = tip.grab()
    try:
        tip.hide()
        tip.deleteLater()
    except Exception:
        pass
    return _normalize_pm(pm)


def _tooltip_row_page(parent, title_zh, title_en, desc_zh, desc_en, tip_text_zh, tip_text_en, *, target_zh="悬停目标按钮", target_en="Hover Target Button"):
    from fluentkit import CaptionLabel, PushButton

    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    row = QHBoxLayout()
    row.setSpacing(16)
    row.addWidget(PushButton(_L(target_zh, target_en), outer))
    tip_pm = _capture_tooltip_pm(_L(tip_text_zh, tip_text_en), outer)
    if tip_pm is not None and not tip_pm.isNull():
        label = _pm_label(outer, tip_pm, scale=1.1)
        row.addWidget(label)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("实际渲染的悬浮提示气泡", "Rendered hover tooltip bubble"), outer))
    return outer


def _preview_tool_tip_real(parent=None):
    return _tooltip_row_page(
        parent,
        "ToolTip 悬浮提示",
        "ToolTip",
        "真实 ToolTip 悬浮提示气泡，展示文本、圆角容器与阴影。",
        "Real ToolTip bubble showing text, rounded container and shadow.",
        "这是一条 Fluent ToolTip 悬浮提示",
        "This is a Fluent ToolTip hover hint",
    )


def _preview_tool_tip_filter_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, PushButton

    outer, lay = _page(
        "ToolTipFilter 提示过滤器",
        "ToolTipFilter",
        "为任意控件安装 ToolTipFilter 后，悬停时显示真实 Fluent 提示气泡。",
        "Installs ToolTipFilter so controls show a real Fluent tooltip on hover.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(14)
    btn = PushButton(_L("安装 ToolTipFilter 的按钮", "Button with ToolTipFilter"), outer)
    btn.setToolTip(_L("这是一个 Fluent ToolTip", "This is a Fluent ToolTip"))
    lbl = BodyLabel(_L("安装 ToolTipFilter 的标签（500ms）", "Label with ToolTipFilter (500ms)"), outer)
    lbl.setToolTip(_L("Label 同样支持 ToolTipFilter", "Labels also support ToolTipFilter"))
    row.addWidget(btn)
    row.addWidget(lbl)
    row.addStretch(1)
    lay.addLayout(row)
    tip_pm = _capture_tooltip_pm(_L("这是一个 Fluent ToolTip", "This is a Fluent ToolTip"), outer)
    if tip_pm is not None and not tip_pm.isNull():
        lay.addWidget(_pm_label(outer, tip_pm, max_width=420), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("悬停触发后显示的真实提示气泡", "Real tooltip bubble shown after hover"), outer))
    return outer


def _preview_acrylic_tool_tip_filter_real(parent=None):
    from fluentkit import CaptionLabel, PushButton

    outer, lay = _page(
        "AcrylicToolTipFilter 亚克力提示过滤器",
        "AcrylicToolTipFilter",
        "使用亚克力模糊背景的悬浮提示过滤器，展示真实提示气泡。",
        "Tooltip filter backed by a blurred acrylic surface, shown with its real bubble.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(14)
    for zh, en in (("顶部提示", "Top tip"), ("底部提示", "Bottom tip"), ("右侧提示", "Right tip")):
        btn = PushButton(_L(zh, en), outer)
        btn.setToolTip(_L(zh, en) + " · AcrylicToolTip")
        row.addWidget(btn)
    row.addStretch(1)
    lay.addLayout(row)
    tip_pm = _capture_acoustic_tooltip_pm(_L("亚克力悬浮提示 · AcrylicToolTip", "Acrylic tooltip · AcrylicToolTip"))
    if tip_pm is not None and not tip_pm.isNull():
        lay.addWidget(_pm_label(outer, tip_pm, max_width=420), 0, Qt.AlignmentFlag.AlignLeft)
    else:
        fallback = _capture_tooltip_pm(_L("亚克力悬浮提示 · AcrylicToolTip", "Acrylic tooltip · AcrylicToolTip"), outer)
        if fallback is not None and not fallback.isNull():
            lay.addWidget(_pm_label(outer, fallback, max_width=420), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("亚克力材质提示气泡", "Acrylic material tooltip bubble"), outer))
    return outer


def _capture_acoustic_tooltip_pm(text: str):
    try:
        from fluentkit import FluentWidget, setTheme
        from fluentkit.components.material import AcrylicToolTip
    except Exception:
        return None
    try:
        host = FluentWidget()
        host.resize(420, 220)
        tip = AcrylicToolTip(text, host)
        tip.setDuration(-1)
        tip.move(30, 60)
        host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        host.show()
        _wait_ui(60)
        tip.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        tip.show()
        tip.adjustSize()
        _wait_ui(100)
        pm = tip.grab()
        tip.hide()
        host.hide()
        tip.deleteLater()
        host.deleteLater()
        return _normalize_pm(pm)
    except Exception:
        return None


def _preview_state_tool_tip_real(parent=None):
    from fluentkit import StateToolTip

    def builder():
        return StateToolTip(_L("正在训练模型", "Training model"), _L("请耐心等待", "Please wait"))

    return _capture_page(
        parent,
        "StateToolTip 状态提示条",
        "StateToolTip",
        "真实 StateToolTip 界面，展示状态图标、标题、内容与关闭按钮。",
        "Real StateToolTip with status icon, title, content and close button.",
        builder,
        size=(340, 120),
        max_width=440,
        wait_ms=200,
        scale=1.25,
    )


def _preview_flyout_real(parent=None):
    from fluentkit import CaptionLabel, Flyout, InfoBarIcon, PushButton

    outer, lay = _page(
        "Flyout 轻量浮出面板",
        "Flyout",
        "真实打开的 Flyout 浮出面板，展示状态图标、标题与内容。",
        "Real opened Flyout panel showing status icon, title and content.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(16)
    btn = PushButton(_L("锚点按钮", "Anchor Button"), outer)
    row.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)

    host = QWidget()
    host.resize(520, 220)
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    host.show()
    _wait_ui(60)
    target = PushButton(_L("锚点按钮", "Anchor Button"), host)
    target.move(30, 30)
    target.show()
    _wait_ui(40)
    flyout = None
    try:
        flyout = Flyout.create(
            icon=InfoBarIcon.SUCCESS,
            title=_L("课程 3", "Lesson 3"),
            content=_L("保持节奏，继续完成当前步骤。", "Keep the rhythm and continue with the current step."),
            target=target,
            parent=host,
        )
        _wait_ui(340)
        pm = flyout.grab()
        row.addWidget(_pm_label(outer, pm, max_width=420), 0, Qt.AlignmentFlag.AlignVCenter)
    except Exception:
        pass
    finally:
        for obj in (flyout, host):
            try:
                if obj is not None:
                    obj.close()
                    obj.deleteLater()
            except Exception:
                pass
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("实际弹出的 Flyout 面板", "Actually popped-up Flyout panel"), outer))
    return outer


def _preview_teaching_tip_real(parent=None):
    from fluentkit import CaptionLabel, InfoBarIcon, PushButton, TeachingTip, TeachingTipTailPosition

    outer, lay = _page(
        "TeachingTip 新手引导气泡",
        "TeachingTip",
        "真实打开的 TeachingTip 气泡，展示图标、标题、内容、关闭按钮与指向小尾巴。",
        "Real opened TeachingTip bubble with icon, title, content, close button and tail.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(16)
    row.addWidget(PushButton(_L("引导目标", "Guide Target"), outer), 0, Qt.AlignmentFlag.AlignVCenter)

    host = QWidget()
    host.resize(640, 300)
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    host.show()
    _wait_ui(60)
    target = PushButton(_L("引导目标", "Guide Target"), host)
    target.move(30, 30)
    target.show()
    _wait_ui(40)
    tip = None
    try:
        tip = TeachingTip.create(
            target=target,
            icon=InfoBarIcon.SUCCESS,
            title=_L("课程 4", "Lesson 4"),
            content=_L("按步骤完成配置后即可进入下一步。", "Finish the configuration step to continue."),
            isClosable=True,
            tailPosition=TeachingTipTailPosition.BOTTOM,
            duration=-1,
            parent=host,
        )
        _wait_ui(360)
        pm = tip.grab()
        row.addWidget(_pm_label(outer, pm, max_width=520), 0, Qt.AlignmentFlag.AlignVCenter)
    except Exception:
        pass
    finally:
        for obj in (tip, host):
            try:
                if obj is not None:
                    obj.close()
                    obj.deleteLater()
            except Exception:
                pass
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("实际弹出的 TeachingTip 气泡", "Actually popped-up TeachingTip bubble"), outer))
    return outer


# ---------------------------------------------------------------------------
# Real opened menus / toasts / command surfaces
# ---------------------------------------------------------------------------

def _grab_menu_pm(menu, *, wait_ms=120):
    pm = None
    try:
        menu.ensurePolished()
        menu.adjustSize()
        menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        menu.show()
        _wait_ui(wait_ms)
        menu.adjustSize()
        _wait_ui(40)
        pm = menu.grab()
        menu.hide()
    except Exception:
        pm = None
    try:
        menu.close()
        menu.deleteLater()
    except Exception:
        pass
    return _normalize_pm(pm)


def _menu_shot_page(parent, title_zh, title_en, desc_zh, desc_en, factory, *, max_width=420):
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    menu = factory(outer)
    pm = _grab_menu_pm(menu)
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=max_width), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addStretch(1)
    return outer


def _preview_round_menu_real(parent=None):
    from fluentkit import Action, FluentIcon, RoundMenu

    def factory(container):
        menu = RoundMenu(_L("编辑", "Edit"), container)
        menu.addAction(Action(FluentIcon.COPY, _L("复制", "Copy"), shortcut="Ctrl+C"))
        menu.addAction(Action(FluentIcon.CUT, _L("剪切", "Cut"), shortcut="Ctrl+X"))
        menu.addAction(Action(FluentIcon.PASTE, _L("粘贴", "Paste"), shortcut="Ctrl+V"))
        sub = RoundMenu(_L("添加到", "Add to"), menu)
        sub.setIcon(FluentIcon.ADD)
        sub.addAction(Action(FluentIcon.MUSIC, _L("音乐", "Music")))
        sub.addAction(Action(FluentIcon.VIDEO, _L("视频", "Video")))
        menu.addMenu(sub)
        menu.addSeparator()
        menu.addAction(Action(FluentIcon.SETTING, _L("设置", "Settings"), shortcut="Ctrl+,"))
        return menu

    return _menu_shot_page(
        parent,
        "RoundMenu 圆角弹出菜单",
        "RoundMenu",
        "真实 RoundMenu 菜单内容，展示图标、文本、快捷键、子菜单与分隔线。",
        "Real RoundMenu content with icons, labels, shortcuts, submenu and separator.",
        factory,
        max_width=360,
    )


def _preview_checkable_menu_real(parent=None):
    from fluentkit import Action, CheckableMenu, FluentIcon, MenuIndicatorType

    def factory(container):
        menu = CheckableMenu(_L("排序", "Sort"), container, indicatorType=MenuIndicatorType.RADIO)
        a1 = Action(FluentIcon.CALENDAR, _L("修改日期", "Modified date"), checkable=True)
        a1.setChecked(True)
        a2 = Action(FluentIcon.FONT, _L("名称", "Name"), checkable=True)
        menu.addActions([a1, a2])
        menu.addSeparator()
        b1 = Action(FluentIcon.UP, _L("升序", "Ascending"), checkable=True)
        b1.setChecked(True)
        b2 = Action(FluentIcon.DOWN, _L("降序", "Descending"), checkable=True)
        menu.addActions([b1, b2])
        return menu

    return _menu_shot_page(
        parent,
        "CheckableMenu 复选菜单",
        "CheckableMenu",
        "真实 CheckableMenu 菜单内容，展示单选/复选指示器与分组分隔线。",
        "Real CheckableMenu content with checkable indicators and grouped separators.",
        factory,
        max_width=360,
    )


def _preview_system_tray_menu_real(parent=None):
    from fluentkit import Action, FluentIcon, SystemTrayMenu

    def factory(container):
        menu = SystemTrayMenu(_L("托盘", "Tray"), container)
        menu.addAction(Action(FluentIcon.HOME, _L("显示主窗口", "Show Main Window")))
        menu.addAction(Action(FluentIcon.SYNC, _L("立即同步", "Sync Now")))
        menu.addSeparator()
        menu.addAction(Action(FluentIcon.CLOSE, _L("退出", "Exit")))
        return menu

    return _menu_shot_page(
        parent,
        "SystemTrayMenu 托盘菜单",
        "SystemTrayMenu",
        "真实 SystemTrayMenu 菜单内容，展示托盘场景的圆角菜单与操作项。",
        "Real SystemTrayMenu content with rounded tray menu actions.",
        factory,
        max_width=340,
    )


def _preview_acrylic_menu_real(parent=None):
    from fluentkit import Action, FluentIcon
    from fluentkit.components.material import AcrylicMenu

    def factory(container):
        menu = AcrylicMenu(parent=container)
        menu.addAction(Action(FluentIcon.EDIT, _L("重命名", "Rename")))
        menu.addAction(Action(FluentIcon.COPY, _L("复制", "Copy")))
        menu.addAction(Action(FluentIcon.SAVE, _L("保存", "Save")))
        return menu

    return _menu_shot_page(
        parent,
        "AcrylicMenu 亚克力菜单",
        "AcrylicMenu",
        "真实 AcrylicMenu 菜单内容，展示亚克力材质圆角菜单与操作项。",
        "Real AcrylicMenu content with acrylic-material rounded surface and actions.",
        factory,
        max_width=320,
    )


def _localize_edit_actions(menu) -> None:
    for attr, zh, en in (
        ("cutAct", "剪切", "Cut"),
        ("copyAct", "复制", "Copy"),
        ("pasteAct", "粘贴", "Paste"),
        ("cancelAct", "撤销", "Undo"),
        ("selectAllAct", "全选", "Select all"),
    ):
        act = getattr(menu, attr, None)
        if act is not None:
            act.setText(_L(zh, en))


def _edit_menu_page(parent, title_zh, title_en, desc_zh, desc_en, widget_factory, menu_factory, *, max_width=360):
    from fluentkit import CaptionLabel, LineEdit, TextEdit

    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    edit = widget_factory(outer)
    lay.addWidget(edit)
    menu = menu_factory(edit)
    try:
        menu.clear()
        menu.createActions()
        _localize_edit_actions(menu)
        menu.addActions([menu.cutAct, menu.copyAct, menu.pasteAct, menu.cancelAct, menu.selectAllAct])
    except Exception:
        pass
    pm = _grab_menu_pm(menu)
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=max_width), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("输入框右键弹出的真实编辑菜单", "Real edit context menu for the input"), outer))
    return outer


def _preview_acrylic_line_edit_menu_real(parent=None):
    from fluentkit import LineEdit
    from fluentkit.components.material.acrylic_menu import AcrylicLineEditMenu

    def widget_factory(parent_widget):
        edit = LineEdit(parent_widget)
        edit.setText(_L("示例输入文本", "Sample input text"))
        edit.setMinimumWidth(360)
        edit.selectAll()
        return edit

    return _edit_menu_page(
        parent,
        "AcrylicLineEditMenu 亚克力编辑菜单",
        "AcrylicLineEditMenu",
        "单行输入框右键菜单的亚克力材质版本，展示真实菜单内容。",
        "Acrylic-material context menu for line edits, shown with real menu actions.",
        widget_factory,
        lambda edit: AcrylicLineEditMenu(edit),
        max_width=360,
    )


def _preview_text_edit_menu_real(parent=None):
    from fluentkit import TextEdit
    from fluentkit.components.widgets.menu import TextEditMenu

    def widget_factory(parent_widget):
        edit = TextEdit(parent_widget)
        edit.setPlainText(_L("示例文本：选中后右键可打开文本编辑菜单。", "Sample text: select text to open the edit context menu."))
        edit.setMinimumHeight(90)
        edit.selectAll()
        return edit

    return _edit_menu_page(
        parent,
        "TextEditMenu 文本编辑菜单",
        "TextEditMenu",
        "富文本编辑框的剪切、复制、粘贴与全选上下文菜单。",
        "Context menu for rich text editing with cut, copy, paste and select all.",
        widget_factory,
        lambda edit: TextEditMenu(edit),
        max_width=360,
    )


def _completer_menu_page(parent, title_zh, title_en, desc_zh, desc_en, edit_factory, menu_factory, items, *, max_width=340):
    from fluentkit import CaptionLabel, LineEdit

    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    edit = edit_factory(outer)
    lay.addWidget(edit, 0, Qt.AlignmentFlag.AlignLeft)
    menu = menu_factory(edit)
    try:
        menu.setItems(items)
        menu.view.setMinimumWidth(max(240, edit.width()))
        try:
            from fluentkit.components.widgets.menu import MenuAnimationType

            menu.view.adjustSize(edit.mapToGlobal(edit.rect().bottomLeft()), MenuAnimationType.FADE_IN_DROP_DOWN)
        except Exception:
            menu.view.adjustSize()
        menu.adjustSize()
    except Exception:
        pass
    pm = _grab_menu_pm(menu, wait_ms=110)
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=max_width), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("自动补全候选项菜单", "Autocomplete candidate menu"), outer))
    return outer


def _preview_completer_menu_real(parent=None):
    from fluentkit import LineEdit
    from fluentkit.components.widgets.line_edit import CompleterMenu

    def edit_factory(parent_widget):
        edit = LineEdit(parent_widget)
        edit.setPlaceholderText(_L("输入关键词…", "Type a keyword…"))
        edit.setText("Py")
        edit.setFixedWidth(300)
        return edit

    return _completer_menu_page(
        parent,
        "CompleterMenu 自动补全菜单",
        "CompleterMenu",
        "输入框自动补全候选列表菜单，展示真实候选菜单项。",
        "Autocomplete candidate menu for a line edit with real candidate items.",
        edit_factory,
        lambda edit: CompleterMenu(edit),
        ["PySide6", "Python", "PySide6-Fluent-Kit", "PySide6-Fluent-Widgets"],
    )


def _preview_acrylic_completer_menu_real(parent=None):
    from fluentkit import LineEdit
    from fluentkit.components.material.acrylic_menu import AcrylicCompleterMenu

    def edit_factory(parent_widget):
        edit = LineEdit(parent_widget)
        edit.setPlaceholderText(_L("输入关键词…", "Type a keyword…"))
        edit.setText("Py")
        edit.setFixedWidth(300)
        return edit

    return _completer_menu_page(
        parent,
        "AcrylicCompleterMenu 亚克力补全菜单",
        "AcrylicCompleterMenu",
        "输入框自动补全的亚克力候选菜单，展示真实候选菜单项。",
        "Acrylic autocomplete candidate menu for line edits with real items.",
        edit_factory,
        lambda edit: AcrylicCompleterMenu(edit),
        ["PySide6", "Python", "PySide6-Fluent-Kit", "PySide6-Fluent-Widgets"],
    )


def _preview_acrylic_line_edit_base_real(parent=None):
    from fluentkit import LineEdit
    from fluentkit.components.material import AcrylicLineEdit
    from fluentkit.components.material.acrylic_menu import AcrylicLineEditMenu

    outer, lay = _page(
        "AcrylicLineEditBase 亚克力输入框基类",
        "AcrylicLineEditBase",
        "为输入框提供亚克力补全与右键上下文菜单，展示输入框与已弹出的菜单。",
        "Provides acrylic completer and context menus to line edits; shown with its opened menu.",
        parent,
    )
    edit = AcrylicLineEdit(outer)
    edit.setPlaceholderText(_L("AcrylicLineEdit 输入示例", "AcrylicLineEdit sample input"))
    edit.setText("PySide6-Fluent-Kit")
    edit.setMinimumWidth(360)
    edit.selectAll()
    lay.addWidget(edit, 0, Qt.AlignmentFlag.AlignLeft)
    menu = AcrylicLineEditMenu(edit)
    try:
        menu.clear()
        menu.createActions()
        _localize_edit_actions(menu)
        menu.addActions([menu.cutAct, menu.copyAct, menu.pasteAct, menu.cancelAct, menu.selectAllAct])
    except Exception:
        pass
    pm = _grab_menu_pm(menu)
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=360), 0, Qt.AlignmentFlag.AlignLeft)
    return outer


def _menubar_preview(parent, *, single: bool):
    from fluentkit import Action, FluentIcon, MenuBar, MenuBarItem, RoundMenu

    if single:
        outer, lay = _page(
            "MenuBarItem 菜单栏项",
            "MenuBarItem",
            "菜单栏顶级项及其已弹出的关联菜单内容。",
            "Menu bar top-level item with its opened dropdown menu.",
            parent,
        )
        menu = RoundMenu(_L("文件", "File"), outer)
        for icon, zh, en, shortcut in (
            (FluentIcon.ADD, "新建", "New", "Ctrl+N"),
            (FluentIcon.FOLDER, "打开", "Open", "Ctrl+O"),
            (FluentIcon.SAVE, "保存", "Save", "Ctrl+S"),
            (FluentIcon.SHARE, "导出", "Export", ""),
        ):
            act = Action(icon, _L(zh, en))
            if shortcut:
                act.setShortcut(shortcut)
            menu.addAction(act)
        item = MenuBarItem(_L("文件", "File"), menu, outer)
        item.setFixedHeight(34)
        lay.addWidget(item, 0, Qt.AlignmentFlag.AlignLeft)
        pm = _grab_menu_pm(menu)
        if pm is not None and not pm.isNull():
            lay.addWidget(_pm_label(outer, pm, max_width=360), 0, Qt.AlignmentFlag.AlignLeft)
        lay.addStretch(1)
        return outer

    outer, lay = _page(
        "MenuBar 菜单栏",
        "MenuBar",
        "水平菜单栏及其已弹出的菜单内容，展示文件、编辑与视图菜单。",
        "Horizontal menu bar with its opened dropdown showing File, Edit and View menus.",
        parent,
    )
    bar = MenuBar(outer)
    file_menu = bar.addMenu(_L("文件", "File"))
    for icon, zh, en, shortcut in (
        (FluentIcon.ADD, "新建", "New", "Ctrl+N"),
        (FluentIcon.FOLDER, "打开", "Open", "Ctrl+O"),
        (FluentIcon.SAVE, "保存", "Save", "Ctrl+S"),
    ):
        act = Action(icon, _L(zh, en))
        if shortcut:
            act.setShortcut(shortcut)
        file_menu.addAction(act)
    edit_menu = bar.addMenu(_L("编辑", "Edit"), FluentIcon.EDIT)
    edit_menu.addAction(Action(FluentIcon.COPY, _L("复制", "Copy"), shortcut="Ctrl+C"))
    edit_menu.addAction(Action(FluentIcon.PASTE, _L("粘贴", "Paste"), shortcut="Ctrl+V"))
    view_menu = bar.addMenu(_L("视图", "View"))
    view_menu.addAction(Action(FluentIcon.VIEW, _L("概览", "Overview")))
    lay.addWidget(bar, 0, Qt.AlignmentFlag.AlignLeft)
    pm = _grab_menu_pm(file_menu)
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=360), 0, Qt.AlignmentFlag.AlignLeft)
    lay.addStretch(1)
    return outer


def _preview_menu_bar_real(parent=None):
    return _menubar_preview(parent, single=False)


def _preview_menu_bar_item_real(parent=None):
    return _menubar_preview(parent, single=True)


def _preview_command_palette_real(parent=None):
    from fluentkit import Action, CommandManager, CommandPalette, FluentIcon

    def builder():
        mgr = CommandManager()
        keep = []
        for key, icon, zh, en, shortcut in (
            ("file.new", FluentIcon.ADD, "新建工程", "New Project", "Ctrl+N"),
            ("file.open", FluentIcon.FOLDER, "打开文件", "Open File", "Ctrl+O"),
            ("view.fit", FluentIcon.ZOOM_IN, "适配三维视角", "Fit 3D View", "F"),
            ("theme.toggle", FluentIcon.BRIGHTNESS, "切换深浅主题", "Toggle Theme", "Ctrl+T"),
        ):
            act = Action(icon, _L(zh, en), mgr)
            if shortcut:
                act.setShortcut(shortcut)
            keep.append(act)
            try:
                mgr.registerAction(key, act, group=_L("文件", "File") if key.startswith("file") else _L("视图", "View"))
            except TypeError:
                mgr.registerAction(key, act)
        palette = CommandPalette(mgr, language="en" if is_english() else "zh")
        palette._shotKeepAlive = (mgr, keep)
        palette.resize(560, 380)
        return palette

    return _capture_page(
        parent,
        "CommandPalette 命令面板",
        "CommandPalette",
        "真实命令面板界面，展示搜索框与可执行命令结果列表。",
        "Real command palette with search box and executable command results.",
        builder,
        size=(560, 400),
        max_width=620,
        wait_ms=260,
    )


def _preview_command_manager_real(parent=None):
    from fluentkit import (
        Action,
        CaptionLabel,
        CardWidget,
        CommandBar,
        CommandManager,
        FluentIcon,
        StrongBodyLabel,
        Tag,
    )

    outer, lay = _page(
        "CommandManager 命令管理器",
        "CommandManager",
        "集中注册、绑定与执行 QAction 命令，统一维护分组、快捷键与最近命令。",
        "Registers, binds and executes QAction commands with groups, shortcuts and recent history.",
        parent,
    )
    mgr = CommandManager(outer)
    commands = (
        ("file.new", FluentIcon.ADD, "新建工程", "New Project", "文件", "File", "Ctrl+N"),
        ("file.save", FluentIcon.SAVE, "保存", "Save", "文件", "File", "Ctrl+S"),
        ("view.fit", FluentIcon.ZOOM_IN, "适配三维视角", "Fit 3D View", "视图", "View", "F"),
        ("theme.toggle", FluentIcon.BRIGHTNESS, "切换深浅主题", "Toggle Theme", "外观", "Appearance", "Ctrl+T"),
    )
    bar = CommandBar(outer)
    bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    action_list = []
    for cid, icon, zh, en, g_zh, g_en, shortcut in commands:
        act = Action(icon, _L(zh, en))
        if shortcut:
            act.setShortcut(shortcut)
        try:
            mgr.registerAction(cid, act, group=_L(g_zh, g_en), keywords=[cid])
        except TypeError:
            mgr.registerAction(cid, act)
        action_list.append((act, zh, en, g_zh, g_en, shortcut))
        bar.addAction(act)
    lay.addWidget(bar)

    status = CaptionLabel(_L("最近执行：适配三维视角 (view.fit)", "Last executed: Fit 3D View (view.fit)"), outer)
    try:
        mgr.execute("view.fit")
    except Exception:
        pass
    lay.addWidget(status)

    table = CardWidget(outer)
    tl = QVBoxLayout(table)
    tl.setContentsMargins(16, 12, 16, 12)
    tl.setSpacing(8)
    tl.addWidget(StrongBodyLabel(_L("已注册命令", "Registered Commands"), table))
    for act, zh, en, g_zh, g_en, shortcut in action_list:
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(Tag(_L(g_zh, g_en), parent=table))
        row.addWidget(StrongBodyLabel(_L(zh, en), table))
        row.addStretch(1)
        if shortcut:
            row.addWidget(CaptionLabel(shortcut, table))
        tl.addLayout(row)
    lay.addWidget(table)
    lay.addStretch(1)
    outer.commandManager = mgr
    return outer


def _preview_command_bar_real(parent=None):
    from fluentkit import Action, CaptionLabel, CardWidget, CommandBar, FluentIcon, StrongBodyLabel

    outer, lay = _page(
        "CommandBar 命令栏",
        "CommandBar",
        "共享 QAction 的水平命令栏，展示图标与文字、分隔符与溢出菜单入口。",
        "Horizontal command bar sharing QActions with icon+text buttons, separators and overflow.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(150)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(18, 16, 18, 16)
    sl.setSpacing(10)
    bar = CommandBar(stage)
    try:
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    except Exception:
        pass
    status = CaptionLabel(_L("最近执行：保存 (Ctrl+S)", "Last executed: Save (Ctrl+S)"), stage)
    for icon, zh, en, key in (
        (FluentIcon.ADD, "新建", "New", "new"),
        (FluentIcon.SAVE, "保存", "Save", "save"),
        (FluentIcon.SYNC, "刷新", "Refresh", "refresh"),
    ):
        bar.addAction(Action(icon, _L(zh, en), triggered=lambda _c=False, kzh=zh, ken=en: status.setText(_L(f"最近执行：{kzh}", f"Last executed: {ken}"))))
    bar.addSeparator()
    for icon, zh, en, key in (
        (FluentIcon.EDIT, "重命名", "Rename", "rename"),
        (FluentIcon.DELETE, "删除", "Delete", "delete"),
    ):
        bar.addAction(Action(icon, _L(zh, en), triggered=lambda _c=False, kzh=zh, ken=en: status.setText(_L(f"最近执行：{kzh}", f"Last executed: {ken}"))))
    bar.addHiddenAction(Action(FluentIcon.SETTING, _L("高级设置", "Advanced Settings")))
    bar.addHiddenAction(Action(FluentIcon.INFO, _L("关于", "About")))
    status.setText(_L("最近执行：保存 (Ctrl+S)", "Last executed: Save (Ctrl+S)"))
    stage.setMinimumWidth(860)
    sl.addWidget(bar)
    sl.addWidget(status)
    sl.addStretch(1)
    lay.addWidget(stage, 1)
    lay.addWidget(CaptionLabel(_L("命令栏包含 5 个命令与 2 个溢出命令", "Command bar with 5 commands and 2 overflow commands"), outer))
    lay.addStretch(1)
    outer.commandBar = bar
    return outer


def _preview_command_bar_view_real(parent=None):
    from fluentkit import Action, CaptionLabel, CommandBarView, FluentIcon

    outer, lay = _page(
        "CommandBarView 悬浮命令栏",
        "CommandBarView",
        "真实悬浮命令栏视图，展示图标按钮、分隔与更多操作菜单入口。",
        "Real floating command bar view with icon buttons, separators and overflow entry.",
        parent,
    )
    view = CommandBarView(outer)
    try:
        view.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    except Exception:
        pass
    for icon, zh, en in (
        (FluentIcon.SHARE, "分享", "Share"),
        (FluentIcon.SAVE, "保存", "Save"),
        (FluentIcon.HEART, "收藏", "Favorite"),
        (FluentIcon.PRINT, "打印", "Print"),
        (FluentIcon.DELETE, "删除", "Delete"),
    ):
        view.addAction(Action(icon, _L(zh, en)))
    view.addHiddenAction(Action(FluentIcon.SETTING, _L("设置", "Settings"), shortcut="Ctrl+S"))
    view.addHiddenAction(Action(FluentIcon.INFO, _L("关于", "About")))
    try:
        view.resizeToSuitableWidth()
    except Exception:
        pass
    view.setMinimumHeight(52)
    lay.addWidget(view, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("悬浮命令栏包含 5 个操作与 2 个溢出操作", "Floating command bar with 5 actions and 2 overflow actions"), outer))
    lay.addStretch(1)
    return outer


def _embedded_control_page(parent, title_zh, title_en, desc_zh, desc_en, builder, *, min_width=420, max_width=520):
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    widget = builder(outer)
    if widget is not None:
        try:
            widget.setObjectName(_shot_page_name("Embedded"))
        except Exception:
            pass
        if min_width:
            try:
                widget.setMinimumWidth(min_width)
            except Exception:
                pass
        if max_width:
            try:
                widget.setMaximumWidth(max_width)
            except Exception:
                pass
        lay.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addStretch(1)
    return outer


def _preview_toast_real(parent=None):
    from fluentkit import InfoBarIcon, Toast

    def builder(host):
        return Toast(
            _L("文件校验完成", "File check complete"),
            _L("共 12 个文件已同步到工作区", "12 files synced to the workspace"),
            icon=InfoBarIcon.SUCCESS,
            duration=-1,
            parent=host,
        )

    return _embedded_control_page(
        parent,
        "Toast 吐司通知",
        "Toast",
        "真实 Toast 通知界面，展示图标、标题、内容与关闭按钮。",
        "Real Toast notification with icon, title, content and close button.",
        builder,
    )


def _preview_progress_toast_real(parent=None):
    from fluentkit import InfoBarIcon, ProgressToast

    def builder(host):
        toast = ProgressToast(
            _L("正在导出项目", "Exporting Project"),
            _L("已写入 8 / 12 个文件", "8 / 12 files written"),
            icon=InfoBarIcon.INFORMATION,
            duration=-1,
            parent=host,
        )
        toast.setValue(64)
        return toast

    return _embedded_control_page(
        parent,
        "ProgressToast 进度吐司",
        "ProgressToast",
        "真实 ProgressToast 界面，展示标题、说明、进度条与百分比。",
        "Real ProgressToast with title, message, progress bar and percentage.",
        builder,
    )


def _preview_indeterminate_progress_toast_real(parent=None):
    from fluentkit import IndeterminateProgressToast, InfoBarIcon

    def builder(host):
        return IndeterminateProgressToast(
            _L("正在同步数据", "Syncing Data"),
            _L("请稍候，正在处理待同步项目", "Please wait while pending items are processed"),
            icon=InfoBarIcon.INFORMATION,
            duration=-1,
            parent=host,
        )

    return _embedded_control_page(
        parent,
        "IndeterminateProgressToast 不确定进度吐司",
        "IndeterminateProgressToast",
        "真实不确定进度吐司界面，展示标题、说明与循环进度条。",
        "Real indeterminate progress toast with title, message and animated bar.",
        builder,
    )


def _preview_progress_info_bar_real(parent=None):
    from fluentkit import InfoBarIcon, InfoBarPosition, ProgressInfoBar

    def builder(host):
        bar = ProgressInfoBar(
            InfoBarIcon.INFORMATION,
            _L("文件校验", "File Verification"),
            _L("已校验 64%，共 12 个文件", "Verified 64% of 12 files"),
            orient=Qt.Orientation.Horizontal,
            duration=-1,
            position=InfoBarPosition.NONE,
            parent=host,
        )
        bar.setValue(64)
        return bar

    return _embedded_control_page(
        parent,
        "ProgressInfoBar 进度信息条",
        "ProgressInfoBar",
        "真实进度信息条，展示图标、标题、说明、进度条与关闭按钮。",
        "Real progress info bar with icon, title, message, progress bar and close button.",
        builder,
    )


def _preview_round_progress_info_bar_real(parent=None):
    from fluentkit import InfoBarIcon, InfoBarPosition, RoundProgressInfoBar

    def builder(host):
        bar = RoundProgressInfoBar(
            InfoBarIcon.INFORMATION,
            _L("正在校验模型", "Validating Model"),
            _L("当前进度 52%", "Current progress 52%"),
            orient=Qt.Orientation.Horizontal,
            duration=-1,
            position=InfoBarPosition.NONE,
            parent=host,
        )
        bar.setValue(52)
        return bar

    return _embedded_control_page(
        parent,
        "RoundProgressInfoBar 圆形进度信息条",
        "RoundProgressInfoBar",
        "真实圆形进度信息条，展示进度环、标题、说明与关闭按钮。",
        "Real rounded progress info bar with progress ring, title, message and close button.",
        builder,
    )


# ---------------------------------------------------------------------------
# Real command bars / tool panels / tabs / navigation items
# ---------------------------------------------------------------------------

def _bar_status_label(parent):
    from fluentkit import CaptionLabel

    return CaptionLabel(_L("当前命令：保存", "Current command: Save"), parent)


def _preview_command_bar_variant_real(kind: str, parent=None):
    from fluentkit import (
        Action,
        BodyLabel,
        CardWidget,
        FluentIcon,
        MovableCommandBar,
        ResponsiveCommandBar,
        SubtitleLabel,
        VerticalCommandBar,
    )
    from fluentkit.components.widgets.command_bar_views import (
        MovableCommandBarView,
        ResponsiveCommandBarView,
        VerticalCommandBarView,
    )

    titles = {
        "VerticalCommandBar": ("VerticalCommandBar 垂直命令栏", "VerticalCommandBar", "垂直排列的命令按钮栏，适合侧边工具栏。", "Vertically stacked command bar suited to side toolbars."),
        "ResponsiveCommandBar": ("ResponsiveCommandBar 响应式命令栏", "ResponsiveCommandBar", "窄宽度下自动将次要操作收入溢出菜单的命令栏。", "Command bar that overflows secondary actions at narrow widths."),
        "MovableCommandBar": ("MovableCommandBar 可拖拽命令栏", "MovableCommandBar", "支持拖拽排序与固定操作的命令栏。", "Command bar supporting drag reorder and pinned actions."),
        "VerticalCommandBarView": ("VerticalCommandBarView 垂直浮出命令栏", "VerticalCommandBarView", "垂直方向的浮出命令栏视图。", "Vertical floating command bar view."),
        "ResponsiveCommandBarView": ("ResponsiveCommandBarView 响应式浮出命令栏", "ResponsiveCommandBarView", "随宽度自适应并收纳溢出操作的浮出命令栏。", "Responsive floating command bar that collapses overflow actions."),
        "MovableCommandBarView": ("MovableCommandBarView 可拖拽浮出命令栏", "MovableCommandBarView", "支持拖拽排序的浮出命令栏视图。", "Floating command bar view supporting drag reordering."),
    }
    cls_map = {
        "VerticalCommandBar": VerticalCommandBar,
        "ResponsiveCommandBar": ResponsiveCommandBar,
        "MovableCommandBar": MovableCommandBar,
        "VerticalCommandBarView": VerticalCommandBarView,
        "ResponsiveCommandBarView": ResponsiveCommandBarView,
        "MovableCommandBarView": MovableCommandBarView,
    }
    vertical = kind in ("VerticalCommandBar", "VerticalCommandBarView")
    title_zh, title_en, desc_zh, desc_en = titles[kind]
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    stage = CardWidget(outer)
    stage.setMinimumHeight(260 if vertical else 150)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(18, 16, 18, 16)
    sl.setSpacing(10)
    bar = cls_map[kind](stage)
    if hasattr(bar, "setToolButtonStyle"):
        try:
            bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        except Exception:
            pass
    status = _bar_status_label(stage)
    for icon, zh, en, key in (
        (FluentIcon.ADD, "新建", "New", "new"),
        (FluentIcon.EDIT, "编辑", "Edit", "edit"),
        (FluentIcon.SAVE, "保存", "Save", "save"),
        (FluentIcon.SHARE, "分享", "Share", "share"),
        (FluentIcon.DELETE, "删除", "Delete", "delete"),
        (FluentIcon.SETTING, "设置", "Settings", "settings"),
    ):
        act = Action(icon, _L(zh, en), triggered=lambda _c=False, kzh=zh, ken=en: status.setText(_L(f"当前命令：{kzh}", f"Current command: {ken}")))
        bar.addAction(act)
    try:
        bar.addHiddenAction(Action(FluentIcon.INFO, _L("关于", "About")))
    except Exception:
        pass
    if vertical:
        if hasattr(bar, "resizeToSuitableHeight"):
            try:
                bar.resizeToSuitableHeight()
            except Exception:
                pass
        bar.setMinimumHeight(230)
        bar.setMaximumWidth(96)
        content = CardWidget(stage)
        ccl = QVBoxLayout(content)
        ccl.setContentsMargins(18, 16, 18, 16)
        ccl.setSpacing(8)
        ccl.addWidget(SubtitleLabel(_L("文档工作区", "Document Workspace"), content))
        cbody = BodyLabel(
            _L(
                "垂直命令栏停靠在编辑区左侧，命令按钮自上而下排列并支持溢出菜单。",
                "The vertical command bar docks beside the editor with top-down commands and overflow.",
            ),
            content,
        )
        cbody.setWordWrap(True)
        ccl.addWidget(cbody)
        ccl.addStretch(1)
        hrow = QHBoxLayout()
        hrow.setSpacing(14)
        hrow.addWidget(bar, 0, Qt.AlignmentFlag.AlignTop)
        hrow.addWidget(content, 1)
        sl.addLayout(hrow, 1)
    else:
        if hasattr(bar, "resizeToSuitableWidth"):
            try:
                bar.resizeToSuitableWidth()
            except Exception:
                pass
        sl.addWidget(bar, 0, Qt.AlignmentFlag.AlignLeft)
    sl.addStretch(1)
    lay.addWidget(stage, 1)
    lay.addWidget(status, 0, Qt.AlignmentFlag.AlignLeft)
    outer.commandBar = bar
    outer.statusLabel = status
    return outer


def _preview_vertical_command_bar_real(parent=None):
    return _preview_command_bar_variant_real("VerticalCommandBar", parent)


def _preview_responsive_command_bar_real(parent=None):
    return _preview_command_bar_variant_real("ResponsiveCommandBar", parent)


def _preview_movable_command_bar_real(parent=None):
    return _preview_command_bar_variant_real("MovableCommandBar", parent)


def _preview_vertical_command_bar_view_real(parent=None):
    return _preview_command_bar_variant_real("VerticalCommandBarView", parent)


def _preview_responsive_command_bar_view_real(parent=None):
    return _preview_command_bar_variant_real("ResponsiveCommandBarView", parent)


def _preview_movable_command_bar_view_real(parent=None):
    return _preview_command_bar_variant_real("MovableCommandBarView", parent)


def _preview_tool_panel_variant_real(kind: str, parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        DrawIcon,
        FluentIcon,
        SubtitleLabel,
        VerticalToolPanel,
    )
    from fluentkit.components.widgets.tool_panel_views import (
        HorizontalToolPanelView,
        ResponsiveToolPanelView,
        ScrollableToolPanelView,
        VerticalToolPanelView,
    )

    titles = {
        "VerticalToolPanel": ("VerticalToolPanel 垂直工具面板", "VerticalToolPanel", "垂直排列的绘图与编辑工具按钮面板。", "Vertical panel of drawing and editing tool buttons."),
        "VerticalToolPanelView": ("VerticalToolPanelView 垂直工具面板视图", "VerticalToolPanelView", "用于浮出场景的垂直工具面板视图。", "Floating vertical tool panel view."),
        "HorizontalToolPanelView": ("HorizontalToolPanelView 水平工具面板视图", "HorizontalToolPanelView", "水平排列的工具面板视图。", "Horizontal floating tool panel view."),
        "ScrollableToolPanelView": ("ScrollableToolPanelView 可滚动工具面板视图", "ScrollableToolPanelView", "工具项超出可见范围时可滚动的工具面板。", "Scrollable tool panel when tools exceed the visible range."),
        "ResponsiveToolPanelView": ("ResponsiveToolPanelView 响应式工具面板视图", "ResponsiveToolPanelView", "随宽度变化自动折叠多余工具项的工具面板。", "Responsive tool panel collapsing overflowing tools."),
    }
    factories = {
        "VerticalToolPanel": lambda p: VerticalToolPanel(p),
        "VerticalToolPanelView": lambda p: VerticalToolPanelView(p),
        "HorizontalToolPanelView": lambda p: HorizontalToolPanelView(p),
        "ScrollableToolPanelView": lambda p: ScrollableToolPanelView(Qt.Orientation.Horizontal, p),
        "ResponsiveToolPanelView": lambda p: ResponsiveToolPanelView(Qt.Orientation.Horizontal, p),
    }
    vertical = kind in ("VerticalToolPanel", "VerticalToolPanelView")
    title_zh, title_en, desc_zh, desc_en = titles[kind]
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    stage = CardWidget(outer)
    stage.setMinimumHeight(280 if vertical else 170)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(18, 16, 18, 16)
    sl.setSpacing(10)
    panel = factories[kind](stage)
    tools = (
        (DrawIcon.CURSOR, "选择", "Select"),
        (DrawIcon.LINE, "直线", "Line"),
        (DrawIcon.RECTANGLE, "矩形", "Rectangle"),
        (DrawIcon.CIRCLE, "圆形", "Circle"),
        (DrawIcon.POLYGON, "多边形", "Polygon"),
        (FluentIcon.ZOOM_IN, "放大", "Zoom in"),
    )
    for icon, zh, en in tools:
        try:
            panel.addTool({"icon": icon, "tooltip": _L(zh, en), "text": _L(zh, en)})
        except Exception:
            pass
    if vertical:
        if hasattr(panel, "resizeToSuitableHeight"):
            try:
                panel.resizeToSuitableHeight()
            except Exception:
                pass
        panel.setMinimumHeight(250)
        panel.setMinimumWidth(60)
        panel.setMaximumWidth(120)
        content = CardWidget(stage)
        ccl = QVBoxLayout(content)
        ccl.setContentsMargins(18, 16, 18, 16)
        ccl.setSpacing(8)
        ccl.addWidget(SubtitleLabel(_L("绘图工作区", "Drawing Workspace"), content))
        cbody = BodyLabel(
            _L(
                "垂直工具面板停靠在绘图区左侧，提供选择、直线、矩形、圆形与多边形等工具。",
                "The vertical tool panel docks beside the drawing area with select, line, rectangle, circle and polygon tools.",
            ),
            content,
        )
        cbody.setWordWrap(True)
        ccl.addWidget(cbody)
        ccl.addStretch(1)
        hrow = QHBoxLayout()
        hrow.setSpacing(14)
        hrow.addWidget(panel, 0, Qt.AlignmentFlag.AlignTop)
        hrow.addWidget(content, 1)
        sl.addLayout(hrow, 1)
    else:
        if hasattr(panel, "resizeToSuitableWidth"):
            try:
                panel.resizeToSuitableWidth()
            except Exception:
                pass
        elif hasattr(panel, "resizeToSuitableSize"):
            try:
                panel.resizeToSuitableSize()
            except Exception:
                pass
        panel.setMinimumHeight(56)
        sl.addWidget(panel, 0, Qt.AlignmentFlag.AlignLeft)
    sl.addStretch(1)
    lay.addWidget(stage, 1)
    lay.addWidget(CaptionLabel(_L("当前工具：选择", "Current tool: Select"), outer), 0, Qt.AlignmentFlag.AlignLeft)
    outer.toolPanel = panel
    return outer


def _preview_vertical_tool_panel_real(parent=None):
    return _preview_tool_panel_variant_real("VerticalToolPanel", parent)


def _preview_vertical_tool_panel_view_real(parent=None):
    return _preview_tool_panel_variant_real("VerticalToolPanelView", parent)


def _preview_horizontal_tool_panel_view_real(parent=None):
    return _preview_tool_panel_variant_real("HorizontalToolPanelView", parent)


def _preview_scrollable_tool_panel_view_real(parent=None):
    return _preview_tool_panel_variant_real("ScrollableToolPanelView", parent)


def _preview_responsive_tool_panel_view_real(parent=None):
    return _preview_tool_panel_variant_real("ResponsiveToolPanelView", parent)


# ---------------------------------------------------------------------------
# Real navigation items / tabs / flip views
# ---------------------------------------------------------------------------

def _sidebar_stage(parent, width: int = 280, min_height: int = 260):
    from fluentkit import CardWidget

    stage = CardWidget(parent)
    stage.setFixedWidth(width)
    stage.setMinimumHeight(min_height)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(12, 12, 12, 12)
    sl.setSpacing(4)
    return stage, sl


def _stage_with_context(parent, stage, title_zh, title_en, body_zh, body_en):
    from fluentkit import BodyLabel, CardWidget, SubtitleLabel

    content = CardWidget(parent)
    cl = QVBoxLayout(content)
    cl.setContentsMargins(22, 20, 22, 20)
    cl.setSpacing(8)
    cl.addWidget(SubtitleLabel(_L(title_zh, title_en), content))
    body = BodyLabel(_L(body_zh, body_en), content)
    body.setWordWrap(True)
    cl.addWidget(body)
    cl.addStretch(1)
    row = QHBoxLayout()
    row.setSpacing(14)
    row.addWidget(stage, 0)
    row.addWidget(content, 1)
    return row


def _preview_navigation_push_button_real(parent=None):
    from fluentkit import FluentIcon, NavigationPushButton

    outer, lay = _page(
        "NavigationPushButton 侧栏导航按钮",
        "NavigationPushButton",
        "真实侧栏导航按钮，展示图标、文本、选中指示条与悬停背景。",
        "Real sidebar navigation button with icon, label, selection indicator and hover background.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=270, min_height=230)
    for idx, (icon, zh, en) in enumerate(
        (
            (FluentIcon.HOME, "首页", "Home"),
            (FluentIcon.FOLDER, "数据", "Data"),
            (FluentIcon.VIEW, "三维视图", "3D View"),
            (FluentIcon.SETTING, "设置", "Settings"),
        )
    ):
        item = NavigationPushButton(icon, _L(zh, en), True, stage)
        item.setCompacted(False)
        item.setFixedHeight(38)
        item.setFixedWidth(246)
        if idx == 0:
            item.setSelected(True)
        sl.addWidget(item)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "当前位置：首页", "Current: Home", "导航按钮用于在侧栏中切换主页面。", "Navigation buttons switch main pages in the sidebar."))
    lay.addStretch(1)
    return outer


def _preview_navigation_tool_button_real(parent=None):
    from fluentkit import FluentIcon, NavigationToolButton

    outer, lay = _page(
        "NavigationToolButton 导航工具按钮",
        "NavigationToolButton",
        "40×36 图标工具按钮，常用于折叠导航栏与标题栏操作。",
        "40×36 icon tool button used in collapsed navigation and title bar actions.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=76, min_height=230)
    sl.setSpacing(6)
    for icon in (FluentIcon.HOME, FluentIcon.FOLDER, FluentIcon.SETTING, FluentIcon.APPLICATION):
        btn = NavigationToolButton(icon, stage)
        sl.addWidget(btn)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "紧凑导航栏", "Compact Rail", "折叠状态下只显示图标工具按钮。", "Collapsed mode shows only icon tool buttons."))
    lay.addStretch(1)
    return outer


def _preview_navigation_bar_push_button_real(parent=None):
    from fluentkit import FluentIcon, NavigationBarPushButton

    outer, lay = _page(
        "NavigationBarPushButton 导航栏按钮",
        "NavigationBarPushButton",
        "64×58 图标+文字导航按钮，适用于 Microsoft Store 风格导航栏。",
        "64×58 icon-and-label navigation button for Microsoft Store style bars.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=98, min_height=260)
    sl.setSpacing(8)
    for idx, (icon, zh, en) in enumerate(
        (
            (FluentIcon.HOME, "首页", "Home"),
            (FluentIcon.FOLDER, "数据", "Data"),
            (FluentIcon.SETTING, "设置", "Settings"),
        )
    ):
        btn = NavigationBarPushButton(icon, _L(zh, en), True, selectedIcon=None, parent=stage)
        if idx == 0:
            btn.setSelected(True)
        sl.addWidget(btn)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "图标导航栏", "Icon Navigation Bar", "选中项显示指示条与背景高亮。", "The selected item shows an indicator and highlighted surface."))
    lay.addStretch(1)
    return outer


def _preview_navigation_item_header_real(parent=None):
    from fluentkit import FluentIcon, NavigationItemHeader, NavigationPushButton

    outer, lay = _page(
        "NavigationItemHeader 导航分组标题",
        "NavigationItemHeader",
        "导航栏中的只读分组标题，用于区分功能分组。",
        "Read-only group header inside navigation panels.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=280, min_height=260)
    sl.setSpacing(4)
    for header_text, items in (
        (("主导航", "Main"), ((FluentIcon.HOME, "首页", "Home"), (FluentIcon.FOLDER, "数据", "Data"))),
        (("系统", "System"), ((FluentIcon.SETTING, "设置", "Settings"),)),
    ):
        header = NavigationItemHeader(_L(*header_text), stage)
        header.setCompacted(False)
        header.heightAni.stop()
        header.setFixedHeight(30)
        header.setFixedWidth(252)
        sl.addWidget(header)
        for icon, zh, en in items:
            item = NavigationPushButton(icon, _L(zh, en), True, stage)
            item.setCompacted(False)
            item.setFixedHeight(36)
            item.setFixedWidth(252)
            sl.addWidget(item)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "分组导航", "Grouped Navigation", "标题将导航项划分为清晰的功能分区。", "Headers divide navigation items into clear sections."))
    lay.addStretch(1)
    return outer


def _preview_navigation_avatar_widget_real(parent=None):
    from fluentkit import FluentIcon, NavigationAvatarWidget

    outer, lay = _page(
        "NavigationAvatarWidget 导航头像项",
        "NavigationAvatarWidget",
        "展示圆形头像与用户名的导航项，支持折叠为紧凑头像。",
        "Navigation item showing a round avatar and name; collapses to a compact avatar.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=260, min_height=190)
    sl.setSpacing(6)
    for idx, (zh, en, icon) in enumerate((("林晓", "Lin Xiao", FluentIcon.PEOPLE), ("陈远", "Chen Yuan", FluentIcon.FOLDER))):
        av = NavigationAvatarWidget(_L(zh, en), None, stage)
        try:
            av.setAvatar(_sample_pixmap(48, 48, "#009faa" if idx == 0 else "#4055b5"))
        except Exception:
            pass
        av.setCompacted(False)
        av.setFixedHeight(38)
        av.setFixedWidth(236)
        sl.addWidget(av)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "账户列表", "Accounts", "头像导航项通常放置在导航栏底部。", "Avatar items are usually placed at the bottom of navigation panels."))
    lay.addStretch(1)
    return outer


def _preview_navigation_user_card_real(parent=None):
    from fluentkit import FluentIcon, NavigationUserCard

    outer, lay = _page(
        "NavigationUserCard 用户卡片",
        "NavigationUserCard",
        "展开态用户卡片，展示 64px 头像、用户名与副标题。",
        "Expanded user card with 64px avatar, name and subtitle.",
        parent,
    )
    stage, sl = _sidebar_stage(outer, width=270, min_height=170)
    card = NavigationUserCard(stage)
    card.setTitle(_L("林晓", "Lin Xiao"))
    card.setSubtitle(_L("产品设计", "Product Design"))
    try:
        card.setAvatarIcon(FluentIcon.PEOPLE)
    except Exception:
        pass
    card.setCompacted(False)
    _wait_ui(320)
    try:
        card._animationGroup.stop()
        card.avatar.setRadius(32)
        card._textOpacity = 1.0
        card.setFixedSize(246, 80)
        card.update()
    except Exception:
        pass
    sl.addWidget(card)
    sl.addStretch(1)
    lay.addLayout(_stage_with_context(outer, stage, "当前用户", "Current User", "展开后显示用户名与角色副标题。", "Expanded mode shows the user name and role subtitle."))
    lay.addStretch(1)
    return outer


def _preview_pivot_item_real(parent=None):
    from fluentkit import BodyLabel, CardWidget, Pivot, SubtitleLabel

    outer, lay = _page(
        "PivotItem 枢轴项",
        "PivotItem",
        "Pivot 中的单个页签项，选中时显示底部指示条。",
        "Single tab item inside a Pivot, showing a bottom indicator when selected.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(160)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(20, 16, 20, 16)
    sl.setSpacing(12)
    pivot = Pivot(stage)
    for key, zh, en in (("overview", "概览", "Overview"), ("data", "数据", "Data"), ("history", "历史", "History")):
        pivot.addItem(key, _L(zh, en))
    pivot.setCurrentItem("data")
    sl.addWidget(pivot, 0, Qt.AlignmentFlag.AlignLeft)
    sl.addWidget(SubtitleLabel(_L("数据", "Data"), stage))
    body = BodyLabel(_L("Pivot 页签切换当前内容视图，选中项带指示条。", "Pivot tabs switch the active view with an indicator on the selected item."), stage)
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)
    lay.addWidget(stage)
    lay.addStretch(1)
    return outer


def _preview_segmented_item_real(parent=None):
    from fluentkit import BodyLabel, CardWidget, SegmentedWidget, SubtitleLabel

    outer, lay = _page(
        "SegmentedItem 分段项",
        "SegmentedItem",
        "SegmentedWidget 中的分段项，选中时呈现胶囊高亮。",
        "Segment item inside a SegmentedWidget with pill highlight when selected.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(160)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(20, 16, 20, 16)
    sl.setSpacing(12)
    seg = SegmentedWidget(stage)
    for key, zh, en in (("general", "常规", "General"), ("advanced", "高级", "Advanced"), ("about", "关于", "About")):
        seg.addItem(key, _L(zh, en))
    seg.setCurrentItem("advanced")
    sl.addWidget(seg, 0, Qt.AlignmentFlag.AlignLeft)
    sl.addWidget(SubtitleLabel(_L("高级", "Advanced"), stage))
    body = BodyLabel(_L("分段控件用于在少量视图之间快速切换。", "Segmented controls switch between a small set of views."), stage)
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)
    lay.addWidget(stage)
    lay.addStretch(1)
    return outer


def _preview_segmented_tool_item_real(toggle: bool, parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, SubtitleLabel
    from fluentkit.components.navigation.segmented_widget import SegmentedToggleToolWidget, SegmentedToolWidget

    if toggle:
        title_zh, title_en = "SegmentedToggleToolItem 分段切换工具项", "SegmentedToggleToolItem"
        desc_zh, desc_en = "带选中反色图标的分段工具项。", "Segmented tool item with selected icon state inversion."
        cls = SegmentedToggleToolWidget
    else:
        title_zh, title_en = "SegmentedToolItem 分段工具项", "SegmentedToolItem"
        desc_zh, desc_en = "38×33 图标分段项，适合模式切换。", "38×33 icon segment item suited to mode switching."
        cls = SegmentedToolWidget
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    stage = CardWidget(outer)
    stage.setMinimumHeight(150)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(20, 16, 20, 16)
    sl.setSpacing(12)
    widget = cls(stage)
    for key, icon in (("home", FluentIcon.HOME), ("edit", FluentIcon.EDIT), ("save", FluentIcon.SAVE), ("setting", FluentIcon.SETTING)):
        widget.addItem(key, icon)
    widget.setCurrentItem("edit")
    sl.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
    sl.addWidget(SubtitleLabel(_L("编辑模式", "Edit Mode"), stage))
    body = BodyLabel(_L("分段工具项在视图工具栏中切换当前工具。", "Segmented tool items switch the active tool in view toolbars."), stage)
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)
    lay.addWidget(stage)
    lay.addWidget(CaptionLabel(title_en, outer))
    lay.addStretch(1)
    return outer


def _preview_segmented_tool_item(parent=None):
    return _preview_segmented_tool_item_real(False, parent)


def _preview_segmented_toggle_tool_item_real(parent=None):
    return _preview_segmented_tool_item_real(True, parent)


def _preview_top_navigation_bar_real(parent=None):
    from fluentkit import BodyLabel, CardWidget, FluentIcon, SubtitleLabel, TopNavigationBar

    outer, lay = _page(
        "TopNavigationBar 顶部导航栏",
        "TopNavigationBar",
        "真实顶部导航栏，展示带图标与文字的页面入口及选中指示条。",
        "Real top navigation bar with icon+text entries and a selected indicator.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(250)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(16, 12, 16, 16)
    sl.setSpacing(14)
    bar = TopNavigationBar(stage, showReturnButton=False)
    for key, icon, zh, en in (
        ("overview", FluentIcon.HOME, "概览", "Overview"),
        ("data", FluentIcon.FOLDER, "数据管理", "Data Manager"),
        ("view", FluentIcon.VIEW, "三维视图", "3D View"),
        ("settings", FluentIcon.SETTING, "系统设置", "Settings"),
    ):
        bar.addItem(key, icon, _L(zh, en))
    bar.setCurrentItem("data")
    bar.setMinimumWidth(720)
    sl.addWidget(bar)
    sl.addWidget(SubtitleLabel(_L("数据管理", "Data Manager"), stage))
    body = BodyLabel(_L("顶部导航栏在窗口标题栏下方切换主页面。", "The top navigation bar switches main pages below the window title bar."), stage)
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)
    lay.addWidget(stage)
    lay.addStretch(1)
    outer.topNavBar = bar
    return outer


def _preview_tab_widget_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, PrimaryPushButton, StrongBodyLabel, TabWidget

    outer, lay = _page(
        "TabWidget 选项卡容器",
        "TabWidget",
        "真实选项卡容器，展示标签栏与对应内容页。",
        "Real tab container showing the tab bar and the active page content.",
        parent,
    )
    tabs = TabWidget(outer)
    tabs.setMinimumHeight(300)
    for idx, (zh, en, desc_zh, desc_en) in enumerate(
        (
            ("项目", "Project", "查看项目基本信息与负责人。", "Review project details and owners."),
            ("属性", "Properties", "编辑当前文档的属性字段。", "Edit properties for the current document."),
            ("历史", "History", "回看最近的编辑与提交记录。", "Review recent edits and commits."),
        )
    ):
        page = CardWidget(tabs)
        page.setObjectName(_shot_page_name("TabPage"))
        pl = QVBoxLayout(page)
        pl.setContentsMargins(18, 16, 18, 16)
        pl.setSpacing(10)
        pl.addWidget(StrongBodyLabel(_L(zh, en), page))
        body = BodyLabel(_L(desc_zh, desc_en), page)
        body.setWordWrap(True)
        pl.addWidget(body)
        if idx == 1:
            pl.addWidget(PrimaryPushButton(_L("保存更改", "Save Changes"), page), 0, Qt.AlignmentFlag.AlignLeft)
        pl.addStretch(1)
        tabs.addTab(page, _L(zh, en))
    tabs.setCurrentIndex(1)
    lay.addWidget(tabs, 1)
    lay.addWidget(CaptionLabel("TabWidget", outer))
    return outer


def _preview_round_tab_bar_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, RoundTabBar, SubtitleLabel

    outer, lay = _page(
        "RoundTabBar 圆角标签栏",
        "RoundTabBar",
        "真实圆角标签栏，展示标签页、关闭按钮与新建按钮。",
        "Real rounded tab bar with tabs, close buttons and an add button.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(210)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(16, 14, 16, 14)
    sl.setSpacing(14)
    bar = RoundTabBar(stage)
    bar.tabCloseRequested.connect(bar.removeTab)
    bar.tabAddRequested.connect(lambda: bar.addTab(_shot_page_name("tab"), _L("新页面", "New Tab")))
    for zh, en in (("概览", "Overview"), ("数据", "Data"), ("模型", "Model"), ("设置", "Settings")):
        bar.addTab(_shot_page_name("tab"), _L(zh, en))
    bar.setCurrentIndex(2)
    bar.setMinimumWidth(680)
    sl.addWidget(bar)
    sl.addWidget(SubtitleLabel(_L("模型", "Model"), stage))
    body = BodyLabel(_L("圆角标签栏以胶囊样式展示当前激活的页面。", "Round tab bars highlight the active page with a pill surface."), stage)
    body.setWordWrap(True)
    sl.addWidget(body)
    sl.addStretch(1)
    lay.addWidget(stage)
    lay.addWidget(CaptionLabel("RoundTabBar", outer))
    lay.addStretch(1)
    return outer


def _preview_round_tab_widget_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, RoundTabWidget, StrongBodyLabel

    outer, lay = _page(
        "RoundTabWidget 圆角标签页容器",
        "RoundTabWidget",
        "真实圆角标签页容器，展示标签栏与对应的内容页面。",
        "Real rounded tab widget pairing the tab bar with stacked content pages.",
        parent,
    )
    widget = RoundTabWidget(outer, autoClose=True)
    widget.setMinimumHeight(300)
    widget.setMinimumWidth(760)
    for zh, en, desc_zh, desc_en, icon in (
        ("概览", "Overview", "项目总体进度与关键指标。", "Overall project progress and key metrics.", FluentIcon.HOME),
        ("数据", "Data", "表格数据与筛选条件。", "Table data and active filters.", FluentIcon.FOLDER),
        ("设置", "Settings", "主题、密度与快捷键设置。", "Theme, density and shortcut settings.", FluentIcon.SETTING),
    ):
        page = CardWidget(widget)
        page.setObjectName(_shot_page_name("RoundTabPage"))
        pl = QVBoxLayout(page)
        pl.setContentsMargins(20, 16, 20, 16)
        pl.setSpacing(10)
        pl.addWidget(StrongBodyLabel(_L(zh, en), page))
        body = BodyLabel(_L(desc_zh, desc_en), page)
        body.setWordWrap(True)
        pl.addWidget(body)
        pl.addStretch(1)
        widget.addTab(page, _L(zh, en), icon)
    widget.setCurrentIndex(1)
    lay.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel("RoundTabWidget", outer))
    return outer


def _preview_filled_navigation_bar_real(ms: bool, parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, SubtitleLabel

    if ms:
        from fluentkit import FilledMSNavigationBar as BarCls
        title_zh, title_en = "FilledMSNavigationBar 填充图标导航栏", "FilledMSNavigationBar"
    else:
        from fluentkit import FilledNavigationBar as BarCls
        title_zh, title_en = "FilledNavigationBar 填充侧栏导航", "FilledNavigationBar"
    outer, lay = _page(
        title_zh,
        title_en,
        "选中项以强调色实心胶囊填充的导航栏，展示导航项与内容区。",
        "Navigation bar with a solid accent capsule for the selected item, shown beside its content area.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setMinimumHeight(280)
    sl = QHBoxLayout(stage)
    sl.setContentsMargins(14, 14, 14, 14)
    sl.setSpacing(14)
    nav = BarCls(stage)
    nav.setMinimumHeight(250)
    nav.setFixedWidth(200 if not ms else 96)
    for key, icon, zh, en in (
        ("home", FluentIcon.HOME, "概览", "Overview"),
        ("data", FluentIcon.FOLDER, "数据", "Data"),
        ("settings", FluentIcon.SETTING, "设置", "Settings"),
    ):
        nav.addItem(key, icon, _L(zh, en))
    nav.setCurrentItem("home")
    sl.addWidget(nav)
    content = CardWidget(stage)
    cl = QVBoxLayout(content)
    cl.setContentsMargins(20, 18, 20, 18)
    cl.setSpacing(8)
    cl.addWidget(SubtitleLabel(_L("概览", "Overview"), content))
    body = BodyLabel(_L("填充导航栏用于强化当前页面的强调色选中态。", "The filled navigation bar strengthens the accent selection state."), content)
    body.setWordWrap(True)
    cl.addWidget(body)
    cl.addStretch(1)
    sl.addWidget(content, 1)
    lay.addWidget(stage, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(title_en, outer))
    lay.addStretch(1)
    return outer


def _preview_filled_navigation_bar(parent=None):
    return _preview_filled_navigation_bar_real(False, parent)


def _preview_filled_ms_navigation_bar(parent=None):
    return _preview_filled_navigation_bar_real(True, parent)


def _preview_flip_view_real(vertical: bool, parent=None):
    from PySide6.QtCore import QSize
    from fluentkit import CaptionLabel, FlipImageDelegate, FlipView, VerticalFlipView

    if vertical:
        title_zh, title_en = "VerticalFlipView 垂直轮播视图", "VerticalFlipView"
        desc_zh, desc_en = "垂直方向的图片轮播视图，展示多张示例图片与翻页按钮。", "Vertical image carousel with sample images and scroll buttons."
        view = VerticalFlipView()
        view.setFixedSize(300, 300)
    else:
        title_zh, title_en = "FlipImageDelegate 轮播图片委托", "FlipImageDelegate"
        desc_zh, desc_en = "轮播视图的图片绘制委托，展示圆角裁剪与多图轮播。", "Image delegate for carousels showing rounded clipping and multiple images."
        view = FlipView()
        view.setFixedSize(600, 280)
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    view.setItemDelegate(FlipImageDelegate(view))
    view.setItemSize(QSize(420, 220) if not vertical else QSize(240, 150))
    try:
        view.setBorderRadius(8)
    except Exception:
        pass
    images = [_sample_pixmap(420, 220, hue) for hue in ("#009faa", "#4055b5", "#97532e")]
    view.addImages(images)
    try:
        view.setCurrentIndex(1)
    except Exception:
        pass
    lay.addWidget(view, 0, Qt.AlignmentFlag.AlignLeft if not vertical else Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(CaptionLabel(title_en, outer))
    lay.addStretch(1)
    return outer


def _preview_flip_image_delegate_real(parent=None):
    return _preview_flip_view_real(False, parent)


def _preview_vertical_flip_view_real(parent=None):
    return _preview_flip_view_real(True, parent)


# ---------------------------------------------------------------------------
# Real M14 data/workspace & M15/M16 interfaces
# ---------------------------------------------------------------------------

def _preview_interactive_drawing_widget_real(parent=None):
    try:
        import numpy as np
        from fluentkit import InteractiveDrawingWidget
    except Exception:
        return _page(
            "InteractiveDrawingWidget 交互式绘图",
            "InteractiveDrawingWidget",
            "交互式二维绘图画布。",
            "Interactive 2D drawing canvas.",
            parent,
        )[0]

    outer, lay = _page(
        "InteractiveDrawingWidget 交互式二维绘图",
        "InteractiveDrawingWidget",
        "交互式二维绘图画布，展示网格、矩形、圆、折线与多边形图元。",
        "Interactive 2D drawing canvas showing grid, rectangle, circle, polyline and polygon.",
        parent,
    )

    class _ShotInteractiveDrawingWidget(InteractiveDrawingWidget):
        def __init__(self, parent=None):
            super().__init__(parent, grid_size=1200.0, grid_spacing=60.0)
            self._shotReady = False

        def showEvent(self, event):
            super().showEvent(event)
            from PySide6.QtCore import QTimer

            QTimer.singleShot(60, self._shotPopulate)

        def _shotPopulate(self):
            if self._shotReady:
                return
            self._shotReady = True
            try:
                cv = self.canvas
                cs = cv.coordinate_system
                cs._initialized = False
                cs.initialize_view()
                nw = getattr(cv, "native_widget", None)
                w = nw.width() if nw is not None and nw.width() > 10 else 820
                h = nw.height() if nw is not None and nw.height() > 10 else 420
                x0, y0 = w * 0.14, h * 0.72
                self.addRectangle((x0, -y0), (w * 0.22, h * 0.26))
                self.addCircle((w * 0.52, -h * 0.44), min(w, h) * 0.11)
                self.addLine(
                    np.array(
                        [
                            [w * 0.68, -h * 0.74],
                            [w * 0.82, -h * 0.50],
                            [w * 0.90, -h * 0.68],
                        ],
                        dtype=float,
                    )
                )
                self.addPolygon(
                    np.array(
                        [
                            [w * 0.20, -h * 0.22],
                            [w * 0.34, -h * 0.22],
                            [w * 0.27, -h * 0.10],
                        ],
                        dtype=float,
                    )
                )
                if cv.canvas is not None:
                    cv.canvas.update()
                if nw is not None:
                    nw.update()
            except Exception:
                pass

    canvas = _ShotInteractiveDrawingWidget(outer)
    canvas.setMinimumHeight(440)
    lay.addWidget(canvas, 1)

    def _cleanup():
        try:
            canvas.shutdown()
        except Exception:
            pass

    outer.cleanup = _cleanup
    outer.drawingWidget = canvas
    return outer


def _preview_frozen_column_table_view_real(parent=None):
    from PySide6.QtGui import QStandardItem, QStandardItemModel
    from fluentkit import CaptionLabel, CardWidget
    from fluentkit.components.data_workspace import FrozenColumnTableView

    outer, lay = _page(
        "FrozenColumnTableView 冻结列表格",
        "FrozenColumnTableView",
        "左侧冻结固定列、右侧可横向滚动并保持行选择与滚动同步的表格视图。",
        "Table view with frozen left columns and synchronized scrolling and selection.",
        parent,
    )
    view = FrozenColumnTableView(frozenColumnCount=1)
    model = QStandardItemModel(10, 6, view)
    model.setHorizontalHeaderLabels(
        [
            _L("文件名", "File name"),
            _L("类型", "Type"),
            _L("大小 (KB)", "Size (KB)"),
            _L("负责人", "Owner"),
            _L("状态", "Status"),
            _L("修改时间", "Modified"),
        ]
    )
    for r in range(10):
        values = [
            f"asset_{r + 1:03d}.pcd",
            _L("点云", "Point cloud") if r % 2 == 0 else _L("文档", "Document"),
            str(128 + r * 64),
            "vision" if r % 3 == 0 else "qa",
            _L("就绪", "Ready") if r % 4 else _L("处理中", "Processing"),
            f"2026-12-{20 + (r % 9):02d} 14:{10 + r:02d}",
        ]
        for c, text in enumerate(values):
            model.setItem(r, c, QStandardItem(text))
    view.setModel(model)
    view.setMinimumHeight(280)
    view.setMinimumWidth(780)
    lay.addWidget(view, 1)
    lay.addWidget(CaptionLabel(_L("第 1 列冻结 · 共 10 行 6 列示例数据", "Column 1 frozen · 10 rows x 6 sample columns"), outer))
    return outer


def _preview_filter_builder_real(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import (
        FilterBuilder,
        FilterCondition,
        FilterFieldSpec,
        FilterFieldType,
        FilterGroup,
        FilterOperator,
    )

    outer, lay = _page(
        "FilterBuilder 过滤条件构造器",
        "FilterBuilder",
        "按字段类型构建并校验 AND/OR 过滤条件，输出可序列化的过滤表达式。",
        "Builds and validates typed AND/OR filter conditions with serializable output.",
        parent,
    )
    schema = {
        "name": FilterFieldSpec("name", _L("名称", "Name"), FilterFieldType.TEXT),
        "type_label": FilterFieldSpec(
            "type_label",
            _L("类型", "Type"),
            FilterFieldType.ENUM,
            options=tuple(_L(zh, en) for zh, en in (("文件夹", "Folder"), ("配置", "Config"), ("点云", "Point cloud"), ("文档", "Document"), ("图像", "Image"), ("日志", "Log"))),
        ),
        "status": FilterFieldSpec(
            "status",
            _L("状态", "Status"),
            FilterFieldType.ENUM,
            options=("ready", "processing", "warning", "error", "archived"),
        ),
        "size_kb": FilterFieldSpec("size_kb", _L("大小 (KB)", "Size (KB)"), FilterFieldType.NUMBER),
        "owner": FilterFieldSpec("owner", _L("负责人", "Owner"), FilterFieldType.TEXT),
    }
    builder = FilterBuilder(schema, parent=outer)
    builder.setMinimumWidth(760)
    builder.setMinimumHeight(200)
    try:
        builder.setFilterGroup(
            FilterGroup(
                "AND",
                (
                    FilterCondition("type_label", FilterOperator.EQ, _L("点云", "Point cloud")),
                    FilterCondition("size_kb", FilterOperator.GTE, 1024),
                ),
            )
        )
    except Exception:
        pass
    lay.addWidget(builder, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("组合逻辑：满足全部 (AND) · 2 个条件", "Logic: match all (AND) · 2 conditions"), outer))
    outer.filterBuilder = builder
    return outer


def _preview_property_inspector_real(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.data_workspace import PropertyInspector
    from fluentkit.components.widgets.property_grid import PropertySpec, PropertyType

    outer, lay = _page(
        "PropertyInspector 属性检查器",
        "PropertyInspector",
        "支持多选混合值保护编辑的属性检查器，仅提交被修改的字段。",
        "Property inspector with multi-selection mixed-value protection, committing only edited fields.",
        parent,
    )
    specs = [
        PropertySpec("name", _L("名称", "Name"), group=_L("常规", "General"), valueType=PropertyType.TEXT),
        PropertySpec("owner", _L("负责人", "Owner"), group=_L("常规", "General"), valueType=PropertyType.TEXT),
        PropertySpec("size_kb", _L("大小 (KB)", "Size (KB)"), group=_L("常规", "General"), valueType=PropertyType.FLOAT, unit="KB"),
        PropertySpec("readonly", _L("只读", "Read-only"), group=_L("权限", "Access"), valueType=PropertyType.BOOL),
        PropertySpec("status", _L("状态", "Status"), group=_L("权限", "Access"), valueType=PropertyType.ENUM, options=("ready", "processing", "warning", "error")),
    ]
    inspector = PropertyInspector(specs, parent=outer)
    inspector.setMinimumWidth(420)
    inspector.setMinimumHeight(300)
    try:
        inspector.inspectObjects(
            [
                {"id": 1, "name": "asset_001.pcd", "owner": "vision", "size_kb": 128.0, "readonly": False, "status": "ready"},
                {"id": 2, "name": "asset_002.pcd", "owner": "qa", "size_kb": 256.0, "readonly": False, "status": "ready"},
            ]
        )
        if is_english():
            inspector._headerLabel.setText("2 objects selected (multi-edit mode)")
    except Exception:
        pass
    lay.addWidget(inspector, 1)
    lay.addWidget(CaptionLabel(_L("已选 2 个对象（多选编辑模式）· 混合值以占位提示标出", "2 objects selected (multi-edit mode) · mixed values marked by placeholder"), outer))
    outer.propertyInspector = inspector
    return outer


def _doc_page(key: str, title_zh: str, title_en: str, body_zh: str, body_en: str):
    from fluentkit import BodyLabel, CardWidget, StrongBodyLabel

    page = CardWidget()
    page.setObjectName(_shot_page_name(key))
    lay = QVBoxLayout(page)
    lay.setContentsMargins(22, 18, 22, 18)
    lay.setSpacing(10)
    lay.addWidget(StrongBodyLabel(_L(title_zh, title_en), page))
    body = BodyLabel(_L(body_zh, body_en), page)
    body.setWordWrap(True)
    lay.addWidget(body)
    lay.addStretch(1)
    return page


def _preview_document_tab_view_real(parent=None):
    from fluentkit import CaptionLabel, FluentIcon
    from fluentkit.components.workspace import DocumentTabView

    outer, lay = _page(
        "DocumentTabView 多文档标签视图",
        "DocumentTabView",
        "多文档页签容器，支持脏标记、草稿隔离与关闭保护。",
        "Multi-document tab container with dirty markers, draft isolation and close protection.",
        parent,
    )
    tabs = DocumentTabView(interactiveClosePrompt=False)
    tabs.setMinimumHeight(320)
    tabs.setMinimumWidth(820)
    docs = (
        ("doc-1", "warehouse_layout.md", "仓库布局", "Warehouse Layout", "主工作区文档内容，包含布局说明与参数。", "Primary workspace document with layout notes and parameters.", FluentIcon.DOCUMENT, False),
        ("doc-2", "scene_config.json", "场景配置", "Scene Config", "场景图层与相机配置草稿，修改尚未保存。", "Scene layer and camera configuration draft with unsaved changes.", FluentIcon.EDIT, True),
        ("doc-3", "calibration.csv", "标定数据", "Calibration Data", "标定结果表格的只读视图。", "Read-only view of calibration results.", FluentIcon.FOLDER, False),
    )
    for doc_id, title_en, t_zh, t_en, b_zh, b_en, icon, dirty in docs:
        page = _doc_page(doc_id, t_zh, t_en, b_zh, b_en)
        tabs.openDocument(doc_id, page, title_en, docType="document", icon=icon, dirty=dirty)
    tabs.activateDocument("doc-2")
    lay.addWidget(tabs, 1)
    lay.addWidget(CaptionLabel(_L("3 个文档页签 · 当前文档存在未保存更改", "3 document tabs · active document has unsaved changes"), outer))
    outer.documentTabs = tabs
    return outer


def _preview_workspace_manager_real(parent=None):
    from fluentkit import (
        Action,
        BodyLabel,
        CaptionLabel,
        CardWidget,
        CommandBar,
        CommandManager,
        FluentDockHost,
        FluentDockWidget,
        FluentIcon,
        StrongBodyLabel,
        SubtitleLabel,
    )
    from fluentkit.components.workspace import DocumentTabView, WorkspaceManager

    outer, lay = _page(
        "WorkspaceManager 工作区管理器",
        "WorkspaceManager",
        "协调停靠布局、多文档页签、命令刷新与工作区预设的保存恢复。",
        "Coordinates dock layout, document tabs, command refresh and workspace preset save/restore.",
        parent,
    )
    host = FluentDockHost(outer)
    host.setMinimumHeight(260)
    host.setMinimumWidth(560)
    left_dock = FluentDockWidget(_L("图层面板", "Layers"), host, objectName="wsLayersDock")
    left_dock.setWidget(_doc_page("wsLayers", "图层", "Layers", "点云图层与可见性控制。", "Point cloud layers and visibility."))
    right_dock = FluentDockWidget(_L("属性面板", "Properties"), host, objectName="wsPropsDock")
    right_dock.setWidget(_doc_page("wsProps", "属性", "Properties", "当前图层属性与坐标。", "Active layer properties and coordinates."))
    host.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left_dock)
    host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, right_dock)
    tabs = DocumentTabView(interactiveClosePrompt=False)
    tabs.openDocument("doc-1", _doc_page("wsDoc1", "仓库布局", "Warehouse Layout", "工作区文档内容。", "Workspace document content."), "warehouse_layout.md", icon=FluentIcon.DOCUMENT)
    host.setCentralWidget(tabs)

    mgr = WorkspaceManager(dockHost=host, documentTabs=tabs)
    try:
        mgr.registerStandardCommands()
    except Exception:
        pass
    presets = []
    try:
        mgr.savePreset("默认布局", description="停靠与文档页签预设")
        presets = mgr.listPresets()
    except Exception:
        presets = []

    row = QHBoxLayout()
    row.setSpacing(12)
    row.addWidget(host, 1)
    side = CardWidget(outer)
    side.setFixedWidth(280)
    sl = QVBoxLayout(side)
    sl.setContentsMargins(16, 14, 16, 14)
    sl.setSpacing(8)
    sl.addWidget(SubtitleLabel(_L("工作区预设", "Workspace Presets"), side))
    if presets:
        for snap in presets:
            sl.addWidget(StrongBodyLabel(str(getattr(snap, "name", _L("默认布局", "Default layout"))), side))
            sl.addWidget(CaptionLabel(f"schema v{getattr(snap, 'schema_version', '1')} · {len(getattr(snap, 'documents', []) or [])} docs", side))
    else:
        sl.addWidget(CaptionLabel(_L("默认布局预设已保存", "Default layout preset saved"), side))
    sl.addSpacing(6)
    sl.addWidget(StrongBodyLabel(_L("管理器状态", "Manager Status"), side))
    for label_zh, label_en, value in (
        ("停靠面板", "Docks", "2"),
        ("文档页签", "Documents", str(tabs.count())),
        ("命令刷新", "Command refreshes", str(mgr.commandRefreshCount())),
    ):
        r = QHBoxLayout()
        r.addWidget(BodyLabel(_L(label_zh, label_en), side), 1)
        r.addWidget(CaptionLabel(value, side), 0)
        sl.addLayout(r)
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row, 1)
    outer.workspaceManager = mgr
    return outer


def _preview_auto_hide_dock_manager_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, FluentIcon, StrongBodyLabel, SubtitleLabel
    from fluentkit.components.workspace import AutoHideDockManager, AutoHideSide

    outer, lay = _page(
        "AutoHideDockManager 自动隐藏停靠管理器",
        "AutoHideDockManager",
        "IDE 风格自动隐藏停靠区，支持左/右/底边缘标签、展开与固定。",
        "IDE-style auto-hide docks with left/right/bottom edge tabs, expansion and pinning.",
        parent,
    )
    manager = AutoHideDockManager()
    manager.setMinimumHeight(300)
    manager.setMinimumWidth(760)
    center = CardWidget(manager)
    cl = QVBoxLayout(center)
    cl.setContentsMargins(24, 20, 24, 20)
    cl.setSpacing(10)
    cl.addWidget(SubtitleLabel(_L("主工作区", "Main Workspace"), center))
    body = BodyLabel(_L("中央内容区保持完整视野，辅助面板收起到窗口边缘。", "The central area stays full-width while auxiliary panels collapse to window edges."), center)
    body.setWordWrap(True)
    cl.addWidget(body)
    cl.addStretch(1)
    manager.setCentralWidget(center)
    for dock_id, zh, en, side, body_zh, body_en in (
        ("layers", "图层", "Layers", AutoHideSide.LEFT, "图层列表内容", "Layer list content"),
        ("props", "属性", "Properties", AutoHideSide.RIGHT, "属性检查器内容", "Property inspector content"),
        ("logs", "日志", "Logs", AutoHideSide.BOTTOM, "运行日志输出", "Runtime log output"),
    ):
        panel = _doc_page(dock_id, zh, en, body_zh, body_en)
        try:
            manager.registerDock(dock_id, _L(zh, en), panel, side=side)
        except Exception:
            pass
    lay.addWidget(manager, 1)
    lay.addWidget(CaptionLabel(_L("左侧/右侧/底部边缘已注册 3 个自动隐藏面板", "3 auto-hide panels registered on left/right/bottom edges"), outer))
    outer.autoHideManager = manager
    return outer


def _preview_task_center_real(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import TaskCenter, TaskStatus

    outer, lay = _page(
        "TaskCenter 任务中心",
        "TaskCenter",
        "管理后台任务的进度、取消、重试与完成状态。",
        "Manages background task progress, cancellation, retry and completion state.",
        parent,
    )
    center = TaskCenter(title=_L("任务中心", "Task Center"))
    center.setMinimumWidth(760)
    center.setMinimumHeight(320)
    try:
        center.startTask(_L("加载点云数据", "Load point cloud data"), taskId="t1", progress=64, message=_L("已加载 320 / 500 块", "320 / 500 chunks loaded"))
        center.startTask(_L("导出场景模型", "Export scene model"), taskId="t2", status=TaskStatus.PENDING, progress=0, message=_L("等待执行", "Waiting"), cancellable=False)
        center.startTask(_L("生成缩略图", "Generate thumbnails"), taskId="t3", progress=100, message=_L("已完成 24 张", "24 thumbnails done"))
        center.completeTask("t3", _L("已完成 24 张", "24 thumbnails done"))
        center.startTask(_L("同步工程清单", "Sync project manifest"), taskId="t4", progress=35, message=_L("连接已超时", "Connection timed out"))
        center.failTask("t4", _L("连接已超时", "Connection timed out"))
        if is_english():
            center._summaryLabel.setText(f"{center.runningCount()} running / {len(center.tasks())} total")
    except Exception:
        pass
    lay.addWidget(center, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("进行中 1 / 共 4 · 支持取消、重试与状态筛选", "1 running / 4 total · supports cancel, retry and status filter"), outer))
    lay.addStretch(1)
    outer.taskCenter = center
    return outer


def _preview_log_console_real(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import LogConsole

    outer, lay = _page(
        "LogConsole 日志控制台",
        "LogConsole",
        "只读诊断日志控制台，支持级别筛选、搜索与截断提示。",
        "Read-only diagnostic log console with level filtering, search and truncation banner.",
        parent,
    )
    console = LogConsole(maxEntries=500)
    console.setMinimumWidth(780)
    console.setMinimumHeight(320)
    console.info(_L("工作区已初始化", "Workspace initialized"), source="app")
    console.debug(_L("已连接本地数据源", "Connected to local data source"), source="data")
    console.warning(_L("配置文件缺少可选键 density", "Config file is missing optional key density"), source="config")
    console.error(_L("加载 tile_042.pcd 失败：文件不存在", "Failed to load tile_042.pcd: file not found"), source="io")
    console.info(_L("重试成功，已恢复 24 个数据块", "Retry succeeded, 24 data chunks restored"), source="io")
    lay.addWidget(console, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("5 条日志 · INFO / WARNING / ERROR 级别示例", "5 log entries · INFO / WARNING / ERROR samples"), outer))
    lay.addStretch(1)
    outer.logConsole = console
    return outer


def _preview_notification_center_real(parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.workspace import NotificationCenter, NotificationLevel

    outer, lay = _page(
        "NotificationCenter 通知中心",
        "NotificationCenter",
        "通知中心支持去重聚合、未读计数、级别筛选与操作按钮。",
        "Notification center with dedup aggregation, unread counts, level filters and action buttons.",
        parent,
    )
    center = NotificationCenter(title=_L("通知中心", "Notification Center"))
    center.setMinimumWidth(700)
    center.setMinimumHeight(320)
    center.notify(_L("导出完成", "Export complete"), _L("12 个项目已写入导出目录", "12 items written to the export folder"), NotificationLevel.SUCCESS, source="export", actionText=_L("打开目录", "Open Folder"))
    center.notify(_L("磁盘空间不足", "Low disk space"), _L("剩余空间低于 2 GB，请清理缓存", "Less than 2 GB free; please clear cache"), NotificationLevel.WARNING, source="system")
    center.notify(_L("导出完成", "Export complete"), _L("12 个项目已写入导出目录", "12 items written to the export folder"), NotificationLevel.SUCCESS, source="export")
    center.notify(_L("同步失败", "Sync failed"), _L("无法连接到工程服务器", "Unable to reach the project server"), NotificationLevel.ERROR, source="sync", actionText=_L("重试", "Retry"))
    center.notify(_L("模型已更新", "Model updated"), _L("场景模型已重新加载", "Scene model reloaded"), NotificationLevel.INFO, source="scene")
    if is_english():
        try:
            center._unreadLabel.setText(f"{center.unreadCount()} unread")
        except Exception:
            pass
    lay.addWidget(center, 0, Qt.AlignmentFlag.AlignLeft)
    lay.addWidget(CaptionLabel(_L("未读 4 · 同一导出通知已去重聚合 ×2", "4 unread · duplicate export notice aggregated x2"), outer))
    lay.addStretch(1)
    outer.notificationCenter = center
    return outer


def _make_scene_view_for_shot(parent):
    import tempfile
    from pathlib import Path
    from fluentkit import VispySceneView, ReadOptions, read_asset
    from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples

    scene = VispySceneView(parent)
    tmp = tempfile.TemporaryDirectory(prefix="liber_shot_scene_")
    layer_id = ""
    try:
        samples = generate_synthetic_samples(Path(tmp.name))
        for key in ("pcd", "stl"):
            if key not in samples:
                continue
            opts = ReadOptions(sample_step=4) if key == "pcd" else None
            asset = read_asset(samples[key], opts) if opts is not None else read_asset(samples[key])
            lid = scene.add_asset(asset)
            layer_id = layer_id or lid
    except Exception:
        pass
    return scene, tmp, layer_id


def _preview_streaming_scene_view_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, ProgressBar, StrongBodyLabel, SubtitleLabel

    outer, lay = _page(
        "StreamingSceneView 分块点云流式视图",
        "StreamingSceneView",
        "面向分块点云流式加载的三维视图，展示加载预算、LOD 与进度状态。",
        "3D scene view for chunked point cloud streaming with budget, LOD and progress status.",
        parent,
    )
    try:
        import numpy  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit.components.vispy.streaming import StreamingSceneView
    except Exception:
        return outer
    stage = CardWidget(outer)
    stage.setMinimumHeight(340)
    row = QHBoxLayout(stage)
    row.setContentsMargins(14, 14, 14, 14)
    row.setSpacing(12)
    info = CardWidget(stage)
    info.setFixedWidth(260)
    il = QVBoxLayout(info)
    il.setContentsMargins(16, 14, 16, 14)
    il.setSpacing(8)
    il.addWidget(SubtitleLabel(_L("流式加载状态", "Streaming Status"), info))
    il.addWidget(BodyLabel(_L("首帧已到达 · 50,000 点", "First frame ready · 50,000 points"), info))
    bar = ProgressBar(info)
    bar.setValue(64)
    il.addWidget(bar)
    for zh, en in (
        ("LOD：开启", "LOD: on"),
        ("视锥裁剪：开启", "Frustum culling: on"),
        ("显存预算：128 MB", "GPU budget: 128 MB"),
        ("分块队列：3 个待处理", "Chunk queue: 3 pending"),
    ):
        il.addWidget(CaptionLabel(_L(zh, en), info))
    il.addStretch(1)
    row.addWidget(info)
    scene = None
    tmp = None
    try:
        scene, tmp, layer_id = _make_scene_view_for_shot(stage)
        scene.setMinimumHeight(300)
        row.addWidget(scene, 1)
        if layer_id:
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, lambda: (scene.fit_layer(layer_id), scene.fit_visible()))
    except Exception:
        row.addWidget(_doc_page("streamFallback", "三维视口", "3D Viewport", "点云场景视图。", "Point cloud scene view."), 1)

    def _cleanup():
        if scene is not None:
            try:
                scene.shutdown()
            except Exception:
                pass
        if tmp is not None:
            try:
                tmp.cleanup()
            except Exception:
                pass

    outer.cleanup = _cleanup
    lay.addWidget(stage, 1)
    return outer


def _preview_surface_picker_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, ComboBox, StrongBodyLabel, SubtitleLabel

    outer, lay = _page(
        "SurfacePicker 表面拾取与测量",
        "SurfacePicker",
        "在三维视口中按点/面/单元拾取表面，并配合距离、夹角与面积测量。",
        "Picks surfaces by point/face/cell in the 3D viewport with distance, angle and area measurement.",
        parent,
    )
    try:
        import numpy  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit.components.vispy.surface_picker import SurfacePicker
    except Exception:
        return outer
    stage = CardWidget(outer)
    stage.setMinimumHeight(340)
    row = QHBoxLayout(stage)
    row.setContentsMargins(14, 14, 14, 14)
    row.setSpacing(12)
    info = CardWidget(stage)
    info.setFixedWidth(260)
    il = QVBoxLayout(info)
    il.setContentsMargins(16, 14, 16, 14)
    il.setSpacing(8)
    il.addWidget(SubtitleLabel(_L("拾取与测量面板", "Pick & Measure"), info))
    mode = ComboBox(info)
    it_zh = [_L("自动", "Auto"), _L("点", "Point"), _L("面", "Face"), _L("单元", "Cell")]
    mode.addItems(it_zh)
    il.addWidget(mode)
    il.addWidget(StrongBodyLabel(_L("当前拾取", "Current Pick"), info))
    il.addWidget(BodyLabel(_L("图层：ground · 索引：#2048", "Layer: ground · index: #2048"), info))
    il.addWidget(BodyLabel(_L("测量：距离 12.50 m", "Measurement: distance 12.50 m"), info))
    il.addWidget(CaptionLabel(_L("共面性与自交校验通过", "Coplanarity and self-intersection checks passed"), info))
    il.addStretch(1)
    row.addWidget(info)
    scene = None
    tmp = None
    picker = None
    try:
        scene, tmp, layer_id = _make_scene_view_for_shot(stage)
        scene.setMinimumHeight(300)
        picker = SurfacePicker(scene, parent=stage)
        row.addWidget(scene, 1)
        if layer_id:
            from PySide6.QtCore import QTimer

            QTimer.singleShot(0, lambda: (scene.fit_layer(layer_id), scene.fit_visible()))
    except Exception:
        row.addWidget(_doc_page("pickFallback", "三维视口", "3D Viewport", "表面拾取场景。", "Surface picking scene."), 1)

    def _cleanup():
        if scene is not None:
            try:
                scene.shutdown()
            except Exception:
                pass
        if tmp is not None:
            try:
                tmp.cleanup()
            except Exception:
                pass

    outer.cleanup = _cleanup
    outer.surfacePicker = picker
    lay.addWidget(stage, 1)
    return outer


def _preview_scene_project_real(parent=None):
    from fluentkit import (
        Action,
        BodyLabel,
        CaptionLabel,
        CardWidget,
        CommandBar,
        FluentIcon,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
    )
    from fluentkit.components.vispy.scene_project import SceneProject

    outer, lay = _page(
        "SceneProject 场景工程",
        "SceneProject",
        "声明式场景工程清单，管理资源引用、图层分组、相机与标注，并支持保存、重连与导出。",
        "Declarative scene project manifest managing resources, layer groups, camera and annotations with save, relink and export.",
        parent,
    )
    project_name = _L("仓库场景工程", "Warehouse Scene Project")
    project = SceneProject(name=project_name, unit="m")
    try:
        g_main = project.add_group(_L("主图层", "Main Layers"), group_id="g_main")
        g_ext = project.add_group(_L("扩展格式", "Extended Formats"), group_id="g_ext", parent_id="g_main")
        res_pcd = project.add_resource("assets/warehouse.pcd", resource_id="res_pcd")
        res_stl = project.add_resource("assets/rack.stl", resource_id="res_stl")
        res_png = project.add_resource("assets/ground.png", resource_id="res_png")
        project.add_layer_instance(res_pcd.resource_id, layer_id="pcd_1", name=_L("点云实例", "Point Cloud Instance"), group_id=g_main.group_id, order=0)
        project.add_layer_instance(res_pcd.resource_id, layer_id="pcd_2", name=_L("点云实例（共享源）", "Point Cloud Instance (shared)"), group_id=g_main.group_id, order=1)
        project.add_layer_instance(res_stl.resource_id, layer_id="stl_1", name=_L("货架网格", "Rack Mesh"), group_id=g_main.group_id, order=2)
        project.add_layer_instance(res_png.resource_id, layer_id="img_1", name=_L("地面贴图", "Ground Texture"), group_id=g_ext.group_id, order=3)
    except Exception:
        pass
    row = QHBoxLayout()
    row.setSpacing(12)
    stage = CardWidget(outer)
    stage.setMinimumWidth(700)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(16, 14, 16, 14)
    sl.setSpacing(8)
    sl.addWidget(SubtitleLabel(_L("工程结构：仓库场景工程", "Project Structure: Warehouse Scene"), stage))
    bar = CommandBar(stage)
    bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    for icon, zh, en in (
        (FluentIcon.SAVE, "保存清单", "Save Manifest"),
        (FluentIcon.SYNC, "重连资源", "Relink Resources"),
        (FluentIcon.SHARE, "导出图层", "Export Layer"),
        (FluentIcon.ADD, "添加图层", "Add Layer"),
    ):
        bar.addAction(Action(icon, _L(zh, en)))
    sl.addWidget(bar)
    sl.addWidget(StrongBodyLabel(_L("分组与图层", "Groups & Layers"), stage))
    group_map = {g.group_id: g for g in getattr(project, "groups", [])}
    for lyr in getattr(project, "layers", []):
        grp = group_map.get(getattr(lyr, "group_id", ""))
        r = QHBoxLayout()
        r.setSpacing(10)
        r.addWidget(Tag(str(getattr(grp, "name", _L("常规", "General"))), parent=stage))
        r.addWidget(BodyLabel(str(getattr(lyr, "name", lyr.layer_id)), stage), 1)
        r.addWidget(CaptionLabel(f"{lyr.layer_id} · {lyr.color_mode}", stage))
        sl.addLayout(r)
    sl.addWidget(StrongBodyLabel(_L("资源清单", "Resources"), stage))
    for res in getattr(project, "resources", []):
        r = QHBoxLayout()
        r.addWidget(BodyLabel(str(getattr(res, "path", "")), stage), 1)
        r.addWidget(CaptionLabel(f"{getattr(res, 'format', '')} · {getattr(res, 'path_mode', '')}", stage))
        sl.addLayout(r)
    sl.addStretch(1)
    row.addWidget(stage, 1)

    side = CardWidget(outer)
    side.setFixedWidth(260)
    sdl = QVBoxLayout(side)
    sdl.setContentsMargins(16, 14, 16, 14)
    sdl.setSpacing(8)
    sdl.addWidget(SubtitleLabel(_L("清单摘要", "Manifest Summary"), side))
    for zh, en, val in (
        ("工程名称", "Project", project_name),
        ("单位", "Unit", "m"),
        ("分组数量", "Groups", str(len(getattr(project, "groups", [])))),
        ("图层数量", "Layers", str(len(getattr(project, "layers", [])))),
        ("资源数量", "Resources", str(len(getattr(project, "resources", [])))),
        ("Schema 版本", "Schema", str(getattr(project, "schema_version", "1"))),
    ):
        r = QHBoxLayout()
        r.addWidget(CaptionLabel(_L(zh, en), side), 1)
        r.addWidget(BodyLabel(val, side))
        sdl.addLayout(r)
    sdl.addSpacing(4)
    sdl.addWidget(CaptionLabel(_L("上次操作：保存清单成功", "Last action: manifest saved"), side))
    sdl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row, 1)
    outer.sceneProject = project
    return outer


_EN_CONVERSATION_EVENT_MAP = {
    "分析点云图层并生成过滤计划 [1]": "Analyze the point cloud layer and create a filter plan [1]",
    "## 分析结论\n\n已读取 **scene-main** 的图层摘要 [1]。\n\n": "## Analysis\n\nLoaded the **scene-main** layer summary [1].\n\n",
    "扫描地面点云分块 2/5": "Scanning ground point cloud chunk 2/5",
    "完成": "Done",
    "共 128,400 个点，建议开启体素降采样。": "128,400 points total; voxel downsampling recommended.",
    "建议执行以下代码：\n\n```python\ndef filter_points(points, voxel=0.05):\n    return points[::2]\n```\n": "Apply the following code:\n\n```python\ndef filter_points(points, voxel=0.05):\n    return points[::2]\n```\n",
    "应用计划过滤补丁": "Apply filter plan patch",
    "修改 app/planner.py 以跳过禁用的步骤。": "Update app/planner.py to skip disabled steps.",
    "地面点云图层 ground": "Ground point cloud layer",
    "基准高度 Z=0.02m，已标记异常点 38 处。": "Reference height Z=0.02 m; 38 anomalous points flagged.",
    "历史剖切图层（已过期）": "Legacy slice layer (expired)",
    "修订号已落后，用于验证降级提示。": "Revision is stale; used to verify degraded hints.",
    "内存预览图：地面点云俯视热力分布": "In-memory preview: top-down ground heatmap",
}


def _englishize_events(events):
    import copy
    import re as _re

    cjk = _re.compile(r"[\u4e00-\u9fff]")

    def conv(value):
        if isinstance(value, str):
            if value in _EN_CONVERSATION_EVENT_MAP:
                return _EN_CONVERSATION_EVENT_MAP[value]
            if cjk.search(value):
                cleaned = _re.sub(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+", " ", value)
                cleaned = _re.sub(r"\s+", " ", cleaned).strip(" :：-·,，、./")
                if cleaned and _re.search(r"[A-Za-z0-9]{2,}", cleaned):
                    return cleaned
                return "Sample conversation content"
            return value
        if isinstance(value, list):
            return [conv(v) for v in value]
        if isinstance(value, dict):
            return {k: conv(v) for k, v in value.items()}
        return value

    return conv(copy.deepcopy(events))


def _conversation_demo_shell(replay: bool = False):
    from fluentkit.components.conversations import (
        ConversationCoordinator,
        ConversationMessage,
        ConversationWorkspace,
        InMemorySceneCitationBridge,
        InMemoryTaskCenterBridge,
        MessageRole,
        MockEventReplayer,
        RecordingHostAdapter,
        buildSampleEvents,
        loadEventsFromJson,
        populateLongConversation,
    )

    host = RecordingHostAdapter(
        taskBridge=InMemoryTaskCenterBridge(),
        sceneBridge=InMemorySceneCitationBridge(projectOpen=True),
    )
    coordinator = ConversationCoordinator(host=host)
    coordinator.createConversation(_L("点云分析", "Point Cloud Analysis"), conversationId="A")
    coordinator.createConversation(_L("并发任务", "Concurrent Task"), conversationId="B", switchTo=False)
    replayer = None
    events = []
    english = is_english()
    if replay:
        try:
            from pathlib import Path

            sample = Path(__file__).resolve().parents[2] / "examples" / "widgets" / "m16_sample_events.json"
            events = loadEventsFromJson(sample) if sample.is_file() else buildSampleEvents()
        except Exception:
            events = buildSampleEvents()
        if english:
            events = _englishize_events(events)
        try:
            replayer = MockEventReplayer(coordinator, events)
            replayer.replayAll()
        except Exception:
            replayer = None
    else:
        try:
            if english:
                rec_a = coordinator.repository.getConversation("A")
                if rec_a is not None:
                    for idx, (role, content) in enumerate(
                        (
                            (MessageRole.USER, "Summarize the latest point cloud scan results for warehouse 01."),
                            (MessageRole.ASSISTANT, "Loaded the **warehouse** scan: 128,400 points, 3 racks and 2 anomalies flagged for review."),
                            (MessageRole.USER, "Create a filter plan for the ground layer."),
                            (MessageRole.ASSISTANT, "Filter plan ready: enable voxel downsampling at 0.05 m and skip disabled steps."),
                        ),
                        start=1,
                    ):
                        rec_a.messages.append(
                            ConversationMessage(
                                messageId=f"m-a-{idx}",
                                conversationId="A",
                                role=role,
                                content=content,
                                status="done",
                            )
                        )
                rec_b = coordinator.repository.getConversation("B")
                if rec_b is not None:
                    for idx, (role, content) in enumerate(
                        (
                            (MessageRole.USER, "Run the export task in the background."),
                            (MessageRole.ASSISTANT, "Export queued; progress will appear in the task center."),
                        ),
                        start=1,
                    ):
                        rec_b.messages.append(
                            ConversationMessage(
                                messageId=f"m-b-{idx}",
                                conversationId="B",
                                role=role,
                                content=content,
                                status="done",
                            )
                        )
            else:
                rec = coordinator.repository.getConversation("A")
                if rec is not None:
                    populateLongConversation(rec, 4, withCodeEvery=0)
                rec_b = coordinator.repository.getConversation("B")
                if rec_b is not None:
                    populateLongConversation(rec_b, 2, withCodeEvery=0)
        except Exception:
            pass
    workspace = ConversationWorkspace(coordinator)
    try:
        workspace.switchConversation("A")
    except Exception:
        pass
    return coordinator, workspace, replayer, host


def _preview_conversation_workspace_real(parent=None):
    outer, lay = _page(
        "ConversationWorkspace 多会话工作区",
        "ConversationWorkspace",
        "侧边会话列表、消息流、草稿附件、详情面板与场景引用的完整多会话工作区。",
        "Full multi-conversation workspace with sidebar list, message stream, draft attachments, details and citations.",
        parent,
    )
    try:
        coordinator, workspace, _replayer, _host = _conversation_demo_shell()
    except Exception:
        return outer
    workspace.setMinimumHeight(420)
    workspace.setMinimumWidth(940)
    workspace.resize(1040, 460)
    lay.addWidget(workspace, 1)
    outer.conversationWorkspace = workspace

    def _cleanup():
        try:
            workspace.dispose()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_conversation_coordinator_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel, SubtitleLabel

    outer, lay = _page(
        "ConversationCoordinator 多会话协调器",
        "ConversationCoordinator",
        "协调多会话并发事件流、乱序缓冲、仓储状态与视图通知，并由真实工作区呈现。",
        "Coordinates concurrent conversation event streams, reorder buffers, repository state and view notifications, shown with the live workspace.",
        parent,
    )
    try:
        coordinator, workspace, _replayer, _host = _conversation_demo_shell()
    except Exception:
        return outer
    strip = CardWidget(outer)
    sl = QHBoxLayout(strip)
    sl.setContentsMargins(16, 10, 16, 10)
    sl.setSpacing(16)
    sl.addWidget(StrongBodyLabel(_L("协调器状态", "Coordinator Status"), strip))
    active_id = coordinator.activeConversationId() or "-"
    conversations = []
    try:
        conversations = coordinator.repository.listConversations()
    except Exception:
        pass
    for zh, en, value in (
        ("活动会话", "Active conversation", str(active_id)),
        ("会话数量", "Conversations", str(len(conversations))),
        ("最大缓冲事件", "Max buffered", str(getattr(coordinator, "maxBufferedEvents", 64))),
        ("乱序窗口", "Gap window", str(getattr(coordinator, "gapWindowSize", 8))),
    ):
        sl.addWidget(CaptionLabel(_L(zh, en), strip))
        sl.addWidget(BodyLabel(value, strip))
    sl.addStretch(1)
    lay.addWidget(strip)
    workspace.setMinimumHeight(400)
    workspace.setMinimumWidth(940)
    workspace.resize(1040, 440)
    lay.addWidget(workspace, 1)
    outer.conversationCoordinator = coordinator
    outer.conversationWorkspace = workspace

    def _cleanup():
        try:
            workspace.dispose()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_mock_event_replayer_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel, SubtitleLabel
    from fluentkit.components.conversations import buildSampleEvents

    outer, lay = _page(
        "MockEventReplayer 离线事件回放器",
        "MockEventReplayer",
        "回放样例事件流并在真实会话工作区中呈现消息、工具调用与审批卡片。",
        "Replays the sample event stream into the live conversation workspace with messages, tool calls and approvals.",
        parent,
    )
    try:
        coordinator, workspace, replayer, _host = _conversation_demo_shell(replay=True)
    except Exception:
        return outer
    events = []
    try:
        events = buildSampleEvents()
    except Exception:
        pass
    strip = CardWidget(outer)
    sl = QHBoxLayout(strip)
    sl.setContentsMargins(16, 10, 16, 10)
    sl.setSpacing(16)
    sl.addWidget(StrongBodyLabel(_L("回放进度", "Replay Progress"), strip))
    sl.addWidget(CaptionLabel(_L(f"样例事件：{len(events)} 条 · 回放完成", f"Sample events: {len(events)} · replay finished"), strip))
    sl.addStretch(1)
    lay.addWidget(strip)
    workspace.setMinimumHeight(400)
    workspace.setMinimumWidth(940)
    workspace.resize(1040, 440)
    lay.addWidget(workspace, 1)
    outer.eventReplayer = replayer
    outer.conversationWorkspace = workspace

    def _cleanup():
        try:
            if replayer is not None:
                replayer.stopPlayback()
        except Exception:
            pass
        try:
            workspace.dispose()
        except Exception:
            pass

    outer.cleanup = _cleanup
    return outer


def _preview_window_material_controller_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        ComboBox,
        PrimaryPushButton,
        PushButton,
        Slider,
        StrongBodyLabel,
        SubtitleLabel,
        SwitchButton,
        colorToQss,
    )
    from fluentkit.common.material_surface import SurfaceRole, SurfaceState, surface_spec

    outer, lay = _page(
        "WindowMaterialController 窗口材质控制器",
        "WindowMaterialController",
        "统一管理顶层窗口的 Solid、Mica、Mica Alt 与 Acrylic 材质请求与表面解析。",
        "Unifies Solid, Mica, Mica Alt and Acrylic material requests and surface resolution for top-level windows.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)

    controls = CardWidget(outer)
    cl = QVBoxLayout(controls)
    cl.setContentsMargins(18, 14, 18, 14)
    cl.setSpacing(10)
    cl.addWidget(StrongBodyLabel(_L("材质控制", "Material Controls"), controls))
    r1 = QHBoxLayout()
    r1.setSpacing(10)
    request = ComboBox(controls)
    request.addItems(
        [
            _L("跟随全局 (inherit)", "Inherit global (inherit)"),
            _L("实色 (solid)", "Solid (solid)"),
            _L("云母 (mica)", "Mica (mica)"),
            _L("云母 Alt (mica_alt)", "Mica Alt (mica_alt)"),
            _L("亚克力 (acrylic)", "Acrylic (acrylic)"),
        ]
    )
    request.setCurrentIndex(2)
    r1.addWidget(CaptionLabel(_L("材质请求", "Material request"), controls))
    r1.addWidget(request, 1)
    cl.addLayout(r1)
    r2 = QHBoxLayout()
    r2.setSpacing(10)
    r2.addWidget(CaptionLabel(_L("窗口角色", "Window role"), controls))
    role_combo = ComboBox(controls)
    role_combo.addItems([_L("主窗口 (main)", "Main window (main)"), _L("对话框 (dialog)", "Dialog (dialog)")])
    r2.addWidget(role_combo)
    sw = SwitchButton(controls)
    sw.setOnText(_L("开", "On"))
    sw.setOffText(_L("关", "Off"))
    sw.setChecked(True)
    r2.addSpacing(8)
    r2.addWidget(CaptionLabel(_L("允许透明合成", "Allow translucent composition"), controls))
    r2.addWidget(sw)
    r2.addStretch(1)
    cl.addLayout(r2)
    r3 = QHBoxLayout()
    r3.setSpacing(10)
    opacity = Slider(Qt.Orientation.Horizontal, controls)
    opacity.setRange(20, 100)
    opacity.setValue(72)
    opacity.setFixedWidth(200)
    r3.addWidget(CaptionLabel(_L("亚克力不透明度", "Acrylic opacity"), controls))
    r3.addWidget(opacity)
    r3.addWidget(CaptionLabel("72%", controls))
    r3.addStretch(1)
    cl.addLayout(r3)
    btns = QHBoxLayout()
    btns.addWidget(PrimaryPushButton(_L("应用材质", "Apply Material"), controls))
    btns.addWidget(PushButton(_L("恢复继承", "Restore Inherit"), controls))
    btns.addStretch(1)
    cl.addLayout(btns)
    cl.addWidget(
        CaptionLabel(
            _L(
                "请求=mica · 实际=mica · 后端=dwm · 状态=属性已核对 · 回读=DWM_BACKDROP_TYPE",
                "request=mica · effective=mica · backend=dwm · status=properties verified · readback=DWM_BACKDROP_TYPE",
            ),
            controls,
        )
    )
    row.addWidget(controls, 1)

    surfaces = CardWidget(outer)
    sl = QVBoxLayout(surfaces)
    sl.setContentsMargins(18, 14, 18, 14)
    sl.setSpacing(8)
    sl.addWidget(StrongBodyLabel(_L("表面角色解析", "Surface Role Resolution"), surfaces))
    role_rows = (
        (SurfaceRole.NAV, "导航表面", "Navigation surface"),
        (SurfaceRole.CARD, "卡片表面", "Card surface"),
        (SurfaceRole.INPUT, "输入表面", "Input surface"),
        (SurfaceRole.POPUP, "浮出表面", "Popup surface"),
        (SurfaceRole.DATA, "数据表面", "Data surface"),
    )
    for role, zh, en in role_rows:
        try:
            spec = surface_spec(surfaces, role, SurfaceState.NORMAL)
            bg = spec.background.name()
            radius = spec.radius
            mat = str(getattr(spec, "material", "solid"))
        except Exception:
            bg, radius, mat = "#ffffff", 6, "solid"
        item = CardWidget(surfaces)
        il = QHBoxLayout(item)
        il.setContentsMargins(12, 8, 12, 8)
        il.setSpacing(10)
        swatch = CardWidget(item)
        swatch.setFixedSize(22, 22)
        swatch.setStyleSheet(f"background: {bg}; border: 1px solid #88888855; border-radius: 5px;")
        il.addWidget(swatch)
        il.addWidget(BodyLabel(_L(zh, en), item), 1)
        il.addWidget(CaptionLabel(f"{bg} · r={radius} · {mat}", item))
        sl.addWidget(item)
    sl.addStretch(1)
    row.addWidget(surfaces, 1)

    lay.addLayout(row)
    outer.materialControllerRequest = request
    return outer


def _preview_window_material_enum_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, CardWidget, StrongBodyLabel, SubtitleLabel
    from fluentkit.components.theme_designer.catalog import MATERIAL_MODE_LABELS
    from fluentkit.common.design_tokens import SemanticColor, semanticColor

    outer, lay = _page(
        "WindowMaterial 窗口材质枚举",
        "WindowMaterial",
        "可选 Solid、Mica、Mica Alt、Acrylic 与高对比度模式，展示各材质模式卡片。",
        "Selectable Solid, Mica, Mica Alt, Acrylic and high-contrast modes shown as material cards.",
        parent,
    )
    modes = (
        ("solid", "实色", "Solid"),
        ("mica", "云母 (Mica)", "Mica"),
        ("mica_alt", "云母 Alt", "Mica Alt"),
        ("acrylic", "亚克力 (Acrylic)", "Acrylic"),
        ("high_contrast", "高对比度", "High Contrast"),
    )
    row = QHBoxLayout()
    row.setSpacing(10)
    for key, zh, en in modes:
        card = CardWidget(outer)
        card.setMinimumHeight(150)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        swatch_zh, desc = MATERIAL_MODE_LABELS.get(key, (zh, ""))
        cl.addWidget(StrongBodyLabel(_L(swatch_zh, en), card))
        sw = CaptionLabel(key, card)
        cl.addWidget(sw)
        desc_lbl = BodyLabel(_L(desc, {
            "solid": "Standard opaque layered background with best compatibility.",
            "mica": "Windows 11 native translucent material adapting to wallpaper.",
            "mica_alt": "Deeper Mica base for tabbed and multi-layer main windows.",
            "acrylic": "Blurred glass material suited to flyouts and panels.",
            "high_contrast": "Strengthened borders and text contrast for readability.",
        }.get(key, "")), card)
        desc_lbl.setWordWrap(True)
        cl.addWidget(desc_lbl)
        cl.addStretch(1)
        row.addWidget(card, 1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("由 WindowMaterialController 统一应用到顶层窗口", "Applied to top-level windows by WindowMaterialController"), outer))
    return outer


# ---------------------------------------------------------------------------
# Visual demos for data models / enums / managers / helpers
# ---------------------------------------------------------------------------

def _shot_card(parent, *, margins=(16, 12, 16, 12), spacing=8):
    from fluentkit import CardWidget

    card = CardWidget(parent)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return card, lay


def _shot_swatch(parent, color, size=(20, 20), radius=5):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPen

    from fluentkit import PixmapLabel

    scale = 2
    pm = QPixmap(size[0] * scale, size[1] * scale)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    painter.setPen(QPen(QColor(120, 120, 120, 150), 1))
    painter.setBrush(QColor(color))
    painter.drawRoundedRect(QRectF(0.5, 0.5, size[0] - 1, size[1] - 1), radius, radius)
    painter.end()
    sw = PixmapLabel(parent)
    sw.setPixmap(pm)
    sw.setFixedSize(size[0], size[1])
    return sw


def _shot_kv(parent, layout, key_zh, key_en, value, *, strong=False):
    from fluentkit import BodyLabel, CaptionLabel, StrongBodyLabel

    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    row.addWidget(CaptionLabel(_L(key_zh, key_en), parent), 1)
    val = StrongBodyLabel(str(value), parent) if strong else BodyLabel(str(value), parent)
    row.addWidget(val, 0)
    layout.addLayout(row)
    return row


def _shot_stat(parent, caption_zh, caption_en, value, *, accent=None):
    from fluentkit import CaptionLabel, StrongBodyLabel

    card, lay = _shot_card(parent, margins=(12, 8, 12, 8), spacing=2)
    lay.addWidget(CaptionLabel(_L(caption_zh, caption_en), card))
    val = StrongBodyLabel(str(value), card)
    if accent:
        val.setStyleSheet(f"color: {accent}; background: transparent;")
    lay.addWidget(val)
    return card


def _shot_tag(parent, zh, en, variant="NEUTRAL"):
    from fluentkit import Tag, TagVariant

    return Tag(_L(zh, en), variant=getattr(TagVariant, variant), parent=parent)


def _shot_grab(holder, size=None, *, wait_ms=180, before_grab=None):
    try:
        return _capture_offscreen(holder, size, wait_ms=wait_ms, before_grab=before_grab)
    finally:
        try:
            holder.close()
        except Exception:
            pass
        try:
            holder.deleteLater()
        except Exception:
            pass
        _wait_ui(20)


def _preview_info_level_real(parent=None):
    from fluentkit import (
        CaptionLabel,
        FluentIcon,
        InfoBar,
        InfoBarIcon,
        InfoBarPosition,
        Tag,
    )

    outer, lay = _page(
        "InfoLevel 消息条级别",
        "InfoLevel Message Levels",
        "InfoLevel 的五个语义级别对应真实 InfoBar 的信息 / 成功 / 关注 / 警告 / 错误外观。",
        "Five InfoLevel severities rendered as real InfoBar information, success, attention, warning and error surfaces.",
        parent,
    )
    rows = (
        (InfoBarIcon.INFORMATION, "信息", "Information",
         "已同步 128 条记录，全部更改均已保存。", "128 records synced; all changes are saved.", None),
        (InfoBarIcon.SUCCESS, "成功", "Success",
         "配置已应用，无需重启应用。", "Configuration applied without restarting.", None),
        (FluentIcon.INFO, "关注", "Attention",
         "有 3 条待确认的更改需要处理。", "3 pending changes need your attention.", ("#e3f4f2", "#123c3e")),
        (InfoBarIcon.WARNING, "警告", "Warning",
         "本地演示模式：修改仅保存在内存中。", "Local demo mode: edits stay in memory only.", None),
        (InfoBarIcon.ERROR, "错误", "Error",
         "导入失败：无法读取 warehouse_scan.pcd。", "Import failed: warehouse_scan.pcd unreadable.", None),
    )
    from PySide6.QtWidgets import QSizePolicy

    for icon, t_zh, t_en, c_zh, c_en, custom_bg in rows:
        bar = InfoBar(
            icon=icon,
            title=_L(t_zh, t_en),
            content=_L(c_zh, c_en),
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            duration=-1,
            position=InfoBarPosition.NONE,
            parent=outer,
        )
        if custom_bg is not None:
            bar.setCustomBackgroundColor(custom_bg[0], custom_bg[1])
        bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        bar.closeButton.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        lay.addWidget(bar)
    tags_row = QHBoxLayout()
    tags_row.setSpacing(8)
    for name in ("INFOAMTION", "SUCCESS", "ATTENTION", "WARNING", "ERROR"):
        tags_row.addWidget(Tag(name, parent=outer))
    tags_row.addStretch(1)
    lay.addLayout(tags_row)
    lay.addWidget(CaptionLabel(_L("InfoLevel 枚举值", "InfoLevel enumerators"), outer))
    return outer


def _preview_info_badge_position_real(parent=None):
    from PySide6.QtWidgets import QGridLayout

    from fluentkit import (
        CaptionLabel,
        CardWidget,
        DotInfoBadge,
        FluentIcon,
        InfoBadge,
        InfoBadgePosition,
        InfoLevel,
        PushButton,
        Tag,
    )

    outer, lay = _page(
        "InfoBadgePosition 徽标定位",
        "InfoBadgePosition Placement",
        "在真实目标按钮的四角与边缘演示 TOP_RIGHT / BOTTOM_RIGHT / RIGHT / TOP_LEFT / BOTTOM_LEFT / LEFT 定位。",
        "Places real InfoBadges at the corners and edges of target buttons: TOP_RIGHT, BOTTOM_RIGHT, RIGHT, TOP_LEFT, BOTTOM_LEFT and LEFT.",
        parent,
    )
    stage = CardWidget(outer)
    stage.setObjectName(_shot_page_name("BadgePositionStage"))
    stage.setMinimumHeight(268)
    grid = QGridLayout(stage)
    grid.setContentsMargins(46, 52, 46, 52)
    grid.setHorizontalSpacing(64)
    grid.setVerticalSpacing(50)
    entries = (
        (InfoBadgePosition.TOP_RIGHT, "右上角", "Top right", "3", InfoLevel.ATTENTION, False),
        (InfoBadgePosition.BOTTOM_RIGHT, "右下角", "Bottom right", "12", InfoLevel.SUCCESS, False),
        (InfoBadgePosition.RIGHT, "右侧", "Right", "5", InfoLevel.INFOAMTION, False),
        (InfoBadgePosition.TOP_LEFT, "左上角", "Top left", "!", InfoLevel.WARNING, False),
        (InfoBadgePosition.BOTTOM_LEFT, "左下角", "Bottom left", "9+", InfoLevel.ERROR, False),
        (InfoBadgePosition.LEFT, "左侧", "Left", "", InfoLevel.ATTENTION, True),
    )
    for idx, (pos, zh, en, text, level, is_dot) in enumerate(entries):
        btn = PushButton(f"{pos.name} · {_L(zh, en)}", stage, FluentIcon.MESSAGE)
        btn.setFixedSize(208, 40)
        grid.addWidget(btn, idx // 3, idx % 3)
        if is_dot:
            DotInfoBadge.make(parent=stage, level=level, target=btn, position=pos)
        else:
            InfoBadge.make(text, parent=stage, level=level, target=btn, position=pos)
    lay.addWidget(stage)
    tags_row = QHBoxLayout()
    tags_row.setSpacing(8)
    for pos in InfoBadgePosition:
        if pos == InfoBadgePosition.NAVIGATION_ITEM:
            continue
        tags_row.addWidget(Tag(pos.name, parent=outer))
    tags_row.addStretch(1)
    lay.addLayout(tags_row)
    lay.addWidget(
        CaptionLabel(
            _L(
                "InfoBadgeManager.make(position, target, badge) 会在目标 Resize / Move 时自动重定位。",
                "InfoBadgeManager.make(position, target, badge) repositions badges whenever the target resizes or moves.",
            ),
            outer,
        )
    )
    return outer


def _preview_info_badge_manager_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        DotInfoBadge,
        FluentIcon,
        IconInfoBadge,
        InfoBadge,
        InfoBadgeManager,
        InfoBadgePosition,
        InfoLevel,
        PushButton,
        StrongBodyLabel,
        ToolButton,
    )
    from fluentkit.components.navigation import navigation_widget as _nav_widget  # noqa: F401  (registers NAVIGATION_ITEM)

    outer, lay = _page(
        "InfoBadgeManager 徽标管理器",
        "InfoBadgeManager",
        "通过 InfoBadgeManager 在工具栏和目标列表上挂载数字、圆点、图标与自定义徽标，并随目标尺寸自动重定位。",
        "Mounts numeric, dot, icon and custom badges on a toolbar and target list through InfoBadgeManager, auto-positioned as targets resize.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)

    stage, sl = _shot_card(outer, margins=(18, 14, 18, 14), spacing=10)
    stage.setObjectName(_shot_page_name("BadgeManagerStage"))
    stage.setMinimumHeight(250)
    sl.addWidget(StrongBodyLabel(_L("应用工具栏与目标列表", "App Toolbar & Target List"), stage))
    toolbar = QHBoxLayout()
    toolbar.setContentsMargins(8, 4, 8, 4)
    toolbar.setSpacing(16)
    tool_buttons = []
    for icon, zh, en in (
        (FluentIcon.MAIL, "收件箱", "Inbox"),
        (FluentIcon.CALENDAR, "日程", "Calendar"),
        (FluentIcon.RINGER, "通知", "Alerts"),
        (FluentIcon.FOLDER, "文件", "Files"),
    ):
        btn = ToolButton(icon, stage)
        btn.setFixedSize(42, 36)
        btn.setToolTip(_L(zh, en))
        toolbar.addWidget(btn)
        tool_buttons.append(btn)
    toolbar.addStretch(1)
    sl.addLayout(toolbar)

    InfoBadge.attension("12", parent=stage, target=tool_buttons[0], position=InfoBadgePosition.TOP_RIGHT)
    DotInfoBadge.error(parent=stage, target=tool_buttons[1], position=InfoBadgePosition.TOP_RIGHT)
    IconInfoBadge.info(FluentIcon.INFO, parent=stage, target=tool_buttons[2], position=InfoBadgePosition.TOP_RIGHT)
    InfoBadge.custom("NEW", "#7c3aed", "#b69cff", parent=stage, target=tool_buttons[3], position=InfoBadgePosition.BOTTOM_RIGHT)

    targets = (
        (FluentIcon.MESSAGE, "设计评审", "Design review", "2", InfoLevel.SUCCESS, InfoBadgePosition.RIGHT),
        (FluentIcon.SYNC, "部署流水线", "Deploy pipeline", "3", InfoLevel.ATTENTION, InfoBadgePosition.RIGHT),
        (FluentIcon.FOLDER, "归档导入", "Archive imports", "!", InfoLevel.WARNING, InfoBadgePosition.LEFT),
    )
    target_count = 4
    for icon, zh, en, text, level, pos in targets:
        btn = PushButton(_L(zh, en), stage, icon)
        btn.setFixedHeight(40)
        sl.addWidget(btn)
        InfoBadge.make(text, parent=stage, level=level, target=btn, position=pos)
        target_count += 1
    sl.addWidget(
        CaptionLabel(
            _L("所有徽标由 InfoBadgeManager.make 管理并随目标移动。", "Every badge is managed by InfoBadgeManager.make and follows its target."),
            stage,
        )
    )
    row.addWidget(stage, 1)

    info_card, il = _shot_card(outer, margins=(16, 14, 16, 14), spacing=6)
    info_card.setFixedWidth(292)
    il.addWidget(StrongBodyLabel(_L("管理器状态", "Manager State"), info_card))
    managers = sorted(str(getattr(k, "name", k)) for k in InfoBadgeManager.managers.keys())
    il.addWidget(BodyLabel(_L(f"已注册定位管理器：{len(managers)}", f"Registered position managers: {len(managers)}"), info_card))
    for name in managers:
        il.addWidget(CaptionLabel(f"· {name}", info_card))
    il.addSpacing(4)
    _shot_kv(info_card, il, "挂载目标", "Mounted targets", target_count)
    _shot_kv(info_card, il, "数字徽标", "Numeric badges", 3)
    _shot_kv(info_card, il, "圆点徽标", "Dot badges", 1)
    _shot_kv(info_card, il, "图标徽标", "Icon badges", 1)
    _shot_kv(info_card, il, "自定义徽标", "Custom badges", 1)
    il.addStretch(1)
    row.addWidget(info_card, 0)
    lay.addLayout(row)
    return outer


def _preview_info_bar_manager_real(parent=None):
    from PySide6.QtCore import QTimer

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        ComboBox,
        FluentIcon,
        InfoBar,
        InfoBarManager,
        InfoBarPosition,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
    )

    outer, lay = _page(
        "InfoBarManager 消息条管理器",
        "InfoBarManager",
        "由 InfoBarManager 统一排队与堆叠多条 InfoBar，在真实内容界面上方自动排列、补位与收起。",
        "InfoBarManager queues and stacks multiple InfoBars above a live content surface with automatic placement and collapse.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)

    class _ShotInfoBarStage(CardWidget):
        def __init__(self, parent=None):
            super().__init__(parent)
            self._shotBarsCreated = False
            self._shotBarSpecs = []

        def showEvent(self, event):
            super().showEvent(event)
            if not self._shotBarsCreated and self._shotBarSpecs:
                self._shotBarsCreated = True
                QTimer.singleShot(30, self._createShotBars)

        def _createShotBars(self):
            for factory, title, content in self._shotBarSpecs:
                factory(
                    title,
                    content,
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    duration=-1,
                    position=InfoBarPosition.TOP,
                    parent=self,
                )

    stage = _ShotInfoBarStage(outer)
    sl = QVBoxLayout(stage)
    sl.setContentsMargins(22, 214, 22, 18)
    sl.setSpacing(10)
    stage.setObjectName(_shot_page_name("InfoBarManagerStage"))
    stage.setMinimumHeight(360)
    sl.addWidget(SubtitleLabel(_L("项目同步工作区", "Project Sync Workspace"), stage))
    body = BodyLabel(
        _L("内容区域位于消息条堆叠区下方，顶部空间由 InfoBarManager 管理。", "Content sits below the stacked message area managed by InfoBarManager."),
        stage,
    )
    body.setWordWrap(True)
    sl.addWidget(body)
    form_row = QHBoxLayout()
    form_row.setSpacing(10)
    combo = ComboBox(stage)
    combo.addItems([_L("完整同步", "Full sync"), _L("增量同步", "Incremental sync"), _L("仅元数据", "Metadata only")])
    form_row.addWidget(combo, 0)
    edit = LineEdit(stage)
    edit.setPlaceholderText(_L("工作区名称…", "Workspace name…"))
    edit.setText(_L("一号仓库", "Warehouse 01"))
    form_row.addWidget(edit, 1)
    form_row.addWidget(PrimaryPushButton(_L("开始同步", "Start Sync"), stage, FluentIcon.SYNC))
    sl.addLayout(form_row)
    bar = ProgressBar(stage)
    bar.setValue(64)
    sl.addWidget(bar)
    sl.addWidget(CaptionLabel(_L("当前进度 64% · 128 / 200 个文件已校验", "Progress 64% · 128 / 200 files validated"), stage))
    row.addWidget(stage, 1)

    side, sl2 = _shot_card(outer, margins=(16, 14, 16, 14), spacing=8)
    side.setFixedWidth(292)
    sl2.addWidget(StrongBodyLabel(_L("消息条位置", "InfoBar Positions"), side))
    for pos in InfoBarPosition:
        sl2.addWidget(
            Tag(pos.name, variant="ACCENT" if pos.name == "TOP" else "NEUTRAL", parent=side),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
    sl2.addSpacing(4)
    sl2.addWidget(StrongBodyLabel(_L("管理器参数", "Manager Parameters"), side))
    from fluentkit.components.widgets.info_bar import TopInfoBarManager

    if not isinstance(getattr(TopInfoBarManager, "_instance", None), TopInfoBarManager):
        TopInfoBarManager._instance = None
    manager = InfoBarManager.make(InfoBarPosition.TOP)
    _shot_kv(side, sl2, "堆叠间距", "Stack spacing", f"{getattr(manager, 'spacing', 16)} px")
    _shot_kv(side, sl2, "屏幕边距", "Screen margin", f"{getattr(manager, 'margin', 24)} px")
    _shot_kv(side, sl2, "当前活动位置", "Active position", "TOP")
    _shot_kv(side, sl2, "消息条数量", "Queued bars", 3)
    sl2.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)

    stage._shotBarSpecs = [
        (InfoBar.success, _L("同步完成", "Sync complete"), _L("128 个文件已更新到工作区。", "128 files were updated in the workspace.")),
        (InfoBar.warning, _L("注意", "Heads up"), _L("仍有 2 个文件等待校验。", "2 files are still waiting for validation.")),
        (InfoBar.error, _L("失败", "Failed"), _L("1 个文件的校验未通过。", "1 file failed validation.")),
    ]
    return outer


def _shot_theme_panel(is_dark: bool):
    from fluentkit import (
        BodyLabel,
        CheckBox,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        SimpleCardWidget,
        StrongBodyLabel,
        SwitchButton,
        Tag,
        TagVariant,
    )

    card = SimpleCardWidget()
    card.setObjectName(_shot_page_name("ThemePanel"))
    lay = QVBoxLayout(card)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("工作区面板", "Workspace Panel"), card))
    head.addStretch(1)
    head.addWidget(
        Tag(
            _L("深色", "Dark") if is_dark else _L("浅色", "Light"),
            variant=TagVariant.ACCENT if is_dark else TagVariant.INFO,
            parent=card,
        )
    )
    lay.addLayout(head)
    note = BodyLabel(
        _L("相同控件在深色 / 浅色主题下的实际渲染。", "The same controls rendered under the dark / light theme."),
        card,
    )
    note.setWordWrap(True)
    lay.addWidget(note)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    btn_row.addWidget(PrimaryPushButton(_L("主要操作", "Primary"), card, FluentIcon.ACCEPT))
    btn_row.addWidget(PushButton(_L("次要操作", "Secondary"), card))
    btn_row.addStretch(1)
    lay.addLayout(btn_row)
    edit = LineEdit(card)
    edit.setPlaceholderText(_L("输入文本预览主题外观…", "Type text to preview theme styling…"))
    edit.setText(_L("Fluent 主题预览", "Fluent Theme Preview"))
    lay.addWidget(edit)
    row2 = QHBoxLayout()
    row2.setSpacing(8)
    chk = CheckBox(_L("自动保存", "Auto save"), card)
    chk.setChecked(True)
    row2.addWidget(chk)
    sw = SwitchButton(card)
    sw.setOnText(_L("开", "On"))
    sw.setOffText(_L("关", "Off"))
    sw.setChecked(True)
    row2.addWidget(sw)
    row2.addWidget(Tag(_L("已启用", "Enabled"), variant=TagVariant.SUCCESS, parent=card))
    row2.addStretch(1)
    lay.addLayout(row2)
    bar = ProgressBar(card)
    bar.setValue(68)
    lay.addWidget(bar)
    return card


def _preview_set_theme_real(parent=None):
    from fluentkit import CaptionLabel, Tag, Theme, qconfig, setTheme, setThemeColor

    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    pm_light = _shot_grab(_shot_theme_panel(False), (430, 250), wait_ms=160)
    setTheme(Theme.DARK, save=False)
    pm_dark = _shot_grab(_shot_theme_panel(True), (430, 250), wait_ms=160)
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    _wait_ui(40)

    outer, lay = _page(
        "setTheme 全局主题切换",
        "setTheme Global Theme Switching",
        "通过 setTheme(Theme.LIGHT / DARK) 切换全局明暗主题，同一组 FluentKit 控件即时呈现两套外观。",
        "Switches the global light/dark theme through setTheme(Theme.LIGHT / DARK) and shows the same FluentKit controls in both appearances.",
        parent,
    )
    strip = QHBoxLayout()
    strip.setSpacing(10)
    current = getattr(qconfig.theme, "value", str(qconfig.theme))
    for zh, en, active in (("浅色", "Light", current == "Light"), ("深色", "Dark", current == "Dark"), ("跟随系统", "Auto", current == "Auto")):
        strip.addWidget(Tag(_L(zh, en), variant="ACCENT" if active else "NEUTRAL", parent=outer))
    strip.addStretch(1)
    strip.addWidget(CaptionLabel(f"Theme.{current} · qconfig.themeMode", outer))
    lay.addLayout(strip)

    row = QHBoxLayout()
    row.setSpacing(14)
    for pm, code, zh, en in (
        (pm_light, "Theme.LIGHT", "浅色主题", "Light theme"),
        (pm_dark, "Theme.DARK", "深色主题", "Dark theme"),
    ):
        col = QVBoxLayout()
        col.setSpacing(6)
        if pm is not None and not pm.isNull():
            col.addWidget(_pm_label(outer, pm, max_width=442), 0, Qt.AlignmentFlag.AlignHCenter)
        cap_row = QHBoxLayout()
        cap_row.setSpacing(8)
        cap_row.addWidget(Tag(code, parent=outer))
        cap_row.addWidget(CaptionLabel(_L(zh, en), outer))
        cap_row.addStretch(1)
        col.addLayout(cap_row)
        row.addLayout(col, 1)
    lay.addLayout(row)
    lay.addWidget(
        CaptionLabel(
            _L("setTheme(Theme.AUTO) 可跟随系统主题，切换后由 ThemeManager 统一刷新样式表。", "setTheme(Theme.AUTO) follows the system theme; ThemeManager refreshes every managed stylesheet."),
            outer,
        )
    )
    return outer


def _shot_accent_panel(name_zh: str, name_en: str, hex_color: str):
    from fluentkit import (
        BodyLabel,
        CheckBox,
        FluentIcon,
        InfoBadge,
        PrimaryPushButton,
        ProgressBar,
        SimpleCardWidget,
        Slider,
        StrongBodyLabel,
        SwitchButton,
        Tag,
        TagVariant,
    )

    card = SimpleCardWidget()
    card.setObjectName(_shot_page_name("AccentPanel"))
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 12, 16, 12)
    lay.setSpacing(7)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(_shot_swatch(card, hex_color, (18, 18), 5))
    head.addWidget(StrongBodyLabel(f"{_L(name_zh, name_en)} · {hex_color}", card))
    head.addStretch(1)
    head.addWidget(Tag(_L("强调色", "Accent"), variant=TagVariant.ACCENT, parent=card))
    lay.addLayout(head)
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(PrimaryPushButton(_L("应用", "Apply"), card, FluentIcon.ACCEPT))
    chk = CheckBox(_L("记住选择", "Remember"), card)
    chk.setChecked(True)
    row.addWidget(chk)
    sw = SwitchButton(card)
    sw.setOnText(_L("开", "On"))
    sw.setOffText(_L("关", "Off"))
    sw.setChecked(True)
    row.addWidget(sw)
    row.addWidget(InfoBadge.attension("3", parent=card))
    row.addStretch(1)
    lay.addLayout(row)
    slider = Slider(Qt.Orientation.Horizontal, card)
    slider.setRange(0, 100)
    slider.setValue(64)
    lay.addWidget(slider)
    bar = ProgressBar(card)
    bar.setValue(64)
    lay.addWidget(bar)
    note = BodyLabel(_L("按钮、滑块、开关与徽标共享当前主题色。", "Buttons, slider, switch and badge share the active accent color."), card)
    note.setWordWrap(True)
    lay.addWidget(note)
    return card


def _preview_set_theme_color_real(parent=None):
    from PySide6.QtWidgets import QGridLayout

    from fluentkit import CaptionLabel, Tag, setThemeColor

    accents = (
        ("#009faa", "青蓝", "Teal"),
        ("#2563eb", "蓝色", "Blue"),
        ("#d83b01", "橙色", "Orange"),
        ("#7c3aed", "紫色", "Violet"),
    )
    shots = []
    for hex_color, zh, en in accents:
        setThemeColor(hex_color, save=False)
        _wait_ui(30)
        shot = _shot_grab(_shot_accent_panel(zh, en, hex_color), (430, 190), wait_ms=140)
        shots.append((shot, hex_color, zh, en))
    setThemeColor("#009faa", save=False)
    _wait_ui(40)

    outer, lay = _page(
        "setThemeColor 主题强调色",
        "setThemeColor Accent Colors",
        "通过 setThemeColor 切换主强调色，同一组控件分别呈现青蓝、蓝、橙、紫四套强调色外观。",
        "Switches the primary accent through setThemeColor and shows the same controls in teal, blue, orange and violet.",
        parent,
    )
    grid = QGridLayout()
    grid.setHorizontalSpacing(14)
    grid.setVerticalSpacing(8)
    for idx, (pm, hex_color, zh, en) in enumerate(shots):
        cell = QVBoxLayout()
        cell.setSpacing(4)
        if pm is not None and not pm.isNull():
            cell.addWidget(_pm_label(outer, pm, max_width=440), 0, Qt.AlignmentFlag.AlignHCenter)
        cap = QHBoxLayout()
        cap.setSpacing(6)
        cap.addWidget(_shot_swatch(outer, hex_color, (14, 14), 4))
        cap.addWidget(Tag(hex_color, parent=outer))
        cap.addWidget(CaptionLabel(_L(zh, en), outer))
        cap.addStretch(1)
        cell.addLayout(cap)
        grid.addLayout(cell, idx // 2, idx % 2)
    lay.addLayout(grid)
    lay.addWidget(
        CaptionLabel(
            _L("setThemeColor 同步刷新 PrimaryPushButton、Slider、SwitchButton、ProgressBar 与 InfoBadge。", "setThemeColor refreshes PrimaryPushButton, Slider, SwitchButton, ProgressBar and InfoBadge together."),
            outer,
        )
    )
    return outer


def _preview_qconfig_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        ColorSettingCard,
        ComboBoxSettingCard,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        SettingCard,
        SettingCardGroup,
        StrongBodyLabel,
        Tag,
        qconfig,
    )

    outer, lay = _page(
        "QConfig 全局配置",
        "QConfig Global Configuration",
        "QConfig 单例管理主题模式、主题色、字体族与窗口材质，设置卡片直接绑定对应配置项。",
        "The QConfig singleton manages theme mode, accent color, font families and window material, with setting cards bound to each config item.",
        parent,
    )
    group = SettingCardGroup(_L("外观配置", "Appearance Configuration"), outer)
    mode_texts = [_L("浅色", "Light"), _L("深色", "Dark"), _L("跟随系统", "Auto")]
    group.addSettingCard(
        ComboBoxSettingCard(
            qconfig.themeMode,
            FluentIcon.BRIGHTNESS,
            _L("主题模式", "Theme mode"),
            _L("切换全局明暗主题并立即生效。", "Switch the global light/dark theme and apply immediately."),
            mode_texts,
            parent=outer,
        )
    )
    group.addSettingCard(
        ColorSettingCard(
            qconfig.themeColor,
            FluentIcon.PALETTE,
            _L("主题色", "Accent color"),
            _L("用于主要按钮、开关与进度条的主强调色。", "Primary accent used by primary buttons, switches and progress bars."),
            parent=outer,
        )
    )
    material_options = list(qconfig.windowMaterial.options)
    material_labels = {
        "auto": _L("自动 (auto)", "Auto (auto)"),
        "solid": _L("实色 (solid)", "Solid (solid)"),
        "mica": _L("云母 (mica)", "Mica (mica)"),
        "mica_alt": _L("云母 Alt (mica_alt)", "Mica Alt (mica_alt)"),
        "acrylic": _L("亚克力 (acrylic)", "Acrylic (acrylic)"),
        "high_contrast": _L("高对比度 (high_contrast)", "High Contrast (high_contrast)"),
    }
    material_texts = [material_labels.get(str(opt), str(opt)) for opt in material_options]
    group.addSettingCard(
        ComboBoxSettingCard(
            qconfig.windowMaterial,
            FluentIcon.VIEW,
            _L("窗口材质", "Window material"),
            _L("顶层窗口使用的原生材质模式。", "Native material mode applied to top-level windows."),
            material_texts,
            parent=outer,
        )
    )
    group.addSettingCard(
        SettingCard(
            FluentIcon.FONT,
            _L("字体族", "Font families"),
            ", ".join(str(x) for x in qconfig.get(qconfig.fontFamilies)),
            parent=outer,
        )
    )
    group.adjustSize()
    lay.addWidget(group)

    bottom = QHBoxLayout()
    bottom.setSpacing(12)
    summary, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    sl.addWidget(StrongBodyLabel(_L("当前配置值", "Current Config Values"), summary))
    _shot_kv(summary, sl, "主题模式", "Theme mode", str(qconfig.get(qconfig.themeMode).value))
    _shot_kv(summary, sl, "主题色", "Accent color", qconfig.get(qconfig.themeColor).name())
    _shot_kv(summary, sl, "窗口材质", "Window material", str(qconfig.get(qconfig.windowMaterial)))
    _shot_kv(summary, sl, "配置文件", "Config file", qconfig.file.as_posix())
    bottom.addWidget(summary, 1)

    preview, pl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    pl.addWidget(StrongBodyLabel(_L("实时控件预览", "Live Control Preview"), preview))
    prow = QHBoxLayout()
    prow.setSpacing(8)
    prow.addWidget(PrimaryPushButton(_L("应用", "Apply"), preview, FluentIcon.ACCEPT))
    edit = LineEdit(preview)
    edit.setPlaceholderText(_L("输入内容…", "Type here…"))
    edit.setText(_L("QConfig 预览", "QConfig Preview"))
    prow.addWidget(edit, 1)
    pl.addLayout(prow)
    bar = ProgressBar(preview)
    bar.setValue(72)
    pl.addWidget(bar)
    pl.addWidget(Tag(f"themeMode={qconfig.get(qconfig.themeMode).value}", parent=preview))
    bottom.addWidget(preview, 1)
    lay.addLayout(bottom)
    return outer


def _preview_qconfig_singleton_real(parent=None):
    import json

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        ColorSettingCard,
        ComboBoxSettingCard,
        FluentIcon,
        PlainTextEdit,
        PrimaryPushButton,
        RangeSettingCard,
        SettingCardGroup,
        StrongBodyLabel,
        SwitchSettingCard,
        Tag,
        TagVariant,
        qconfig,
    )
    from fluentkit.common.config import (
        BoolValidator,
        ColorConfigItem,
        ConfigItem,
        OptionsConfigItem,
        OptionsValidator,
        RangeConfigItem,
        RangeValidator,
    )

    outer, lay = _page(
        "qconfig 单例与校验",
        "qconfig Singleton & Validators",
        "qconfig 以单例读写 JSON 配置，并通过 BoolValidator / OptionsValidator / RangeValidator 校正非法输入。",
        "qconfig reads and writes JSON configuration as a singleton and corrects invalid input with BoolValidator, OptionsValidator and RangeValidator.",
        parent,
    )
    scale_item = RangeConfigItem("Workspace", "UiScalePercent", 100, RangeValidator(80, 150))
    language_item = OptionsConfigItem("Workspace", "Language", "en_US", OptionsValidator(["zh_CN", "en_US", "ja_JP"]))
    autosave_item = ConfigItem("Workspace", "AutoSave", True, BoolValidator())
    accent_item = ColorConfigItem("Workspace", "PreviewAccent", "#009faa")

    group = SettingCardGroup(_L("配置项与校验器", "Config Items & Validators"), outer)
    group.addSettingCard(SwitchSettingCard(FluentIcon.SAVE, _L("自动保存", "Auto save"), _L("变更后写回 JSON 配置文件。", "Write changed values back to the JSON config file."), autosave_item, parent=outer))
    group.addSettingCard(RangeSettingCard(scale_item, FluentIcon.ZOOM, _L("界面缩放 (%)", "UI scale (%)"), _L("合法范围 80–150，越界自动夹取。", "Valid range 80-150; out-of-range values are clamped."), parent=outer))
    lang_texts = (
        ["简体中文 (zh_CN)", "English (en_US)", "日本語 (ja_JP)"]
        if not is_english()
        else ["Simplified Chinese (zh_CN)", "English (en_US)", "Japanese (ja_JP)"]
    )
    group.addSettingCard(ComboBoxSettingCard(language_item, FluentIcon.LANGUAGE, _L("界面语言", "Language"), _L("由 OptionsValidator 限制可选值。", "Allowed values are constrained by OptionsValidator."), lang_texts, parent=outer))
    group.addSettingCard(ColorSettingCard(accent_item, FluentIcon.PALETTE, _L("预览强调色", "Preview accent"), _L("ColorValidator 保证十六进制颜色合法。", "ColorValidator guarantees a valid hex color."), parent=outer))
    group.adjustSize()
    lay.addWidget(group)

    bottom = QHBoxLayout()
    bottom.setSpacing(12)
    validators, vl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    vl.addWidget(StrongBodyLabel(_L("校验结果", "Validator Results"), validators))
    range_v = RangeValidator(80, 150)
    options_v = OptionsValidator(["zh_CN", "en_US", "ja_JP"])
    bool_v = BoolValidator()
    rows = (
        ("范围校验 200", "Range 200", f"{range_v.validate(200)} → {range_v.correct(200)}", TagVariant.WARNING),
        ("选项校验 fr_FR", "Options fr_FR", f"{options_v.validate('fr_FR')} → {options_v.correct('fr_FR')}", TagVariant.WARNING),
        ("布尔校验 yes", "Boolean yes", f"{bool_v.validate('yes')} → {bool_v.correct('yes')}", TagVariant.SUCCESS),
        ("序列化 UiScalePercent", "Serialize UiScalePercent", repr(scale_item.serialize()), TagVariant.INFO),
    )
    for zh, en, value, variant in rows:
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(CaptionLabel(_L(zh, en), validators))
        r.addStretch(1)
        r.addWidget(Tag(value, variant=variant, parent=validators))
        vl.addLayout(r)
    vl.addWidget(BodyLabel(_L("非法输入会被校正为最近的合法值。", "Invalid input is corrected to the nearest valid value."), validators))
    vl.addStretch(1)
    bottom.addWidget(validators, 1)

    cfg_card, cl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    cl.addWidget(StrongBodyLabel(_L("配置文件 JSON", "Config File JSON"), cfg_card))
    cl.addWidget(CaptionLabel(f"qconfig.file = {qconfig.file.as_posix()}", cfg_card))
    editor = PlainTextEdit(cfg_card)
    editor.setReadOnly(True)
    editor.setMinimumHeight(120)
    editor.setPlainText(json.dumps(qconfig.toDict(), ensure_ascii=False, indent=2))
    cl.addWidget(editor, 1)
    prow = QHBoxLayout()
    prow.addWidget(PrimaryPushButton(_L("读取配置", "Load"), cfg_card, FluentIcon.FOLDER))
    prow.addWidget(CaptionLabel("qconfig.toDict()", cfg_card))
    prow.addStretch(1)
    cl.addLayout(prow)
    bottom.addWidget(cfg_card, 1)
    lay.addLayout(bottom)
    return outer


def _preview_design_tokens_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        CheckBox,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
    )
    from fluentkit.common.design_tokens import (
        DensityMode,
        MotionToken,
        SemanticColor,
        colorToQss,
        designMetric,
        designMetrics,
        motionDuration,
        semanticColor,
        setWidgetDensity,
        widgetDensity,
    )

    outer, lay = _page(
        "DesignTokens 设计令牌与样式助手",
        "Design Tokens & Style Helpers",
        "语义色、尺寸密度、动效时长与排版令牌的可视化面板，全部数值由 designTokens 实时解析。",
        "A live dashboard of semantic colors, density metrics, motion durations and typography tokens resolved from designTokens.",
        parent,
    )
    color_row = QHBoxLayout()
    color_row.setSpacing(8)
    for token in (SemanticColor.ACCENT, SemanticColor.SUCCESS, SemanticColor.WARNING, SemanticColor.ERROR, SemanticColor.FOCUS_RING):
        color = semanticColor(token)
        card, cl = _shot_card(outer, margins=(10, 8, 10, 8), spacing=4)
        cl.addWidget(_shot_swatch(card, color.name(), (44, 22), 5))
        cl.addWidget(StrongBodyLabel(token.name.replace("_", " ").title(), card))
        cl.addWidget(CaptionLabel(color.name(), card))
        color_row.addWidget(card, 1)
    lay.addLayout(color_row)

    mid = QHBoxLayout()
    mid.setSpacing(12)
    density_card, dl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    dl.addWidget(StrongBodyLabel(_L("密度令牌", "Density Tokens"), density_card))
    drow = QHBoxLayout()
    drow.setSpacing(10)
    for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
        panel = CardWidget(density_card)
        panel.setObjectName(_shot_page_name("DensityPanel"))
        setWidgetDensity(panel, mode)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(10, 8, 10, 8)
        pl.setSpacing(5)
        pl.addWidget(StrongBodyLabel(mode.name.title(), panel))
        pl.addWidget(PrimaryPushButton(_L("应用", "Apply"), panel, FluentIcon.ACCEPT))
        edit = LineEdit(panel)
        edit.setPlaceholderText(_L("输入…", "Input…"))
        pl.addWidget(edit)
        chk = CheckBox(_L("选项", "Option"), panel)
        chk.setChecked(True)
        pl.addWidget(chk)
        m = designMetrics(mode)
        pl.addWidget(CaptionLabel(f"h={m.get('controlHeight')} · row={m.get('tableRowHeight')} · gap={m.get('spacing')}", panel))
        drow.addWidget(panel, 1)
    dl.addLayout(drow)
    dl.addWidget(CaptionLabel(f"widgetDensity() = {widgetDensity(outer).value} · controlHeight = {designMetric('controlHeight', widget=outer)}", density_card))
    mid.addWidget(density_card, 3)

    motion_card, ml = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    ml.addWidget(StrongBodyLabel(_L("动效令牌", "Motion Tokens"), motion_card))
    for token in (MotionToken.PRESS, MotionToken.HOVER, MotionToken.MENU, MotionToken.PAGE, MotionToken.DRAWER):
        ms = motionDuration(token)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(CaptionLabel(token.name, motion_card), 0)
        bar = ProgressBar(motion_card)
        bar.setRange(0, 300)
        bar.setValue(min(300, int(ms)))
        bar.setFixedHeight(8)
        r.addWidget(bar, 1)
        r.addWidget(CaptionLabel(f"{ms} ms", motion_card), 0)
        ml.addLayout(r)
    ml.addWidget(CaptionLabel(f"MotionToken.SKELETON = {motionDuration(MotionToken.SKELETON)} ms", motion_card))
    ml.addStretch(1)
    mid.addWidget(motion_card, 2)
    lay.addLayout(mid)

    helper_card, hl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    hl.addWidget(StrongBodyLabel(_L("样式助手", "Style Helpers"), helper_card))
    typo = QHBoxLayout()
    typo.setSpacing(16)
    typo.addWidget(SubtitleLabel("SubtitleLabel", helper_card))
    typo.addWidget(BodyLabel(_L("正文令牌示例", "Body token sample"), helper_card))
    typo.addWidget(CaptionLabel(_L("说明文字令牌", "Caption token sample"), helper_card))
    typo.addStretch(1)
    hl.addLayout(typo)
    qss = colorToQss(semanticColor(SemanticColor.ACCENT))
    hl.addWidget(BodyLabel(f"colorToQss(ACCENT) → {qss}", helper_card))
    tag_row = QHBoxLayout()
    tag_row.setSpacing(8)
    tag_row.addWidget(Tag("SemanticColor", parent=helper_card))
    tag_row.addWidget(Tag("MotionToken", parent=helper_card))
    tag_row.addWidget(Tag("DensityMode", parent=helper_card))
    tag_row.addStretch(1)
    hl.addLayout(tag_row)
    lay.addWidget(helper_card)
    return outer


def _preview_window_material_apis_real(parent=None):
    from fluentkit import BodyLabel, CaptionLabel, StrongBodyLabel, Tag
    from fluentkit.common.material_policy import (
        MaterialMode,
        probe_environment,
        probe_system_constraints,
    )
    from fluentkit.common.material_surface import (
        SurfaceRole,
        SurfaceState,
        control_state_spec,
        effective_material,
        surface_cache_stats,
        surface_spec,
    )

    outer, lay = _page(
        "WindowMaterialAPIs 材质与表面解析",
        "WindowMaterialAPIs",
        "展示 MaterialPolicy 环境探测、七类表面角色与七种控件状态的解析结果，全部取色与材质来自真实解析器。",
        "Shows MaterialPolicy environment probes, seven surface roles and seven control states resolved by the live surface resolver.",
        parent,
    )
    env = probe_environment()
    constraints = probe_system_constraints()
    effective = effective_material(outer)
    top, tl = _shot_card(outer, margins=(16, 10, 16, 10), spacing=5)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("材质策略探测", "Material Policy Probe"), top))
    head.addWidget(Tag(f"platform={env.platform}", parent=top))
    head.addWidget(Tag(f"qpa={env.qpaPlatform}", parent=top))
    head.addWidget(Tag(f"effective={effective}", parent=top))
    head.addStretch(1)
    tl.addLayout(head)
    info_row = QHBoxLayout()
    info_row.setSpacing(8)
    for zh, en, value in (
        ("支持 Mica", "Supports Mica", str(env.supportsMica)),
        ("支持 Mica Alt", "Supports Mica Alt", str(env.supportsMicaAlt)),
        ("支持 Acrylic", "Supports Acrylic", str(env.supportsAcrylic)),
        ("高对比度", "High contrast", str(constraints.highContrast)),
        ("透明合成", "Transparency", str(constraints.transparencyEnabled)),
        ("省电模式", "Power saver", str(constraints.powerSaver)),
    ):
        info_row.addWidget(CaptionLabel(_L(zh, en), top))
        info_row.addWidget(BodyLabel(value, top))
    info_row.addStretch(1)
    tl.addLayout(info_row)
    modes = QHBoxLayout()
    modes.setSpacing(8)
    for mode in (MaterialMode.SOLID, MaterialMode.MICA, MaterialMode.MICA_ALT, MaterialMode.ACRYLIC, MaterialMode.HIGH_CONTRAST):
        modes.addWidget(Tag(mode.value, parent=top))
    modes.addStretch(1)
    tl.addLayout(modes)
    lay.addWidget(top)

    row = QHBoxLayout()
    row.setSpacing(12)
    roles_card, rl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    rl.addWidget(StrongBodyLabel(_L("表面角色 SurfaceRole", "Surface Roles · SurfaceRole"), roles_card))
    for role in SurfaceRole:
        spec = surface_spec(outer, role, SurfaceState.NORMAL)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(_shot_swatch(roles_card, spec.background.name(), (20, 20), 4))
        r.addWidget(BodyLabel(role.name, roles_card), 1)
        r.addWidget(CaptionLabel(f"{spec.background.name()} · r={spec.radius} · {getattr(spec, 'material', 'solid')}", roles_card))
        rl.addLayout(r)
    row.addWidget(roles_card, 1)

    states_card, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    sl.addWidget(StrongBodyLabel(_L("控件状态 SurfaceState", "Control States · SurfaceState"), states_card))
    state_flags = (
        (SurfaceState.NORMAL, {}),
        (SurfaceState.HOVER, {"hovered": True}),
        (SurfaceState.PRESSED, {"pressed": True}),
        (SurfaceState.FOCUS, {"focused": True}),
        (SurfaceState.SELECTED, {"selected": True}),
        (SurfaceState.DISABLED, {"disabled": True}),
        (SurfaceState.ERROR, {"error": True}),
    )
    for state, flags in state_flags:
        spec = control_state_spec(outer, SurfaceRole.INPUT, **flags)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(_shot_swatch(states_card, spec.background.name(), (20, 20), 4))
        r.addWidget(BodyLabel(state.name, states_card), 1)
        r.addWidget(CaptionLabel(f"{spec.background.name()} · border {spec.border.name()}", states_card))
        sl.addLayout(r)
    row.addWidget(states_card, 1)
    lay.addLayout(row)
    cache = surface_cache_stats()
    lay.addWidget(
        CaptionLabel(
            f"surface_cache_stats() · hits={cache.get('hits', 0)} · misses={cache.get('misses', 0)} · entries={cache.get('entries', 0)}",
            outer,
        )
    )
    return outer


def _preview_fluent_translator_real(parent=None):
    from PySide6.QtCore import QLocale

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CheckBox,
        ComboBox,
        FluentIcon,
        FluentTranslator,
        LineEdit,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        Tag,
    )

    outer, lay = _page(
        "FluentTranslator 多语言翻译器",
        "FluentTranslator",
        "FluentTranslator 根据 QLocale 加载对应 .qm 资源，界面可在线查看各语言资源加载状态与本地化控件。",
        "FluentTranslator loads the matching .qm resource for a QLocale and shows load status per language alongside localized controls.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)
    left, ll = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    left.setFixedWidth(340)
    ll.addWidget(StrongBodyLabel(_L("应用语言", "Application Language"), left))
    lang_combo = ComboBox(left)
    if is_english():
        lang_combo.addItems(["English (en_US)", "Simplified Chinese (zh_CN)", "Japanese (ja_JP)"])
    else:
        lang_combo.addItems(["简体中文 (zh_CN)", "English (en_US)", "日本語 (ja_JP)"])
    lang_combo.setCurrentIndex(0)
    ll.addWidget(lang_combo)
    ll.addWidget(CaptionLabel(_L("翻译资源状态", "Translation Resources"), left))
    locales = (
        (QLocale(QLocale.Language.Chinese, QLocale.Country.China), "zh_CN"),
        (QLocale(QLocale.Language.English, QLocale.Country.UnitedStates), "en_US"),
        (QLocale(QLocale.Language.Japanese, QLocale.Country.Japan), "ja_JP"),
    )
    for loc, tag in locales:
        translator = FluentTranslator(loc)
        loaded = not translator.isEmpty()
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(_shot_swatch(left, "#009faa" if loaded else "#8a8a8a", (10, 10), 5))
        r.addWidget(BodyLabel(f":/qm/i18n/fluentkit.{tag}.qm", left), 1)
        r.addWidget(Tag(_L("已加载", "Loaded") if loaded else _L("缺失", "Missing"), variant="SUCCESS" if loaded else "WARNING", parent=left))
        ll.addLayout(r)
    ll.addWidget(CaptionLabel("FluentTranslator(locale) · app.installTranslator(translator)", left))
    ll.addStretch(1)
    row.addWidget(left, 0)

    right, rl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    rl.addWidget(StrongBodyLabel(_L("本地化控件预览", "Localized Controls"), right))
    note = BodyLabel(
        _L("切换语言后，按钮、占位文本与提示都会随翻译资源更新。", "Buttons, placeholders and hints update from the translation resource when the language changes."),
        right,
    )
    note.setWordWrap(True)
    rl.addWidget(note)
    btns = QHBoxLayout()
    btns.setSpacing(8)
    btns.addWidget(PrimaryPushButton(_L("保存更改", "Save changes"), right, FluentIcon.SAVE))
    btns.addWidget(PushButton(_L("取消", "Cancel"), right))
    btns.addStretch(1)
    rl.addLayout(btns)
    edit = LineEdit(right)
    edit.setPlaceholderText(_L("搜索文档、命令或设置…", "Search documents, commands or settings…"))
    edit.setText(_L("语言偏好设置", "Language preferences"))
    rl.addWidget(edit)
    opts = QHBoxLayout()
    opts.setSpacing(12)
    chk1 = CheckBox(_L("记住语言选择", "Remember choice"), right)
    chk1.setChecked(True)
    chk2 = CheckBox(_L("重启后生效", "Apply after restart"), right)
    opts.addWidget(chk1)
    opts.addWidget(chk2)
    opts.addStretch(1)
    rl.addLayout(opts)
    tags = QHBoxLayout()
    tags.setSpacing(8)
    tags.addWidget(Tag("QTranslator", parent=right))
    tags.addWidget(Tag("QLocale", parent=right))
    tags.addWidget(Tag(".qm resource", parent=right))
    tags.addStretch(1)
    rl.addLayout(tags)
    rl.addWidget(CaptionLabel(_L("支持 zh_CN / en_US / ja_JP 及 ar / es / pl / ru 回退。", "Supports zh_CN / en_US / ja_JP with ar / es / pl / ru fallbacks."), right))
    row.addWidget(right, 1)
    lay.addLayout(row)
    return outer


def _preview_app_workflows_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        CommandBar,
        Action,
        FluentDataGrid,
        FluentIcon,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
        TagVariant,
    )
    from fluentkit.components.widgets.data_grid import DataColumn, DataColumnType
    from examples.app_workflows.drop_import_pipeline_app import ItemImportStatus, PipelinePhase

    outer, lay = _page(
        "AppWorkflows 端到端业务工作流",
        "AppWorkflows",
        "聚合分页批量编辑、拖拽导入流水线、远程选择器与异步表单向导四个真实业务页面的工作流中心。",
        "A workflow hub combining paged batch editing, a drop-import pipeline, remote selectors and an async form wizard.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)

    side, sl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=8)
    side.setFixedWidth(232)
    sl.addWidget(StrongBodyLabel(_L("工作流列表", "Workflows"), side))
    workflows = (
        ("分页批量编辑", "Paged batch edit", FluentIcon.FILTER),
        ("拖拽导入流水线", "Drop import pipeline", FluentIcon.FOLDER),
        ("远程选择器对照", "Remote selector", FluentIcon.SEARCH),
        ("异步表单向导", "Async form wizard", FluentIcon.EDIT),
    )
    for idx, (zh, en, icon) in enumerate(workflows):
        btn = (
            PrimaryPushButton(_L(zh, en), side, icon)
            if idx == 1
            else PushButton(_L(zh, en), side, icon)
        )
        btn.setFixedHeight(38)
        sl.addWidget(btn)
    sl.addSpacing(4)
    sl.addWidget(CaptionLabel(_L("examples.app_workflows · 10 项导出", "examples.app_workflows · 10 exports"), side))
    sl.addWidget(CaptionLabel(_L("4 对 Page / Window 组合页面", "4 Page / Window page pairs"), side))
    sl.addStretch(1)
    row.addWidget(side, 0)

    main, ml = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(SubtitleLabel(_L("拖拽导入流水线", "Drop Import Pipeline"), main))
    head.addStretch(1)
    head.addWidget(Tag(f"phase={PipelinePhase.IMPORT_RUNNING.value}", variant="ACCENT", parent=main))
    ml.addLayout(head)
    bar = CommandBar(main)
    bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    for icon, zh, en in (
        (FluentIcon.ADD, "浏览文件", "Browse Files"),
        (FluentIcon.FILTER, "预检校验", "Preflight"),
        (FluentIcon.PLAY, "开始导入", "Start Import"),
        (FluentIcon.SYNC, "仅重试失败项", "Retry Failed"),
    ):
        bar.addAction(Action(icon, _L(zh, en)))
    ml.addWidget(bar)

    cols = [
        DataColumn(key="name", title=_L("文件", "File"), columnType=DataColumnType.TEXT, width=230),
        DataColumn(key="kind", title=_L("类型", "Type"), columnType=DataColumnType.TEXT, width=110),
        DataColumn(key="size", title=_L("大小", "Size"), columnType=DataColumnType.TEXT, width=90),
        DataColumn(key="status", title=_L("状态", "Status"), columnType=DataColumnType.TEXT, width=140),
    ]
    records = [
        {"id": 1, "name": "warehouse_scan.pcd", "kind": _L("点云", "Point cloud"), "size": "4.2 MB", "status": _L("已导入", "Imported")},
        {"id": 2, "name": "calibration.csv", "kind": "CSV", "size": "18 KB", "status": _L("已导入", "Imported")},
        {"id": 3, "name": "zones.json", "kind": "JSON", "size": "2 KB", "status": _L("已导入", "Imported")},
        {"id": 4, "name": "ground_truth.las", "kind": "LAS", "size": "36 MB", "status": _L("失败 · 可重试", "Failed · retryable")},
        {"id": 5, "name": "legacy_notes.docx", "kind": _L("文档", "Document"), "size": "96 KB", "status": _L("预检拒绝", "Rejected by preflight")},
    ]
    grid = FluentDataGrid(
        columns=cols,
        records=records,
        checkable=False,
        editable=False,
        idField="id",
        showToolbar=False,
        showFooter=False,
        emptyTitle=_L("暂无文件", "No files"),
        emptyDescription=_L("拖拽文件到此处开始导入。", "Drop files here to start importing."),
        noResultsTitle=_L("未找到文件", "No matching files"),
        noResultsDescription=_L("调整筛选条件后重试。", "Adjust the filter and try again."),
        parent=main,
    )
    grid.setMinimumHeight(212)
    ml.addWidget(grid, 1)

    progress_row = QHBoxLayout()
    progress_row.setSpacing(10)
    progress = ProgressBar(main)
    progress.setValue(62)
    progress_row.addWidget(progress, 1)
    progress_row.addWidget(Tag(_L("3 / 5 已导入", "3 / 5 imported"), variant="INFO", parent=main))
    ml.addLayout(progress_row)

    status_row = QHBoxLayout()
    status_row.setSpacing(6)
    for label, variant in (
        (ItemImportStatus.SUCCEEDED.value, "SUCCESS"),
        (ItemImportStatus.FAILED.value, "ERROR"),
        (ItemImportStatus.SKIPPED_INVALID.value, "WARNING"),
    ):
        status_row.addWidget(Tag(label, variant=getattr(TagVariant, variant), parent=main))
    status_row.addStretch(1)
    status_row.addWidget(CaptionLabel(_L("5 个文件中 1 个失败、1 个被预检拒绝、3 个已导入", "1 failed, 1 rejected by preflight and 3 imported out of 5 files"), main))
    ml.addLayout(status_row)
    row.addWidget(main, 1)
    lay.addLayout(row)
    return outer


def _preview_request_epoch_guard_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        FluentIcon,
        PrimaryPushButton,
        SearchLineEdit,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.data_workspace import RequestEpochGuard

    outer, lay = _page(
        "RequestEpochGuard 代次校验守卫",
        "RequestEpochGuard",
        "为异步搜索分配递增代次令牌，自动丢弃乱序返回的旧响应，仅接受当前代次的结果。",
        "Issues monotonic epoch tokens for async searches, drops out-of-order stale responses and accepts only the current epoch.",
        parent,
    )
    guard = RequestEpochGuard()
    tokens = [(query, guard.begin("search")) for query in ("war", "ware", "warehouse")]
    stale_tokens = []
    for query, token in tokens[:-1]:
        stale_tokens.append((query, token, guard.accept(token)))
    current_token = guard.activeToken("search")
    accepted = guard.accept(current_token)
    stats = guard.stats()

    search_card, scl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    srow = QHBoxLayout()
    srow.setSpacing(10)
    edit = SearchLineEdit(search_card)
    edit.setText("warehouse")
    edit.setFixedHeight(36)
    srow.addWidget(edit, 1)
    srow.addWidget(PrimaryPushButton(_L("搜索", "Search"), search_card, FluentIcon.SEARCH))
    scl.addLayout(srow)
    cap = QHBoxLayout()
    cap.setSpacing(8)
    cap.addWidget(Tag(f"scope=search", parent=search_card))
    cap.addWidget(Tag(f"epoch=#{current_token.epoch if current_token else 0}", variant="SUCCESS", parent=search_card))
    cap.addWidget(CaptionLabel(f"accept(current) = {accepted}", search_card))
    cap.addStretch(1)
    scl.addLayout(cap)
    lay.addWidget(search_card)

    row = QHBoxLayout()
    row.setSpacing(12)
    results, rl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    rl.addWidget(StrongBodyLabel(_L("当前结果（epoch #3）", "Current Results (epoch #3)"), results))
    for name, meta in (
        ("warehouse_layout.fcs", _L("工程文件 · 4.2 MB", "Project file · 4.2 MB")),
        ("warehouse_scan.pcd", _L("点云工程 · 12,840 点", "Point cloud · 12,840 points")),
        ("warehouse_zones.geojson", _L("功能区配置 · 6 个区域", "Zones config · 6 regions")),
        ("warehouse_manifest.json", _L("清单文件 · 2 KB", "Manifest · 2 KB")),
    ):
        item, item_lay = _shot_card(results, margins=(12, 8, 12, 8), spacing=2)
        ir = QHBoxLayout()
        ir.setSpacing(8)
        ir.addWidget(StrongBodyLabel(name, item), 1)
        ir.addWidget(Tag(f"epoch #{current_token.epoch if current_token else 3}", variant="SUCCESS", parent=item))
        item_lay.addLayout(ir)
        item_lay.addWidget(CaptionLabel(meta, item))
        rl.addWidget(item)
    rl.addStretch(1)
    row.addWidget(results, 1)

    stale, stl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    stale.setFixedWidth(300)
    stl.addWidget(StrongBodyLabel(_L("被丢弃的过期响应", "Discarded Stale Responses"), stale))
    for query, token, ok in stale_tokens:
        item, item_lay = _shot_card(stale, margins=(12, 8, 12, 8), spacing=2)
        ir = QHBoxLayout()
        ir.setSpacing(8)
        ir.addWidget(BodyLabel(f"query: {query}", item), 1)
        ir.addWidget(Tag(f"epoch #{token.epoch}", variant="WARNING", parent=item))
        item_lay.addLayout(ir)
        item_lay.addWidget(CaptionLabel(f"accept(token) = {ok} · {_L('已丢弃', 'dropped')}", item))
        stl.addWidget(item)
    stale_note = BodyLabel(
        _L("最新请求会递增代次；旧代次返回时被 accept() 拒绝并计入 staleDroppedCount。", "Newer requests bump the epoch; older completions are rejected by accept() and counted in staleDroppedCount."),
        stale,
    )
    stale_note.setWordWrap(True)
    stl.addWidget(stale_note)
    stl.addStretch(1)
    row.addWidget(stale, 0)
    lay.addLayout(row)

    stat_row = QHBoxLayout()
    stat_row.setSpacing(10)
    for zh, en, key in (
        ("已发起", "Started", "started"),
        ("已接受", "Accepted", "accepted"),
        ("已取消", "Cancelled", "cancelled"),
        ("过期丢弃", "Stale dropped", "staleDroppedCount"),
        ("活动作用域", "Active scopes", "activeScopes"),
    ):
        stat_row.addWidget(_shot_stat(outer, zh, en, stats.get(key, 0)), 1)
    lay.addLayout(stat_row)
    return outer


def _preview_request_token_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.data_workspace import RequestEpochGuard

    outer, lay = _page(
        "RequestToken 请求令牌生命周期",
        "RequestToken",
        "RequestToken 是不可变的 scope + epoch 令牌，可被取代、释放或取消，并在各作用域独立追踪。",
        "RequestToken is an immutable scope + epoch token that can be superseded, released or cancelled and is tracked per scope.",
        parent,
    )
    guard = RequestEpochGuard()
    t1 = guard.begin("search")
    t2 = guard.begin("search")
    guard.accept(t2)
    p1 = guard.begin("preflight")
    released = guard.release(p1)
    e1 = guard.begin("export")
    cancelled = guard.cancel("export")
    stats = guard.stats()
    rows = (
        (t1, "SUPERSEDED", "由更新代次取代", "Superseded by newer epoch", "NEUTRAL"),
        (t2, "CURRENT", "当前有效令牌", "Active token", "SUCCESS"),
        (p1, "RELEASED", "正常完成并释放", "Released after completion", "INFO"),
        (e1, "CANCELLED", "用户取消", "Cancelled by user", "WARNING"),
    )
    row = QHBoxLayout()
    row.setSpacing(12)
    table, tl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    tl.addWidget(StrongBodyLabel(_L("令牌列表", "Token List"), table))
    header = QHBoxLayout()
    header.setSpacing(10)
    for zh, en, stretch in (("令牌", "Token", 3), ("作用域", "Scope", 1), ("代次", "Epoch", 1), ("状态", "Status", 2)):
        lbl = CaptionLabel(_L(zh, en), table)
        header.addWidget(lbl, stretch)
    tl.addLayout(header)
    for token, status, desc_zh, desc_en, variant in rows:
        item, item_lay = _shot_card(table, margins=(12, 8, 12, 8), spacing=2)
        r = QHBoxLayout()
        r.setSpacing(10)
        r.addWidget(BodyLabel(f"RequestToken(scope={token.scope!r}, epoch={token.epoch})", item), 3)
        r.addWidget(BodyLabel(token.scope, item), 1)
        r.addWidget(BodyLabel(str(token.epoch), item), 1)
        r.addWidget(Tag(status, variant=getattr(__import__("fluentkit").TagVariant, variant), parent=item), 2)
        item_lay.addLayout(r)
        item_lay.addWidget(CaptionLabel(f"{_L(desc_zh, desc_en)} · isCurrent={guard.isCurrent(token)}", item))
        tl.addWidget(item)
    tl.addWidget(CaptionLabel(f"release(preflight) = {released} · cancel(export) = {cancelled}", table))
    row.addWidget(table, 1)

    detail, dl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    detail.setFixedWidth(312)
    dl.addWidget(StrongBodyLabel(_L("当前令牌详情", "Active Token Detail"), detail))
    active = guard.activeToken("search")
    _shot_kv(detail, dl, "作用域", "Scope", active.scope if active else "—", strong=True)
    _shot_kv(detail, dl, "代次", "Epoch", active.epoch if active else 0, strong=True)
    _shot_kv(detail, dl, "search 当前代次", "search current epoch", guard.currentEpoch("search"))
    _shot_kv(detail, dl, "preflight 当前代次", "preflight current epoch", guard.currentEpoch("preflight"))
    _shot_kv(detail, dl, "export 当前代次", "export current epoch", guard.currentEpoch("export"))
    dl.addSpacing(4)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    btn_row.addWidget(PrimaryPushButton(_L("新代次", "Begin Epoch"), detail, FluentIcon.SYNC))
    btn_row.addWidget(PushButton(_L("取消", "Cancel"), detail))
    dl.addLayout(btn_row)
    token_note = BodyLabel(_L("RequestToken 为 frozen dataclass，不随代次更新原地变化。", "RequestToken is a frozen dataclass and never mutates in place."), detail)
    token_note.setWordWrap(True)
    dl.addWidget(token_note)
    dl.addStretch(1)
    row.addWidget(detail, 0)
    lay.addLayout(row)

    stat_row = QHBoxLayout()
    stat_row.setSpacing(10)
    for zh, en, key in (
        ("已发起", "Started", "started"),
        ("已接受", "Accepted", "accepted"),
        ("已取消", "Cancelled", "cancelled"),
        ("过期丢弃", "Stale dropped", "staleDroppedCount"),
        ("活动作用域", "Active scopes", "activeScopes"),
    ):
        stat_row.addWidget(_shot_stat(outer, zh, en, stats.get(key, 0)), 1)
    lay.addLayout(stat_row)
    return outer


def _preview_submission_lock_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CheckBox,
        ComboBox,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
    )
    from fluentkit.components.data_workspace import SubmissionLock

    outer, lay = _page(
        "SubmissionLock 幂等提交锁",
        "SubmissionLock",
        "防止重复或并发提交：同一 key 在 in-flight 与 committed 阶段都会拒绝重复获取。",
        "Prevents duplicate or concurrent submissions: the same key rejects re-acquisition while in-flight or committed.",
        parent,
    )
    lock = SubmissionLock()
    first = lock.acquire("shipment:2027-01")
    duplicate = lock.acquire("shipment:2027-01")
    preview = lock.acquire("shipment:preview")
    lock.complete("shipment:preview", succeeded=True)
    stats = lock.stats()

    row = QHBoxLayout()
    row.setSpacing(12)
    form, fl = _shot_card(outer, margins=(18, 14, 18, 14), spacing=10)
    fl.addWidget(SubtitleLabel(_L("发货单提交", "Shipment Submission"), form))
    name_row = QHBoxLayout()
    name_row.setSpacing(8)
    name_row.addWidget(CaptionLabel(_L("仓库", "Warehouse"), form), 0)
    name_edit = LineEdit(form)
    name_edit.setText(_L("一号仓库", "Warehouse 01"))
    name_row.addWidget(name_edit, 1)
    fl.addLayout(name_row)
    prio_row = QHBoxLayout()
    prio_row.setSpacing(8)
    prio_row.addWidget(CaptionLabel(_L("优先级", "Priority"), form), 0)
    prio = ComboBox(form)
    prio.addItems([_L("普通", "Normal"), _L("高", "High"), _L("加急", "Urgent")])
    prio.setCurrentIndex(1)
    prio_row.addWidget(prio, 0)
    prio_row.addStretch(1)
    fl.addLayout(prio_row)
    chk = CheckBox(_L("提交后通知审核人", "Notify reviewers after submit"), form)
    chk.setChecked(True)
    fl.addWidget(chk)
    bar = ProgressBar(form)
    bar.setValue(62)
    fl.addWidget(bar)
    action_row = QHBoxLayout()
    action_row.setSpacing(8)
    submit = PrimaryPushButton(_L("提交中…", "Submitting…"), form, FluentIcon.UPDATE)
    submit.setEnabled(False)
    action_row.addWidget(submit)
    action_row.addWidget(Tag(_L("已锁定", "Locked"), variant="WARNING", parent=form))
    action_row.addStretch(1)
    fl.addLayout(action_row)
    fl.addWidget(CaptionLabel(_L("key=shipment:2027-01 · acquire() 返回 True 后进入 in-flight", "key=shipment:2027-01 · acquire() returned True and entered in-flight"), form))
    row.addWidget(form, 1)

    state, sl = _shot_card(outer, margins=(16, 14, 16, 14), spacing=6)
    state.setFixedWidth(312)
    sl.addWidget(StrongBodyLabel(_L("锁状态", "Lock State"), state))
    _shot_kv(state, sl, "首次获取", "First acquire", str(first), strong=True)
    _shot_kv(state, sl, "重复获取", "Duplicate acquire", str(duplicate), strong=True)
    _shot_kv(state, sl, "预览草稿获取", "Draft acquire", str(preview))
    sl.addSpacing(4)
    for key, zh, en, variant in (
        ("shipment:2027-01", "进行中", "In flight", "WARNING"),
        ("shipment:preview", "已提交", "Committed", "SUCCESS"),
    ):
        item, item_lay = _shot_card(state, margins=(10, 6, 10, 6), spacing=2)
        ir = QHBoxLayout()
        ir.setSpacing(8)
        ir.addWidget(BodyLabel(key, item), 1)
        ir.addWidget(Tag(_L(zh, en), variant=variant, parent=item))
        item_lay.addLayout(ir)
        item_lay.addWidget(
            CaptionLabel(
                f"inFlight={lock.isInFlight(key)} · committed={lock.isCommitted(key)}",
                item,
            )
        )
        sl.addWidget(item)
    sl.addSpacing(4)
    for zh, en, key in (
        ("已接受", "Accepted", "accepted"),
        ("拒绝（进行中）", "Rejected in-flight", "rejectedInFlight"),
        ("拒绝（重复）", "Rejected duplicate", "rejectedDuplicate"),
        ("进行中", "In flight", "inFlightCount"),
        ("已提交", "Committed", "committedCount"),
    ):
        _shot_kv(state, sl, zh, en, stats.get(key, 0))
    sl.addStretch(1)
    row.addWidget(state, 0)
    lay.addLayout(row)
    return outer


def _preview_async_paged_window_cache_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentDataGrid,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.data_workspace import AsyncPagedWindowCache, RequestEpochGuard
    from fluentkit.components.widgets.data_grid import DataColumn, DataColumnType

    outer, lay = _page(
        "AsyncPagedWindowCache 有界分页缓存",
        "AsyncPagedWindowCache",
        "带代次令牌的有界 LRU 分页缓存：仅保留最近三页，超出容量的页面自动淘汰并统计命中与缺失。",
        "Bounded LRU page cache with epoch tokens: keeps the latest three pages, evicts overflow pages and tracks hits and misses.",
        parent,
    )
    guard = RequestEpochGuard()
    cache = AsyncPagedWindowCache(totalCount=1000, pageSize=20, maxCachedPages=3, guard=guard)

    def provider(offset, limit, done):
        done(
            [
                {
                    "id": i + 1,
                    "name": f"asset_{i + 1:04d}.pcd",
                    "kind": _L("点云", "Point cloud") if i % 3 else _L("网格", "Mesh"),
                    "owner": "vision" if i % 2 else "qa",
                }
                for i in range(offset, offset + limit)
            ]
        )

    for page in (0, 1, 2):
        cache.requestPage(page, provider)
    cache.requestPage(1, provider)
    cache.requestPage(3, provider)
    stats = cache.stats()
    rows = cache.peekPage(3) or []

    top = QHBoxLayout()
    top.setSpacing(8)
    top.addWidget(PushButton(_L("上一页", "Previous"), outer, FluentIcon.LEFT_ARROW))
    top.addWidget(StrongBodyLabel(_L("第 4 页 / 共 50 页", "Page 4 of 50"), outer))
    top.addWidget(CaptionLabel(_L("行 61–80 / 1000", "Rows 61-80 of 1000"), outer))
    top.addWidget(PushButton(_L("下一页", "Next"), outer, FluentIcon.RIGHT_ARROW))
    top.addStretch(1)
    top.addWidget(Tag(f"max {stats.get('maxCachedPages')} pages × {stats.get('pageSize')} rows", parent=outer))
    lay.addLayout(top)

    row = QHBoxLayout()
    row.setSpacing(12)
    grid_card, gl = _shot_card(outer, margins=(12, 12, 12, 12), spacing=8)
    cols = [
        DataColumn(key="id", title="ID", columnType=DataColumnType.NUMBER, width=60),
        DataColumn(key="name", title=_L("名称", "Name"), columnType=DataColumnType.TEXT, width=200),
        DataColumn(key="kind", title=_L("类型", "Kind"), columnType=DataColumnType.TEXT, width=110),
        DataColumn(key="owner", title=_L("负责人", "Owner"), columnType=DataColumnType.TEXT, width=90),
    ]
    grid = FluentDataGrid(
        columns=cols,
        records=rows,
        checkable=False,
        editable=False,
        idField="id",
        showToolbar=False,
        showFooter=False,
        emptyTitle=_L("该页尚未缓存", "Page not cached"),
        emptyDescription=_L("请求页面后会写入有界缓存。", "Requesting a page fills the bounded cache."),
        noResultsTitle=_L("无匹配记录", "No matching records"),
        noResultsDescription=_L("调整关键词后重试。", "Try a different keyword."),
        parent=grid_card,
    )
    grid.setMinimumHeight(230)
    gl.addWidget(grid, 1)
    gl.addWidget(CaptionLabel(_L("第 4 页数据来自 AsyncPagedWindowCache.peekPage(3)", "Page 4 data comes from AsyncPagedWindowCache.peekPage(3)"), grid_card))
    row.addWidget(grid_card, 1)

    state, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    state.setFixedWidth(300)
    sl.addWidget(StrongBodyLabel(_L("缓存状态", "Cache State"), state))
    for page in range(5):
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(CaptionLabel(f"page {page}", state), 1)
        cached = cache.isPageCached(page)
        r.addWidget(Tag(_L("已缓存", "Cached") if cached else _L("未缓存", "Evicted"), variant="SUCCESS" if cached else "NEUTRAL", parent=state))
        sl.addLayout(r)
    sl.addSpacing(4)
    for zh, en, key in (
        ("总行数", "Total rows", "totalCount"),
        ("每页行数", "Page size", "pageSize"),
        ("最大缓存页", "Max pages", "maxCachedPages"),
        ("常驻页", "Resident pages", "residentPages"),
        ("常驻行", "Resident rows", "residentItems"),
        ("命中", "Hits", "hits"),
        ("缺失", "Misses", "misses"),
        ("淘汰", "Evictions", "evictions"),
        ("过期丢弃", "Stale dropped", "staleDroppedCount"),
    ):
        _shot_kv(state, sl, zh, en, stats.get(key, 0))
    sl.addStretch(1)
    row.addWidget(state, 0)
    lay.addLayout(row)
    outer.pagedCache = cache
    return outer


def _preview_close_decision_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        CardWidget,
        FluentIcon,
        IconWidget,
        MessageBoxBase,
        PushButton,
        StrongBodyLabel,
        SubtitleLabel,
        Tag,
    )
    from fluentkit.components.workspace import CloseDecision

    class _CloseConfirmDialog(MessageBoxBase):
        def __init__(self, p=None):
            super().__init__(p)
            self.widget.setMinimumWidth(480)
            head = QHBoxLayout()
            head.setSpacing(8)
            icon = IconWidget(FluentIcon.SAVE, self)
            icon.setFixedSize(20, 20)
            head.addWidget(icon)
            head.addWidget(SubtitleLabel(_L("未保存的更改", "Unsaved Changes"), self), 1)
            self.viewLayout.addLayout(head)
            body = BodyLabel(
                _L(
                    "文档 “warehouse_layout.md” 存在未保存的修改。关闭前是否保存？",
                    "The document \"warehouse_layout.md\" has unsaved changes. Save before closing?",
                ),
                self,
            )
            body.setWordWrap(True)
            self.viewLayout.addWidget(body)
            summary = CardWidget(self)
            cl = QVBoxLayout(summary)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(3)
            cl.addWidget(CaptionLabel(_L("文档 ID：doc-2 · 草稿已暂存 · 修改时间 10:42", "Document ID: doc-2 · Draft cached · Modified 10:42"), summary))
            cl.addWidget(CaptionLabel(_L("保存将写入当前文件；放弃将丢弃未保存修改。", "Save writes the current file; Discard drops unsaved changes."), summary))
            self.viewLayout.addWidget(summary)
            self.yesButton.setText(_L("保存", "Save"))
            self.cancelButton.setText(_L("取消", "Cancel"))
            self.discardButton = PushButton(_L("放弃", "Discard"), self.buttonGroup)
            self.discardButton.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect, True)
            self.buttonLayout.insertWidget(1, self.discardButton, 1, Qt.AlignmentFlag.AlignVCenter)

    dlg = _CloseConfirmDialog()
    pm = _shot_grab(dlg, (600, 360), wait_ms=320)

    outer, lay = _page(
        "CloseDecision 脏文档关闭确认",
        "CloseDecision",
        "关闭存在未保存修改的文档时，promptDirtyDocumentClose 返回 SAVE / DISCARD / CANCEL 三种决策。",
        "When closing a dirty document, promptDirtyDocumentClose returns the SAVE, DISCARD or CANCEL decision.",
        parent,
    )
    if pm is not None and not pm.isNull():
        lay.addWidget(_pm_label(outer, pm, max_width=660), 0, Qt.AlignmentFlag.AlignHCenter)
    row = QHBoxLayout()
    row.setSpacing(10)
    for decision, zh, en, desc_zh, desc_en, variant in (
        (CloseDecision.SAVE, "保存", "Save", "先保存文档，再关闭页签。", "Save the document, then close the tab.", "SUCCESS"),
        (CloseDecision.DISCARD, "放弃", "Discard", "丢弃修改并直接关闭。", "Drop changes and close immediately.", "WARNING"),
        (CloseDecision.CANCEL, "取消", "Cancel", "保持文档打开并保留脏标记。", "Keep the document open with its dirty marker.", "NEUTRAL"),
    ):
        card, cl = _shot_card(outer, margins=(12, 10, 12, 10), spacing=4)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(StrongBodyLabel(_L(zh, en), card))
        head.addStretch(1)
        head.addWidget(Tag(f"{decision.name} = {decision.value}", variant=variant, parent=card))
        cl.addLayout(head)
        desc = BodyLabel(_L(desc_zh, desc_en), card)
        desc.setWordWrap(True)
        cl.addWidget(desc)
        row.addWidget(card, 1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel(_L("DocumentTabView.setCloseConfirmHandler 可接管此确认流程。", "DocumentTabView.setCloseConfirmHandler can take over this confirmation flow."), outer))
    return outer


def _preview_document_record_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import DocumentTabView

    outer, lay = _page(
        "DocumentRecord 文档记录",
        "DocumentRecord",
        "DocumentTabView 为每个文档页签维护独立的 DocumentRecord：标题、脏状态、可关闭性、草稿与视图状态。",
        "DocumentTabView keeps an independent DocumentRecord per tab: title, dirty flag, closability, draft and view state.",
        parent,
    )
    tabs = DocumentTabView(interactiveClosePrompt=False)
    tabs.setMinimumHeight(290)
    tabs.setMinimumWidth(540)
    docs = (
        ("doc-1", "warehouse_layout.md", "仓库布局", "Warehouse Layout", "主工作区文档内容。", "Primary workspace document content.", FluentIcon.DOCUMENT, False, True, {}, {"zoom": 100}),
        ("doc-2", "calibration.csv", "标定数据", "Calibration Data", "标定结果表格的草稿视图。", "Draft view of calibration rows.", FluentIcon.EDIT, True, True, {"cursor": 12, "range": "A4:C9"}, {"zoom": 125, "panel": "layers"}),
        ("doc-3", "scene_config.json", "场景配置", "Scene Config", "图层与相机配置。", "Layer and camera configuration.", FluentIcon.FOLDER, False, True, {}, {"panel": "inspector"}),
        ("doc-4", "release_notes.md", "发布说明", "Release Notes", "固定页签，不可关闭。", "Pinned tab that cannot be closed.", FluentIcon.BOOK_SHELF, False, False, {}, {}),
    )
    for doc_id, title, t_zh, t_en, b_zh, b_en, icon, dirty, closable, draft, view_state in docs:
        page = _doc_page(doc_id, t_zh, t_en, b_zh, b_en)
        tabs.openDocument(
            doc_id,
            page,
            title,
            docType="spreadsheet" if title.endswith(".csv") else "document",
            icon=icon,
            dirty=dirty,
            closable=closable,
            draft=draft or None,
            viewState=view_state,
            meta={"source": "workspace"},
        )
    tabs.activateDocument("doc-2")

    row = QHBoxLayout()
    row.setSpacing(12)
    row.addWidget(tabs, 1)
    active = tabs.activeDocument()
    side, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    side.setFixedWidth(322)
    sl.addWidget(StrongBodyLabel(_L("当前文档记录", "Active Document Record"), side))
    if active is not None:
        _shot_kv(side, sl, "documentId", "documentId", active.documentId, strong=True)
        _shot_kv(side, sl, "title", "title", active.title)
        _shot_kv(side, sl, "docType", "docType", active.docType)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(CaptionLabel("dirty", side), 1)
        r.addWidget(Tag(str(active.dirty), variant="WARNING" if active.dirty else "SUCCESS", parent=side))
        sl.addLayout(r)
        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(CaptionLabel("closable", side), 1)
        r2.addWidget(Tag(str(active.closable), variant="INFO" if active.closable else "NEUTRAL", parent=side))
        sl.addLayout(r2)
        _shot_kv(side, sl, "draft 键", "draft keys", ", ".join(active.draft.keys()) if active.draft else "—")
        _shot_kv(side, sl, "viewState 键", "viewState keys", ", ".join(active.viewState.keys()) if active.viewState else "—")
    sl.addSpacing(4)
    sl.addWidget(StrongBodyLabel(_L("全部页签", "All Tabs"), side))
    for rec in tabs.documents():
        r = QHBoxLayout()
        r.setSpacing(6)
        r.addWidget(BodyLabel(rec.title, side), 1)
        if rec.dirty:
            r.addWidget(Tag(_L("脏", "Dirty"), variant="WARNING", parent=side))
        if not rec.closable:
            r.addWidget(Tag(_L("固定", "Pinned"), variant="INFO", parent=side))
        sl.addLayout(r)
    sl.addWidget(CaptionLabel(f"{len(tabs.documents())} records · active={tabs.activeDocumentId()}", side))
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)
    outer.documentTabs = tabs
    return outer


def _preview_preset_store_real(parent=None):
    import tempfile
    from pathlib import Path

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import (
        DocumentSnapshot,
        PresetStore,
        ScreenReference,
        WORKSPACE_SCHEMA_VERSION,
        WorkspaceSnapshot,
    )

    outer, lay = _page(
        "PresetStore 工作区预设库",
        "PresetStore",
        "PresetStore 管理带 schema 版本的工作区预设快照，可原子保存到文件并安全重新加载。",
        "PresetStore manages schema-versioned workspace presets, saves them atomically to disk and reloads them safely.",
        parent,
    )
    tmp = tempfile.TemporaryDirectory(prefix="liber_presets_")

    def _cleanup():
        try:
            tmp.cleanup()
        except Exception:
            pass

    outer.cleanup = _cleanup

    store = PresetStore()
    presets = (
        ("default", "默认工作区", "Default Layout", ["layers", "properties"], [("doc-1", "warehouse_layout.md", False), ("doc-2", "calibration.csv", True)]),
        ("analysis", "分析工作区", "Analysis Layout", ["layers", "log"], [("doc-3", "scene_config.json", False)]),
        ("review", "评审工作区", "Review Layout", ["properties", "log"], [("doc-4", "release_notes.md", False), ("doc-5", "review_checklist.md", True)]),
    )
    for idx, (pid, name_zh, name_en, docks, docs) in enumerate(presets):
        snap = WorkspaceSnapshot(
            presetId=pid,
            presetName=_L(name_zh, name_en),
            dockNames=list(docks),
            documents=[
                DocumentSnapshot(documentId=did, title=title, dirty=dirty, order=i)
                for i, (did, title, dirty) in enumerate(docs)
            ],
            activeDocumentId=docs[0][0],
            screens=[ScreenReference(name="DISPLAY1", x=0, y=0, w=1920, h=1080, primary=True)],
            metadata={"index": idx},
        )
        store.savePreset(snap)
    store_path = store.saveToFile(Path(tmp.name) / "workspace-presets.json")
    reloaded = PresetStore()
    reloaded_ok = reloaded.loadFromFile(store_path)
    file_size = store_path.stat().st_size if store_path.is_file() else 0

    row = QHBoxLayout()
    row.setSpacing(12)
    library, ll = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    ll.addWidget(StrongBodyLabel(_L("预设库", "Preset Library"), library))
    for snap in store.listPresets():
        item, item_lay = _shot_card(library, margins=(12, 8, 12, 8), spacing=3)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(StrongBodyLabel(str(snap.presetName), item), 1)
        head.addWidget(Tag(f"schema v{snap.schemaVersion}", variant="INFO", parent=item))
        item_lay.addLayout(head)
        item_lay.addWidget(
            CaptionLabel(
                _L(
                    f"{snap.presetId} · {len(snap.dockNames)} 个停靠面板 · {len(snap.documents)} 个文档 · {len(snap.screens)} 个屏幕",
                    f"{snap.presetId} · {len(snap.dockNames)} docks · {len(snap.documents)} documents · {len(snap.screens)} screens",
                ),
                item,
            )
        )
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        btn_row.addWidget(PushButton(_L("加载", "Load"), item, FluentIcon.FOLDER))
        btn_row.addWidget(PushButton(_L("重命名", "Rename"), item, FluentIcon.EDIT))
        btn_row.addWidget(PushButton(_L("删除", "Delete"), item, FluentIcon.DELETE))
        btn_row.addStretch(1)
        item_lay.addLayout(btn_row)
        ll.addWidget(item)
    ll.addStretch(1)
    row.addWidget(library, 1)

    storage, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    storage.setFixedWidth(310)
    sl.addWidget(StrongBodyLabel(_L("持久化状态", "Persistence State"), storage))
    _shot_kv(storage, sl, "Schema 版本", "Schema version", store.toDict().get("schemaVersion"))
    _shot_kv(storage, sl, "预设数量", "Preset count", len(store.presetIds()))
    _shot_kv(storage, sl, "预设文件", "Preset file", store_path.name)
    _shot_kv(storage, sl, "文件大小", "File size", f"{file_size} B")
    r = QHBoxLayout()
    r.setSpacing(8)
    r.addWidget(CaptionLabel(_L("重新加载", "Reload file"), storage), 1)
    r.addWidget(Tag(str(reloaded_ok), variant="SUCCESS" if reloaded_ok else "ERROR", parent=storage))
    sl.addLayout(r)
    _shot_kv(storage, sl, "重载预设", "Reloaded presets", ", ".join(reloaded.presetIds()))
    _shot_kv(storage, sl, "保留的未知版本", "Preserved unknown", len(store.preservedRawPresets()))
    _shot_kv(storage, sl, "警告数量", "Warnings", len(store.warnings()))
    preset_note = BodyLabel(
        _L("文件写入使用原子替换，遇到损坏或未知版本时保留内存中的既有预设。", "Writes use atomic replacement and keep in-memory presets intact on corrupt or unknown versions."),
        storage,
    )
    preset_note.setWordWrap(True)
    sl.addWidget(preset_note)
    sl.addStretch(1)
    row.addWidget(storage, 0)
    lay.addLayout(row)
    outer.presetStore = store
    return outer


def _preview_workspace_snapshot_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentDockHost,
        FluentDockWidget,
        FluentIcon,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import (
        DocumentTabView,
        WorkspaceManager,
        WorkspaceSnapshot,
    )

    outer, lay = _page(
        "WorkspaceSnapshot 工作区快照",
        "WorkspaceSnapshot",
        "从真实停靠宿主与文档页签捕获版本化工作区快照，记录停靠面板、文档、屏幕参考与布局状态。",
        "Captures a versioned workspace snapshot from a live dock host and document tabs, recording docks, documents, screens and layout state.",
        parent,
    )
    row = QHBoxLayout()
    row.setSpacing(12)
    host = FluentDockHost(outer)
    host.setMinimumSize(520, 340)
    left_dock = FluentDockWidget(_L("图层面板", "Layers"), host, objectName="shotSnapLayersDock")
    left_dock.setWidget(_doc_page("snapLayers", "图层", "Layers", "点云图层与可见性控制。", "Point cloud layers and visibility."))
    right_dock = FluentDockWidget(_L("属性面板", "Properties"), host, objectName="shotSnapPropsDock")
    right_dock.setWidget(_doc_page("snapProps", "属性", "Properties", "当前图层属性与坐标。", "Active layer properties and coordinates."))
    host.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left_dock)
    host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, right_dock)
    tabs = DocumentTabView(interactiveClosePrompt=False)
    tabs.openDocument("doc-1", _doc_page("snapDoc1", "仓库布局", "Warehouse Layout", "工作区文档内容。", "Workspace document content."), "warehouse_layout.md", icon=FluentIcon.DOCUMENT)
    tabs.openDocument("doc-2", _doc_page("snapDoc2", "标定数据", "Calibration Data", "标定数据草稿。", "Calibration draft."), "calibration.csv", dirty=True, icon=FluentIcon.EDIT)
    host.setCentralWidget(tabs)
    manager = WorkspaceManager(dockHost=host, documentTabs=tabs)
    snap = manager.captureSnapshot("review", _L("评审工作区", "Review Workspace"))
    roundtrip_ok = False
    try:
        roundtrip_ok = WorkspaceSnapshot.fromJson(snap.toJson()).schemaVersion == snap.schemaVersion
    except Exception:
        roundtrip_ok = False
    row.addWidget(host, 1)

    side, sl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    side.setFixedWidth(330)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("快照内容", "Snapshot Contents"), side), 1)
    head.addWidget(Tag(f"v{snap.schemaVersion}", variant="INFO", parent=side))
    sl.addLayout(head)
    _shot_kv(side, sl, "presetId", "presetId", snap.presetId)
    _shot_kv(side, sl, "名称", "name", snap.presetName)
    _shot_kv(side, sl, "停靠面板", "dockNames", ", ".join(snap.dockNames))
    _shot_kv(side, sl, "活动文档", "activeDocumentId", snap.activeDocumentId or "—")
    _shot_kv(side, sl, "布局状态字节", "layout bytes", len(snap.layoutStateBytes()))
    _shot_kv(side, sl, "悬停自愈", "roundtrip", str(roundtrip_ok))
    sl.addSpacing(2)
    sl.addWidget(CaptionLabel(_L("文档快照", "Document Snapshots"), side))
    for doc in snap.documents:
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(BodyLabel(f"{doc.documentId} · {doc.title}", side), 1)
        if doc.dirty:
            r.addWidget(Tag(_L("脏", "Dirty"), variant="WARNING", parent=side))
        sl.addLayout(r)
    sl.addWidget(CaptionLabel(_L("屏幕参考", "Screen References"), side))
    for screen in snap.screens:
        sl.addWidget(BodyLabel(f"{screen.name or 'DISPLAY'} · {screen.w}x{screen.h}{' · primary' if screen.primary else ''}", side))
    sl.addWidget(CaptionLabel(_L("captureSnapshot() 捕获以上字段", "captureSnapshot() captured the fields above"), side))
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)
    outer.workspaceSnapshot = snap
    return outer


def _preview_undo_command_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        TextEdit,
    )
    from fluentkit.components.workspace import UndoCommand, UndoStack

    outer, lay = _page(
        "UndoCommand 撤销命令",
        "UndoCommand",
        "UndoCommand 封装可逆操作的标签与 undoFn / redoFn，由 UndoStack 记录并在编辑器内容上真实执行。",
        "UndoCommand wraps a reversible operation with a label plus undoFn/redoFn, pushed to UndoStack and executed against the editor content.",
        parent,
    )
    texts = [
        _L("一号仓库布局", "Warehouse 01 Layout"),
        _L("一号仓库布局\n区域：备货区 A", "Warehouse 01 Layout\nZone: Staging A"),
        _L("一号仓库布局\n区域：备货区 A\n填充：#24A0ED", "Warehouse 01 Layout\nZone: Staging A\nFill: #24A0ED"),
    ]
    stack = UndoStack(maxDepth=20)
    editor = TextEdit(outer)
    editor.setReadOnly(True)
    editor.setPlainText(texts[0])
    editor.setFixedHeight(150)

    def record(idx: int, label: str):
        prev, cur = texts[idx - 1], texts[idx]
        stack.push(
            UndoCommand(
                label=label,
                undoFn=lambda: editor.setPlainText(prev),
                redoFn=lambda: editor.setPlainText(cur),
            ),
            execute=True,
        )

    record(1, _L("添加备货区 A", "Add zone Staging A"))
    record(2, _L("设置填充 #24A0ED", "Set fill #24A0ED"))
    stack.undo()

    row = QHBoxLayout()
    row.setSpacing(12)
    editor_card, el = _shot_card(outer, margins=(16, 12, 16, 12), spacing=8)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("场景文档", "Scene Document"), editor_card), 1)
    head.addWidget(PrimaryPushButton(_L("撤销", "Undo"), editor_card, FluentIcon.LEFT_ARROW))
    head.addWidget(PushButton(_L("重做", "Redo"), editor_card, FluentIcon.RIGHT_ARROW))
    el.addLayout(head)
    el.addWidget(editor)
    el.addWidget(CaptionLabel(f"undoCount={stack.undoCount()} · redoCount={stack.redoCount()}", editor_card))
    row.addWidget(editor_card, 1)

    detail, dl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=5)
    detail.setFixedWidth(316)
    dl.addWidget(StrongBodyLabel(_L("栈顶命令", "Top Command"), detail))
    _shot_kv(detail, dl, "待撤销命令", "Undo label", stack.undoText() or "—", strong=True)
    _shot_kv(detail, dl, "待重做命令", "Redo label", stack.redoText() or "—", strong=True)
    _shot_kv(detail, dl, "mergeId", "mergeId", "—")
    _shot_kv(detail, dl, "可撤销", "canUndo", str(stack.canUndo()))
    _shot_kv(detail, dl, "可重做", "canRedo", str(stack.canRedo()))
    _shot_kv(detail, dl, "最大深度", "maxDepth", stack.maxDepth())
    dl.addWidget(
        BodyLabel(
            _L("撤销执行 undoFn 恢复上一状态，重做执行 redoFn 重新应用。", "Undo runs undoFn to restore the previous state; redo runs redoFn to apply it again."),
            detail,
        )
    )
    dl.addStretch(1)
    row.addWidget(detail, 0)
    lay.addLayout(row)

    stat_row = QHBoxLayout()
    stat_row.setSpacing(10)
    for zh, en, value in (
        ("可撤销步数", "Undo depth", stack.undoCount()),
        ("可重做步数", "Redo depth", stack.redoCount()),
        ("命令总数", "Total commands", 2),
        ("栈容量", "Max depth", stack.maxDepth()),
    ):
        stat_row.addWidget(_shot_stat(outer, zh, en, value), 1)
    lay.addLayout(stat_row)
    outer.undoStack = stack
    return outer


def _preview_undo_redo_manager_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PrimaryPushButton,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import UndoRedoManager

    outer, lay = _page(
        "UndoRedoManager 多文档撤销管理",
        "UndoRedoManager",
        "UndoRedoManager 按文档 ID 隔离多个 UndoStack，切换活动文档并支持宏命令合并为单步撤销。",
        "UndoRedoManager isolates an UndoStack per document ID, switches the active document and merges macro commands into one undo step.",
        parent,
    )
    manager = UndoRedoManager(maxDepth=50)
    texts = {"layout-a": _L("仓库布局 A", "Warehouse Layout A"), "layout-b": _L("评审看板 B", "Review Board B")}
    widgets = {}
    for doc_id, zh, en in (("layout-a", "仓库布局", "Warehouse Layout"), ("layout-b", "评审看板", "Review Board")):
        card, cl = _shot_card(outer, margins=(12, 10, 12, 10), spacing=4)
        card.setObjectName(_shot_page_name("UndoDoc"))
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(StrongBodyLabel(_L(zh, en), card), 1)
        head.addWidget(Tag(doc_id, parent=card))
        cl.addLayout(head)
        line = BodyLabel(texts[doc_id], card)
        line.setWordWrap(True)
        cl.addWidget(line)
        widgets[doc_id] = line

    def record(doc_id: str, label: str, new_text: str):
        label_widget = widgets[doc_id]
        old_text = label_widget.text()

        def _undo():
            label_widget.setText(old_text)
            texts[doc_id] = old_text

        def _redo():
            label_widget.setText(new_text)
            texts[doc_id] = new_text

        manager.record(label, _undo, _redo, documentId=doc_id, execute=True)

    manager.setActiveDocument("layout-a")
    record("layout-a", _L("重命名布局", "Rename layout"), _L("仓库布局 A · 修订 1", "Warehouse Layout A · rev 1"))
    record("layout-a", _L("添加区域说明", "Add zone caption"), _L("仓库布局 A · 修订 1 · 3 个区域", "Warehouse Layout A · rev 1 · 3 zones"))
    manager.setActiveDocument("layout-b")
    record("layout-b", _L("重命名看板", "Rename board"), _L("评审看板 B · 修订 1", "Review Board B · rev 1"))
    record("layout-b", _L("添加评审备注", "Add review note"), _L("评审看板 B · 修订 1 · 2 条备注", "Review Board B · rev 1 · 2 notes"))
    manager.setActiveDocument("layout-a")
    manager.beginMacro(_L("批量对齐 3 个区域", "Batch align 3 zones"), documentId="layout-a")
    record("layout-a", _L("对齐区域 1", "Align zone 1"), _L("仓库布局 A · 修订 2", "Warehouse Layout A · rev 2"))
    record("layout-a", _L("对齐区域 2", "Align zone 2"), _L("仓库布局 A · 修订 3", "Warehouse Layout A · rev 3"))
    record("layout-a", _L("对齐区域 3", "Align zone 3"), _L("仓库布局 A · 修订 4", "Warehouse Layout A · rev 4"))
    manager.endMacro(documentId="layout-a")
    manager.undo()

    toolbar, tbl = _shot_card(outer, margins=(16, 10, 16, 10), spacing=8)
    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(StrongBodyLabel(_L("活动文档", "Active Document"), toolbar))
    head.addWidget(Tag(manager.activeDocumentId() or "—", variant="ACCENT", parent=toolbar))
    head.addSpacing(12)
    head.addWidget(PrimaryPushButton(_L("撤销", "Undo"), toolbar, FluentIcon.LEFT_ARROW))
    head.addWidget(PushButton(_L("重做", "Redo"), toolbar, FluentIcon.RIGHT_ARROW))
    head.addStretch(1)
    head.addWidget(CaptionLabel(f"undoText={manager.undoText() or '—'} · redoText={manager.redoText() or '—'}", toolbar))
    tbl.addLayout(head)
    lay.addWidget(toolbar)

    docs_row = QHBoxLayout()
    docs_row.setSpacing(12)
    for doc_id in ("layout-a", "layout-b"):
        card = widgets[doc_id].parentWidget()
        dl = card.layout()
        st = manager.stack(doc_id, create=False)
        cap = QHBoxLayout()
        cap.setSpacing(8)
        cap.addWidget(CaptionLabel(f"{doc_id} · undo={st.undoCount() if st else 0} · redo={st.redoCount() if st else 0}", card))
        cap.addStretch(1)
        cap.addWidget(Tag(_L("可撤销", "Can undo") if manager.canUndo(doc_id) else _L("无撤销", "No undo"), variant="SUCCESS" if manager.canUndo(doc_id) else "NEUTRAL", parent=card))
        dl.addLayout(cap)
        docs_row.addWidget(card, 1)
    lay.addLayout(docs_row)

    macro, ml = _shot_card(outer, margins=(16, 10, 16, 10), spacing=4)
    ml.addWidget(StrongBodyLabel(_L("宏命令合并", "Macro Grouping"), macro))
    ml.addWidget(BodyLabel(_L("beginMacro / endMacro 将三次“对齐区域”合并为一个可撤销步骤。", "beginMacro / endMacro merge the three Align Zone commands into a single undo step."), macro))
    mr = QHBoxLayout()
    mr.setSpacing(8)
    mr.addWidget(Tag(_L("批量对齐 3 个区域", "Batch align 3 zones"), variant="INFO", parent=macro))
    mr.addWidget(CaptionLabel(f"documents={manager.documentIds()} · maxDepth={manager.maxDepth()}", macro))
    mr.addStretch(1)
    ml.addLayout(mr)
    lay.addWidget(macro)
    outer.undoManager = manager
    return outer


def _preview_undo_stack_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import UndoCommand, UndoStack

    outer, lay = _page(
        "UndoStack 撤销栈",
        "UndoStack",
        "有界撤销/重做栈：展示当前撤销栈、重做栈、栈顶命令与容量上限。",
        "Bounded undo/redo stack showing undo entries, redo entries, top command text and capacity limit.",
        parent,
    )
    stack = UndoStack(maxDepth=8)
    labels = [
        _L("插入区域", "Insert zone"),
        _L("调整区域大小", "Resize zone"),
        _L("移动区域", "Move zone"),
        _L("设置填充颜色", "Set fill color"),
        _L("添加站点", "Add station"),
        _L("重命名图层", "Rename layer"),
    ]
    for label in labels:
        stack.push(UndoCommand(label, lambda: None, lambda: None))
    undone = []
    for _ in range(2):
        cmd = stack.undo()
        if cmd is not None:
            undone.append(cmd.label)
    undo_rows = labels[: len(labels) - len(undone)]
    redo_rows = list(reversed(undone))

    row = QHBoxLayout()
    row.setSpacing(12)

    undo_card, ul = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    uhead = QHBoxLayout()
    uhead.setSpacing(8)
    uhead.addWidget(StrongBodyLabel(_L("撤销栈（栈顶在上）", "Undo Stack (top first)"), undo_card), 1)
    uhead.addWidget(Tag(f"{stack.undoCount()} / {stack.maxDepth()}", variant="ACCENT", parent=undo_card))
    ul.addLayout(uhead)
    for idx, label in enumerate(reversed(undo_rows)):
        item, item_lay = _shot_card(undo_card, margins=(10, 7, 10, 7), spacing=2)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(Tag(f"#{len(undo_rows) - idx}", parent=item))
        r.addWidget(BodyLabel(label, item), 1)
        if idx == 0:
            r.addWidget(Tag(_L("栈顶", "Top"), variant="SUCCESS", parent=item))
        item_lay.addLayout(r)
        ul.addWidget(item)
    bar = ProgressBar(undo_card)
    bar.setRange(0, stack.maxDepth())
    bar.setValue(stack.undoCount())
    ul.addWidget(bar)
    ul.addWidget(CaptionLabel(f"canUndo={stack.canUndo()} · undoText={stack.undoText() or '—'}", undo_card))
    ul.addStretch(1)
    row.addWidget(undo_card, 1)

    redo_card, rl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    rhead = QHBoxLayout()
    rhead.setSpacing(8)
    rhead.addWidget(StrongBodyLabel(_L("重做栈（栈顶在上）", "Redo Stack (top first)"), redo_card), 1)
    rhead.addWidget(Tag(f"{stack.redoCount()}", variant="INFO", parent=redo_card))
    rl.addLayout(rhead)
    if redo_rows:
        for idx, label in enumerate(redo_rows):
            item, item_lay = _shot_card(redo_card, margins=(10, 7, 10, 7), spacing=2)
            r = QHBoxLayout()
            r.setSpacing(8)
            r.addWidget(Tag(f"#{idx + 1}", parent=item))
            r.addWidget(BodyLabel(label, item), 1)
            if idx == 0:
                r.addWidget(Tag(_L("栈顶", "Top"), variant="INFO", parent=item))
            item_lay.addLayout(r)
            rl.addWidget(item)
    else:
        rl.addWidget(BodyLabel(_L("重做栈为空", "Redo stack is empty"), redo_card))
    rl.addWidget(CaptionLabel(f"canRedo={stack.canRedo()} · redoText={stack.redoText() or '—'}", redo_card))
    rl.addStretch(1)
    row.addWidget(redo_card, 1)
    lay.addLayout(row)

    actions = QHBoxLayout()
    actions.setSpacing(8)
    actions.addWidget(PrimaryPushButton(_L("撤销", "Undo"), outer, FluentIcon.LEFT_ARROW))
    actions.addWidget(PushButton(_L("重做", "Redo"), outer, FluentIcon.RIGHT_ARROW))
    actions.addWidget(PushButton(_L("清空", "Clear"), outer, FluentIcon.DELETE))
    actions.addStretch(1)
    actions.addWidget(CaptionLabel(_L("push 会清空重做栈；超过 maxDepth 时丢弃最旧命令。", "push clears the redo stack and drops the oldest command beyond maxDepth."), outer))
    lay.addLayout(actions)
    outer.undoStack = stack
    return outer


def _preview_workspace_utils_real(parent=None):
    import json
    import tempfile
    from pathlib import Path

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        PlainTextEdit,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.workspace import (
        atomicWriteJson,
        clampRectToScreens,
        currentScreenDicts,
        readJsonFile,
    )

    outer, lay = _page(
        "WorkspaceUtils 原子写入与屏幕夹取",
        "WorkspaceUtils",
        "atomicWriteJson / readJsonFile 保障配置文件安全落盘；clampRectToScreens 在多屏拔插后把窗口夹回可见区域。",
        "atomicWriteJson / readJsonFile keep config files safe on disk; clampRectToScreens pulls windows back into visible screen bounds.",
        parent,
    )
    tmp = tempfile.TemporaryDirectory(prefix="liber_wsutils_")

    def _cleanup():
        try:
            tmp.cleanup()
        except Exception:
            pass

    outer.cleanup = _cleanup
    payload = {"theme": "light", "accent": "#009faa", "workspace": {"layout": "review", "windows": 3}}
    target = atomicWriteJson(Path(tmp.name) / "config.json", payload)
    raw = target.read_text(encoding="utf-8")
    loaded = readJsonFile(target)
    screens = currentScreenDicts()
    requested = {"x": 5000, "y": -1600, "w": 860, "h": 520}
    clamped, adjusted = clampRectToScreens(requested, screens)

    row = QHBoxLayout()
    row.setSpacing(12)
    write_card, wl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("原子写入 JSON", "Atomic JSON Write"), write_card), 1)
    head.addWidget(Tag(_L("已校验", "Verified") if loaded == payload else _L("不一致", "Mismatch"), variant="SUCCESS" if loaded == payload else "ERROR", parent=write_card))
    wl.addLayout(head)
    _shot_kv(write_card, wl, "文件", "File", target.name)
    _shot_kv(write_card, wl, "大小", "Bytes", f"{len(raw.encode('utf-8'))} B")
    _shot_kv(write_card, wl, "往返一致", "Roundtrip equal", str(loaded == payload))
    _shot_kv(write_card, wl, "顶层键", "Top keys", ", ".join(loaded.keys()))
    editor = PlainTextEdit(write_card)
    editor.setReadOnly(True)
    editor.setFixedHeight(150)
    editor.setPlainText(json.dumps(loaded, ensure_ascii=False, indent=2))
    wl.addWidget(editor)
    row.addWidget(write_card, 1)

    screen_card, scl = _shot_card(outer, margins=(16, 12, 16, 12), spacing=6)
    screen_card.setFixedWidth(360)
    scl.addWidget(StrongBodyLabel(_L("多屏几何夹取", "Multi-Screen Clamping"), screen_card))
    _shot_kv(screen_card, scl, "检测到屏幕", "Screens detected", len(screens))
    for idx, screen in enumerate(screens[:3]):
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(BodyLabel(f"{screen.get('name') or f'DISPLAY{idx + 1}'}", screen_card), 1)
        r.addWidget(CaptionLabel(f"{screen.get('x')},{screen.get('y')} · {screen.get('w')}×{screen.get('h')}", screen_card))
        if screen.get("primary"):
            r.addWidget(Tag(_L("主屏", "Primary"), variant="ACCENT", parent=screen_card))
        scl.addLayout(r)
    scl.addSpacing(4)
    scl.addWidget(StrongBodyLabel(_L("请求窗口矩形", "Requested Rect"), screen_card))
    _shot_kv(screen_card, scl, "x / y", "x / y", f"{requested['x']} / {requested['y']}")
    _shot_kv(screen_card, scl, "w × h", "w × h", f"{requested['w']} × {requested['h']}")
    scl.addWidget(StrongBodyLabel(_L("夹取后矩形", "Clamped Rect"), screen_card))
    _shot_kv(screen_card, scl, "x / y", "x / y", f"{clamped['x']} / {clamped['y']}")
    _shot_kv(screen_card, scl, "w × h", "w × h", f"{clamped['w']} × {clamped['h']}")
    r = QHBoxLayout()
    r.setSpacing(8)
    r.addWidget(CaptionLabel(_L("是否调整", "wasAdjusted"), screen_card), 1)
    r.addWidget(Tag(str(adjusted), variant="WARNING" if adjusted else "SUCCESS", parent=screen_card))
    scl.addLayout(r)
    scl.addWidget(BodyLabel(_L("离屏窗口矩形会被移回主屏并限制在可用工作区内。", "Off-screen window rects are moved onto the primary screen and limited to its work area."), screen_card))
    scl.addStretch(1)
    row.addWidget(screen_card, 0)
    lay.addLayout(row)
    return outer


def _preview_layout_helper_enums_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.layout import (
        AdaptiveLayoutMode,
        AdaptivePanelMode,
        Breakpoint,
        ListDetailItem,
        ListDetailsMode,
        ListDetailsView,
        ResponsiveBreakpoints,
    )
    from fluentkit.components.layout._adaptive_layout.types import (
        AdaptivePanelCompactMode,
        AdaptivePanelMediumMode,
    )
    from fluentkit.components.workspace import AutoHideSide

    outer, lay = _page(
        "布局辅助枚举",
        "Layout Helper Enums",
        "断点、自适应布局/面板模式、主从视图模式与自动隐藏停靠方向的真实枚举与 ListDetailsView 演示。",
        "Breakpoints, adaptive layout/panel modes, list-details modes and auto-hide sides with real ListDetailsView demos.",
        parent,
    )
    breakpoints = ResponsiveBreakpoints()
    bp_card, bl = _shot_card(outer, margins=(16, 10, 16, 10), spacing=6)
    bl.addWidget(StrongBodyLabel("Breakpoint / ResponsiveBreakpoints", bp_card))
    bp_row = QHBoxLayout()
    bp_row.setSpacing(14)
    for width in (520, 820, 1280):
        bp = breakpoints.classify(width)
        sample = QHBoxLayout()
        sample.setSpacing(6)
        sample.addWidget(Tag(f"{width}px", parent=bp_card))
        sample.addWidget(CaptionLabel(f"→ {bp.name}", bp_card))
        bp_row.addLayout(sample)
    bp_row.addStretch(1)
    bp_row.addWidget(CaptionLabel(f"compactMax={breakpoints.compactMax} · mediumMax={breakpoints.mediumMax}", bp_card))
    bl.addLayout(bp_row)
    lay.addWidget(bp_card)

    row = QHBoxLayout()
    row.setSpacing(12)
    views = []
    for width, title_zh, title_en, items in (
        (240, "紧凑宽度", "Compact width", [ListDetailItem(1, _L("图层 01", "Layer 01"), _L("点云", "Point cloud")), ListDetailItem(2, _L("图层 02", "Layer 02"), _L("网格", "Mesh"))]),
        (560, "展开宽度", "Expanded width", [ListDetailItem(1, _L("属性 01", "Property 01"), _L("位置", "Position")), ListDetailItem(2, _L("属性 02", "Property 02"), _L("缩放", "Scale"))]),
    ):
        card, cl = _shot_card(outer, margins=(12, 10, 12, 10), spacing=4)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(StrongBodyLabel(_L(title_zh, title_en), card), 1)
        head.addWidget(Tag(f"{width}px", parent=card))
        cl.addLayout(head)
        view = ListDetailsView(card, breakpoints=ResponsiveBreakpoints(260, 520), singlePaneMaxWidth=400)
        view.setItems(items)
        detail = _doc_page(f"layoutDetail{width}", "详情", "Details", "主从视图详情内容。", "List-details detail content.")
        view.setDetailWidget(detail)
        view.selectItem(items[0].id)
        view.setFixedWidth(width)
        view.setMinimumHeight(220)
        cl.addWidget(view)
        mode_label = CaptionLabel("", card)

        def _refresh_mode(v=view, lbl=mode_label):
            try:
                lbl.setText(f"breakpoint={v.breakpoint().name} · mode={v.viewMode().name}")
            except Exception:
                pass

        view.breakpointChanged.connect(lambda *_: _refresh_mode())
        view.viewModeChanged.connect(lambda *_: _refresh_mode())
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, _refresh_mode)
        QTimer.singleShot(120, _refresh_mode)
        _refresh_mode()
        cl.addWidget(mode_label)
        row.addWidget(card, 0)
        views.append(view)
    row.addStretch(0)
    lay.addLayout(row)

    enums_card, el = _shot_card(outer, margins=(16, 10, 16, 10), spacing=5)
    enum_rows = (
        ("AdaptiveLayoutMode", [m.value for m in AdaptiveLayoutMode]),
        ("AdaptivePanelMode", [m.value for m in AdaptivePanelMode]),
        ("AdaptivePanelCompactMode", [m.value for m in AdaptivePanelCompactMode]),
        ("AdaptivePanelMediumMode", [m.value for m in AdaptivePanelMediumMode]),
        ("ListDetailsMode", [m.value for m in ListDetailsMode]),
        ("AutoHideSide", [m.value for m in AutoHideSide]),
    )
    for name, values in enum_rows:
        r = QHBoxLayout()
        r.setSpacing(6)
        lbl = CaptionLabel(name, enums_card)
        lbl.setFixedWidth(190)
        r.addWidget(lbl)
        for value in values:
            r.addWidget(Tag(value, parent=enums_card))
        r.addStretch(1)
        el.addLayout(r)
    lay.addWidget(enums_card)
    outer.layoutViews = views
    return outer


def _preview_conversation_repository_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.conversations import (
        ConversationRepository,
        MemoryPersistenceAdapter,
        MessageRole,
    )

    outer, lay = _page(
        "ConversationRepository 多会话仓储",
        "ConversationRepository",
        "ConversationRepository 作为多会话权威存储，管理会话、消息、草稿与持久化适配器。",
        "ConversationRepository is the authoritative multi-conversation store for sessions, messages, drafts and the persistence adapter.",
        parent,
    )
    persistence = MemoryPersistenceAdapter()
    repo = ConversationRepository(persistence)
    repo.createConversation(_L("点云分析", "Point Cloud Analysis"), conversationId="conv-a")
    repo.createConversation(_L("导出任务", "Export Task"), conversationId="conv-b")
    repo.createConversation(_L("评审记录", "Review Notes"), conversationId="conv-c")
    messages = (
        (MessageRole.USER, _L("总结一号仓库最新扫描结果。", "Summarize the latest scan results for Warehouse 01.")),
        (MessageRole.ASSISTANT, _L("已载入仓库点云：128,400 个点、3 个货架与 2 处待复核异常。", "Loaded the warehouse scan: 128,400 points, 3 racks and 2 anomalies flagged for review.")),
        (MessageRole.USER, _L("为地面图层生成过滤计划。", "Create a filter plan for the ground layer.")),
        (MessageRole.ASSISTANT, _L("过滤计划已就绪：体素降采样 0.05 m，并跳过禁用步骤。", "Filter plan ready: voxel downsampling at 0.05 m and disabled steps skipped.")),
    )
    for idx, (role, content) in enumerate(messages, start=1):
        repo.addMessage("conv-a", role, content, messageId=f"m-{idx}")
    repo.addMessage("conv-b", MessageRole.USER, _L("在后台运行导出任务。", "Run the export task in the background."))
    repo.setDraft("conv-a", _L("继续分析异常点…", "Analyze anomalies further…"))
    repo.saveToPersistence()
    snapshot = repo.exportSnapshot()
    active = repo.getConversation("conv-a")
    total_messages = sum(len(repo.getMessages(conv.conversationId)) for conv in repo.listConversations())

    row = QHBoxLayout()
    row.setSpacing(12)
    sessions, sl2 = _shot_card(outer, margins=(14, 12, 14, 12), spacing=6)
    sessions.setFixedWidth(266)
    sl2.addWidget(StrongBodyLabel(_L("会话列表", "Conversations"), sessions))
    for record in repo.listConversations():
        item, item_lay = _shot_card(sessions, margins=(10, 7, 10, 7), spacing=2)
        r = QHBoxLayout()
        r.setSpacing(6)
        r.addWidget(BodyLabel(record.title, item), 1)
        if record.conversationId == "conv-a":
            r.addWidget(Tag(_L("活动", "Active"), variant="ACCENT", parent=item))
        item_lay.addLayout(r)
        draft = repo.getDraft(record.conversationId)
        item_lay.addWidget(
            CaptionLabel(
                _L(
                    f"{len(repo.getMessages(record.conversationId))} 条消息 · {record.state.value}" + (" · 有草稿" if draft else ""),
                    f"{len(repo.getMessages(record.conversationId))} messages · {record.state.value}" + (" · draft" if draft else ""),
                ),
                item,
            )
        )
        sl2.addWidget(item)
    sl2.addStretch(1)
    row.addWidget(sessions, 0)

    stream, stl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=8)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(active.title if active else "", stream), 1)
    if active is not None:
        head.addWidget(Tag(f"generation={active.generation}", parent=stream))
        head.addWidget(Tag(active.state.value, variant="INFO", parent=stream))
    stl.addLayout(head)
    for msg in repo.getMessages("conv-a"):
        bubble, bl = _shot_card(stream, margins=(12, 8, 12, 8), spacing=2)
        bubble.setMaximumWidth(540)
        bhead = QHBoxLayout()
        bhead.setSpacing(6)
        bhead.addWidget(Tag(msg.role.name, variant="ACCENT" if msg.role == MessageRole.USER else "INFO", parent=bubble))
        bhead.addWidget(CaptionLabel(f"{msg.messageId} · {msg.status}", bubble))
        bhead.addStretch(1)
        bl.addLayout(bhead)
        text = BodyLabel(msg.content, bubble)
        text.setWordWrap(True)
        bl.addWidget(text)
        line = QHBoxLayout()
        line.setContentsMargins(0, 0, 0, 0)
        if msg.role == MessageRole.USER:
            line.addStretch(1)
            line.addWidget(bubble, 0)
        else:
            line.addWidget(bubble, 0)
            line.addStretch(1)
        stl.addLayout(line)
    draft_text = repo.getDraft("conv-a")
    stl.addWidget(CaptionLabel(_L(f"草稿：{draft_text}", f"Draft: {draft_text}"), stream))
    stl.addStretch(1)
    row.addWidget(stream, 1)
    lay.addLayout(row)

    stat_row = QHBoxLayout()
    stat_row.setSpacing(10)
    for zh, en, value in (
        ("会话数量", "Conversations", len(repo.listConversations())),
        ("消息总数", "Messages", total_messages),
        ("快照版本", "Snapshot version", snapshot.get("version", 1)),
        ("持久化保存", "Persistence saves", persistence.saveCount),
    ):
        stat_row.addWidget(_shot_stat(outer, zh, en, value), 1)
    lay.addLayout(stat_row)
    outer.conversationRepository = repo
    return outer


def _preview_conversation_adapters_real(parent=None):
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QGridLayout

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        IconWidget,
        StrongBodyLabel,
        Tag,
        TagVariant,
    )
    from fluentkit.components.conversations import (
        ConversationCoordinator,
        InMemorySceneCitationBridge,
        InMemoryTaskCenterBridge,
        JsonFilePersistenceAdapter,
        MemoryPersistenceAdapter,
        RecordingHostAdapter,
    )

    outer, lay = _page(
        "视图、持久化、任务中心与宿主适配器",
        "Conversation Adapters",
        "多会话核心通过视图、持久化、TaskCenter 与宿主适配器解耦渲染器和外部系统。",
        "The multi-conversation core decouples renderers and external systems through view, persistence, task-center and host adapters.",
        parent,
    )
    task_bridge = InMemoryTaskCenterBridge()
    host = RecordingHostAdapter(taskBridge=task_bridge, sceneBridge=InMemorySceneCitationBridge(projectOpen=True))
    coordinator = ConversationCoordinator(host=host)
    coordinator.createConversation(_L("路由诊断", "Router Diagnostics"), conversationId="conv-1")
    coordinator.sendMessage("conv-1", _L("总结最新扫描结果", "Summarize the latest scan results"))
    for tid in [k for k in list(task_bridge.tasks.keys()) if k not in ("task-export", "task-preflight")]:
        task_bridge.tasks.pop(tid, None)
    task_bridge.syncTask("task-export", _L("导出点云", "Export point cloud"), "running", progress=0.62, detail=_L("已写入 40 / 64 MB", "40 / 64 MB written"), conversationId="conv-1")
    task_bridge.syncTask("task-preflight", _L("文件预检", "File preflight"), "done", progress=1.0, detail=_L("5 个文件通过", "5 files passed"), conversationId="conv-1")
    repo = coordinator.repository
    mem_adapter = MemoryPersistenceAdapter()
    repo.setPersistence(mem_adapter)
    saved = repo.saveToPersistence()
    tmp = tempfile.TemporaryDirectory(prefix="liber_adapters_")
    json_path = Path(tmp.name) / "conversations.json"
    json_adapter = JsonFilePersistenceAdapter(json_path)
    json_adapter.saveSnapshot(repo.exportSnapshot())
    json_size = json_path.stat().st_size if json_path.is_file() else 0

    def _cleanup():
        try:
            coordinator.close()
        except Exception:
            pass
        try:
            tmp.cleanup()
        except Exception:
            pass

    outer.cleanup = _cleanup

    def _adapter_item(card, icon, name, desc_zh, desc_en, tag_zh, tag_en, variant="INFO"):
        item, il = _shot_card(card, margins=(10, 6, 10, 6), spacing=2)
        r = QHBoxLayout()
        r.setSpacing(8)
        ic = IconWidget(icon, item)
        ic.setFixedSize(16, 16)
        r.addWidget(ic)
        r.addWidget(BodyLabel(name, item), 1)
        r.addWidget(Tag(_L(tag_zh, tag_en), variant=getattr(TagVariant, variant), parent=item))
        il.addLayout(r)
        desc = CaptionLabel(_L(desc_zh, desc_en), item)
        desc.setWordWrap(True)
        il.addWidget(desc)
        card.layout().addWidget(item)

    grid = QGridLayout()
    grid.setHorizontalSpacing(12)
    grid.setVerticalSpacing(12)

    view_card, vl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=6)
    vl.addWidget(StrongBodyLabel(_L("视图适配器", "View Adapters"), view_card))
    _adapter_item(view_card, FluentIcon.MESSAGE, "NativeConversationAdapter", "原生 Qt 消息列表渲染器", "Native Qt message-list renderer", "就绪", "Ready", "SUCCESS")
    _adapter_item(view_card, FluentIcon.GLOBE, "WebConversationAdapter", "按需懒加载 WebEngine 视图", "Lazily creates the WebEngine view", "懒加载", "Lazy", "INFO")
    _adapter_item(view_card, FluentIcon.DOCUMENT, "SingleSessionFallbackAdapter", "导出到 AssistantPanel 单会话回退", "Exports to the single-session AssistantPanel fallback", "回退", "Fallback", "WARNING")
    grid.addWidget(view_card, 0, 0)

    persist_card, pl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=6)
    pl.addWidget(StrongBodyLabel(_L("持久化适配器", "Persistence Adapters"), persist_card))
    _adapter_item(persist_card, FluentIcon.SAVE, "MemoryPersistenceAdapter", f"saveCount={mem_adapter.saveCount} · saveToPersistence()={saved}", f"saveCount={mem_adapter.saveCount} · saveToPersistence()={saved}", "已保存", "Saved", "SUCCESS")
    _adapter_item(persist_card, FluentIcon.DOCUMENT, "JsonFilePersistenceAdapter", _L(f"{json_path.name} · {json_size} B JSON 快照", f"{json_path.name} · {json_size} B JSON snapshot"), "已写入", "Written", "INFO")
    persist_note = CaptionLabel(_L("仓储通过 PersistenceAdapter 协议注入存储后端。", "The repository receives its storage backend through the PersistenceAdapter protocol."), persist_card)
    persist_note.setWordWrap(True)
    pl.addWidget(persist_note)
    grid.addWidget(persist_card, 0, 1)

    task_card, tl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=6)
    tl.addWidget(StrongBodyLabel(_L("TaskCenterBridge 任务桥接", "TaskCenterBridge"), task_card))
    for task in task_bridge.tasks.values():
        item, il = _shot_card(task_card, margins=(10, 6, 10, 6), spacing=2)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(BodyLabel(str(task.get("title", task.get("taskId", ""))), item), 1)
        status = str(task.get("status", ""))
        r.addWidget(Tag(status, variant="SUCCESS" if status == "done" else "INFO", parent=item))
        il.addLayout(r)
        progress = task.get("progress")
        progress_text = f"{int(float(progress) * 100)}%" if progress is not None else "—"
        il.addWidget(CaptionLabel(f"{task.get('taskId')} · {progress_text} · {task.get('detail', '')}", item))
        tl.addWidget(item)
    grid.addWidget(task_card, 1, 0)

    host_card, hl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=6)
    hl.addWidget(StrongBodyLabel(_L("宿主适配器", "Host Adapter"), host_card))
    last_text = host.sendRequests[-1].text if host.sendRequests else "—"
    _shot_kv(host_card, hl, "宿主类型", "Host type", type(host).__name__, strong=True)
    _shot_kv(host_card, hl, "已记录 send 请求", "Recorded send requests", len(host.sendRequests))
    _shot_kv(host_card, hl, "最近请求文本", "Last request text", last_text)
    _shot_kv(host_card, hl, "任务桥接", "Task bridge", type(host.taskBridge).__name__)
    _shot_kv(host_card, hl, "场景引用桥接", "Scene bridge", type(host.sceneBridge).__name__)
    _shot_kv(host_card, hl, "项目已打开", "Project open", str(getattr(host.sceneBridge, "projectOpen", "—")))
    grid.addWidget(host_card, 1, 1)
    lay.addLayout(grid)
    outer.conversationAdapters = {"host": host, "coordinator": coordinator}
    return outer


def _preview_streaming_markdown_parser_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        StrongBodyLabel,
        Tag,
        TextBrowser,
    )
    from fluentkit.components.conversations import StreamingMarkdownParser

    outer, lay = _page(
        "StreamingMarkdownParser 流式 Markdown 解析",
        "StreamingMarkdownParser",
        "面向流式增量的 Markdown 分块解析器：缓存已完成块，并在收尾时输出高亮代码、表格与引用。",
        "Incremental Markdown block parser for streaming output: caches completed blocks and renders highlighted code, tables and quotes on finalize.",
        parent,
    )
    if is_english():
        full_text = (
            "## Point Cloud Analysis\n\n"
            "Loaded the **scene-main** layer summary [1] with 128,400 points.\n\n"
            "- Voxel downsample: 0.05 m\n- Flagged anomalies: 38\n\n"
            "> Run preflight before exporting layers.\n\n"
            "| Step | Status |\n| --- | --- |\n| Read | Done |\n| Analyze | Done |\n\n"
            "```python\n"
            "def filter_points(points, voxel=0.05):\n"
            "    return points[::2]\n"
            "```\n"
        )
    else:
        full_text = (
            "## 点云分析结论\n\n"
            "已读取 **scene-main** 的图层摘要 [1]，共 128,400 个点。\n\n"
            "- 体素降采样：0.05 m\n- 异常点：38 处\n\n"
            "> 建议先执行预检再导出图层。\n\n"
            "| 步骤 | 状态 |\n| --- | --- |\n| 读取 | 完成 |\n| 分析 | 完成 |\n\n"
            "```python\n"
            "def filter_points(points, voxel=0.05):\n"
            "    return points[::2]\n"
            "```\n"
        )
    partial = full_text[: int(len(full_text) * 0.55)]
    parser = StreamingMarkdownParser(maxCacheEntries=64)
    parser.clearCache()
    parser.parse(partial, accentColor="#009faa", highlightCode=False)
    parser.parse(partial, accentColor="#009faa", highlightCode=False)
    blocks = parser.finalize(full_text, accentColor="#009faa", highlightCode=True)
    stats = parser.cacheStats()
    html = "".join(block.html for block in blocks)

    row = QHBoxLayout()
    row.setSpacing(12)
    view_card, vl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=8)
    head = QHBoxLayout()
    head.setSpacing(8)
    head.addWidget(StrongBodyLabel(_L("助手消息", "Assistant Message"), view_card), 1)
    head.addWidget(Tag(_L("已收尾", "Finalized"), variant="SUCCESS", parent=view_card))
    head.addWidget(CaptionLabel(f"blocks={len(blocks)} · hits={stats.get('hits', 0)} · misses={stats.get('misses', 0)}", view_card))
    vl.addLayout(head)
    browser = TextBrowser(view_card)
    browser.setReadOnly(True)
    browser.setMinimumHeight(360)
    browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    browser.setHtml(
        "<div style='font-family: \"Segoe UI\", \"Microsoft YaHei\"; font-size: 13px; line-height: 1.55; color: #1f1f1f;'>"
        + html
        + "</div>"
    )
    vl.addWidget(browser, 1)
    vl.addWidget(CaptionLabel(_L("parser.parse(partial) 增量解析 → parser.finalize(full) 收尾并启用代码高亮", "parser.parse(partial) incrementally → parser.finalize(full) with code highlighting"), view_card))
    row.addWidget(view_card, 1)

    side, sl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=5)
    side.setFixedWidth(272)
    sl.addWidget(StrongBodyLabel(_L("解析块", "Parsed Blocks"), side))
    for idx, block in enumerate(blocks[:10]):
        r = QHBoxLayout()
        r.setSpacing(6)
        r.addWidget(CaptionLabel(f"#{idx + 1}", side))
        r.addWidget(Tag(block.kind.name, variant="INFO" if block.kind.name != "CODE_FENCE" else "ACCENT", parent=side), 0)
        detail = block.language or (f"H{block.level}" if block.level else "")
        if detail:
            r.addWidget(CaptionLabel(str(detail), side))
        r.addStretch(1)
        sl.addLayout(r)
    sl.addSpacing(4)
    sl.addWidget(StrongBodyLabel(_L("缓存统计", "Cache Stats"), side))
    for zh, en, key in (
        ("命中", "Hits", "hits"),
        ("缺失", "Misses", "misses"),
        ("缓存条目", "Entries", "entries"),
    ):
        _shot_kv(side, sl, zh, en, stats.get(key, 0))
    cache_note = BodyLabel(_L("重复调用 parse 时已完成块命中缓存，仅尾部未闭合块重新渲染。", "Completed blocks hit the cache on repeated parse calls; only the trailing unclosed block re-renders."), side)
    cache_note.setWordWrap(True)
    sl.addWidget(cache_note)
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)
    outer.markdownParser = parser
    return outer


def _preview_diff_parsing_models_real(parent=None):
    from fluentkit import (
        CaptionLabel,
        DiffView,
        DiffViewMode,
        StrongBodyLabel,
        SuggestionCardGroup,
        SuggestionItem,
        SuggestionLayout,
        Tag,
    )
    from fluentkit.components.widgets.diff_view import DiffLineType, parseUnifiedDiff

    outer, lay = _page(
        "Diff 解析模型",
        "Diff Parsing Models",
        "parseUnifiedDiff 将统一差异解析为 DiffFile / DiffHunk / DiffLine 模型，并驱动 DiffView 与建议卡片。",
        "parseUnifiedDiff parses unified diffs into DiffFile / DiffHunk / DiffLine models and drives DiffView with suggestion cards.",
        parent,
    )
    comment_zh = "跳过禁用步骤"
    comment_en = "skip disabled steps"
    diff_text = (
        "--- a/planner.py\n"
        "+++ b/planner.py\n"
        "@@ -1,5 +1,6 @@\n"
        " def plan(points):\n"
        "-    step = 2\n"
        "+    step = 4\n"
        "+    voxel = 0.05\n"
        f"+    # {_L(comment_zh, comment_en)}\n"
        "     return points[::step]\n"
    )
    files = parseUnifiedDiff(diff_text)
    first = files[0] if files else None
    hunk = first.hunks[0] if first is not None and first.hunks else None
    kind_counts = {}
    if hunk is not None:
        for line in hunk.lines:
            key = line.kind.name if hasattr(line.kind, "name") else str(line.kind)
            kind_counts[key] = kind_counts.get(key, 0) + 1

    stat_row = QHBoxLayout()
    stat_row.setSpacing(10)
    for zh, en, value in (
        ("文件数", "Files", len(files)),
        ("差异块", "Hunks", len(first.hunks) if first is not None else 0),
        ("新增行", "Added lines", first.added_count if first is not None else 0),
        ("删除行", "Deleted lines", first.deleted_count if first is not None else 0),
    ):
        stat_row.addWidget(_shot_stat(outer, zh, en, value), 1)
    lay.addLayout(stat_row)

    row = QHBoxLayout()
    row.setSpacing(12)
    diff_card, dl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=8)
    dl.addWidget(StrongBodyLabel(_L("DiffView（统一模式）", "DiffView (Unified Mode)"), diff_card))
    view = DiffView(diff_text, diff_card, mode=DiffViewMode.UNIFIED, maxHeight=232)
    dl.addWidget(view)
    dl.addWidget(
        CaptionLabel(
            _L(
                f"DiffLineType · {', '.join(f'{k}={v}' for k, v in kind_counts.items())}",
                f"DiffLineType · {', '.join(f'{k}={v}' for k, v in kind_counts.items())}",
            ),
            diff_card,
        )
    )
    row.addWidget(diff_card, 1)

    side, sl = _shot_card(outer, margins=(14, 12, 14, 12), spacing=6)
    side.setFixedWidth(320)
    sl.addWidget(StrongBodyLabel(_L("建议卡片组", "Suggestion Cards"), side))
    group = SuggestionCardGroup(
        [
            SuggestionItem(title=_L("总结变更", "Summarize changes"), description=_L("概括本次修改的影响范围", "Outline the impact of these edits")),
            SuggestionItem(title=_L("检查风险", "Review risks"), description=_L("标记阈值变更的风险点", "Flag risks in the threshold change")),
        ],
        side,
        layoutMode=SuggestionLayout.LIST,
        columns=1,
    )
    sl.addWidget(group)
    sl.addSpacing(2)
    sl.addWidget(StrongBodyLabel(_L("解析结果", "Parsed Models"), side))
    _shot_kv(side, sl, "display_path", "display_path", first.display_path if first is not None else "—")
    header_text = ""
    if hunk is not None:
        try:
            header_value = getattr(hunk, "displayHeader", hunk.header)
            header_text = header_value() if callable(header_value) else str(header_value)
        except Exception:
            header_text = str(hunk.header)
    _shot_kv(side, sl, "hunk header", "hunk header", header_text or "—")
    tag_row = QHBoxLayout()
    tag_row.setSpacing(6)
    for line_type in DiffLineType:
        tag_row.addWidget(Tag(f"{line_type.name} {kind_counts.get(line_type.name, 0)}", parent=side))
    tag_row.addStretch(1)
    sl.addLayout(tag_row)
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)
    outer.diffFiles = files
    return outer


def _preview_vispy_core_models_real(parent=None):
    from PySide6.QtCore import QTimer

    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.vispy.assets.models import AssetFormat, ColorMode, LayerTransform
    from fluentkit.components.vispy.assets.options import ReadOptions
    from fluentkit.components.vispy.measure_tool import MeasurementPoint, MeasurementSegment
    from fluentkit.components.vispy.scene_view import CameraState, LayerStatus, SceneLayerInfo

    outer, lay = _page(
        "Vispy 画布、图层数据模型与场景元数据",
        "Vispy Core Models",
        "VispySceneView / VispyCanvas3D 共享的读取选项、图层变换、相机状态、图层信息与测量数据模型。",
        "Read options, layer transforms, camera state, layer info and measurement models shared by VispySceneView / VispyCanvas3D.",
        parent,
    )
    stage, stl = _shot_card(outer, margins=(12, 12, 12, 12), spacing=8)
    stage.setMinimumHeight(400)
    row = QHBoxLayout()
    row.setSpacing(12)

    panel, pl = _shot_card(stage, margins=(14, 12, 14, 12), spacing=5)
    panel.setFixedWidth(336)
    pl.addWidget(StrongBodyLabel(_L("核心数据模型", "Core Data Models"), panel))
    assets_row = QHBoxLayout()
    assets_row.setSpacing(6)
    for fmt in AssetFormat:
        assets_row.addWidget(Tag(fmt.value, parent=panel))
    assets_row.addStretch(1)
    pl.addLayout(assets_row)
    options = ReadOptions(sample_step=4, max_points=200000, target_up="z_up")
    transform = LayerTransform(position=(0.0, 0.0, 1.2), rotation_deg=(0.0, 0.0, 15.0), scale=(1.0, 1.0, 1.0))
    camera = CameraState(center=(0.0, 0.0, 0.2), distance=7.8, elevation=28.0, azimuth=45.0)
    layer = SceneLayerInfo(
        layer_id="scan-01",
        name=_L("仓库扫描", "Warehouse Scan"),
        source="warehouse.pcd",
        asset_format=AssetFormat.PCD,
        visual_ids=["points-0"],
        visible=True,
        status=LayerStatus.READY,
        color_mode=ColorMode.HEIGHT,
        transform=transform,
        render_backend="vispy",
    )
    point = MeasurementPoint(index=0, position=(1.2, 0.4, 0.0), layer_id="scan-01")
    segment = MeasurementSegment(start=(1.2, 0.4, 0.0), end=(4.4, 0.4, 0.0), distance=3.2, delta=(3.2, 0.0, 0.0), cumulative_distance=3.2)
    _shot_kv(panel, pl, "ReadOptions", "ReadOptions", f"step={options.sample_step} · max={options.max_points} · up={options.target_up}")
    _shot_kv(panel, pl, "LayerTransform", "LayerTransform", f"pos={transform.position} · rot={transform.rotation_deg}")
    _shot_kv(panel, pl, "CameraState", "CameraState", f"d={camera.distance} · el={camera.elevation} · az={camera.azimuth}")
    _shot_kv(panel, pl, "SceneLayerInfo", "SceneLayerInfo", f"{layer.layer_id} · {layer.status.value}")
    _shot_kv(panel, pl, "asset_format", "asset_format", str(layer.asset_format.value if layer.asset_format else "—"))
    _shot_kv(panel, pl, "color_mode", "color_mode", layer.color_mode.value)
    _shot_kv(panel, pl, "render_backend", "render_backend", layer.render_backend)
    _shot_kv(panel, pl, "visible", "visible", str(layer.visible))
    _shot_kv(panel, pl, "MeasurementPoint", "MeasurementPoint", f"#{point.index} {point.position}")
    _shot_kv(panel, pl, "MeasurementSegment", "MeasurementSegment", f"{segment.distance:.2f} m")
    modes = list(ColorMode)
    for start in (0, 3):
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        for mode in modes[start:start + 3]:
            mode_row.addWidget(Tag(mode.value, parent=panel))
        mode_row.addStretch(1)
        pl.addLayout(mode_row)
    status_note = CaptionLabel(_L("SceneLayerInfo 汇总图层状态、变换与渲染后端。", "SceneLayerInfo aggregates layer status, transforms and render backend."), panel)
    status_note.setWordWrap(True)
    pl.addWidget(status_note)
    pl.addStretch(1)
    row.addWidget(panel, 0)

    scene = None
    tmp = None
    try:
        scene, tmp, layer_id = _make_scene_view_for_shot(stage)
        scene.setMinimumHeight(350)
        row.addWidget(scene, 1)
        if layer_id:
            QTimer.singleShot(0, lambda: (scene.fit_layer(layer_id), scene.fit_visible()))
    except Exception:
        row.addWidget(_doc_page("vispyCoreFallback", "三维视口", "3D Viewport", "点云与网格场景。", "Point cloud and mesh scene."), 1)
    stl.addLayout(row)
    lay.addWidget(stage, 1)

    def _cleanup():
        if scene is not None:
            try:
                scene.shutdown()
            except Exception:
                pass
        if tmp is not None:
            try:
                tmp.cleanup()
            except Exception:
                pass

    outer.cleanup = _cleanup
    outer.sceneView = scene
    outer.vispyModels = {"camera": camera, "layer": layer, "options": options, "transform": transform}
    return outer


def _preview_drawing_workbench_api_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        InteractiveDrawingWidget,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.vispy.drawing import (
        PATH_DIRECTION_FORWARD,
        PATH_DIRECTION_REVERSE,
        convert_length,
        format_length,
        validate_path_direction,
    )
    from fluentkit.components.vispy.drawing.color_utils import rgba_to_hex
    from fluentkit.components.vispy.drawing.workbench import ColorPopover

    outer, lay = _page(
        "DrawingView 数据模型与颜色浮层",
        "DrawingWorkbenchAPI",
        "DrawingView 文档模型、路径方向/单位换算扩展 API 与工作台内嵌 ColorPopover 颜色浮层。",
        "DrawingView document models, path-direction and unit helpers, plus the embedded ColorPopover used by the workbench.",
        parent,
    )

    try:
        import numpy as np

        class _ShotApiCanvas(InteractiveDrawingWidget):
            def __init__(self, p=None):
                super().__init__(p, grid_size=1200.0, grid_spacing=60.0)
                self._shotReady = False

            def showEvent(self, event):
                super().showEvent(event)
                from PySide6.QtCore import QTimer

                QTimer.singleShot(60, self._shotPopulate)

            def _shotPopulate(self):
                if self._shotReady:
                    return
                self._shotReady = True
                try:
                    cv = self.canvas
                    cs = cv.coordinate_system
                    cs._initialized = False
                    cs.initialize_view()
                    nw = getattr(cv, "native_widget", None)
                    w = nw.width() if nw is not None and nw.width() > 10 else 640
                    h = nw.height() if nw is not None and nw.height() > 10 else 360
                    self.addRectangle((w * 0.12, -h * 0.16), (w * 0.24, h * 0.24))
                    self.addCircle((w * 0.56, -h * 0.30), min(w, h) * 0.10)
                    self.addLine(
                        np.array(
                            [[w * 0.68, -h * 0.72], [w * 0.82, -h * 0.48], [w * 0.90, -h * 0.66]],
                            dtype=float,
                        )
                    )
                    if cv.canvas is not None:
                        cv.canvas.update()
                    if nw is not None:
                        nw.update()
                except Exception:
                    pass

        canvas = _ShotApiCanvas(outer)
        canvas.setMinimumHeight(400)
        canvas_source = canvas
    except Exception:
        canvas = None
        canvas_source = _doc_page("drawingApiFallback", "交互式绘图", "Interactive Drawing", "二维绘图画布。", "2D drawing canvas.")

    main_row = QHBoxLayout()
    main_row.setSpacing(12)
    main_row.addWidget(canvas_source, 1)
    right_col = QVBoxLayout()
    right_col.setSpacing(10)
    pop_card, pl = _shot_card(outer, margins=(12, 10, 12, 10), spacing=4)
    pop_card.setFixedWidth(336)
    pl.addWidget(StrongBodyLabel(_L("ColorPopover 颜色浮层", "ColorPopover"), pop_card))
    try:
        popover = ColorPopover(pop_card)
        popover.titleLabel.setText(_L("填充颜色", "Fill color"))
        for alpha_lbl in popover.alphaRow.findChildren(CaptionLabel):
            alpha_lbl.setText(_L("不透明度", "Opacity"))
        popover.hexEdit.setText("#2473EB")
        popover.previewBox.setRgba((0.14, 0.45, 0.92, 1.0))
        popover.alphaSlider.setValue(100)
        popover.alphaLabel.setText("100%")
        popover.alphaRow.setVisible(True)
        popover.okBtn.setText(_L("确定", "Apply"))
        popover.cancelBtn.setText(_L("取消", "Cancel"))
        popover.applyTheme(False)
        popover.show()
        pl.addWidget(popover, 0, Qt.AlignmentFlag.AlignHCenter)
    except Exception:
        popover = None
        pl.addWidget(BodyLabel(_L("ColorPopover 不可用", "ColorPopover unavailable"), pop_card))
    right_col.addWidget(pop_card, 0)

    facts, fl = _shot_card(outer, margins=(12, 10, 12, 10), spacing=5)
    facts.setFixedWidth(336)
    fl.addWidget(StrongBodyLabel(_L("扩展协议与辅助函数", "Extension Helpers"), facts))
    helper_rows = []
    try:
        helper_rows.append(("validate_path_direction(FORWARD)", validate_path_direction(PATH_DIRECTION_FORWARD)))
    except Exception:
        helper_rows.append(("validate_path_direction(FORWARD)", "—"))
    try:
        helper_rows.append(("validate_path_direction(REVERSE)", validate_path_direction(PATH_DIRECTION_REVERSE)))
    except Exception:
        helper_rows.append(("validate_path_direction(REVERSE)", "—"))
    try:
        helper_rows.append(("convert_length(120, cm, m)", convert_length(120, "cm", "m")))
    except Exception:
        helper_rows.append(("convert_length(120, cm, m)", "—"))
    try:
        helper_rows.append(("format_length(1.2, m)", format_length(1.2, "m")))
    except Exception:
        helper_rows.append(("format_length(1.2, m)", "—"))
    try:
        helper_rows.append(("rgba_to_hex(fill)", rgba_to_hex((0.14, 0.45, 0.92, 1.0))))
    except Exception:
        helper_rows.append(("rgba_to_hex(fill)", "#2473EB"))
    for key, value in helper_rows:
        _shot_kv(facts, fl, key, key, value)
    tag_line = CaptionLabel("PATH_DIRECTION_FORWARD · PATH_DIRECTION_REVERSE · ColorPopover · ExtensionRegistry · EngineeringSnapProvider", facts)
    tag_line.setWordWrap(True)
    fl.addWidget(tag_line)
    note = CaptionLabel(_L("validate_path_direction / convert_length / format_length 均由真实模块执行。", "validate_path_direction / convert_length / format_length run against the real modules."), facts)
    note.setWordWrap(True)
    fl.addWidget(note)
    fl.addStretch(1)
    right_col.addWidget(facts, 0)
    right_col.addStretch(1)
    main_row.addLayout(right_col)
    lay.addLayout(main_row, 1)

    def _cleanup():
        if canvas is not None:
            try:
                canvas.shutdown()
            except Exception:
                pass

    outer.cleanup = _cleanup
    outer.colorPopover = popover
    outer.drawingWidget = canvas
    return outer


def _preview_io_ext_real(parent=None):
    from fluentkit import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        LineEdit,
        PrimaryPushButton,
        ProgressBar,
        PushButton,
        StrongBodyLabel,
        Tag,
    )
    from fluentkit.components.vispy.io_ext import (
        detect_any_format,
        format_capabilities,
        optional_dependency_status,
        supported_extensions,
    )

    outer, lay = _page(
        "io_ext 扩展格式读写",
        "io_ext Extended Readers",
        "显式注册 OBJ / XYZ / LAS 扩展读取器并导出图层，展示格式能力矩阵、导入导出流程与可选依赖状态。",
        "Registers extended OBJ / XYZ / LAS readers and exports layers, showing the capability matrix, import/export flow and optional dependency status.",
        parent,
    )
    caps = format_capabilities()
    exts = supported_extensions()
    deps = optional_dependency_status()
    detected = "—"
    try:
        detected = detect_any_format("warehouse_scan.xyz")
        detected = getattr(detected, "value", str(detected))
    except Exception:
        detected = "—"

    row = QHBoxLayout()
    row.setSpacing(12)
    readers, rl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=4)
    rl.addWidget(StrongBodyLabel(_L("已注册格式读取器", "Registered Format Readers"), readers))
    for cap in caps:
        item, il = _shot_card(readers, margins=(10, 5, 10, 5), spacing=1)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(Tag(cap.format_key.upper(), variant="ACCENT" if cap.origin == "ext_m15" else "NEUTRAL", parent=item))
        r.addWidget(BodyLabel(", ".join(cap.extensions), item), 1)
        r.addWidget(CaptionLabel(f"{cap.data_kind} · {cap.origin}", item))
        il.addLayout(r)
        rl.addWidget(item)
    rl.addWidget(CaptionLabel(f"supported_extensions() → {' '.join(exts)}", readers))
    row.addWidget(readers, 1)

    side, sl = _shot_card(outer, margins=(14, 10, 14, 10), spacing=6)
    side.setFixedWidth(324)
    sl.addWidget(StrongBodyLabel(_L("导入导出流水线", "Import / Export Pipeline"), side))
    imp_row = QHBoxLayout()
    imp_row.setSpacing(6)
    imp_edit = LineEdit(side)
    imp_edit.setText("warehouse_scan.xyz")
    imp_row.addWidget(imp_edit, 1)
    imp_row.addWidget(PushButton(_L("导入文件", "Import File"), side, FluentIcon.FOLDER))
    sl.addLayout(imp_row)
    exp_row = QHBoxLayout()
    exp_row.setSpacing(6)
    exp_edit = LineEdit(side)
    exp_edit.setText("export_layer.obj")
    exp_row.addWidget(exp_edit, 1)
    exp_row.addWidget(PrimaryPushButton(_L("导出图层", "Export Layer"), side, FluentIcon.SAVE))
    sl.addLayout(exp_row)
    bar = ProgressBar(side)
    bar.setValue(74)
    sl.addWidget(bar)
    sl.addWidget(CaptionLabel(_L("export_layer() · 已写入 74% · 目标格式 OBJ", "export_layer() · 74% written · target format OBJ"), side))
    _shot_kv(side, sl, "detect_any_format", "detect_any_format", detected)
    sl.addSpacing(2)
    sl.addWidget(StrongBodyLabel(_L("可选依赖", "Optional Dependencies"), side))
    for dep, ok in deps.items():
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(CaptionLabel(dep, side), 1)
        r.addWidget(Tag(_L("可用", "Available") if ok else _L("缺失", "Missing"), variant="SUCCESS" if ok else "WARNING", parent=side))
        sl.addLayout(r)
    note = BodyLabel(_L("register_extended_readers(registry) 显式挂载 OBJ / XYZ / LAS，重复注册会报错。", "register_extended_readers(registry) mounts OBJ / XYZ / LAS explicitly and rejects duplicate registration."), side)
    note.setWordWrap(True)
    sl.addWidget(note)
    sl.addStretch(1)
    row.addWidget(side, 0)
    lay.addLayout(row)
    outer.ioExtCaps = caps
    return outer


# ---------------------------------------------------------------------------
# Charts (real EChartsWidget + presets)
# ---------------------------------------------------------------------------

_CHART_PREVIEW_META = {
    "LineChart": (
        "LineChart 折线图",
        "LineChart",
        "基于 basic_line_chart 预设渲染的真实 EChartsWidget 折线图。",
        "Real EChartsWidget line chart rendered from the basic_line_chart preset.",
        "basic_line_chart",
    ),
    "AreaChart": (
        "AreaChart 面积图",
        "AreaChart",
        "基于 area_chart 预设渲染的真实 EChartsWidget 面积图。",
        "Real EChartsWidget area chart rendered from the area_chart preset.",
        "area_chart",
    ),
    "BarChart": (
        "BarChart 柱状图",
        "BarChart",
        "基于 basic_bar_chart 预设渲染的真实 EChartsWidget 柱状图。",
        "Real EChartsWidget bar chart rendered from the basic_bar_chart preset.",
        "basic_bar_chart",
    ),
    "PieChart": (
        "PieChart 饼图",
        "PieChart",
        "基于 rounded_pie_chart 预设渲染的真实 EChartsWidget 圆角饼图。",
        "Real EChartsWidget rounded pie chart rendered from the rounded_pie_chart preset.",
        "rounded_pie_chart",
    ),
    "DonutChart": (
        "DonutChart 环形图",
        "DonutChart",
        "基于 donut_chart 预设渲染的真实 EChartsWidget 环形图。",
        "Real EChartsWidget donut chart rendered from the donut_chart preset.",
        "donut_chart",
    ),
    "ScatterChart": (
        "ScatterChart 散点图",
        "ScatterChart",
        "基于 basic_scatter_chart 预设渲染的真实 EChartsWidget 散点图。",
        "Real EChartsWidget scatter chart rendered from the basic_scatter_chart preset.",
        "basic_scatter_chart",
    ),
    "RadarChart": (
        "RadarChart 雷达图",
        "RadarChart",
        "基于 basic_radar_chart 预设渲染的真实 EChartsWidget 雷达图。",
        "Real EChartsWidget radar chart rendered from the basic_radar_chart preset.",
        "basic_radar_chart",
    ),
    "GaugeChart": (
        "GaugeChart 仪表盘",
        "GaugeChart",
        "基于 basic_gauge_chart 预设渲染的真实 EChartsWidget 仪表盘。",
        "Real EChartsWidget gauge chart rendered from the basic_gauge_chart preset.",
        "basic_gauge_chart",
    ),
    "CandlestickChart": (
        "CandlestickChart K 线图",
        "CandlestickChart",
        "基于 basic_candlestick_chart 预设渲染的真实 EChartsWidget K 线图。",
        "Real EChartsWidget candlestick chart rendered from the basic_candlestick_chart preset.",
        "basic_candlestick_chart",
    ),
    "TreemapChart": (
        "TreemapChart 矩形树图",
        "TreemapChart",
        "基于 treemap_chart 预设渲染的真实 EChartsWidget 矩形树图。",
        "Real EChartsWidget treemap chart rendered from the treemap_chart preset.",
        "treemap_chart",
    ),
    "MapChart": (
        "MapChart 地图",
        "MapChart",
        "基于 geo_scatter_chart 预设渲染的真实 EChartsWidget 地理散点图。",
        "Real EChartsWidget geographic scatter map rendered from the geo_scatter_chart preset.",
        "geo_scatter_chart",
    ),
    "Chart3D": (
        "Chart3D 三维图表",
        "Chart3D",
        "基于 bar_3d_chart 预设渲染的真实 EChartsWidget 三维柱状图。",
        "Real EChartsWidget 3D bar chart rendered from the bar_3d_chart preset.",
        "bar_3d_chart",
    ),
}

_CHART3D_RENDER_ITEM_JS = """
function(params, api) {
  var xi = api.value(0), yi = api.value(1);
  var z = Math.max(0, api.value(2));
  var base = api.coord([xi, yi]);
  var size = api.size([1, 1]);
  var w = Math.max(7, Math.min(18, size[0] * 0.22));
  var d = Math.max(4, Math.min(11, size[1] * 0.18));
  var maxZ = 10;
  var t = Math.max(0, Math.min(1, z / maxZ));
  var h = 12 + t * Math.min(170, size[1] * 1.45);
  var x0 = base[0] - w, x1 = base[0] + w;
  var yb = base[1] + d * 0.3, yt = yb - h;
  var r = Math.round(52 + 150 * t), g = Math.round(128 + 88 * t), b = Math.round(196 - 54 * t);
  var topFill = 'rgb(' + r + ',' + g + ',' + b + ')';
  var frontFill = 'rgb(' + Math.round(r * 0.82) + ',' + Math.round(g * 0.82) + ',' + Math.round(b * 0.86) + ')';
  var sideFill = 'rgb(' + Math.round(r * 0.60) + ',' + Math.round(g * 0.62) + ',' + Math.round(b * 0.72) + ')';
  return {
    type: 'group',
    children: [
      { type: 'polygon', shape: { points: [[x0, yb], [x1, yb], [x1, yt], [x0, yt]] }, style: { fill: frontFill, stroke: 'rgba(255,255,255,0.35)', lineWidth: 0.6 } },
      { type: 'polygon', shape: { points: [[x1, yb], [x1 + d, yb - d], [x1 + d, yt - d], [x1, yt]] }, style: { fill: sideFill, stroke: 'rgba(255,255,255,0.3)', lineWidth: 0.6 } },
      { type: 'polygon', shape: { points: [[x0, yt], [x0 + d, yt - d], [x1 + d, yt - d], [x1, yt]] }, style: { fill: topFill, stroke: 'rgba(255,255,255,0.55)', lineWidth: 0.6 } }
    ]
  };
}
"""


def _chart_js_literal(value) -> str:
    """Serialize a chart option to JS, keeping preset ``function ...`` strings executable."""
    import json

    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("function ") or stripped.startswith("function("):
            return stripped
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, dict):
        items = []
        for key, val in value.items():
            items.append(f"{json.dumps(str(key), ensure_ascii=False)}: {_chart_js_literal(val)}")
        return "{" + ", ".join(items) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_chart_js_literal(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def _chart_months() -> list:
    return [_L(f"{m}月", f"M{m}") for m in range(1, 7)]


def _build_chart_option(chart_id: str):
    """Return ``(option, pre_js)`` built from the real fluentkit chart presets."""
    import json
    import math

    from fluentkit.components.charts import presets as P

    title = _L(
        {
            "LineChart": "月度访问趋势",
            "AreaChart": "市场份额变化",
            "BarChart": "产品销量对比",
            "PieChart": "流量来源占比",
            "DonutChart": "渠道构成分析",
            "ScatterChart": "身高体重关系",
            "RadarChart": "部门预算分析",
            "GaugeChart": "CPU 使用率",
            "CandlestickChart": "每日行情走势",
            "TreemapChart": "团队资源分布",
            "MapChart": "区域点位分布",
            "Chart3D": "三维数据柱体",
        }[chart_id],
        {
            "LineChart": "Monthly Visits Trend",
            "AreaChart": "Market Share Change",
            "BarChart": "Product Sales Comparison",
            "PieChart": "Traffic Source Share",
            "DonutChart": "Channel Composition",
            "ScatterChart": "Height vs Weight",
            "RadarChart": "Department Budget Analysis",
            "GaugeChart": "CPU Usage",
            "CandlestickChart": "Daily Market Trend",
            "TreemapChart": "Team Resource Distribution",
            "MapChart": "Regional Site Distribution",
            "Chart3D": "3D Data Columns",
        }[chart_id],
    )

    if chart_id == "LineChart":
        return P.basic_line_chart(x_data=_chart_months(), y_data=[120, 200, 150, 80, 70, 110], title=title), []
    if chart_id == "AreaChart":
        return P.area_chart(x_data=["2010", "2011", "2012", "2013", "2014", "2015"], y_data=[56, 58, 62, 69, 73, 78], title=title, color="#009faa"), []
    if chart_id == "BarChart":
        x_data = [_L(f"产品 {c}", f"Product {c}") for c in "ABCDE"]
        return P.basic_bar_chart(x_data=x_data, y_data=[120, 200, 150, 80, 70], title=title), []
    if chart_id == "PieChart":
        data = [
            {"name": _L("直接访问", "Direct"), "value": 335},
            {"name": _L("搜索引擎", "Search"), "value": 1548},
            {"name": _L("邮件营销", "Email"), "value": 310},
            {"name": _L("联盟广告", "Affiliate"), "value": 234},
            {"name": _L("视频广告", "Video"), "value": 135},
        ]
        return P.rounded_pie_chart(data=data, title=title), []
    if chart_id == "DonutChart":
        data = [
            {"name": _L("桌面端", "Desktop"), "value": 48},
            {"name": _L("移动端", "Mobile"), "value": 32},
            {"name": _L("平板端", "Tablet"), "value": 12},
            {"name": _L("其他设备", "Other"), "value": 8},
        ]
        return P.donut_chart(data=data, title=title), []
    if chart_id == "ScatterChart":
        data = [
            [10.0, 8.04], [8.0, 6.95], [13.0, 7.58], [9.0, 8.81], [11.0, 8.33],
            [14.0, 9.96], [6.0, 7.24], [4.0, 4.26], [12.0, 10.84], [7.0, 4.82], [5.0, 5.68],
        ]
        return P.basic_scatter_chart(data=data, title=title), []
    if chart_id == "RadarChart":
        indicators = [
            {"name": _L("销售", "Sales"), "max": 6500},
            {"name": _L("管理", "Admin"), "max": 16000},
            {"name": _L("信息技术", "IT"), "max": 30000},
            {"name": _L("客服", "Support"), "max": 38000},
            {"name": _L("研发", "R&D"), "max": 52000},
            {"name": _L("市场", "Marketing"), "max": 25000},
        ]
        data = [
            {"value": [4200, 3000, 20000, 35000, 50000, 18000], "name": _L("预算分配", "Budget")},
            {"value": [5000, 14000, 28000, 26000, 42000, 21000], "name": _L("实际开销", "Actual")},
        ]
        return P.basic_radar_chart(data=data, indicators=indicators, title=title), []
    if chart_id == "GaugeChart":
        option = P.basic_gauge_chart(value=75.5, title=title, min_value=0, max_value=100)
        option["series"][0]["data"][0]["name"] = _L("当前值", "Current")
        return option, []
    if chart_id == "CandlestickChart":
        closes = [
            2320.26, 2302.6, 2287.3, 2362.94, 2300.0, 2291.3, 2288.26, 2308.38,
            2295.35, 2346.5, 2345.92, 2343.30, 2300.5, 2288.0, 2310.2, 2320.5,
            2330.4, 2318.8, 2305.6, 2316.2, 2325.9, 2338.4, 2348.1, 2356.7,
        ]
        data = []
        prev = 2317.0
        for i, close in enumerate(closes):
            open_ = prev
            low = min(open_, close) - 4.0 - (i % 3) * 2.5
            high = max(open_, close) + 5.0 + (i % 4) * 2.0
            data.append([round(open_, 2), round(close, 2), round(low, 2), round(high, 2)])
            prev = close
        option = P.basic_candlestick_chart(data=data, title=title)
        if is_english():
            option["legend"]["data"] = ["Candlestick"]
            option["series"][0]["name"] = "Candlestick"
        return option, []
    if chart_id == "TreemapChart":
        data = [
            {
                "name": _L("工程", "Engineering"),
                "value": 42,
                "children": [
                    {"name": _L("前端", "Frontend"), "value": 22},
                    {"name": _L("后端", "Backend"), "value": 20},
                ],
            },
            {
                "name": _L("设计", "Design"),
                "value": 28,
                "children": [
                    {"name": _L("视觉", "Visual"), "value": 16},
                    {"name": _L("交互", "Interaction"), "value": 12},
                ],
            },
            {"name": _L("测试", "QA"), "value": 18},
            {"name": _L("运维", "Ops"), "value": 12},
        ]
        return P.treemap_chart(data=data, title=title), []
    if chart_id == "MapChart":
        regions = {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {"name": "NorthWest"}, "geometry": {"type": "Polygon", "coordinates": [[[0, 40], [18, 40], [18, 52], [0, 52], [0, 40]]]}},
                {"type": "Feature", "properties": {"name": "NorthEast"}, "geometry": {"type": "Polygon", "coordinates": [[[18, 40], [36, 40], [36, 52], [18, 52], [18, 40]]]}},
                {"type": "Feature", "properties": {"name": "Central"}, "geometry": {"type": "Polygon", "coordinates": [[[10, 28], [26, 28], [26, 40], [10, 40], [10, 28]]]}},
                {"type": "Feature", "properties": {"name": "East"}, "geometry": {"type": "Polygon", "coordinates": [[[26, 26], [38, 26], [38, 40], [26, 40], [26, 26]]]}},
                {"type": "Feature", "properties": {"name": "SouthWest"}, "geometry": {"type": "Polygon", "coordinates": [[[2, 16], [16, 16], [16, 28], [2, 28], [2, 16]]]}},
                {"type": "Feature", "properties": {"name": "SouthEast"}, "geometry": {"type": "Polygon", "coordinates": [[[16, 14], [30, 14], [30, 28], [16, 28], [16, 14]]]}},
            ],
        }
        geo_data = [
            {"name": _L("西北站点", "Northwest Site"), "value": [9, 46, 110], "coords": [9, 46]},
            {"name": _L("东北站点", "Northeast Site"), "value": [27, 46, 150], "coords": [27, 46]},
            {"name": _L("中部站点", "Central Site"), "value": [18, 34, 170], "coords": [18, 34]},
            {"name": _L("东部站点", "East Site"), "value": [32, 33, 104], "coords": [32, 33]},
            {"name": _L("西南站点", "Southwest Site"), "value": [9, 22, 84], "coords": [9, 22]},
            {"name": _L("东南站点", "Southeast Site"), "value": [23, 21, 128], "coords": [23, 21]},
        ]
        option = P.geo_scatter_chart(geo_data=geo_data, title=title)
        if is_english():
            option["series"][0]["name"] = "Geo Data"
        option["geo"]["map"] = "regions"
        option["geo"]["label"] = {"show": False}
        option["geo"]["itemStyle"] = {"color": "#edf3f7", "borderColor": "#aebcc8", "borderWidth": 1.2}
        option["geo"]["emphasis"] = {"itemStyle": {"color": "#cfe8ec"}}
        option["geo"]["layoutCenter"] = ["50%", "58%"]
        option["geo"]["layoutSize"] = "80%"
        option["geo"]["aspectScale"] = 1.0
        pre_js = ["echarts.registerMap('regions', " + json.dumps(regions, ensure_ascii=False) + ");"]
        return option, pre_js
    if chart_id == "Chart3D":
        data = []
        for xi in range(5):
            for yi in range(5):
                z = 2.0 + 4.5 * abs(math.sin((xi + 1) * 0.9) * math.cos((yi + 1) * 0.7)) + ((xi * 3 + yi * 2) % 4) * 0.7
                data.append([xi, yi, round(max(0.8, z), 2)])
        preset_cfg = P.bar_3d_chart(data=data, title=title)
        x_cats = list((preset_cfg.get("xAxis3D") or {}).get("data") or ["A", "B", "C", "D", "E"])
        y_cats = list((preset_cfg.get("yAxis3D") or {}).get("data") or ["1", "2", "3", "4", "5"])
        option = {
            "title": preset_cfg.get("title", {"text": title, "left": "center"}),
            "tooltip": {"trigger": "item"},
            "grid": {"left": 70, "right": 72, "top": 76, "bottom": 58},
            "xAxis": {
                "type": "category",
                "name": _L("X 轴", "X axis"),
                "data": x_cats,
                "axisTick": {"show": False},
                "splitLine": {"show": False},
            },
            "yAxis": {
                "type": "category",
                "name": _L("Y 轴", "Y axis"),
                "data": y_cats,
                "axisTick": {"show": False},
                "splitLine": {"show": False},
            },
            "series": [
                {
                    "type": "custom",
                    "coordinateSystem": "cartesian2d",
                    "encode": {"x": 0, "y": 1},
                    "renderItem": _CHART3D_RENDER_ITEM_JS,
                    "data": [{"value": [x, y, z]} for x, y, z in data],
                }
            ],
        }
        return option, []
    raise KeyError(f"Unknown chart preview id: {chart_id}")


class _ShotChartConfig:
    """Minimal config holder consumed by ``_prepare_echarts_preset``."""

    def __init__(self, config):
        self._config = config

    def get_chart_config(self, chart_id):
        return self._config

    def unregister_chart(self, chart_id):
        return None

    def clear_all(self):
        return None

    def update_chart(self, chart_id, config):
        self._config = config


def _preview_chart_preset(chart_id: str, parent=None):
    from fluentkit import CaptionLabel
    from fluentkit.components.charts import EChartsWidget

    title_zh, title_en, desc_zh, desc_en, preset_name = _CHART_PREVIEW_META[chart_id]
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    option, pre_js = _build_chart_option(chart_id)
    mgr = _ShotChartConfig(option)
    outer._cleaned = False
    outer._chart_manager = mgr
    holder = QVBoxLayout()
    holder.setContentsMargins(0, 0, 0, 0)
    lay.addLayout(holder)
    info = CaptionLabel(
        _L(f"真实 EChartsWidget 渲染 · 预设：{preset_name}", f"Real EChartsWidget rendering · preset: {preset_name}"),
        outer,
    )
    info.setWordWrap(True)
    lay.addWidget(info)
    mounted = {"chart": None}

    def _mount_real():
        if outer._cleaned or mounted["chart"] is not None:
            return
        chart = None
        try:
            chart = EChartsWidget(outer)
            chart.setMinimumHeight(380)
            chart.setMinimumWidth(820)
            holder.addWidget(chart, 1)
            mounted["chart"] = chart

            def _apply(_ok=True):
                if outer._cleaned or mounted["chart"] is not chart:
                    return
                try:
                    script = (
                        "window.__shotChartError = ''; window.__shotChartApplied = false; window.__shotConsoleErrors = [];\n"
                        "(function(){var log=function(level){return function(){try{window.__shotConsoleErrors.push(level+': '+Array.prototype.map.call(arguments,String).join(' '));}catch(e){}return console['__orig_'+level]?console['__orig_'+level].apply(console,arguments):undefined;};};"
                        "['error','warn'].forEach(function(level){console['__orig_'+level]=console[level];console[level]=log(level);});})();\n"
                        "try {\n"
                        + "\n".join(pre_js)
                        + "\nsetOption("
                        + _chart_js_literal(option)
                        + ");\nwindow.__shotChartApplied = true;\n} catch (e) { window.__shotChartError = String((e && e.stack) || e); }"
                    )
                    chart.page().runJavaScript(script)
                except Exception as exc:
                    info.setText(_L(f"应用图表配置失败：{exc}", f"Failed to apply chart option: {exc}"))

            chart.loadFinished.connect(_apply)
            if getattr(chart, "isLoaded", False):
                _apply(True)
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
            info.setText(_L(f"挂载 EChartsWidget 失败：{exc}", f"Failed to mount EChartsWidget: {exc}"))

    outer._mount_real = _mount_real
    outer._mounted_state = mounted
    outer._info_label = info
    outer._shot_prepare_key = "echarts_preset"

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


# ---------------------------------------------------------------------------
# Vispy scene / 3D asset readers / scene helpers
# ---------------------------------------------------------------------------

def _asset_scene_cleanup(outer, scenes, tempdirs, overlays=()):
    outer._cleaned = False

    def _cleanup():
        if outer._cleaned:
            return
        outer._cleaned = True
        for overlay in overlays:
            for fn_name in ("unbind_scene", "destroy"):
                fn = getattr(overlay, fn_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
                    break
        for scene in scenes:
            if scene is not None:
                try:
                    scene.shutdown()
                except Exception:
                    pass
        for tmp in tempdirs:
            if tmp is not None:
                try:
                    tmp.cleanup()
                except Exception:
                    pass

    outer.cleanup = _cleanup


def _preview_vispy_scene_view(parent=None):
    import tempfile
    from pathlib import Path

    from fluentkit import CaptionLabel, LayerTransform, ReadOptions, Tag, VispySceneView, read_asset
    from examples.vispy.m7_scene_viewer_demo import (
        _write_synthetic_glb,
        _write_synthetic_pcd,
        _write_synthetic_ply,
        _write_synthetic_png,
        _write_synthetic_stl,
    )

    outer, lay = _page(
        "VispySceneView 多格式三维场景",
        "VispySceneView",
        "多格式三维场景视图：同时加载 PCD、STL、PLY、GLB 与图片平面图层并自动适配视角。",
        "Multi-format 3D scene view loading PCD, STL, PLY, GLB and image-plane layers with automatic camera fitting.",
        parent,
    )
    tmp = tempfile.TemporaryDirectory(prefix="shot_vispy_scene_")
    scene = VispySceneView(outer)
    scene.setMinimumHeight(360)
    p = Path(tmp.name)
    layer_ids = []
    try:
        pcd = read_asset(_write_synthetic_pcd(p / "scan_cloud.pcd"), ReadOptions(sample_step=2))
        layer_ids.append(scene.add_asset(pcd, LayerTransform(position=(-3.2, 0.0, 0.0))))
        stl = read_asset(_write_synthetic_stl(p / "reference_cube.stl"))
        layer_ids.append(scene.add_asset(stl, LayerTransform(position=(0.0, 0.0, 0.0))))
        ply = read_asset(_write_synthetic_ply(p / "colored_pyramid.ply"))
        layer_ids.append(scene.add_asset(ply, LayerTransform(position=(2.4, 0.0, 0.0))))
        glb = read_asset(_write_synthetic_glb(p / "assembled_model.glb"))
        layer_ids.append(scene.add_asset(glb, LayerTransform(position=(0.0, 2.4, 0.0))))
        img = read_asset(_write_synthetic_png(p / "reference_image.png"), ReadOptions(image_plane_scale=0.05))
        layer_ids.append(scene.add_asset(img, LayerTransform(position=(4.0, 0.0, 0.0))))
    except Exception as exc:
        lay.addWidget(CaptionLabel(_L(f"场景样例加载失败：{exc}", f"Failed to load scene samples: {exc}"), outer))
    lay.addWidget(scene, 1)
    tags = QHBoxLayout()
    tags.setSpacing(6)
    for label in ("PCD", "STL", "PLY", "GLB", "PNG"):
        tags.addWidget(Tag(label, parent=outer))
    tags.addStretch(1)
    tags.addWidget(CaptionLabel(_L(f"{len(layer_ids)} 个图层 · 多格式混合显示", f"{len(layer_ids)} layers · mixed formats"), outer))
    lay.addLayout(tags)
    _asset_scene_cleanup(outer, [scene], [tmp])
    outer.sceneView = scene
    outer.assetLayerIds = layer_ids
    outer._shot_prepare_key = "vispy_scene"
    return outer


_ASSET_PREVIEW_SPECS = {
    "ImageAsset": {
        "title": ("ImageAsset 图片读取", "ImageAsset"),
        "desc": (
            "通过 read_asset 读取 PNG 图片样本，并作为三维图像平面图层渲染。",
            "Reads a PNG image sample via read_asset and renders it as a 3D image-plane layer.",
        ),
        "ext": "png",
        "options": {"image_plane_scale": 0.05},
        "camera": (68.0, 28.0),
    },
    "PcdAsset": {
        "title": ("PcdAsset 点云读取", "PcdAsset"),
        "desc": (
            "通过 read_asset 读取 PCD 点云样本并渲染为带强度着色的点云图层。",
            "Reads a PCD point-cloud sample via read_asset and renders an intensity-colored point-cloud layer.",
        ),
        "ext": "pcd",
        "options": {"sample_step": 1},
        "camera": (30.0, 32.0),
    },
    "PlyAsset": {
        "title": ("PlyAsset 网格读取", "PlyAsset"),
        "desc": (
            "通过 read_asset 读取带顶点色的 PLY 三角网格样本并渲染为场景网格。",
            "Reads a vertex-colored PLY triangle mesh sample via read_asset and renders a scene mesh.",
        ),
        "ext": "ply",
        "options": {},
        "camera": (26.0, 38.0),
    },
    "StlAsset": {
        "title": ("StlAsset 网格读取", "StlAsset"),
        "desc": (
            "通过 read_asset 读取 STL 三角网格样本并渲染为场景网格。",
            "Reads an STL triangle mesh sample via read_asset and renders a scene mesh.",
        ),
        "ext": "stl",
        "options": {},
        "camera": (28.0, 42.0),
    },
    "GlbAsset": {
        "title": ("GlbAsset 模型读取", "GlbAsset"),
        "desc": (
            "通过 read_asset 读取 GLB 层级节点、子网格与内嵌纹理样本并渲染为场景模型。",
            "Reads a GLB sample with hierarchy nodes, sub-meshes and embedded texture via read_asset and renders it as a scene model.",
        ),
        "ext": "glb",
        "options": {},
        "camera": (24.0, 36.0),
    },
}


def _preview_vispy_asset(asset_id: str, parent=None):
    import tempfile
    from pathlib import Path

    from fluentkit import CaptionLabel, ReadOptions, Tag, VispySceneView, read_asset
    from examples.vispy.m7_scene_viewer_demo import (
        _write_synthetic_glb,
        _write_synthetic_pcd,
        _write_synthetic_ply,
        _write_synthetic_png,
        _write_synthetic_stl,
    )

    spec = _ASSET_PREVIEW_SPECS[asset_id]
    title_zh, title_en = spec["title"]
    desc_zh, desc_en = spec["desc"]
    outer, lay = _page(title_zh, title_en, desc_zh, desc_en, parent)
    writers = {
        "png": _write_synthetic_png,
        "pcd": _write_synthetic_pcd,
        "ply": _write_synthetic_ply,
        "stl": _write_synthetic_stl,
        "glb": _write_synthetic_glb,
    }
    ext = spec["ext"]
    tmp = tempfile.TemporaryDirectory(prefix=f"shot_{asset_id.lower()}_")
    sample_path = writers[ext](Path(tmp.name) / f"sample.{ext}")
    options = ReadOptions(**spec["options"]) if spec["options"] else None
    asset = read_asset(sample_path, options) if options is not None else read_asset(sample_path)
    scene = VispySceneView(outer)
    scene.setMinimumHeight(360)
    layer_id = scene.add_asset(asset)
    lay.addWidget(scene, 1)
    payload = asset.payload
    if hasattr(payload, "point_count"):
        stats_zh = f"{payload.point_count} 个点"
        stats_en = f"{payload.point_count} points"
    elif hasattr(payload, "submeshes"):
        verts = sum(len(sm.vertices) for sm in payload.submeshes)
        faces = sum(len(sm.faces) for sm in payload.submeshes)
        stats_zh = f"{len(payload.submeshes)} 个子网格 · {verts} 顶点 · {faces} 面"
        stats_en = f"{len(payload.submeshes)} sub-meshes · {verts} vertices · {faces} faces"
    else:
        w = getattr(payload, "width", 0)
        h = getattr(payload, "height", 0)
        stats_zh = f"{w}x{h} 像素"
        stats_en = f"{w}x{h} px"
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(Tag(ext.upper(), variant="ACCENT", parent=outer))
    row.addWidget(CaptionLabel(_L(f"read_asset(\"sample.{ext}\") · {stats_zh}", f"read_asset(\"sample.{ext}\") · {stats_en}"), outer), 1)
    lay.addLayout(row)
    _asset_scene_cleanup(outer, [scene], [tmp])
    outer.sceneView = scene
    outer.assetLayerId = layer_id
    outer.asset = asset
    outer._preferred_camera = spec["camera"]
    outer._shot_prepare_key = "vispy_asset"
    return outer


def _preview_color_bar(parent=None):
    import tempfile
    from pathlib import Path

    from fluentkit import CaptionLabel, ReadOptions, Tag, VispySceneView, read_asset
    from fluentkit.components.vispy import ColorBar
    from examples.vispy.m7_scene_viewer_demo import _write_synthetic_pcd

    outer, lay = _page(
        "ColorBar 标量场色阶条",
        "ColorBar",
        "随选中图层标量场同步更新的伪彩梯度色阶条，显示数值范围与刻度。",
        "Pseudo-color gradient color bar synced with the selected layer scalar field, showing value range and ticks.",
        parent,
    )
    tmp = tempfile.TemporaryDirectory(prefix="shot_colorbar_")
    sample = _write_synthetic_pcd(Path(tmp.name) / "scalar_cloud.pcd")
    asset = read_asset(sample, ReadOptions(sample_step=1))
    scene = VispySceneView(outer)
    scene.setMinimumHeight(340)
    layer_id = scene.add_asset(asset)
    bar = ColorBar(scene, orientation="vertical", tick_count=5, unit="", parent=outer)
    bar.setMinimumHeight(220)
    bar.set_range(0.0, 1.0, label=_L("强度", "Intensity"), unit="")
    row = QHBoxLayout()
    row.setSpacing(14)
    row.addWidget(scene, 1)
    bar_col = QVBoxLayout()
    bar_col.setSpacing(6)
    bar_col.addWidget(bar, 0, Qt.AlignmentFlag.AlignHCenter)
    bar_col.addWidget(CaptionLabel(_L("0.0 – 1.0", "0.0 – 1.0"), outer), 0, Qt.AlignmentFlag.AlignHCenter)
    row.addLayout(bar_col)
    lay.addLayout(row, 1)
    foot = QHBoxLayout()
    foot.setSpacing(8)
    foot.addWidget(Tag("INTENSITY", variant="ACCENT", parent=outer))
    foot.addWidget(CaptionLabel(_L("伪彩梯度 · 随选中图层标量场同步", "Pseudo-color gradient · synced to the selected layer scalar field"), outer), 1)
    lay.addLayout(foot)
    _asset_scene_cleanup(outer, [scene], [tmp], overlays=(bar,))
    outer.sceneView = scene
    outer.colorBar = bar
    outer.assetLayerId = layer_id
    outer._preferred_camera = (32.0, 30.0)
    outer._shot_prepare_key = "vispy_colorbar"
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
    "FlipImageDelegate": _preview_flip_image_delegate_real,
    "VerticalFlipView": _preview_vertical_flip_view_real,
    "NavigationPushButton": _preview_navigation_push_button_real,
    "NavigationToolButton": _preview_navigation_tool_button_real,
    "NavigationBarPushButton": _preview_navigation_bar_push_button_real,
    "NavigationItemHeader": _preview_navigation_item_header_real,
    "NavigationAvatarWidget": _preview_navigation_avatar_widget_real,
    "NavigationUserCard": _preview_navigation_user_card_real,
    "PivotItem": _preview_pivot_item_real,
    "SegmentedItem": _preview_segmented_item_real,
    "SegmentedToolItem": _preview_segmented_tool_item,
    "SegmentedToggleToolItem": _preview_segmented_toggle_tool_item_real,
    "TopNavigationBar": _preview_top_navigation_bar_real,
    "TabWidget": _preview_tab_widget_real,
    "RoundTabBar": _preview_round_tab_bar_real,
    "RoundTabWidget": _preview_round_tab_widget_real,
    "FilledNavigationBar": _preview_filled_navigation_bar,
    "FilledMSNavigationBar": _preview_filled_ms_navigation_bar,
    "ToolTip": _preview_tool_tip_real,
    "ToolTipFilter": _preview_tool_tip_filter_real,
    "TeachingTip": _preview_teaching_tip_real,
    "Flyout": _preview_flyout_real,
    "StateToolTip": _preview_state_tool_tip_real,
    "MessageBox": _preview_message_box_real,
    "Dialog": _preview_dialog_real,
    "MessageDialog": _preview_message_dialog_real,
    "MessageBoxBase": _preview_message_box_base_real,
    "MaskDialogBase": _preview_mask_dialog_base_real,
    "FolderListDialog": _preview_folder_list_dialog_real,
    "ColorDialog": _preview_color_dialog_real,
    "FlyoutDialog": _preview_flyout_dialog_real,
    "TopNavigationDialog": _preview_top_navigation_dialog_real,
    "IndeterminateProgressRingDialog": _preview_indeterminate_progress_ring_dialog_real,
    "ShortcutDialog": _preview_shortcut_dialog_real,
    "RoundMenu": _preview_round_menu_real,
    "CheckableMenu": _preview_checkable_menu_real,
    "SystemTrayMenu": _preview_system_tray_menu_real,
    "AcrylicMenu": _preview_acrylic_menu_real,
    "AcrylicLineEditMenu": _preview_acrylic_line_edit_menu_real,
    "AcrylicLineEditBase": _preview_acrylic_line_edit_base_real,
    "TextEditMenu": _preview_text_edit_menu_real,
    "CompleterMenu": _preview_completer_menu_real,
    "AcrylicCompleterMenu": _preview_acrylic_completer_menu_real,
    "MenuBar": _preview_menu_bar_real,
    "MenuBarItem": _preview_menu_bar_item_real,
    "CommandPalette": _preview_command_palette_real,
    "CommandManager": _preview_command_manager_real,
    "CommandBar": _preview_command_bar_real,
    "CommandBarView": _preview_command_bar_view_real,
    "Toast": _preview_toast_real,
    "ProgressToast": _preview_progress_toast_real,
    "IndeterminateProgressToast": _preview_indeterminate_progress_toast_real,
    "ProgressInfoBar": _preview_progress_info_bar_real,
    "RoundProgressInfoBar": _preview_round_progress_info_bar_real,
    "VerticalCommandBar": _preview_vertical_command_bar_real,
    "ResponsiveCommandBar": _preview_responsive_command_bar_real,
    "MovableCommandBar": _preview_movable_command_bar_real,
    "VerticalCommandBarView": _preview_vertical_command_bar_view_real,
    "ResponsiveCommandBarView": _preview_responsive_command_bar_view_real,
    "MovableCommandBarView": _preview_movable_command_bar_view_real,
    "VerticalToolPanel": _preview_vertical_tool_panel_real,
    "VerticalToolPanelView": _preview_vertical_tool_panel_view_real,
    "HorizontalToolPanelView": _preview_horizontal_tool_panel_view_real,
    "ScrollableToolPanelView": _preview_scrollable_tool_panel_view_real,
    "ResponsiveToolPanelView": _preview_responsive_tool_panel_view_real,
    "TeachingTipTailPosition": _preview_teaching_tip_tail,
    "FlyoutAnimation": _preview_flyout_animation,
    "AcrylicBrush": _preview_acrylic_brush,
    "AcrylicLabel": _preview_acrylic_label,
    "AcrylicWidget": _preview_acrylic_widget,
    "AcrylicFlyoutView": _preview_acrylic_flyout_view,
    "AcrylicFlyoutViewBase": _preview_acrylic_flyout_view_base,
    "AcrylicToolTipFilter": _preview_acrylic_tool_tip_filter_real,
    "AcrylicCheckableMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicCheckableMenu", p),
    "AcrylicSystemTrayMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicSystemTrayMenu", p),
    "AcrylicCheckableSystemTrayMenu": lambda p=None: _preview_acrylic_menu_variant("AcrylicCheckableSystemTrayMenu", p),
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
    "FluentWindow": _preview_fluent_window_real,
    "MSFluentWindow": _preview_msfluent_window_real,
    "SplitFluentWindow": _preview_split_fluent_window_real,
    "FilledFluentWindow": _preview_filled_fluent_window_real,
    "FilledMSFluentWindow": _preview_filled_msfluent_window_real,
    "FilledSplitFluentWindow": _preview_filled_split_fluent_window_real,
    "FluentMainWindow": _preview_fluent_main_window_real,
    "TopNavigationFluentWindow": _preview_top_navigation_window_real,
    "GuideWindow": _preview_guide_window_real,
    "DrawerWindow": _preview_drawer_window_real,
    "Drawer": _preview_drawer_real,
    "SplashScreen": _preview_splash_screen_real,
    "FluentHybridWindow": _preview_hybrid_window_real,
    "HybridSplashScreen": _preview_hybrid_splash_real,
    "FluentWidget": _preview_fluent_widget_real,
    "FluentTitleBar": _preview_fluent_title_bar,
    "MSFluentTitleBar": _preview_msfluent_title_bar,
    "SplitTitleBar": _preview_split_title_bar,
    "FluentWidgetTitleBar": _preview_fluent_widget_title_bar,
    "FluentTitleBarButton": _preview_fluent_title_bar_button,
    "InteractiveDrawingWidget": _preview_interactive_drawing_widget_real,
    "FrozenColumnTableView": _preview_frozen_column_table_view_real,
    "FilterBuilder": _preview_filter_builder_real,
    "PropertyInspector": _preview_property_inspector_real,
    "DocumentTabView": _preview_document_tab_view_real,
    "WorkspaceManager": _preview_workspace_manager_real,
    "AutoHideDockManager": _preview_auto_hide_dock_manager_real,
    "TaskCenter": _preview_task_center_real,
    "LogConsole": _preview_log_console_real,
    "NotificationCenter": _preview_notification_center_real,
    "StreamingSceneView": _preview_streaming_scene_view_real,
    "SurfacePicker": _preview_surface_picker_real,
    "SceneProject": _preview_scene_project_real,
    "ConversationWorkspace": _preview_conversation_workspace_real,
    "ConversationCoordinator": _preview_conversation_coordinator_real,
    "MockEventReplayer": _preview_mock_event_replayer_real,
    "WindowMaterialController": _preview_window_material_controller_real,
    "WindowMaterial": _preview_window_material_enum_real,
    "InfoLevel": _preview_info_level_real,
    "InfoBadgePosition": _preview_info_badge_position_real,
    "InfoBadgeManager": _preview_info_badge_manager_real,
    "InfoBarManager": _preview_info_bar_manager_real,
    "setTheme": _preview_set_theme_real,
    "setThemeColor": _preview_set_theme_color_real,
    "QConfig": _preview_qconfig_real,
    "qconfig-singleton": _preview_qconfig_singleton_real,
    "DesignTokensAndStyleHelpers": _preview_design_tokens_real,
    "WindowMaterialAPIs": _preview_window_material_apis_real,
    "FluentTranslator": _preview_fluent_translator_real,
    "AppWorkflows": _preview_app_workflows_real,
    "RequestEpochGuard": _preview_request_epoch_guard_real,
    "RequestToken": _preview_request_token_real,
    "SubmissionLock": _preview_submission_lock_real,
    "AsyncPagedWindowCache": _preview_async_paged_window_cache_real,
    "CloseDecision": _preview_close_decision_real,
    "DocumentRecord": _preview_document_record_real,
    "PresetStore": _preview_preset_store_real,
    "WorkspaceSnapshot": _preview_workspace_snapshot_real,
    "UndoCommand": _preview_undo_command_real,
    "UndoRedoManager": _preview_undo_redo_manager_real,
    "UndoStack": _preview_undo_stack_real,
    "WorkspaceUtils": _preview_workspace_utils_real,
    "layout-helper-enums": _preview_layout_helper_enums_real,
    "ConversationRepository": _preview_conversation_repository_real,
    "ConversationAdapters": _preview_conversation_adapters_real,
    "StreamingMarkdownParser": _preview_streaming_markdown_parser_real,
    "diff-parsing-models": _preview_diff_parsing_models_real,
    "VispyCoreModels": _preview_vispy_core_models_real,
    "DrawingWorkbenchAPI": _preview_drawing_workbench_api_real,
    "io_ext": _preview_io_ext_real,
    "window-material-acceptance": _preview_window_material_acceptance,
    "material_surface": _preview_material_surface,
    "theme-designer": _preview_theme_designer,
    "theme-style-guide": _preview_theme_style_guide,
    "icon-browser": _preview_icon_browser,
    "icon-guide": _preview_icon_guide,
    "LineChart": lambda p=None: _preview_chart_preset("LineChart", p),
    "AreaChart": lambda p=None: _preview_chart_preset("AreaChart", p),
    "BarChart": lambda p=None: _preview_chart_preset("BarChart", p),
    "PieChart": lambda p=None: _preview_chart_preset("PieChart", p),
    "DonutChart": lambda p=None: _preview_chart_preset("DonutChart", p),
    "ScatterChart": lambda p=None: _preview_chart_preset("ScatterChart", p),
    "RadarChart": lambda p=None: _preview_chart_preset("RadarChart", p),
    "GaugeChart": lambda p=None: _preview_chart_preset("GaugeChart", p),
    "CandlestickChart": lambda p=None: _preview_chart_preset("CandlestickChart", p),
    "TreemapChart": lambda p=None: _preview_chart_preset("TreemapChart", p),
    "MapChart": lambda p=None: _preview_chart_preset("MapChart", p),
    "Chart3D": lambda p=None: _preview_chart_preset("Chart3D", p),
    "VispySceneView": _preview_vispy_scene_view,
    "ImageAsset": lambda p=None: _preview_vispy_asset("ImageAsset", p),
    "PcdAsset": lambda p=None: _preview_vispy_asset("PcdAsset", p),
    "PlyAsset": lambda p=None: _preview_vispy_asset("PlyAsset", p),
    "StlAsset": lambda p=None: _preview_vispy_asset("StlAsset", p),
    "GlbAsset": lambda p=None: _preview_vispy_asset("GlbAsset", p),
    "ColorBar": _preview_color_bar,
}


def get_preview_factory(widget_id: str) -> Optional[Callable[[Optional[QWidget]], QWidget]]:
    return WIDGET_SHOT_FACTORIES.get(str(widget_id))


__all__ = ["WIDGET_SHOT_FACTORIES", "get_preview_factory"]
