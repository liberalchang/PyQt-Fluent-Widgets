# coding:utf-8
"""M3 通用状态与输入组合示例：数据页状态切换 + 文件路径/数字/单位输入 + 主题/密度/减少动效切换。"""
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    CardWidget,
    DensityMode,
    EmptyState,
    FluentIcon,
    NumberBox,
    PathMode,
    PathPicker,
    PushButton,
    Skeleton,
    StateView,
    StatusBadge,
    StatusBar,
    StatusLevel,
    Tag,
    TagVariant,
    Theme,
    UnitSpinBox,
    ViewState,
    setDensity,
    setReducedMotion,
    setTheme,
    setThemeColor,
    toggleTheme,
)


class M3StatusInputDemoWindow(QWidget):
    """组合展示 M3 9 个组件：StateView、EmptyState、Skeleton、StatusBadge、Tag、StatusBar、NumberBox、UnitSpinBox、PathPicker。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("M3 通用状态与输入组合示例")
        self.resize(980, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 0)
        root.setSpacing(12)

        root.addWidget(self._build_toolbar())

        # 上部：标签与状态徽标展示区
        badge_card = CardWidget(self)
        badge_layout = QVBoxLayout(badge_card)
        badge_layout.setContentsMargins(16, 12, 16, 12)
        badge_layout.setSpacing(8)
        badge_layout.addWidget(QLabel("状态徽标（StatusBadge）与标签（Tag）："))

        b_row = QHBoxLayout()
        b_row.addWidget(StatusBadge.success("服务运行中"))
        b_row.addWidget(StatusBadge.warning("延迟偏高"))
        b_row.addWidget(StatusBadge.error("连接异常"))
        b_row.addWidget(StatusBadge.info("同步进行中", icon=FluentIcon.SYNC))
        b_row.addWidget(StatusBadge.neutral("默认状态", showDot=False))
        b_row.addWidget(StatusBadge("这是一个用于验证自动省略与提示的超长中文状态徽标文本", StatusLevel.INFO, showDot=True))
        b_row.addStretch(1)
        badge_layout.addLayout(b_row)

        t_row = QHBoxLayout()
        self._tag_box_layout = t_row
        for text, variant, closable, checkable in (
            ("激光点云", TagVariant.ACCENT, False, True),
            ("已校验", TagVariant.SUCCESS, True, False),
            ("待确认", TagVariant.WARNING, True, True),
            ("异常帧", TagVariant.ERROR, True, False),
            ("普通标签", TagVariant.NEUTRAL, False, True),
        ):
            tag = Tag(text, variant, closable=closable, checkable=checkable)
            tag.closed.connect(lambda t=tag: self._on_tag_closed(t))
            tag.toggled.connect(lambda checked, lbl=text: self.status_bar.showMessage(f"标签「{lbl}」{'选中' if checked else '取消选中'}", 2500))
            t_row.addWidget(tag)
        t_row.addStretch(1)
        badge_layout.addLayout(t_row)
        root.addWidget(badge_card)

        # 中部：左侧 StateView（数据页状态切换 + 自定义骨架屏） + 右侧输入表单
        mid = QHBoxLayout()
        mid.setSpacing(12)

        # StateView 卡片
        state_card = CardWidget(self)
        sc_layout = QVBoxLayout(state_card)
        sc_layout.setContentsMargins(16, 12, 16, 12)
        sc_layout.setSpacing(8)

        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("数据页状态："))
        for st, label in (
            (ViewState.LOADING, "加载(骨架屏)"),
            (ViewState.EMPTY, "空状态"),
            (ViewState.ERROR, "错误"),
            (ViewState.OFFLINE, "离线"),
            (ViewState.NO_PERMISSION, "无权限"),
            (ViewState.CONTENT, "正常内容"),
        ):
            btn = PushButton(label)
            btn.clicked.connect(lambda _c=False, s=st: self.state_view.setState(s))
            ctrl_row.addWidget(btn)
        ctrl_row.addStretch(1)
        sc_layout.addLayout(ctrl_row)

        # 自定义骨架加载页
        skeleton_page = QWidget()
        sk_layout = QVBoxLayout(skeleton_page)
        sk_layout.setContentsMargins(16, 16, 16, 16)
        sk_layout.setSpacing(12)
        sk_header = QHBoxLayout()
        sk_header.addWidget(Skeleton.avatar())
        sk_header.addWidget(Skeleton.text(lines=2), 1)
        sk_layout.addLayout(sk_header)
        sk_layout.addWidget(Skeleton.image(height=120))
        sk_layout.addWidget(Skeleton.rectangle(width=180, height=24))
        sk_layout.addWidget(Skeleton.text(lines=3))
        sk_layout.addStretch(1)

        # 正常内容页
        content_page = QWidget()
        cp_layout = QVBoxLayout(content_page)
        cp_layout.setContentsMargins(16, 16, 16, 16)
        cp_layout.setSpacing(8)
        cp_layout.addWidget(QLabel("数据页正常内容：已加载 128 条记录。"))
        standalone_empty = EmptyState(
            title="独立空状态预览（EmptyState）",
            description="支持无操作、单个或多个操作按钮。",
            icon=FluentIcon.FOLDER,
        )
        standalone_empty.setPrimaryAction("导入文件", lambda: self.status_bar.showMessage("点击了导入文件", 2000))
        standalone_empty.setSecondaryAction("查看文档", lambda: self.status_bar.showMessage("点击了查看文档", 2000))
        cp_layout.addWidget(standalone_empty)

        self.state_view = StateView(content=content_page, state=ViewState.CONTENT)
        self.state_view.setLoadingWidget(skeleton_page)
        self.state_view.setRetryCallback(self._on_retry)
        self.state_view.stateChanged.connect(
            lambda st: self.status_bar.showMessage(f"状态切换至：{st.value}", 2500)
        )
        sc_layout.addWidget(self.state_view, 1)
        mid.addWidget(state_card, 3)

        # 右侧输入卡片
        input_card = CardWidget(self)
        ic_layout = QVBoxLayout(input_card)
        ic_layout.setContentsMargins(16, 12, 16, 12)
        ic_layout.setSpacing(10)
        ic_layout.addWidget(QLabel("输入与路径选择："))

        form = QFormLayout()
        form.setSpacing(10)

        self.num_box = NumberBox(value=42, minimum=0, maximum=100, step=1, decimals=0, clampOnOutOfRange=True)
        self.num_box.setAccessibleName("采样数量")
        self.num_box.valueChanged.connect(lambda v: self.status_bar.showMessage(f"采样数量更新：{v}", 2000))

        self.num_err_box = NumberBox(value=50, minimum=10, maximum=90, step=5, decimals=1, clampOnOutOfRange=False)
        self.num_err_box.setAccessibleName("阈值（越界提示模式）")

        self.unit_box = UnitSpinBox(
            value=1.5,
            units=[("mm", 0.001), ("cm", 0.01), ("m", 1.0)],
            unit="m",
            minimum=0.0,
            maximum=50.0,
            step=0.1,
            decimals=3,
        )
        self.unit_box.setAccessibleName("传感器距离")
        self.unit_box.unitChanged.connect(lambda u: self.status_bar.showMessage(f"单位切换为：{u}", 2000))

        self.static_unit_box = UnitSpinBox(value=12.5, unit="m/s", minimum=0.0, maximum=100.0, step=0.5, decimals=1)
        self.static_unit_box.setAccessibleName("线速度")

        self.file_picker = PathPicker(
            mode=PathMode.FILE,
            filter="所有文件 (*.*);;点云文件 (*.pcd *.ply)",
            placeholder="请选择数据文件...",
            validateOnChange=True,
        )
        self.file_picker.pathChanged.connect(lambda p: self.status_bar.showMessage(f"路径变更：{p or '空'}", 2500))

        self.folder_picker = PathPicker(mode=PathMode.FOLDER, placeholder="请选择输出文件夹...", validateOnChange=True)
        self.save_picker = PathPicker(mode=PathMode.SAVE, filter="JSON (*.json)", placeholder="选择保存位置...")

        form.addRow("数量（钳制模式）：", self.num_box)
        form.addRow("阈值（提示模式）：", self.num_err_box)
        form.addRow("距离（可换算）：", self.unit_box)
        form.addRow("线速度（固定单位）：", self.static_unit_box)
        form.addRow("打开文件：", self.file_picker)
        form.addRow("输出目录：", self.folder_picker)
        form.addRow("保存路径：", self.save_picker)
        ic_layout.addLayout(form)
        ic_layout.addStretch(1)
        mid.addWidget(input_card, 2)

        root.addLayout(mid, 1)

        # 底部状态栏
        self.status_bar = StatusBar(self)
        self.status_bar.setPersistentMessage("就绪：这是一条用于测试窄窗口下自动省略与完整提示显示的长中文状态栏消息")
        self.status_bar.addSeparator(permanent=True)
        self.status_bar.addPermanentWidget(StatusBadge.success("离线演示"))
        root.addWidget(self.status_bar)

    def _build_toolbar(self) -> QWidget:
        bar = QWidget(self)
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        density_box = QComboBox()
        density_box.addItem("Compact 紧凑", DensityMode.COMPACT)
        density_box.addItem("Standard 标准", DensityMode.STANDARD)
        density_box.addItem("Comfortable 宽松", DensityMode.COMFORTABLE)
        density_box.setCurrentIndex(1)
        density_box.currentIndexChanged.connect(lambda i: setDensity(density_box.itemData(i)))

        theme_btn = PushButton("切换深/浅主题")
        theme_btn.clicked.connect(lambda: toggleTheme())

        accent_box = QComboBox()
        for label, color in (("默认青色", "#009faa"), ("Windows 蓝", "#0067c0"), ("活力橙", "#d83b01"), ("森林绿", "#107c10")):
            accent_box.addItem(label, color)
        accent_box.currentIndexChanged.connect(lambda i: setThemeColor(accent_box.itemData(i)))

        reduced_cb = QCheckBox("减少动效")
        reduced_cb.toggled.connect(setReducedMotion)

        row.addWidget(QLabel("密度："))
        row.addWidget(density_box)
        row.addWidget(QLabel("强调色："))
        row.addWidget(accent_box)
        row.addWidget(theme_btn)
        row.addWidget(reduced_cb)
        row.addStretch(1)
        return bar

    def _on_tag_closed(self, tag: Tag):
        tag.hide()
        self.status_bar.showMessage(f"已关闭标签：{tag.text()}", 2500)

    def _on_retry(self):
        self.status_bar.showMessage("正在重试加载...", 1500)
        self.state_view.setState(ViewState.CONTENT)


def main():
    app = QApplication(sys.argv)
    setTheme(Theme.LIGHT)
    win = M3StatusInputDemoWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
