# Fluent 窗口材质与控件适配架构方案

**实施方案 · 2026-12-28 · 控件基线 b0db3cb / 窗口基线 fc00919**　|　[交互样稿](assets/window-material/preview.html)　[本机回读与复现](assets/window-material/原生回读记录.md)　[既有 M13 记录](M13原生验证记录.md)

## 1. 建议与范围

**已确定独立维护 PySide6 窗口库，控件库依赖自维护版本。** 目标是能够直接修改、测试和发布窗口底层。沿用现有控件库的 Git 组织方式，保留上游提交历史，只维护 PySide6 分支。窗口库提供原生机制，控件库决定 Fluent 视觉策略。已完成建仓和本地依赖切换，原生材质与控件绘制改造按第 6 节分批执行。

**视觉方向已确认。** 控件库统一采用微软 Fluent 设计，视频仅作现代感与层次参考。浅色、深色、实色回退共享一套语义色，保留应用自定义强调色。第一批仅迁移窗口包与导入，保留原有视觉行为。

### 1.1 两种自维护方式

已通过 Git 核对上游 PySide6 分支，基线 [fc00919，版本 0.8.2](https://github.com/zhiyiYo/PyQt-Frameless-Window/blob/fc00919f4915c91a2b6320a8ae7eb1d977ca4f57/setup.py)。qframelesswindow 自身包含 Windows、macOS、Linux、标题栏、WebEngine 和资源代码，未发现反向导入 qfluentwidgets。两个项目可以独立构建。当前 [AcrylicWindow.updateFrameless](https://github.com/zhiyiYo/PyQt-Frameless-Window/blob/fc00919f4915c91a2b6320a8ae7eb1d977ca4f57/qframelesswindow/windows/__init__.py#L216) 主动应用亚克力，[removeBackgroundEffect](https://github.com/zhiyiYo/PyQt-Frameless-Window/blob/fc00919f4915c91a2b6320a8ae7eb1d977ca4f57/qframelesswindow/windows/window_effect.py#L175) 只处理 WCA。两处都是适合直接修改并在窗口库中独立回归的边界。

| 评估项 | 内置到 qfluentwidgets | 独立维护 PySide6 分支（推荐） |
|---|---|---|
| 修改与发布 | 窗口和控件一次提交、一次发版 | 可单独修复 Qt、系统消息或 DPI 问题，需管理两包兼容性 |
| 同步上游 | 需处理目录迁移、资源、绝对导入和补丁差异 | 保留共同历史，可按提交对比、合并和回退 |
| 交付 | 主 wheel 含窗口源码，仍需平台依赖 | 两个 wheel，依赖可解析时用户只装主包 |
| 适用条件 | 明确要求单 wheel，且底层始终与控件同版本发布 | 需要长期修改窗口逻辑、独立回归并选择性同步原作者修复 |

### 1.2 仓库分工与交付

- **[liberalchang/PyQt-Frameless-Window](https://github.com/liberalchang/PyQt-Frameless-Window/tree/PySide6)**。以完整 PySide6 分支历史为起点，默认分支 PySide6，origin 指向自维护仓，upstream 只用于获取原作者更新。保留[上游 LICENSE](https://github.com/zhiyiYo/PyQt-Frameless-Window/blob/fc00919f4915c91a2b6320a8ae7eb1d977ca4f57/LICENSE)、作者信息和变更记录。提供命中测试、拖动缩放、贴靠、窗口标志、DPI、原生材质设置与清理，以及可检查的返回值。后续目标为普通窗口构造不写入材质，保留显式 AcrylicWindow 兼容类。
- **[liberalchang/PyQt-Fluent-Widgets](https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6)**。目标是只依赖自维护窗口库的公开接口，统一管理模式选择、启动与切换时序、降级、主题令牌、控件绘制、Gallery 及设计器。同一个 HWND 由一个控制器发出请求，原生写入只走窗口库。窗口库不得依赖控件库。
- **包名与导入**。本地发行名 `PySide6-Frameless-Window-Liber==0.8.2.post1`，导入名 `qframelesswindow_liber`。独立命名避免两个发行包覆盖同名文件。已迁移 [WebEngine 绝对导入](https://github.com/zhiyiYo/PyQt-Frameless-Window/blob/fc00919f4915c91a2b6320a8ae7eb1d977ca4f57/qframelesswindow/webengine/__init__.py#L6) 和资源路径。已切换 8 个产品文件、9 个示例文件及 Gallery 打包入口。使用 qfluentwidgets 公开入口的业务代码尽量保持不变，直接导入旧包或依赖旧类身份的应用需迁移并验证。禁止在同一窗口对象树混用两套类型。
- **开发与构建**。本地以相邻仓库和可编辑安装联调。CI 锁定测试过的提交或 wheel，不强制 submodule。先验证窗口库最小示例，再验证控件库两种宿主和 Gallery。同步上游时只提取已验证修复，避免自动跟踪分支头。
- **发布与回退**。本地两个 wheel 位于共同父目录的 wheelhouse 中。 [setup.py](../../setup.py#L52) 和 [requirements.txt](../../requirements.txt) 已固定窗口库版本。远程 CI 或公开发布前，先将窗口 wheel 提供给目标包索引，控件库正式发布需另升版本。验证干净安装、旧包升级和两包共存时的导入路径，确认仅安装主包就能启动 Gallery。回退时恢复上一组通过验证的两包版本，首次迁移失败则恢复旧主包与原 0.8.2 组合。

**替换边界**覆盖 [窗口封装](../../qfluentwidgets/components/widgets/frameless_window.py)、[标题栏](../../qfluentwidgets/window/fluent_window.py)、[启动屏](../../qfluentwidgets/window/splash_screen.py)、[对话框](../../qfluentwidgets/components/dialog_box/dialog.py)、[菜单阴影](../../qfluentwidgets/components/widgets/menu.py)、[图表](../../qfluentwidgets/components/charts/echarts_widget.py)与[严格模式图表](../../qfluentwidgets/components/charts/echarts_widget_strict.py)、[M13 后端](../../qfluentwidgets/common/theme_a11y.py)。将直接 import 收口到适配模块，WebEngine 延迟导入，保留既有公开类型和继承兼容测试。

### 1.3 开发入口与任务归属

共同项目目录为 `D:\libercode\PySide6-Fluent-Liber`。两个子目录分别维护自己的 Git 历史。可按[主仓 README](../../README.md)安装，使用同一个 Python 解释器运行两边示例。

| 顺序 | 仓库 | 主要改动 | 该步交付 |
|---|---|---|---|
| 0 已完成 | 两仓 | 独立包、资源路径、依赖、示例、安装文档 | 可编辑联调与双 wheel 本地安装 |
| 1 | PyQt-Frameless-Window | `qframelesswindow_liber/windows/__init__.py` 分离窗口创建和特效。由 `windows/window_effect.py` 负责应用、回读和清除 | 单独的无边框窗口切换示例与回归测试 |
| 2 | PyQt-Fluent-Widgets | 统一 FluentWidget、Gallery、设计器和 Hybrid 的请求，收口到控制器 | 同一设置在两种宿主中一致，旧 API 可继续使用 |
| 3 | PyQt-Fluent-Widgets | 按第 5 节的 P0、P1、P2 逐批迁移表面 | 每批提供组件清单、状态对比与实色降级截图 |
| 4 | 两仓 | 双 wheel、兼容性、Gallery 安装包联测 | 记录两边提交与版本，先发底层再发控件库 |

接口约定由底层返回请求是否被平台接受、调用状态码、可选回读值。控件库保留用户偏好，决定本次绘制模式及降级说明。第一批不承诺原生视觉问题已经修复。

## 2. 为什么已经开了特效，界面仍然不像样片

| 发现 | 证据 | 改进 |
|---|---|---|
| 不同窗口读不同默认值 | [qconfig](../../qfluentwidgets/common/config.py#L280) 默认 Mica 且 restart=True。[designTokens](../../qfluentwidgets/common/design_tokens.py#L716) 默认 SOLID。[Gallery](../../examples/liber_gallery/gallery_window.py#L1401) 是 QWidget，使用后一套，另配硬编码透明度 | 由同一解析器产生请求，保留显式实色和旧配置 |
| 初始化有多方写入 | Windows 11 的 [FramelessWindow](../../qfluentwidgets/components/widgets/frameless_window.py#L13) 继承上游 AcrylicWindow。0.8.2 在构造时两次应用亚克力。随后 [FluentWidget](../../qfluentwidgets/window/fluent_window.py#L45) 再选材质 | 优先验证普通 FramelessWindow 基类，保留最大化命中、Alt+F4、阴影、系统动画及 Qt 6.10+ 窗口标志兼容 |
| 关闭后仍有云母请求 | **实测** 同一 HWND 依次 Mica、Acrylic、Disable，属性 38 回读 2、2、2。上游 removeBackgroundEffect 只清 WCA。M13 路径回读 2、1、1 | 分清 DWM 系统背景与旧版窗口合成策略 WCA，退出时清理各自状态 |
| 启动旧请求覆盖新选择 | **实测** 立即关闭后等待 640 ms，Mica 被重新开启。等启动完成再关则未反弹。[延时回调](../../qfluentwidgets/window/fluent_window.py#L212) 固定重开云母，还会调整窗口宽度 | 按当前请求和句柄代次重放，取消过期操作 |
| 设计器可以误报成功 | [M13 应用函数](../../qfluentwidgets/common/theme_a11y.py#L346) 忽略 DWM 返回值。模拟失败仍回报 True。其亚克力能力门槛为 17134，FluentWidget 为 22000 | 使用统一能力表，记录返回码、可回读的属性和失败原因 |
| 子控件各自决定如何绘制 | [导航](../../qfluentwidgets/components/navigation/navigation_panel.py#L828) 仅 MENU 且开关允许时绘制模糊。[普通菜单](../../qfluentwidgets/_rc/qss/dark/menu.qss#L10) 有实色背景。[AcrylicComboBox](../../qfluentwidgets/components/material/acrylic_combo_box.py#L34) 单独创建弹窗 | 同一控件按所在表面选择样式，逐项检查 QSS、viewport、delegate、paintEvent |
| 局部亚克力和系统材质能力不同 | [AcrylicBrush](../../qfluentwidgets/components/widgets/acrylic_label.py#L479) 可抓屏并做一次模糊。[图像工具](../../qfluentwidgets/common/image_utils.py#L15) 依赖 Pillow、NumPy、SciPy。启用原生材质不会给每个子控件生成模糊纹理 | 单独报告局部模糊能力，限制采样区域和频率，缺依赖时保留可读表面 |

回读仅证明 Windows 保存的请求。屏幕上是否可见还受系统策略、窗口激活状态和各层绘制影响。以上没有把所有未适配控件都认定为缺陷。

## 3. 视觉目标和样片解读

参考视频 `docs/其它/gemini_generated_video_2c5d36f5.mp4`（未纳入 Git 跟踪的演示视频）为本地素材。按秒抽帧，画面可用于判断视觉目标，不能从成片确定其渲染 API。即使缺少本地视频，交互样稿也可独立打开。

| 时间 | 可见特征 | 落到控件库的处理 |
|---|---|---|
| 0–2 秒 | 青蓝线框模型、深色视口、发亮的厚外框 | VisPy / DrawingView 保持独立画布。选中态跟随应用强调色，图形配色由业务决定，控件库不引入发光外框 |
| 3–4 秒 | 深灰图表卡片，细边线、面积渐变、浮动数据提示 | 透出层次的卡片，图表底色受控，提示层使用高可读的浮层表面 |
| 5–6 秒 | 侧栏隐约可见背景色块，代码与输入区更实 | 常驻导航露出底板，覆盖内容时再使用应用内磨砂，正文和代码区提高遮盖度 |
| 7–9 秒 | 浅色设置和深色仪表盘切换 | 同套语义色派生深浅两版，保留色块、选中态和细描边。视频转场不进入控件默认动效 |

按 [Fluent UI](https://developer.microsoft.com/en-us/fluentui#/)、[Fluent 2 材质](https://fluent2.microsoft.design/material) 和 Windows 桌面指南区分以下用途。

- [Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica) 取色于桌面壁纸与主题，视觉上不透明。长驻窗口优先使用，标题栏和导航保留连续底板。带标签页的窗口可试 Mica Alt，不强制替换普通窗口。
- [Acrylic](https://learn.microsoft.com/en-us/windows/apps/design/style/acrylic) 适合短时浮层。独立弹窗使用桌面背景，应用内抽屉使用本窗口内容。保留整窗 Acrylic 供显式选择，默认避免全屏模糊与多块紧邻磨砂。
- 标准内容页使用一块低透明度填充。卡片页移除中间整页填充，直接在底板上铺卡片。两层白色各 50% 叠加会变成 75% 遮盖，过多层会掩盖材质。不能把所有 QWidget 统一设透明。

### 3.1 Fluent 表面建议值

下列数值用于首轮对比，非微软标准值。尺寸按 Qt 逻辑像素，百分比为填充不透明度。原生 DWM 负责系统材质，不提供通用可控的模糊半径。

| 表面 | Fluent 首轮建议 | 验收关注点 |
|---|---|---|
| 窗口、标题栏、常驻导航 | Mica，回退浅 #F3F3F3 / 深 #202020 | 激活和失焦时标题栏与导航连续，文字保持清晰 |
| 内容或卡片 | 浅白 50% / 深白 5%，8 px 圆角、1 px 描边 | 卡片页避免与整页填充叠加 |
| 操作控件 | 4 px 圆角，32 px 标准高度，跟随密度 | 强调色跟随应用配置，前景色随对比度调整 |
| 浮层 | 圆角 8 px，独立边线与柔和阴影 | 关闭透明后保留清晰边界 |
| 图表、编辑器 | 坐标、网格、文字按语义色配置 | 警告、错误、成功状态保留独立颜色和图标 |

[交互样稿](assets/window-material/preview.html) 用浏览器模拟表面关系，可切换深浅色、底板和浮层。用于评审布局、色调、遮盖与可读性，不能代替原生材质验收。

| Fluent · 浅色与浮层 | Fluent · 深色与图表 |
|---|---|
| ![浅色 Fluent](assets/window-material/fluent.png) | ![深色 Fluent](assets/window-material/fluent-dark.png) |

## 4. 架构设计

**每个顶层窗口只有一个材质控制器，每个可见区域只有一个主要背景绘制者。** 应用可设置偏好，平台后端只执行请求，控件只消费所在表面的绘制参数。

```text
旧 WindowEffect / ThemeDraft / 设计器预览 / 窗口覆盖
                        ↓
         MaterialPolicy.resolve  ← 系统策略、窗口用途、句柄能力
                        ↓
        WindowMaterialController（每个顶层窗口一个）
             ├─ BackdropBackend → DWM / 旧版兼容 / 实色
             └─ MaterialResult → 设计器、Gallery、诊断
                        ↓
        SurfaceResolver ← designTokens、明暗、强调色、控件状态
             ├─ QSS / QPalette / QPainter / delegate
             ├─ InAppAcrylic → 有界图像缓存与实色回退
             └─ Hybrid CSS / ECharts / VisPy 主题桥接
```

### 4.1 模块边界

以下名称为建议，沿用已有 designTokens 和 ThemeDraft，不再另建一套主题引擎。

| 拟落点 | 负责 | 约束 |
|---|---|---|
| common/material_policy.py | 将旧配置和草稿归一，解析窗口用途、系统限制、可用后端 | 纯策略，支持注入能力进行单测。不得创建原生句柄 |
| window/platform/frameless.py | 封装自维护窗口库的窗口、标题栏、按钮、菜单、WebEngine 接口 | 普通 QWidget 可跳过。升级窗口包需通过契约测试 |
| window/platform/backdrop.py | 将控制器请求转给自维护窗口库，非 Windows 延迟加载平台接口 | ctypes、DWM、WCA、边框与圆角原生调用只留在窗口库，适配层转交错误码与回读值 |
| window/material_controller.py | attach、请求合并、绑定句柄、撤销、恢复、结果通知 | QObject 以窗口为父对象。关闭销毁时断开连接，不保留跨窗口全局强引用 |
| common/design_tokens.py、theme_qss_adapter.py | 增加表面角色和绘制参数，同步 QSS 与自绘色 | 参数缓存键含角色、实际模式、深浅、强调色、状态、局部覆盖版本、DPR |
| components/material/ | 复用 AcrylicBrush 和已有 Acrylic 系列，将局部模糊、染色、噪点、圆角裁剪合成一个渲染器 | 禁止每个控件抓取整个桌面或嵌套模糊 |
| common/theme_a11y.py | 保留旧函数与结果类型，委托控制器。继续负责对比度检查 | 避免 common 顶层反向导入 window 引发循环，延迟绑定适配入口 |

### 4.2 请求、能力与结果

1. **偏好优先级**为设计器临时预览（只对预览宿主）→ 窗口显式设置 → 已明确应用的全局材质 → 旧 qconfig.windowEffect → 窗口用途默认。最高约束是系统高对比度、应用高对比度、透明关闭及平台不可用。用户明确选择实色时关闭所有模糊，包括弹窗。区分未指定和值为 solid，避免 designTokens 的默认 SOLID 覆盖旧版 Mica。
2. **拆开三个概念**。窗口请求为自动、实色、云母、云母 Alt、亚克力。表面角色为底板、导航、内容、卡片、输入、浮层、数据画布。高对比度属于独立策略，旧 HIGH_CONTRAST 转换为高对比度加实色。子树覆盖只改变局部绘制，不能借由 widget.window() 改掉整个宿主。
3. **统一结果**。沿用 WindowMaterialApplyResult，增补状态、原因码、可选回读值与请求代次。区分 requested、effective、backend、apiAccepted、readback、fallbackReason。状态显示“等待句柄 / 已请求 / 属性已核对 / 未能核验 / 实色回退”。不承诺已肉眼可见。失败时先完整绘制实色，再报告原因。失焦引发的系统临时变化不改写偏好。
4. **旧接口**。setWindowEffect、setMicaEffectEnabled、setAcrylicEffectEnabled 和 M13 函数都转成同一请求。关闭某种模式只撤销相应模式。Disable 一次性清空。保留 setAcrylicOpacity，区分旧 WCA 染色透明度、本地表面染色与系统原生不可调参数，设计器禁用无效滑块并说明原因。已有 getter 对应当前接受的模式，诊断接口另报请求值和系统限制。
5. **持久化**。先读新字段，缺失时迁移 Mica / Acrylic / Disable 到 mica / acrylic / solid。旧草稿缺字段保持继承。新配置只在显式保存时写入，兼容期镜像旧字段，扩展值如 Mica Alt 回写旧版 Mica。预览撤销时移除临时层，恢复当下生效的全局值。应用只更新会话，导出 JSON 含主题参数与材质请求，排除 HWND、实测能力、临时降级和缓存。保留旧版读取测试。

### 4.3 后端选择与窗口生命周期

| 条件 | 首选 | 失败与退出 |
|---|---|---|
| Windows 11 Build ≥ 22621，普通顶层 / 标签页 / 临时弹窗 | 公开 [DWM_SYSTEMBACKDROP_TYPE](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/ne-dwmapi-dwm_systembackdrop_type) 的 MAINWINDOW 2 / TABBEDWINDOW 4 / TRANSIENTWINDOW 3，按用途显式选择 | 关闭设置 NONE 1，恢复本库改变的边距。AUTO 0 由系统决定，不当作清理。清理失败记录并覆盖实色 |
| 22000–22620 | 仅在兼容开关与实测通过时沿用旧 Mica 或 WCA | 缺公开属性 38 保证，避免将 22523 当正式门槛。旧属性按原路径撤销，不强行调用新接口 |
| Windows 10 | 默认实色，已有 WCA 能力可单独验证、显式启用 | 兼容路径自行检查 BOOL，不能用 DWM 38 推断 WCA 是否成功 |
| 非 Windows、离屏、效果不可用 | 保留原有窗口交互与实色分层 | 不加载 Win32，应用内局部效果按依赖与系统偏好单独判定 |
| 高对比度、关闭透明、省电限制 | 高对比度用系统色与清晰焦点，其余使用对应实色 | 无法可靠检测时交由系统控制，状态注明未核验。限制解除后重算 |

- 创建时选定透明承载方式，尽量在创建 HWND 前完成。[Qt 对透明属性的说明](https://doc.qt.io/qt-6/qt.html#WidgetAttribute-enum) 提醒显示后频繁切换 WA_TranslucentBackground 存在平台差异。实色状态直接绘满底板。验证 Win11 上游 0.8.2 在 Qt 6.10 前后的窗口标志差异，不能只替换继承行。
- 接收 Show、[WinIdChange](https://doc.qt.io/qt-6/qwidget.html#winId)、主题、系统设置、最大化恢复和屏幕变化。合并同一事件循环内的重复请求。句柄代次或请求序号改变即取消旧任务，句柄销毁不再触碰旧 HWND。激活变化优先让系统处理。
- 同一后端变更只更新必要属性。跨后端先清原策略和本库设置的边距，再写新值并检查结果。失败时清理部分写入并回退实色。不得同时保留两套材质策略。边框、阴影和暗色标题栏独立维护，不能误删其他模块的设置。
- 先给现有隐藏 OpenGL、定时重试、1 px resize 增加隔离开关并做对照。回归通过后移除，禁止在 Hybrid 和 VisPy 场景强行插入另一个渲染上下文。

## 5. 控件适配与 Gallery 评审

| 批次 | 组件 | 工作与验收 |
|---|---|---|
| P0 窗口 | FluentWidget、FluentWindow、MS、Split、TopNavigation，Gallery、主题设计器、普通 QWidget | 同一请求得到同一策略。标题栏连续，拖动、贴靠、最大化、双击、系统菜单和关闭正常。预览不污染主窗 |
| P0 容器 | StackedWidget、NavigationPanel、ScrollArea、CardWidget、SettingCard | 保留 isTransparent 兼容。卡片页移除额外底层填充。分别检查 viewport、autoFillBackground、调色板及自绘。常驻导航与覆盖式导航分开 |
| P1 浮层 | RoundMenu、ComboBox、Completer、Flyout、ToolTip、Drawer、Dialog | 复用弹层工厂。独立 HWND 可用原生，子控件仅应用内。模态对话框用遮罩与可读面板。关闭、Esc、失焦、滚动、跨屏无残影 |
| P1 基础 | Button、LineEdit、SearchLineEdit、Switch、Slider、CheckBox、Tab、InfoBar | 单一状态表输出默认、悬停、按下、焦点、选中、禁用、错误绘制。普通类跟随窗口，Acrylic 专类作为兼容入口，禁止背景遮住焦点 |
| P2 数据 | TableView、TreeView、ListView、DataGrid、表头、编辑器 | 优先可读。固定列、行选中、交替行、内嵌编辑和滚动全部验收。不得每行模糊 |
| P2 专业 | ECharts、Hybrid、VisPy、DrawingView、Dock | Web 侧传 CSS 变量和主题事件。绘图画布显式选择底色。导出、拾取、帧率保持稳定，新建浮动 Dock 重新绑定宿主 |

### 5.1 局部亚克力的实现约束

同窗口只采样覆盖层下方由宿主提供的区域，排除弹层自身和敏感输入。打开前取一次背景，按物理像素裁剪并留模糊边距，降采样后在线程处理独立 QImage，回到 GUI 线程绘制并裁剪圆角。尺寸、DPR、主题或内容代次变化时失效。滚动期间复用缓存，停止后更新。无可靠采样源、WebEngine 或 GPU 视口不可读时使用高遮盖填充。默认禁止抓取其他应用的画面。纯色底面没有可见纹理时不人为添加强光斑。

### 5.2 让 Gallery 成为实际验收入口

在 [Liber Gallery](../../examples/liber_gallery/gallery_window.py) 增加“窗口与材质”页。左侧显示请求、窗口类型、深浅模式和强调色。中心同时显示导航、表单、表格、图表和弹层。右侧列出实际后端、属性回读、系统限制、局部模糊依赖以及所选控件的表面来源。提供“打开独立 FluentWindow”与普通 QWidget 对照。诊断模式高亮首个不透明祖先、viewport 和重复填充，遇到自绘控件标明需人工核对。

主题设计器复用此预览组件。全局应用完成后仍显示各窗口独立的降级原因。预览、取消、应用、保存、导出遵守 [M13 交互方案](M13主题设计器整体重构与交互优化方案.md)，避免再维护一套 rgba 数值。

## 6. 实施顺序与验收门槛

| 阶段 | 交付 | 退出条件 |
|---|---|---|
| A 建基线 | 两种宿主、回读和时间序列测试，代表页面截图 | 能重现残留、旧请求反弹与失败误报。记录 Qt 版本和缩放 |
| B 修复窗口控制 | 独立窗口库原生接口与无材质基类、控件库控制器、旧接口委托 | 同 HWND 完成 50 次循环无残留，关闭后 1 秒保持关闭，模拟失败不能报成功。窗口库单测和 Gallery 联调均通过 |
| C 统一表面 | 表面角色、Gallery 和设计器对接、窗口及容器迁移 | 两宿主使用相同策略，卡片与连续页对照通过。设计器撤销后各窗恢复 |
| D 扩展控件 | 浮层、基础控件、数据和专业视口逐批迁移 | 每批附覆盖清单与深浅、实色、高对比度截图。允许按组件族退回旧绘制 |
| E 发布 | 迁移说明、示例、离线 wheel 安装、兼容性记录 | 干净环境安装通过，旧配置可读，禁用新后端可回到稳定实色 |

**验证分三层。** 单测注入能力和原生错误；Windows 自动化记录真实 HWND、返回值和清理次序；交互桌面观察最终合成。沿用 [原生脚本](../../scripts/verify_m13_native.py)、[M13 测试](../../tests/test_m13_theme.py)、[标题栏测试](../../tests/test_native_frame_theme.py)、[导航测试](../../tests/test_navigation_acrylic.py) 和[最大化示例](../../tests/test_maximize_mica_effect.py)，补充以下场景。

- **可见性**。同一壁纸下移动后方彩色窗口，Mica 不应追随其内容。桌面亚克力观察模糊色块。应用内抽屉覆盖高反差测试图，检查内容来自本窗口。对比实色截图，分开记录标题、导航、卡片、画布。用桌面合成结果验收，不用 QWidget.grab() 证明 DWM。
- **兼容**。Windows 11 新旧分段、Win10、非 Windows 实色。Qt 6.10 前后与本机 6.12.1。最大化、贴靠、恢复、切换明暗、休眠唤醒、失焦及跨屏 100/125/150/200%。关闭透明、高对比度、省电、缺少模糊依赖、离屏和 WebEngine 分别覆盖。未测环境明确标注。
- **建议指标**。普通文字对比度至少 4.5:1，大字和关键控件边界至少 3:1。按实际合成后的最差背景测量。使用同一台机器固定窗口尺寸与数据量，比较实色和材质版滚动帧时长 P95，首轮目标增幅 ≤10%。连续弹出关闭 100 次后缓存有上限，窗口、线程和 GDI 对象无持续增长。数值为拟验收目标，尚未跑性能测试。
- **发布判断**。若材质可靠性未过关，先交付实色分层与诊断，保留原 API。若只剩某个控件遮挡，修正该表面的绘制，不扩大为上游重写。

## 7. 评审结论与待定范围

1. **已确认**。统一采用微软 Fluent 设计，视频仅作为风格参考，存量应用保留显式主题色与材质。
2. **已完成基础迁移**。独立维护 PySide6 窗口库，使用独立发行名、导入名及 Qt 资源前缀。后续材质修改需分别完成底层和 Gallery 验收。
3. **待定范围**。Windows 10 的旧 WCA 效果建议仅作兼容选项，Windows 11 公开接口为主要验收对象。
