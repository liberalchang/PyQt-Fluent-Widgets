# coding:utf-8
"""Pure-Python split item specifications for all 17 official Liber Gallery demos.

This module MUST stay pure Python (no Qt, NumPy, Vispy, or WebEngine imports
at module level) so ``gallery_navigation.py``, CI checks, and docs scripts can
import it safely without instantiating any widgets.

Unsplit official demos (``official-icons`` and ``official-material``) are
intentionally omitted from ``SPECS`` and continue to use their original
factories with ``targetKey == ''``.
"""

from __future__ import annotations

from typing import Any, Dict, List


def _item(
    target_key: str,
    display_name: str,
    *,
    aliases: List[str],
    summary: str,
    module: str,
    import_path: str,
    signature: str,
    methods: str,
    signals: str,
    code: str,
    type_id: str | None = None,
    kind: str = "control",
    keywords: str = "",
    extra_dep: str = "",
) -> Dict[str, Any]:
    spec: Dict[str, Any] = {
        "targetKey": target_key,
        "displayName": display_name,
        "aliases": list(aliases),
        "kind": kind,
        "summary": summary,
        "module": module,
        "importPath": import_path,
        "signature": signature,
        "methods": methods,
        "signals": signals,
        "code": code.strip() + "\n",
    }
    if type_id is not None:
        spec["typeId"] = type_id
    if keywords:
        spec["keywords"] = keywords
    if extra_dep:
        spec["extraDep"] = extra_dep
    return spec


SPECS: Dict[str, List[Dict[str, Any]]] = {
    # ------------------------------------------------------------------
    # 1. official-basic-input (typeId: input)
    # ------------------------------------------------------------------
    "official-basic-input": [
        _item(
            "push-button",
            "PushButton",
            aliases=["按钮", "标准按钮", "PrimaryPushButton", "PillPushButton", "TransparentPushButton"],
            summary="官方推送按钮家族：标准 PushButton、强调色 PrimaryPushButton、透明 TransparentPushButton 与胶囊 PillPushButton。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import PushButton, PrimaryPushButton, TransparentPushButton, PillPushButton, FluentIcon",
            signature="PushButton(text, parent=None, icon=None)",
            methods="setText(text), setIcon(icon), setEnabled(bool)",
            signals="clicked(bool), pressed(), released()",
            keywords="button push primary pill transparent 按钮 强调 胶囊 透明",
            code="""from qfluentwidgets import PushButton, PrimaryPushButton, TransparentPushButton, PillPushButton, FluentIcon

btn = PushButton("标准按钮")
primary = PrimaryPushButton("强调按钮")
transparent = TransparentPushButton("透明按钮", icon=FluentIcon.BOOK_SHELF)
pill = PillPushButton("标签", icon=FluentIcon.TAG)
""",
        ),
        _item(
            "tool-button",
            "ToolButton",
            aliases=["工具按钮", "图标按钮", "PrimaryToolButton", "PillToolButton", "TransparentToolButton"],
            summary="官方图标工具按钮家族：ToolButton、PrimaryToolButton、TransparentToolButton 与 PillToolButton。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import ToolButton, PrimaryToolButton, TransparentToolButton, PillToolButton, FluentIcon",
            signature="ToolButton(icon, parent=None)",
            methods="setIcon(icon), setIconSize(QSize), setToolTip(text)",
            signals="clicked(bool), pressed(), released()",
            keywords="toolbutton icon button primary pill transparent 工具按钮 图标",
            code="""from PySide6.QtCore import QSize
from qfluentwidgets import ToolButton, PrimaryToolButton, TransparentToolButton, PillToolButton, FluentIcon

t1 = ToolButton(FluentIcon.SETTING)
t1.setIconSize(QSize(24, 24))
t2 = PrimaryToolButton(FluentIcon.BASKETBALL)
t3 = TransparentToolButton(FluentIcon.BOOK_SHELF)
t4 = PillToolButton(FluentIcon.TAG)
""",
        ),
        _item(
            "drop-down-button",
            "DropDownPushButton",
            aliases=["下拉按钮", "DropDownToolButton", "PrimaryDropDownPushButton", "TransparentDropDownPushButton"],
            summary="带下拉菜单的按钮家族：支持标准、强调色与透明样式的 DropDownPushButton / DropDownToolButton。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import DropDownPushButton, DropDownToolButton, RoundMenu, Action, FluentIcon",
            signature="DropDownPushButton(text, parent=None, icon=None)",
            methods="setMenu(menu), menu(), setText(text), setIcon(icon)",
            signals="clicked(bool)",
            keywords="dropdown button menu 下拉 菜单 按钮",
            code="""from qfluentwidgets import DropDownPushButton, RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.SEND, "发送"))
menu.addAction(Action(FluentIcon.SAVE, "保存"))

btn = DropDownPushButton("邮件", icon=FluentIcon.MAIL)
btn.setMenu(menu)
""",
        ),
        _item(
            "split-button",
            "SplitPushButton",
            aliases=["拆分按钮", "SplitToolButton", "PrimarySplitPushButton", "PrimarySplitToolButton"],
            summary="主操作与下拉选择分离的拆分按钮家族：SplitPushButton、SplitToolButton 与 Primary 变体。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import SplitPushButton, PrimarySplitPushButton, RoundMenu, Action, FluentIcon",
            signature="SplitPushButton(text, parent=None, icon=None)",
            methods="setFlyout(menu), setText(text), setIcon(icon)",
            signals="clicked(), dropDownClicked()",
            keywords="split button menu 拆分 按钮 下拉",
            code="""from qfluentwidgets import SplitPushButton, RoundMenu, Action, FluentIcon

btn = SplitPushButton("选择项目", icon=FluentIcon.BASKETBALL)
menu = RoundMenu(parent=btn)
menu.addAction(Action("选项 A", triggered=lambda: btn.setText("选项 A")))
menu.addAction(Action("选项 B", triggered=lambda: btn.setText("选项 B")))
btn.setFlyout(menu)
""",
        ),
        _item(
            "toggle-button",
            "ToggleButton",
            aliases=["切换按钮", "ToggleToolButton", "TransparentTogglePushButton", "TransparentToggleToolButton"],
            summary="可保持选中状态的切换按钮家族：ToggleButton、ToggleToolButton 及透明变体。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import ToggleButton, ToggleToolButton, TransparentTogglePushButton, FluentIcon",
            signature="ToggleButton(text, parent=None, icon=None)",
            methods="isChecked(), setChecked(bool), toggle()",
            signals="toggled(bool), clicked(bool)",
            keywords="toggle button checked 切换 选中 按钮",
            code="""from qfluentwidgets import ToggleButton, ToggleToolButton, FluentIcon

btn = ToggleButton("开始练习", icon=FluentIcon.BASKETBALL)
btn.toggled.connect(lambda checked: print("checked:", checked))
tool = ToggleToolButton(FluentIcon.BASKETBALL)
""",
        ),
        _item(
            "hyperlink-button",
            "HyperlinkButton",
            aliases=["超链接按钮", "链接按钮"],
            summary="点击跳转到指定 URI 的 Fluent 风格超链接按钮，支持图标与自定义点击事件。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import HyperlinkButton, FluentIcon",
            signature="HyperlinkButton(url, text, parent=None, icon=None)",
            methods="setUrl(url), getUrl(), setText(text)",
            signals="clicked(bool)",
            keywords="hyperlink link url button 超链接 链接 按钮",
            code="""from qfluentwidgets import HyperlinkButton, FluentIcon

btn = HyperlinkButton("https://qfluentwidgets.com", "访问文档", icon=FluentIcon.LINK)
""",
        ),
        _item(
            "check-box",
            "CheckBox",
            aliases=["复选框", "勾选框", "三态复选框"],
            summary="官方复选框控件，支持二态与三态（Unchecked / PartiallyChecked / Checked）切换。",
            module="qfluentwidgets.components.widgets.check_box",
            import_path="from qfluentwidgets import CheckBox",
            signature="CheckBox(text, parent=None)",
            methods="isChecked(), setChecked(bool), setTristate(bool), checkState(), setCheckState(state)",
            signals="stateChanged(int), toggled(bool)",
            keywords="checkbox check tristate 复选框 勾选 三态",
            code="""from qfluentwidgets import CheckBox

cb2 = CheckBox("二态复选框")
cb3 = CheckBox("三态复选框")
cb3.setTristate(True)
""",
        ),
        _item(
            "radio-button",
            "RadioButton",
            aliases=["单选框", "单选按钮"],
            summary="官方单选按钮控件，通常配合 QButtonGroup 实现一组互斥选项。",
            module="qfluentwidgets.components.widgets.button",
            import_path="from qfluentwidgets import RadioButton",
            signature="RadioButton(text, parent=None)",
            methods="isChecked(), setChecked(bool), setText(text)",
            signals="toggled(bool), clicked(bool)",
            keywords="radiobutton radio group 单选 单选框",
            code="""from PySide6.QtWidgets import QButtonGroup, QVBoxLayout, QWidget
from qfluentwidgets import RadioButton

host = QWidget()
lay = QVBoxLayout(host)
group = QButtonGroup(host)
for label in ("选项 A", "选项 B", "选项 C"):
    rb = RadioButton(label, host)
    group.addButton(rb)
    lay.addWidget(rb)
""",
        ),
        _item(
            "combo-box",
            "ComboBox",
            aliases=["下拉框", "选择框"],
            summary="遵循 Fluent 设计的下拉选择框，支持图标项、用户数据与弹层动画。",
            module="qfluentwidgets.components.widgets.combo_box",
            import_path="from qfluentwidgets import ComboBox",
            signature="ComboBox(parent=None)",
            methods="addItem(text, icon=None, userData=None), addItems(texts), currentIndex(), setCurrentIndex(i), currentText()",
            signals="currentIndexChanged(int), currentTextChanged(str)",
            keywords="combobox dropdown select 下拉框 选择",
            code="""from qfluentwidgets import ComboBox

combo = ComboBox()
combo.addItems(["标准模式", "高性能模式", "省电模式"])
combo.setCurrentIndex(0)
combo.currentTextChanged.connect(lambda t: print("selected:", t))
""",
        ),
        _item(
            "editable-combo-box",
            "EditableComboBox",
            aliases=["可编辑下拉框", "组合输入框"],
            summary="支持直接键入文本或从下拉列表选择的可编辑 ComboBox，内置清空按钮与占位提示。",
            module="qfluentwidgets.components.widgets.combo_box",
            import_path="from qfluentwidgets import EditableComboBox",
            signature="EditableComboBox(parent=None)",
            methods="addItems(texts), setPlaceholderText(text), setText(text), currentText()",
            signals="currentIndexChanged(int), currentTextChanged(str), textChanged(str)",
            keywords="editable combobox input select 可编辑 下拉框",
            code="""from qfluentwidgets import EditableComboBox

combo = EditableComboBox()
combo.addItems(["Star Platinum", "Crazy Diamond", "Gold Experience"])
combo.setPlaceholderText("选择或输入名称…")
""",
        ),
        _item(
            "switch-button",
            "SwitchButton",
            aliases=["开关", "开关按钮"],
            summary="Fluent 风格双态开关按钮，支持左右文本位置配置与状态切换回调。",
            module="qfluentwidgets.components.widgets.switch_button",
            import_path="from qfluentwidgets import SwitchButton",
            signature="SwitchButton(text='Off', parent=None, indicatorPos=IndicatorPosition.LEFT)",
            methods="isChecked(), setChecked(bool), setText(text), setOnText(text), setOffText(text)",
            signals="checkedChanged(bool)",
            keywords="switch toggle button 开关",
            code="""from qfluentwidgets import SwitchButton

sw = SwitchButton("关")
sw.checkedChanged.connect(lambda on: sw.setText("开" if on else "关"))
""",
        ),
        _item(
            "slider",
            "Slider",
            aliases=["滑块", "滑动条", "水平滑动条"],
            summary="遵循 Fluent 设计的标准滑动条控件，支持水平与垂直方向及范围、步长设置。",
            module="qfluentwidgets.components.widgets.slider",
            import_path="from qfluentwidgets import Slider",
            signature="Slider(orientation, parent=None)",
            methods="setRange(min, max), setValue(v), value(), setSingleStep(step)",
            signals="valueChanged(int), sliderPressed(), sliderReleased()",
            keywords="slider range horizontal vertical 滑块 滑动条",
            code="""from PySide6.QtCore import Qt
from qfluentwidgets import Slider

slider = Slider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(30)
slider.valueChanged.connect(lambda v: print("value:", v))
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 2. official-date-time (typeId: input)
    # ------------------------------------------------------------------
    "official-date-time": [
        _item(
            "calendar-picker",
            "CalendarPicker",
            aliases=["日历选择器", "日期日历"],
            summary="弹出日历视图的日期选择器，支持 ISO 与自定义日期格式切换。",
            module="qfluentwidgets.components.date_time.calendar_picker",
            import_path="from qfluentwidgets import CalendarPicker",
            signature="CalendarPicker(parent=None)",
            methods="getDate(), setDate(QDate), setDateFormat(fmt), getDateFormat(), setText(text)",
            signals="dateChanged(QDate)",
            keywords="calendar date picker 日历 日期 选择",
            code="""from PySide6.QtCore import Qt
from qfluentwidgets import CalendarPicker

picker = CalendarPicker()
picker.setDateFormat(Qt.ISODate)
picker.dateChanged.connect(lambda d: print("date:", d.toString(Qt.ISODate)))
""",
        ),
        _item(
            "fast-calendar-picker",
            "FastCalendarPicker",
            aliases=["快速日历选择器", "轻量日历"],
            summary="轻量高速渲染的日历选择器，适合需要频繁打开和切换的日期录入场景。",
            module="qfluentwidgets.components.date_time.calendar_picker",
            import_path="from qfluentwidgets import FastCalendarPicker",
            signature="FastCalendarPicker(parent=None)",
            methods="getDate(), setDate(QDate), setDateFormat(fmt)",
            signals="dateChanged(QDate)",
            keywords="fast calendar picker 快速 日历 日期",
            code="""from qfluentwidgets import FastCalendarPicker

picker = FastCalendarPicker()
picker.dateChanged.connect(lambda d: print("date:", d.toString()))
""",
        ),
        _item(
            "date-picker",
            "DatePicker",
            aliases=["日期选择器", "滚轮日期"],
            summary="Fluent 滚轮式年月日日期选择器，支持列格式与月份紧凑模式配置。",
            module="qfluentwidgets.components.date_time.date_picker",
            import_path="from qfluentwidgets import DatePicker",
            signature="DatePicker(parent=None, format=DatePicker.MM_DD_YYYY, isMonthTight=True)",
            methods="getDate(), setDate(QDate), setDateFormat(fmt)",
            signals="dateChanged(QDate)",
            keywords="date picker wheel 日期 选择器 滚轮",
            code="""from qfluentwidgets import DatePicker

picker = DatePicker()
picker.dateChanged.connect(lambda d: print("date:", d.toString()))
""",
        ),
        _item(
            "zh-date-picker",
            "ZhDatePicker",
            aliases=["中文日期选择器", "年月日选择器"],
            summary="面向中文环境的年月日顺序滚轮日期选择器。",
            module="qfluentwidgets.components.date_time.date_picker",
            import_path="from qfluentwidgets import ZhDatePicker",
            signature="ZhDatePicker(parent=None)",
            methods="getDate(), setDate(QDate)",
            signals="dateChanged(QDate)",
            keywords="zh date picker 中文 日期 选择器",
            code="""from qfluentwidgets import ZhDatePicker

picker = ZhDatePicker()
picker.dateChanged.connect(lambda d: print("date:", d.toString()))
""",
        ),
        _item(
            "time-picker",
            "TimePicker",
            aliases=["时间选择器", "24小时时间选择器"],
            summary="24 小时制滚轮时间选择器，可通过 showSeconds=True 显示秒列。",
            module="qfluentwidgets.components.date_time.time_picker",
            import_path="from qfluentwidgets import TimePicker",
            signature="TimePicker(parent=None, showSeconds=False)",
            methods="getTime(), setTime(QTime), setSecondVisible(bool)",
            signals="timeChanged(QTime)",
            keywords="time picker 24h seconds 时间 选择器 秒",
            code="""from qfluentwidgets import TimePicker

picker = TimePicker(showSeconds=True)
picker.timeChanged.connect(lambda t: print("time:", t.toString()))
""",
        ),
        _item(
            "am-time-picker",
            "AMTimePicker",
            aliases=["12小时时间选择器", "上午下午时间选择器"],
            summary="12 小时制（AM/PM）滚轮时间选择器，支持可选秒列。",
            module="qfluentwidgets.components.date_time.time_picker",
            import_path="from qfluentwidgets import AMTimePicker",
            signature="AMTimePicker(parent=None, showSeconds=False)",
            methods="getTime(), setTime(QTime), setSecondVisible(bool)",
            signals="timeChanged(QTime)",
            keywords="am pm time picker 12h 上午 下午 时间",
            code="""from qfluentwidgets import AMTimePicker

picker = AMTimePicker()
picker.timeChanged.connect(lambda t: print("time:", t.toString()))
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 3. official-text (typeId: input)
    # ------------------------------------------------------------------
    "official-text": [
        _item(
            "line-edit",
            "LineEdit",
            aliases=["单行输入框", "文本框"],
            summary="遵循 Fluent 设计的单行文本输入框，支持清空按钮、占位文本与上下文菜单。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import LineEdit",
            signature="LineEdit(parent=None)",
            methods="text(), setText(s), setPlaceholderText(s), setClearButtonEnabled(bool), setCompleter(c)",
            signals="textChanged(str), editingFinished(), returnPressed()",
            keywords="lineedit text input 单行 输入框 文本",
            code="""from qfluentwidgets import LineEdit

edit = LineEdit()
edit.setPlaceholderText("请输入内容…")
edit.setClearButtonEnabled(True)
edit.textChanged.connect(lambda t: print("text:", t))
""",
        ),
        _item(
            "search-line-edit",
            "SearchLineEdit",
            aliases=["搜索输入框", "搜索框"],
            summary="带搜索按钮与清空信号的 Fluent 搜索输入框，可配合 QCompleter 自动补全。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import SearchLineEdit",
            signature="SearchLineEdit(parent=None)",
            methods="search(), clear(), setPlaceholderText(s), setClearButtonEnabled(bool), setCompleter(c)",
            signals="searchSignal(str), clearSignal(), textChanged(str)",
            keywords="search lineedit completer 搜索 输入框 补全",
            code="""from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter
from qfluentwidgets import SearchLineEdit

edit = SearchLineEdit()
edit.setPlaceholderText("搜索关键词…")
edit.setClearButtonEnabled(True)
completer = QCompleter(["Alpha", "Beta", "Gamma"], edit)
completer.setCaseSensitivity(Qt.CaseInsensitive)
edit.setCompleter(completer)
edit.searchSignal.connect(lambda q: print("search:", q))
""",
        ),
        _item(
            "password-line-edit",
            "PasswordLineEdit",
            aliases=["密码输入框", "口令框"],
            summary="带显隐切换按钮的 Fluent 密码输入框。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import PasswordLineEdit",
            signature="PasswordLineEdit(parent=None)",
            methods="text(), setText(s), setPlaceholderText(s), setPasswordVisible(bool), isPasswordVisible()",
            signals="textChanged(str), editingFinished()",
            keywords="password lineedit secret 密码 输入框",
            code="""from qfluentwidgets import PasswordLineEdit

edit = PasswordLineEdit()
edit.setPlaceholderText("请输入密码")
edit.textChanged.connect(lambda t: print("len:", len(t)))
""",
        ),
        _item(
            "spin-box",
            "SpinBox",
            aliases=["整数微调框", "数字步进框"],
            summary="Fluent 整数微调输入框，内置紧凑或展开式上下步进按钮。",
            module="qfluentwidgets.components.widgets.spin_box",
            import_path="from qfluentwidgets import SpinBox",
            signature="SpinBox(parent=None)",
            methods="value(), setValue(v), setRange(lo, hi), setSingleStep(step), setAccelerated(bool)",
            signals="valueChanged(int), textChanged(str)",
            keywords="spinbox int number 整数 微调 步进",
            code="""from qfluentwidgets import SpinBox

spin = SpinBox()
spin.setRange(0, 100)
spin.setValue(10)
spin.valueChanged.connect(lambda v: print("value:", v))
""",
        ),
        _item(
            "double-spin-box",
            "DoubleSpinBox",
            aliases=["浮点微调框", "小数步进框"],
            summary="Fluent 浮点数微调输入框，支持小数位数、步长与前后缀配置。",
            module="qfluentwidgets.components.widgets.spin_box",
            import_path="from qfluentwidgets import DoubleSpinBox",
            signature="DoubleSpinBox(parent=None)",
            methods="value(), setValue(v), setRange(lo, hi), setDecimals(n), setSingleStep(step)",
            signals="valueChanged(float), textChanged(str)",
            keywords="doublespinbox float decimal 浮点 小数 微调",
            code="""from qfluentwidgets import DoubleSpinBox

spin = DoubleSpinBox()
spin.setRange(0.0, 10.0)
spin.setDecimals(2)
spin.setSingleStep(0.25)
spin.setValue(3.5)
""",
        ),
        _item(
            "date-edit",
            "DateEdit",
            aliases=["日期编辑框", "日期微调框"],
            summary="带步进按钮的 Fluent 日期编辑输入框，支持键盘微调年月日。",
            module="qfluentwidgets.components.widgets.spin_box",
            import_path="from qfluentwidgets import DateEdit",
            signature="DateEdit(parent=None)",
            methods="date(), setDate(QDate), setDisplayFormat(fmt), setCalendarPopup(bool)",
            signals="dateChanged(QDate)",
            keywords="dateedit date input 日期 编辑框",
            code="""from PySide6.QtCore import QDate
from qfluentwidgets import DateEdit

edit = DateEdit()
edit.setDate(QDate.currentDate())
edit.dateChanged.connect(lambda d: print("date:", d.toString()))
""",
        ),
        _item(
            "time-edit",
            "TimeEdit",
            aliases=["时间编辑框", "时间微调框"],
            summary="带步进按钮的 Fluent 时间编辑输入框，支持时分秒微调。",
            module="qfluentwidgets.components.widgets.spin_box",
            import_path="from qfluentwidgets import TimeEdit",
            signature="TimeEdit(parent=None)",
            methods="time(), setTime(QTime), setDisplayFormat(fmt)",
            signals="timeChanged(QTime)",
            keywords="timeedit time input 时间 编辑框",
            code="""from PySide6.QtCore import QTime
from qfluentwidgets import TimeEdit

edit = TimeEdit()
edit.setTime(QTime.currentTime())
edit.timeChanged.connect(lambda t: print("time:", t.toString()))
""",
        ),
        _item(
            "date-time-edit",
            "DateTimeEdit",
            aliases=["日期时间编辑框", "复合时间输入框"],
            summary="带步进按钮的 Fluent 日期时间联合编辑输入框。",
            module="qfluentwidgets.components.widgets.spin_box",
            import_path="from qfluentwidgets import DateTimeEdit",
            signature="DateTimeEdit(parent=None)",
            methods="dateTime(), setDateTime(QDateTime), setDisplayFormat(fmt)",
            signals="dateTimeChanged(QDateTime)",
            keywords="datetimeedit datetime input 日期时间 编辑框",
            code="""from PySide6.QtCore import QDateTime
from qfluentwidgets import DateTimeEdit

edit = DateTimeEdit()
edit.setDateTime(QDateTime.currentDateTime())
edit.dateTimeChanged.connect(lambda dt: print("datetime:", dt.toString()))
""",
        ),
        _item(
            "text-edit",
            "TextEdit",
            aliases=["多行富文本编辑框", "富文本编辑器"],
            summary="Fluent 多行富文本编辑框，支持 Markdown 与 HTML 内容渲染编辑。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import TextEdit",
            signature="TextEdit(parent=None)",
            methods="toPlainText(), setPlainText(s), setMarkdown(md), setHtml(html), setPlaceholderText(s)",
            signals="textChanged()",
            keywords="textedit markdown multiline 富文本 多行 编辑框",
            code="""from qfluentwidgets import TextEdit

edit = TextEdit()
edit.setMarkdown("## Steel Ball Run\\n* Johnny Joestar\\n* Gyro Zeppeli")
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 4. official-layout (typeId: layout)
    # ------------------------------------------------------------------
    "official-layout": [
        _item(
            "flow-layout",
            "FlowLayout",
            aliases=["流式布局", "自动换行布局"],
            summary="官方流式换行布局，按容器宽度自动排布子控件，支持可选缓动动画（needAni=True）。",
            module="qfluentwidgets.components.layout.flow_layout",
            import_path="from qfluentwidgets import FlowLayout, PushButton",
            signature="FlowLayout(parent=None, needAni=False, isTight=False)",
            methods="addWidget(w), setHorizontalSpacing(s), setVerticalSpacing(s), setAnimation(duration, ease)",
            signals="继承 QLayout",
            keywords="flowlayout flow wrap layout 流式 换行 布局 动画",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import FlowLayout, PushButton

host = QWidget()
layout = FlowLayout(host, needAni=True)
layout.setHorizontalSpacing(10)
layout.setVerticalSpacing(12)
for label in ("Star Platinum", "Silver Chariot", "Crazy Diamond", "Gold Experience"):
    layout.addWidget(PushButton(label, host))
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 5. official-scroll (typeId: layout)
    # ------------------------------------------------------------------
    "official-scroll": [
        _item(
            "scroll-area",
            "ScrollArea",
            aliases=["滚动区域", "Fluent滚动区"],
            summary="带 Fluent 平滑滚动条的通用滚动容器。",
            module="qfluentwidgets.components.widgets.scroll_area",
            import_path="from qfluentwidgets import ScrollArea",
            signature="ScrollArea(parent=None)",
            methods="setWidget(w), setWidgetResizable(bool), enableTransparentBackground(), setSmoothMode(mode, orientation)",
            signals="继承 QScrollArea",
            keywords="scrollarea scroll 滚动 区域",
            code="""from qfluentwidgets import ScrollArea, BodyLabel

area = ScrollArea()
area.setWidgetResizable(True)
area.setWidget(BodyLabel("可滚动内容区域"))
""",
        ),
        _item(
            "smooth-scroll-area",
            "SmoothScrollArea",
            aliases=["平滑滚动区域", "动画滚动区"],
            summary="基于动画插值实现阻尼平滑滚动体验的滚动容器。",
            module="qfluentwidgets.components.widgets.scroll_area",
            import_path="from qfluentwidgets import SmoothScrollArea",
            signature="SmoothScrollArea(parent=None)",
            methods="setWidget(w), setScrollAnimation(orient, duration, easing), enableTransparentBackground()",
            signals="继承 QScrollArea",
            keywords="smoothscrollarea smooth scroll 平滑 滚动 动画",
            code="""from qfluentwidgets import SmoothScrollArea, BodyLabel

area = SmoothScrollArea()
area.setWidgetResizable(True)
area.setWidget(BodyLabel("平滑滚动内容"))
""",
        ),
        _item(
            "single-direction-scroll-area",
            "SingleDirectionScrollArea",
            aliases=["单向滚动区域", "水平滚动区"],
            summary="锁定水平或垂直单一滚动方向的 Fluent 滚动容器。",
            module="qfluentwidgets.components.widgets.scroll_area",
            import_path="from qfluentwidgets import SingleDirectionScrollArea",
            signature="SingleDirectionScrollArea(parent=None, orient=Qt.Vertical)",
            methods="setWidget(w), setSmoothMode(mode), enableTransparentBackground()",
            signals="继承 QScrollArea",
            keywords="singledirectionscrollarea horizontal vertical scroll 单向 水平 滚动",
            code="""from PySide6.QtCore import Qt
from qfluentwidgets import SingleDirectionScrollArea, BodyLabel

area = SingleDirectionScrollArea(orient=Qt.Horizontal)
area.setWidget(BodyLabel("水平单向滚动示例"))
""",
        ),
        _item(
            "pips-pager",
            "HorizontalPipsPager",
            aliases=["分页指示器", "PipsPager", "VerticalPipsPager", "圆点分页"],
            summary="圆点式分页导航控件，同时提供 HorizontalPipsPager 与 VerticalPipsPager 水平/垂直示例。",
            module="qfluentwidgets.components.widgets.pips_pager",
            import_path="from qfluentwidgets import HorizontalPipsPager, VerticalPipsPager, PipsScrollButtonDisplayMode",
            signature="HorizontalPipsPager(parent=None)",
            methods="setPageNumber(n), setCurrentIndex(i), currentIndex(), setPreviousButtonDisplayMode(mode), setNextButtonDisplayMode(mode)",
            signals="currentIndexChanged(int)",
            keywords="pipspager horizontal vertical pager 分页 圆点 指示器",
            code="""from qfluentwidgets import HorizontalPipsPager, PipsScrollButtonDisplayMode

pager = HorizontalPipsPager()
pager.setPageNumber(12)
pager.setPreviousButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
pager.setNextButtonDisplayMode(PipsScrollButtonDisplayMode.ALWAYS)
pager.currentIndexChanged.connect(lambda idx: print("page:", idx))
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 6. official-settings (typeId: cards)
    # ------------------------------------------------------------------
    "official-settings": [
        _item(
            "switch-setting-card",
            "SwitchSettingCard",
            aliases=["开关设置卡片", "布尔设置项"],
            summary="内置开关按钮的设置卡片，绑定内存 ConfigItem（不写盘）即可双向联动。",
            module="qfluentwidgets.components.settings.setting_card",
            import_path="from qfluentwidgets import SwitchSettingCard, ConfigItem, BoolValidator, FluentIcon",
            signature="SwitchSettingCard(icon, title, content=None, configItem=None, parent=None)",
            methods="setValue(bool), isChecked(), setChecked(bool)",
            signals="checkedChanged(bool)",
            keywords="setting card switch bool 设置 卡片 开关",
            code="""from qfluentwidgets import SwitchSettingCard, ConfigItem, BoolValidator, FluentIcon

item = ConfigItem("Demo", "AutoSave", True, BoolValidator())
card = SwitchSettingCard(FluentIcon.SAVE, "自动保存", "示例开关设置项", item)
card.checkedChanged.connect(lambda on: print("auto save:", on))
""",
        ),
        _item(
            "combo-box-setting-card",
            "ComboBoxSettingCard",
            aliases=["下拉设置卡片", "选项下拉卡片"],
            summary="右侧提供下拉选择框的设置卡片，绑定内存 OptionsConfigItem。",
            module="qfluentwidgets.components.settings.setting_card",
            import_path="from qfluentwidgets import ComboBoxSettingCard, OptionsConfigItem, OptionsValidator, FluentIcon",
            signature="ComboBoxSettingCard(configItem, icon, title, content=None, texts=None, parent=None)",
            methods="setValue(value)",
            signals="继承 SettingCard（值变化经 configItem.valueChanged 发出）",
            keywords="setting card combobox options 设置 卡片 下拉",
            code="""from qfluentwidgets import ComboBoxSettingCard, OptionsConfigItem, OptionsValidator, FluentIcon

item = OptionsConfigItem("Demo", "Mode", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
card = ComboBoxSettingCard(item, FluentIcon.LAYOUT, "显示密度", "示例下拉选项", ["紧凑", "标准", "宽松"])
""",
        ),
        _item(
            "range-setting-card",
            "RangeSettingCard",
            aliases=["范围设置卡片", "滑块设置项"],
            summary="带数值显示与滑动条的范围设置卡片，绑定内存 RangeConfigItem。",
            module="qfluentwidgets.components.settings.setting_card",
            import_path="from qfluentwidgets import RangeSettingCard, RangeConfigItem, RangeValidator, FluentIcon",
            signature="RangeSettingCard(configItem, icon, title, content=None, parent=None)",
            methods="setValue(v)",
            signals="valueChanged(int)",
            keywords="setting card range slider 设置 卡片 范围 滑块",
            code="""from qfluentwidgets import RangeSettingCard, RangeConfigItem, RangeValidator, FluentIcon

item = RangeConfigItem("Demo", "Blur", 15, RangeValidator(0, 40))
card = RangeSettingCard(item, FluentIcon.BRIGHTNESS, "模糊半径", "示例滑动条范围设置")
card.valueChanged.connect(lambda v: print("blur:", v))
""",
        ),
        _item(
            "color-setting-card",
            "ColorSettingCard",
            aliases=["颜色设置卡片", "主题色卡片"],
            summary="可展开色板并支持自定义取色对话框的颜色设置卡片（内存配置不写盘）。",
            module="qfluentwidgets.components.settings.setting_card",
            import_path="from qfluentwidgets import ColorSettingCard, ColorConfigItem, FluentIcon",
            signature="ColorSettingCard(configItem, icon, title, content=None, parent=None, enableAlpha=False)",
            methods="setValue(QColor)",
            signals="colorChanged(QColor)",
            keywords="setting card color palette 设置 卡片 颜色",
            code="""from qfluentwidgets import ColorSettingCard, ColorConfigItem, FluentIcon

item = ColorConfigItem("Demo", "Accent", "#009faa")
card = ColorSettingCard(item, FluentIcon.PALETTE, "强调色", "示例颜色设置项")
card.colorChanged.connect(lambda c: print("color:", c.name()))
""",
        ),
        _item(
            "push-setting-card",
            "PushSettingCard",
            aliases=["按钮设置卡片", "动作设置项"],
            summary="右侧放置操作按钮的设置卡片，适合检查更新、打开目录或触发操作。",
            module="qfluentwidgets.components.settings.setting_card",
            import_path="from qfluentwidgets import PushSettingCard, FluentIcon",
            signature="PushSettingCard(text, icon, title, content=None, parent=None)",
            methods="setTitle(t), setContent(c)",
            signals="clicked()",
            keywords="setting card push button 设置 卡片 按钮",
            code="""from qfluentwidgets import PushSettingCard, FluentIcon

card = PushSettingCard("检查更新", FluentIcon.UPDATE, "软件版本", "当前为本地演示模式")
card.clicked.connect(lambda: print("check update"))
""",
        ),
        _item(
            "options-setting-card",
            "OptionsSettingCard",
            aliases=["单选组设置卡片", "可展开单选设置"],
            summary="可展开的单选按钮组设置卡片，适合枚举型配置项。",
            module="qfluentwidgets.components.settings.options_setting_card",
            import_path="from qfluentwidgets import OptionsSettingCard, OptionsConfigItem, OptionsValidator, FluentIcon",
            signature="OptionsSettingCard(configItem, icon, title, content=None, texts=None, parent=None)",
            methods="setValue(value)",
            signals="optionChanged(ConfigItem)",
            keywords="setting card options radio 设置 卡片 单选",
            code="""from qfluentwidgets import OptionsSettingCard, OptionsConfigItem, OptionsValidator, FluentIcon

item = OptionsConfigItem("Demo", "Mode", "Standard", OptionsValidator(["Compact", "Standard", "Comfort"]))
card = OptionsSettingCard(item, FluentIcon.SETTING, "界面密度", "示例单选组设置", ["紧凑", "标准", "宽松"])
""",
        ),
        _item(
            "setting-card-group",
            "SettingCardGroup",
            aliases=["设置卡片分组", "设置组"],
            summary="将多个 SettingCard 按主题归类排列的容器组件，统一标题与卡片间距。",
            module="qfluentwidgets.components.settings.setting_card_group",
            import_path="from qfluentwidgets import SettingCardGroup, SwitchSettingCard, PushSettingCard, ConfigItem, BoolValidator, FluentIcon",
            signature="SettingCardGroup(title, parent=None)",
            methods="addSettingCard(card), addSettingCards(cards), adjustSize()",
            signals="继承 QWidget",
            keywords="setting card group container 设置 卡片 分组",
            code="""from qfluentwidgets import SettingCardGroup, SwitchSettingCard, PushSettingCard, ConfigItem, BoolValidator, FluentIcon

item = ConfigItem("Demo", "AutoSave", True, BoolValidator())
group = SettingCardGroup("常规")
group.addSettingCard(SwitchSettingCard(FluentIcon.SAVE, "自动保存", "启用定时保存", item, group))
group.addSettingCard(PushSettingCard("立即检查", FluentIcon.UPDATE, "版本更新", "演示分组内多张卡片", group))
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 7. official-view (typeId: data)
    # ------------------------------------------------------------------
    "official-view": [
        _item(
            "list-widget",
            "ListWidget",
            aliases=["列表视图", "ListView", "列表控件"],
            summary="Fluent 风格列表控件，支持悬停高亮、选中指示与平滑滚动。",
            module="qfluentwidgets.components.widgets.list_view",
            import_path="from qfluentwidgets import ListWidget",
            signature="ListWidget(parent=None)",
            methods="addItem(item), addItems(labels), setSelectRightClickedRow(bool), currentRow()",
            signals="itemClicked(QListWidgetItem), currentRowChanged(int)",
            keywords="listwidget listview list 列表 视图",
            code="""from PySide6.QtWidgets import QListWidgetItem
from qfluentwidgets import ListWidget

lw = ListWidget()
for name in ("Star Platinum", "Hierophant Green", "Silver Chariot", "Crazy Diamond"):
    lw.addItem(QListWidgetItem(name))
""",
        ),
        _item(
            "table-widget",
            "TableWidget",
            aliases=["表格视图", "TableView", "表格控件"],
            summary="Fluent 风格表格控件，支持圆角边框、行悬停高亮与自定义选择指示。",
            module="qfluentwidgets.components.widgets.table_view",
            import_path="from qfluentwidgets import TableWidget",
            signature="TableWidget(parent=None)",
            methods="setRowCount(r), setColumnCount(c), setHorizontalHeaderLabels(labels), setBorderRadius(r), setBorderVisible(bool)",
            signals="cellClicked(int, int), itemSelectionChanged()",
            keywords="tablewidget tableview table 表格 视图",
            code="""from PySide6.QtWidgets import QTableWidgetItem
from qfluentwidgets import TableWidget

table = TableWidget()
table.setBorderRadius(8)
table.setBorderVisible(True)
table.setColumnCount(3)
table.setRowCount(2)
table.setHorizontalHeaderLabels(["曲名", "歌手", "年份"])
table.setItem(0, 0, QTableWidgetItem("爱你"))
table.setItem(0, 1, QTableWidgetItem("王心凌"))
table.setItem(0, 2, QTableWidgetItem("2004"))
""",
        ),
        _item(
            "tree-widget",
            "TreeWidget",
            aliases=["树形视图", "TreeView", "树控件"],
            summary="Fluent 风格树形控件，支持层级展开、多选复选框与圆角选中指示。",
            module="qfluentwidgets.components.widgets.tree_view",
            import_path="from qfluentwidgets import TreeWidget",
            signature="TreeWidget(parent=None)",
            methods="addTopLevelItem(item), expandAll(), setHeaderHidden(bool), setBorderVisible(bool)",
            signals="itemClicked(QTreeWidgetItem, int), itemChanged(QTreeWidgetItem, int)",
            keywords="treewidget treeview tree 树形 视图 层级",
            code="""from PySide6.QtWidgets import QTreeWidgetItem
from qfluentwidgets import TreeWidget

tree = TreeWidget()
tree.setHeaderHidden(True)
root = QTreeWidgetItem(["JoJo 1 - Phantom Blood"])
root.addChildren([QTreeWidgetItem(["Jonathan Joestar"]), QTreeWidgetItem(["Dio Brando"])])
tree.addTopLevelItem(root)
tree.expandAll()
""",
        ),
        _item(
            "horizontal-flip-view",
            "HorizontalFlipView",
            aliases=["轮播视图", "FlipView", "翻页视图"],
            summary="Fluent 水平翻页轮播视图，支持图片切换、指示点与前后导航按钮。",
            module="qfluentwidgets.components.widgets.flip_view",
            import_path="from qfluentwidgets import HorizontalFlipView",
            signature="HorizontalFlipView(parent=None)",
            methods="addImage(img), addImages(imgs), setCurrentIndex(i), setItemSize(QSize), setBorderRadius(r)",
            signals="currentIndexChanged(int)",
            keywords="flipview horizontalflipview carousel 轮播 翻页 视图 图片",
            code="""from qfluentwidgets import HorizontalFlipView

flip = HorizontalFlipView()
flip.addImages([
    ":/gallery/images/Shoko1.jpg",
    ":/gallery/images/Shoko2.jpg",
])
flip.setBorderRadius(8)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 8. official-navigation (typeId: navigation)
    # ------------------------------------------------------------------
    "official-navigation": [
        _item(
            "breadcrumb-bar",
            "BreadcrumbBar",
            aliases=["面包屑导航", "路径导航栏"],
            summary="Fluent 面包屑路径导航栏，空间不足时自动折叠前序节点并提供下拉菜单。",
            module="qfluentwidgets.components.navigation.breadcrumb",
            import_path="from qfluentwidgets import BreadcrumbBar",
            signature="BreadcrumbBar(parent=None)",
            methods="addItem(routeKey, text), setCurrentItem(routeKey), popItem(), clear()",
            signals="currentItemChanged(str)",
            keywords="breadcrumb navigation path 面包屑 导航 路径",
            code="""from qfluentwidgets import BreadcrumbBar

bar = BreadcrumbBar()
for seg in ("首页", "文档", "示例项目", "控件"):
    bar.addItem(seg, seg)
bar.currentItemChanged.connect(lambda key: print("crumb:", key))
""",
        ),
        _item(
            "pivot",
            "Pivot",
            aliases=["枢轴导航", "切换标签栏"],
            summary="带底部强调指示条的水平 Pivot 导航栏，常与 QStackedWidget 联动。",
            module="qfluentwidgets.components.navigation.pivot",
            import_path="from qfluentwidgets import Pivot",
            signature="Pivot(parent=None)",
            methods="addItem(routeKey, text, onClick=None, icon=None), setCurrentItem(routeKey), currentItem()",
            signals="currentItemChanged(str)",
            keywords="pivot navigation tab 枢轴 导航 标签",
            code="""from qfluentwidgets import Pivot

pivot = Pivot()
pivot.addItem("song", "歌曲")
pivot.addItem("album", "专辑")
pivot.addItem("artist", "歌手")
pivot.setCurrentItem("song")
""",
        ),
        _item(
            "segmented-widget",
            "SegmentedWidget",
            aliases=["分段控件", "分段导航"],
            summary="带卡片背景与滑动指示条的 Fluent 分段选择控件。",
            module="qfluentwidgets.components.navigation.segmented_widget",
            import_path="from qfluentwidgets import SegmentedWidget",
            signature="SegmentedWidget(parent=None)",
            methods="addItem(routeKey, text, onClick=None, icon=None), setCurrentItem(routeKey)",
            signals="currentItemChanged(str)",
            keywords="segmented control navigation 分段 控件 导航",
            code="""from qfluentwidgets import SegmentedWidget

seg = SegmentedWidget()
seg.addItem("song", "歌曲")
seg.addItem("album", "专辑")
seg.addItem("artist", "歌手")
seg.setCurrentItem("song")
""",
        ),
        _item(
            "segmented-toggle-tool-widget",
            "SegmentedToggleToolWidget",
            aliases=["分段图标切换", "图标分段控件"],
            summary="仅展示图标的分段切换工具栏控件，适合视图模式或对齐方式切换。",
            module="qfluentwidgets.components.navigation.segmented_widget",
            import_path="from qfluentwidgets import SegmentedToggleToolWidget, FluentIcon",
            signature="SegmentedToggleToolWidget(parent=None)",
            methods="addItem(routeKey, icon, onClick=None), setCurrentItem(routeKey)",
            signals="currentItemChanged(str)",
            keywords="segmented toggle tool icon 分段 图标 切换",
            code="""from qfluentwidgets import SegmentedToggleToolWidget, FluentIcon

w = SegmentedToggleToolWidget()
w.addItem("k1", FluentIcon.TRANSPARENT)
w.addItem("k2", FluentIcon.CHECKBOX)
w.addItem("k3", FluentIcon.CONSTRACT)
w.setCurrentItem("k1")
""",
        ),
        _item(
            "tab-bar",
            "TabBar",
            aliases=["选项卡栏", "标签页栏"],
            summary="支持新增、关闭、拖拽排序、滚动与阴影开关的 Fluent 选项卡栏。",
            module="qfluentwidgets.components.widgets.tab_view",
            import_path="from qfluentwidgets import TabBar, TabCloseButtonDisplayMode",
            signature="TabBar(parent=None)",
            methods="addTab(routeKey, text, icon=None, onClick=None), removeTab(idx), setMovable(bool), setScrollable(bool), setTabShadowEnabled(bool), setCloseButtonDisplayMode(mode)",
            signals="currentChanged(int), tabAddRequested(), tabCloseRequested(int)",
            keywords="tabbar tab view 选项卡 标签页",
            code="""from qfluentwidgets import TabBar, TabCloseButtonDisplayMode, FluentIcon

tab = TabBar()
tab.setMovable(True)
tab.setCloseButtonDisplayMode(TabCloseButtonDisplayMode.ON_HOVER)
tab.addTab("home", "首页", icon=FluentIcon.HOME)
tab.addTab("docs", "文档", icon=FluentIcon.DOCUMENT)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 9. official-menus (typeId: command)
    # ------------------------------------------------------------------
    "official-menus": [
        _item(
            "round-menu",
            "RoundMenu",
            aliases=["圆角菜单", "上下文菜单", "自定义菜单项"],
            summary="官方圆角弹出菜单，支持子菜单、分隔线与自定义控件项（按钮触发，不自动弹出）。",
            module="qfluentwidgets.components.widgets.menu",
            import_path="from qfluentwidgets import RoundMenu, Action, FluentIcon",
            signature="RoundMenu(title='', parent=None)",
            methods="addAction(action), addMenu(submenu), addSeparator(), addWidget(widget, selectable=True), exec(pos, ani=True)",
            signals="closedSignal()",
            keywords="roundmenu menu context submenu 圆角 菜单 上下文",
            code="""from qfluentwidgets import RoundMenu, Action, FluentIcon

menu = RoundMenu()
menu.addAction(Action(FluentIcon.COPY, "复制"))
menu.addAction(Action(FluentIcon.CUT, "剪切"))
menu.addSeparator()
menu.addAction(Action(FluentIcon.PASTE, "粘贴"))
""",
        ),
        _item(
            "checkable-menu",
            "CheckableMenu",
            aliases=["可勾选菜单", "单选菜单"],
            summary="支持复选或单选指示器（MenuIndicatorType.CHECK / RADIO）的可勾选弹出菜单。",
            module="qfluentwidgets.components.widgets.menu",
            import_path="from qfluentwidgets import CheckableMenu, MenuIndicatorType, Action, FluentIcon",
            signature="CheckableMenu(title='', parent=None, indicatorType=MenuIndicatorType.CHECK)",
            methods="addAction(action), addActions(actions), addSeparator(), exec(pos, ani=True)",
            signals="closedSignal()",
            keywords="checkablemenu radio check menu 可勾选 单选 菜单",
            code="""from PySide6.QtGui import QActionGroup
from qfluentwidgets import CheckableMenu, MenuIndicatorType, Action, FluentIcon

menu = CheckableMenu(indicatorType=MenuIndicatorType.RADIO)
a1 = Action(FluentIcon.CALENDAR, "按日期", checkable=True)
a2 = Action(FluentIcon.FONT, "按名称", checkable=True)
group = QActionGroup(menu)
group.addAction(a1)
group.addAction(a2)
a1.setChecked(True)
menu.addActions([a1, a2])
""",
        ),
        _item(
            "command-bar",
            "CommandBar",
            aliases=["命令栏", "官方命令栏", "工具栏"],
            summary="官方 CommandBar 演示：支持图标与文字混排、自定义下拉按钮及溢出隐藏动作。",
            module="qfluentwidgets.components.widgets.command_bar",
            import_path="from qfluentwidgets import CommandBar, Action, FluentIcon",
            signature="CommandBar(parent=None)",
            methods="addAction(action), addActions(actions), addSeparator(), addWidget(widget), addHiddenAction(action)",
            signals="通过 Action.triggered 触发",
            keywords="commandbar toolbar overflow 命令栏 工具栏 官方",
            code="""from PySide6.QtCore import Qt
from qfluentwidgets import CommandBar, Action, FluentIcon

bar = CommandBar()
bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
bar.addActions([
    Action(FluentIcon.ADD, "新建"),
    Action(FluentIcon.ROTATE, "旋转"),
    Action(FluentIcon.ZOOM_IN, "放大"),
])
bar.addSeparator()
bar.addHiddenAction(Action(FluentIcon.SETTING, "设置", shortcut="Ctrl+I"))
""",
        ),
        _item(
            "command-bar-view",
            "CommandBarView",
            aliases=["命令栏浮层", "悬浮工具栏"],
            summary="面向 Flyout 浮出场景的命令栏视图，可独立嵌入卡片或配合 Flyout.make 弹出。",
            module="qfluentwidgets.components.widgets.command_bar",
            import_path="from qfluentwidgets import CommandBarView, Action, FluentIcon",
            signature="CommandBarView(parent=None)",
            methods="addAction(action), addHiddenAction(action), resizeToSuitableWidth()",
            signals="通过 Action.triggered 触发",
            keywords="commandbarview flyout command 悬浮 命令栏 浮层",
            code="""from qfluentwidgets import CommandBarView, Action, FluentIcon

view = CommandBarView()
view.addAction(Action(FluentIcon.SHARE, "分享"))
view.addAction(Action(FluentIcon.SAVE, "保存"))
view.addHiddenAction(Action(FluentIcon.PRINT, "打印", shortcut="Ctrl+P"))
view.resizeToSuitableWidth()
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 10. official-windows (typeId: windows)
    # ------------------------------------------------------------------
    "official-windows": [
        _item(
            "fluent-window",
            "FluentWindow",
            aliases=["Fluent窗口", "主窗口"],
            summary="标准侧栏导航 Fluent 主窗口（按钮启动独立窗口预览，关闭时自动清理）。",
            module="qfluentwidgets.window.fluent_window",
            import_path="from qfluentwidgets import FluentWindow, FluentIcon",
            signature="FluentWindow(parent=None, showReturnButton=True)",
            methods="addSubInterface(interface, icon, text, position=...), switchTo(interface)",
            signals="继承 FluentWindowBase",
            keywords="fluentwindow window navigation 窗口 主窗口",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentWindow, FluentIcon

win = FluentWindow()
win.resize(900, 600)
home = QWidget()
home.setObjectName("homeInterface")
win.addSubInterface(home, FluentIcon.HOME, "首页")
win.show()
""",
        ),
        _item(
            "ms-fluent-window",
            "MSFluentWindow",
            aliases=["微软风格窗口", "Store风格窗口"],
            summary="Microsoft Store 风格的紧凑图标侧栏窗口（按钮启动独立窗口预览）。",
            module="qfluentwidgets.window.fluent_window",
            import_path="from qfluentwidgets import MSFluentWindow, FluentIcon",
            signature="MSFluentWindow(parent=None)",
            methods="addSubInterface(interface, icon, text, selectedIcon=None, position=...)",
            signals="继承 FluentWindowBase",
            keywords="msfluentwindow store window 微软 窗口",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import MSFluentWindow, FluentIcon

win = MSFluentWindow()
win.resize(900, 600)
home = QWidget()
home.setObjectName("homeInterface")
win.addSubInterface(home, FluentIcon.HOME, "首页")
win.show()
""",
        ),
        _item(
            "split-fluent-window",
            "SplitFluentWindow",
            aliases=["分栏Fluent窗口", "通栏窗口"],
            summary="标题栏横跨右侧内容区的分栏式 Fluent 主窗口（按钮启动独立窗口预览）。",
            module="qfluentwidgets.window.fluent_window",
            import_path="from qfluentwidgets import SplitFluentWindow, FluentIcon",
            signature="SplitFluentWindow(parent=None)",
            methods="addSubInterface(interface, icon, text, position=...)",
            signals="继承 FluentWindow",
            keywords="splitfluentwindow split window 分栏 窗口",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import SplitFluentWindow, FluentIcon

win = SplitFluentWindow()
win.resize(900, 600)
home = QWidget()
home.setObjectName("homeInterface")
win.addSubInterface(home, FluentIcon.HOME, "首页")
win.show()
""",
        ),
        _item(
            "splash-screen",
            "SplashScreen",
            aliases=["启动屏", "启动页"],
            summary="窗口初始化期间显示的居中图标启动屏，完成后调用 finish() 平滑关闭。",
            module="qfluentwidgets.window.splash_screen",
            import_path="from qfluentwidgets import SplashScreen, FluentIcon",
            signature="SplashScreen(icon, parent=None, enableShadow=True)",
            methods="setIconSize(QSize), finish()",
            signals="继承 QWidget",
            keywords="splashscreen splash startup 启动屏 启动页",
            code="""from qfluentwidgets import FluentWindow, SplashScreen, FluentIcon

win = FluentWindow()
splash = SplashScreen(FluentIcon.APPLICATION, win)
win.show()
splash.finish()
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 11. official-status-info (typeId: feedback)
    # ------------------------------------------------------------------
    "official-status-info": [
        _item(
            "state-tool-tip",
            "StateToolTip",
            aliases=["状态提示", "右上角状态条"],
            summary="显示后台任务进度与完成态的悬浮状态提示条。",
            module="qfluentwidgets.components.widgets.state_tool_tip",
            import_path="from qfluentwidgets import StateToolTip",
            signature="StateToolTip(title, content, parent=None)",
            methods="setTitle(t), setContent(c), setState(isDone), getSuitablePos()",
            signals="closedSignal()",
            keywords="statetooltip state tooltip 状态 提示",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import StateToolTip

parent_window = QWidget()
tip = StateToolTip("正在训练模型", "请耐心等待", parent_window)
tip.move(tip.getSuitablePos())
tip.show()
# 完成后调用：
# tip.setState(True)
""",
        ),
        _item(
            "tool-tip-filter",
            "ToolTipFilter",
            aliases=["工具提示过滤器", "悬浮提示"],
            summary="为任意 QWidget 安装 Fluent 风格悬浮提示的事件过滤器。",
            module="qfluentwidgets.components.widgets.tool_tip",
            import_path="from qfluentwidgets import ToolTipFilter, ToolTipPosition, PushButton",
            signature="ToolTipFilter(parent, showDelay=300, position=ToolTipPosition.TOP)",
            methods="setToolTipDelay(ms)",
            signals="无",
            keywords="tooltip tooltipfilter hover 提示 悬浮",
            code="""from qfluentwidgets import ToolTipFilter, PushButton

btn = PushButton("悬停查看提示")
btn.installEventFilter(ToolTipFilter(btn, showDelay=200))
btn.setToolTip("这是一个 Fluent ToolTip")
""",
        ),
        _item(
            "info-badge",
            "InfoBadge",
            aliases=["信息徽标", "数字徽标"],
            summary="用于未读数与语义状态的圆角徽标，内置 info / success / attension / warning / error 快捷工厂。",
            module="qfluentwidgets.components.widgets.info_badge",
            import_path="from qfluentwidgets import InfoBadge",
            signature="InfoBadge(text, parent=None, level=InfoLevel.ATTENTION)",
            methods="info(text), success(text), attension(text), warning(text), error(text), custom(text, lightBg, darkBg)",
            signals="继承 QLabel",
            keywords="infobadge badge count status 徽标 数字 提示",
            code="""from qfluentwidgets import InfoBadge

b1 = InfoBadge.info(1)
b2 = InfoBadge.success(10)
b3 = InfoBadge.warning(99)
b4 = InfoBadge.error("!")
b5 = InfoBadge.custom("1w+", "#005fb8", "#60cdff")
""",
        ),
        _item(
            "info-bar",
            "InfoBar",
            aliases=["信息条", "消息通知条"],
            summary="支持内嵌或顶部/底部多方位弹出的语义消息条，含关闭按钮与自定义动作。",
            module="qfluentwidgets.components.widgets.info_bar",
            import_path="from qfluentwidgets import InfoBar, InfoBarIcon, InfoBarPosition",
            signature="InfoBar(icon, title, content, orient=Qt.Horizontal, isClosable=True, duration=1000, position=InfoBarPosition.TOP_RIGHT, parent=None)",
            methods="info(...), success(...), warning(...), error(...), addWidget(w), setCustomBackgroundColor(light, dark)",
            signals="closedSignal()",
            keywords="infobar message toast notice 信息条 通知 提示",
            code="""from PySide6.QtCore import Qt
from qfluentwidgets import InfoBar, InfoBarIcon, InfoBarPosition

bar = InfoBar(
    icon=InfoBarIcon.SUCCESS,
    title="成功",
    content="配置已应用。",
    orient=Qt.Horizontal,
    isClosable=True,
    duration=-1,
    position=InfoBarPosition.NONE,
)
""",
        ),
        _item(
            "progress-bar",
            "ProgressBar",
            aliases=["进度条", "确定进度条"],
            summary="Fluent 水平确定进度条，支持值动画、暂停态与错误态。",
            module="qfluentwidgets.components.widgets.progress_bar",
            import_path="from qfluentwidgets import ProgressBar",
            signature="ProgressBar(parent=None, useAni=True)",
            methods="setRange(min, max), setValue(v), pause(), resume(), error()",
            signals="valueChanged(int)",
            keywords="progressbar progress 进度条 进度",
            code="""from qfluentwidgets import ProgressBar

bar = ProgressBar()
bar.setRange(0, 100)
bar.setValue(45)
""",
        ),
        _item(
            "indeterminate-progress-bar",
            "IndeterminateProgressBar",
            aliases=["不确定进度条", "加载进度条"],
            summary="用于未知耗时任务的循环动画进度条，支持启动/暂停/恢复。",
            module="qfluentwidgets.components.widgets.progress_bar",
            import_path="from qfluentwidgets import IndeterminateProgressBar",
            signature="IndeterminateProgressBar(parent=None, start=True)",
            methods="start(), stop(), pause(), resume(), error()",
            signals="继承 QProgressBar",
            keywords="indeterminate progressbar loading 不确定 进度条 加载",
            code="""from qfluentwidgets import IndeterminateProgressBar

bar = IndeterminateProgressBar(start=True)
bar.setFixedWidth(220)
""",
        ),
        _item(
            "progress-ring",
            "ProgressRing",
            aliases=["环形进度条", "确定进度环"],
            summary="Fluent 环形确定进度指示器，可选居中百分比文本显示。",
            module="qfluentwidgets.components.widgets.progress_ring",
            import_path="from qfluentwidgets import ProgressRing",
            signature="ProgressRing(parent=None, useAni=True)",
            methods="setRange(min, max), setValue(v), setTextVisible(bool), setStrokeWidth(w)",
            signals="valueChanged(int)",
            keywords="progressring ring progress 环形 进度环",
            code="""from qfluentwidgets import ProgressRing

ring = ProgressRing()
ring.setFixedSize(80, 80)
ring.setTextVisible(True)
ring.setValue(68)
""",
        ),
        _item(
            "indeterminate-progress-ring",
            "IndeterminateProgressRing",
            aliases=["不确定进度环", "加载圆环"],
            summary="用于后台加载状态的不确定环形进度指示器。",
            module="qfluentwidgets.components.widgets.progress_ring",
            import_path="from qfluentwidgets import IndeterminateProgressRing",
            signature="IndeterminateProgressRing(parent=None, start=True)",
            methods="start(), stop(), setStrokeWidth(w)",
            signals="继承 QProgressBar",
            keywords="indeterminate progressring spinner loading 进度环 加载",
            code="""from qfluentwidgets import IndeterminateProgressRing

ring = IndeterminateProgressRing(start=True)
ring.setFixedSize(64, 64)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 12. official-dialogs (typeId: feedback)
    # ------------------------------------------------------------------
    "official-dialogs": [
        _item(
            "dialog",
            "Dialog",
            aliases=["无边框对话框", "消息对话框"],
            summary="无边框 Fluent 消息对话框，支持内容复制与长文本自动换行（点击按钮弹出）。",
            module="qfluentwidgets.components.dialog_box.dialog",
            import_path="from qfluentwidgets import Dialog",
            signature="Dialog(title, content, parent=None)",
            methods="setContentCopyable(bool), setTitleBarVisible(bool), exec()",
            signals="yesSignal(), cancelSignal()",
            keywords="dialog frameless modal 对话框 弹窗",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import Dialog

parent_window = QWidget()
dlg = Dialog("无边框消息框", "这是一段示例内容，支持长文本自动换行。", parent_window)
dlg.setContentCopyable(True)
if dlg.exec():
    print("confirmed")
""",
        ),
        _item(
            "message-box",
            "MessageBox",
            aliases=["遮罩消息框", "确认弹窗"],
            summary="带半透明遮罩层的 Fluent 模态确认框（点击按钮弹出）。",
            module="qfluentwidgets.components.dialog_box.dialog",
            import_path="from qfluentwidgets import MessageBox",
            signature="MessageBox(title, content, parent=None)",
            methods="setContentCopyable(bool), exec()",
            signals="yesSignal(), cancelSignal()",
            keywords="messagebox mask dialog modal 消息框 遮罩 确认",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import MessageBox

parent_window = QWidget()
box = MessageBox("确认操作", "确定要继续执行此操作吗？", parent_window)
box.setContentCopyable(True)
if box.exec():
    print("accepted")
""",
        ),
        _item(
            "message-box-base",
            "MessageBoxBase",
            aliases=["自定义对话框基类", "CustomMessageBox"],
            summary="可扩展的遮罩对话框基类，支持在 viewLayout 内放置表单与自定义校验（点击按钮弹出）。",
            module="qfluentwidgets.components.dialog_box.message_box_base",
            import_path="from qfluentwidgets import MessageBoxBase, SubtitleLabel, LineEdit",
            signature="MessageBoxBase(parent=None)",
            methods="viewLayout, yesButton, cancelButton, widget, validate(), exec()",
            signals="继承 MaskDialogBase",
            keywords="messageboxbase custom dialog form 自定义 对话框 基类",
            code="""from qfluentwidgets import MessageBoxBase, SubtitleLabel, LineEdit

class UrlDialog(MessageBoxBase):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.viewLayout.addWidget(SubtitleLabel("打开 URL", self))
        self.urlEdit = LineEdit(self)
        self.urlEdit.setPlaceholderText("https://...")
        self.viewLayout.addWidget(self.urlEdit)
        self.widget.setMinimumWidth(360)
""",
        ),
        _item(
            "color-dialog",
            "ColorDialog",
            aliases=["颜色对话框", "官方取色器"],
            summary="官方 HSV/RGB 颜色选择对话框，支持可选透明度通道（点击按钮弹出）。",
            module="qfluentwidgets.components.dialog_box.color_dialog",
            import_path="from qfluentwidgets import ColorDialog",
            signature="ColorDialog(color, title, parent=None, enableAlpha=False)",
            methods="setMaskColor(color), setShadowEffect(blurRadius, offset, color), exec()",
            signals="colorChanged(QColor), accepted(), rejected()",
            keywords="colordialog color picker 颜色 对话框 取色",
            code="""from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget
from qfluentwidgets import ColorDialog

parent_window = QWidget()
dlg = ColorDialog(Qt.cyan, "选择颜色", parent_window, enableAlpha=False)
dlg.colorChanged.connect(lambda c: print("color:", c.name()))
dlg.exec()
""",
        ),
        _item(
            "flyout",
            "Flyout",
            aliases=["浮出提示", "FlyoutView"],
            summary="轻量锚点浮出面板，支持标准提示与带图片和按钮的 FlyoutView（点击按钮弹出）。",
            module="qfluentwidgets.components.widgets.flyout",
            import_path="from qfluentwidgets import Flyout, FlyoutView, FlyoutAnimationType, InfoBarIcon",
            signature="Flyout.create(icon, title, content, target, parent=None, ...) / Flyout.make(view, target, parent, aniType)",
            methods="create(...), make(view, target, parent, aniType)",
            signals="closed()",
            keywords="flyout flyoutview popover 浮出 面板",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import Flyout, InfoBarIcon, PushButton

parent_window = QWidget()
anchor_button = PushButton("显示浮出提示", parent_window)
Flyout.create(
    icon=InfoBarIcon.SUCCESS,
    title="提示",
    content="这是一个轻量 Flyout 浮出提示。",
    target=anchor_button,
    parent=parent_window,
)
""",
        ),
        _item(
            "teaching-tip",
            "TeachingTip",
            aliases=["引导提示", "TeachingTipView", "气泡引导"],
            summary="带指向小尾巴的新手引导与上下文说明气泡（点击按钮弹出）。",
            module="qfluentwidgets.components.widgets.teaching_tip",
            import_path="from qfluentwidgets import TeachingTip, TeachingTipView, TeachingTipTailPosition, InfoBarIcon",
            signature="TeachingTip.create(target, title, content, icon=None, tailPosition=BOTTOM, duration=1000, parent=None)",
            methods="create(...), make(view, target, duration, tailPosition, parent)",
            signals="继承 QWidget（视图 TeachingTipView 提供 closed 信号）",
            keywords="teachingtip guide bubble tip 引导 气泡 提示",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import TeachingTip, TeachingTipTailPosition, InfoBarIcon, PushButton

parent_window = QWidget()
anchor_button = PushButton("显示引导提示", parent_window)
TeachingTip.create(
    target=anchor_button,
    icon=InfoBarIcon.SUCCESS,
    title="引导提示",
    content="点击此处可查看详细操作说明。",
    isClosable=True,
    tailPosition=TeachingTipTailPosition.BOTTOM,
    duration=-1,
    parent=parent_window,
)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 13. official-labels-avatars (typeId: appearance)
    # ------------------------------------------------------------------
    "official-labels-avatars": [
        _item(
            "display-label",
            "DisplayLabel",
            aliases=["展示大标题", "超大号标签"],
            summary="Fluent 排版层级中最大号的展示标题标签（68px SemiBold）。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import DisplayLabel",
            signature="DisplayLabel(text, parent=None)",
            methods="setText(text), setTextColor(light, dark), pixelFontSize(), setFont(QFont)",
            signals="继承 QLabel",
            keywords="displaylabel label typography title 展示 标题 标签 排版",
            code="""from qfluentwidgets import DisplayLabel

label = DisplayLabel("DisplayLabel")
""",
        ),
        _item(
            "title-label",
            "TitleLabel",
            aliases=["标题标签", "一级标题"],
            summary="Fluent 排版层级的一级页面标题标签。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import TitleLabel",
            signature="TitleLabel(text, parent=None)",
            methods="setText(text), setTextColor(light, dark), pixelFontSize(), setFont(QFont)",
            signals="继承 QLabel",
            keywords="titlelabel label typography 标题 标签",
            code="""from qfluentwidgets import TitleLabel

label = TitleLabel("页面主标题")
""",
        ),
        _item(
            "subtitle-label",
            "SubtitleLabel",
            aliases=["副标题标签", "二级标题"],
            summary="Fluent 排版层级的副标题标签，常用于卡片或区块标题。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import SubtitleLabel",
            signature="SubtitleLabel(text, parent=None)",
            methods="setText(text), setTextColor(light, dark), pixelFontSize(), setFont(QFont)",
            signals="继承 QLabel",
            keywords="subtitlelabel label typography 副标题 标签",
            code="""from qfluentwidgets import SubtitleLabel

label = SubtitleLabel("区块副标题")
""",
        ),
        _item(
            "body-label",
            "BodyLabel",
            aliases=["正文标签", "正文文本"],
            summary="Fluent 排版层级的常规正文文本标签，自动适配深浅主题前景色。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import BodyLabel",
            signature="BodyLabel(text, parent=None)",
            methods="setText(text), setWordWrap(bool), setTextColor(light, dark)",
            signals="继承 QLabel",
            keywords="bodylabel label text 正文 标签",
            code="""from qfluentwidgets import BodyLabel

label = BodyLabel("这是自动适配深浅主题的 Fluent 正文文本。")
label.setWordWrap(True)
""",
        ),
        _item(
            "hyperlink-label",
            "HyperlinkLabel",
            aliases=["超链接标签", "链接文本"],
            summary="支持悬停样式与 URL 跳转的 Fluent 超链接文本标签。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import HyperlinkLabel",
            signature="HyperlinkLabel(url, text, parent=None)",
            methods="setUrl(url), getUrl(), setUnderlineVisible(bool)",
            signals="clicked()",
            keywords="hyperlinklabel link url label 超链接 链接 标签",
            code="""from PySide6.QtCore import QUrl
from qfluentwidgets import HyperlinkLabel

link = HyperlinkLabel(QUrl("https://qfluentwidgets.com"), "打开官方文档")
""",
        ),
        _item(
            "avatar-widget",
            "AvatarWidget",
            aliases=["头像控件", "圆形头像"],
            summary="自动裁剪为圆形的头像展示控件，支持点击信号与背景色配置。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import AvatarWidget",
            signature="AvatarWidget(image=None, parent=None)",
            methods="setImage(img), setRadius(r), setBackgroundColor(light, dark)",
            signals="clicked()",
            keywords="avatar avatarwidget image profile 头像 圆形",
            code="""from PySide6.QtGui import QColor, QPixmap
from qfluentwidgets import AvatarWidget

pm = QPixmap(96, 96)
pm.fill(QColor("#009faa"))
avatar = AvatarWidget()
avatar.setImage(pm)
avatar.setRadius(32)
""",
        ),
        _item(
            "image-label",
            "ImageLabel",
            aliases=["图片标签", "圆角图片"],
            summary="支持四角独立圆角与等比缩放的 Fluent 图片展示标签。",
            module="qfluentwidgets.components.widgets.label",
            import_path="from qfluentwidgets import ImageLabel",
            signature="ImageLabel(image=None, parent=None)",
            methods="setImage(img), setBorderRadius(tl, tr, br, bl), scaledToWidth(w), scaledToHeight(h)",
            signals="clicked()",
            keywords="imagelabel image picture radius 图片 圆角",
            code="""from PySide6.QtGui import QColor, QPixmap
from qfluentwidgets import ImageLabel

pm = QPixmap(180, 120)
pm.fill(QColor("#0078d4"))
label = ImageLabel()
label.setImage(pm)
label.setBorderRadius(8, 8, 8, 8)
""",
        ),
        _item(
            "icon-widget",
            "IconWidget",
            aliases=["图标控件", "矢量图标"],
            summary="轻量矢量图标渲染控件，支持 FluentIcon、AntDesignIcon 与 QIcon。",
            module="qfluentwidgets.components.widgets.icon_widget",
            import_path="from qfluentwidgets import IconWidget, FluentIcon",
            signature="IconWidget(icon=None, parent=None)",
            methods="setIcon(icon), getIcon()",
            signals="继承 QWidget",
            keywords="iconwidget icon vector 图标 控件",
            code="""from qfluentwidgets import IconWidget, FluentIcon

icon = IconWidget(FluentIcon.PALETTE)
icon.setFixedSize(36, 36)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 14. official-media (typeId: appearance, optional QtMultimedia)
    # ------------------------------------------------------------------
    "official-media": [
        _item(
            "simple-media-play-bar",
            "SimpleMediaPlayBar",
            aliases=["简洁播放条", "音频播放条"],
            summary="紧凑型媒体播放控制条（缺 QtMultimedia 时优雅降级）。",
            module="qfluentwidgets.multimedia.media_play_bar",
            import_path="from qfluentwidgets.multimedia import SimpleMediaPlayBar",
            signature="SimpleMediaPlayBar(parent=None)",
            methods="play(), pause(), stop(), setVolume(v), setMediaPlayer(player)",
            signals="继承 MediaPlayBarBase",
            keywords="media audio playbar simple 播放条 音频 简洁",
            extra_dep="需 QtMultimedia（来自 PySide6-Addons）",
            code="""from qfluentwidgets.multimedia import SimpleMediaPlayBar

bar = SimpleMediaPlayBar()
# bar.player.setSource(QUrl.fromLocalFile("demo.mp3"))
""",
        ),
        _item(
            "standard-media-play-bar",
            "StandardMediaPlayBar",
            aliases=["标准播放条", "视频播放控制条"],
            summary="含进度条、音量、静音、快进快退的标准媒体播放控制条（缺 QtMultimedia 时优雅降级）。",
            module="qfluentwidgets.multimedia.media_play_bar",
            import_path="from qfluentwidgets.multimedia import StandardMediaPlayBar",
            signature="StandardMediaPlayBar(parent=None)",
            methods="play(), pause(), stop(), setVolume(v), skipBack(ms), skipForward(ms)",
            signals="继承 MediaPlayBarBase",
            keywords="media audio video playbar standard 播放条 标准",
            extra_dep="需 QtMultimedia（来自 PySide6-Addons）",
            code="""from qfluentwidgets.multimedia import StandardMediaPlayBar

bar = StandardMediaPlayBar()
# bar.player.setSource(QUrl.fromLocalFile("demo.mp4"))
""",
        ),
        _item(
            "video-widget",
            "VideoWidget",
            aliases=["视频播放控件", "视频视口"],
            summary="集成 StandardMediaPlayBar 的视频渲染视口（缺 QtMultimedia 时优雅降级）。",
            module="qfluentwidgets.multimedia.video_widget",
            import_path="from qfluentwidgets.multimedia import VideoWidget",
            signature="VideoWidget(parent=None)",
            methods="setVideo(url), play(), pause(), stop(), togglePlayState()",
            signals="继承 QGraphicsView",
            keywords="video widget player multimedia 视频 播放",
            extra_dep="需 QtMultimedia（来自 PySide6-Addons）",
            code="""from qfluentwidgets.multimedia import VideoWidget

video = VideoWidget()
# video.setVideo(QUrl.fromLocalFile("demo.mp4"))
video.resize(640, 360)
""",
        ),
    ],
    # ------------------------------------------------------------------
    # 15. official-supplement (16 cross-category items matching dev_metadata.OFFICIAL_SUPPLEMENT_ITEMS)
    # ------------------------------------------------------------------
    "official-supplement": [
        _item(
            "model-combo-box",
            "ModelComboBox",
            type_id="input",
            aliases=["模型下拉框"],
            summary="绑定 Qt QAbstractItemModel（如 QStringListModel）的数据驱动 Fluent 下拉选择框。",
            module="qfluentwidgets.components.widgets.model_combo_box",
            import_path="from qfluentwidgets import ModelComboBox",
            signature="ModelComboBox(parent=None)",
            methods="setModel(model), model(), findText(text), findData(data), setCurrentIndex(i), currentData()",
            signals="currentIndexChanged(int), currentTextChanged(str)",
            keywords="modelcombobox model combo select 模型 下拉框",
            code="""from PySide6.QtCore import QStringListModel
from qfluentwidgets import ModelComboBox

combo = ModelComboBox()
combo.setModel(QStringListModel(["模型项 A", "模型项 B", "模型项 C"]))
combo.setCurrentIndex(0)
""",
        ),
        _item(
            "plain-text-edit",
            "PlainTextEdit",
            type_id="input",
            aliases=["多行文本框"],
            summary="Fluent 样式纯文本多行编辑控件，适合日志、配置或代码片段输入。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import PlainTextEdit",
            signature="PlainTextEdit(parent=None)",
            methods="toPlainText(), setPlainText(s), setPlaceholderText(s), appendPlainText(s)",
            signals="textChanged()",
            keywords="plaintextedit plain text multiline 纯文本 多行 输入框",
            code="""from qfluentwidgets import PlainTextEdit

edit = PlainTextEdit()
edit.setPlainText("PlainTextEdit 示例文本（支持纯文本多行编辑）。")
""",
        ),
        _item(
            "acrylic-line-edit",
            "AcrylicLineEdit",
            type_id="input",
            aliases=["亚克力输入框"],
            summary="带亚克力半透明模糊弹层菜单的 Fluent 单行输入框。",
            module="qfluentwidgets.components.material.acrylic_line_edit",
            import_path="from qfluentwidgets.components.material import AcrylicLineEdit",
            signature="AcrylicLineEdit(*args, **kwargs)",
            methods="text(), setText(s), setPlaceholderText(s), setClearButtonEnabled(bool)",
            signals="textChanged(str), editingFinished()",
            keywords="acrylic lineedit material 亚克力 输入框 材质",
            code="""from qfluentwidgets.components.material import AcrylicLineEdit

edit = AcrylicLineEdit()
edit.setPlaceholderText("AcrylicLineEdit 输入示例")
edit.setClearButtonEnabled(True)
""",
        ),
        _item(
            "acrylic-combo-box",
            "AcrylicComboBox",
            type_id="input",
            aliases=["亚克力下拉框"],
            summary="弹出菜单使用亚克力模糊材质的 Fluent 下拉选择框。",
            module="qfluentwidgets.components.material.acrylic_combo_box",
            import_path="from qfluentwidgets.components.material import AcrylicComboBox",
            signature="AcrylicComboBox(parent=None)",
            methods="addItem(text), addItems(texts), setCurrentIndex(i), currentText()",
            signals="currentIndexChanged(int), currentTextChanged(str)",
            keywords="acrylic combobox material 亚克力 下拉框 材质",
            code="""from qfluentwidgets.components.material import AcrylicComboBox

combo = AcrylicComboBox()
combo.addItems(["亚克力选项 1", "亚克力选项 2", "亚克力选项 3"])
combo.setCurrentIndex(0)
""",
        ),
        _item(
            "elevated-card-widget",
            "ElevatedCardWidget",
            type_id="cards",
            aliases=["浮雕卡片"],
            summary="悬停时带有浮起阴影位移效果的 Fluent 卡片容器。",
            module="qfluentwidgets.components.widgets.card_widget",
            import_path="from qfluentwidgets import ElevatedCardWidget, StrongBodyLabel, BodyLabel",
            signature="ElevatedCardWidget(parent=None)",
            methods="setBorderRadius(r), setClickEnabled(bool), setBackgroundColor(color), getBackgroundColor()",
            signals="clicked()",
            keywords="elevatedcardwidget card shadow hover 浮雕 卡片 阴影",
            code="""from PySide6.QtWidgets import QVBoxLayout
from qfluentwidgets import ElevatedCardWidget, StrongBodyLabel, BodyLabel

card = ElevatedCardWidget()
lay = QVBoxLayout(card)
lay.addWidget(StrongBodyLabel("ElevatedCardWidget", card))
lay.addWidget(BodyLabel("悬停时呈现浮雕阴影反馈", card))
""",
        ),
        _item(
            "header-card-widget",
            "HeaderCardWidget",
            type_id="cards",
            aliases=["标题卡片"],
            summary="内置标题栏与分隔线的官方卡片容器，内容直接添加到 headerLayout / viewLayout。",
            module="qfluentwidgets.components.widgets.card_widget",
            import_path="from qfluentwidgets import HeaderCardWidget, BodyLabel",
            signature="HeaderCardWidget(parent=None)",
            methods="setTitle(text), getTitle(), headerLayout, viewLayout",
            signals="clicked()",
            keywords="headercardwidget card header title 标题 卡片 容器",
            code="""from qfluentwidgets import HeaderCardWidget, BodyLabel

card = HeaderCardWidget()
card.setTitle("HeaderCardWidget")
card.viewLayout.addWidget(BodyLabel("带标题栏与分隔线的官方卡片容器", card))
""",
        ),
        _item(
            "adaptive-flow-layout",
            "AdaptiveFlowLayout",
            type_id="layout",
            aliases=["自适应流式布局"],
            summary="根据可用宽度自动调整换行与对齐的自适应流式布局。",
            module="qfluentwidgets.components.layout.flow_layout",
            import_path="from qfluentwidgets import AdaptiveFlowLayout, PushButton",
            signature="AdaptiveFlowLayout(parent=None, needAni=False, isTight=False)",
            methods="addWidget(w), setHorizontalSpacing(s), setVerticalSpacing(s)",
            signals="继承 FlowLayout",
            keywords="adaptiveflowlayout flow adaptive layout 自适应 流式 布局",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import AdaptiveFlowLayout, PushButton

host = QWidget()
flow = AdaptiveFlowLayout(host)
for i in range(6):
    flow.addWidget(PushButton(f"流式项 {i + 1}", host))
""",
        ),
        _item(
            "transition-stacked-widget",
            "TransitionStackedWidget",
            type_id="layout",
            aliases=["过渡堆叠容器"],
            summary="带平滑过渡动画的 Fluent 堆叠容器基类；实际使用请实例化子类 EntranceTransitionStackedWidget 或 DrillInTransitionStackedWidget。",
            module="qfluentwidgets.components.widgets.stacked_widget",
            import_path="from qfluentwidgets import TransitionStackedWidget, EntranceTransitionStackedWidget, DrillInTransitionStackedWidget",
            signature="EntranceTransitionStackedWidget(parent=None) / DrillInTransitionStackedWidget(parent=None)",
            methods="addWidget(w), setCurrentIndex(i), setCurrentWidget(w), currentIndex(), setAnimationEnabled(bool), isAnimationEnabled()",
            signals="currentChanged(int), aniStart(), aniFinished()",
            keywords="transitionstackedwidget stacked animation layout 过渡 堆叠 切换",
            code="""from PySide6.QtWidgets import QLabel
from qfluentwidgets import EntranceTransitionStackedWidget

stack = EntranceTransitionStackedWidget()
stack.addWidget(QLabel("过渡页 A"))
stack.addWidget(QLabel("过渡页 B"))
stack.setCurrentIndex(1)
""",
        ),
        _item(
            "navigation-interface",
            "NavigationInterface",
            type_id="navigation",
            aliases=["导航界面"],
            summary="可折叠展开的侧栏导航界面容器，内置菜单按钮与顶/中/底部导航槽位。",
            module="qfluentwidgets.components.navigation.navigation_interface",
            import_path="from qfluentwidgets import NavigationInterface, NavigationItemPosition, FluentIcon",
            signature="NavigationInterface(parent=None, showMenuButton=True, showReturnButton=False, collapsible=True)",
            methods="addItem(routeKey, icon, text, onClick=None, position=TOP), setExpandWidth(w), setCurrentItem(key)",
            signals="displayModeChanged(NavigationDisplayMode)",
            keywords="navigationinterface sidebar navigation 导航 界面 侧栏",
            code="""from qfluentwidgets import NavigationInterface, NavigationItemPosition, FluentIcon

ni = NavigationInterface(showMenuButton=True, collapsible=True)
ni.setExpandWidth(210)
ni.addItem("home", FluentIcon.HOME, "首页", position=NavigationItemPosition.TOP)
ni.addItem("settings", FluentIcon.SETTING, "设置", position=NavigationItemPosition.BOTTOM)
ni.setCurrentItem("home")
""",
        ),
        _item(
            "navigation-panel",
            "NavigationPanel",
            type_id="navigation",
            aliases=["导航面板"],
            summary="轻量独立的 Fluent 侧栏导航面板，支持展开/收起、分组与滚动。",
            module="qfluentwidgets.components.navigation.navigation_panel",
            import_path="from qfluentwidgets import NavigationPanel, FluentIcon",
            signature="NavigationPanel(parent=None, isMinimalEnabled=False, showReturnButton=False)",
            methods="addItem(routeKey, icon, text, onClick=None), expand(useAni=True), collapse(), setExpandWidth(w)",
            signals="displayModeChanged(NavigationDisplayMode)",
            keywords="navigationpanel navigation panel sidebar 导航 面板 侧栏",
            code="""from qfluentwidgets import NavigationPanel, FluentIcon

panel = NavigationPanel()
panel.setExpandWidth(210)
panel.setMenuButtonVisible(True)
panel.addItem("home", FluentIcon.HOME, "面板项 A")
panel.addItem("data", FluentIcon.VIEW, "面板项 B")
""",
        ),
        _item(
            "dot-info-badge",
            "DotInfoBadge",
            type_id="feedback",
            aliases=["圆点徽标"],
            summary="无文本的语义圆点提示徽标，适合标记新消息或状态。",
            module="qfluentwidgets.components.widgets.info_badge",
            import_path="from qfluentwidgets import DotInfoBadge, InfoLevel",
            signature="DotInfoBadge(parent=None, level=InfoLevel.ATTENTION)",
            methods="info(), success(), attension(), warning(), error(), custom(lightBg, darkBg)",
            signals="继承 QLabel",
            keywords="dotinfobadge dot badge status 圆点 徽标 状态",
            code="""from qfluentwidgets import DotInfoBadge, InfoLevel

ok_dot = DotInfoBadge(level=InfoLevel.SUCCESS)
warn_dot = DotInfoBadge(level=InfoLevel.WARNING)
err_dot = DotInfoBadge(level=InfoLevel.ERROR)
""",
        ),
        _item(
            "icon-info-badge",
            "IconInfoBadge",
            type_id="feedback",
            aliases=["图标徽标"],
            summary="内置图标的语义圆形徽标，适合在状态角标或列表中传达结果。",
            module="qfluentwidgets.components.widgets.info_badge",
            import_path="from qfluentwidgets import IconInfoBadge, FluentIcon",
            signature="IconInfoBadge(parent=None, level=InfoLevel.ATTENTION)",
            methods="info(icon), success(icon), attension(icon), warning(icon), error(icon), custom(icon, lightBg, darkBg)",
            signals="继承 QLabel",
            keywords="iconinfobadge icon badge status 图标 徽标 状态",
            code="""from qfluentwidgets import IconInfoBadge, FluentIcon

b_ok = IconInfoBadge.success(FluentIcon.ACCEPT)
b_err = IconInfoBadge.error(FluentIcon.CANCEL)
""",
        ),
        _item(
            "folder-list-dialog",
            "FolderListDialog",
            type_id="feedback",
            aliases=["文件夹列表对话框"],
            summary="管理多个文件夹路径增删的 Fluent 模态对话框（点击按钮弹出，不自动打开）。",
            module="qfluentwidgets.components.dialog_box.folder_list_dialog",
            import_path="from qfluentwidgets import FolderListDialog",
            signature="FolderListDialog(folderPaths, title, content, parent)",
            methods="folderPaths, exec()",
            signals="folderChanged(list)",
            keywords="folderlistdialog folder dialog modal 文件夹 列表 对话框",
            code="""from PySide6.QtWidgets import QWidget
from qfluentwidgets import FolderListDialog

parent_window = QWidget()
dlg = FolderListDialog([], "文件夹列表", "管理监听目录", parent_window)
if dlg.exec():
    print("folders:", dlg.folderPaths)
""",
        ),
        _item(
            "system-tray-menu",
            "SystemTrayMenu",
            type_id="command",
            aliases=["托盘菜单"],
            summary="适配系统托盘图标场景的 Fluent 圆角弹出菜单（按钮触发，不自动弹出）。",
            module="qfluentwidgets.components.widgets.menu",
            import_path="from qfluentwidgets import SystemTrayMenu, Action, FluentIcon",
            signature="SystemTrayMenu(title='', parent=None)",
            methods="addAction(action), addSeparator(), exec(pos, ani=True)",
            signals="closedSignal()",
            keywords="systemtraymenu tray menu 托盘 菜单",
            code="""from qfluentwidgets import SystemTrayMenu, Action, FluentIcon

menu = SystemTrayMenu("Tray")
menu.addAction(Action(FluentIcon.HOME, "显示主窗口"))
menu.addSeparator()
menu.addAction(Action(FluentIcon.CLOSE, "退出"))
""",
        ),
        _item(
            "acrylic-menu",
            "AcrylicMenu",
            type_id="command",
            aliases=["亚克力菜单"],
            summary="采用亚克力模糊背景材质的 Fluent 圆角弹出菜单（按钮触发，不自动弹出）。",
            module="qfluentwidgets.components.material.acrylic_menu",
            import_path="from qfluentwidgets.components.material import AcrylicMenu",
            signature="AcrylicMenu(title='', parent=None)",
            methods="addAction(action), addSeparator(), exec(pos, ani=True)",
            signals="closedSignal()",
            keywords="acrylicmenu acrylic menu material 亚克力 菜单 材质",
            code="""from qfluentwidgets import Action, FluentIcon
from qfluentwidgets.components.material import AcrylicMenu

menu = AcrylicMenu()
menu.addAction(Action(FluentIcon.EDIT, "编辑"))
menu.addAction(Action(FluentIcon.SAVE, "保存"))
""",
        ),
        _item(
            "text-browser",
            "TextBrowser",
            type_id="appearance",
            aliases=["富文本浏览器"],
            summary="Fluent 样式只读富文本浏览器，支持 HTML 内容排版与超链接点击。",
            module="qfluentwidgets.components.widgets.line_edit",
            import_path="from qfluentwidgets import TextBrowser",
            signature="TextBrowser(parent=None)",
            methods="setHtml(html), setMarkdown(md), setSource(url), setOpenExternalLinks(bool)",
            signals="anchorClicked(QUrl)",
            keywords="textbrowser html rich text 富文本 浏览器",
            code="""from qfluentwidgets import TextBrowser

browser = TextBrowser()
browser.setHtml("<b>TextBrowser</b> 示例：支持富文本 HTML 展示。")
""",
        ),
    ],
}
