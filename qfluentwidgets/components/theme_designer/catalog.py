# coding:utf-8
"""Unified Chinese-first setting catalog & ranked search for the M13 Theme Designer.

Single source of truth shared by navigation lists, inline editors, search,
contextual preview targeting, contrast jump links, and the change list panel.
Every SemanticColor, MotionToken, MaterialMode, DensityMode, and DENSITY_METRICS
key has an explicit Chinese name and description (enforced by unit tests).
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .. import __name__ as _pkg  # noqa: F401
from ...common.design_tokens import (
    DENSITY_METRICS,
    DensityMode,
    MaterialMode,
    MotionToken,
    SemanticColor,
)
from ...common.theme_draft import (
    BASIC_CONFIG_FIELDS,
    DEFAULT_METRIC_RANGE,
    METRIC_BOUNDS,
    MOTION_DURATION_RANGE,
)


CATEGORY_TABS: Tuple[Tuple[str, str], ...] = (
    ("common", "常用"),
    ("colors", "颜色"),
    ("fonts", "字体"),
    ("metrics", "尺寸"),
    ("motion", "动效"),
)

CATEGORY_LABELS: Dict[str, str] = dict(CATEGORY_TABS)

DENSITY_LABELS: Dict[DensityMode, Tuple[str, str]] = {
    DensityMode.COMPACT: ("紧凑", "信息密度高，适合专业工具与多列数据"),
    DensityMode.STANDARD: ("标准", "平衡可读性与空间效率的默认档位"),
    DensityMode.COMFORTABLE: ("宽松", "更大留白与点击区域，适合触控或展示"),
}

MATERIAL_MODE_LABELS: Dict[str, Tuple[str, str]] = {
    "inherit": ("跟随全局", "不单独指定材质，继承当前全局或窗口默认策略"),
    "auto": ("自动 (Auto)", "按窗口用途与系统能力自动选择推荐材质"),
    "solid": ("实色", "标准不透明分层背景，兼容性最佳"),
    "mica": ("云母 (Mica)", "Windows 11 原生半透明材质，自动适配壁纸"),
    "mica_alt": ("云母 Alt (Mica Alt)", "适合标签页与多层主窗口的深一层云母底板"),
    "acrylic": ("亚克力 (Acrylic)", "毛玻璃模糊材质，适合浮层与面板"),
    "high_contrast": ("高对比度", "强化边框与文字对比，突出可读性"),
}

MATERIAL_LABELS: Dict[MaterialMode, Tuple[str, str]] = {
    mode: MATERIAL_MODE_LABELS.get(mode.value, (mode.value, ""))
    for mode in MaterialMode
}


def material_mode_label(mode_or_value) -> Tuple[str, str]:
    """Return (zh_title, description) for a MaterialMode, lowercase string, or None."""
    if mode_or_value is None:
        return MATERIAL_MODE_LABELS["inherit"]
    key = mode_or_value.value if isinstance(mode_or_value, MaterialMode) else str(mode_or_value).strip().lower()
    return MATERIAL_MODE_LABELS.get(key, (key or "跟随全局", ""))

ACCENT_PRESETS: Tuple[Tuple[str, str], ...] = (
    ("#009FAA", "默认青绿"),
    ("#0078D4", "Fluent 蓝"),
    ("#D83B01", "活力橙"),
    ("#107C10", "森林绿"),
    ("#744DA9", "优雅紫"),
)

FONT_PRESETS: Tuple[Tuple[str, List[str]], ...] = (
    ("系统默认（Segoe UI / 微软雅黑）", ["Segoe UI", "Microsoft YaHei", "PingFang SC"]),
    ("中文优先（微软雅黑 / Segoe UI）", ["Microsoft YaHei", "Segoe UI", "PingFang SC"]),
    ("等宽混合（Consolas / 微软雅黑）", ["Consolas", "Microsoft YaHei", "monospace"]),
)

BASE_THEME_LABELS: Dict[str, str] = {
    "light": "浅色",
    "dark": "深色",
    "auto": "跟随系统",
}

MOTION_LABELS: Dict[MotionToken, Tuple[str, str, str]] = {
    # token: (中文名, 用途, 播放时应看到)
    MotionToken.PRESS: ("按下反馈", "按下按钮时，背景变深的时间", "主按钮从普通过渡到按下背景"),
    MotionToken.HOVER: ("鼠标悬停", "指针移入控件时高亮的时间", "指针进入时按钮高亮"),
    MotionToken.INDICATOR: ("选中指示条", "切换标签时指示条滑动的时间", "指示条在两个标签间移动"),
    MotionToken.MENU: ("菜单展开", "下拉菜单展开与显现的时间", "下拉菜单从触发按钮下方展开"),
    MotionToken.PAGE: ("页面切换", "切换内容页面过渡的时间", "两个内容页面完成一次切换"),
    MotionToken.DRAWER: ("抽屉展开", "侧边抽屉面板滑入的时间", "侧面板从右侧滑入"),
    MotionToken.SKELETON: ("骨架屏循环", "加载占位条一轮明暗闪烁的时间", "加载占位条完成一轮明暗变化"),
}

# Semantic color metadata: (group, zhName, description, aliases, previewTarget, associatedWidget)
COLOR_META: Dict[SemanticColor, Tuple[str, str, str, Tuple[str, ...], str, str]] = {
    # Theme accent
    SemanticColor.ACCENT: (
        "主题色",
        "主按钮与选中标记颜色",
        "可单独覆盖「主题色」派生结果；留空则自动跟随主题色",
        ("主题色", "强调色", "主色", "accent", "主按钮", "选中标记", "primary"),
        "accent_btn",
        "PrimaryPushButton",
    ),
    SemanticColor.ACCENT_HOVER: (
        "主题色",
        "主按钮悬停色",
        "鼠标移到主按钮或强调控件上时的背景色",
        ("悬停强调", "主按钮悬停", "hover accent"),
        "accent_btn",
        "PrimaryPushButton",
    ),
    SemanticColor.ACCENT_PRESSED: (
        "主题色",
        "主按钮按下色",
        "按下主按钮或强调控件时的背景色",
        ("按下强调", "主按钮按下", "pressed accent", "PRESS"),
        "accent_btn",
        "PrimaryPushButton",
    ),
    SemanticColor.TEXT_ON_ACCENT: (
        "文字",
        "主按钮文字颜色",
        "强调色背景（如主按钮）上的反白或深色文字",
        ("按钮文字", "反白文字", "强调文字", "on accent"),
        "accent_btn",
        "PrimaryPushButton",
    ),
    # Text
    SemanticColor.TEXT_PRIMARY: (
        "文字",
        "主文本颜色",
        "标题、正文与输入框主要文字",
        ("正文", "标题文字", "前景", "文字色"),
        "business_text",
        "QLabel / QLineEdit",
    ),
    SemanticColor.TEXT_SECONDARY: (
        "文字",
        "次要文本颜色",
        "说明文字、表头与辅助信息",
        ("副标题", "表头文字", "提示文字", "灰字"),
        "business_text",
        "QLabel / QHeaderView",
    ),
    SemanticColor.TEXT_DISABLED: (
        "文字",
        "禁用文本颜色",
        "不可用按钮和输入框上的文字",
        ("灰显", "不可用文字", "disabled"),
        "disabled_ctrl",
        "QLineEdit / QPushButton",
    ),
    # Background / Surface
    SemanticColor.BG_BASE: (
        "背景",
        "页面基础背景",
        "窗口最底层画布背景颜色",
        ("底色", "画布", "窗口背景", "base"),
        "surface_layers",
        "LiberGalleryWindow",
    ),
    SemanticColor.BG_ALT: (
        "背景",
        "次级分层背景",
        "侧栏、顶栏、表头及交替行背景",
        ("侧栏背景", "顶栏背景", "交替行", "alt"),
        "surface_layers",
        "FluentDataGrid",
    ),
    SemanticColor.BG_SURFACE: (
        "背景",
        "卡片与输入背景",
        "内容卡片、输入框及表格默认底色",
        ("卡片背景", "输入框背景", "表面", "surface"),
        "surface_layers",
        "QLineEdit / QTableWidget",
    ),
    SemanticColor.BG_ELEVATED: (
        "背景",
        "浮层与菜单背景",
        "下拉菜单、弹窗和抽屉等浮起层背景",
        ("弹窗背景", "菜单背景", "浮层", "elevated"),
        "overlay_popup",
        "RoundMenu / Drawer",
    ),
    SemanticColor.BG_DISABLED: (
        "背景",
        "禁用控件背景",
        "禁用输入框和按钮的填充底色",
        ("不可用背景", "disabled bg"),
        "disabled_ctrl",
        "QLineEdit",
    ),
    SemanticColor.BG_MASK: (
        "背景",
        "模态遮罩颜色",
        "打开抽屉或模态对话框时的半透明遮罩",
        ("遮罩", "蒙层", "mask", "overlay"),
        "component_only",
        "Drawer / Dialog",
    ),
    # Interaction
    SemanticColor.BG_HOVER: (
        "交互",
        "悬停高亮背景",
        "鼠标移到导航项、按钮或表格行时的背景",
        ("悬停", "高亮", "hover", "鼠标移入"),
        "nav_item",
        "TopNavigationBar",
    ),
    SemanticColor.BG_PRESSED: (
        "交互",
        "按下反馈背景",
        "鼠标按下导航项、按钮时的即时背景",
        ("按下", "点击反馈", "pressed", "PRESS"),
        "motion:PRESS",
        "CommandButton / PushButton",
    ),
    SemanticColor.BG_SELECTED: (
        "交互",
        "选中态背景",
        "选中导航项或表格行时的底色（须与焦点环区分）",
        ("选中", "激活项", "selected"),
        "nav_item",
        "TopNavigationBar / FluentDataGrid",
    ),
    # Border & Focus
    SemanticColor.BORDER_DEFAULT: (
        "边框与焦点",
        "默认边框颜色",
        "卡片、输入框与通用容器的外边框",
        ("边框", "描边", "border"),
        "input_field",
        "QLineEdit / CardWidget",
    ),
    SemanticColor.BORDER_SUBTLE: (
        "边框与焦点",
        "弱分隔线颜色",
        "列表分隔线、表格网格线等次级线框",
        ("分隔线", "网格线", "细线", "divider"),
        "grid_row",
        "FluentDataGrid",
    ),
    SemanticColor.BORDER_STRONG: (
        "边框与焦点",
        "强调边框颜色",
        "输入框底边与需要强调的容器边界",
        ("粗边框", "底边线", "strong"),
        "input_field",
        "LineEdit",
    ),
    SemanticColor.BORDER_DISABLED: (
        "边框与焦点",
        "禁用边框颜色",
        "不可用控件的弱化边框",
        ("不可用边框", "disabled border"),
        "disabled_ctrl",
        "LineEdit",
    ),
    SemanticColor.FOCUS_RING: (
        "边框与焦点",
        "键盘焦点环颜色",
        "使用 Tab 键切换焦点时围绕控件的高亮框",
        ("焦点", "焦点框", "Tab", "focus", "ring"),
        "focus_ring",
        "所有可聚焦控件",
    ),
    # Status
    SemanticColor.SUCCESS: (
        "状态反馈",
        "成功状态文字",
        "「已同步」「已就绪」等成功提示文字与图标色",
        ("成功", "绿色", "正常", "success"),
        "status_chips",
        "StateBadge",
    ),
    SemanticColor.SUCCESS_BG: (
        "状态反馈",
        "成功状态底色",
        "成功标签或提示条的浅色背景",
        ("成功背景", "success bg"),
        "status_chips",
        "StateBadge",
    ),
    SemanticColor.WARNING: (
        "状态反馈",
        "警告状态文字",
        "「待确认」「需关注」等警告提示文字与图标色",
        ("警告", "黄色", "橙色", "warning"),
        "status_chips",
        "StateBadge",
    ),
    SemanticColor.WARNING_BG: (
        "状态反馈",
        "警告状态底色",
        "警告标签或提示条的背景",
        ("警告背景", "warning bg"),
        "status_chips",
        "StateBadge",
    ),
    SemanticColor.ERROR: (
        "状态反馈",
        "错误状态文字",
        "表单校验错误与异常提示的文字和边框色",
        ("错误", "失败", "红色", "报错", "error"),
        "error_state",
        "FluentForm / LineEdit",
    ),
    SemanticColor.ERROR_BG: (
        "状态反馈",
        "错误状态底色",
        "错误输入框与错误标签的背景色",
        ("错误背景", "报错底色", "error bg"),
        "error_state",
        "FluentForm / LineEdit",
    ),
    SemanticColor.INFO: (
        "状态反馈",
        "信息状态文字",
        "中性提示与同步说明的文字与图标色",
        ("信息", "提示", "蓝色", "info"),
        "status_chips",
        "StateBadge",
    ),
    SemanticColor.INFO_BG: (
        "状态反馈",
        "信息状态底色",
        "信息提示标签与通知条的背景色",
        ("信息背景", "info bg"),
        "status_chips",
        "StateBadge",
    ),
}

# Metric metadata: (group, zhName, description, aliases, previewTarget, associatedWidget)
METRIC_META: Dict[str, Tuple[str, str, str, Tuple[str, ...], str, str]] = {
    # 通用控件 (Controls)
    "controlHeight": ("控件", "通用控件高度", "按钮、输入框等标准控件的默认高度", ("高度", "按钮高度", "输入框高度"), "input_field", "PushButton / LineEdit"),
    "iconSize": ("控件", "通用图标尺寸", "按钮与列表中的默认图标边长", ("图标", "图标大小"), "nav_item", "IconWidget"),
    "spacing": ("控件", "通用控件间距", "同组控件之间的标准间隔", ("间距", "间隔", "gap"), "business_page", "全局布局"),
    "pageMargin": ("布局", "页面外边距", "主页面内容区四周的留白", ("边距", "留白", "margin"), "business_page", "主页面容器"),
    "controlRadius": ("控件", "控件圆角", "按钮、输入框和标签的圆角半径", ("圆角", "按钮圆角", "radius"), "input_field", "PushButton / LineEdit"),
    "overlayRadius": ("控件", "弹层圆角", "下拉菜单、弹窗等浮层的圆角半径", ("圆角", "弹窗圆角", "菜单圆角", "浮层圆角"), "overlay_popup", "RoundMenu / Dialog"),
    "containerRadius": ("控件", "容器圆角", "卡片和内容分组面板的圆角半径", ("圆角", "卡片圆角", "面板圆角"), "surface_layers", "CardWidget"),
    "focusRingWidth": ("控件", "焦点环线宽", "键盘 Tab 聚焦时边框高亮的粗细", ("焦点", "焦点线宽", "边框粗细"), "focus_ring", "所有可聚焦控件"),
    # 表格 (Table / DataGrid)
    "tableRowHeight": ("表格", "数据行高", "表格与列表中每一条数据行的高度", ("行高", "表格行高", "列表行高", "row height"), "grid_row", "FluentDataGrid"),
    "gridHeaderHeight": ("表格", "表头高度", "数据表格顶部列标题栏的高度", ("表头", "行高", "header height"), "grid_row", "FluentDataGrid"),
    "gridFontSize": ("表格", "表格字号", "数据表格单元格文字大小", ("字号", "表格字体"), "grid_row", "FluentDataGrid"),
    "gridCheckColumnWidth": ("表格", "勾选列宽度", "数据表格左侧复选框列的宽度", ("复选列", "列宽"), "grid_row", "FluentDataGrid"),
    # 导航 (Navigation)
    "navBarHeight": ("导航", "导航栏高度", "顶部导航栏整体高度", ("顶栏高度", "导航高度"), "nav_item", "TopNavigationBar"),
    "navItemHeight": ("导航", "导航项高度", "单个导航标签或按钮的高度", ("导航高度", "菜单项高度"), "nav_item", "TopNavigationBar"),
    "navIconSize": ("导航", "导航图标尺寸", "导航项内图标边长", ("导航图标",), "nav_item", "TopNavigationBar"),
    "navIconOnlyWidth": ("导航", "纯图标导航宽度", "折叠为仅图标显示时的导航项宽度", ("折叠宽度",), "component_only", "TopNavigationBar"),
    "navItemMinWidth": ("导航", "导航项最小宽度", "导航项允许收缩到的最小宽度", ("最小宽度",), "nav_item", "TopNavigationBar"),
    "navItemMaxWidth": ("导航", "导航项最大宽度", "导航项允许展开到的最大宽度", ("最大宽度",), "nav_item", "TopNavigationBar"),
    "navItemRadius": ("导航", "导航项圆角", "导航项悬停与选中背景的圆角", ("圆角", "导航圆角"), "nav_item", "TopNavigationBar"),
    "navIconPaddingLeft": ("导航", "导航图标左边距", "导航项图标到左边界的内边距", ("左边距",), "nav_item", "TopNavigationBar"),
    "navIconTextGap": ("导航", "导航图文间距", "导航项图标与文字之间的间距", ("图文间距",), "nav_item", "TopNavigationBar"),
    "navTextPaddingRight": ("导航", "导航文字右边距", "导航项文字到右边界的内边距", ("右边距",), "nav_item", "TopNavigationBar"),
    "navFontSize": ("导航", "导航字号", "导航项文字大小", ("字号", "导航字体"), "nav_item", "TopNavigationBar"),
    "navItemGap": ("导航", "导航项间距", "相邻两个导航项之间的间隔", ("间距",), "nav_item", "TopNavigationBar"),
    "navIndicatorHeight": ("导航", "指示条厚度", "当前选中导航项下方指示条的高度", ("指示条", "下划线", "选中条"), "nav_item", "TopNavigationBar"),
    "navReturnButtonWidth": ("导航", "返回按钮宽度", "导航栏左侧返回按钮宽度", ("返回按钮",), "component_only", "TopNavigationBar"),
    # 命令栏 (CommandBar)
    "commandBarHeight": ("命令栏", "命令栏高度", "工具命令栏的整体高度", ("工具栏高度", "命令栏"), "command_bar", "CommandBar"),
    "commandButtonHeight": ("命令栏", "命令按钮高度", "命令栏内单个动作按钮高度", ("工具按钮高度",), "command_bar", "CommandBar"),
    "commandIconSize": ("命令栏", "命令图标尺寸", "命令栏按钮的图标大小", ("图标",), "command_bar", "CommandBar"),
    "commandIconOnlyWidth": ("命令栏", "纯图标按钮宽度", "命令栏仅显示图标时的按钮宽度", ("按钮宽度",), "component_only", "CommandBar"),
    "commandTightWidth": ("命令栏", "紧凑按钮宽度", "命令栏紧凑模式下的按钮宽度", ("紧凑宽度",), "component_only", "CommandBar"),
    "commandSpacing": ("命令栏", "命令按钮间距", "相邻命令按钮之间的间隔", ("间距",), "command_bar", "CommandBar"),
    "commandItemHeight": ("命令栏", "命令菜单项高度", "溢出菜单中命令项的高度", ("菜单项高度",), "overlay_popup", "CommandBar"),
    "commandFontSize": ("命令栏", "命令栏字号", "命令栏按钮文字大小", ("字号",), "command_bar", "CommandBar"),
    "commandSeparatorSize": ("命令栏", "命令分隔符宽度", "命令栏分组分隔线占用的宽度", ("分隔线",), "component_only", "CommandBar"),
    "commandDragHandleSize": ("命令栏", "拖拽手柄尺寸", "可拖动命令栏左侧抓手的尺寸", ("手柄",), "component_only", "CommandBar"),
    "commandTextPaddingX": ("命令栏", "纯文字水平边距", "仅文字命令按钮的左右内边距", ("内边距",), "command_bar", "CommandBar"),
    "commandIconPaddingLeft": ("命令栏", "图标左边距", "图文命令按钮图标左侧内边距", ("左边距",), "command_bar", "CommandBar"),
    "commandIconTextGap": ("命令栏", "图文间距", "命令按钮内图标与文字的间隔", ("间距",), "command_bar", "CommandBar"),
    "commandTextPaddingRight": ("命令栏", "文字右边距", "图文命令按钮文字右侧内边距", ("右边距",), "command_bar", "CommandBar"),
    "commandTextUnderIconHeight": ("命令栏", "上图下文按钮高度", "图标在文字上方排版时的命令按钮高度", ("按钮高度",), "component_only", "CommandBar"),
    # 抽屉 (Drawer)
    "drawerTitleFontSize": ("抽屉", "抽屉标题字号", "侧边抽屉标题文字大小", ("字号", "抽屉"), "motion:DRAWER", "Drawer"),
    "drawerCloseButtonSize": ("抽屉", "抽屉关闭按钮尺寸", "抽屉右上角关闭按钮的边长", ("关闭按钮",), "motion:DRAWER", "Drawer"),
    "drawerTitleMarginX": ("抽屉", "抽屉标题水平边距", "抽屉标题栏左右内边距", ("边距",), "motion:DRAWER", "Drawer"),
    "drawerTitleMarginY": ("抽屉", "抽屉标题垂直边距", "抽屉标题栏上下内边距", ("边距",), "motion:DRAWER", "Drawer"),
    "drawerBorderRadius": ("抽屉", "抽屉圆角", "侧边抽屉面板边缘的圆角半径", ("圆角", "抽屉圆角"), "motion:DRAWER", "Drawer"),
    # 表单与输入 (Form & Input)
    "inputFontSize": ("表单", "输入框字号", "文本框与数字输入框的文字大小", ("字号", "输入"), "input_field", "LineEdit / SpinBox"),
    "inputPaddingX": ("表单", "输入框水平内边距", "输入文字与左右边框之间的距离", ("内边距", "输入"), "input_field", "LineEdit"),
    "spinStepButtonWidth": ("表单", "微调按钮宽度", "数字输入框右侧增减按钮宽度", ("步进", "微调"), "component_only", "SpinBox"),
    "unitMinWidth": ("表单", "单位标签最小宽度", "带单位输入框右侧单位栏最小宽度", ("单位",), "component_only", "UnitInput"),
    "errorFontSize": ("表单", "错误提示字号", "表单项下方校验报错文字大小", ("报错字号", "错误字号"), "error_state", "FluentForm"),
    "formFieldSpacing": ("表单", "表单项垂直间距", "相邻两个表单字段之间的垂直间隔", ("间距", "表单间距"), "input_field", "FluentForm"),
    "formLabelFontSize": ("表单", "表单标签字号", "表单字段名称文字大小", ("字号", "标签"), "input_field", "FluentForm"),
    "formHelpFontSize": ("表单", "表单帮助字号", "表单字段辅助说明文字大小", ("字号", "说明"), "input_field", "FluentForm"),
    # 布局 (Layout)
    "adaptiveGutter": ("布局", "自适应列间距", "响应式网格中相邻列的间隔", ("间距", "分栏"), "component_only", "AdaptiveLayout"),
    "adaptiveCompactMargin": ("布局", "窄屏页面边距", "紧凑宽度断点下的页面外边距", ("边距", "窄屏"), "component_only", "AdaptiveLayout"),
    "adaptiveExpandedMargin": ("布局", "宽屏页面边距", "宽屏断点下的页面外边距", ("边距", "宽屏"), "component_only", "AdaptiveLayout"),
    "adaptivePanelCollapsedWidth": ("布局", "折叠面板宽度", "可折叠侧栏收起后的宽度", ("侧栏宽度",), "component_only", "AdaptiveLayout"),
    "adaptivePanelHeaderHeight": ("布局", "面板标题栏高度", "自适应面板顶部标题栏高度", ("标题栏",), "component_only", "AdaptiveLayout"),
    "listDetailsListMinWidth": ("布局", "主从列表最小宽度", "主从视图左侧列表的最小宽度", ("列表宽度",), "component_only", "ListDetailsView"),
    "listDetailsListWidth": ("布局", "主从列表默认宽度", "主从视图左侧列表的初始宽度", ("列表宽度",), "component_only", "ListDetailsView"),
    "listDetailsHeaderHeight": ("布局", "主从视图标题高度", "主从视图顶部标题区高度", ("标题高度",), "component_only", "ListDetailsView"),
    "dockTitleHeight": ("布局", "停靠栏标题高度", "停靠面板顶部标题条高度", ("停靠", "标题高度"), "component_only", "DockPanel"),
    "dockTitleFontSize": ("布局", "停靠栏标题字号", "停靠面板标题文字大小", ("停靠", "字号"), "component_only", "DockPanel"),
    # 其他组件 (Other: Badge, Tag, StatusBar, Skeleton, EmptyState, PropertyPanel, CommandPalette)
    "badgeHeight": ("其他组件", "徽章高度", "状态徽章胶囊的默认高度", ("徽章", "状态标签"), "status_chips", "StatusBadge"),
    "badgeFontSize": ("其他组件", "徽章字号", "状态徽章文字大小", ("徽章", "字号"), "status_chips", "StatusBadge"),
    "badgePaddingX": ("其他组件", "徽章水平内边距", "徽章文字左右内边距", ("徽章",), "status_chips", "StatusBadge"),
    "badgeGap": ("其他组件", "徽章内部间距", "徽章图标与文字之间的间距", ("徽章",), "status_chips", "StatusBadge"),
    "badgeDotSize": ("其他组件", "徽章圆点直径", "状态圆点指示器的大小", ("圆点",), "status_chips", "StatusBadge"),
    "badgeIconSize": ("其他组件", "徽章图标尺寸", "状态徽章内部图标边长", ("徽章图标",), "status_chips", "StatusBadge"),
    "tagHeight": ("其他组件", "标签高度", "可关闭标签胶囊的默认高度", ("标签", "tag"), "status_chips", "Tag"),
    "tagFontSize": ("其他组件", "标签字号", "标签内文字大小", ("标签", "字号"), "status_chips", "Tag"),
    "tagPaddingX": ("其他组件", "标签水平内边距", "标签文字左右内边距", ("标签",), "status_chips", "Tag"),
    "tagGap": ("其他组件", "标签内部间距", "标签内图标、文字与关闭按钮的间隔", ("标签",), "status_chips", "Tag"),
    "tagCloseButtonSize": ("其他组件", "标签关闭按钮尺寸", "标签右侧删除按钮的边长", ("标签",), "status_chips", "Tag"),
    "tagIconSize": ("其他组件", "标签图标尺寸", "标签左侧图标边长", ("标签",), "status_chips", "Tag"),
    "statusBarHeight": ("其他组件", "状态栏高度", "窗口底部状态栏高度", ("状态栏",), "component_only", "StatusBar"),
    "statusBarFontSize": ("其他组件", "状态栏字号", "底部状态栏文字大小", ("状态栏", "字号"), "component_only", "StatusBar"),
    "statusBarPaddingX": ("其他组件", "状态栏水平内边距", "底部状态栏左右内边距", ("状态栏",), "component_only", "StatusBar"),
    "statusBarSpacing": ("其他组件", "状态栏项间距", "状态栏内各项之间的间隔", ("状态栏",), "component_only", "StatusBar"),
    "skeletonLineHeight": ("其他组件", "骨架屏条高", "加载占位线条的高度", ("骨架屏", "行高"), "motion:SKELETON", "Skeleton"),
    "skeletonAvatarSize": ("其他组件", "骨架屏头像尺寸", "加载占位圆形头像的直径", ("骨架屏",), "motion:SKELETON", "Skeleton"),
    "skeletonGap": ("其他组件", "骨架屏间距", "多行加载占位条之间的间隔", ("骨架屏",), "motion:SKELETON", "Skeleton"),
    "stateIconSize": ("其他组件", "空状态图标尺寸", "空页面或异常提示插图图标大小", ("空状态",), "component_only", "StateView"),
    "stateTitleFontSize": ("其他组件", "状态标题字号", "示例或空状态主标题字号", ("标题字号",), "business_text", "StateView"),
    "stateDescFontSize": ("其他组件", "状态说明字号", "空状态或提示卡片正文大小", ("说明字号",), "business_text", "StateView"),
    "stateMaxWidth": ("其他组件", "状态内容最大宽度", "空状态居中内容块的最大宽度", ("最大宽度",), "component_only", "StateView"),
    "statePadding": ("其他组件", "状态容器内边距", "空状态或提示块四周内边距", ("内边距",), "component_only", "StateView"),
    "propertyGroupHeight": ("其他组件", "属性组标题高度", "属性面板折叠分组标题行高度", ("属性面板", "行高"), "component_only", "PropertyPanel"),
    "propertyLabelMinWidth": ("其他组件", "属性标签最小宽度", "属性面板左侧键名列的最小宽度", ("属性面板",), "component_only", "PropertyPanel"),
    "propertyResetButtonSize": ("其他组件", "属性重置按钮尺寸", "属性面板单项重置按钮边长", ("属性面板",), "component_only", "PropertyPanel"),
    "paletteWidth": ("其他组件", "命令面板宽度", "快捷命令搜索面板的宽度", ("命令面板", "搜索面板"), "component_only", "CommandPalette"),
    "paletteMaxHeight": ("其他组件", "命令面板最大高度", "快捷命令面板列表最大高度", ("命令面板",), "component_only", "CommandPalette"),
    "paletteItemHeight": ("其他组件", "命令面板项高度", "快捷命令面板单行结果高度", ("命令面板", "行高"), "component_only", "CommandPalette"),
    "paletteSearchHeight": ("其他组件", "命令面板搜索框高度", "快捷命令面板顶部输入栏高度", ("命令面板",), "component_only", "CommandPalette"),
    "paletteFontSize": ("其他组件", "命令面板字号", "快捷命令面板主文字大小", ("命令面板", "字号"), "component_only", "CommandPalette"),
    "paletteMetaFontSize": ("其他组件", "命令面板辅助字号", "快捷命令面板快捷键与描述文字大小", ("命令面板",), "component_only", "CommandPalette"),
    "palettePadding": ("其他组件", "命令面板内边距", "快捷命令面板容器内边距", ("命令面板",), "component_only", "CommandPalette"),
    "paletteIconSize": ("其他组件", "命令面板图标尺寸", "快捷命令面板每项图标大小", ("命令面板",), "component_only", "CommandPalette"),
}

METRIC_GROUP_ORDER: Tuple[str, ...] = (
    "控件",
    "导航",
    "命令栏",
    "表单",
    "表格",
    "抽屉",
    "布局",
    "其他组件",
)

COLOR_GROUP_ORDER: Tuple[str, ...] = (
    "主题色",
    "文字",
    "背景",
    "边框与焦点",
    "交互",
    "状态反馈",
)

# Priority order for common metrics within each group
_PRIORITY_METRIC_KEYS: Tuple[str, ...] = (
    "controlHeight",
    "controlRadius",
    "overlayRadius",
    "containerRadius",
    "spacing",
    "iconSize",
    "focusRingWidth",
    "tableRowHeight",
    "gridHeaderHeight",
    "gridFontSize",
    "navBarHeight",
    "navItemHeight",
    "navItemRadius",
    "navIndicatorHeight",
    "commandBarHeight",
    "commandSpacing",
    "inputPaddingX",
    "formFieldSpacing",
    "errorFontSize",
    "drawerCloseButtonSize",
    "pageMargin",
)


@dataclass(frozen=True)
class SettingEntry:
    """Unified metadata descriptor for a single design setting."""

    key: str
    path: str
    category: str
    group: str
    zhName: str
    description: str
    aliases: Tuple[str, ...]
    unit: str = ""
    bounds: Optional[Tuple[int, int]] = None
    saveScope: str = "draft_json"  # "basic_config" | "draft_json"
    previewTarget: str = "business_page"
    associatedWidget: str = ""
    kind: str = "metric"

    @property
    def fullPathLabel(self) -> str:
        cat_lbl = CATEGORY_LABELS.get(self.category, self.category)
        if self.group and self.group != cat_lbl:
            return f"{cat_lbl} / {self.group} / {self.zhName}"
        return f"{cat_lbl} / {self.zhName}"

    @property
    def saveScopeLabel(self) -> str:
        if self.saveScope == "basic_config":
            return "可写入基础配置"
        return "当前应用、JSON"


def build_setting_catalog() -> List[SettingEntry]:
    """Construct the complete unified catalog covering all settings in the designer."""
    entries: List[SettingEntry] = []

    # Common top-level entries
    entries.extend(
        [
            SettingEntry(
                key="baseTheme",
                path="baseTheme",
                category="common",
                group="外观",
                zhName="外观模式",
                description="切换应用的浅色、深色或跟随系统外观",
                aliases=("浅色", "深色", "暗黑", "主题模式", "明暗", "light", "dark", "theme", "baseTheme"),
                saveScope="basic_config",
                previewTarget="business_page",
                kind="enum",
            ),
            SettingEntry(
                key="accentColor",
                path="accentColor",
                category="common",
                group="主题色",
                zhName="主题色",
                description="用于主按钮、选中标记和焦点边框",
                aliases=("强调色", "主色", "配色", "颜色", "accent", "themeColor", "accentColor"),
                saveScope="basic_config",
                previewTarget="accent_btn",
                kind="accent",
            ),
            SettingEntry(
                key="density",
                path="density",
                category="common",
                group="密度",
                zhName="界面密度",
                description="整体调整控件高度、表格行高与间距",
                aliases=("紧凑", "标准", "宽松", "疏密", "尺寸", "density"),
                saveScope="draft_json",
                previewTarget="grid_row",
                kind="density",
            ),
            SettingEntry(
                key="fontFamilies",
                path="fontFamilies",
                category="fonts",
                group="字体",
                zhName="字体与回退顺序",
                description="应用于全库界面文字与 QSS 字体家族",
                aliases=("字体", "字体栈", "微软雅黑", "宋体", "等宽", "font", "fontFamilies"),
                saveScope="basic_config",
                previewTarget="font_sample",
                kind="font",
            ),
            SettingEntry(
                key="materialMode",
                path="materialMode",
                category="common",
                group="材质",
                zhName="窗口材质",
                description="选择自动、实色、云母、云母 Alt、亚克力或高对比度表面",
                aliases=("自动", "实色", "云母", "云母 Alt", "亚克力", "高对比度", "背景材质", "auto", "mica", "mica_alt", "acrylic", "material"),
                saveScope="draft_json",
                previewTarget="material",
                kind="material",
            ),
            SettingEntry(
                key="reducedMotion",
                path="reducedMotion",
                category="common",
                group="动效",
                zhName="减少动效",
                description="开启后所有动作实际时长为 0 ms，直接展示终态",
                aliases=("关闭动画", "无动效", "减弱动态效果", "reduced motion", "reducedMotion"),
                saveScope="draft_json",
                previewTarget="motion_policy",
                kind="bool",
            ),
        ]
    )

    # Colors (all 29 SemanticColor members)
    colors_by_group: Dict[str, List[SettingEntry]] = {g: [] for g in COLOR_GROUP_ORDER}
    for tok in SemanticColor:
        meta = COLOR_META.get(tok)
        if meta is None:
            grp, zh, desc, aliases, ptarget, assoc = (
                "其他",
                tok.name,
                f"语义颜色 {tok.name}",
                (tok.name,),
                "business_page",
                "",
            )
        else:
            grp, zh, desc, aliases, ptarget, assoc = meta
        colors_by_group.setdefault(grp, []).append(
            SettingEntry(
                key=tok.name,
                path=f"colors.{tok.name}",
                category="colors",
                group=grp,
                zhName=zh,
                description=desc,
                aliases=aliases + (tok.name, tok.value),
                saveScope="draft_json",
                previewTarget=ptarget,
                associatedWidget=assoc,
                kind="color",
            )
        )
    for grp in COLOR_GROUP_ORDER:
        entries.extend(colors_by_group.get(grp, []))
    for grp, items in colors_by_group.items():
        if grp not in COLOR_GROUP_ORDER:
            entries.extend(items)

    # Metrics (all DENSITY_METRICS keys)
    all_metric_keys = sorted({k for d in DENSITY_METRICS.values() for k in d.keys()})
    prio_idx = {k: i for i, k in enumerate(_PRIORITY_METRIC_KEYS)}
    metrics_by_group: Dict[str, List[SettingEntry]] = {g: [] for g in METRIC_GROUP_ORDER}
    for key in sorted(all_metric_keys, key=lambda k: (prio_idx.get(k, 999), k)):
        meta = METRIC_META.get(key)
        if meta is None:
            grp, zh, desc, aliases, ptarget, assoc = (
                "其他组件",
                key,
                "逻辑像素尺寸",
                (key,),
                "component_only",
                "",
            )
        else:
            grp, zh, desc, aliases, ptarget, assoc = meta
        bounds = METRIC_BOUNDS.get(key, DEFAULT_METRIC_RANGE)
        metrics_by_group.setdefault(grp, []).append(
            SettingEntry(
                key=key,
                path=f"metrics.{key}",
                category="metrics",
                group=grp,
                zhName=zh,
                description=desc,
                aliases=aliases + (key,),
                unit="px",
                bounds=bounds,
                saveScope="draft_json",
                previewTarget=ptarget,
                associatedWidget=assoc,
                kind="metric",
            )
        )
    for grp in METRIC_GROUP_ORDER:
        entries.extend(metrics_by_group.get(grp, []))
    for grp, items in metrics_by_group.items():
        if grp not in METRIC_GROUP_ORDER:
            entries.extend(items)

    # Motion (all 7 MotionToken members)
    for tok in MotionToken:
        zh, desc, play_hint = MOTION_LABELS[tok]
        entries.append(
            SettingEntry(
                key=tok.name,
                path=f"motionMs.{tok.name}",
                category="motion",
                group="动效",
                zhName=zh,
                description=desc,
                aliases=(zh, play_hint, tok.name, tok.value, "动效", "时长", "毫秒", "ms"),
                unit="ms",
                bounds=MOTION_DURATION_RANGE,
                saveScope="draft_json",
                previewTarget=f"motion:{tok.name}",
                associatedWidget="",
                kind="motion",
            )
        )

    return entries


CATALOG_ENTRIES: Tuple[SettingEntry, ...] = tuple(build_setting_catalog())
CATALOG_BY_PATH: Dict[str, SettingEntry] = {e.path: e for e in CATALOG_ENTRIES}
CATALOG_BY_KEY: Dict[str, SettingEntry] = {}
for _e in CATALOG_ENTRIES:
    CATALOG_BY_KEY.setdefault(_e.key, _e)


def entry_for_diff_path(path: str) -> Optional[SettingEntry]:
    """Resolve a diff_drafts path (including colors.X.light/dark) to its SettingEntry."""
    if path in CATALOG_BY_PATH:
        return CATALOG_BY_PATH[path]
    if path.startswith("colors."):
        parts = path.split(".")
        if len(parts) >= 2:
            return CATALOG_BY_PATH.get(f"colors.{parts[1]}")
    return None


def entry_save_scope_label(path: str) -> str:
    root = path.split(".", 1)[0]
    if root in BASIC_CONFIG_FIELDS:
        return "可写入基础配置"
    return "当前应用、JSON"


def human_diff_label(path: str) -> str:
    """Return friendly Chinese label for a diff_drafts path."""
    entry = entry_for_diff_path(path)
    if path.startswith("colors.") and path.endswith(".light"):
        name = entry.zhName if entry else path
        return f"{name}（浅色）"
    if path.startswith("colors.") and path.endswith(".dark"):
        name = entry.zhName if entry else path
        return f"{name}（深色）"
    if entry is not None:
        return entry.zhName
    return path


def search_catalog(
    query: str,
    *,
    entries: Optional[List[SettingEntry]] = None,
) -> List[SettingEntry]:
    """Search across all categories with case-insensitive English and exact-match ranking."""
    pool = entries if entries is not None else list(CATALOG_ENTRIES)
    needle = query.strip().lower()
    if not needle:
        return pool

    scored: List[Tuple[int, int, SettingEntry]] = []
    for idx, e in enumerate(pool):
        zh_low = e.zhName.lower()
        key_low = e.key.lower()
        path_low = e.path.lower()
        full_low = e.fullPathLabel.lower()
        desc_low = e.description.lower()
        aliases_low = [a.lower() for a in e.aliases]

        score: Optional[int] = None
        if needle == key_low or needle == zh_low:
            score = 0
        elif needle == path_low:
            score = 1
        elif needle in aliases_low:
            score = 1 if e.key == "tableRowHeight" and needle == "行高" else 2
        elif zh_low.startswith(needle) or key_low.startswith(needle):
            score = 3
        elif any(a.startswith(needle) for a in aliases_low):
            score = 4
        elif needle in zh_low:
            # Prefer exact table row height when user searches "行高"
            score = 5 if e.key == "tableRowHeight" and needle == "行高" else 6
        elif needle in key_low:
            score = 7
        elif any(needle in a for a in aliases_low):
            score = 8
        elif needle in full_low:
            score = 9
        elif needle in path_low:
            score = 10
        elif needle in desc_low:
            score = 11

        if score is not None:
            scored.append((score, idx, e))

    scored.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in scored]
