# 更新日志

## v2.1.2 (2026-12-31)

> Windows 对话框关闭时 HWND 误重建修复补丁版（PyPI: `PySide6-Fluent-Kit==2.1.2`，配套 `PySide6-Frameless-Kit==1.0.2`）。

* **Windows 原生框架生命周期修复**：`fluentkit/common/theme_a11y.py` 统一通过 `internalWinId()` 解析原生窗口句柄，在对话框关闭/销毁的瞬态 `WinIdChange` 中（`windowHandle` 已存在但 `internalWinId()` 为 0）跳过主题同步，避免同级控件被提升为残留原生子 HWND；事件过滤器与批量同步仅处理已创建的窗口，保留显式 API 对未显示无父级顶层窗口的创建路径；`DWMMenu` 的 `WinIdChange` 阴影处理避免 `winId()` 重入。
* **回归测试**：`tests/test_native_frame_theme.py` 新增关闭期 apply/filter/sync、菜单生命周期及真实 Windows 环境下 `FluentWindow` 对话框关闭场景回归测试。

## v2.1.1 (2026-12-31)

> PyPI 元数据与搜索发现优化补丁版（PyPI: `PySide6-Fluent-Kit==2.1.1`，配套 `PySide6-Frameless-Kit==1.0.2`）。

* **PyPI 与包元数据**：扩充 `setup.py` 的 keywords、description、classifiers 与 project_urls（English Documentation、Changelog、Releases）；README 增加 PyPI/下载/Release/Docs/License 徽章、Qt 6 / WinUI 3 / Windows 11 Mica·Acrylic 关键词以及英文文档站与 llms.txt 入口。
* **文档站搜索发现**：新增英文落地页 `/en/`（含 hreflang 与 FAQPage/SoftwareApplication JSON-LD）、`llms.txt`、Atom 更新订阅 `feed.xml`、IndexNow 验证文件与 Pages 部署后自动提交脚本；首页与全部静态页补充 SoftwareApplication / BreadcrumbList / FAQPage 结构化数据、og:image 与 hreflang；首页加入 Bing Webmaster Tools `msvalidate.01` 验证标记。
* **测试稳定性**：Linux CI 无中文字体环境下的自动展开宽度字体回归改用 ASCII 标签，修复 Ubuntu Full 作业误判。
* **Gallery 打包图标修复**：打包脚本、Inno Setup 默认图标与冻结入口 `packaging/gallery_entry.py` 统一改用新的多尺寸 Liber Gallery 图标（`examples/liber_gallery/assets/gallery_icon.ico`，含 256px），移除旧 `packaging/assets/gallery.ico`，修复安装包与 `LiberGallery.exe` 仍显示旧图标的问题。

## v2.1.0 (2026-12-31)

> 窗口材质合成、标题栏与自适应导航增强版本（PyPI: `PySide6-Fluent-Kit==2.1.0`，配套 `PySide6-Frameless-Kit==1.0.2`）。

* **窗口材质与标题栏修复**：Qt 6.10+ 恢复 `Qt.NoTitleBarBackgroundHint` 基线标志并在原生 HWND 上清除 `WS_SYSMENU`，同时消除右上角最小化/最大化/关闭按钮重影与 `Mica` / `Mica Alt` / `Acrylic` 原生透明合成回归；修复 Filled 侧栏填充样式与窄窗 MENU 浮层背景（保持不透明圆角抽屉）；`DrawerWindow` 接入统一材质控制器，Hybrid 窗口材质刷新改走统一策略；侧栏与窄窗 MENU 统一从完整标题栏下方开始布局（覆盖 `FluentWindow`、`SplitFluentWindow`、`FilledFluentWindow`、`FilledSplitFluentWindow`）。
* **导航自适应（可选开启）**：`FluentWindow`、`SplitFluentWindow`、`FilledFluentWindow`、`FilledSplitFluentWindow` 新增 `autoResizeNavigation=False`、`autoExpandWidth=False`、`autoDetectContentMinimumWidth=False` 构造参数；`NavigationPanel` / `NavigationInterface` 支持按条目内容自动计算展开宽度（`effectiveExpandWidth`）、按内容最小宽度自动计算展开/折叠阈值（`setAutoDetectContentMinimumWidthEnabled`、`getAutoResizeRange`）并在窗口缩放时自动展开或折叠（迟滞区间防抖）；`NavigationWidget` / `NavigationTreeWidget` 支持逐实例 `setExpandWidth()`。
* **Liber Gallery**：新增自适应侧栏宽度、窗口缩放与内容最小宽度约束演示（支持 `autoResizeNavigation` / `autoExpandWidth` / `autoDetectContentMinimumWidth` 开关）；更新 Liber Gallery 图标，启动时居中窗口并设置 Windows 任务栏 AppUserModelID 与窗口图标；补充窗口标题栏/导航回归与云母/亚克力窄窗材质测试。
* **文档与验收**：新增《窗口标题栏重影与窄窗口导航展开问题排查记录》《云母与亚克力材质问题排查记录》以及 `scripts/verify_material_desktop_pixels.py` 桌面像素验收脚本（含激活态诊断与故障注入对照）；同步更新 README、升级指南、M17 兼容矩阵与在线文档站。

## v2.0.2 (2026-12-30)

> 打包隔离、配置迁移保护、国际化回退与文档清理修订版（PyPI: `PySide6-Fluent-Kit==2.0.2`，配套 `PySide6-Frameless-Kit==1.0.2`）。

* **打包防回归与严格审计**：`setup.py` 新增隔离临时目录的 `_CleanStageBdistWheel` 并在生成后以原子替换落盘、校验顶层白名单与 `ZipInfo.orig_filename`，防止已有 `build/lib/` 旧缓存污染 wheel（不删除用户缓存）；统一收紧 `scripts/build_and_verify_wheel.py`、`scripts/verify_m29_release_candidate.py`、`scripts/check_resources.py` 的全归档顶层白名单与 `dist-info` 身份审计；`packaging/build_gallery_installer.py` 补齐复制后 `framelesskit` 关键文件校验。
* **配置迁移与国际化修复**：`QConfig` 自动迁移旧组 `QFluentWidgets` 至 `FluentKit`（新组键值优先），首次 `save()` 前自动备份原文件至 `<config>.legacy-backup`；`FluentTranslator` 新增语言级回退，修复 `ar_EG` / `ar_SA` 等阿拉伯语区域无法加载 `ar_AR.qm` 的问题，并清理失败的 translator 实例。
* **文档、链接与测试清理**：修正 `docs/site/`、`README`、`docs/README_zh.md`、`docs/source/quick-start.rst`、升级指南与兼容矩阵中的版本、下载入口、共存/污染修复指引与历史链接；修复 `hybrid-window.html` SEO 残句；`tests/test_m15_project.py` 改为自包含真实联测；清理 11 个已淘汰且无引用的旧手工脚本并新增清理回归测试。

## v2.0.1 (2026-12-30)

> 干净重打包修订版（PyPI: `PySide6-Fluent-Kit==2.0.1`，配套 `PySide6-Frameless-Kit==1.0.1`）。

* **打包修复**：
  * `setup.py` 收紧包发现为 `setuptools.find_packages(include=["fluentkit", "fluentkit.*"])`，并清理旧 `build/lib/` 缓存，修复 `2.0.0` wheel 误包含旧包 `qfluentwidgets` 的问题。
  * 依赖更新为干净重打包的 `PySide6-Frameless-Kit==1.0.1`。

## v2.0.0 (2026-12-30)

> 全面独立命名与版本化迁移版本（GitHub: `liberalchang/PySide6-Fluent-Kit`，PyPI: `PySide6-Fluent-Kit`，导入名: `fluentkit`）。
>
> - GitHub Release：https://github.com/liberalchang/PySide6-Fluent-Kit/releases/tag/v2.0.0
> - PyPI：https://pypi.org/project/PySide6-Fluent-Kit/2.0.0/
> - 配套窗口库：`PySide6-Frameless-Kit==1.0.0`（导入名 `framelesskit`，仓库 https://github.com/liberalchang/PySide6-Frameless-Kit）
> - 在线文档站：https://liberalchang.github.io/PySide6-Fluent-Kit/
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PySide6-Fluent-Kit/releases/download/v2.0.0/PySide6-Fluent-Kit-Gallery_Setup_2.0.0_x64.exe

* **破坏性变更（独立命名与共存）**：
  * PyPI 分发包名迁移为 `PySide6-Fluent-Kit`，Python 顶层包与导入名迁移为 `fluentkit`，不再保留旧包名转发壳，可与其他 Qt Fluent 库在同一环境中无冲突共存。
  * 依赖窗口库切换为 `PySide6-Frameless-Kit==1.0.0`（导入名 `framelesskit`）。
  * 版本体系启用独立语义化版本 `2.0.0`，不再沿用 `1.11.3.post*`。
  * Qt 翻译资源文件统一重命名为 `fluentkit.<locale>.ts/.qm` 并重编 `fluentkit/_rc/resource.py`；`.ui` 提升控件头更新为 `<header>fluentkit</header>`。
* **配置键变更**：`QConfig` 默认配置组键由 `QFluentWidgets` 调整为 `FluentKit`。
* **文档与 SEO 更新**：在线文档站全面切换至 `PySide6-Fluent-Kit` 品牌与规范 URL，新增页脚可见静态页面目录，优化 `meta description` 语义截断，并更新静态页顶栏品牌链接。

## v1.11.3.post6 (2026-12-30)

> 本版 `1.11.3.post6`（基于 `v1.11.3.post5`，集成 M18–M29）。
>
> - GitHub Release：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post6
> - PyPI：https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post6/
> - 窗口模块：`PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0`
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post6/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post6_x64.exe
> - 配套文档：[M17 长期支持与兼容矩阵](docs/设计文档/M17长期支持与兼容矩阵.md)、[升级、回退与离线安装指南](docs/设计文档/升级指南.md)、[M28 常用业务组合使用与键盘操作指南](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)、[读屏与键盘手工验收脚本](docs/设计文档/读屏与键盘手工验收脚本.md)

* **稳定性与数据正确性（M18 / M24）**：统一迁移销毁清理回调至 `destroyed[()]` 零位置参数形式，规避 PySide6 6.12+ 销毁期包装重建引发的 Windows `0xC0000374` 原生崩溃；修复 `ComboBoxBase` 同名项错选、前导空格失配与弹出期间删项越界；修复 `ModelComboBoxBase` 参数位次、假值（如 `0`/`False`/`""`）、批插反序与外部模型变更同步；修复 `DataEditHistory` / `PagedDataSourceController` / `FilterBatchEditPage` 乐观锁撤销覆盖（新增 `peekUndo` / `commitUndo`）与 `DropImportPipeline` 写入回调异常恢复。详见 [M18](docs/设计文档/M18稳定性与正确性验收记录.md)、[M24](docs/设计文档/M24数据正确性与异常恢复验收记录.md)。
* **性能与缓存治理（M19 / M25）**：启用 PEP 562 惰性导出，基础导入不预加载 NumPy/SciPy/PIL/colorthief/Vispy/OpenGL/open3d/QtWebEngineWidgets；共享 `RoundMenu` 采用 O(N) 批量布局，显著降低千项单选/多选下拉框打开耗时；10 万行筛选改用异步可取消分块扫描；`AsyncPagedWindowCache` 支持按令牌作用域回收与缩容越界裁切。详见 [M19](docs/设计文档/M19性能优化验收记录.md)、[M25](docs/设计文档/M25菜单与查询性能验收记录.md)。
* **Fluent 页面适配、无障碍与国际化（M20 / M26）**：25 项 P1 控件统一设计令牌、三档密度、WCAG 对比度与双语无障碍；`RangeSlider` 暴露双端 `QAccessibleValueInterface`，`PinBox` 脱敏并具位序名，日历按区域对齐周首日；`RoundTabBar` 支持 320px 活动标签优先宽度、双语溢出菜单与 125%–200% 字体缩放；`DropImportPipeline`（640×520）与 `FilterBatchEdit`（960×680）完成自适应布局与无焦点陷阱改进；`FluentDataGrid` 页脚及 `FilterBatchEditPage` 表单标签、占位符、表头与类型名称响应 `LocaleChange` 动态切换中英文而不重置正在编辑的草稿。详见 [M20](docs/设计文档/M20视觉键盘与无障碍验收记录.md)、[M26](docs/设计文档/M26页面适配与无障碍验收记录.md)。
* **架构边界、API 治理与持续集成（M21 / M27）**：`qfluentwidgets.components.data_workspace` 启用惰性导出（共 54 项；仅导入 `workflow_guard` 加载 16 个库子模块且不引入 `QtWidgets`/`QtGui`）；拆分 `workbench.py`、`designer_window.py`、`scene_view.py`、`feedback_progress.py`、`inputs_combos.py`、`feedback_notification.py` 6 个热点大文件；公开 API 维持 731 项（531 可检调用中 505 项完整注解、21 项部分注解、5 项外部/Qt 未注解）；新增测试分类严格门禁与性能趋势基准（[benchmark_m27_trends.py](scripts/benchmark_m27_trends.py)）。详见 [M21](docs/设计文档/M21API与持续集成验收记录.md)、[M27](docs/设计文档/M27模块边界与API治理验收记录.md)。
* **常用业务组合（M22 / M28）**：新增 `RemoteSearchSelector`（`RemoteSingleSelector` / `RemoteMultiSelector`，10 万条按页加载、业务 ID 保真、跨页保留已选、失效项解释与一键清理、重校验与分页回调守卫、后台有界扫描，以及密集已选的两行上限与“另外 N 项”完整弹出列表）与 `AsyncFormWizard`（同步+异步双阶段校验、返回保留草稿、草稿快照序列化恢复、取消重入与失败重试幂等；提交前按序校验尚未通过当前草稿校验的步骤，修改字段或恢复草稿会使既有校验结果失效，恢复快照仍保留步骤完成进度且与重新校验相互独立，再次校验某步在失败、报错或取消时撤销该步既有校验与完成状态，提交处理器接收已校验草稿副本）。详见 [M22](docs/设计文档/M22应用级组合验收记录.md)、[M28 指南](docs/设计文档/M28常用业务组合使用与键盘操作指南.md)、[M28 验收记录](docs/设计文档/M28常用业务组合验收记录.md)。
* **发布与长期支持（M23 / M29）**：新增 `scripts/check_clean_checkout_links.py` 干净检出断链门禁与 `scripts/verify_m29_release_candidate.py` 发布校验工具（`git-ref` 模式下版本读取、wheel 构建与断链检查固定至同一 Git 提交 SHA）；更新兼容矩阵、升级与回退指南（保持 `PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0`、`PySide6>=6.5.0` 与 `python_requires>=3.9`）。详见 [M23](docs/设计文档/M23兼容与发布验证验收记录.md)、[M29](docs/设计文档/M29发布与长期支持验收记录.md)。

## v1.11.3.post5 (2026-12-29)

> 正式发布版本 `1.11.3.post5`（Git Tag: `v1.11.3.post5`，基于 `1.11.3.post4`）。
>
> - GitHub Release：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post5
> - PyPI：https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/
> - 窗口模块 PyPI：https://pypi.org/project/PySide6-Frameless-Window-Liber/0.8.2.post1/
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post5/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post5_x64.exe

### 新增控件（112 项扩展 Fluent 控件，完整覆盖 131 项 PRO 对标清单）
* **基本输入 / 按钮 / 复选 / 下拉 / 滑动条**：`Chip`、`FilledPushButton`、`FilledToolButton`、`OutlinedPushButton`、`OutlinedToolButton`、`TextPushButton`、`TextToolButton`、`RoundPushButton`、`RoundToolButton`、`HyperlinkToolButton`、`GlassPushButton`、`LuminaPushButton`、`TransparentCircleToolButton`、`SubtitleCheckBox`、`SubtitleRadioButton`、`FontComboBox`、`MultiSelectionComboBox`、`TransparentComboBox`、`TreeComboBox`、`MultiSelectionTreeComboBox`、`RangeSlider`。
* **文本 / 代码 / 日期 / 快捷键**：`CodeEdit`、`PinBox`、`TokenLineEdit`、`OutlinedTextEdit`、`OutlinedPlainTextEdit`、`OutlinedTextBrowser`、`ProCalendarPicker`、`RangeCalendarPicker`、`CalendarTimePicker`、`ShortcutPicker`、`ShortcutDialog`。
* **布局 / 窗口 / 导航 / 标签 / 过滤器**：`WaterfallLayout`、`AccentCardWidget`、`DashboardCardWidget`、`ContentDashboardCardWidget`、`FilledFluentWindow`、`FilledMSFluentWindow`、`FilledSplitFluentWindow`、`FluentMainWindow`、`GuideWindow`、`FilledNavigationBar`、`FilledMSNavigationBar`、`ExclusiveLiteFilter`、`MultiSelectionLiteFilter`、`OutlinedExclusiveLiteFilter`、`OutlinedMultiSelectionLiteFilter`、`RoundTabBar`、`RoundTabWidget`、`Pager`、`ToolBox`。
* **反馈 / 进度 / 骨架 / 评分**：`Toast`、`ProgressToast`、`IndeterminateProgressToast`、`SimpleToastView`、`ProgressInfoBar`、`RoundProgressInfoBar`、`NoInternetStatusWidget`、`ArticleSkeleton`、`CirclePersonaSkeleton`、`SquarePersonaSkeleton`、`StarWidget`、`SingleScoreWidget`、`MultiScoreWidget`、`FilledProgressBar`、`ProgressPushButton`、`IndeterminateProgressPushButton`、`StepProgressBar`、`MultiSegmentProgressRing`、`RadialGauge`。
* **数据视图 / 轮播 / 时间线 / 弹窗 / 设置 / 颜色**：`RoundListWidget/View`、`TransparentRoundListWidget/View`、`CategoryCardListWidget/View`、`RoundTableWidget/View`、`LineTableWidget/View`、`GridTableWidget/View`、`HorizontalCarousel`、`VerticalCarousel`、`SqueezeCarousel`、`TimeLineWidget`、`TimeLineCard`、`FlyoutDialog`、`TopNavigationDialog`、`IndeterminateProgressRingDialog`、`MultiSelectionComboBoxSettingCard`、`ShortcutSettingCard`、`ColorPaletteSettingCard`、`CustomColorPaletteSettingCard`、`ColorPickerSettingCard`、`CustomColorPickerSettingCard`、`CustomDropDownColorPalette`、`CustomDropDownColorPicker`、`HorizontalCircleColorPicker`、`VerticalCircleColorPicker`、`FlowCircleColorPicker`。
* **图像 / 水印 / 波形 / 拖放**：`AvatarPicker`、`ImageCropper`、`ImageComparisonSlider`、`ImageMagnifierWidget`、`TextWatermarkWidget`、`ImageWatermarkWidget`、`AudiowaveformWidget`、`DropSingleFileWidget`、`DropMultiFilesWidget`、`DropSingleFolderWidget`、`DropMultiFoldersWidget`。
* 同步接入 **Liber Gallery** 交互预览（扩展至 **13 个功能类别、294 个控件级入口**，兼容 53 个原始演示）、11 个新回归测试文件，并更新公开 API 清单（顶层导出 **731 项**，基础导入仍无须 NumPy/Vispy/open3d/PIL）。

### 修复
* 修复隐藏轮播未暂停定时器与 `QWidget` 样式保留问题，补齐 Gallery 控件项导航检查。
* 修复 `RoundProgressInfoBar` 隐藏 `iconWidget` 后因父布局间距为 0 导致进度环贴紧标题的问题（`qfluentwidgets/components/widgets/feedback_notification.py`）。

### 文档站
* 新增 17 张真实 Windows Qt 渲染总览截图（`docs/site/assets/ext/*.png`）并同步至 16 个官方控件页与 `color-pickers` 页，补充 `differences` / `changelog` 对照记录。

## v1.11.3.post4 (2026-12-28)

> 正式发布版本 `1.11.3.post4`（Git Tag: `v1.11.3.post4`，替换 `1.11.3.post3`，其余内容与 `1.11.3.post3` 相同）。
>
> - GitHub Release：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post4
> - PyPI：https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post4/
> - 窗口模块 PyPI：https://pypi.org/project/PySide6-Frameless-Window-Liber/0.8.2.post1/
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post4/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post4_x64.exe

### 修复
* 修复 Linux/离屏环境中，在多个界面测试后首次切换到 Hybrid 窗口入口时 `PySide6.QtQml` 在 `PySide6.QtQuickWidgets` 之后首次导入触发段错误（SIGSEGV）的问题：调整 `qfluentwidgets/hybrid/fluent_hybrid_window.py` 的导入顺序，先导入 `QtQml.QQmlPropertyMap` 再导入 `QtQuickWidgets.QQuickWidget`。行为与公开 API 保持不变。
* 本版本替换 `1.11.3.post3`（PyPI 同版本号不可覆盖），其余内容与 `1.11.3.post3` 相同。

## v1.11.3.post3 (2026-12-28)

> 正式发布版本 `1.11.3.post3`（Git Tag: `v1.11.3.post3`，基于 `1.11.3.post2`）。
>
> - GitHub Release：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/tag/v1.11.3.post3
> - PyPI：https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post3/
> - 窗口模块 PyPI：https://pypi.org/project/PySide6-Frameless-Window-Liber/0.8.2.post1/
> - Gallery Windows x64 安装包：https://github.com/liberalchang/PyQt-Fluent-Widgets/releases/download/v1.11.3.post3/PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post3_x64.exe

参阅 [Fluent 材质实施与验收](docs/设计文档/Fluent材质实施与验收.md)、[DrawingView 重构验收记录](docs/设计文档/DrawingView重构验收记录.md) 与 [Liber Gallery 使用指南](docs/设计文档/Liber%20Gallery%20使用指南.md)。

### Fluent 窗口材质与控件表面适配
* **原生窗口材质**：新增 `WindowMaterialController` 统一管理每个顶层窗口的 `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast` 材质生命周期，支持显式/全局/继承优先级、请求合并与重试、句柄更换和销毁清理；窗口仓库新增 DWM SystemBackdrop（属性 38）与旧版 WCA 回退、回读诊断及状态清理 API（`qframelesswindow_liber.windows.backdrop`）。
* **材质表面解析**：新增 `material_policy` / `material_surface`（`surface_spec`、`surface_color`、`effects_allowed`、`subscribe_material_surface`），按 `base` / `nav` / `content` / `card` / `input` / `popup` / `data` 角色与 `normal` / `hover` / `pressed` / `focus` / `selected` / `disabled` / `error` 状态解析颜色、边框与透明门控；高对比度模式使用 2px 边框与焦点环。
* **控件与浮层适配**：批次适配容器、导航、P0/P1 基础控件、菜单/提示/抽屉/弹出层（安全宿主范围亚克力采样与无源回退）及数据/专业模块（表格绘制缓存）；主题切换后经 `themeChangedFinished` 重新分发表面刷新。
* **Gallery 与主题设计器**：新增窗口材质验收页与主题设计器材质桥接；修复云母模式悬停提示黑框、非全屏滚动条与控件重叠、暗色主题滚动条/弹层/高对比度样式，左侧导航栏与底部状态栏改为材质表面并随 `fluentMaterial` 动态刷新。
* **配置**：新增 `windowMaterial` 配置项，旧 `windowEffect` 配置自动镜像迁移。

### DrawingView 二维绘图工作台
* 重构 `DrawingView` 为 Fluent `DrawingViewWorkbench`：功能区域工具（`Z`，矩形/多边形与 5 种预设）、空白画布从零绘制与按需加载示例底图、路径自动建站（单步原子撤销、约束校验与冲突双选项）、路径正向/反向/双向方向（属性面板、对象列表、叠加层箭头与 SVG `marker-start`/`marker-end`）、对象重命名与相机实时同步（滚轮缩放/平移后标尺、点阵、覆盖层立即对齐）。
* 性能：批量删除、多选改色、图层显隐、覆盖层点阵缓存与区域计数修复，消除 O(n²) 删除/样式更新与无效覆盖层重绘；`InteractiveDrawingWidget` 新增 `show_coord_label` / `setCoordLabelVisible()` / `isCoordLabelVisible()`、`setPathDirection()` / `getPathDirection()`，工作台默认隐藏旧浮动坐标标签消除右下角缩放条重叠。

### 其他修复与增强
* Vispy：`MeshVisual` 过滤切换重建、线框/实体模式与法线光照、`ColorBar` 叠加层，注册 PCD 分块读取器与 M10 加载跟踪。
* M14/M16：新增 `ResponsiveWorkspace` 响应式工作区；修复 M14/M15/M16 演示与会话工作区暗色主题适配。
* 原生标题栏同步跳过隐藏子对话框，避免无效句柄调用。

### 文档站与工程化
* GitHub Pages 文档站补齐 43 个官方开源控件（9 个从指南迁入正式页 + 34 个缺失控件，`ComboBoxMenu` 备注原站 `ComboMenu` 差异），新增 6 个独立指南页（图标、主题与样式、QConfig 配置、Qt Designer 提升控件、国际化与翻译、常见问题 FAQ）与 PRO 覆盖对照表，共生成 54 个静态页。
* 新增 Fluent 材质、Gallery 材质界面与绘图工作流回归测试；公开 API 保持 619 项，双仓依赖校验与全量测试通过。

### 依赖与兼容性
* 控件库依赖切换为独立维护的 `PySide6-Frameless-Window-Liber==0.8.2.post1`（Python 导入名 `qframelesswindow_liber`），窗口包首次发布至 PyPI；`1.11.3.post3` 通过 PyPI 安装时会自动解析配套窗口包。
* 顶层公开导出保持 619 项不变；基础控件仍不依赖 NumPy / Vispy。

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