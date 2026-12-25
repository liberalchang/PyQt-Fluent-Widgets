# coding:utf-8
"""M2 设计体系三控件组合示例：TopNavigationBar + DrawerWindow + CommandBar。"""
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    CommandBar,
    CommandBarView,
    DensityMode,
    DrawerWindow,
    FluentIcon,
    MovableCommandBar,
    NavigationItemPosition,
    PrimaryPushButton,
    PushButton,
    ResponsiveCommandBar,
    SemanticColor,
    Theme,
    TopNavigationFluentWindow,
    VerticalCommandBar,
    clearWidgetDesignOverrides,
    isDarkTheme,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
    setWidgetDensity,
    setWidgetReducedMotion,
    setWidgetSemanticColor,
    toggleTheme,
)


def _make_action(text: str, icon: FluentIcon, parent: QWidget, log_fn, checkable=False, enabled=True, visible=True):
    act = QAction(icon.icon(), text, parent)
    act.setCheckable(checkable)
    act.setEnabled(enabled)
    act.setVisible(visible)
    act.triggered.connect(lambda checked=False, t=text: log_fn(f"触发命令：{t}"))
    return act


class DesignSystemDemoWindow(TopNavigationFluentWindow):
    """演示 M2 语义色、三档密度、局部覆盖、减少动效与键盘可达性。"""

    def __init__(self):
        super().__init__(showReturnButton=True)
        self.setWindowTitle("M2 设计体系组合示例（导航 · 抽屉 · 命令栏）")
        self.resize(1100, 720)
        self._last_log = "就绪"

        # 顶部导航页
        self.overview_page = self._build_overview_page()
        self.command_page = self._build_command_page()
        self.override_page = self._build_override_page()

        self.addSubInterface(self.overview_page, FluentIcon.HOME, "总览与抽屉体验", position=NavigationItemPosition.SCROLL)
        self.addSubInterface(self.command_page, FluentIcon.COMMAND_PROMPT, "命令栏横纵与溢出", position=NavigationItemPosition.SCROLL)
        self.addSubInterface(self.override_page, FluentIcon.PALETTE, "局部覆盖与动效策略", position=NavigationItemPosition.SCROLL)

        # 右侧辅助控制
        self.status_label = QLabel("状态：就绪", self)

    def _log(self, msg: str):
        self._last_log = msg
        if hasattr(self, "status_label"):
            self.status_label.setText(f"状态：{msg}")

    def _build_control_strip(self) -> QWidget:
        strip = QWidget()
        row = QHBoxLayout(strip)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        density_box = QComboBox()
        density_box.addItem("Compact 紧凑", DensityMode.COMPACT)
        density_box.addItem("Standard 标准", DensityMode.STANDARD)
        density_box.addItem("Comfortable 宽松", DensityMode.COMFORTABLE)
        density_box.setCurrentIndex(1)
        density_box.currentIndexChanged.connect(
            lambda idx: setDensity(density_box.itemData(idx))
        )

        theme_btn = PushButton("切换浅/深色")
        theme_btn.clicked.connect(lambda: toggleTheme())

        accent_box = QComboBox()
        for label, color in (("默认青色", "#009faa"), ("Windows 蓝", "#0067c0"), ("活力橙", "#d83b01"), ("森林绿", "#107c10")):
            accent_box.addItem(label, color)
        accent_box.currentIndexChanged.connect(
            lambda idx: setThemeColor(accent_box.itemData(idx))
        )

        nav_style_box = QComboBox()
        nav_style_box.addItem("导航：卡片选中", "card")
        nav_style_box.addItem("导航：轻量指示条", "light")
        nav_style_box.currentIndexChanged.connect(
            lambda idx: self.navigationBar.setItemStyle(nav_style_box.itemData(idx))
        )

        reduced_cb = QCheckBox("减少动效")
        reduced_cb.toggled.connect(setReducedMotion)

        row.addWidget(QLabel("全局密度："))
        row.addWidget(density_box)
        row.addWidget(QLabel("强调色："))
        row.addWidget(accent_box)
        row.addWidget(nav_style_box)
        row.addWidget(theme_btn)
        row.addWidget(reduced_cb)
        row.addStretch(1)
        return strip

    def _build_overview_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("overviewPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(12)

        outer.addWidget(self._build_control_strip())

        self.drawer_window = DrawerWindow(page)
        central = QWidget()
        clayout = QVBoxLayout(central)
        clayout.setContentsMargins(12, 12, 12, 12)
        clayout.setSpacing(10)

        # 顶部工具栏
        self.main_cmd_bar = CommandBar(central)
        self.main_cmd_bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.main_cmd_bar.addAction(_make_action("新建数据工程", FluentIcon.ADD, self, self._log))
        self.main_cmd_bar.addAction(_make_action("保存当前配置", FluentIcon.SAVE, self, self._log))
        self.main_cmd_bar.addSeparator()
        self.main_cmd_bar.addAction(_make_action("禁用操作示例", FluentIcon.DELETE, self, self._log, enabled=False))
        self.hidden_act = _make_action("隐藏命令示例", FluentIcon.HIDE, self, self._log, visible=False)
        self.main_cmd_bar.addAction(self.hidden_act)
        self.main_cmd_bar.addHiddenAction(_make_action("导出诊断报告（长文本溢出项）", FluentIcon.SHARE, self, self._log))
        clayout.addWidget(self.main_cmd_bar)

        btn_row = QHBoxLayout()
        for direction, text in (("left", "打开左侧抽屉"), ("right", "打开右侧抽屉"), ("top", "打开顶部抽屉"), ("bottom", "打开底部抽屉")):
            btn = PrimaryPushButton(text) if direction == "right" else PushButton(text)
            btn.clicked.connect(lambda _checked=False, d=direction, t=text: self.drawer_window.show_drawer(d, 320, title=t))
            btn_row.addWidget(btn)
        btn_row.addStretch(1)
        clayout.addLayout(btn_row)

        tip = QLabel("提示：打开抽屉后可按 Tab 在抽屉内循环，按 Escape 关闭并归还焦点至触发按钮。")
        tip.setWordWrap(True)
        clayout.addWidget(tip)
        clayout.addWidget(QLineEdit("用于测试焦点的主页面输入框"))
        clayout.addStretch(1)

        # 给抽屉放入可交互内容
        for drawer, label in (
            (self.drawer_window.left_drawer, "左侧导航抽屉参数输入"),
            (self.drawer_window.right_drawer, "右侧属性抽屉参数输入"),
            (self.drawer_window.top_drawer, "顶部提示抽屉输入"),
            (self.drawer_window.bottom_drawer, "底部日志抽屉输入"),
        ):
            edit = QLineEdit()
            edit.setPlaceholderText(label)
            btn = PushButton("确认并关闭")
            btn.clicked.connect(lambda _checked=False, d=drawer: d.hide_drawer())
            drawer.content_layout.setContentsMargins(16, 12, 16, 12)
            drawer.content_layout.setSpacing(8)
            drawer.content_layout.addWidget(edit)
            drawer.content_layout.addWidget(btn)
            drawer.content_layout.addStretch(1)

        self.drawer_window.set_central_widget(central)
        outer.addWidget(self.drawer_window, 1)
        return page

    def _build_command_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("commandPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        layout.addWidget(QLabel("响应式命令栏（缩小窗口宽度可体验自动溢出到“更多”菜单）："))
        self.resp_bar = ResponsiveCommandBar(page)
        self.resp_bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        for text, icon in (
            ("打开三维场景文件", FluentIcon.FOLDER),
            ("同步远端设备参数", FluentIcon.SYNC),
            ("批量校验与修复", FluentIcon.CHECKBOX),
            ("导出综合验收报告", FluentIcon.SAVE_AS),
        ):
            self.resp_bar.addAction(_make_action(text, icon, self, self._log))
        self.resp_bar.addSeparator()
        self.resp_bar.addHiddenAction(_make_action("更多低频设置入口", FluentIcon.SETTING, self, self._log))
        layout.addWidget(self.resp_bar)

        layout.addWidget(QLabel("可拖动命令栏（拖动左侧/顶部把手靠近边缘停靠）："))
        dock_host = QWidget(page)
        dock_host.setMinimumHeight(180)
        self.movable_bar = MovableCommandBar(dock_host)
        self.movable_bar.addAction(_make_action("平移", FluentIcon.MOVE, self, self._log))
        self.movable_bar.addAction(_make_action("缩放", FluentIcon.ZOOM_IN, self, self._log))
        self.movable_bar.addAction(_make_action("重置", FluentIcon.SYNC, self, self._log))
        self.movable_bar.resizeToSuitableWidth()
        self.movable_bar.move(8, 8)
        layout.addWidget(dock_host)

        row = QHBoxLayout()
        v_label = QLabel("纵向命令栏：")
        self.vert_bar = VerticalCommandBar(page)
        self.vert_bar.addAction(_make_action("图层", FluentIcon.IOT, self, self._log))
        self.vert_bar.addAction(_make_action("测量", FluentIcon.EDIT, self, self._log))
        self.vert_bar.addSeparator()
        self.vert_bar.addAction(_make_action("筛选", FluentIcon.FILTER, self, self._log))
        self.vert_bar.resizeToSuitableHeight()

        self.cmd_view = CommandBarView(page)
        self.cmd_view.addAction(_make_action("复制", FluentIcon.COPY, self, self._log))
        self.cmd_view.addAction(_make_action("粘贴", FluentIcon.PASTE, self, self._log))
        self.cmd_view.addHiddenAction(_make_action("查看属性", FluentIcon.INFO, self, self._log))
        self.cmd_view.resizeToSuitableWidth()

        row.addWidget(v_label)
        row.addWidget(self.vert_bar)
        row.addSpacing(24)
        row.addWidget(QLabel("浮层命令视图："))
        row.addWidget(self.cmd_view)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)
        return page

    def _build_override_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("overridePage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        self.local_scope = DrawerWindow(page)
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(12, 12, 12, 12)
        self.local_bar = CommandBar(central)
        self.local_bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.local_bar.addAction(_make_action("局部区域命令示例", FluentIcon.BRUSH, self, self._log))
        self.local_bar.addAction(_make_action("局部焦点测试按钮", FluentIcon.SEARCH, self, self._log))

        apply_btn = PrimaryPushButton("应用局部覆盖（宽松 + 定制配色 + 无动效）")
        reset_btn = PushButton("恢复跟随全局")
        open_local_drawer = PushButton("打开局部抽屉")

        def _apply():
            setWidgetDensity(self.local_scope, DensityMode.COMFORTABLE)
            setWidgetReducedMotion(self.local_scope, True)
            setWidgetSemanticColor(self.local_scope, SemanticColor.BG_SURFACE, light="#eef6ff", dark="#1c2a3a")
            setWidgetSemanticColor(self.local_scope, SemanticColor.FOCUS_RING, light="#d83b01", dark="#ff8c00")

        def _reset():
            clearWidgetDesignOverrides(self.local_scope)

        apply_btn.clicked.connect(_apply)
        reset_btn.clicked.connect(_reset)
        open_local_drawer.clicked.connect(lambda: self.local_scope.show_drawer("right", 280, "局部覆盖抽屉"))

        cl.addWidget(self.local_bar)
        row = QHBoxLayout()
        row.addWidget(apply_btn)
        row.addWidget(reset_btn)
        row.addWidget(open_local_drawer)
        row.addStretch(1)
        cl.addLayout(row)
        cl.addStretch(1)
        self.local_scope.set_central_widget(central)
        layout.addWidget(self.local_scope, 1)
        return page


def main():
    app = QApplication(sys.argv)
    setTheme(Theme.LIGHT)
    win = DesignSystemDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
