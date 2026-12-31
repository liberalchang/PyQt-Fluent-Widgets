# coding:utf-8
"""Generate per-widget Chinese/English screenshots for official docs pages (scope A).

Covers the enhanced/custom widgets on 10 pages of docs/site/data-official.js:
buttons, selection, combos, sliders, text-inputs, cards-layout, windows,
navigation-widgets, feedback, progress.

Outputs:
- docs/site/assets/widgets/<pageId>/<widgetId>.png        (Chinese)
- docs/site/assets/en/widgets/<pageId>/<widgetId>.png     (English)
- docs/site/assets/en/<existing official asset>           (English copies / redraws)

Also refreshes the target widgets' `images` entries in data-official.js and
adds all generated PNG dimensions to docs/site/asset-dims.js.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import traceback
from typing import Callable, Dict, List, Tuple

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SITE_DIR = REPO_ROOT / "docs" / "site"
ASSETS_DIR = SITE_DIR / "assets"
DATA_OFFICIAL = SITE_DIR / "data-official.js"
ASSET_DIMS = SITE_DIR / "asset-dims.js"

TARGET_PAGES = [
    "buttons",
    "selection",
    "combos",
    "sliders",
    "text-inputs",
    "cards-layout",
    "windows",
    "navigation-widgets",
    "feedback",
    "progress",
]

# Official assets referenced by origin=official widgets on the target pages.
OFFICIAL_ASSETS_TO_COPY = [
    "assets/btn-push.png",
    "assets/btn-tool.png",
    "assets/btn-primary-push.png",
    "assets/btn-primary-tool.png",
    "assets/btn-transparent-push.png",
    "assets/btn-transparent-tool.png",
    "assets/btn-hyperlink.png",
    "assets/btn-toggle.png",
    "assets/btn-pill.png",
    "assets/btn-dropdown.png",
    "assets/btn-split.png",
    "assets/btn-radio.png",
    "assets/official-inputs-basic.png",
    "assets/combos-preview.png",
    "assets/sliders-preview.png",
    "assets/official-inputs-text.png",
    "assets/official-cards.png",
    "assets/splash-screen-preview.png",
    "assets/windows-nav-preview.png",
    "assets/official-navigation.png",
    "assets/official-feedback.png",
    "assets/progress-preview.png",
]

PAD = 24
BG = "#f5f7fa"

_app = None
_translator = None


def _L(lang: str, zh: str, en: str) -> str:
    return zh if lang == "zh" else en


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

def _init_qt() -> None:
    global _app
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication(sys.argv[:1])

    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    families: List[str] = []
    for fname in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "segoeuib.ttf", "consola.ttf"):
        fpath = win_fonts / fname
        if fpath.exists():
            fid = QFontDatabase.addApplicationFont(str(fpath))
            if fid >= 0:
                families.extend(QFontDatabase.applicationFontFamilies(fid))
    preferred = "Microsoft YaHei UI"
    if preferred not in families:
        preferred = next((f for f in families if "YaHei" in f), families[0] if families else "Segoe UI")
    _app.setFont(QFont(preferred, 10))


def _install_translator(lang: str) -> None:
    global _translator
    from PySide6.QtCore import QLocale
    from fluentkit.common.translator import FluentTranslator

    if _translator is not None:
        _app.removeTranslator(_translator)
        _translator = None
    if lang == "en":
        locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
    else:
        locale = QLocale(QLocale.Language.Chinese, QLocale.Country.China)
    _translator = FluentTranslator(locale, _app)
    _app.installTranslator(_translator)


def _set_light_theme() -> None:
    from fluentkit import DensityMode, Theme, resetDesignTokens, setDensity, setReducedMotion, setTheme, setThemeColor

    resetDesignTokens()
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    setDensity(DensityMode.STANDARD)
    setReducedMotion(False)


def _flush(ms: int = 90) -> None:
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
    if ms > 0:
        QTest.qWait(ms)
    if app is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()


def _cleanup(widget) -> None:
    if widget is None:
        return
    for name in ("cleanup", "shutdown", "stop"):
        fn = getattr(widget, name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    try:
        widget.close()
    except Exception:
        pass
    try:
        widget.deleteLater()
    except Exception:
        pass
    _flush(20)


# ---------------------------------------------------------------------------
# Layout helpers
# ---------------------------------------------------------------------------

def _new_host(content_w: int, content_h: int, pad: int = PAD):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("OfficialShotHost")
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    host.setStyleSheet(f"#OfficialShotHost {{ background-color: {BG}; }}")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(pad, pad, pad, pad)
    lay.setSpacing(0)
    host.setFixedSize(content_w + pad * 2, content_h + pad * 2)
    return host, lay


def _host(control, content_w: int, content_h: int, *, pad: int = PAD, align=None):
    from PySide6.QtCore import Qt

    host, lay = _new_host(content_w, content_h, pad)
    lay.addWidget(control, 0, align if align is not None else Qt.AlignmentFlag.AlignCenter)
    return host


def _label(host, text: str, size: int = 12, bold: bool = False, color: str | None = None):
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QLabel

    lbl = QLabel(text, host)
    font = QFont(_app.font())
    font.setPointSize(size)
    font.setBold(bold)
    lbl.setFont(font)
    if color:
        lbl.setStyleSheet(f"color: {color}; background: transparent;")
    else:
        lbl.setStyleSheet("background: transparent;")
    lbl.setWordWrap(True)
    return lbl


# ---------------------------------------------------------------------------
# Button builders
# ---------------------------------------------------------------------------

def _button_host(w, content_w: int = 280, content_h: int = 48):
    w.adjustSize()
    return _host(w, content_w, content_h)


def _push_builder(cls_name: str, zh: str, en: str, icon_name: str | None = None,
                  accent: bool = False, icon_size: int | None = None):
    def build(lang: str):
        import fluentkit as q
        from fluentkit import FluentIcon as FIF
        from PySide6.QtCore import QSize

        w = getattr(q, cls_name)()
        w.setText(_L(lang, zh, en))
        if icon_name:
            w.setIcon(getattr(FIF, icon_name))
            if icon_size:
                w.setIconSize(QSize(icon_size, icon_size))
        if accent and hasattr(w, "setAccent"):
            w.setAccent(True)
        return _button_host(w)
    return build


def _tool_builder(cls_name: str, tooltip_zh: str, tooltip_en: str, icon_name: str,
                  url: str | None = None):
    def build(lang: str):
        import fluentkit as q
        from fluentkit import FluentIcon as FIF

        w = getattr(q, cls_name)()
        w.setIcon(getattr(FIF, icon_name))
        w.setToolTip(_L(lang, tooltip_zh, tooltip_en))
        if url is not None and hasattr(w, "setUrl"):
            w.setUrl(url)
        return _button_host(w)
    return build


def _build_chip(lang: str):
    import fluentkit as q

    w = q.Chip(_L(lang, "仅看已完成", "Completed only"), checkable=True, checked=True)
    w.adjustSize()
    return _host(w, 280, 40)


# ---------------------------------------------------------------------------
# Selection / combos / sliders / inputs
# ---------------------------------------------------------------------------

def _build_subtitle_checkbox(lang: str):
    import fluentkit as q

    w = q.SubtitleCheckBox()
    w.setText(_L(lang, "自动保存", "Auto save"))
    w.setSubtitle(_L(lang, "每五分钟保存一次草稿", "Save a draft every five minutes"))
    w.setChecked(True)
    w.adjustSize()
    return _host(w, 380, 68)


def _build_subtitle_radio(lang: str):
    import fluentkit as q

    w = q.SubtitleRadioButton()
    w.setText(_L(lang, "高画质", "High quality"))
    w.setSubtitle(_L(lang, "优先保证画质与细节", "Prioritize image quality and detail"))
    w.setChecked(True)
    w.adjustSize()
    return _host(w, 380, 68)


def _build_font_combo(lang: str):
    import fluentkit as q

    w = q.FontComboBox(populate=False)
    w.reloadFonts(["Segoe UI", "Microsoft YaHei", "Consolas", "Arial", "Georgia", "Calibri"])
    w.setCurrentText("Segoe UI")
    w.setFixedSize(300, 36)
    return _host(w, 340, 48)


def _build_multi_combo(lang: str):
    import fluentkit as q

    names = _L(lang, "设计,开发,测试", "Design,Development,Testing").split(",")
    w = q.MultiSelectionComboBox()
    w.addItems(names)
    w.setSelectedTexts(names[:2])
    w.setFixedSize(320, 36)
    return _host(w, 360, 48)


def _build_transparent_combo(lang: str):
    import fluentkit as q

    names = _L(lang, "设计,开发,测试", "Design,Development,Testing").split(",")
    w = q.TransparentComboBox()
    w.addItems(names)
    w.setCurrentIndex(1)
    w.setFixedSize(300, 36)
    return _host(w, 340, 48)


def _build_tree_combo(lang: str):
    import fluentkit as q

    roots = _L(lang, "设计,开发", "Design,Development").split(",")
    children = _L(lang, "计划,评审", "Plan,Review").split(",")
    w = q.TreeComboBox()
    w.setPlaceholderText(_L(lang, "选择项目", "Select a project"))
    root = w.addTopLevelItem(roots[0])
    child = w.addChildItem(root, children[0])
    root2 = w.addTopLevelItem(roots[1])
    w.addChildItem(root2, children[1])
    root.setExpanded(True)
    w.setCurrentItem(child)
    w.setFixedSize(320, 36)
    return _host(w, 360, 48)


def _build_multi_tree_combo(lang: str):
    import fluentkit as q

    roots = _L(lang, "设计,开发", "Design,Development").split(",")
    children = _L(lang, "计划,评审", "Plan,Review").split(",")
    w = q.MultiSelectionTreeComboBox()
    r1 = w.addTopLevelItem(roots[0])
    c1 = w.addChildItem(r1, children[0])
    w.addChildItem(r1, children[1])
    r2 = w.addTopLevelItem(roots[1])
    w.addChildItem(r2, children[0])
    c4 = w.addChildItem(r2, children[1])
    r1.setExpanded(True)
    r2.setExpanded(True)
    w.setItemChecked(c1, True)
    w.setItemChecked(c4, True)
    w.setFixedSize(320, 36)
    return _host(w, 360, 48)


def _build_clickable_slider(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt

    w = q.ClickableSlider(Qt.Orientation.Horizontal)
    w.setRange(0, 100)
    w.setValue(35)
    w.setFixedSize(380, 32)
    return _host(w, 420, 48)


def _build_tooltip_slider(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt

    w = q.ToolTipSlider(Qt.Orientation.Horizontal)
    w.setRange(0, 100)
    w.setValue(60)
    w.setFixedSize(380, 32)
    return _host(w, 420, 48)


def _build_range_slider(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt

    w = q.RangeSlider(Qt.Orientation.Horizontal)
    w.setRange(0, 100)
    w.setValues(20, 80)
    w.setFixedSize(380, 40)
    return _host(w, 420, 56)


def _build_label_line_edit(lang: str):
    import fluentkit as q

    if lang == "zh":
        w = q.LabelLineEdit(prefix="端口", suffix="TCP")
        w.setPlaceholderText("输入端口")
        w.setText("8080")
    else:
        w = q.LabelLineEdit(prefix="https://", suffix=".com")
        w.setPlaceholderText("Enter domain")
        w.setText("github")
    w.setFixedSize(380, 36)
    return _host(w, 420, 48)


def _build_code_edit(lang: str):
    import fluentkit as q

    w = q.CodeEdit()
    if lang == "zh":
        w.setPlainText('def greet(name):\n    return f"你好，{name}"\n\nprint(greet("世界"))')
    else:
        w.setPlainText('def greet(name):\n    return f"Hello, {name}"\n\nprint(greet("World"))')
    w.setFixedSize(440, 140)
    return _host(w, 440, 140)


def _build_pin_box(lang: str):
    import fluentkit as q

    w = q.PinBox(6)
    w.setText("482916")
    w.adjustSize()
    return _host(w, 320, 56)


def _build_token_line_edit(lang: str):
    import fluentkit as q

    w = q.TokenLineEdit()
    w.setTokens(_L(lang, "设计,开发", "Design,Development").split(","))
    w.setPlaceholderText(_L(lang, "输入标签后按回车", "Type a tag and press Enter"))
    w.setFixedSize(440, 48)
    return _host(w, 440, 48)


def _build_outlined_text_edit(lang: str):
    import fluentkit as q

    w = q.OutlinedTextEdit()
    w.setPlainText(_L(lang, "项目说明\n在这里查看或编辑正文。", "Project notes\nReview or edit the content here."))
    w.setFixedSize(420, 110)
    return _host(w, 420, 110)


def _build_outlined_plain_text_edit(lang: str):
    import fluentkit as q

    w = q.OutlinedPlainTextEdit()
    w.setPlainText(_L(lang, "日志输出\n初始化完成。", "Log output\nInitialization complete."))
    w.setFixedSize(420, 110)
    return _host(w, 420, 110)


def _build_outlined_text_browser(lang: str):
    import fluentkit as q

    w = q.OutlinedTextBrowser()
    w.setPlainText(_L(lang, "项目文档\n这是只读的富文本预览。", "Project docs\nThis is a read-only rich text preview."))
    w.setFixedSize(420, 110)
    return _host(w, 420, 110)


# ---------------------------------------------------------------------------
# Cards / layouts
# ---------------------------------------------------------------------------

def _build_waterfall(lang: str):
    import fluentkit as q
    from PySide6.QtWidgets import QWidget

    container = QWidget()
    container.setFixedSize(440, 220)
    layout = q.WaterfallLayout(container, column_width=130)
    for i, height in enumerate((58, 88, 66, 72, 56, 60)):
        card = q.PushButton(_L(lang, f"项目 {i + 1}", f"Item {i + 1}"))
        card.setFixedHeight(height)
        layout.addWidget(card)
    return _host(container, 440, 220)


def _build_accent_card(lang: str):
    import fluentkit as q
    from PySide6.QtWidgets import QVBoxLayout

    card = q.AccentCardWidget()
    lay = QVBoxLayout(card)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(4)
    title = _label(card, _L(lang, "强调卡片", "Accent card"), 13, True, "#ffffff")
    sub = _label(card, _L(lang, "主题色渐变背景", "Theme-colored gradient surface"), 10, False, "#f2fbfc")
    lay.addWidget(title)
    lay.addWidget(sub)
    lay.addStretch(1)
    card.setFixedSize(320, 120)
    return _host(card, 320, 120)


def _build_dashboard_card(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF

    card = q.DashboardCardWidget(
        _L(lang, "已完成", "Completed"), "18 / 24", _L(lang, "本周任务", "This week"), FIF.HOME
    )
    card.setFixedSize(300, 130)
    return _host(card, 300, 130)


def _build_content_dashboard_card(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF

    card = q.ContentDashboardCardWidget(
        _L(lang, "每周任务", "Weekly tasks"),
        "18 / 24",
        _L(lang, "完成 75%", "75% complete"),
        FIF.HOME,
        _L(lang, "更新于 2 分钟前", "Updated 2 min ago"),
    )
    bar = q.FilledProgressBar(useAni=False)
    bar.setValue(75)
    card.addContentWidget(bar)
    card.setFixedSize(320, 190)
    return _host(card, 320, 190)


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

def _window_page(key: str, text: str, parent):
    import fluentkit as q
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    page = QWidget(parent)
    page.setObjectName(key)
    lay = QVBoxLayout(page)
    lay.setContentsMargins(20, 20, 20, 20)
    lbl = q.SubtitleLabel(text, page)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(lbl, 1)
    return page


def _fill_window(win, lang: str, items, expand: bool = False):
    from fluentkit import NavigationItemPosition

    for key, icon, zh, en in items:
        page = _window_page(key, _L(lang, zh + "页面", en + " page"), win)
        pos = NavigationItemPosition.BOTTOM if key == "settings" else NavigationItemPosition.TOP
        try:
            win.addSubInterface(page, icon, _L(lang, zh, en), position=pos)
        except TypeError:
            win.addSubInterface(page, icon, _L(lang, zh, en))
    if expand:
        try:
            win.navigationInterface.expand(useAni=False)
        except Exception:
            pass


def _nav_items(lang: str):
    from fluentkit import FluentIcon as FIF

    return [
        ("overview", FIF.HOME, "概览", "Overview"),
        ("settings", FIF.SETTING, "设置", "Settings"),
    ]


def _build_filled_fluent_window(lang: str):
    import fluentkit as q

    win = q.FilledFluentWindow(showReturnButton=True)
    win.setWindowTitle(_L(lang, "填充窗口示例", "Filled Fluent Window"))
    win.setFixedSize(760, 460)
    _fill_window(win, lang, _nav_items(lang), expand=True)
    return win


def _build_filled_ms_window(lang: str):
    import fluentkit as q

    win = q.FilledMSFluentWindow()
    win.setWindowTitle(_L(lang, "微软商店风格窗口", "Microsoft Store Style Window"))
    win.setFixedSize(760, 460)
    _fill_window(win, lang, _nav_items(lang), expand=False)
    return win


def _build_filled_split_window(lang: str):
    import fluentkit as q

    win = q.FilledSplitFluentWindow()
    win.setWindowTitle(_L(lang, "拆分填充窗口", "Split Filled Window"))
    win.setFixedSize(760, 460)
    _fill_window(win, lang, _nav_items(lang), expand=True)
    return win


def _build_fluent_main_window(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF

    win = q.FluentMainWindow()
    win.setWindowTitle(_L(lang, "流畅主窗口", "Fluent Main Window"))
    win.setFixedSize(680, 400)
    win.addMenu(_L(lang, "文件", "File")).addAction(q.Action(FIF.SAVE, _L(lang, "保存", "Save")))
    win.addMenu(_L(lang, "编辑", "Edit")).addAction(q.Action(FIF.COPY, _L(lang, "复制", "Copy")))
    toolbar = win.addToolBar(_L(lang, "工具", "Tools"))
    toolbar.addAction(q.Action(FIF.ADD, _L(lang, "新建", "New")))
    toolbar.addAction(q.Action(FIF.SAVE, _L(lang, "保存", "Save")))
    toolbar.addAction(q.Action(FIF.DELETE, _L(lang, "删除", "Delete")))
    toolbar.setFixedWidth(280)
    win.setCentralWidget(q.BodyLabel(_L(lang, "  选择工具命令开始编辑", "  Choose a tool command to start editing")))
    win.showStatusMessage(_L(lang, "就绪", "Ready"))
    return win


def _build_guide_window(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF

    if lang == "zh":
        win = q.GuideWindow(prevText="上一步", nextText="下一步", finishText="完成")
    else:
        win = q.GuideWindow(prevText="Back", nextText="Next", finishText="Finish")
    win.setWindowTitle(_L(lang, "分步引导", "Guided Setup"))
    win.setFixedSize(680, 420)
    steps = [
        ("stepWelcome", FIF.HOME, "欢迎", "Welcome", "欢迎使用分步引导窗口", "Welcome to the guided window"),
        ("stepDetails", FIF.EDIT, "详情", "Details", "确认配置详情", "Review the configuration details"),
        ("stepFinish", FIF.CHECKBOX, "完成", "Finish", "全部步骤已完成", "All steps are complete"),
    ]
    for key, icon, zh_name, en_name, zh_text, en_text in steps:
        page = _window_page(key, _L(lang, zh_text, en_text), win)
        win.addStep(page, icon, _L(lang, zh_name, en_name))
    win.setCurrentIndex(1)
    if lang == "en":
        win.stepLabel.setText(f"Step {win.currentIndex() + 1} / {win.stepCount()}")
    return win


# ---------------------------------------------------------------------------
# Navigation widgets
# ---------------------------------------------------------------------------

def _build_filled_nav_bar(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF, NavigationItemPosition

    bar = q.FilledNavigationBar()
    bar.addItem("home", FIF.HOME, _L(lang, "概览", "Overview"))
    bar.addItem("folder", FIF.FOLDER, _L(lang, "文件", "Files"))
    bar.addItem("settings", FIF.SETTING, _L(lang, "设置", "Settings"), position=NavigationItemPosition.BOTTOM)
    bar.setCurrentItem("home")
    bar.setFixedSize(88, 240)
    return _host(bar, 88, 240)


def _build_filled_ms_nav_bar(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF, NavigationItemPosition

    bar = q.FilledMSNavigationBar()
    bar.addItem("home", FIF.HOME, _L(lang, "概览", "Overview"))
    bar.addItem("folder", FIF.FOLDER, _L(lang, "文件", "Files"))
    bar.addItem("settings", FIF.SETTING, _L(lang, "设置", "Settings"), position=NavigationItemPosition.BOTTOM)
    bar.setCurrentItem("home")
    bar.setFixedSize(88, 240)
    return _host(bar, 88, 240)


def _build_lite_filter(cls_name: str, multi: bool, selection: List[int]):
    def build(lang: str):
        import fluentkit as q

        items = _L(lang, "全部,进行中,已完成", "All,In progress,Completed").split(",")
        w = getattr(q, cls_name)(items)
        if multi:
            w.setSelectedIndexes(selection)
        else:
            w.setCurrentIndex(selection[0])
        w.setFixedSize(380, 36)
        return _host(w, 380, 44)
    return build


# ---------------------------------------------------------------------------
# Feedback widgets
# ---------------------------------------------------------------------------

def _host_with(content_w: int, content_h: int):
    return _new_host(content_w, content_h)


def _build_toast(lang: str):
    import fluentkit as q
    from fluentkit import InfoBarPosition
    from PySide6.QtCore import Qt

    host, lay = _host_with(480, 96)
    toast = q.Toast(
        _L(lang, "文件校验完成", "File check complete"),
        _L(lang, "共 12 个文件已通过校验", "12 files passed validation"),
        icon=q.InfoBarIcon.SUCCESS,
        duration=-1,
        parent=host,
        position=InfoBarPosition.NONE,
    )
    lay.addWidget(toast, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_progress_toast(lang: str):
    import fluentkit as q
    from fluentkit import InfoBarPosition
    from PySide6.QtCore import Qt

    host, lay = _host_with(480, 120)
    toast = q.ProgressToast(
        _L(lang, "正在导出", "Exporting"),
        _L(lang, "正在打包项目文件", "Packaging project files"),
        duration=-1,
        parent=host,
        position=InfoBarPosition.NONE,
    )
    toast.setValue(64)
    toast.setPercentVisible(True)
    lay.addWidget(toast, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_indeterminate_toast(lang: str):
    import fluentkit as q
    from fluentkit import InfoBarPosition
    from PySide6.QtCore import Qt

    host, lay = _host_with(480, 116)
    toast = q.IndeterminateProgressToast(
        _L(lang, "正在同步", "Syncing"),
        _L(lang, "请稍候…", "Please wait..."),
        duration=-1,
        parent=host,
        position=InfoBarPosition.NONE,
    )
    lay.addWidget(toast, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_simple_toast(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt

    host, lay = _host_with(480, 76)
    toast = q.SimpleToastView(
        _L(lang, "保存完成", "Saved successfully"),
        icon=q.InfoBarIcon.SUCCESS,
        title=_L(lang, "通知", "Notice"),
        isClosable=True,
        parent=host,
    )
    lay.addWidget(toast, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_progress_info_bar(lang: str):
    import fluentkit as q
    from fluentkit import InfoBarPosition
    from PySide6.QtCore import Qt

    host, lay = _host_with(500, 140)
    bar = q.ProgressInfoBar(
        q.InfoBarIcon.INFORMATION,
        _L(lang, "文件校验", "File check"),
        _L(lang, "正在校验 12 个文件", "Validating 12 files"),
        orient=Qt.Orientation.Vertical,
        duration=-1,
        position=InfoBarPosition.NONE,
        parent=host,
    )
    bar.setValue(64)
    lay.addWidget(bar, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_round_progress_info_bar(lang: str):
    import fluentkit as q
    from fluentkit import InfoBarPosition
    from PySide6.QtCore import Qt

    host, lay = _host_with(500, 92)
    bar = q.RoundProgressInfoBar(
        q.InfoBarIcon.INFORMATION,
        _L(lang, "正在同步", "Syncing"),
        _L(lang, "已完成 64%", "64% complete"),
        orient=Qt.Orientation.Horizontal,
        duration=-1,
        position=InfoBarPosition.NONE,
        parent=host,
    )
    bar.setValue(64)
    lay.addWidget(bar, 0, Qt.AlignmentFlag.AlignCenter)
    return host


def _build_no_internet(lang: str):
    import fluentkit as q

    w = q.NoInternetStatusWidget(
        _L(lang, "无网络连接", "No internet connection"),
        _L(lang, "无法连接到网络，请检查您的网络设置后重试。", "Cannot reach the network. Check your network settings and try again."),
        _L(lang, "重试", "Retry"),
    )
    w.setFixedSize(560, 300)
    return _host(w, 560, 300)


def _build_article_skeleton(lang: str):
    import fluentkit as q

    w = q.ArticleSkeleton(showImage=True, showMeta=True, lineCount=3, animated=False)
    w.setFixedSize(360, 240)
    return _host(w, 360, 240)


def _build_circle_persona(lang: str):
    import fluentkit as q

    w = q.CirclePersonaSkeleton(lineCount=2, showAction=True, animated=False)
    w.setFixedSize(380, 64)
    return _host(w, 380, 64)


def _build_square_persona(lang: str):
    import fluentkit as q

    w = q.SquarePersonaSkeleton(lineCount=2, showAction=True, animated=False)
    w.setFixedSize(380, 64)
    return _host(w, 380, 64)


def _build_star(lang: str):
    import fluentkit as q

    w = q.StarWidget(fillRatio=0.7, size=32)
    return _host(w, 220, 56)


def _build_single_score(lang: str):
    import fluentkit as q

    w = q.SingleScoreWidget(maxScore=5, score=3.5, showValueText=True)
    w.setFixedSize(300, 40)
    return _host(w, 300, 40)


def _build_multi_score(lang: str):
    import fluentkit as q

    items = [(_L(lang, "易用性", "Usability"), 4.5), (_L(lang, "视觉", "Visuals"), 4.0)]
    w = q.MultiScoreWidget(items, starSize=20)
    w.avgTitleLabel.setText(_L(lang, "平均值", "Average"))
    w.setFixedSize(360, 130)
    return _host(w, 360, 130)


# ---------------------------------------------------------------------------
# Progress widgets
# ---------------------------------------------------------------------------

def _build_filled_progress(lang: str):
    import fluentkit as q

    w = q.FilledProgressBar(useAni=False)
    w.setValue(65)
    w.setFixedSize(380, 18)
    return _host(w, 380, 48)


def _build_progress_button(lang: str):
    import fluentkit as q

    w = q.ProgressPushButton(_L(lang, "保存更改", "Save changes"), useAni=False)
    w.setProgressTextVisible(True)
    w.setValue(60)
    w.setFixedSize(220, 36)
    return _host(w, 280, 48)


def _build_indeterminate_button(lang: str):
    import fluentkit as q

    w = q.IndeterminateProgressPushButton(
        _L(lang, "开始", "Start"),
        loadingText=_L(lang, "处理中", "Processing"),
        disableWhileLoading=False,
    )
    w.setLoading(True)
    w.adjustSize()
    return _host(w, 280, 48)


def _build_step_progress(lang: str):
    import fluentkit as q

    steps = _L(lang, "选择文件,校验,完成", "Select file,Validate,Finish").split(",")
    w = q.StepProgressBar(steps)
    w.setCurrentStep(1)
    w.setClickable(True)
    w.setFixedSize(480, 80)
    return _host(w, 480, 80)


def _build_multi_segment_ring(lang: str):
    import fluentkit as q

    w = q.MultiSegmentProgressRing(strokeWidth=10, useAni=False)
    w.setFixedSize(160, 160)
    w.setSegments([
        (50, "#009faa", _L(lang, "已完成", "Done")),
        (30, "#3574be", _L(lang, "进行中", "Active")),
        (20, "#c9ced6", _L(lang, "待处理", "Pending")),
    ])
    w.setCenterText(_L(lang, "完成率", "Progress"), "80%")
    return _host(w, 200, 160)


def _build_radial_gauge(lang: str):
    import fluentkit as q

    w = q.RadialGauge(minimum=0.0, maximum=100.0, unit="%",
                      title=_L(lang, "完成度", "Completion"), useAni=False)
    w.setValue(65)
    w.setFixedSize(180, 180)
    return _host(w, 180, 180)


# ---------------------------------------------------------------------------
# Builder registry
# ---------------------------------------------------------------------------

BUILDERS: Dict[Tuple[str, str], Callable[[str], object]] = {
    # buttons
    ("buttons", "FilledPushButton"): _push_builder("FilledPushButton", "保存更改", "Save changes", "SAVE"),
    ("buttons", "FilledToolButton"): _tool_builder("FilledToolButton", "新建", "New", "ADD"),
    ("buttons", "OutlinedPushButton"): _push_builder("OutlinedPushButton", "导出报表", "Export report", "DOWNLOAD"),
    ("buttons", "OutlinedToolButton"): _tool_builder("OutlinedToolButton", "编辑", "Edit", "EDIT"),
    ("buttons", "TextPushButton"): _push_builder("TextPushButton", "了解更多", "Learn more"),
    ("buttons", "TextToolButton"): _tool_builder("TextToolButton", "更多", "More", "MORE"),
    ("buttons", "RoundPushButton"): _push_builder("RoundPushButton", "分享", "Share", "SHARE", accent=True),
    ("buttons", "RoundToolButton"): _tool_builder("RoundToolButton", "设置", "Settings", "SETTING"),
    ("buttons", "HyperlinkToolButton"): _tool_builder(
        "HyperlinkToolButton", "打开文档", "Open documentation", "LINK",
        url="https://liberalchang.github.io/PySide6-Fluent-Kit/",
    ),
    ("buttons", "GlassPushButton"): _push_builder("GlassPushButton", "查看详情", "View details"),
    ("buttons", "LuminaPushButton"): _push_builder("LuminaPushButton", "生成主题", "Generate theme"),
    ("buttons", "TransparentCircleToolButton"): _tool_builder(
        "TransparentCircleToolButton", "添加", "Add", "ADD"
    ),
    ("buttons", "Chip"): _build_chip,
    # selection
    ("selection", "SubtitleCheckBox"): _build_subtitle_checkbox,
    ("selection", "SubtitleRadioButton"): _build_subtitle_radio,
    # combos
    ("combos", "FontComboBox"): _build_font_combo,
    ("combos", "MultiSelectionComboBox"): _build_multi_combo,
    ("combos", "TransparentComboBox"): _build_transparent_combo,
    ("combos", "TreeComboBox"): _build_tree_combo,
    ("combos", "MultiSelectionTreeComboBox"): _build_multi_tree_combo,
    # sliders
    ("sliders", "ClickableSlider"): _build_clickable_slider,
    ("sliders", "ToolTipSlider"): _build_tooltip_slider,
    ("sliders", "RangeSlider"): _build_range_slider,
    # text inputs
    ("text-inputs", "LabelLineEdit"): _build_label_line_edit,
    ("text-inputs", "CodeEdit"): _build_code_edit,
    ("text-inputs", "PinBox"): _build_pin_box,
    ("text-inputs", "TokenLineEdit"): _build_token_line_edit,
    ("text-inputs", "OutlinedTextEdit"): _build_outlined_text_edit,
    ("text-inputs", "OutlinedPlainTextEdit"): _build_outlined_plain_text_edit,
    ("text-inputs", "OutlinedTextBrowser"): _build_outlined_text_browser,
    # cards & layout
    ("cards-layout", "WaterfallLayout"): _build_waterfall,
    ("cards-layout", "AccentCardWidget"): _build_accent_card,
    ("cards-layout", "DashboardCardWidget"): _build_dashboard_card,
    ("cards-layout", "ContentDashboardCardWidget"): _build_content_dashboard_card,
    # windows
    ("windows", "FilledFluentWindow"): _build_filled_fluent_window,
    ("windows", "FilledMSFluentWindow"): _build_filled_ms_window,
    ("windows", "FilledSplitFluentWindow"): _build_filled_split_window,
    ("windows", "FluentMainWindow"): _build_fluent_main_window,
    ("windows", "GuideWindow"): _build_guide_window,
    # navigation widgets
    ("navigation-widgets", "FilledNavigationBar"): _build_filled_nav_bar,
    ("navigation-widgets", "FilledMSNavigationBar"): _build_filled_ms_nav_bar,
    ("navigation-widgets", "ExclusiveLiteFilter"): _build_lite_filter("ExclusiveLiteFilter", False, [0]),
    ("navigation-widgets", "MultiSelectionLiteFilter"): _build_lite_filter("MultiSelectionLiteFilter", True, [0, 2]),
    ("navigation-widgets", "OutlinedExclusiveLiteFilter"): _build_lite_filter(
        "OutlinedExclusiveLiteFilter", False, [1]
    ),
    ("navigation-widgets", "OutlinedMultiSelectionLiteFilter"): _build_lite_filter(
        "OutlinedMultiSelectionLiteFilter", True, [0, 1]
    ),
    # feedback
    ("feedback", "Toast"): _build_toast,
    ("feedback", "ProgressToast"): _build_progress_toast,
    ("feedback", "IndeterminateProgressToast"): _build_indeterminate_toast,
    ("feedback", "SimpleToastView"): _build_simple_toast,
    ("feedback", "ProgressInfoBar"): _build_progress_info_bar,
    ("feedback", "RoundProgressInfoBar"): _build_round_progress_info_bar,
    ("feedback", "NoInternetStatusWidget"): _build_no_internet,
    ("feedback", "ArticleSkeleton"): _build_article_skeleton,
    ("feedback", "CirclePersonaSkeleton"): _build_circle_persona,
    ("feedback", "SquarePersonaSkeleton"): _build_square_persona,
    ("feedback", "StarWidget"): _build_star,
    ("feedback", "SingleScoreWidget"): _build_single_score,
    ("feedback", "MultiScoreWidget"): _build_multi_score,
    # progress
    ("progress", "FilledProgressBar"): _build_filled_progress,
    ("progress", "ProgressPushButton"): _build_progress_button,
    ("progress", "IndeterminateProgressPushButton"): _build_indeterminate_button,
    ("progress", "StepProgressBar"): _build_step_progress,
    ("progress", "MultiSegmentProgressRing"): _build_multi_segment_ring,
    ("progress", "RadialGauge"): _build_radial_gauge,
}


# ---------------------------------------------------------------------------
# Target widget discovery / rendering
# ---------------------------------------------------------------------------

def load_official_pages() -> List[dict]:
    raw = DATA_OFFICIAL.read_text(encoding="utf-8")
    m = re.match(r"^\s*window\.DOCS_OFFICIAL\s*=\s*(\[[\s\S]*\])\s*;\s*$", raw)
    if not m:
        raise RuntimeError("Unexpected data-official.js format")
    return json.loads(m.group(1))


def target_widgets(pages: List[dict]) -> List[Tuple[str, dict]]:
    out: List[Tuple[str, dict]] = []
    for page in pages:
        if page.get("id") not in TARGET_PAGES:
            continue
        ws: List[dict] = []
        ws.extend(page.get("widgets") or [])
        for group in page.get("widgetGroups") or []:
            ws.extend(group.get("widgets") or [])
        for w in ws:
            if w.get("origin") in ("enhanced", "custom"):
                out.append((page["id"], w))
    return out


def capture(builder: Callable[[str], object], lang: str, out_path: Path, wait_ms: int = 120) -> Tuple[int, int]:
    root = builder(lang)
    try:
        root.show()
        _flush(wait_ms)
        from PySide6.QtWidgets import QApplication

        for _ in range(2):
            fw = QApplication.focusWidget()
            if fw is not None:
                fw.clearFocus()
                _flush(30)
        pm = root.grab()
        if pm.isNull():
            raise RuntimeError(f"null pixmap for {out_path}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if not pm.save(str(out_path), "PNG"):
            raise RuntimeError(f"failed to save {out_path}")
        return pm.width(), pm.height()
    finally:
        _cleanup(root)


def png_size(path: Path) -> Tuple[int, int]:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG: {path}")
    return struct.unpack(">II", data[16:24])


# ---------------------------------------------------------------------------
# Official English assets
# ---------------------------------------------------------------------------

def _build_official_text_edit_en(lang: str):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("OfficialShotHost")
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    host.setStyleSheet(f"#OfficialShotHost {{ background-color: {BG}; }}")
    lay = QHBoxLayout(host)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(12)
    cards = [
        ("TextEdit", "Rich text editing with Fluent scroll bars."),
        ("PlainTextEdit", "Plain-text multi-line editor for logs and code."),
        ("TextBrowser", "Read-only rich text viewer: <span style='color:#009faa'>Fluent UI</span>"),
    ]
    for title, body in cards:
        card = QFrame(host)
        card.setObjectName("PreviewCard")
        card.setStyleSheet(
            "#PreviewCard { background-color: #ffffff; border: 1px solid #e4e8ec; border-radius: 6px; }"
        )
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        t = _label(card, title, 11, True)
        b = _label(card, "", 9)
        b.setTextFormat(Qt.TextFormat.RichText)
        b.setText(body)
        cl.addWidget(t)
        cl.addWidget(b)
        cl.addStretch(1)
        lay.addWidget(card, 1)
    host.setFixedSize(720, 152)
    return host


def _build_official_flow_layout_en(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("OfficialShotHost")
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    host.setStyleSheet(f"#OfficialShotHost {{ background-color: {BG}; }}")
    outer = QVBoxLayout(host)
    outer.setContentsMargins(20, 16, 20, 14)
    outer.setSpacing(8)

    flow_host = QWidget(host)
    flow = q.FlowLayout(flow_host, needAni=False)
    flow.setContentsMargins(0, 0, 0, 0)
    flow.setHorizontalSpacing(10)
    flow.setVerticalSpacing(8)
    for text in ("FlowLayout", "Adaptive", "ExpandLayout", "Button A", "Button B", "Wrapping", "Fluent UI"):
        btn = q.PushButton(text)
        flow.addWidget(btn)
    outer.addWidget(flow_host)

    outer.addWidget(q.HorizontalSeparator(host))
    caption = _label(host, "HorizontalSeparator and FlowLayout auto-wrapping", 10)
    outer.addWidget(caption)
    host.setFixedSize(520, 178)
    return host


def _build_official_breadcrumb_en(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("OfficialShotHost")
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    host.setStyleSheet(f"#OfficialShotHost {{ background-color: {BG}; }}")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(28, 22, 28, 22)
    lay.setSpacing(12)
    bar = q.BreadcrumbBar(host)
    for seg in ("Workspace", "Docs", "Widgets", "BreadcrumbBar"):
        bar.addItem(seg, seg)
    lay.addWidget(bar)
    status = _label(host, "BreadcrumbBar: hierarchical path breadcrumb that collapses leading nodes when space is tight", 10)
    lay.addWidget(status)
    lay.addStretch(1)
    host.setFixedSize(870, 162)
    return host


def _build_official_flyout_en(lang: str):
    import fluentkit as q
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    host = QWidget()
    host.setObjectName("OfficialShotHost")
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    host.setStyleSheet(f"#OfficialShotHost {{ background-color: {BG}; }}")
    lay = QHBoxLayout(host)
    lay.setContentsMargins(22, 20, 22, 20)
    lay.setSpacing(28)
    lay.setAlignment(Qt.AlignmentFlag.AlignVCenter)

    view = q.FlyoutView(
        "FlyoutView",
        "Lightweight interactive flyout view.",
        parent=host,
    )
    confirm = q.PushButton("Confirm", view)
    confirm.setFixedWidth(80)
    view.addWidget(confirm)
    view.setFixedSize(320, 124)
    lay.addWidget(view, 0, Qt.AlignmentFlag.AlignVCenter)

    tip = q.StateToolTip("Exporting", "68% complete, please wait...", host)
    lay.addWidget(tip, 0, Qt.AlignmentFlag.AlignVCenter)
    lay.addStretch(1)
    host.setFixedSize(680, 180)
    return host


def _build_official_acrylic_nav_en(lang: str):
    import fluentkit as q
    from fluentkit import FluentIcon as FIF, NavigationItemPosition, WindowEffect
    from PySide6.QtWidgets import QWidget

    class _Page(QWidget):
        def __init__(self, text: str, parent=None):
            super().__init__(parent)
            from PySide6.QtCore import Qt
            from PySide6.QtWidgets import QHBoxLayout, QLabel
            self.label = QLabel(text, self)
            self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hl = QHBoxLayout(self)
            hl.addWidget(self.label, 1, Qt.AlignmentFlag.AlignCenter)
            self.setObjectName(text.replace(" ", "-"))

    class _Window(q.FluentWindow):
        def __init__(self):
            super().__init__(showReturnButton=True)
            try:
                self.setWindowEffect(WindowEffect.ACRYLIC)
            except Exception:
                pass
            self.searchInterface = _Page("Search Interface", self)
            self.musicInterface = _Page("Music Interface", self)
            self.videoInterface = _Page("Video Interface", self)
            self.folderInterface = _Page("Folder Interface", self)
            self.settingInterface = _Page("Setting Interface", self)
            self.addSubInterface(self.searchInterface, FIF.SEARCH, "Search")
            self.addSubInterface(self.musicInterface, FIF.MUSIC, "Music")
            self.addSubInterface(self.videoInterface, FIF.VIDEO, "Video")
            self.addSubInterface(self.folderInterface, FIF.FOLDER, "Folder Library", NavigationItemPosition.SCROLL)
            self.navigationInterface.addSeparator()
            self.addSubInterface(self.settingInterface, FIF.SETTING, "Settings", NavigationItemPosition.BOTTOM)
            self.navigationInterface.setAutoResizeEnabled(True)
            try:
                self.navigationInterface.setExpandWidth(220)
                self.navigationInterface.expand(useAni=False)
            except Exception:
                pass
            self.setFixedSize(1200, 760)
            self.setWindowTitle("Navigation Test - Acrylic")

    return _Window()


OFFICIAL_EN_BUILDERS: Dict[str, Callable[[str], object]] = {
    "assets/text-edit-preview.png": _build_official_text_edit_en,
    "assets/flow-layout-preview.png": _build_official_flow_layout_en,
    "assets/acrylic-nav.png": _build_official_acrylic_nav_en,
    "assets/breadcrumb-preview.png": _build_official_breadcrumb_en,
    "assets/flyout-menu-preview.png": _build_official_flyout_en,
}


def _en_asset_path(src: str) -> Path:
    rel = src[len("assets/"):] if src.startswith("assets/") else src
    return ASSETS_DIR / "en" / rel


def generate_official_en() -> List[Path]:
    written: List[Path] = []
    _install_translator("en")
    _set_light_theme()
    for src in OFFICIAL_ASSETS_TO_COPY:
        src_path = SITE_DIR / src
        if not src_path.exists():
            raise FileNotFoundError(src_path)
        dst = _en_asset_path(src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst)
        written.append(dst)
    for src, builder in OFFICIAL_EN_BUILDERS.items():
        dst = _en_asset_path(src)
        capture(builder, "en", dst, wait_ms=160)
        written.append(dst)
    return written


# ---------------------------------------------------------------------------
# Site data / dims update
# ---------------------------------------------------------------------------

def update_data_official() -> int:
    pages = load_official_pages()
    changed = 0
    for page in pages:
        if page.get("id") not in TARGET_PAGES:
            continue
        ws: List[dict] = []
        ws.extend(page.get("widgets") or [])
        for group in page.get("widgetGroups") or []:
            ws.extend(group.get("widgets") or [])
        for w in ws:
            if w.get("origin") not in ("enhanced", "custom"):
                continue
            w["images"] = [
                {
                    "src": f"assets/widgets/{page['id']}/{w['id']}.png",
                    "alt": f"{w['name']} 控件截图",
                    "caption": w["name"],
                }
            ]
            changed += 1
    payload = json.dumps(pages, ensure_ascii=False, indent=2)
    DATA_OFFICIAL.write_text(f"window.DOCS_OFFICIAL = {payload};\n", encoding="utf-8", newline="\n")
    return changed


def update_asset_dims(extra: List[Path] | None = None) -> int:
    raw = ASSET_DIMS.read_text(encoding="utf-8")
    m = re.match(r"^\s*window\.ASSET_DIMS\s*=\s*(\{[\s\S]*\})\s*;?\s*$", raw)
    if not m:
        raise RuntimeError("Unexpected asset-dims.js format")
    dims: Dict[str, List[int]] = json.loads(m.group(1))
    keys: List[str] = []
    if extra:
        for p in extra:
            rel = p.relative_to(SITE_DIR).as_posix()
            keys.append(rel)
    # Always scan generated directories so repeated runs stay complete.
    for directory in (ASSETS_DIR / "widgets", ASSETS_DIR / "en"):
        if directory.exists():
            for png in sorted(directory.rglob("*.png")):
                keys.append(png.relative_to(SITE_DIR).as_posix())
    for rel in keys:
        p = SITE_DIR / rel
        if p.exists():
            dims[rel] = list(png_size(p))
    ordered = {k: dims[k] for k in sorted(dims)}
    ASSET_DIMS.write_text(
        "window.ASSET_DIMS = " + json.dumps(ordered, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
        newline="\n",
    )
    return len(ordered)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate per-widget zh/en screenshots for official docs pages (scope A).")
    parser.add_argument("--lang", choices=("zh", "en", "both"), default="both")
    parser.add_argument("--only", default="", help="Comma-separated page/widget targets, e.g. buttons/Chip,selection/SubtitleCheckBox")
    parser.add_argument("--skip-official-en", action="store_true")
    parser.add_argument("--skip-data", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    args = parser.parse_args(argv)

    _init_qt()

    pages = load_official_pages()
    targets = target_widgets(pages)
    langs = ["zh", "en"] if args.lang == "both" else [args.lang]
    only = [s.strip() for s in args.only.split(",") if s.strip()]
    if only:
        wanted = set(only)
        targets = [(pid, w) for pid, w in targets if f"{pid}/{w['id']}" in wanted]

    missing_builders = [f"{pid}/{w['id']}" for pid, w in targets if (pid, w["id"]) not in BUILDERS]
    if missing_builders:
        raise RuntimeError(f"Missing builders: {missing_builders}")

    generated: List[Path] = []
    errors: List[Tuple[str, str]] = []
    if not args.skip_images:
        for lang in langs:
            _install_translator(lang)
            _set_light_theme()
            out_root = ASSETS_DIR / ("widgets" if lang == "zh" else "en/widgets")
            for pid, w in targets:
                widget_id = w["id"]
                out_path = out_root / pid / f"{widget_id}.png"
                try:
                    capture(BUILDERS[(pid, widget_id)], lang, out_path)
                    generated.append(out_path)
                except Exception as exc:  # noqa: BLE001
                    errors.append((f"{lang}:{pid}/{widget_id}", f"{exc}\n{traceback.format_exc()}"))
                    print(f"[FAIL] {lang} {pid}/{widget_id}: {exc}", file=sys.stderr)

        if "en" in langs and not args.skip_official_en and not only:
            try:
                official = generate_official_en()
                generated.extend(official)
                print(f"Generated {len(official)} official English assets")
            except Exception as exc:  # noqa: BLE001
                errors.append(("official-en", f"{exc}\n{traceback.format_exc()}"))
                print(f"[FAIL] official-en: {exc}", file=sys.stderr)

    print(f"Generated {len(generated)} target widget PNGs for langs={langs}")
    if errors:
        for key, tb in errors:
            print(f"--- ERROR {key} ---\n{tb}", file=sys.stderr)
        return 1

    if not args.skip_data and not only:
        changed = update_data_official()
        print(f"Updated data-official.js target widgets: {changed}")
        total = update_asset_dims(generated)
        print(f"Updated asset-dims.js entries: {total}")
    elif not args.skip_data and only:
        total = update_asset_dims(generated)
        print(f"Updated asset-dims.js entries: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
