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
