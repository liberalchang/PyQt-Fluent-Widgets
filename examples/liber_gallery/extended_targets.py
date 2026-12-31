"""Live previews for the extended controls. Only the gallery preview loads Qt."""

import math
from itertools import count

from PySide6.QtCore import QDate, QDateTime, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import QListWidget, QTableWidget, QTableWidgetItem, QWidget

import fluentkit as q
from fluentkit import FluentIcon as Icon

from .previews import _wrap_card


def _sample_image(index):
    """Local test pattern with edges and a reference point for cropping and comparison."""
    image = QImage(640, 320, QImage.Format_RGB32)
    gradient = QLinearGradient(0, 0, 640, 320)
    gradient.setColorAt(0, QColor(("#037f88", "#4055b5", "#97532e")[index]))
    gradient.setColorAt(1, QColor("#162545"))
    with QPainter(image) as painter:
        painter.fillRect(image.rect(), gradient)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#ffcf82"))
        painter.drawEllipse(300 + index * 70, 52, 108, 108)
        for y in range(170, 320, 12):
            painter.fillRect(0, y, 640, 4, QColor(255, 255, 255, 65))
    return image


def _data_view(cls):
    view = cls()
    rows = [
        ("设计稿", "已确认"),
        ("交互原型", "审核中"),
        ("使用指南", "待更新"),
        ("接口文档", "已确认"),
        ("测试报告", "审核中"),
        ("发布清单", "待更新"),
        ("组件截图", "已确认"),
        ("构建产物", "审核中"),
    ]
    headers = ["名称", "进度"]
    if isinstance(view, QTableWidget):
        view.setColumnCount(2)
        view.setHorizontalHeaderLabels(headers)
        view.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, text in enumerate(row):
                view.setItem(i, j, QTableWidgetItem(text))
    elif isinstance(view, QListWidget):
        view.addItems([row[0] for row in rows])
    else:
        model = QStandardItemModel(view)
        model.setHorizontalHeaderLabels(headers)
        for row in rows:
            model.appendRow([QStandardItem(text) for text in row])
        view.setModel(model)
    view.setMinimumHeight(210)
    return view


def _popup(cls, host):
    if cls in (q.FilledFluentWindow, q.FilledSplitFluentWindow):
        from ._adaptive_nav_window_demo import create_adaptive_nav_window_demo

        return create_adaptive_nav_window_demo(cls, f"{cls.__name__} · 自适应导航示例")
    if issubclass(cls, q.ProgressInfoBar):
        window = cls(q.InfoBarIcon.INFORMATION, "文件校验", parent=host, duration=3500)
        window.setValue(64)
    elif issubclass(cls, q.Toast):
        window = cls("文件校验", "共 12 个文件", parent=host, duration=3500)
        if isinstance(window, q.ProgressToast):
            window.setValue(64)
    elif issubclass(cls, q.FluentMainWindow):
        window = cls()
        window.addMenu("文件").addAction(q.Action(Icon.SAVE, "保存"))
        window.addToolBar("工具").addAction(q.Action(Icon.ADD, "新建"))
        window.setCentralWidget(q.BodyLabel("  选择工具命令开始编辑"))
        window.showStatusMessage("就绪")
    elif cls in (q.FlyoutDialog, q.ShortcutDialog, q.IndeterminateProgressRingDialog):
        window = cls(title="文件导入", parent=host)
    else:
        window = cls(parent=host) if cls is q.TopNavigationDialog else cls()
        for i, (icon, label) in enumerate(((Icon.HOME, "概览"), (Icon.SETTING, "设置"))):
            page = q.SubtitleLabel(label)
            page.setAlignment(Qt.AlignCenter)
            page.setObjectName(f"preview-{id(window)}-{i}")
            window.addSubInterface(page, icon, label)
    if cls.__name__.endswith("Window"):
        window.resize(840, 530)
    return window


def _launcher(cls, parent):
    button = q.PushButton("打开预览", parent)
    # A preview owns its pop-ups even when they have to be parented to the main window.
    windows = []

    def launch():
        if windows:
            windows[0].raise_()
            return
        window = _popup(cls, parent.window())
        windows.append(window)
        window.setAttribute(Qt.WA_DeleteOnClose)
        window.destroyed.connect(windows.clear)
        window.show()

    def cleanup():
        for window in windows[:]:
            window.close()
            window.deleteLater()
        windows.clear()

    button.clicked.connect(launch)
    parent.cleanup = cleanup
    parent.destroyed.connect(cleanup)
    return button


def _setting(cls, label):
    if cls is q.MultiSelectionComboBoxSettingCard:
        item = q.ConfigItem("Preview", "Groups", ["设计"])
        return cls(item, Icon.SETTING, label, texts=["设计", "开发", "测试"])
    if cls is q.ShortcutSettingCard:
        item = q.ConfigItem("Preview", "Shortcut", "Ctrl+K")
    else:
        item = q.ColorConfigItem("Preview", "Accent", "#0078d4")
    return cls(item, Icon.SETTING, label)


def _control(cls, label, parent):
    name = cls.__name__
    if name.endswith(("Dialog", "Window", "Toast", "InfoBar")):
        return _launcher(cls, parent)
    if name.endswith("SettingCard"):
        return _setting(cls, label)
    if name.endswith(("ListView", "ListWidget", "TableView", "TableWidget")):
        return _data_view(cls)
    if cls is q.WaterfallLayout:
        host = QWidget()
        layout = cls(host, column_width=120)
        for i, height in enumerate((58, 88, 66, 72, 56, 60)):
            card = q.PushButton(f"项目 {i+1}")
            card.setFixedHeight(height)
            layout.addWidget(card)
        return host
    if name.endswith("LiteFilter"):
        return cls(["设计", "开发", "测试"])
    if name.endswith("CircleColorPicker"):
        return cls(["#0078d4", "#038387", "#567c31", "#da7026", "#aa3978"])
    if cls is q.MultiScoreWidget:
        return cls([("易用性", 4.5), ("视觉", 4.0)])
    if cls is q.TimeLineCard:
        return cls("原型已确认", "进入开发阶段", "今天")
    if cls in (q.DashboardCardWidget, q.ContentDashboardCardWidget):
        card = cls("已完成", "18 / 24", "本周任务", Icon.HOME)
        if cls is q.ContentDashboardCardWidget:
            bar = q.FilledProgressBar()
            bar.setValue(75)
            card.addContentWidget(bar)
        return card
    if cls is q.AccentCardWidget:
        card = cls()
        card.setMinimumHeight(96)
        return card
    if cls is q.SimpleToastView:
        return cls("保存完成")
    if cls is q.StarWidget:
        return cls(interactive=True)
    if cls is q.IndeterminateProgressPushButton:
        button = cls("开始", loadingText="处理中", disableWhileLoading=False)
        button.clicked.connect(lambda: button.setLoading(not button.isLoading()))
        return button

    w = cls()
    if name.endswith("PushButton"):
        w.setText("保存更改")
        if cls is q.ProgressPushButton:
            w.setProgressTextVisible(True)
            w.setValue(60)
            w.clicked.connect(lambda: w.setValue((w.value() + 20) % 120))
    elif name.endswith("ToolButton"):
        w.setIcon(Icon.LINK if cls is q.HyperlinkToolButton else Icon.ADD)
        if cls is q.HyperlinkToolButton:
            w.setUrl("https://liberalchang.github.io/PySide6-Fluent-Kit/")
            w.setToolTip("https://liberalchang.github.io/PySide6-Fluent-Kit/")
    elif cls is q.Chip:
        w.setText("仅看已完成")
        w.setCheckable(True)
        w.setChecked(True)
    elif cls in (q.SubtitleCheckBox, q.SubtitleRadioButton):
        w.setText("自动保存")
        w.setSubtitle("每五分钟保存一次草稿")
    elif cls is q.RangeSlider:
        w.setValues(20, 80)
    elif cls is q.TokenLineEdit:
        w.setTokens(["设计", "开发"])
        w.setPlaceholderText("输入标签后按回车")
    elif cls in (q.MultiSelectionComboBox, q.TransparentComboBox):
        w.addItems(["设计", "开发", "测试"])
        if cls is q.MultiSelectionComboBox:
            w.setSelectedTexts(["设计"])
    elif name.endswith("TreeComboBox"):
        w.setPlaceholderText("选择项目")
        for title in ("设计", "开发"):
            root = w.addTopLevelItem(title)
            for child in ("计划", "评审"):
                w.addChildItem(root, child)
            root.setExpanded(True)
    elif cls is q.CodeEdit:
        w.setPlainText("def greet(name):\n    return f'你好，{name}'")
    elif name.startswith("Outlined") and "Text" in name:
        w.setPlainText("项目说明\n在这里查看或编辑正文。")
    elif cls is q.RangeCalendarPicker:
        today = QDate.currentDate()
        w.setDateRangeValues(today.addDays(-6), today)
    elif cls is q.CalendarTimePicker:
        w.setDateTime(QDateTime.currentDateTime())
    elif cls is q.ProCalendarPicker:
        w.setDisabledWeekdays([6, 7])
    elif name.endswith("Carousel"):
        for i in range(3):
            w.addImage(_sample_image(i))
        w.setMinimumHeight(240)
    elif name.startswith(("Image", "TextWatermark")):
        w.setMinimumHeight(260)
        if cls is q.ImageComparisonSlider:
            w.setBeforeImage(_sample_image(0))
            w.setAfterImage(_sample_image(1))
        else:
            w.setImage(_sample_image(0))
            if cls is q.ImageWatermarkWidget:
                w.setWatermarkImage(_sample_image(2).scaled(80, 40))
    elif cls is q.AudiowaveformWidget:
        w.setSamples([math.sin(i / 3) * math.cos(i / 45) for i in range(1024)])
        w.setProgress(0.42)
        w.setInteractive(True)
    elif cls is q.TimeLineWidget:
        w.addItem("原型已确认", "进入开发阶段", "昨天")
        w.addItem("功能测试", "验证使用流程", "今天")
    elif cls is q.ToolBox:
        for title in ("项目", "附件"):
            w.addItem(q.BodyLabel("暂无内容"), title)
    elif cls in (q.RoundTabBar, q.RoundTabWidget):
        if cls is q.RoundTabWidget:
            w.setAutoCloseEnabled(True)
        else:
            w.tabCloseRequested.connect(w.removeTab)
        serial = count(1)

        def add_page():
            title = f"页面 {next(serial)}"
            if cls is q.RoundTabBar:
                w.addTab(f"{id(w)}-{title}", title)
            else:
                w.addTab(q.BodyLabel(title), title)
        w.tabAddRequested.connect(add_page)
        for _ in range(3):
            add_page()
    elif cls in (q.FilledNavigationBar, q.FilledMSNavigationBar):
        w.addItem("home", Icon.HOME, "概览")
        w.addItem("settings", Icon.SETTING, "设置")
        w.setCurrentItem("home")
        w.setMinimumHeight(240)
    elif cls is q.StepProgressBar:
        w.setSteps(["选择文件", "校验", "完成"])
        w.setCurrentStep(1)
        w.setClickable(True)
    elif cls is q.MultiSegmentProgressRing:
        w.addSegment(50, "#13836e")
        w.addSegment(30, "#3574be")
    elif cls in (q.RadialGauge, q.FilledProgressBar):
        w.setValue(65)
    elif cls is q.SingleScoreWidget:
        w.setScore(3.5)
    elif cls is q.Pager:
        w.setPageCount(18)
    return w


def create_extension(name, label, parent=None):
    outer, layout = _wrap_card(name, label, parent)
    # Keep the card's title and caption readable after a runtime theme switch.
    for row in (0, 1):
        q.FluentStyleSheet.LABEL.apply(layout.itemAt(row).widget())
    control = _control(getattr(q, name), label, outer)
    layout.addWidget(control)
    if name == "WaterfallLayout":
        control.setMinimumHeight(190)
    outer.control = control
    return outer
