# coding:utf-8
"""Focused target builders for the 5 extra/supplement official parent demos.

Covers:
- official-settings (7 in-memory setting card targets, never write to disk)
- official-windows (4 window targets, button-launched with cleanup)
- official-labels-avatars (8 typography, image, avatar, and icon targets)
- official-media (3 multimedia targets with graceful QtMultimedia fallback)
- official-supplement (all 16 cross-category official controls individually)
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QStringListModel, Qt, QTimer, QUrl
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ._official_target_base import (
    _attach_cleanup,
    _attach_window_cleanup,
    _build_dependency_fallback,
    _make_card_host,
    _make_sample_pixmap,
)


# ------------------------------------------------------------------
# 1. official-settings (in-memory ConfigItems, never touch disk)
# ------------------------------------------------------------------
def _build_switch_setting_card(item, parent):
    from fluentkit import BoolValidator, CaptionLabel, ConfigItem, FluentIcon, SwitchSettingCard

    outer, lay = _make_card_host("SwitchSettingCard", "内存 ConfigItem 演示（不写盘）。", parent)
    cfg_item = ConfigItem("Demo", "AutoSave", True, BoolValidator())
    card = SwitchSettingCard(FluentIcon.SAVE, "自动保存", "启用后台定时保存", cfg_item, outer)
    status = CaptionLabel("当前值：True", outer)
    card.checkedChanged.connect(lambda on: status.setText(f"当前值：{on}"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_combo_box_setting_card(item, parent):
    from fluentkit import (
        CaptionLabel,
        ComboBoxSettingCard,
        FluentIcon,
        OptionsConfigItem,
        OptionsValidator,
    )

    outer, lay = _make_card_host("ComboBoxSettingCard", "内存 OptionsConfigItem 演示（不写盘）。", parent)
    cfg_item = OptionsConfigItem("Demo", "Density", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
    card = ComboBoxSettingCard(cfg_item, FluentIcon.LAYOUT, "显示密度", "选择界面密度", ["紧凑", "标准", "宽松"], outer)
    status = CaptionLabel(f"当前值：{cfg_item.value}", outer)
    cfg_item.valueChanged.connect(lambda v: status.setText(f"当前值：{v}"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_range_setting_card(item, parent):
    from fluentkit import CaptionLabel, FluentIcon, RangeConfigItem, RangeSettingCard, RangeValidator

    outer, lay = _make_card_host("RangeSettingCard", "内存 RangeConfigItem 演示（不写盘）。", parent)
    cfg_item = RangeConfigItem("Demo", "Blur", 15, RangeValidator(0, 40))
    card = RangeSettingCard(cfg_item, FluentIcon.BRIGHTNESS, "模糊半径", "拖动滑块调整数值", outer)
    status = CaptionLabel(f"当前值：{cfg_item.value}", outer)
    card.valueChanged.connect(lambda v: status.setText(f"当前值：{v}"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_color_setting_card(item, parent):
    from fluentkit import CaptionLabel, ColorConfigItem, ColorSettingCard, FluentIcon

    outer, lay = _make_card_host("ColorSettingCard", "内存 ColorConfigItem 演示（不写盘）。", parent)
    cfg_item = ColorConfigItem("Demo", "Accent", "#009faa")
    card = ColorSettingCard(cfg_item, FluentIcon.PALETTE, "强调色", "选择预设或自定义颜色", outer)
    status = CaptionLabel(f"当前颜色：{cfg_item.value.name()}", outer)
    card.colorChanged.connect(lambda c: status.setText(f"当前颜色：{c.name()}"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_push_setting_card(item, parent):
    from fluentkit import CaptionLabel, FluentIcon, PushSettingCard

    outer, lay = _make_card_host("PushSettingCard", "右侧附带操作按钮的设置项卡片。", parent)
    card = PushSettingCard("检查更新", FluentIcon.UPDATE, "软件版本", "当前为本地演示模式", outer)
    status = CaptionLabel("点击右侧按钮触发 clicked()", outer)
    count = {"n": 0}
    card.clicked.connect(lambda: (count.__setitem__("n", count["n"] + 1), status.setText(f"已触发检查更新 ({count['n']})")))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_options_setting_card(item, parent):
    from fluentkit import (
        CaptionLabel,
        FluentIcon,
        OptionsConfigItem,
        OptionsSettingCard,
        OptionsValidator,
    )

    outer, lay = _make_card_host("OptionsSettingCard", "可展开单选按钮组设置卡片（内存配置）。", parent)
    cfg_item = OptionsConfigItem("Demo", "Mode", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
    card = OptionsSettingCard(cfg_item, FluentIcon.SETTING, "界面密度", "展开选择枚举配置项", ["紧凑", "标准", "宽松"], outer)
    status = CaptionLabel(f"当前选项：{cfg_item.value}", outer)
    card.optionChanged.connect(lambda ci: status.setText(f"当前选项：{ci.value}"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_setting_card_group(item, parent):
    from fluentkit import (
        BoolValidator,
        ConfigItem,
        FluentIcon,
        PushSettingCard,
        SettingCardGroup,
        SwitchSettingCard,
    )

    outer, lay = _make_card_host("SettingCardGroup", "统一分组标题与间距的设置卡片容器。", parent)
    cfg_item = ConfigItem("Demo", "AutoSave", True, BoolValidator())
    group = SettingCardGroup("常规设置", outer)
    group.addSettingCard(SwitchSettingCard(FluentIcon.SAVE, "自动保存", "启用后台自动保存", cfg_item, group))
    group.addSettingCard(PushSettingCard("立即检查", FluentIcon.UPDATE, "软件更新", "演示分组内多张卡片", group))
    lay.addWidget(group)
    return outer


# ------------------------------------------------------------------
# 2. official-windows (button-launched, never auto-open)
# ------------------------------------------------------------------
def _build_window_launcher(cls_name: str, label: str, desc: str, parent: Optional[QWidget]) -> QWidget:
    from fluentkit import CaptionLabel, FluentIcon, PrimaryPushButton, SubtitleLabel
    from ._adaptive_nav_window_demo import ADAPTIVE_NAV_WINDOW_NAMES, create_adaptive_nav_window_demo

    outer, lay = _make_card_host(label, desc, parent)
    spawned: List[QWidget] = []
    if cls_name in ADAPTIVE_NAV_WINDOW_NAMES:
        hint = "点击按钮启动独立窗口预览（示例默认启用三项自适应导航参数；预览释放或关闭 Gallery 时自动清理）"
    else:
        hint = "点击按钮启动独立窗口预览（预览释放或关闭 Gallery 时自动清理）"
    status = CaptionLabel(hint, outer)
    status.setWordWrap(True)
    btn = PrimaryPushButton(f"启动 {label}", outer, FluentIcon.APPLICATION)

    def _open():
        import fluentkit as qfw

        cls = getattr(qfw, cls_name)
        if cls_name in ADAPTIVE_NAV_WINDOW_NAMES:
            w = create_adaptive_nav_window_demo(cls, f"{label} · 自适应导航示例")
            w.setAttribute(Qt.WA_DeleteOnClose)
        else:
            w = cls()
            w.setWindowTitle(label)
            w.resize(820, 520)
            from fluentkit import SimpleCardWidget

            page = SimpleCardWidget()
            page.setObjectName(f"page_{cls_name}")
            QVBoxLayout(page).addWidget(SubtitleLabel(f"{label} 内容页", page))
            w.addSubInterface(page, FluentIcon.HOME, "首页")
        spawned.append(w)
        w.destroyed.connect(lambda _obj=None, win=w: spawned.remove(win) if win in spawned else None)
        w.show()
        status.setText(f"已启动：{label}")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _attach_window_cleanup(outer, spawned)


def _build_splash_screen(item, parent):
    from fluentkit import CaptionLabel, FluentIcon, FluentWindow, PushButton, SplashScreen, SubtitleLabel

    outer, lay = _make_card_host("SplashScreen", "在窗口初始化期间展示居中图标，完成后调用 finish() 关闭。", parent)
    spawned: List[QWidget] = []
    status = CaptionLabel("点击按钮预览 SplashScreen（1.2s 后自动结束）", outer)
    btn = PushButton("预览 SplashScreen", outer, FluentIcon.PLAY)

    def _open():
        w = FluentWindow()
        w.setWindowTitle("SplashScreen 演示窗口")
        w.resize(760, 480)
        from fluentkit import SimpleCardWidget

        pg = SimpleCardWidget()
        pg.setObjectName("splashHome")
        QVBoxLayout(pg).addWidget(SubtitleLabel("启动完成，已进入主窗口", pg))
        w.addSubInterface(pg, FluentIcon.HOME, "首页")
        splash = SplashScreen(FluentIcon.APPLICATION, w)
        spawned.append(w)
        w.show()
        QTimer.singleShot(1200, lambda: splash.finish() if w in spawned else None)
        status.setText("已展示 SplashScreen（1.2 秒后自动结束）。")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _attach_window_cleanup(outer, spawned)


# ------------------------------------------------------------------
# 3. official-labels-avatars
# ------------------------------------------------------------------
def _build_text_label(cls_name: str, text: str, desc: str, parent: Optional[QWidget]) -> QWidget:
    import fluentkit as qfw

    outer, lay = _make_card_host(cls_name, desc, parent)
    cls = getattr(qfw, cls_name)
    lbl = cls(text, outer)
    if hasattr(lbl, "setWordWrap"):
        lbl.setWordWrap(True)
    lay.addWidget(lbl)
    return outer


def _build_hyperlink_label(item, parent):
    from fluentkit import HyperlinkLabel

    outer, lay = _make_card_host("HyperlinkLabel", "带悬停反馈与链接跳转功能的 Fluent 文本标签。", parent)
    link = HyperlinkLabel(QUrl("https://github.com/liberalchang/PySide6-Fluent-Kit"), "PySide6-Fluent-Kit 仓库", outer)
    lay.addWidget(link, 0, Qt.AlignLeft)
    return outer


def _build_avatar_widget(item, parent):
    from fluentkit import AvatarWidget, CaptionLabel

    outer, lay = _make_card_host("AvatarWidget", "自动裁剪为圆形的头像展示控件。", parent)
    row = QHBoxLayout()
    row.setSpacing(16)
    pm = _make_sample_pixmap(96, 96, "#009faa")
    for r in (20, 32, 44):
        av = AvatarWidget(outer)
        av.setImage(pm)
        av.setRadius(r)
        row.addWidget(av)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(CaptionLabel("半径示例：20 / 32 / 44 px", outer))
    return outer


def _build_image_label(item, parent):
    from fluentkit import ImageLabel

    outer, lay = _make_card_host("ImageLabel", "支持四角独立圆角与等比缩放的图片标签。", parent)
    lbl = ImageLabel(outer)
    lbl.setImage(_make_sample_pixmap(220, 130, "#0078d4"))
    lbl.setFixedSize(220, 130)
    lbl.setBorderRadius(12, 12, 12, 12)
    lay.addWidget(lbl, 0, Qt.AlignLeft)
    return outer


def _build_icon_widget(item, parent):
    from fluentkit import FluentIcon, IconWidget

    outer, lay = _make_card_host("IconWidget", "轻量矢量图标渲染控件，自动适配深浅主题。", parent)
    row = QHBoxLayout()
    row.setSpacing(18)
    for icon in (FluentIcon.PALETTE, FluentIcon.HOME, FluentIcon.SETTING, FluentIcon.ACCEPT, FluentIcon.SEARCH):
        ic = IconWidget(icon, outer)
        ic.setFixedSize(36, 36)
        row.addWidget(ic)
    row.addStretch(1)
    lay.addLayout(row)
    return outer


# ------------------------------------------------------------------
# 4. official-media (lazy QtMultimedia + graceful fallback)
# ------------------------------------------------------------------
def _build_media_target(cls_name: str, title: str, desc: str, parent: Optional[QWidget]) -> QWidget:
    try:
        from PySide6 import QtMultimedia  # noqa: F401
        from fluentkit import multimedia as qfw_mm

        cls = getattr(qfw_mm, cls_name)
    except Exception as exc:
        return _build_dependency_fallback(
            "多媒体依赖不可用",
            f"无法导入 {title}：{exc}",
            "QtMultimedia 来自 PySide6-Addons。",
            parent,
        )

    outer, lay = _make_card_host(title, desc, parent)
    widget = cls(outer)
    if cls_name == "VideoWidget":
        widget.setMinimumHeight(220)
    lay.addWidget(widget)

    def _stop():
        player = getattr(widget, "player", None)
        if player is not None and hasattr(player, "stop"):
            try:
                player.stop()
            except Exception:
                pass
        try:
            widget.close()
        except RuntimeError:
            pass

    return _attach_cleanup(outer, [_stop])


# ------------------------------------------------------------------
# 5. official-supplement (all 16 cross-category items individually)
# ------------------------------------------------------------------
def _build_model_combo_box(item, parent):
    from fluentkit import CaptionLabel, ModelComboBox

    outer, lay = _make_card_host("ModelComboBox", "绑定 QAbstractItemModel 的数据驱动下拉选择框。", parent)
    combo = ModelComboBox(outer)
    combo.setModel(QStringListModel(["ModelComboBox A", "ModelComboBox B", "ModelComboBox C"]))
    combo.setCurrentIndex(0)
    combo.setMinimumWidth(240)
    status = CaptionLabel("当前选择：ModelComboBox A", outer)
    combo.currentTextChanged.connect(lambda t: status.setText(f"当前选择：{t}"))
    lay.addWidget(combo, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_plain_text_edit(item, parent):
    from fluentkit import PlainTextEdit

    outer, lay = _make_card_host("PlainTextEdit", "Fluent 纯文本多行编辑控件。", parent)
    edit = PlainTextEdit(outer)
    edit.setPlainText("PlainTextEdit 示例文本（支持纯文本多行编辑）。\n适合日志、配置与代码片段录入。")
    edit.setMinimumHeight(140)
    lay.addWidget(edit)
    return outer


def _build_acrylic_line_edit(item, parent):
    from fluentkit import CaptionLabel
    from fluentkit.components.material import AcrylicLineEdit

    outer, lay = _make_card_host("AcrylicLineEdit", "带亚克力模糊上下文菜单的单行输入框。", parent)
    edit = AcrylicLineEdit(outer)
    edit.setPlaceholderText("AcrylicLineEdit 输入示例")
    edit.setClearButtonEnabled(True)
    edit.setMinimumWidth(280)
    status = CaptionLabel("右键输入框可体验亚克力菜单材质。", outer)
    edit.textChanged.connect(lambda t: status.setText(f"当前文本：{t or '（空）'}"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_acrylic_combo_box(item, parent):
    from fluentkit import CaptionLabel
    from fluentkit.components.material import AcrylicComboBox

    outer, lay = _make_card_host("AcrylicComboBox", "弹出列表采用亚克力模糊材质的下拉框。", parent)
    combo = AcrylicComboBox(outer)
    combo.addItems(["AcrylicComboBox 项 1", "AcrylicComboBox 项 2", "AcrylicComboBox 项 3"])
    combo.setCurrentIndex(0)
    combo.setMinimumWidth(260)
    status = CaptionLabel("当前选择：AcrylicComboBox 项 1", outer)
    combo.currentTextChanged.connect(lambda t: status.setText(f"当前选择：{t}"))
    lay.addWidget(combo, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_elevated_card_widget(item, parent):
    from fluentkit import BodyLabel, CaptionLabel, ElevatedCardWidget, StrongBodyLabel

    outer, lay = _make_card_host("ElevatedCardWidget", "悬停呈现浮起阴影位移效果的官方卡片容器。", parent)
    card = ElevatedCardWidget(outer)
    cl = QVBoxLayout(card)
    cl.setContentsMargins(18, 16, 18, 16)
    cl.addWidget(StrongBodyLabel("浮雕卡片 ElevatedCardWidget", card))
    cl.addWidget(BodyLabel("将鼠标悬停在卡片上可查看轻微上浮阴影。", card))
    status = CaptionLabel("支持 clicked() 交互信号", outer)
    card.clicked.connect(lambda: status.setText("已点击 ElevatedCardWidget"))
    lay.addWidget(card)
    lay.addWidget(status)
    return outer


def _build_header_card_widget(item, parent):
    from fluentkit import BodyLabel, HeaderCardWidget

    outer, lay = _make_card_host("HeaderCardWidget", "内置标题栏与分隔线的官方卡片容器。", parent)
    card = HeaderCardWidget(outer)
    card.setTitle("HeaderCardWidget")
    card.viewLayout.addWidget(BodyLabel("带标题栏与分隔线的官方卡片容器，可直接向 viewLayout 添加业务控件。", card))
    lay.addWidget(card)
    return outer


def _build_adaptive_flow_layout(item, parent):
    from fluentkit import AdaptiveFlowLayout, CardWidget, PushButton

    outer, lay = _make_card_host("AdaptiveFlowLayout", "随可用宽度自动换行的自适应流式布局。", parent)
    host = CardWidget(outer)
    flow = AdaptiveFlowLayout(host)
    flow.setContentsMargins(12, 12, 12, 12)
    flow.setHorizontalSpacing(10)
    flow.setVerticalSpacing(10)
    for i in range(8):
        flow.addWidget(PushButton(f"流式项 {i + 1}", host))
    add_btn = PushButton("新增子项", outer)
    counter = {"n": 8}
    add_btn.clicked.connect(lambda: (counter.__setitem__("n", counter["n"] + 1), flow.addWidget(PushButton(f"流式项 {counter['n']}", host))))
    lay.addWidget(host)
    lay.addWidget(add_btn, 0, Qt.AlignLeft)
    return outer


def _build_transition_stacked_widget(item, parent):
    from fluentkit import CardWidget, EntranceTransitionStackedWidget, PushButton, SubtitleLabel

    outer, lay = _make_card_host(
        "TransitionStackedWidget",
        "演示具体子类 EntranceTransitionStackedWidget 的平滑过渡动画切换。",
        parent,
    )
    stack = EntranceTransitionStackedWidget(outer)
    stack.setMinimumHeight(140)
    for label in ("过渡页 A", "过渡页 B", "过渡页 C"):
        pg = CardWidget(stack)
        pl = QVBoxLayout(pg)
        pl.addWidget(SubtitleLabel(label, pg), 0, Qt.AlignCenter)
        stack.addWidget(pg)
    btn = PushButton("切换下一页 (A / B / C)", outer)
    btn.clicked.connect(lambda: stack.setCurrentIndex((stack.currentIndex() + 1) % stack.count()))
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(stack)
    outer.transitionStack = stack  # type: ignore[attr-defined]
    outer.switchButton = btn  # type: ignore[attr-defined]
    return outer


def _build_navigation_interface(item, parent):
    from fluentkit import CaptionLabel, CardWidget, FluentIcon, NavigationInterface, NavigationItemPosition

    outer, lay = _make_card_host("NavigationInterface", "可展开/折叠的官方侧栏导航界面容器。", parent)
    box = CardWidget(outer)
    box.setMinimumHeight(240)
    bl = QHBoxLayout(box)
    bl.setContentsMargins(8, 8, 8, 8)
    ni = NavigationInterface(box, showMenuButton=True, collapsible=True)
    ni.setExpandWidth(200)
    status = CaptionLabel("当前导航项：首页", box)
    ni.addItem("ni_home", FluentIcon.HOME, "首页", onClick=lambda: status.setText("当前导航项：首页"), position=NavigationItemPosition.TOP)
    ni.addItem("ni_data", FluentIcon.VIEW, "数据", onClick=lambda: status.setText("当前导航项：数据"), position=NavigationItemPosition.TOP)
    ni.addItem("ni_set", FluentIcon.SETTING, "设置", onClick=lambda: status.setText("当前导航项：设置"), position=NavigationItemPosition.BOTTOM)
    ni.setCurrentItem("ni_home")
    bl.addWidget(ni)
    bl.addWidget(status, 1, Qt.AlignCenter)
    lay.addWidget(box)

    alive = {"ok": True}

    def _expand():
        if alive["ok"]:
            try:
                ni.panel.expand(False)
            except RuntimeError:
                pass

    QTimer.singleShot(0, _expand)
    return _attach_cleanup(outer, [lambda: alive.__setitem__("ok", False)])


def _build_navigation_panel(item, parent):
    from fluentkit import CaptionLabel, CardWidget, FluentIcon, NavigationPanel

    outer, lay = _make_card_host("NavigationPanel", "轻量独立的官方侧栏导航面板。", parent)
    box = CardWidget(outer)
    box.setMinimumHeight(240)
    bl = QHBoxLayout(box)
    bl.setContentsMargins(8, 8, 8, 8)
    panel = NavigationPanel(box)
    panel.setExpandWidth(200)
    panel.setMenuButtonVisible(True)
    status = CaptionLabel("当前面板项：面板项 A", box)
    panel.addItem("np_home", FluentIcon.HOME, "面板项 A", onClick=lambda: status.setText("当前面板项：面板项 A"))
    panel.addItem("np_data", FluentIcon.VIEW, "面板项 B", onClick=lambda: status.setText("当前面板项：面板项 B"))
    panel.setCurrentItem("np_home")
    bl.addWidget(panel)
    bl.addWidget(status, 1, Qt.AlignCenter)
    lay.addWidget(box)

    alive = {"ok": True}

    def _expand():
        if alive["ok"]:
            try:
                panel.expand(False)
            except RuntimeError:
                pass

    QTimer.singleShot(0, _expand)
    return _attach_cleanup(outer, [lambda: alive.__setitem__("ok", False)])


def _build_dot_info_badge(item, parent):
    from fluentkit import BodyLabel, DotInfoBadge, InfoLevel

    outer, lay = _make_card_host("DotInfoBadge", "无文本语义圆点徽标，标记新消息或状态。", parent)
    row = QHBoxLayout()
    row.setSpacing(18)
    for lvl, name in (
        (InfoLevel.INFOAMTION, "Info"),
        (InfoLevel.SUCCESS, "Success"),
        (InfoLevel.ATTENTION, "Attention"),
        (InfoLevel.WARNING, "Warning"),
        (InfoLevel.ERROR, "Error"),
    ):
        row.addWidget(DotInfoBadge(outer, level=lvl))
        row.addWidget(BodyLabel(name, outer))
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _build_icon_info_badge(item, parent):
    from fluentkit import FluentIcon, IconInfoBadge

    outer, lay = _make_card_host("IconInfoBadge", "内置矢量图标的语义圆形徽标。", parent)
    row = QHBoxLayout()
    row.setSpacing(20)
    row.addWidget(IconInfoBadge.info(FluentIcon.INFO, outer))
    row.addWidget(IconInfoBadge.success(FluentIcon.ACCEPT, outer))
    row.addWidget(IconInfoBadge.attension(FluentIcon.ACCEPT, outer))
    row.addWidget(IconInfoBadge.warning(FluentIcon.INFO, outer))
    row.addWidget(IconInfoBadge.error(FluentIcon.CANCEL, outer))
    row.addStretch(1)
    lay.addLayout(row)
    return outer


def _build_folder_list_dialog(item, parent):
    from fluentkit import CaptionLabel, FolderListDialog, PushButton

    outer, lay = _make_card_host("FolderListDialog", "管理多个文件夹路径增删的对话框（点击按钮弹出）。", parent)
    status = CaptionLabel("当前尚未打开对话框", outer)
    btn = PushButton("打开 FolderListDialog", outer)

    def _open():
        dlg = FolderListDialog([], "文件夹列表", "示例 FolderListDialog", outer.window())
        dlg.exec()
        status.setText(f"FolderListDialog 已关闭，当前共 {len(dlg.folderPaths)} 项")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_system_tray_menu(item, parent):
    from fluentkit import Action, CaptionLabel, FluentIcon, PushButton, SystemTrayMenu

    outer, lay = _make_card_host("SystemTrayMenu", "适配系统托盘图标场景的圆角菜单（点击按钮弹出）。", parent)
    status = CaptionLabel("点击按钮弹出 SystemTrayMenu", outer)
    btn = PushButton("弹出 SystemTrayMenu", outer)

    def _open():
        menu = SystemTrayMenu("Tray", btn)
        menu.addAction(Action(FluentIcon.HOME, "显示主窗口", triggered=lambda: status.setText("SystemTrayMenu：显示主窗口")))
        menu.addSeparator()
        menu.addAction(Action(FluentIcon.CLOSE, "退出", triggered=lambda: status.setText("SystemTrayMenu：退出")))
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_acrylic_menu(item, parent):
    from fluentkit import Action, CaptionLabel, FluentIcon, PushButton
    from fluentkit.components.material import AcrylicMenu

    outer, lay = _make_card_host("AcrylicMenu", "采用亚克力模糊背景材质的圆角菜单（点击按钮弹出）。", parent)
    status = CaptionLabel("点击按钮弹出 AcrylicMenu", outer)
    btn = PushButton("弹出 AcrylicMenu", outer)

    def _open():
        menu = AcrylicMenu(parent=btn)
        menu.addAction(Action(FluentIcon.EDIT, "亚克力菜单项 1", triggered=lambda: status.setText("已点击：亚克力菜单项 1")))
        menu.addAction(Action(FluentIcon.SAVE, "亚克力菜单项 2", triggered=lambda: status.setText("已点击：亚克力菜单项 2")))
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return outer


def _build_text_browser(item, parent):
    from fluentkit import TextBrowser

    outer, lay = _make_card_host("TextBrowser", "Fluent 只读富文本浏览器，支持 HTML 排版与链接点击。", parent)
    tb = TextBrowser(outer)
    tb.setHtml(
        "<h3>TextBrowser 示例</h3>"
        "<p>支持 <b>粗体</b>、<i>斜体</i>、列表与 HTML 富文本渲染：</p>"
        "<ul><li>只读展示文档说明</li><li>兼容深浅主题</li></ul>"
    )
    tb.setMinimumHeight(140)
    lay.addWidget(tb)
    return outer


EXTRA_BUILDERS: Dict[str, Callable[[Dict[str, object], Optional[QWidget]], QWidget]] = {
    # official-settings
    "official-settings/switch-setting-card": _build_switch_setting_card,
    "official-settings/combo-box-setting-card": _build_combo_box_setting_card,
    "official-settings/range-setting-card": _build_range_setting_card,
    "official-settings/color-setting-card": _build_color_setting_card,
    "official-settings/push-setting-card": _build_push_setting_card,
    "official-settings/options-setting-card": _build_options_setting_card,
    "official-settings/setting-card-group": _build_setting_card_group,
    # official-windows
    "official-windows/fluent-window": lambda _it, p: _build_window_launcher(
        "FluentWindow",
        "FluentWindow",
        "标准侧栏导航 Fluent 主窗口；本示例启用 autoExpandWidth、autoResizeNavigation 与 autoDetectContentMinimumWidth（库构造默认均为 False）。",
        p,
    ),
    "official-windows/ms-fluent-window": lambda _it, p: _build_window_launcher("MSFluentWindow", "MSFluentWindow", "Microsoft Store 风格紧凑图标侧栏窗口。", p),
    "official-windows/split-fluent-window": lambda _it, p: _build_window_launcher(
        "SplitFluentWindow",
        "SplitFluentWindow",
        "标题栏横跨右侧内容区的分栏式 Fluent 主窗口；本示例启用 autoExpandWidth、autoResizeNavigation 与 autoDetectContentMinimumWidth（库构造默认均为 False）。",
        p,
    ),
    "official-windows/splash-screen": _build_splash_screen,
    # official-labels-avatars
    "official-labels-avatars/display-label": lambda _it, p: _build_text_label("DisplayLabel", "DisplayLabel", "Fluent 最大号展示标题标签。", p),
    "official-labels-avatars/title-label": lambda _it, p: _build_text_label("TitleLabel", "TitleLabel 页面标题", "Fluent 一级页面标题标签。", p),
    "official-labels-avatars/subtitle-label": lambda _it, p: _build_text_label("SubtitleLabel", "SubtitleLabel 区块副标题", "Fluent 二级副标题标签。", p),
    "official-labels-avatars/body-label": lambda _it, p: _build_text_label("BodyLabel", "BodyLabel 正文说明文字，自动适配深浅主题。", "Fluent 常规正文文本标签。", p),
    "official-labels-avatars/hyperlink-label": _build_hyperlink_label,
    "official-labels-avatars/avatar-widget": _build_avatar_widget,
    "official-labels-avatars/image-label": _build_image_label,
    "official-labels-avatars/icon-widget": _build_icon_widget,
    # official-media
    "official-media/simple-media-play-bar": lambda _it, p: _build_media_target("SimpleMediaPlayBar", "SimpleMediaPlayBar", "紧凑型音频播放控制条（缺 QtMultimedia 时降级）。", p),
    "official-media/standard-media-play-bar": lambda _it, p: _build_media_target("StandardMediaPlayBar", "StandardMediaPlayBar", "标准媒体播放控制条（缺 QtMultimedia 时降级）。", p),
    "official-media/video-widget": lambda _it, p: _build_media_target("VideoWidget", "VideoWidget", "集成播放控制条的视频视口（缺 QtMultimedia 时降级）。", p),
    # official-supplement (16 items)
    "official-supplement/model-combo-box": _build_model_combo_box,
    "official-supplement/plain-text-edit": _build_plain_text_edit,
    "official-supplement/acrylic-line-edit": _build_acrylic_line_edit,
    "official-supplement/acrylic-combo-box": _build_acrylic_combo_box,
    "official-supplement/elevated-card-widget": _build_elevated_card_widget,
    "official-supplement/header-card-widget": _build_header_card_widget,
    "official-supplement/adaptive-flow-layout": _build_adaptive_flow_layout,
    "official-supplement/transition-stacked-widget": _build_transition_stacked_widget,
    "official-supplement/navigation-interface": _build_navigation_interface,
    "official-supplement/navigation-panel": _build_navigation_panel,
    "official-supplement/dot-info-badge": _build_dot_info_badge,
    "official-supplement/icon-info-badge": _build_icon_info_badge,
    "official-supplement/folder-list-dialog": _build_folder_list_dialog,
    "official-supplement/system-tray-menu": _build_system_tray_menu,
    "official-supplement/acrylic-menu": _build_acrylic_menu,
    "official-supplement/text-browser": _build_text_browser,
}
