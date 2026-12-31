# coding:utf-8
"""Per-widget zh/en screenshots for the official docs pages owned by shots-official-b.

Covers pages:
    data-views, tabs-scroll, date-time, dialogs, settings, material-media,
    common-utils, labels-icons, flyout-menu

Outputs:
    docs/site/assets/widgets/<pageId>/<widgetId>.png       (zh, enhanced/custom)
    docs/site/assets/en/widgets/<pageId>/<widgetId>.png    (en, enhanced/custom)
    docs/site/assets/en/<original-relative-path>           (en official images)

Usage (from repo/worktree root):
    set PYTHONPATH=<worktree>
    set PYTHONUTF8=1
    python scripts/shots_official_b.py
    python scripts/shots_official_b.py --only data-views/SortableTableWidget
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Real Windows Qt rendering is required: the offscreen plugin in this
# environment exposes no font families and renders every glyph as tofu.
if sys.platform == "win32":
    os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ.setdefault("PYTHONUTF8", "1")

from PySide6.QtCore import (  # noqa: E402
    QDate,
    QDateTime,
    QLocale,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTime,
)
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractSpinBox,
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import fluentkit as q  # noqa: E402
from fluentkit import (  # noqa: E402
    Action,
    BodyLabel,
    CaptionLabel,
    ColorConfigItem,
    ConfigItem,
    DensityMode,
    FluentIcon as Icon,
    PrimaryPushButton,
    PushButton,
    StrongBodyLabel,
    SubtitleLabel,
    Theme,
    getFont,
    resetDesignTokens,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
)
from fluentkit.common.material_surface import (  # noqa: E402
    SurfaceRole,
    SurfaceState,
    effective_material,
    surface_spec,
)
from fluentkit.common.design_tokens import SemanticColor  # noqa: E402
from fluentkit.components.widgets.views_data import (  # noqa: E402
    BADGE_ROLE,
    CATEGORY_ROLE,
    SUBTITLE_ROLE,
)
from fluentkit.components.widgets.media_image_tools import CropShape  # noqa: E402

SITE_DIR = REPO_ROOT / "docs" / "site"
ASSETS_DIR = SITE_DIR / "assets"
BG = "#f4f6f8"


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def T(lang: str, zh: str, en: str) -> str:
    return zh if lang == "zh" else en


def _set_locale(lang: str) -> None:
    if lang == "zh":
        QLocale.setDefault(QLocale(QLocale.Chinese, QLocale.China))
    else:
        QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))


def _flush(ms: int = 80) -> None:
    app = QApplication.instance()
    if app is not None:
        app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    if app is not None:
        app.processEvents()


def _set_light_theme() -> None:
    resetDesignTokens()
    setTheme(Theme.LIGHT)
    setThemeColor("#009faa")
    setDensity(DensityMode.STANDARD)
    setReducedMotion(False)


def _sample_photo(index: int = 0, w: int = 640, h: int = 360) -> QImage:
    """Deterministic scenic test image (no text) with clear edges and focal point."""
    palettes = [
        ("#037f88", "#1b4a6b", "#ffcf82", "#0b3b4f"),
        ("#4055b5", "#162545", "#ffd59e", "#121a33"),
        ("#0d7a5f", "#1d3b3a", "#f5e3a1", "#0b2a26"),
    ]
    c0, c1, sun, hill = palettes[index % len(palettes)]
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0.0, QColor(c0))
    grad.setColorAt(1.0, QColor(c1))
    painter.fillRect(0, 0, w, h, grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(sun))
    painter.drawEllipse(int(w * 0.62), int(h * 0.14), int(h * 0.26), int(h * 0.26))
    painter.setBrush(QColor(hill))
    painter.drawEllipse(int(-w * 0.15), int(h * 0.55), int(w * 0.9), int(h * 0.9))
    painter.setBrush(QColor(hill).lighter(118))
    painter.drawEllipse(int(w * 0.45), int(h * 0.63), int(w * 0.85), int(h * 0.75))
    painter.setPen(QPen(QColor(255, 255, 255, 60), 4))
    for y in range(int(h * 0.80), h, 14):
        painter.drawLine(0, y, w, y)
    painter.setPen(QPen(QColor("#ffffff"), 3))
    painter.setBrush(QColor("#ffcf82"))
    painter.drawEllipse(int(w * 0.30), int(h * 0.34), 46, 46)
    painter.end()
    return img


def _slide_image(index: int, label: str, w: int = 640, h: int = 320) -> QImage:
    colors = [
        ("#008c95", "#0d5c63"),
        ("#315c9e", "#1b2f5e"),
        ("#8a4b2a", "#4b2a1c"),
        ("#4f7a35", "#284a22"),
    ]
    c0, c1 = colors[index % len(colors)]
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0.0, QColor(c0))
    grad.setColorAt(1.0, QColor(c1))
    painter.fillRect(0, 0, w, h, grad)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 28))
    painter.drawEllipse(int(w * 0.68), int(-h * 0.25), int(h * 0.9), int(h * 0.9))
    painter.setBrush(QColor(255, 255, 255, 20))
    painter.drawEllipse(int(-w * 0.12), int(h * 0.55), int(w * 0.7), int(h * 0.75))
    font = QFont(QApplication.instance().font())
    font.setPointSize(20)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, label)
    painter.end()
    return img


def _watermark_logo() -> QImage:
    w, h = 180, 72
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0.0, QColor("#009faa"))
    grad.setColorAt(1.0, QColor("#0b6e78"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(grad)
    painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)
    font = QFont(QApplication.instance().font())
    font.setPointSize(17)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, "LIBER")
    painter.end()
    return img


# ---------------------------------------------------------------------------
# data-views builders
# ---------------------------------------------------------------------------

def _list_items(lang: str):
    return [
        T(lang, "设计稿", "Design draft"),
        T(lang, "交互原型", "Interactive prototype"),
        T(lang, "使用指南", "User guide"),
        T(lang, "组件规范", "Component spec"),
    ]


def _table_data(lang: str):
    headers = [
        T(lang, "名称", "Name"),
        T(lang, "状态", "Status"),
        T(lang, "负责人", "Owner"),
    ]
    rows = [
        (T(lang, "设计稿", "Design draft"), T(lang, "已确认", "Approved"), T(lang, "林晓", "Lin")),
        (T(lang, "交互原型", "Interactive prototype"), T(lang, "审核中", "In review"), T(lang, "周明", "Zhou")),
        (T(lang, "使用指南", "User guide"), T(lang, "待更新", "Pending"), T(lang, "陈晨", "Chen")),
        (T(lang, "组件规范", "Component spec"), T(lang, "已确认", "Approved"), T(lang, "赵宁", "Zhao")),
    ]
    return headers, rows


def _build_table(widget_cls, lang: str, select_row: int = 1):
    headers, rows = _table_data(lang)
    widget = widget_cls()
    if issubclass(widget_cls, q.TableWidget):
        widget.setColumnCount(len(headers))
        widget.setHorizontalHeaderLabels(headers)
        widget.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                widget.setItem(r, c, QTableWidgetItem(value))
        widget.resizeColumnsToContents()
        widget.setCurrentCell(select_row, 0)
        widget.selectRow(select_row)
    else:
        model = QStandardItemModel(widget)
        model.setHorizontalHeaderLabels(headers)
        for row in rows:
            model.appendRow([QStandardItem(v) for v in row])
        widget.setModel(model)
        widget.setColumnWidth(0, 180)
        widget.setColumnWidth(1, 110)
        widget.setColumnWidth(2, 110)
        widget.setCurrentIndex(model.index(select_row, 0))
        widget.selectRow(select_row)
    widget.horizontalHeader().setStretchLastSection(True)
    return widget


def _build_sortable_table(lang: str, parent):
    table = q.SortableTableWidget()
    headers = [
        T(lang, "名称", "Name"),
        T(lang, "大小 (KB)", "Size (KB)"),
        T(lang, "修改时间", "Modified"),
        T(lang, "状态", "Status"),
    ]
    rows = [
        ("config.json", "12.5", "2026-12-22 18:10", T(lang, "已就绪", "Ready"), {"id": 101}),
        ("warehouse_map.pcd", "4280.0", "2026-12-23 10:30", T(lang, "同步中", "Syncing"), {"id": 102}),
        ("calibration_report.pdf", "318.2", "2026-12-21 09:45", T(lang, "已锁定", "Locked"), {"id": 103}),
        ("frame_0042.png", "956.8", "2026-12-23 14:15", T(lang, "已就绪", "Ready"), {"id": 104}),
        ("nav_runtime.log", "88.0", "2026-12-24 08:05", T(lang, "异常", "Error"), {"id": 105}),
    ]
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setRowCount(len(rows))
    for r, (name, size, mtime, status, meta) in enumerate(rows):
        it_name = QTableWidgetItem(name)
        it_name.setData(Qt.UserRole, meta)
        it_name.setCheckState(Qt.Checked if r == 0 else Qt.Unchecked)
        table.setItem(r, 0, it_name)
        table.setItem(r, 1, QTableWidgetItem(size))
        table.setItem(r, 2, QTableWidgetItem(mtime))
        table.setItem(r, 3, QTableWidgetItem(status))
    table.setColumnWidth(0, 190)
    table.setColumnWidth(1, 120)
    table.setColumnWidth(2, 165)
    table.setColumnWidth(3, 80)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().sortRequested.emit(1, Qt.DescendingOrder)
    table.setCurrentCell(0, 0)
    table.selectRow(0)
    return table, (640, 264)


def _build_round_list_widget(lang: str, parent, transparent: bool = False):
    cls = q.TransparentRoundListWidget if transparent else q.RoundListWidget
    w = cls()
    w.addItems(_list_items(lang))
    w.setCurrentRow(1)
    return w, (300, 200)


def _build_round_list_view(lang: str, parent, transparent: bool = False):
    cls = q.TransparentRoundListView if transparent else q.RoundListView
    w = cls()
    model = QStandardItemModel(w)
    for text in _list_items(lang):
        model.appendRow(QStandardItem(text))
    w.setModel(model)
    w.setCurrentIndex(model.index(1, 0))
    return w, (300, 200)


def _card_entries(lang: str):
    return [
        (
            T(lang, "仪表盘", "Dashboard"),
            T(lang, "实时指标与趋势总览", "Live metrics and trend overview"),
            T(lang, "概览", "Overview"),
            T(lang, "新", "New"),
            Icon.HOME,
        ),
        (
            T(lang, "文件管理", "File Manager"),
            T(lang, "浏览并整理项目文件", "Browse and organize project files"),
            T(lang, "概览", "Overview"),
            "",
            Icon.FOLDER,
        ),
        (
            T(lang, "系统设置", "Settings"),
            T(lang, "外观、快捷键与更新", "Appearance, shortcuts and updates"),
            T(lang, "设置", "Settings"),
            "",
            Icon.SETTING,
        ),
    ]


def _build_category_card_widget(lang: str, parent):
    w = q.CategoryCardListWidget()
    w.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    for title, subtitle, category, badge, icon in _card_entries(lang):
        w.addCardItem(title, subtitle, category=category, badge=badge or None, icon=icon)
    w.setCurrentRow(1)
    return w, (390, 360)


def _build_category_card_view(lang: str, parent):
    w = q.CategoryCardListView()
    w.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    model = QStandardItemModel(w)
    for title, subtitle, category, badge, icon in _card_entries(lang):
        item = QStandardItem(title)
        item.setData(subtitle, SUBTITLE_ROLE)
        item.setData(category, CATEGORY_ROLE)
        if badge:
            item.setData(badge, BADGE_ROLE)
        item.setData(icon, Qt.ItemDataRole.DecorationRole)
        model.appendRow(item)
    w.setModel(model)
    w.setCurrentIndex(model.index(1, 0))
    return w, (390, 360)


# ---------------------------------------------------------------------------
# tabs-scroll builders
# ---------------------------------------------------------------------------

def _build_round_tab_bar(lang: str, parent):
    bar = q.RoundTabBar()
    tabs = [
        (T(lang, "日志", "Logs"), Icon.DOCUMENT),
        (T(lang, "性能", "Performance"), Icon.SPEED_HIGH),
        (T(lang, "网络", "Network"), Icon.GLOBE),
    ]
    for i, (title, icon) in enumerate(tabs):
        bar.addTab(f"shot-tab-{i}", title, icon)
    bar.setCurrentIndex(0)
    return bar, (460, 50)


def _build_round_tab_widget(lang: str, parent):
    w = q.RoundTabWidget()
    w.setAutoCloseEnabled(True)
    pages = [
        (
            T(lang, "概览", "Overview"),
            T(lang, "查看项目概况与最近动态。", "Review the project overview and recent activity."),
        ),
        (
            T(lang, "设置", "Settings"),
            T(lang, "调整界面偏好与启动选项。", "Adjust interface preferences and startup options."),
        ),
        (
            T(lang, "关于", "About"),
            T(lang, "查看版本信息与更新许可。", "View version details and update licenses."),
        ),
    ]
    for i, (label, desc) in enumerate(pages):
        page = QWidget()
        page.setObjectName(f"shot-round-tab-page-{i}")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(6)
        lay.addWidget(StrongBodyLabel(label, page))
        body = BodyLabel(desc, page)
        body.setWordWrap(True)
        lay.addWidget(body)
        lay.addStretch(1)
        w.addTab(page, label)
    w.setCurrentIndex(0)
    return w, (480, 170)


def _build_pager(lang: str, parent):
    p = q.Pager(pageCount=18, showFirstLast=True, showJumpInput=True, showTotalText=True)
    p.setCurrentPage(6)
    return p, (540, 44)


def _carousel_labels(lang: str):
    return [
        T(lang, "概览", "Overview"),
        T(lang, "设计", "Design"),
        T(lang, "发布", "Release"),
    ]


def _build_carousel(kind: str, lang: str, parent):
    labels = _carousel_labels(lang)
    if kind == "HorizontalCarousel":
        c = q.HorizontalCarousel()
        size = (480, 250)
        index = 0
    elif kind == "VerticalCarousel":
        c = q.VerticalCarousel()
        size = (300, 330)
        index = 0
    else:
        c = q.SqueezeCarousel()
        size = (520, 250)
        index = 1
        c.setNavigationButtonsVisible(False)
    c.setFixedSize(*size)
    for i, label in enumerate(labels):
        c.addImage(_slide_image(i, label))
    c.setCurrentIndex(index, animate=False)
    return c, size


def _timeline_items(lang: str):
    return [
        (
            T(lang, "原型已确认", "Prototype approved"),
            T(lang, "进入开发阶段", "Moving into development"),
            T(lang, "昨天", "Yesterday"),
            "success",
        ),
        (
            T(lang, "功能测试", "Feature testing"),
            T(lang, "验证核心使用流程", "Validate core user flows"),
            T(lang, "今天", "Today"),
            "accent",
        ),
        (
            T(lang, "发布准备", "Release prep"),
            T(lang, "整理更新说明与安装包", "Prepare changelog and installer"),
            T(lang, "明天", "Tomorrow"),
            "default",
        ),
    ]


def _build_timeline_widget(lang: str, parent):
    w = q.TimeLineWidget()
    for title, desc, ts, status in _timeline_items(lang):
        w.addItem(title, desc, ts, status=status)
    return w, (430, 224)


def _build_timeline_card(lang: str, parent):
    title, desc, ts, status = _timeline_items(lang)[1]
    w = q.TimeLineCard(title, desc, ts, status=status, icon=Icon.CHECKBOX)
    return w, (400, 82)


def _build_toolbox(lang: str, parent):
    w = q.ToolBox()
    sections = [
        (
            T(lang, "常规", "General"),
            T(lang, "管理启动行为与界面偏好。", "Manage startup behavior and interface preferences."),
            Icon.SETTING,
        ),
        (
            T(lang, "高级", "Advanced"),
            T(lang, "配置缓存、代理与实验性选项。", "Configure cache, proxy and experimental options."),
            Icon.DEVELOPER_TOOLS,
        ),
        (
            T(lang, "关于", "About"),
            T(lang, "查看版本信息与更新许可。", "View version information and update licenses."),
            Icon.INFO,
        ),
    ]
    for title, body, icon in sections:
        label = BodyLabel(body)
        label.setWordWrap(True)
        w.addItem(label, title, icon=icon)
    return w, (440, 226)


# ---------------------------------------------------------------------------
# date-time builders
# ---------------------------------------------------------------------------

def _embed_picker_popup(picker, parent):
    popup = picker.createPopup()
    popup.setWindowFlags(Qt.Widget)
    popup.setParent(parent)
    popup.setAttribute(Qt.WA_TranslucentBackground, False)
    hint = popup.sizeHint()
    popup.setFixedSize(hint)
    popup.show()
    return popup


def _calendar_container(picker, popup):
    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    picker_h = picker.sizeHint().height()
    picker_w = max(picker.sizeHint().width(), picker.minimumWidth())
    popup_w = popup.width()
    popup_h = popup.height()
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(popup, 0, Qt.AlignLeft)
    w = max(340, popup_w, picker_w)
    h = picker_h + 8 + popup_h
    container.setFixedSize(w, h)
    return container, (w, h)


def _build_pro_calendar(lang: str, parent):
    picker = q.ProCalendarPicker()
    picker.setDate(QDate(2026, 12, 23))
    picker.setDisabledWeekdays([6, 7])
    picker.setMarkedDates([QDate(2026, 12, 24), QDate(2026, 12, 30)])
    picker.setFixedWidth(220)
    popup = _embed_picker_popup(picker, None)
    return _calendar_container(picker, popup)


def _build_range_calendar(lang: str, parent):
    picker = q.RangeCalendarPicker()
    picker.setDateRangeValues(QDate(2026, 12, 9), QDate(2026, 12, 23))
    picker.setFixedWidth(260)
    popup = _embed_picker_popup(picker, None)
    return _calendar_container(picker, popup)


def _build_calendar_time(lang: str, parent):
    picker = q.CalendarTimePicker()
    picker.setDateTime(QDateTime(QDate(2026, 12, 23), QTime(14, 30)))
    picker.setFixedWidth(240)
    popup = _embed_picker_popup(picker, None)
    for spin in (popup.hourSpin, popup.minuteSpin, getattr(popup, "secondSpin", None)):
        if spin is not None:
            spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            spin.setAlignment(Qt.AlignCenter)
            spin.setFixedWidth(72)
    popup.layout().activate()
    hint = popup.sizeHint()
    popup.setFixedSize(max(popup.width(), hint.width()), max(popup.height(), hint.height()))
    return _calendar_container(picker, popup)


# ---------------------------------------------------------------------------
# dialogs builders
# ---------------------------------------------------------------------------

def _detach_dialog_body(dlg, parent, width=None):
    body = dlg.widget
    body.setParent(parent)
    body.setAttribute(Qt.WA_TranslucentBackground, False)
    body.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    body._shot_keepalive = dlg
    if width:
        body.setFixedWidth(width)
    body.layout().activate()
    body.adjustSize()
    if width:
        body.setFixedSize(width, body.height())
    return body


def _build_flyout_dialog(lang: str, parent):
    dlg = q.FlyoutDialog(
        T(lang, "导入文件", "Import files"),
        T(lang, "已选择 3 个文件，是否继续导入到当前项目？", "3 files are selected. Continue importing into the current project?"),
        icon=Icon.INFO,
        isClosable=True,
        parent=parent,
        yesText=T(lang, "继续", "Continue"),
        cancelText=T(lang, "取消", "Cancel"),
    )
    body = _detach_dialog_body(dlg, parent, width=420)
    return body, (body.width(), body.height())


def _build_top_nav_dialog(lang: str, parent):
    dlg = q.TopNavigationDialog(
        T(lang, "首选项", "Preferences"),
        parent=parent,
        showButtons=True,
        yesText=T(lang, "保存", "Save"),
        cancelText=T(lang, "取消", "Cancel"),
    )
    pages = [
        (
            "overview",
            Icon.HOME,
            T(lang, "概览", "Overview"),
            T(lang, "常规设置", "General"),
            T(lang, "在此调整界面语言、启动行为与默认工作区。", "Adjust interface language, startup behavior and default workspace here."),
        ),
        (
            "appearance",
            Icon.BRUSH,
            T(lang, "外观", "Appearance"),
            T(lang, "外观与主题", "Appearance"),
            T(lang, "切换浅色或深色主题，并选择应用强调色。", "Switch between light and dark themes and pick the accent color."),
        ),
        (
            "about",
            Icon.INFO,
            T(lang, "关于", "About"),
            T(lang, "版本信息", "Version"),
            T(lang, "PySide6-Fluent-Kit 2.1.1 · 基于 Qt 6 的 Fluent 控件库。", "PySide6-Fluent-Kit 2.1.1 · Fluent components for Qt 6."),
        ),
    ]
    for key, icon, nav_label, title, desc in pages:
        page = QWidget()
        page.setObjectName(key)
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(8)
        lay.addWidget(SubtitleLabel(title, page))
        body = BodyLabel(desc, page)
        body.setWordWrap(True)
        lay.addWidget(body)
        lay.addStretch(1)
        dlg.addSubInterface(page, icon, nav_label)
    body = _detach_dialog_body(dlg, parent, width=820)
    body.setFixedSize(820, 460)
    return body, (820, 460)


def _build_progress_dialog(lang: str, parent):
    dlg = q.IndeterminateProgressRingDialog(
        T(lang, "正在准备更新", "Preparing update"),
        T(lang, "正在校验安装包，请稍候…", "Verifying the package, please wait…"),
        parent=parent,
        cancelable=True,
        ringSize=48,
    )
    dlg.setCancelButtonText(T(lang, "取消", "Cancel"))
    dlg.progressRing.start()
    body = _detach_dialog_body(dlg, parent, width=440)
    _flush(120)
    return body, (body.width(), body.height())


def _build_shortcut_picker(lang: str, parent):
    w = q.ShortcutPicker("Ctrl+K")
    w.setPlaceholderText(T(lang, "点击录制快捷键", "Click to record shortcut"))
    w.setRecordingText(T(lang, "请按下快捷键…", "Press shortcut keys…"))
    return w, (260, 44)


def _build_shortcut_dialog(lang: str, parent):
    dlg = q.ShortcutDialog(
        T(lang, "设置快捷键", "Set Shortcut"),
        T(lang, "按下要指定的组合键。", "Press the key combination you want to assign."),
        "Ctrl+K",
        parent=parent,
    )
    dlg.yesButton.setText(T(lang, "确定", "OK"))
    dlg.cancelButton.setText(T(lang, "取消", "Cancel"))
    body = _detach_dialog_body(dlg, parent, width=420)
    return body, (body.width(), body.height())


# ---------------------------------------------------------------------------
# settings builders
# ---------------------------------------------------------------------------

def _setting_specs(lang: str):
    return {
        "MultiSelectionComboBoxSettingCard": dict(
            title=T(lang, "默认视图", "Default views"),
            content=T(lang, "选择启动时默认显示的页面", "Choose the pages shown at startup"),
            texts=[T(lang, "概览", "Overview"), T(lang, "分析", "Analytics"), T(lang, "设置", "Settings")],
            default=[T(lang, "概览", "Overview")],
        ),
        "ShortcutSettingCard": dict(
            title=T(lang, "全局搜索快捷键", "Global search shortcut"),
            content=T(lang, "按下以打开命令面板", "Press to open the command palette"),
            default="Ctrl+K",
        ),
        "ColorPaletteSettingCard": dict(
            title=T(lang, "强调色", "Accent color"),
            content=T(lang, "用于按钮、选中态与焦点高亮", "Used for buttons, selection and focus highlights"),
            default="#009faa",
        ),
        "CustomColorPaletteSettingCard": dict(
            title=T(lang, "自定义强调色", "Custom accent color"),
            content=T(lang, "从预设或自定义色板中挑选", "Pick from presets or custom swatches"),
            default="#009faa",
        ),
        "ColorPickerSettingCard": dict(
            title=T(lang, "主题色", "Theme color"),
            content=T(lang, "调整界面的主色调", "Adjust the primary color of the interface"),
            default="#009faa",
        ),
        "CustomColorPickerSettingCard": dict(
            title=T(lang, "自定义主题色", "Custom theme color"),
            content=T(lang, "使用自定义拾色器与透明度", "Use the custom picker with alpha support"),
            default="#009faa",
        ),
    }


def _build_setting_card(widget_id: str, lang: str, parent):
    spec = _setting_specs(lang)[widget_id]
    group = "ShotBPreview"
    if widget_id == "MultiSelectionComboBoxSettingCard":
        item = ConfigItem(group, "Views", list(spec["default"]))
        card = q.MultiSelectionComboBoxSettingCard(
            item, Icon.LAYOUT, spec["title"], spec["content"], texts=spec["texts"]
        )
    elif widget_id == "ShortcutSettingCard":
        item = ConfigItem(group, "Shortcut", spec["default"])
        card = q.ShortcutSettingCard(
            item, Icon.SEARCH, spec["title"], spec["content"], defaultShortcut=spec["default"]
        )
    elif widget_id == "ColorPaletteSettingCard":
        item = ColorConfigItem(group, "AccentPalette", spec["default"])
        card = q.ColorPaletteSettingCard(item, Icon.PALETTE, spec["title"], spec["content"])
    elif widget_id == "CustomColorPaletteSettingCard":
        item = ColorConfigItem(group, "CustomAccentPalette", spec["default"])
        card = q.CustomColorPaletteSettingCard(
            item,
            Icon.PALETTE,
            spec["title"],
            spec["content"],
            paletteColors=["#009faa", "#0078d4", "#107c10", "#d83b01", "#744da9", "#e81123"],
            customColors=["#009faa", "#3a6ea5"],
            enableAlpha=False,
        )
    elif widget_id == "ColorPickerSettingCard":
        item = ColorConfigItem(group, "ThemeColor", spec["default"])
        card = q.ColorPickerSettingCard(item, Icon.BRUSH, spec["title"], spec["content"])
        card.colorButton.setText(T(lang, "颜色", "Color"))
    else:
        item = ColorConfigItem(group, "CustomThemeColor", spec["default"])
        card = q.CustomColorPickerSettingCard(
            item,
            Icon.BRUSH,
            spec["title"],
            spec["content"],
            customColors=["#009faa", "#3a6ea5", "#d83b01"],
            enableAlpha=True,
        )
        card.colorButton.setText(T(lang, "颜色", "Color"))
    card.setFixedSize(520, 70)
    return card, (520, 70)


# ---------------------------------------------------------------------------
# material-media builders
# ---------------------------------------------------------------------------

def _build_avatar_picker(lang: str, parent):
    w = q.AvatarPicker(size=128, shape=CropShape.CIRCLE)
    w.setAvatar(_sample_photo(1, 320, 320))
    return w, (w.width(), w.height())


def _build_image_cropper(lang: str, parent):
    w = q.ImageCropper(shape=CropShape.RECTANGLE)
    w.setFixedSize(360, 280)
    w.setImage(_sample_photo(0))
    return w, (360, 280)


def _build_image_comparison(lang: str, parent):
    w = q.ImageComparisonSlider(split_position=0.5)
    w.setFixedSize(420, 260)
    w.setBeforeImage(_sample_photo(0))
    w.setAfterImage(_sample_photo(2))
    w.setLabels(T(lang, "原图", "Before"), T(lang, "处理后", "After"))
    return w, (420, 260)


def _build_image_magnifier(lang: str, parent):
    w = q.ImageMagnifierWidget(zoom_factor=2.2, lens_radius=58.0)
    w.setFixedSize(400, 260)
    w.setImage(_sample_photo(1))
    w.setLensPosition(QPointF(248.0, 118.0))
    return w, (400, 260)


def _build_text_watermark(lang: str, parent):
    w = q.TextWatermarkWidget(T(lang, "机密 · 内部资料", "CONFIDENTIAL"))
    w.setFixedSize(360, 240)
    w.setImage(_sample_photo(0))
    w.setOpacity(0.34)
    w.setAngle(-24.0)
    w.setTiled(True)
    return w, (360, 240)


def _build_image_watermark(lang: str, parent):
    w = q.ImageWatermarkWidget(watermark=_watermark_logo())
    w.setFixedSize(360, 240)
    w.setImage(_sample_photo(2))
    w.setOpacity(0.42)
    w.setAngle(-18.0)
    w.setTiled(True)
    return w, (360, 240)


def _build_waveform(lang: str, parent):
    samples = [
        math.sin(i / 3.0) * math.cos(i / 45.0) * (0.55 + 0.45 * math.sin(i / 97.0))
        for i in range(1024)
    ]
    w = q.AudiowaveformWidget(samples=samples)
    w.setProgress(0.42)
    w.setInteractive(True)
    w.setPlaceholderText(T(lang, "暂无音频采样", "No audio samples"))
    return w, (480, 110)


def _build_drop_widget(widget_id: str, lang: str, parent):
    if widget_id == "DropSingleFileWidget":
        w = q.DropSingleFileWidget(allowed_extensions=[".png", ".jpg", ".pdf"])
        return w, (360, 172)
    if widget_id == "DropMultiFilesWidget":
        w = q.DropMultiFilesWidget(allowed_extensions=[".png", ".jpg", ".pdf"], max_files=8)
        return w, (360, 184)
    if widget_id == "DropSingleFolderWidget":
        w = q.DropSingleFolderWidget()
        return w, (360, 172)
    w = q.DropMultiFoldersWidget(max_folders=6)
    return w, (360, 184)


# ---------------------------------------------------------------------------
# common-utils representative panels
# ---------------------------------------------------------------------------

def _panel_base(lang: str, title_zh: str, title_en: str, subtitle_zh: str, subtitle_en: str, size):
    panel = QFrame()
    panel.setObjectName("ShotInfoPanel")
    panel.setFixedSize(*size)
    panel.setStyleSheet(
        "#ShotInfoPanel { background-color: #ffffff; border: 1px solid #dfe4ea; border-radius: 10px; }"
        " #ShotInfoPanel QLabel { background: transparent; }"
    )
    lay = QVBoxLayout(panel)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(10)
    lay.addWidget(StrongBodyLabel(T(lang, title_zh, title_en), panel))
    sub = CaptionLabel(T(lang, subtitle_zh, subtitle_en), panel)
    sub.setWordWrap(True)
    lay.addWidget(sub)
    return panel, lay


def _build_window_material_panel(lang: str, parent):
    panel, lay = _panel_base(
        lang,
        "窗口材质与表面解析 API",
        "Window Material & Surface APIs",
        "surface_spec() 按材质模式解析 BASE / NAV / CONTENT / CARD / INPUT / POPUP / DATA 表面颜色、边框与圆角。",
        "surface_spec() resolves surface color, border and radius for BASE / NAV / CONTENT / CARD / INPUT / POPUP / DATA roles.",
        (560, 310),
    )
    modes = ["solid", "mica", "mica_alt", "acrylic", "high_contrast"]
    current = effective_material(panel)
    chip_row = QHBoxLayout()
    chip_row.setSpacing(6)
    chip_row.addWidget(CaptionLabel(T(lang, "材质模式:", "Material modes:"), panel))
    for mode in modes:
        chip = QLabel(mode, panel)
        active = mode == current
        if active:
            chip.setStyleSheet(
                "QLabel { background: #009faa; color: #ffffff; border-radius: 10px; padding: 3px 10px; font-weight: 600; }"
            )
        else:
            chip.setStyleSheet(
                "QLabel { background: #eef2f5; color: #4b5563; border: 1px solid #dfe4ea; border-radius: 10px; padding: 3px 10px; }"
            )
        chip_row.addWidget(chip)
    chip_row.addStretch(1)
    lay.addLayout(chip_row)

    grid = QGridLayout()
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(10)
    for col in range(4):
        grid.setColumnStretch(col, 1)
    roles = [
        SurfaceRole.BASE,
        SurfaceRole.NAV,
        SurfaceRole.CONTENT,
        SurfaceRole.CARD,
        SurfaceRole.INPUT,
        SurfaceRole.POPUP,
        SurfaceRole.DATA,
    ]
    for i, role in enumerate(roles):
        spec = surface_spec(panel, role, SurfaceState.NORMAL)
        tile = QFrame(panel)
        tile.setObjectName(f"SurfaceTile-{role.value}")
        bg = spec.background.name()
        border = spec.border.name()
        tile.setStyleSheet(
            f"#SurfaceTile-{role.value} {{ background-color: {bg}; border: 1px solid {border}; border-radius: 6px; }}"
        )
        tlay = QVBoxLayout(tile)
        tlay.setContentsMargins(10, 8, 10, 8)
        tlay.setSpacing(2)
        name_lbl = QLabel(role.value.upper(), tile)
        name_lbl.setStyleSheet(f"color: {spec.foreground.name()}; font-weight: 600; background: transparent;")
        hex_lbl = QLabel(f"{bg}  r{spec.radius}", tile)
        hex_lbl.setStyleSheet(f"color: {spec.secondaryForeground.name()}; font-size: 11px; background: transparent;")
        tlay.addWidget(name_lbl)
        tlay.addWidget(hex_lbl)
        grid.addWidget(tile, i // 4, i % 4)
    lay.addLayout(grid, 1)
    return panel, (560, 310)


def _build_design_tokens_panel(lang: str, parent):
    panel, lay = _panel_base(
        lang,
        "设计令牌与样式辅助",
        "Design Tokens & Style Helpers",
        "designTokens 提供语义色、尺寸度量、三档密度与动效时长，并支持控件级局部覆盖。",
        "designTokens exposes semantic colors, metrics, three density tiers and motion durations with per-widget overrides.",
        (560, 290),
    )
    hue_row = QHBoxLayout()
    hue_row.setSpacing(5)
    hue_row.addWidget(CaptionLabel(T(lang, "语义色:", "Semantic colors:"), panel))
    for token in (
        SemanticColor.ACCENT,
        SemanticColor.SUCCESS,
        SemanticColor.WARNING,
        SemanticColor.ERROR,
        SemanticColor.INFO,
    ):
        color = q.designTokens.resolveColor(token, Theme.LIGHT, panel)
        swatch = QFrame(panel)
        swatch.setFixedSize(30, 20)
        swatch.setStyleSheet(
            f"background-color: {color.name()}; border: 1px solid {color.darker(120).name()}; border-radius: 5px;"
        )
        swatch.setToolTip(token.name.lower())
        hue_row.addWidget(swatch)
        hue_row.addWidget(CaptionLabel(token.name.lower(), panel))
    hue_row.addStretch(1)
    lay.addLayout(hue_row)

    metrics = q.designTokens.resolveMetrics(DensityMode.STANDARD, panel)
    for keys in (
        ["controlHeight", "controlRadius", "spacing"],
        ["pageMargin", "containerRadius", "tableRowHeight"],
    ):
        metric_row = QHBoxLayout()
        metric_row.setSpacing(6)
        for key in keys:
            chip = QLabel(f"{key}  {metrics.get(key, '-')}", panel)
            chip.setStyleSheet(
                "QLabel { background: #eef2f5; color: #1f2937; border: 1px solid #dfe4ea; border-radius: 6px; padding: 4px 8px; }"
            )
            metric_row.addWidget(chip)
        metric_row.addStretch(1)
        lay.addLayout(metric_row)

    density_row = QHBoxLayout()
    density_row.setSpacing(8)
    density_row.addWidget(CaptionLabel(T(lang, "密度:", "Density:"), panel))
    for mode, zh, en in (
        (DensityMode.COMPACT, "紧凑", "Compact"),
        (DensityMode.STANDARD, "标准", "Standard"),
        (DensityMode.COMFORTABLE, "宽松", "Comfortable"),
    ):
        active = mode == DensityMode.STANDARD
        chip = QLabel(T(lang, zh, en), panel)
        if active:
            chip.setStyleSheet(
                "QLabel { background: #009faa; color: #ffffff; border-radius: 11px; padding: 4px 12px; font-weight: 600; }"
            )
        else:
            chip.setStyleSheet(
                "QLabel { background: #eef2f5; color: #4b5563; border: 1px solid #dfe4ea; border-radius: 11px; padding: 4px 12px; }"
            )
        density_row.addWidget(chip)
    density_row.addStretch(1)
    lay.addLayout(density_row)

    note = CaptionLabel(
        T(
            lang,
            "支持 setWidgetDensity / setWidgetSemanticColor / setMetricOverride 等局部覆盖，以及 QSS 与字体辅助函数。",
            "Supports setWidgetDensity / setWidgetSemanticColor / setMetricOverride overrides plus QSS and font helpers.",
        ),
        panel,
    )
    note.setWordWrap(True)
    lay.addWidget(note)
    lay.addStretch(1)
    return panel, (560, 290)


# ---------------------------------------------------------------------------
# Official English image re-renders
# ---------------------------------------------------------------------------

def _en_flyout_menu_preview(parent):
    """English replacement for assets/flyout-menu-preview.png."""
    panel = QWidget()
    panel.setObjectName("ShotFlyoutPreview")
    panel.setStyleSheet("#ShotFlyoutPreview { background: transparent; }")
    lay = QHBoxLayout(panel)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(18)

    view = q.FlyoutView("FlyoutView", "Lightweight flyout with custom buttons.")
    confirm = PrimaryPushButton("Confirm", view)
    view.addWidget(confirm, 0, Qt.AlignLeft)
    view.setFixedSize(300, 112)
    lay.addWidget(view, 0, Qt.AlignVCenter)

    bar = QFrame(panel)
    bar.setObjectName("AccentNotify")
    bar.setFixedSize(272, 52)
    bar.setStyleSheet("#AccentNotify { background-color: #009faa; border-radius: 8px; }")
    blay = QHBoxLayout(bar)
    blay.setContentsMargins(14, 8, 10, 8)
    blay.setSpacing(10)
    icon_lbl = QLabel("⟳", bar)
    icon_lbl.setStyleSheet("color: #ffffff; font-size: 20px; background: transparent;")
    blay.addWidget(icon_lbl)
    text_col = QVBoxLayout()
    text_col.setContentsMargins(0, 0, 0, 0)
    text_col.setSpacing(0)
    title = QLabel("Exporting", bar)
    title.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 600; background: transparent;")
    sub = QLabel("Completed 68%, please wait...", bar)
    sub.setStyleSheet("color: rgba(255,255,255,0.92); font-size: 11px; background: transparent;")
    text_col.addWidget(title)
    text_col.addWidget(sub)
    blay.addLayout(text_col, 1)
    close_lbl = QLabel("✕", bar)
    close_lbl.setStyleSheet("color: rgba(255,255,255,0.9); font-size: 13px; background: transparent;")
    blay.addWidget(close_lbl)
    lay.addWidget(bar, 0, Qt.AlignVCenter)
    lay.addStretch(1)
    panel.setFixedSize(646, 150)
    return panel, (646, 150)


def _en_round_menu_preview(parent):
    """English replacement for assets/round-menu-preview.png."""
    menu = q.RoundMenu()
    for icon, text in (
        (Icon.COPY, "Copy"),
        (Icon.PASTE, "Paste"),
        (Icon.SAVE, "Save"),
        (Icon.DELETE, "Delete"),
    ):
        menu.addAction(Action(icon, text))
    menu.show()
    _flush(220)
    menu.adjustSize()
    _flush(120)
    pm = menu.view.grab()
    menu.close()
    _flush(40)
    dpr = pm.devicePixelRatio() or 1.0
    logical_w = int(round(pm.width() / dpr))
    logical_h = int(round(pm.height() / dpr))
    lbl = QLabel()
    lbl.setPixmap(pm)
    lbl.setFixedSize(logical_w, logical_h)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet("background: transparent;")
    return lbl, (logical_w, logical_h), {"bg": "#eef2f6", "pad": 26}


def _en_tabs_scroll_preview(parent):
    """English replacement for assets/tabs-scroll-preview.png."""
    panel = QWidget()
    panel.setObjectName("ShotTabsPreview")
    panel.setStyleSheet("#ShotTabsPreview { background: transparent; }")
    lay = QVBoxLayout(panel)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)

    bar = q.TabBar()
    bar.addTab("logs", "Logs", Icon.DOCUMENT)
    bar.addTab("perf", "Performance", Icon.SPEED_HIGH)
    bar.setFixedWidth(430)
    lay.addWidget(bar, 0, Qt.AlignLeft)

    row = QHBoxLayout()
    row.setSpacing(24)
    pips = q.PipsPager()
    pips.setPageNumber(5)
    pips.setCurrentIndex(1)
    pips.setFixedWidth(120)
    row.addWidget(pips, 0, Qt.AlignVCenter)

    info = QFrame(panel)
    info.setObjectName("SmoothScrollInfo")
    info.setStyleSheet(
        "#SmoothScrollInfo { background: transparent; border: 1px solid #c9d1da; border-radius: 2px; }"
    )
    info.setFixedSize(300, 56)
    ilay = QVBoxLayout(info)
    ilay.setContentsMargins(8, 4, 8, 4)
    ilay.setSpacing(0)
    l1 = QLabel("SmoothScrollArea damped scrolling", info)
    l1.setStyleSheet("font-size: 13px; color: #1f2937; background: transparent;")
    l2 = QLabel("Smooth wheel and touchpad scrolling.", info)
    l2.setStyleSheet("font-size: 13px; color: #1f2937; background: transparent;")
    ilay.addWidget(l1)
    ilay.addWidget(l2)
    row.addWidget(info, 0, Qt.AlignVCenter)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addStretch(1)
    panel.setFixedSize(600, 138)
    return panel, (600, 138)


def _en_dialogs_preview(parent):
    """English replacement for assets/dialogs-preview.png (Rename dialog)."""
    class RenameDialog(q.MessageBoxBase):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.titleEdit = q.LineEdit(self.widget)
            self.titleEdit.setText("Rename project")
            font = self.titleEdit.font()
            font.setPointSize(15)
            font.setBold(True)
            self.titleEdit.setFont(font)
            self.titleEdit.setFixedHeight(40)
            self.titleEdit.setStyleSheet("QLineEdit { border: 1px solid #d0d7de; border-radius: 8px; padding: 2px 10px; background: #ffffff; }")
            self.nameEdit = q.LineEdit(self.widget)
            self.nameEdit.setText("demo_project")
            self.nameEdit.setFixedHeight(36)
            self.viewLayout.addWidget(self.titleEdit)
            self.viewLayout.addSpacing(4)
            self.viewLayout.addWidget(self.nameEdit)
            self.yesButton.setText("OK")
            self.cancelButton.setText("Cancel")
            self.widget.setFixedWidth(440)

    dlg = RenameDialog(parent)
    body = _detach_dialog_body(dlg, parent, width=440)
    body.setFixedSize(440, body.height())
    return body, (body.width(), body.height()), {"bg": "#dfe4ea", "pad": 32}


def _en_folder_list_dialog(parent):
    """English replacement for assets/folder-list-dialog-preview.png."""
    dlg = q.FolderListDialog(
        ["C:/Projects/App", "D:/Assets/Icons"],
        "Manage working directories",
        "Select local directories to index",
        parent,
    )
    dlg.widget.setFixedWidth(350)
    dlg.completeButton.setText("Done")
    body = _detach_dialog_body(dlg, parent)
    body.setFixedWidth(350)
    body.adjustSize()
    return body, (body.width(), body.height()), {"bg": "#dfe4ea", "pad": 0}


def _en_folder_color_dialog(parent):
    """English replacement for assets/folder-color-dialog-preview.png."""
    dlg = q.ColorDialog("#009faa", "Choose theme color", parent)
    body = _detach_dialog_body(dlg, parent)
    dlg.yesButton.setText("OK")
    dlg.cancelButton.setText("Cancel")
    return body, (body.width(), body.height()), {"bg": "#e8edf2", "pad": 0}


def _en_datetime_preview(parent):
    """English replacement for assets/official-datetime.png."""
    panel = QWidget()
    panel.setObjectName("ShotDatetimePreview")
    panel.setStyleSheet("#ShotDatetimePreview { background: transparent; }")
    lay = QVBoxLayout(panel)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)

    row1 = QHBoxLayout()
    row1.setSpacing(18)
    cp = q.CalendarPicker()
    cp.setDate(QDate(2026, 12, 23))
    tp = q.TimePicker()
    tp.setTime(QTime(14, 30))
    row1.addWidget(cp)
    row1.addWidget(tp)
    row1.addStretch(1)
    lay.addLayout(row1)

    row2 = QHBoxLayout()
    row2.setSpacing(18)
    dp = q.DatePicker()
    dp.setDate(QDate(2026, 12, 23))
    ap = q.AMTimePicker()
    ap.setTime(QTime(14, 30))
    row2.addWidget(dp)
    row2.addWidget(ap)
    row2.addStretch(1)
    lay.addLayout(row2)

    panel.setFixedSize(736, 110)
    return panel, (736, 110)


# ---------------------------------------------------------------------------
# Registry: page -> widgetId -> builder
# ---------------------------------------------------------------------------

def _settings_builder(widget_id):
    return lambda lang, parent: _build_setting_card(widget_id, lang, parent)


def _drop_builder(widget_id):
    return lambda lang, parent: _build_drop_widget(widget_id, lang, parent)


def _table_builder(widget_cls, size):
    return lambda lang, parent: (_build_table(widget_cls, lang, select_row=1), size)


PAGES = {
    "data-views": {
        "SortableTableWidget": _build_sortable_table,
        "RoundListWidget": lambda lang, p: _build_round_list_widget(lang, p, False),
        "RoundListView": lambda lang, p: _build_round_list_view(lang, p, False),
        "TransparentRoundListWidget": lambda lang, p: _build_round_list_widget(lang, p, True),
        "TransparentRoundListView": lambda lang, p: _build_round_list_view(lang, p, True),
        "CategoryCardListWidget": _build_category_card_widget,
        "CategoryCardListView": _build_category_card_view,
        "RoundTableWidget": _table_builder(q.RoundTableWidget, (460, 212)),
        "RoundTableView": _table_builder(q.RoundTableView, (460, 212)),
        "LineTableWidget": _table_builder(q.LineTableWidget, (460, 200)),
        "LineTableView": _table_builder(q.LineTableView, (460, 200)),
        "GridTableWidget": _table_builder(q.GridTableWidget, (460, 200)),
        "GridTableView": _table_builder(q.GridTableView, (460, 200)),
    },
    "tabs-scroll": {
        "RoundTabBar": _build_round_tab_bar,
        "RoundTabWidget": _build_round_tab_widget,
        "Pager": _build_pager,
        "HorizontalCarousel": lambda lang, p: _build_carousel("HorizontalCarousel", lang, p),
        "VerticalCarousel": lambda lang, p: _build_carousel("VerticalCarousel", lang, p),
        "SqueezeCarousel": lambda lang, p: _build_carousel("SqueezeCarousel", lang, p),
        "TimeLineWidget": _build_timeline_widget,
        "TimeLineCard": _build_timeline_card,
        "ToolBox": _build_toolbox,
    },
    "date-time": {
        "ProCalendarPicker": _build_pro_calendar,
        "RangeCalendarPicker": _build_range_calendar,
        "CalendarTimePicker": _build_calendar_time,
    },
    "dialogs": {
        "FlyoutDialog": _build_flyout_dialog,
        "TopNavigationDialog": _build_top_nav_dialog,
        "IndeterminateProgressRingDialog": _build_progress_dialog,
        "ShortcutPicker": _build_shortcut_picker,
        "ShortcutDialog": _build_shortcut_dialog,
    },
    "settings": {
        "MultiSelectionComboBoxSettingCard": _settings_builder("MultiSelectionComboBoxSettingCard"),
        "ShortcutSettingCard": _settings_builder("ShortcutSettingCard"),
        "ColorPaletteSettingCard": _settings_builder("ColorPaletteSettingCard"),
        "CustomColorPaletteSettingCard": _settings_builder("CustomColorPaletteSettingCard"),
        "ColorPickerSettingCard": _settings_builder("ColorPickerSettingCard"),
        "CustomColorPickerSettingCard": _settings_builder("CustomColorPickerSettingCard"),
    },
    "material-media": {
        "AvatarPicker": _build_avatar_picker,
        "ImageCropper": _build_image_cropper,
        "ImageComparisonSlider": _build_image_comparison,
        "ImageMagnifierWidget": _build_image_magnifier,
        "TextWatermarkWidget": _build_text_watermark,
        "ImageWatermarkWidget": _build_image_watermark,
        "AudiowaveformWidget": _build_waveform,
        "DropSingleFileWidget": _drop_builder("DropSingleFileWidget"),
        "DropMultiFilesWidget": _drop_builder("DropMultiFilesWidget"),
        "DropSingleFolderWidget": _drop_builder("DropSingleFolderWidget"),
        "DropMultiFoldersWidget": _drop_builder("DropMultiFoldersWidget"),
    },
    "common-utils": {
        "WindowMaterialAPIs": _build_window_material_panel,
        "DesignTokensAndStyleHelpers": _build_design_tokens_panel,
    },
}

# Existing official images referenced by the owned pages that must get an English version.
OFFICIAL_EN_COPY = [
    "assets/official-labels-icons.png",
    "assets/avatar-image-preview.png",
    "assets/official-data-views.png",
    "assets/flip-pager-preview.png",
    "assets/official-settings.png",
    "assets/material-media-preview.png",
]

OFFICIAL_EN_RERENDER = {
    "assets/flyout-menu-preview.png": _en_flyout_menu_preview,
    "assets/round-menu-preview.png": _en_round_menu_preview,
    "assets/tabs-scroll-preview.png": _en_tabs_scroll_preview,
    "assets/official-datetime.png": _en_datetime_preview,
    "assets/dialogs-preview.png": _en_dialogs_preview,
    "assets/folder-list-dialog-preview.png": _en_folder_list_dialog,
    "assets/folder-color-dialog-preview.png": _en_folder_color_dialog,
}


# ---------------------------------------------------------------------------
# Rendering engine
# ---------------------------------------------------------------------------

def render_builder(builder, lang: str, out_path: Path) -> tuple[int, int]:
    _set_locale(lang)
    host = QWidget()
    host.setObjectName("ShotBHost")
    host.setAttribute(Qt.WA_StyledBackground, True)
    host.setStyleSheet(f"#ShotBHost {{ background-color: {BG}; }}")

    result = builder(lang, host)
    opts = {}
    if len(result) == 3:
        widget, size, opts = result
    else:
        widget, size = result
    pad = opts.get("pad", 18)
    bg = opts.get("bg", BG)
    host.setStyleSheet(f"#ShotBHost {{ background-color: {bg}; }}")

    lay = QVBoxLayout(host)
    lay.setContentsMargins(pad, pad, pad, pad)
    lay.setSpacing(0)
    if widget.parent() is not host:
        widget.setParent(host)
    if size is not None:
        widget.setFixedSize(int(size[0]), int(size[1]))
    lay.addWidget(widget, 0, Qt.AlignCenter)

    if size is not None:
        host.setFixedSize(int(size[0]) + 2 * pad, int(size[1]) + 2 * pad)
    else:
        host.adjustSize()
    host.move(-12000, -12000)
    host.show()
    _flush(opts.get("wait", 140))

    pm = host.grab()
    if pm.isNull():
        raise RuntimeError(f"Null grab for {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not pm.save(str(out_path), "PNG"):
        raise RuntimeError(f"Failed to save {out_path}")

    host.hide()
    host.close()
    host.deleteLater()
    _flush(30)
    return pm.width(), pm.height()


def run(args) -> None:
    if not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = "windows"
    app = QApplication.instance() or QApplication([])
    _set_light_theme()

    # Keep QConfig writes out of the worktree.
    tmp_cfg_dir = tempfile.mkdtemp(prefix="shotb_cfg_")
    old_cfg_file = q.qconfig.file
    q.qconfig.file = Path(tmp_cfg_dir) / "config.json"

    only = set(args.only.split(",")) if args.only else None
    report = []
    try:
        for page_id, builders in PAGES.items():
            for widget_id, builder in builders.items():
                key = f"{page_id}/{widget_id}"
                if only and key not in only:
                    continue
                for lang in ("zh", "en"):
                    if lang == "zh":
                        out = ASSETS_DIR / "widgets" / page_id / f"{widget_id}.png"
                    else:
                        out = ASSETS_DIR / "en" / "widgets" / page_id / f"{widget_id}.png"
                    try:
                        w, h = render_builder(builder, lang, out)
                    except Exception as exc:  # pragma: no cover - diagnostic path
                        raise RuntimeError(f"[{key}][{lang}] {type(exc).__name__}: {exc}") from exc
                    report.append((str(out.relative_to(REPO_ROOT)), w, h))
                    print(f"OK {out.relative_to(REPO_ROOT)} ({w}x{h})")

        for rel in OFFICIAL_EN_COPY:
            if only and f"official-en/{Path(rel).stem}" not in only:
                continue
            src = SITE_DIR / rel
            dst = ASSETS_DIR / "en" / rel[len("assets/"):]
            if not src.exists():
                raise RuntimeError(f"Missing source asset: {src}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"COPY {dst.relative_to(REPO_ROOT)}")
            report.append((str(dst.relative_to(REPO_ROOT)), None, None))

        for rel, builder in OFFICIAL_EN_RERENDER.items():
            if only and f"official-en/{Path(rel).stem}" not in only:
                continue
            dst = ASSETS_DIR / "en" / rel[len("assets/"):]
            w, h = render_builder(lambda lang, parent, _b=builder: _b(parent), "en", dst)
            report.append((str(dst.relative_to(REPO_ROOT)), w, h))
            print(f"OK {dst.relative_to(REPO_ROOT)} ({w}x{h})")
    finally:
        q.qconfig.file = old_cfg_file
        try:
            shutil.rmtree(tmp_cfg_dir, ignore_errors=True)
        except Exception:
            pass
    print(f"Done: {len(report)} assets")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default="", help="Comma-separated page/widget keys, e.g. data-views/RoundListWidget,official-en/dialogs-preview")
    args = parser.parse_args()
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
