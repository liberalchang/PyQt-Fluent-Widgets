# coding:utf-8
"""Focused target builders for the 10 split upstream embedded official demos.

Every builder returns a compact ``GalleryInterface`` subclass so callers and
compatibility tests (e.g. ``test_m9_doc_gaps.py``) observe
``isinstance(preview, GalleryInterface) is True`` directly without wrapper
overhead.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6.QtCore import QDate, QDateTime, QSize, Qt, QTime, QUrl
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QButtonGroup,
    QCompleter,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QStackedWidget,
    QTableWidgetItem,
    QTreeWidgetItem,
    QTreeWidgetItemIterator,
    QVBoxLayout,
    QWidget,
)

from ._official_target_base import (
    _create_gallery_control_host,
    _labeled_row,
    _load_qrc_pixmap,
)


_SRC_BASE = "https://github.com/zhiyiYo/PyQt-Fluent-Widgets/blob/PySide6/examples/"


def _host(item: Dict[str, object], content: QWidget, parent: Optional[QWidget], source_rel: str, stretch: int = 0, callbacks=None) -> QWidget:
    title = str(item.get("displayName") or item.get("title") or "")
    subtitle = str(item.get("module") or "qfluentwidgets")
    return _create_gallery_control_host(
        title,
        subtitle,
        content,
        parent=parent,
        source_path=_SRC_BASE + source_rel,
        stretch=stretch,
        callbacks=callbacks,
    )


# ------------------------------------------------------------------
# 1. official-basic-input
# ------------------------------------------------------------------
def _build_push_button(item, parent):
    from qfluentwidgets import (
        BodyLabel,
        CaptionLabel,
        FluentIcon,
        PillPushButton,
        PrimaryPushButton,
        PushButton,
        TransparentPushButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击任意按钮查看反馈", box)

    row = QHBoxLayout()
    row.setSpacing(10)
    b1 = PushButton("标准按钮", box)
    b2 = PrimaryPushButton("强调按钮", box)
    b3 = TransparentPushButton("透明按钮", box, FluentIcon.BOOK_SHELF)
    b4 = PillPushButton("胶囊标签", box, FluentIcon.TAG)
    for b, name in (
        (b1, "PushButton"),
        (b2, "PrimaryPushButton"),
        (b3, "TransparentPushButton"),
        (b4, "PillPushButton"),
    ):
        b.clicked.connect(lambda _c=False, n=name: status.setText(f"已点击：{n}"))
        row.addWidget(b)
    row.addStretch(1)

    b_dis = PushButton("禁用状态", box)
    b_dis.setEnabled(False)
    row2 = QHBoxLayout()
    row2.addWidget(b_dis)
    row2.addStretch(1)

    lay.addWidget(BodyLabel("标准、强调、透明与胶囊样式：", box))
    lay.addLayout(row)
    lay.addLayout(row2)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/button/demo.py", stretch=1)


def _build_tool_button(item, parent):
    from qfluentwidgets import (
        CaptionLabel,
        FluentIcon,
        PillToolButton,
        PrimaryToolButton,
        ToolButton,
        TransparentToolButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击任意工具按钮查看反馈", box)

    row = QHBoxLayout()
    row.setSpacing(12)
    t1 = ToolButton(FluentIcon.SETTING, box)
    t1.setIconSize(QSize(22, 22))
    t2 = PrimaryToolButton(FluentIcon.BASKETBALL, box)
    t3 = TransparentToolButton(FluentIcon.BOOK_SHELF, box)
    t4 = PillToolButton(FluentIcon.TAG, box)
    for b, name in (
        (t1, "ToolButton"),
        (t2, "PrimaryToolButton"),
        (t3, "TransparentToolButton"),
        (t4, "PillToolButton"),
    ):
        b.setToolTip(name)
        b.clicked.connect(lambda _c=False, n=name: status.setText(f"已点击：{n}"))
        row.addWidget(b)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/button/demo.py", stretch=1)


def _build_drop_down_button(item, parent):
    from qfluentwidgets import (
        Action,
        CaptionLabel,
        DropDownPushButton,
        DropDownToolButton,
        FluentIcon,
        PrimaryDropDownPushButton,
        PrimaryDropDownToolButton,
        RoundMenu,
        TransparentDropDownPushButton,
        TransparentDropDownToolButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击下拉按钮展开菜单", box)

    def _make_menu(parent_btn):
        m = RoundMenu(parent=parent_btn)
        m.addAction(Action(FluentIcon.SEND, "发送", triggered=lambda: status.setText("选择：发送")))
        m.addAction(Action(FluentIcon.SAVE, "保存", triggered=lambda: status.setText("选择：保存")))
        m.addAction(Action(FluentIcon.DELETE, "删除", triggered=lambda: status.setText("选择：删除")))
        return m

    row1 = QHBoxLayout()
    row1.setSpacing(10)
    for cls, label in (
        (DropDownPushButton, "邮件"),
        (PrimaryDropDownPushButton, "强调邮件"),
        (TransparentDropDownPushButton, "透明邮件"),
    ):
        btn = cls(label, box, FluentIcon.MAIL)
        btn.setMenu(_make_menu(btn))
        row1.addWidget(btn)
    row1.addStretch(1)

    row2 = QHBoxLayout()
    row2.setSpacing(10)
    for cls in (DropDownToolButton, PrimaryDropDownToolButton, TransparentDropDownToolButton):
        btn = cls(FluentIcon.MAIL, box)
        btn.setMenu(_make_menu(btn))
        row2.addWidget(btn)
    row2.addStretch(1)

    lay.addLayout(row1)
    lay.addLayout(row2)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/button/demo.py", stretch=1)


def _build_split_button(item, parent):
    from qfluentwidgets import (
        Action,
        CaptionLabel,
        FluentIcon,
        PrimarySplitPushButton,
        PrimarySplitToolButton,
        RoundMenu,
        SplitPushButton,
        SplitToolButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击主区域执行默认动作，点击箭头选择变体", box)

    def _stand_menu(btn):
        m = RoundMenu(parent=btn)
        for text in ("Star Platinum", "Crazy Diamond", "Gold Experience", "Sticky Fingers"):
            m.addAction(
                Action(
                    text,
                    triggered=lambda _c=False, t=text, b=btn: (
                        b.setText(t) if hasattr(b, "setText") else None,
                        status.setText(f"已选择：{t}"),
                    ),
                )
            )
        return m

    row = QHBoxLayout()
    row.setSpacing(10)
    s1 = SplitPushButton("选择项目", box, FluentIcon.BASKETBALL)
    s1.setFlyout(_stand_menu(s1))
    s1.clicked.connect(lambda: status.setText("SplitPushButton 主按钮点击"))
    s2 = PrimarySplitPushButton("强调拆分", box, FluentIcon.BASKETBALL)
    s2.setFlyout(_stand_menu(s2))
    s2.clicked.connect(lambda: status.setText("PrimarySplitPushButton 主按钮点击"))
    s3 = SplitToolButton(FluentIcon.BASKETBALL, box)
    s3.setFlyout(_stand_menu(s3))
    s4 = PrimarySplitToolButton(FluentIcon.BASKETBALL, box)
    s4.setFlyout(_stand_menu(s4))
    for w in (s1, s2, s3, s4):
        row.addWidget(w)
    row.addStretch(1)

    lay.addLayout(row)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/button/demo.py", stretch=1)


def _build_toggle_button(item, parent):
    from qfluentwidgets import (
        CaptionLabel,
        FluentIcon,
        ToggleButton,
        ToggleToolButton,
        TransparentTogglePushButton,
        TransparentToggleToolButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击切换选中状态", box)

    row = QHBoxLayout()
    row.setSpacing(10)
    b1 = ToggleButton("开始练习", box, FluentIcon.BASKETBALL)
    b2 = TransparentTogglePushButton("透明切换", box, FluentIcon.BASKETBALL)
    t1 = ToggleToolButton(FluentIcon.BASKETBALL, box)
    t2 = TransparentToggleToolButton(FluentIcon.BASKETBALL, box)
    for w, name in (
        (b1, "ToggleButton"),
        (b2, "TransparentTogglePushButton"),
        (t1, "ToggleToolButton"),
        (t2, "TransparentToggleToolButton"),
    ):
        w.toggled.connect(lambda on, n=name: status.setText(f"{n} 状态：{'已选中' if on else '未选中'}"))
        row.addWidget(w)
    row.addStretch(1)

    lay.addLayout(row)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/button/demo.py", stretch=1)


def _build_hyperlink_button(item, parent):
    from qfluentwidgets import CaptionLabel, FluentIcon, HyperlinkButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    btn = HyperlinkButton("https://qfluentwidgets.com", "打开 QFluentWidgets 文档", box, FluentIcon.LINK)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(CaptionLabel("点击将跳转至目标 URI（https://qfluentwidgets.com）。", box))
    return _host(item, box, parent, "basic_input/button/demo.py")


def _build_check_box(item, parent):
    from qfluentwidgets import CaptionLabel, CheckBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("切换复选框观察二态与三态变化", box)
    cb2 = CheckBox("二态 CheckBox", box)
    cb3 = CheckBox("三态 CheckBox（支持部分选中）", box)
    cb3.setTristate(True)
    cb3.setCheckState(Qt.PartiallyChecked)
    cb_dis = CheckBox("禁用状态", box)
    cb_dis.setChecked(True)
    cb_dis.setEnabled(False)
    cb2.stateChanged.connect(lambda s: status.setText(f"二态 CheckBox 状态：{s}"))
    cb3.stateChanged.connect(lambda s: status.setText(f"三态 CheckBox 状态：{s}"))
    lay.addWidget(cb2)
    lay.addWidget(cb3)
    lay.addWidget(cb_dis)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/check_box/demo.py")


def _build_radio_button(item, parent):
    from qfluentwidgets import CaptionLabel, RadioButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    group = QButtonGroup(box)
    status = CaptionLabel("当前选中：Star Platinum", box)
    for idx, text in enumerate(("Star Platinum", "Crazy Diamond", "Soft and Wet")):
        rb = RadioButton(text, box)
        rb.toggled.connect(lambda on, t=text: status.setText(f"当前选中：{t}") if on else None)
        group.addButton(rb)
        lay.addWidget(rb)
        if idx == 0:
            rb.setChecked(True)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/radio_button/demo.py")


def _build_combo_box(item, parent):
    from qfluentwidgets import CaptionLabel, ComboBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    combo = ComboBox(box)
    combo.addItems(["标准模式", "高性能模式", "省电模式", "自定义配置"])
    combo.setCurrentIndex(0)
    combo.setMinimumWidth(240)
    status = CaptionLabel("当前选择：标准模式", box)
    combo.currentTextChanged.connect(lambda t: status.setText(f"当前选择：{t}"))
    lay.addWidget(combo, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/combo_box/demo.py")


def _build_editable_combo_box(item, parent):
    from qfluentwidgets import CaptionLabel, EditableComboBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    combo = EditableComboBox(box)
    combo.addItems(["Star Platinum", "Crazy Diamond", "Gold Experience", "Sticky Fingers"])
    combo.setPlaceholderText("选择或输入名称…")
    combo.setMinimumWidth(240)
    status = CaptionLabel("当前文本：未输入", box)
    combo.textChanged.connect(lambda t: status.setText(f"当前文本：{t or '未输入'}"))
    lay.addWidget(combo, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/combo_box/demo.py")


def _build_switch_button(item, parent):
    from qfluentwidgets import CaptionLabel, SwitchButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    sw = SwitchButton("关", box)
    status = CaptionLabel("当前状态：关闭", box)

    def _on_toggled(checked: bool):
        sw.setText("开" if checked else "关")
        status.setText(f"当前状态：{'开启' if checked else '关闭'}")

    sw.checkedChanged.connect(_on_toggled)
    lay.addWidget(sw, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/switch_button/demo.py")


def _build_slider(item, parent):
    from qfluentwidgets import CaptionLabel, Slider

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    h_slider = Slider(Qt.Horizontal, box)
    h_slider.setRange(0, 100)
    h_slider.setValue(30)
    h_slider.setMinimumWidth(260)
    v_slider = Slider(Qt.Vertical, box)
    v_slider.setRange(0, 100)
    v_slider.setValue(60)
    v_slider.setFixedHeight(110)
    status = CaptionLabel("水平值：30 · 垂直值：60", box)
    h_slider.valueChanged.connect(lambda _v: status.setText(f"水平值：{h_slider.value()} · 垂直值：{v_slider.value()}"))
    v_slider.valueChanged.connect(lambda _v: status.setText(f"水平值：{h_slider.value()} · 垂直值：{v_slider.value()}"))
    row = QHBoxLayout()
    row.addWidget(h_slider, 0, Qt.AlignVCenter)
    row.addSpacing(24)
    row.addWidget(v_slider)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(status)
    return _host(item, box, parent, "basic_input/slider/demo.py")


# ------------------------------------------------------------------
# 2. official-date-time
# ------------------------------------------------------------------
def _build_calendar_picker(item, parent):
    from qfluentwidgets import CalendarPicker, CaptionLabel, CheckBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = CalendarPicker(box)
    picker.setDate(QDate.currentDate())
    picker.setDateFormat(Qt.ISODate)
    fmt_cb = CheckBox("使用 TextDate 格式", box)
    status = CaptionLabel(f"当前日期：{picker.getDate().toString(Qt.ISODate)}", box)
    fmt_cb.toggled.connect(lambda on: picker.setDateFormat(Qt.TextDate if on else Qt.ISODate))
    picker.dateChanged.connect(lambda d: status.setText(f"当前日期：{d.toString(Qt.ISODate)}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(fmt_cb)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/calendar_picker/demo.py")


def _build_fast_calendar_picker(item, parent):
    from qfluentwidgets import CaptionLabel, FastCalendarPicker

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = FastCalendarPicker(box)
    picker.setDate(QDate.currentDate())
    status = CaptionLabel(f"当前日期：{picker.getDate().toString(Qt.ISODate)}", box)
    picker.dateChanged.connect(lambda d: status.setText(f"当前日期：{d.toString(Qt.ISODate)}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/calendar_picker/demo.py")


def _build_date_picker(item, parent):
    from qfluentwidgets import CaptionLabel, DatePicker

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = DatePicker(box)
    picker.setDate(QDate.currentDate())
    status = CaptionLabel(f"当前日期：{picker.getDate().toString(Qt.ISODate)}", box)
    picker.dateChanged.connect(lambda d: status.setText(f"当前日期：{d.toString(Qt.ISODate)}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/time_picker/demo.py")


def _build_zh_date_picker(item, parent):
    from qfluentwidgets import CaptionLabel, ZhDatePicker

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = ZhDatePicker(box)
    picker.setDate(QDate.currentDate())
    status = CaptionLabel(f"当前日期：{picker.getDate().toString(Qt.ISODate)}", box)
    picker.dateChanged.connect(lambda d: status.setText(f"当前日期：{d.toString(Qt.ISODate)}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/time_picker/demo.py")


def _build_time_picker(item, parent):
    from qfluentwidgets import CaptionLabel, CheckBox, TimePicker

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = TimePicker(box, showSeconds=True)
    picker.setTime(QTime(14, 30, 0))
    sec_cb = CheckBox("显示秒列", box)
    sec_cb.setChecked(True)
    sec_cb.toggled.connect(picker.setSecondVisible)
    status = CaptionLabel("当前时间：14:30:00", box)
    picker.timeChanged.connect(lambda t: status.setText(f"当前时间：{t.toString('HH:mm:ss')}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(sec_cb)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/time_picker/demo.py")


def _build_am_time_picker(item, parent):
    from qfluentwidgets import AMTimePicker, CaptionLabel

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    picker = AMTimePicker(box)
    picker.setTime(QTime(9, 15, 0))
    status = CaptionLabel("当前时间：09:15 AM", box)
    picker.timeChanged.connect(lambda t: status.setText(f"当前时间：{t.toString('hh:mm AP')}"))
    lay.addWidget(picker, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "date_time/time_picker/demo.py")


# ------------------------------------------------------------------
# 3. official-text
# ------------------------------------------------------------------
def _build_line_edit(item, parent):
    from qfluentwidgets import CaptionLabel, LineEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = LineEdit(box)
    edit.setText("ko no dio da!")
    edit.setClearButtonEnabled(True)
    edit.setPlaceholderText("请输入单行文本…")
    edit.setMinimumWidth(280)
    status = CaptionLabel(f"当前内容：{edit.text()}", box)
    edit.textChanged.connect(lambda t: status.setText(f"当前内容：{t or '（空）'}"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/line_edit/demo.py")


def _build_search_line_edit(item, parent):
    from qfluentwidgets import CaptionLabel, SearchLineEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = SearchLineEdit(box)
    edit.setPlaceholderText("输入关键词（支持补全）…")
    edit.setClearButtonEnabled(True)
    edit.setMinimumWidth(280)
    stands = [
        "Star Platinum", "Hierophant Green", "Silver Chariot", "Crazy Diamond",
        "Killer Queen", "Gold Experience", "Sticky Fingers", "Stone Free",
        "The World", "Tusk Act 4", "Soft & Wet", "Wonder of U",
    ]
    completer = QCompleter(stands, edit)
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    completer.setMaxVisibleItems(8)
    edit.setCompleter(completer)
    status = CaptionLabel("回车或点击放大镜触发 searchSignal", box)
    edit.searchSignal.connect(lambda q: status.setText(f"触发搜索：{q or '（空）'}"))
    edit.clearSignal.connect(lambda: status.setText("已清空搜索内容"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/line_edit/demo.py")


def _build_password_line_edit(item, parent):
    from qfluentwidgets import CaptionLabel, PasswordLineEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = PasswordLineEdit(box)
    edit.setPlaceholderText("请输入密码")
    edit.setMinimumWidth(280)
    status = CaptionLabel("点击右侧眼睛图标切换密码可见性", box)
    edit.textChanged.connect(lambda t: status.setText(f"已输入 {len(t)} 个字符"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/line_edit/demo.py")


def _build_spin_box(item, parent):
    from qfluentwidgets import CaptionLabel, SpinBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    spin = SpinBox(box)
    spin.setRange(0, 100)
    spin.setValue(24)
    status = CaptionLabel("当前值：24", box)
    spin.valueChanged.connect(lambda v: status.setText(f"当前值：{v}"))
    lay.addWidget(spin, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/spin_box/demo.py")


def _build_double_spin_box(item, parent):
    from qfluentwidgets import CaptionLabel, DoubleSpinBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    spin = DoubleSpinBox(box)
    spin.setRange(-100.0, 100.0)
    spin.setDecimals(2)
    spin.setSingleStep(0.25)
    spin.setValue(3.5)
    status = CaptionLabel("当前值：3.50", box)
    spin.valueChanged.connect(lambda v: status.setText(f"当前值：{v:.2f}"))
    lay.addWidget(spin, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/spin_box/demo.py")


def _build_date_edit(item, parent):
    from qfluentwidgets import CaptionLabel, DateEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = DateEdit(box)
    edit.setDate(QDate.currentDate())
    status = CaptionLabel(f"当前日期：{edit.date().toString(Qt.ISODate)}", box)
    edit.dateChanged.connect(lambda d: status.setText(f"当前日期：{d.toString(Qt.ISODate)}"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/spin_box/demo.py")


def _build_time_edit(item, parent):
    from qfluentwidgets import CaptionLabel, TimeEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = TimeEdit(box)
    edit.setTime(QTime(12, 30, 0))
    status = CaptionLabel("当前时间：12:30:00", box)
    edit.timeChanged.connect(lambda t: status.setText(f"当前时间：{t.toString('HH:mm:ss')}"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/spin_box/demo.py")


def _build_date_time_edit(item, parent):
    from qfluentwidgets import CaptionLabel, DateTimeEdit

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    edit = DateTimeEdit(box)
    edit.setDateTime(QDateTime.currentDateTime())
    status = CaptionLabel(f"当前日期时间：{edit.dateTime().toString('yyyy-MM-dd HH:mm')}", box)
    edit.dateTimeChanged.connect(lambda dt: status.setText(f"当前日期时间：{dt.toString('yyyy-MM-dd HH:mm')}"))
    lay.addWidget(edit, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "text/spin_box/demo.py")


def _build_text_edit(item, parent):
    from qfluentwidgets import TextEdit

    edit = TextEdit()
    edit.setMarkdown("## Steel Ball Run\n* Johnny Joestar\n* Gyro Zeppeli\n\n支持直接编辑与 Markdown 排版。")
    edit.setMinimumHeight(180)
    return _host(item, edit, parent, "text/line_edit/demo.py", stretch=1)


# ------------------------------------------------------------------
# 4. official-layout
# ------------------------------------------------------------------
def _build_flow_layout(item, parent):
    from qfluentwidgets import CheckBox, FlowLayout, PushButton

    box = QWidget()
    outer = QVBoxLayout(box)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(12)

    ctrl = QHBoxLayout()
    ani_cb = CheckBox("启用重排动画（needAni=True）", box)
    ani_cb.setChecked(True)
    add_btn = PushButton("新增子项", box)
    ctrl.addWidget(ani_cb)
    ctrl.addWidget(add_btn)
    ctrl.addStretch(1)
    outer.addLayout(ctrl)

    area = QWidget(box)
    flow = FlowLayout(area, needAni=True)
    flow.setContentsMargins(0, 0, 0, 0)
    flow.setHorizontalSpacing(10)
    flow.setVerticalSpacing(12)
    labels = [
        "Star Platinum", "Hierophant Green", "Silver Chariot", "Crazy Diamond",
        "Heaven's Door", "Killer Queen", "Gold Experience", "Sticky Fingers",
    ]
    for t in labels:
        flow.addWidget(PushButton(t, area))

    counter = {"n": len(labels)}

    def _add():
        counter["n"] += 1
        flow.addWidget(PushButton(f"流式项 #{counter['n']}", area))

    add_btn.clicked.connect(_add)
    ani_cb.toggled.connect(lambda on: setattr(flow, "needAni", on))
    outer.addWidget(area, 1)
    return _host(item, box, parent, "layout/flow_layout/demo.py", stretch=1)


# ------------------------------------------------------------------
# 5. official-scroll
# ------------------------------------------------------------------
def _build_scroll_area(item, parent):
    from qfluentwidgets import ImageLabel, ScrollArea

    area = ScrollArea()
    lbl = ImageLabel(area)
    lbl.setImage(_load_qrc_pixmap(":/gallery/images/chidanta2.jpg", 760, 420))
    lbl.scaledToWidth(720)
    lbl.setBorderRadius(8, 8, 8, 8)
    area.setWidget(lbl)
    area.setFixedHeight(320)
    area.setMinimumWidth(420)
    return _host(item, area, parent, "scroll/scroll_area/demo.py", stretch=1)


def _build_smooth_scroll_area(item, parent):
    from qfluentwidgets import ImageLabel, SmoothScrollArea

    area = SmoothScrollArea()
    lbl = ImageLabel(area)
    lbl.setImage(_load_qrc_pixmap(":/gallery/images/chidanta3.jpg", 760, 480))
    lbl.setBorderRadius(8, 8, 8, 8)
    area.setWidget(lbl)
    area.setFixedHeight(320)
    area.setMinimumWidth(420)
    return _host(item, area, parent, "scroll/scroll_area/demo.py", stretch=1)


def _build_single_direction_scroll_area(item, parent):
    from qfluentwidgets import ImageLabel, SingleDirectionScrollArea

    area = SingleDirectionScrollArea(orient=Qt.Horizontal)
    lbl = ImageLabel(area)
    lbl.setImage(_load_qrc_pixmap(":/gallery/images/chidanta4.jpg", 920, 260))
    lbl.setBorderRadius(8, 8, 8, 8)
    area.setWidget(lbl)
    area.setFixedHeight(280)
    area.setMinimumWidth(420)
    return _host(item, area, parent, "scroll/scroll_area/demo.py", stretch=1)


def _build_pips_pager(item, parent):
    from qfluentwidgets import CaptionLabel, HorizontalPipsPager, PipsScrollButtonDisplayMode, VerticalPipsPager

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    status = CaptionLabel("水平页：1 / 12 · 垂直页：1 / 6", box)

    hp = HorizontalPipsPager(box)
    hp.setPageNumber(12)
    hp.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
    hp.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)

    vp = VerticalPipsPager(box)
    vp.setPageNumber(6)
    vp.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
    vp.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)

    def _sync(_i=0):
        status.setText(f"水平页：{hp.currentIndex() + 1} / 12 · 垂直页：{vp.currentIndex() + 1} / 6")

    hp.currentIndexChanged.connect(_sync)
    vp.currentIndexChanged.connect(_sync)

    row = QHBoxLayout()
    row.addWidget(hp, 0, Qt.AlignVCenter)
    row.addSpacing(32)
    row.addWidget(vp)
    row.addStretch(1)
    lay.addLayout(row)
    lay.addWidget(status)
    return _host(item, box, parent, "scroll/pips_pager/demo.py")


# ------------------------------------------------------------------
# 6. official-view
# ------------------------------------------------------------------
def _build_list_widget(item, parent):
    from qfluentwidgets import CaptionLabel, ListWidget

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    lw = ListWidget(box)
    for name in (
        "Star Platinum", "Hierophant Green", "Silver Chariot", "Crazy Diamond",
        "Heaven's Door", "Killer Queen", "Gold Experience", "Sticky Fingers",
        "Stone Free", "Tusk Act 4", "Soft & Wet", "Wonder of U",
    ):
        lw.addItem(QListWidgetItem(name))
    lw.setFixedSize(320, 300)
    status = CaptionLabel("点击任意条目查看选中项", box)
    lw.currentTextChanged.connect(lambda t: status.setText(f"当前选中：{t}"))
    lay.addWidget(lw, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "view/list_view/demo.py")


def _build_table_widget(item, parent):
    from qfluentwidgets import TableWidget

    table = TableWidget()
    table.verticalHeader().hide()
    table.setBorderRadius(8)
    table.setBorderVisible(True)
    table.setColumnCount(5)
    rows = [
        ["かばん", "aiko", "かばん", "2004", "5:04"],
        ["爱你", "王心凌", "爱你", "2004", "3:39"],
        ["星のない世界", "aiko", "星のない世界/横顔", "2007", "5:30"],
        ["スパークル", "RADWIMPS", "君の名は。", "2016", "8:54"],
        ["前前前世", "RADWIMPS", "人間開花", "2016", "4:35"],
        ["花の塔", "さユり", "花の塔", "2022", "4:35"],
        ["夏恋のライフ", "aiko", "夏恋のライフ", "2022", "5:03"],
        ["あかときリロード", "aiko", "あかときリロード", "2023", "4:04"],
    ]
    table.setRowCount(len(rows))
    table.setHorizontalHeaderLabels(["曲名", "歌手", "专辑", "年份", "时长"])
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            table.setItem(r, c, QTableWidgetItem(val))
    table.resizeColumnsToContents()
    table.setMinimumHeight(280)
    return _host(item, table, parent, "view/table_view/demo.py", stretch=1)


def _build_tree_widget(item, parent):
    from qfluentwidgets import CheckBox, TreeWidget

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    cb = CheckBox("启用节点复选框", box)
    tree = TreeWidget(box)
    tree.setHeaderHidden(True)
    item1 = QTreeWidgetItem(["JoJo 1 - Phantom Blood"])
    item1.addChildren([
        QTreeWidgetItem(["Jonathan Joestar"]),
        QTreeWidgetItem(["Dio Brando"]),
        QTreeWidgetItem(["Will A. Zeppeli"]),
    ])
    item2 = QTreeWidgetItem(["JoJo 3 - Stardust Crusaders"])
    item21 = QTreeWidgetItem(["Jotaro Kujo"])
    item21.addChildren([QTreeWidgetItem(["空条承太郎"]), QTreeWidgetItem(["Star Platinum"])])
    item2.addChild(item21)
    tree.addTopLevelItem(item1)
    tree.addTopLevelItem(item2)
    tree.expandAll()
    tree.setFixedSize(340, 280)

    def _toggle_checks(checked: bool):
        it = QTreeWidgetItemIterator(tree)
        while it.value():
            node = it.value()
            if checked:
                node.setCheckState(0, Qt.Unchecked)
            else:
                node.setData(0, Qt.CheckStateRole, None)
            it += 1

    cb.toggled.connect(_toggle_checks)
    lay.addWidget(cb)
    lay.addWidget(tree, 0, Qt.AlignLeft)
    return _host(item, box, parent, "view/tree_view/demo.py")


def _build_horizontal_flip_view(item, parent):
    from qfluentwidgets import HorizontalFlipView

    flip = HorizontalFlipView()
    imgs = [
        _load_qrc_pixmap(":/gallery/images/Shoko1.jpg", 480, 270, "#009faa"),
        _load_qrc_pixmap(":/gallery/images/Shoko2.jpg", 480, 270, "#0078d4"),
        _load_qrc_pixmap(":/gallery/images/Shoko3.jpg", 480, 270, "#107c10"),
        _load_qrc_pixmap(":/gallery/images/Shoko4.jpg", 480, 270, "#744da9"),
    ]
    flip.addImages(imgs)
    flip.setBorderRadius(8)
    return _host(item, flip, parent, "view/flip_view/demo.py")


# ------------------------------------------------------------------
# 7. official-navigation
# ------------------------------------------------------------------
def _build_breadcrumb_bar(item, parent):
    from qfluentwidgets import BreadcrumbBar, CaptionLabel

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    bar = BreadcrumbBar(box)
    for seg in ("Home", "Documents", "Study", "Projects", "Widgets", "Navigation"):
        bar.addItem(seg, seg)
    status = CaptionLabel("点击面包屑项切换当前路径", box)
    bar.currentItemChanged.connect(lambda key: status.setText(f"当前路径：{key}"))
    lay.addWidget(bar)
    lay.addWidget(status)
    return _host(item, box, parent, "navigation/breadcrumb_bar/demo.py", stretch=1)


def _build_pivot_like(item, parent, cls, source_rel):
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    nav = cls(box)
    stack = QStackedWidget(box)
    stack.setFixedHeight(90)
    for key, label in (("song", "Song"), ("album", "Album"), ("artist", "Artist")):
        page = QLabel(f"{label} Interface", stack)
        page.setObjectName(key)
        page.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        stack.addWidget(page)
        nav.addItem(routeKey=key, text=label, onClick=lambda _c=False, p=page: stack.setCurrentWidget(p))
    stack.currentChanged.connect(lambda idx: nav.setCurrentItem(stack.widget(idx).objectName()))
    nav.setCurrentItem("song")
    lay.addWidget(nav, 0, Qt.AlignLeft)
    lay.addWidget(stack)
    return _host(item, box, parent, source_rel)


def _build_pivot(item, parent):
    from qfluentwidgets import Pivot

    return _build_pivot_like(item, parent, Pivot, "navigation/pivot/demo.py")


def _build_segmented_widget(item, parent):
    from qfluentwidgets import SegmentedWidget

    return _build_pivot_like(item, parent, SegmentedWidget, "navigation/segmented_widget/demo.py")


def _build_segmented_toggle_tool_widget(item, parent):
    from qfluentwidgets import CaptionLabel, FluentIcon, SegmentedToggleToolWidget

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    w = SegmentedToggleToolWidget(box)
    w.addItem("k1", FluentIcon.TRANSPARENT)
    w.addItem("k2", FluentIcon.CHECKBOX)
    w.addItem("k3", FluentIcon.CONSTRACT)
    w.setCurrentItem("k1")
    status = CaptionLabel("当前选中：k1", box)
    w.currentItemChanged.connect(lambda k: status.setText(f"当前选中：{k}"))
    lay.addWidget(w, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "navigation/segmented_tool_widget/demo.py")


def _build_tab_bar(item, parent):
    from qfluentwidgets import (
        CheckBox,
        ComboBox,
        FluentIcon,
        SpinBox,
        TabBar,
        TabCloseButtonDisplayMode,
    )

    box = QWidget()
    outer = QHBoxLayout(box)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(12)

    left = QWidget(box)
    ll = QVBoxLayout(left)
    ll.setContentsMargins(0, 0, 0, 0)
    tab = TabBar(left)
    tab.setTabMaximumWidth(200)
    stack = QStackedWidget(left)
    stack.setMinimumHeight(140)
    tab_counter = {"n": 1}

    def _add_tab(key: str, text: str, icon=FluentIcon.DOCUMENT):
        pg = QLabel(f"选项卡内容：{text}", stack)
        pg.setObjectName(key)
        pg.setAlignment(Qt.AlignCenter)
        stack.addWidget(pg)
        tab.addTab(routeKey=key, text=text, icon=icon, onClick=lambda _c=False, p=pg: stack.setCurrentWidget(p))

    _add_tab("song", "Song", FluentIcon.MUSIC)
    _add_tab("album", "Album", FluentIcon.ALBUM)
    _add_tab("artist", "Artist", FluentIcon.PEOPLE)
    stack.currentChanged.connect(lambda idx: tab.setCurrentTab(stack.widget(idx).objectName()) if stack.widget(idx) else None)
    tab.tabAddRequested.connect(lambda: (_add_tab(f"tab_{tab_counter['n']}", f"新标签 {tab_counter['n']}"), tab_counter.__setitem__("n", tab_counter["n"] + 1)))

    def _remove(idx: int):
        ti = tab.tabItem(idx)
        pg = stack.findChild(QLabel, ti.routeKey())
        tab.removeTab(idx)
        if pg is not None:
            stack.removeWidget(pg)
            pg.deleteLater()

    tab.tabCloseRequested.connect(_remove)
    ll.addWidget(tab)
    ll.addWidget(stack, 1)

    panel = QWidget(box)
    panel.setFixedWidth(210)
    pl = QVBoxLayout(panel)
    pl.setContentsMargins(0, 0, 0, 0)
    cb_move = CheckBox("可拖拽排序", panel)
    cb_scroll = CheckBox("允许滚动", panel)
    cb_shadow = CheckBox("启用阴影", panel)
    cb_shadow.setChecked(True)
    w_spin = SpinBox(panel)
    w_spin.setRange(60, 360)
    w_spin.setValue(200)
    mode_cb = ComboBox(panel)
    mode_cb.addItem("总是显示关闭", userData=TabCloseButtonDisplayMode.ALWAYS)
    mode_cb.addItem("悬停显示关闭", userData=TabCloseButtonDisplayMode.ON_HOVER)
    mode_cb.addItem("从不显示关闭", userData=TabCloseButtonDisplayMode.NEVER)
    cb_move.toggled.connect(tab.setMovable)
    cb_scroll.toggled.connect(tab.setScrollable)
    cb_shadow.toggled.connect(tab.setTabShadowEnabled)
    w_spin.valueChanged.connect(tab.setTabMaximumWidth)
    mode_cb.currentIndexChanged.connect(lambda i: tab.setCloseButtonDisplayMode(mode_cb.itemData(i)))
    pl.addWidget(cb_move)
    pl.addWidget(cb_scroll)
    pl.addWidget(cb_shadow)
    pl.addWidget(w_spin)
    pl.addWidget(mode_cb)
    pl.addStretch(1)

    outer.addWidget(left, 1)
    outer.addWidget(panel)
    return _host(item, box, parent, "navigation/tab_view/demo.py", stretch=1)


# ------------------------------------------------------------------
# 8. official-menus
# ------------------------------------------------------------------
def _build_round_menu(item, parent):
    from qfluentwidgets import Action, CaptionLabel, FluentIcon, PushButton, RoundMenu

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击按钮弹出圆角菜单（构造时不自动弹出）", box)
    btn = PushButton("弹出 RoundMenu", box, FluentIcon.MENU)

    def _show_menu():
        menu = RoundMenu(parent=btn)
        menu.addAction(Action(FluentIcon.COPY, "复制", triggered=lambda: status.setText("已触发：复制")))
        menu.addAction(Action(FluentIcon.CUT, "剪切", triggered=lambda: status.setText("已触发：剪切")))
        sub = RoundMenu("添加到", menu)
        sub.setIcon(FluentIcon.ADD)
        sub.addAction(Action(FluentIcon.VIDEO, "视频", triggered=lambda: status.setText("已触发：添加到视频")))
        sub.addAction(Action(FluentIcon.MUSIC, "音乐", triggered=lambda: status.setText("已触发：添加到音乐")))
        menu.addMenu(sub)
        menu.addSeparator()
        menu.addAction(Action(FluentIcon.SETTING, "设置", triggered=lambda: status.setText("已触发：设置")))
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()), ani=True)

    btn.clicked.connect(_show_menu)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "menu/menu/demo.py")


def _build_checkable_menu(item, parent):
    from qfluentwidgets import (
        Action,
        CaptionLabel,
        CheckableMenu,
        FluentIcon,
        MenuIndicatorType,
        PushButton,
    )

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("当前排序：修改日期 · 升序", box)
    state = {"field": "修改日期", "order": "升序"}

    def _sync():
        status.setText(f"当前排序：{state['field']} · {state['order']}")

    g1 = QActionGroup(box)
    a_date = Action(FluentIcon.CALENDAR, "修改日期", checkable=True, triggered=lambda: (state.__setitem__("field", "修改日期"), _sync()))
    a_name = Action(FluentIcon.FONT, "名称", checkable=True, triggered=lambda: (state.__setitem__("field", "名称"), _sync()))
    g1.addAction(a_date)
    g1.addAction(a_name)
    a_date.setChecked(True)

    g2 = QActionGroup(box)
    a_asc = Action(FluentIcon.UP, "升序", checkable=True, triggered=lambda: (state.__setitem__("order", "升序"), _sync()))
    a_desc = Action(FluentIcon.DOWN, "降序", checkable=True, triggered=lambda: (state.__setitem__("order", "降序"), _sync()))
    g2.addAction(a_asc)
    g2.addAction(a_desc)
    a_asc.setChecked(True)

    btn = PushButton("弹出 CheckableMenu", box, FluentIcon.SCROLL)

    def _open():
        m = CheckableMenu(parent=btn, indicatorType=MenuIndicatorType.RADIO)
        m.addActions([a_date, a_name])
        m.addSeparator()
        m.addActions([a_asc, a_desc])
        m.exec(btn.mapToGlobal(btn.rect().bottomLeft()), ani=True)

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "menu/menu/demo.py")


def _build_command_bar_official(item, parent):
    from qfluentwidgets import Action, CaptionLabel, CommandBar, FluentIcon

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击命令按钮查看触发记录", box)
    bar = CommandBar(box)
    bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    for icon, label in ((FluentIcon.ADD, "新建"), (FluentIcon.ROTATE, "旋转"), (FluentIcon.ZOOM_IN, "放大"), (FluentIcon.ZOOM_OUT, "缩小")):
        bar.addAction(Action(icon, label, triggered=lambda _c=False, t=label: status.setText(f"触发：{t}")))
    bar.addSeparator()
    bar.addAction(Action(FluentIcon.EDIT, "编辑", checkable=True, triggered=lambda: status.setText("切换：编辑")))
    bar.addAction(Action(FluentIcon.SHARE, "分享", triggered=lambda: status.setText("触发：分享")))
    bar.addHiddenAction(Action(FluentIcon.SETTING, "设置", shortcut="Ctrl+I", triggered=lambda: status.setText("触发溢出项：设置")))
    lay.addWidget(bar)
    lay.addWidget(status)
    return _host(item, box, parent, "menu/command_bar/demo.py", stretch=1)


def _build_command_bar_view_official(item, parent):
    from qfluentwidgets import Action, CaptionLabel, CommandBarView, FluentIcon

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击悬浮命令栏按钮查看触发记录", box)
    view = CommandBarView(box)
    for icon, label in ((FluentIcon.SHARE, "分享"), (FluentIcon.SAVE, "保存"), (FluentIcon.HEART, "收藏"), (FluentIcon.DELETE, "删除")):
        view.addAction(Action(icon, label, triggered=lambda _c=False, t=label: status.setText(f"触发：{t}")))
    view.addHiddenAction(Action(FluentIcon.PRINT, "打印", shortcut="Ctrl+P", triggered=lambda: status.setText("触发溢出项：打印")))
    view.addHiddenAction(Action(FluentIcon.SETTING, "设置", shortcut="Ctrl+S", triggered=lambda: status.setText("触发溢出项：设置")))
    view.resizeToSuitableWidth()
    lay.addWidget(view, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "menu/command_bar/demo.py")


# ------------------------------------------------------------------
# 9. official-status-info
# ------------------------------------------------------------------
def _build_state_tool_tip(item, parent):
    from qfluentwidgets import CaptionLabel, PushButton, StateToolTip

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    state = {"tip": None}
    btn = PushButton("显示 StateToolTip", box)
    status = CaptionLabel("点击按钮展示/完成状态提示条（切换页面时自动清理）", box)

    def _cleanup_tip():
        tip = state["tip"]
        state["tip"] = None
        if tip is not None:
            try:
                tip.close()
                tip.deleteLater()
            except RuntimeError:
                pass

    def _toggle():
        if state["tip"] is not None:
            tip = state["tip"]
            tip.setContent("任务已完成！")
            tip.setState(True)
            state["tip"] = None
            btn.setText("显示 StateToolTip")
            status.setText("已将 StateToolTip 切换为完成态")
        else:
            tip = StateToolTip("正在训练模型", "请耐心等待", box.window())
            tip.move(tip.getSuitablePos())
            tip.show()
            state["tip"] = tip
            btn.setText("完成并关闭 StateToolTip")
            status.setText("StateToolTip 已显示")

    btn.clicked.connect(_toggle)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "status_info/state_tool_tip/demo.py", callbacks=[_cleanup_tip])


def _build_tool_tip_filter(item, parent):
    from qfluentwidgets import BodyLabel, PushButton, ToolTipFilter

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    btn = PushButton("悬停查看 ToolTip", box)
    btn.installEventFilter(ToolTipFilter(btn, showDelay=200))
    btn.setToolTip("这是一个 Fluent ToolTip")
    lbl = BodyLabel("悬停此标签（500ms 延迟）", box)
    lbl.installEventFilter(ToolTipFilter(lbl, showDelay=500))
    lbl.setToolTip("Label 同样支持 ToolTipFilter")
    lay.addWidget(btn)
    lay.addWidget(lbl)
    lay.addStretch(1)
    return _host(item, box, parent, "status_info/tool_tip/demo.py")


def _build_info_badge(item, parent):
    from qfluentwidgets import InfoBadge

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 6, 0, 6)
    lay.setSpacing(18)
    for badge in (
        InfoBadge.info(1),
        InfoBadge.success(10),
        InfoBadge.attension(100),
        InfoBadge.warning(1000),
        InfoBadge.error(10000),
        InfoBadge.custom("1w+", "#005fb8", "#60cdff"),
    ):
        lay.addWidget(badge)
    lay.addStretch(1)
    return _host(item, box, parent, "status_info/info_bar/demo.py")


def _build_info_bar(item, parent):
    from qfluentwidgets import InfoBar, InfoBarIcon, InfoBarPosition, PushButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)

    b1 = InfoBar(
        icon=InfoBarIcon.SUCCESS,
        title="成功",
        content="配置已成功应用，无需重启。",
        orient=Qt.Horizontal,
        isClosable=True,
        duration=-1,
        position=InfoBarPosition.NONE,
        parent=box,
    )
    b2 = InfoBar(
        icon=InfoBarIcon.WARNING,
        title="警告",
        content="当前为本地演示模式，修改仅保留在内存中。",
        orient=Qt.Horizontal,
        isClosable=True,
        duration=-1,
        position=InfoBarPosition.NONE,
        parent=box,
    )
    b2.addWidget(PushButton("了解", b2))

    popup_btn = PushButton("弹出右上角 InfoBar", box)
    popup_btn.clicked.connect(
        lambda: InfoBar.info(
            title="提示",
            content="这是一个自动关闭的右上角 InfoBar。",
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=2000,
            parent=box.window(),
        )
    )
    lay.addWidget(b1)
    lay.addWidget(b2)
    lay.addWidget(popup_btn, 0, Qt.AlignLeft)
    return _host(item, box, parent, "status_info/info_bar/demo.py", stretch=1)


def _build_progress_bar(item, parent):
    from qfluentwidgets import ProgressBar, SpinBox

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    bar = ProgressBar(box)
    bar.setRange(0, 100)
    bar.setMinimumWidth(260)
    spin = SpinBox(box)
    spin.setRange(0, 100)
    spin.valueChanged.connect(bar.setValue)
    spin.setValue(45)
    lay.addWidget(bar, 0, Qt.AlignLeft)
    lay.addLayout(_labeled_row("进度值：", spin, box))
    return _host(item, box, parent, "status_info/progress_bar/demo.py")


def _build_indeterminate_progress_bar(item, parent):
    from qfluentwidgets import IndeterminateProgressBar, PushButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 8, 0, 8)
    lay.setSpacing(12)
    bar = IndeterminateProgressBar(box, start=True)
    bar.setFixedWidth(280)
    btn = PushButton("暂停", box)
    state = {"paused": False}

    def _toggle():
        state["paused"] = not state["paused"]
        if state["paused"]:
            bar.pause()
            btn.setText("继续")
        else:
            bar.resume()
            btn.setText("暂停")

    btn.clicked.connect(_toggle)
    lay.addWidget(bar, 0, Qt.AlignLeft)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    return _host(item, box, parent, "status_info/progress_bar/demo.py", callbacks=[bar.stop])


def _build_progress_ring(item, parent):
    from qfluentwidgets import ProgressRing, SpinBox

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(24)
    ring = ProgressRing(box)
    ring.setFixedSize(88, 88)
    ring.setTextVisible(True)
    spin = SpinBox(box)
    spin.setRange(0, 100)
    spin.valueChanged.connect(ring.setValue)
    spin.setValue(68)
    lay.addWidget(ring)
    lay.addWidget(spin)
    lay.addStretch(1)
    return _host(item, box, parent, "status_info/progress_ring/demo.py")


def _build_indeterminate_progress_ring(item, parent):
    from qfluentwidgets import IndeterminateProgressRing, PushButton

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(20)
    ring = IndeterminateProgressRing(box, start=True)
    ring.setFixedSize(68, 68)
    btn = PushButton("停止", box)
    state = {"running": True}

    def _toggle():
        state["running"] = not state["running"]
        if state["running"]:
            ring.start()
            btn.setText("停止")
        else:
            ring.stop()
            btn.setText("启动")

    btn.clicked.connect(_toggle)
    lay.addWidget(ring)
    lay.addWidget(btn)
    lay.addStretch(1)
    return _host(item, box, parent, "status_info/progress_ring/demo.py", callbacks=[ring.stop])


# ------------------------------------------------------------------
# 10. official-dialogs (never open modal dialogs on construction!)
# ------------------------------------------------------------------
def _build_dialog(item, parent):
    from qfluentwidgets import CaptionLabel, Dialog, PushButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击按钮弹出无边框 Dialog（构造时不自动弹出）", box)
    btn = PushButton("打开 Dialog", box)

    def _open():
        w = Dialog("无边框消息对话框", "如果内容非常长，对话框会自动换行并支持选中复制。", box.window())
        w.setContentCopyable(True)
        status.setText("用户点击：确认" if w.exec() else "用户点击：取消")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "dialog_flyout/dialog/demo.py")


def _build_message_box(item, parent):
    from qfluentwidgets import CaptionLabel, MessageBox, PushButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击按钮弹出带遮罩 MessageBox（构造时不自动弹出）", box)
    btn = PushButton("打开 MessageBox", box)

    def _open():
        w = MessageBox("带遮罩的消息对话框", "确定要继续执行此操作吗？内容支持复制。", box.window())
        w.setContentCopyable(True)
        status.setText("用户点击：确认" if w.exec() else "用户点击：取消")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "dialog_flyout/message_dialog/demo.py")


def _build_message_box_base(item, parent):
    from qfluentwidgets import CaptionLabel, LineEdit, MessageBoxBase, PushButton, SubtitleLabel

    class _CustomUrlBox(MessageBoxBase):
        def __init__(self, p=None):
            super().__init__(p)
            self.viewLayout.addWidget(SubtitleLabel("打开 URL", self))
            self.urlLineEdit = LineEdit(self)
            self.urlLineEdit.setPlaceholderText("输入文件、流或播放列表 URL")
            self.urlLineEdit.setClearButtonEnabled(True)
            self.viewLayout.addWidget(self.urlLineEdit)
            self.yesButton.setText("打开")
            self.cancelButton.setText("取消")
            self.widget.setMinimumWidth(360)
            self.yesButton.setDisabled(True)
            self.urlLineEdit.textChanged.connect(lambda t: self.yesButton.setEnabled(bool(t.strip()) and QUrl(t).isValid()))

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("点击按钮弹出自定义 MessageBoxBase（构造时不自动弹出）", box)
    btn = PushButton("打开自定义对话框", box)

    def _open():
        w = _CustomUrlBox(box.window())
        if w.exec():
            status.setText(f"输入 URL：{w.urlLineEdit.text()}")
        else:
            status.setText("已取消")

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "dialog_flyout/custom_message_box/demo.py")


def _build_color_dialog(item, parent):
    from qfluentwidgets import CaptionLabel, ColorDialog, PushButton

    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    status = CaptionLabel("当前颜色：#009faa（点击按钮打开 ColorDialog）", box)
    btn = PushButton("打开 ColorDialog", box)

    def _open():
        w = ColorDialog(Qt.cyan, "选择颜色", box.window())
        w.colorChanged.connect(lambda c: status.setText(f"当前颜色：{c.name()}"))
        w.exec()

    btn.clicked.connect(_open)
    lay.addWidget(btn, 0, Qt.AlignLeft)
    lay.addWidget(status)
    return _host(item, box, parent, "dialog_flyout/color_dialog/demo.py")


def _build_flyout(item, parent):
    from qfluentwidgets import Flyout, FlyoutAnimationType, FlyoutView, InfoBarIcon, PushButton

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    b1 = PushButton("简单 Flyout", box)
    b2 = PushButton("带图 FlyoutView", box)

    b1.clicked.connect(
        lambda: Flyout.create(
            icon=InfoBarIcon.SUCCESS,
            title="Lesson 3",
            content="Believe in the spin, just keep believing!",
            target=b1,
            parent=box.window(),
        )
    )

    def _show_complex():
        view = FlyoutView(
            title="Julius·Zeppeli",
            content="触网而起的网球会落到哪一侧，谁也无法知晓。",
            image=_load_qrc_pixmap(":/gallery/images/SBR.jpg", 240, 140),
        )
        act = PushButton("Action")
        act.setFixedWidth(120)
        view.addWidget(act, align=Qt.AlignRight)
        Flyout.make(view, b2, box.window(), FlyoutAnimationType.SLIDE_RIGHT)

    b2.clicked.connect(_show_complex)
    lay.addWidget(b1)
    lay.addWidget(b2)
    lay.addStretch(1)
    return _host(item, box, parent, "dialog_flyout/flyout/demo.py")


def _build_teaching_tip(item, parent):
    from qfluentwidgets import InfoBarIcon, PushButton, TeachingTip, TeachingTipTailPosition, TeachingTipView

    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    b1 = PushButton("简单 TeachingTip", box)
    b2 = PushButton("带图 TeachingTipView", box)

    b1.clicked.connect(
        lambda: TeachingTip.create(
            target=b1,
            icon=InfoBarIcon.SUCCESS,
            title="Lesson 4",
            content="With respect, let's advance towards a new stage of the spin.",
            isClosable=True,
            tailPosition=TeachingTipTailPosition.BOTTOM,
            duration=-1,
            parent=box.window(),
        )
    )

    def _show_complex():
        pos = TeachingTipTailPosition.LEFT_BOTTOM
        view = TeachingTipView(
            icon=None,
            title="Lesson 5",
            content="The shortest shortcut is to take a detour.",
            image=_load_qrc_pixmap(":/gallery/images/Gyro.jpg", 240, 140),
            isClosable=True,
            tailPosition=pos,
        )
        act = PushButton("Action")
        act.setFixedWidth(120)
        view.addWidget(act, align=Qt.AlignRight)
        tip = TeachingTip.make(view, b2, 3000, pos, box.window())
        view.closed.connect(tip.close)

    b2.clicked.connect(_show_complex)
    lay.addWidget(b1)
    lay.addWidget(b2)
    lay.addStretch(1)
    return _host(item, box, parent, "dialog_flyout/teaching_tip/demo.py")


EMBEDDED_BUILDERS: Dict[str, Callable[[Dict[str, object], Optional[QWidget]], QWidget]] = {
    # official-basic-input
    "official-basic-input/push-button": _build_push_button,
    "official-basic-input/tool-button": _build_tool_button,
    "official-basic-input/drop-down-button": _build_drop_down_button,
    "official-basic-input/split-button": _build_split_button,
    "official-basic-input/toggle-button": _build_toggle_button,
    "official-basic-input/hyperlink-button": _build_hyperlink_button,
    "official-basic-input/check-box": _build_check_box,
    "official-basic-input/radio-button": _build_radio_button,
    "official-basic-input/combo-box": _build_combo_box,
    "official-basic-input/editable-combo-box": _build_editable_combo_box,
    "official-basic-input/switch-button": _build_switch_button,
    "official-basic-input/slider": _build_slider,
    # official-date-time
    "official-date-time/calendar-picker": _build_calendar_picker,
    "official-date-time/fast-calendar-picker": _build_fast_calendar_picker,
    "official-date-time/date-picker": _build_date_picker,
    "official-date-time/zh-date-picker": _build_zh_date_picker,
    "official-date-time/time-picker": _build_time_picker,
    "official-date-time/am-time-picker": _build_am_time_picker,
    # official-text
    "official-text/line-edit": _build_line_edit,
    "official-text/search-line-edit": _build_search_line_edit,
    "official-text/password-line-edit": _build_password_line_edit,
    "official-text/spin-box": _build_spin_box,
    "official-text/double-spin-box": _build_double_spin_box,
    "official-text/date-edit": _build_date_edit,
    "official-text/time-edit": _build_time_edit,
    "official-text/date-time-edit": _build_date_time_edit,
    "official-text/text-edit": _build_text_edit,
    # official-layout
    "official-layout/flow-layout": _build_flow_layout,
    # official-scroll
    "official-scroll/scroll-area": _build_scroll_area,
    "official-scroll/smooth-scroll-area": _build_smooth_scroll_area,
    "official-scroll/single-direction-scroll-area": _build_single_direction_scroll_area,
    "official-scroll/pips-pager": _build_pips_pager,
    # official-view
    "official-view/list-widget": _build_list_widget,
    "official-view/table-widget": _build_table_widget,
    "official-view/tree-widget": _build_tree_widget,
    "official-view/horizontal-flip-view": _build_horizontal_flip_view,
    # official-navigation
    "official-navigation/breadcrumb-bar": _build_breadcrumb_bar,
    "official-navigation/pivot": _build_pivot,
    "official-navigation/segmented-widget": _build_segmented_widget,
    "official-navigation/segmented-toggle-tool-widget": _build_segmented_toggle_tool_widget,
    "official-navigation/tab-bar": _build_tab_bar,
    # official-menus
    "official-menus/round-menu": _build_round_menu,
    "official-menus/checkable-menu": _build_checkable_menu,
    "official-menus/command-bar": _build_command_bar_official,
    "official-menus/command-bar-view": _build_command_bar_view_official,
    # official-status-info
    "official-status-info/state-tool-tip": _build_state_tool_tip,
    "official-status-info/tool-tip-filter": _build_tool_tip_filter,
    "official-status-info/info-badge": _build_info_badge,
    "official-status-info/info-bar": _build_info_bar,
    "official-status-info/progress-bar": _build_progress_bar,
    "official-status-info/indeterminate-progress-bar": _build_indeterminate_progress_bar,
    "official-status-info/progress-ring": _build_progress_ring,
    "official-status-info/indeterminate-progress-ring": _build_indeterminate_progress_ring,
    # official-dialogs
    "official-dialogs/dialog": _build_dialog,
    "official-dialogs/message-box": _build_message_box,
    "official-dialogs/message-box-base": _build_message_box_base,
    "official-dialogs/color-dialog": _build_color_dialog,
    "official-dialogs/flyout": _build_flyout,
    "official-dialogs/teaching-tip": _build_teaching_tip,
}
