# 更新日志

## v1.11.3.post2 (2026-12-26)

> 正式发布版本 `1.11.3.post2`（Git Tag: `v1.11.3.post2`，基于上游 `v1.11.3` 与 `1.11.3.post1`）。
>
> - GitHub Release：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post2
> - PyPI：https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post2/
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post2/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post2_x64.exe

参阅 [M10–M17 集成验收记录与各专项指南](docs/设计文档/M10-M17集成验收记录.md)、[Liber Gallery 使用指南](docs/设计文档/Liber%20Gallery%20使用指南.md) 与 [M13 Fluent 设计体系与主题设计器使用指南](docs/设计文档/M13Fluent设计体系与主题设计器使用指南.md)。

### 新增与改进（M10–M17）
* **M10 稳定性与工程治理**：提供 Vispy 加载任务句柄、按路径等待文件释放和全部任务排空通知；统一静态版本源至 `qfluentwidgets/_version.py` 并新增资源一致性检查、干净 wheel 构建/双环境验证及 CI 工作流。
* **M11 启动性能与资源优化**：延迟加载图像处理依赖（导入基础控件不再预载 NumPy/PIL/SciPy/colorthief），增加 QSS 与 SVG 缓存、Gallery 页面复用策略及性能基准。
* **M12 核心架构与兼容迁移**：拆分资产读取器、数据网格、命令栏、布局与菜单，保留原导入路径并增加公开 API 快照校验。
* **M13 Fluent 设计体系与主题设计器**：新增主题设计器（`ThemeDesignerWidget` / `ThemeDesignerDialog`）、设计令牌批量更新与版本计数、主题草稿 JSON 导入/导出/校验与 WCAG 对比度审计。
* **M14 数据与工作区**：新增分页数据源、安全过滤 AST、表单绑定、文档标签、停靠布局恢复、任务/日志/通知中心与工作区管理工具。
* **M15 工程可视化**：新增分块点云流式读取、LOD 与内存预算、真实表面拾取、测量与场景工程；OBJ、XYZ 和 LAS 扩展读取器需显式注册。
* **M16 AI 交互组件 2.0**：新增多会话工作区，支持事件协调、离线回放、虚拟化长消息列表、工具审批和附件卡片。
* **M17 开发者生态与离线交付**：在 Liber Gallery 中为 `NumberBox`、`FluentDataGrid` 和 `EChartsWidget` 增加延迟加载的属性编辑器，提供项目模板、示例校验、`m17_devtools.py` 工具与离线发布演练流程。

### Liber Gallery G1–G5 重构与暗色主题适配
* 统一桌面 Gallery 重构为 **13 个功能类别 + 控件级入口**（兼容 **53 个原始演示**：17 官方 + 5 增强 + 31 二开，拆分为 **179 个控件级入口**），提供常驻搜索框、来源筛选（全部来源 / 官方 / 增强 / 二开）、重置与属性编辑页。
* 保留 `selectEntry()` / `entrySelected` / `currentPreview()` 与 `examples/gallery/demo.py` 旧入口兼容（默认转发至统一 Gallery，`--legacy` 仍可启动上游旧版）。
* 完成 Gallery 暗色主题全面适配，将原生 Qt 控件迁移至 `qfluentwidgets` 控件（含 M14 工作区/数据工作区演示与子组件暗色适配）。

### M13 主题设计器双区重构与原生窗口材质
* 重构主题设计器为双区布局（左侧设置 + 右侧实时预览 + 固定底栏）与三档响应式断点，提供 100% 中文统一设置目录（29 颜色 + 99 尺寸 + 7 动效 + 6 常用）与行内展开编辑。
* 新增全部 7 类动效上下文单次演示舞台（分段滑块 `0–5000 ms`）、隔离草稿局部求值、显式槽位清除（浅/深色 `ACCENT` 独立回退）、导入合并/替换差异预览与外部修改三方冲突检测。
* 全面采用 Fluent `SpinBox`、`ScrollArea`、`ComboBox`、`DropDownPushButton` + `RoundMenu`，明确标注右侧「预览示例 · 项目管理」为模拟示例页；在 Windows 上支持真实 DWM **Mica / Acrylic** 窗口材质实时预览、安全纯色降级与取消恢复。

### Windows 原生标题栏暗色同步
* 普通 `QWidget` / `QDialog` 原生边框窗口随 `qfluentwidgets` 主题自动同步 Windows 11/10 DWM 暗色标题栏（`DWMWA_USE_IMMERSIVE_DARK_MODE`）。
* 在 `qfluentwidgets` 顶层导出公共 API：`applyNativeWindowFrameTheme`、`syncNativeWindowFrames`、`installNativeWindowFrameSync`（非 Windows 与离屏平台安全空操作）。

### 修复
* 修复 `FluentIcon.STOP_WATCH` 深浅主题资源路径大小写不一致问题（保持枚举名与值不变，映射到 `Stopwatch_black.svg` / `Stopwatch_white.svg`）。
* `qfluentwidgets.hybrid` 包入口自动导入 `resource_qml`，支持仅导入 `FluentHybridWindow` 或 `HybridSplashScreen` 即可读取全部 4 个 QML 和 2 个 QSS。
* 修复 `Drawer` 关闭按钮布尔参数槽签名、`DrawerWindow` 主题背景与内容样式、`FluentHybridWindow` 在 Qt 6.12+ Windows 下的 QRhi/OpenGL 冲突（标题栏与侧栏空白）以及 `examples/workspace/m14_workspace_demo.py` 中 `density()` 导入错误。
* 修复 Gallery 导航类别切换、待决搜索、加载重入、清理后陈旧 `entrySelected` 与文档站搜索 `ESC` 徽章字号及静态页标题层级。

### 兼容性提示
* Hybrid 多窗口各自持有通信桥。自定义 QML 如使用全局 `FluentUI.Bridge`，请改用窗口上下文属性 `bridge`。
* 新增工作区与多会话组件从 `qfluentwidgets.components` 下的 `data_workspace`、`workspace` 和 `conversations` 子包显式导入。

### 工程化与分发
* 统一静态版本源至 `qfluentwidgets/_version.py`，`setup.py` 与运行时包入口共用且构建时不导入 Qt。
* 新增 `scripts/check_resources.py` 资源一致性检查脚本、`scripts/build_and_verify_wheel.py` 干净构建及双环境 wheel 验证脚本与 CI 工作流（`.github/workflows/tests.yml`、`resources.yml`、`build-wheel.yml`、`release.yml`）。
* 清理 6 个已确认无引用的历史备份及 `untitled.ui` 文件，补充 `.gitignore` 备份规则。
* 预编译 **Gallery Windows x64 安装包**（`PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post2_x64.exe`）现随 GitHub Releases 按版本分发；本地仍可使用 `packaging/build_gallery_installer.py` 构建。

## v1.11.3.post1

> 历史基线版本（对齐 `upstream/PySide6` 的 `v1.11.3`，含早期二开扩展与 M1–M9 增强能力）。

## v1.11.3

### 修复
* 修复 macOS 上 ToolTip 原生阴影渲染异常问题 (#1106)
* 修复下拉菜单按钮禁用样式问题
* 修复 Pivot 导航项位置问题


# v1.11.2
### 新组件
* 添加自适应流失布局 `AdaptiveFlowLayout`

### 新特性
* 添加设置 AcrylicBrush 最大图片分辨率的功能

### 修复
* 修复 `FastCalendarPicker` 无法选择部分日期的问题

## v1.11.0
### 新组件
* 添加 `FluentTitleBarButton`

### 新特性
* 添加波兰语翻译
* 优化平滑滚动算法在高分屏下的性能


## v1.10.5
### 新组件
* 添加 `FluentWidget` 组件


## v1.10.3
### 新特性
* 添加侧边导航菜单折叠状态记忆功能
* 优化 `NavigationBar` 指示器动画

## v1.10.0
### 新组件
* 添加 `NavigationUserCard` 组件

### 新特性
* 添加侧边导航栏分组标题功能
* 添加日期时间组件连续滚动功能
* 优化侧边导航栏和 `Pivot` 的指示器滑动动画
* 重载 FluentWindow 添加子界面方法

### 修复
* 修复工具提示抢占焦点的问题

## v1.9.2

### 新特性
* 添加 `ExpandGroupSettingCard` 快捷插入分组的功能

### 修复
* 修复多列树状组件的背景绘制问题
* 修复 `FluentWindow` 使用 WebEngine 的背景问题

## v1.9.1

### 修复
* 修复圆角菜单样式问题
* 修复工具提示窗口置顶问题
* 修复样式表管理器的遍历问题
* 修复颜色对话框的光标位置问题
* 修复文件夹设置卡的字体颜色问题

## v1.9.0

### 新特性
* 添加自定义组件库字体的功能

### 修复
* 修复按钮图标为空时的布局问题
* 修复菜单快捷键文本被截断的问题
* 修复 macOS 下主题监听器无效的问题
* 修复 `InfoBar` 打包之后报错 RuntimeError 的问题

## v1.8.7

### 修复
* 修复多列树状组件的背景重叠问题

## v1.8.6
### 新组件
* 添加支持数据模型的下拉框 `ModelComboBox`
* 添加支持数据模型的可编辑下拉框 `EditableModelComboBox`

### 修复
* 修复手风琴组件折叠问题
* 修复表格组件设置文本颜色报错的问题

## v1.8.4
### 新特性
* 动态显示侧边导航界面的滚动条

### 修复
* 修复头像组件更像图像后的尺寸问题
* 修复动态添加侧边导航子菜单项时的布局问题

## v1.8.3
### 修复
* 修复播放栏的时间格式化问题
* 修复子菜单在屏幕边缘覆盖父菜单的问题

## v1.8.2
### 新特性
* 添加禁用 `FluentWindow` 弹出动画的功能
* 添加自定义滚动条颜色和显示模式的功能

### 修复
* 修复 `Flyout` 在 macOS 下无法使用中文输入法的问题
* 修复树状组件没有响应鼠标悬浮的问题
* 修复点击 `TreeView` 箭头无法收缩的问题

## v1.8.1
### 修复
* 修复图标字体模糊的问题

## v1.8.0
### 新特性
* 添加对图标字体的支持
* 添加自定义视图组件选中颜色的功能
* 添加自定义开关按钮文本颜色的功能
* 添加自定义数字框聚焦状态底部边框颜色的功能
* 添加自定义侧边导航选中颜色的功能
* 添加自定义顶部导航栏指示器颜色的功能
* 添加自定义树状侧边导航指示器颜色的功能
* 添加自定义日期时间选择器背景颜色的功能
* 添加自定义复选框文本颜色的功能
* 添加自定义单选按钮选中状态指示器颜色的功能
* 添加自定义滑动条选中状态指示器颜色的功能
* 添加自定义开关按钮选中状态指示器颜色的功能
* 添加自定义复选框选中状态指示器颜色的功能
* 添加 `ScrollArea` 设置平滑滚动模式的接口
* 添加自定义输入框聚焦状态底部边框颜色的功能
* 添加拖拽遮罩对话框的功能

## 修复
* 修复 `TreeWidget` 单击箭头无法折叠的问题
* 修复 `FastCalendarPicker` 关闭之后界面无响应的问题

## v1.7.7
### 新特性
* 添加西班牙语翻译

### 修复
* 修复编辑框的补全问题

## v1.7.6
### 新特性
* 添加移除 `FluentWindow` 子界面的功能
* 添加重置日历和时间选择器的功能

## v1.7.5
### 新特性
* 添加 `InfoBar` 桌面通知功能
* 更新工具提示样式

### 修复
* 修复菜单无法显示工具提示的问题 ([#1053](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1053))
* 修复多媒体组件播放按钮重复触发的问题 ([#1054](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1054))
* 修复 `HyperlinkButton` 禁用状态下的图标颜色问题 ([#1038](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1038))

## v1.7.4
### 新组件
* 添加 `SimpleExpandGroupSettingCard`

### 新特性
* 添加禁用下拉框选项的功能 ([#1026](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1026))

### 修复
* 修复侧边导航栏的触控板滚动问题
* 修复导航栏在展开子项时无法自动扩展问题 ([#1029](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1029))
* 修复 `FastCalendarPicker` 无法选择第一个日期的问题 ([#1028](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1028))

## v1.7.3

### 修复
* 修复表格项工具提示没有及时隐藏的问题

## v1.7.2
### 新特性
* 重绘单选按钮 ([#1010](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1010))
* 添加表格项工具提示 ([#1017](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1017))
* 添加输入框的 Error 状态 ([#1012](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1012))

### 修复
* 修复 InfoBar 会导致主进程退出的问题 ([#1006](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1006))
* 修复 macOS 深色模式下对话框的确定按钮显示聚焦框的问题 ([#1014](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1014))


## v1.7.1
### 新特性
* 添加头像组件显示名称的功能

### 修复
* 修复 macos 下 Pivot 的布局问题
* 修复 FlipView 圆角被视口挡住的问题 ([#995](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/995))
* 修复表格和列表组件设置不可选中模式不起作用的问题 ([#992](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/992))
* 修复 ExpandSettingCard 标签样式受到父级样式表影响的问题 ([#993](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/993))
* 修复 ExpandGroupSettingCard 动态删减组件时的高度计算问题 ([#1002](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/1002))

## v1.7.0
### 新组件
* 添加快速日历选择器 `FastCalendarPicker` ([#983](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/983))
* 添加富文本浏览器 `TextBrowser` ([#972](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/972))

### 新特性
* 添加系统主题监听器 ([#954](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 添加下拉框 activated 信号 ([#978](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/978))
* 添加输入框自定义动作的功能 ([#987](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/987))
* 添加点击遮罩关闭对话框的功能 ([#957](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/957))
* 添加对话框验证表单数据的接口 ([#967](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/967))
* 添加 ImageLabel 设置任意分辨率的功能
* 添加设置 Pivot 和 BreadcrumbBar 导航项文本的功能

### 修复
* 修复内存泄漏问题 ([#963](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954), [#977](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复遮罩对话框颜色问题 ([#964](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复清空菜单不彻底的问题 ([#988](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复二级菜单显示位置错误问题 ([#844](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复 IconInfoBadge.info 位置错误 ([#950](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复 ExpandLayout 坐标计算问题 ([#941](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复 SegmentedWidget.clear 报错的问题 ([#975](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))
* 修复手风琴设置卡滚动事件被拦截的问题 ([#945](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/954))

## v1.6.0
### 新组件
* 添加分组卡片组件 `GroupHeaderCardWidget` ([#920](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/920))

### 新特性
* 添加俄罗斯语翻译文件 ([#923](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/923))
* 添加滚动区域透明背景接口 ([#912](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/912))
* 添加 Pivot 当前选项变化信号 ([#908](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/908))
* 添加 FlowLayout 插入组件的功能 ([#886](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/886))
* 添加 FlipView 惰性加载图片的功能 ([#907](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/907))
* 添加自定义侧边导航栏文本颜色的功能 ([#826](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/826))
* 更新 FluentWindow 浅色模式下的默认背景颜色 ([#928](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/928))
* 添加自定义 `FluentIconBase` 亮暗模式颜色的功能 ([#927](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/927))


### 修复
* 修复滚动事件被拦截的问题
* 修复 Pivot 指示器位置问题 ([#888](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/888))
* 修复 VideoWidget 停止播放的问题 ([#143](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/143))
* 修复 SegmentedWidget 图标偏移的问题 ([#888](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/888))
* 修复对话框报错 `QPainter::begin` 的问题 ([#867](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/867))
* 修复 MessageBoxBase 重复触发信号的问题 ([#915](https://github.com/zhiyiYo/PyQt-Fluent-Widgets/issues/915))