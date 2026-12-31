window.DOCS_GUIDES = [
  {
    id: 'about',
    title: '项目简介',
    category: '快速入门',
    topGroup: 'guide',
    isHome: true,
    lead: '`PySide6-Fluent-Kit`（Python 导入包名 `fluentkit`）是面向 PySide6 桌面应用的现代 Fluent Widgets / Fluent UI 控件库，可作为 `PySide6-Fluent-Widgets`（`qfluentwidgets`）的独立替代方案并与上游安全共存，当前版本 `2.1.2`（2026-12-31）。覆盖全套基础与扩展控件、Fluent 窗口材质与主题设计器、数据工作区（分页表格、远程选择器、异步向导）、Vispy 2D/3D 与 `DrawingView` 工作台、ECharts 图表、多会话 AI 对话工作台与 QML Hybrid 混合窗口；统一桌面 Gallery 提供 13 个功能类别与 294 个控件级入口。',
    stats: [
      { num: '2.1.2', label: '当前语义化版本' },
      { num: '13 / 294', label: 'Gallery 类别 / 控件入口' },
      { num: '131 / 131', label: 'PRO 对标覆盖' },
      { num: '731', label: '顶层公开导出' }
    ],
    callout: {
      type: 'info',
      text: '分发包名为 `PySide6-Fluent-Kit`，Python 顶层导入包名为 `fluentkit`（配套窗口库 `PySide6-Frameless-Kit==1.0.2` / `framelesskit`），自 `2.0.1` 起无旧包名兼容垫片，可与上游 `PySide6-Fluent-Widgets`（`qfluentwidgets`）安全共存。基础控件无须 `numpy`；三维场景与数据可视化组件按需安装 `[full]`；版本变更见 [更新说明](#/changelog)。'
    },
    overviewItems: [
      {
        title: '快速使用',
        desc: '安装 `PySide6-Fluent-Kit==2.1.2`，运行最小 `FluentWindow` 示例并核对子包导入路径。',
        href: '#/quick-start',
        linkText: '进入快速使用'
      },
      {
        title: '运行 / 获取 Gallery',
        desc: '本地从源码启动统一桌面 Gallery 体验 13 个功能类别与 294 个控件级入口，或查看 GitHub Releases 与本地打包脚本。',
        href: '#/quick-start/download-gallery',
        linkText: '查看获取方式'
      },
      {
        title: '源码安装',
        desc: '使用 Python 3.11+ 与 `.venv` 从 `PySide6` 分支进行可编辑安装、调试控件源码、运行统一 Gallery 或构建本地 wheel。',
        href: '#/source-install',
        linkText: '查看源码安装'
      },
      {
        title: '更新说明',
        desc: '按版本倒序查阅 `2.1.2`、`2.1.1`、`2.1.0`、`2.0.2`、`2.0.1`（干净重打包修订版）、`2.0.0`、`1.11.3.post6` 及历史版本变更。',
        href: '#/changelog',
        linkText: '查看更新说明'
      },
      {
        title: '数据工作区与 M28 业务组合',
        desc: '查阅 `data_workspace`（54 项导出）与 `app_workflows`（4 个工作流示例 / 10 项导出）：`RemoteSearchSelector`、`AsyncFormWizard`、`FluentTreeGrid`、`FilterBuilder`、`PropertyInspector` 与 10 万行示例。',
        href: '#/data-workspace',
        linkText: '浏览业务组合'
      },
      {
        title: '官方控件',
        desc: '逐控件查阅按钮变体、输入、卡片布局、窗口导航、反馈浮层、数据视图、日期时间、弹窗与设置卡片。',
        href: '#/buttons',
        linkText: '浏览官方控件'
      },
      {
        title: '二开控件',
        desc: '查阅 Vispy、ECharts、`ChartManager`、`StreamingChatView`、`ChatConversationView`、`CommandBarViews` 与 `ToolPanelViews`。',
        href: '#/vispy',
        linkText: '浏览二开控件'
      }
    ],
    sections: [
      {
        id: 'highlights',
        heading: '核心能力',
        bullets: [
          '统一 Fluent Design 视觉与主题体系：内置 `Theme.LIGHT`、`Theme.DARK` 与 `Theme.AUTO`，一行 `setTheme()` 与 `setThemeColor()` 切换。',
          'Fluent 窗口材质与控件表面：统一 `WindowMaterialController` 支持 `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast`，材质表面解析（`material_surface`）按角色与交互状态统一控件背景、边框与浮层采样，并新增 `windowMaterial` 配置（兼容旧 `windowEffect` 迁移）。',
          '窗口修复与自适应导航（2.1.0）：恢复 Qt 6.10+ 的 Mica / Mica Alt / Acrylic 原生透明合成并消除标题栏按钮重影，侧栏与窄窗 MENU 统一位于完整标题栏下方；`FluentWindow` 等窗口可选开启 `autoExpandWidth`、`autoResizeNavigation` 与 `autoDetectContentMinimumWidth`，按条目文本计算展开宽度并结合内容区最小宽度自动展开/折叠（迟滞防抖）。',
          '工程可视化扩展：`VispyWidget2D`、`VispyWidget3D`、`InteractiveDrawingWidget`、原生 Fluent 二维绘图工作台 `DrawingViewWorkbench`（含功能区域 `Z`、空白画布从零绘制、路径自动建站/约束校验与正/反/双向方向、实时相机同步与 SVG 导出）以及 `EChartsWidget`（含 `ChartManager` 及 10+ 类预设图表）。',
          '双栈聊天组件：WebEngine 驱动的 `StreamingChatView`（Markdown / 高亮 / KaTeX 流式渲染）与纯 Qt 原生 `ChatConversationView`。',
          '窗口与布局增强：`TopNavigationFluentWindow`、`DrawerWindow`、`FluentHybridWindow`、`FluentSplitter`、`DragOnlySplitter`、`MenuBar`。',
          '高频交互升级：`SortableTableWidget`、`MovableCommandBar`、`ResponsiveCommandBar`、`VerticalToolPanel`、`LabelLineEdit`、`ToolTipSlider`。',
          'M1–M29 路线图与重构：涵盖 M1–M9 基础扩展、M10–M17 工程治理/主题设计器/工作区/点云流式/多会话 AI 2.0/开发者工具、M18/M24 销毁安全与数据正确性、M19/M25 PEP 562 惰性导入（基础导入 ~79–95 ms）与千项菜单 O(N) 性能治理、M20/M26 自适应与无障碍、M21/M27 模块拆分与 API 注解 505/531、M22/M28 远程选择器 `RemoteSearchSelector` 与异步向导 `AsyncFormWizard`、M23/M29 兼容矩阵与干净检出链接门禁。',
          '统一桌面 Gallery（G1–G5 重构）：提供 13 个功能类别与 294 个控件级入口，兼容 53 个原始演示（17 官方 + 5 增强 + 31 二开），完成暗色主题适配与 M14–M16/M28 扩展入口集成；在线文档站保留原有 11 个分组与旧路由。'
        ]
      },
      {
        id: 'repos',
        heading: '仓库与资源',
        table: {
          headers: ['用途', '地址或说明'],
          rows: [
            ['维护仓库（PySide6）', 'https://github.com/liberalchang/PySide6-Fluent-Kit'],
            ['GitHub Releases 列表', 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases'],
            ['在线文档站（GitHub Pages）', 'https://liberalchang.github.io/PySide6-Fluent-Kit/'],
            ['PyPI 项目页（`2.1.2`）', 'https://pypi.org/project/PySide6-Fluent-Kit/'],
            ['配套窗口包 PyPI（`1.0.2`）', 'https://pypi.org/project/PySide6-Frameless-Kit/'],
            ['官方上游仓库', 'https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6'],
            ['Gitee 旧存档', '已停止维护，仅作历史存档']
          ]
        }
      },
      {
        id: 'license',
        heading: '许可证与问题反馈',
        paragraphs: [
          '非商业用途遵循 GPLv3 许可证；维护者：liber。Originally derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3)。',
          '反馈问题时，请附上操作系统、包版本（如 `2.1.2`）、最小复现代码与步骤，联系 `changxianglong@outlook.com` 或提交 GitHub Issue。'
        ]
      }
    ]
  },

  {
    id: 'quick-start',
    title: '快速使用',
    category: '快速入门',
    topGroup: 'install',
    lead: '两步接入 `PySide6-Fluent-Kit`：安装对应依赖，然后从 `fluentkit` 或对应子包导入控件。',
    sections: [
      {
        id: 'pypi-install',
        heading: '通过 PyPI 安装',
        paragraphs: [
          '当前推荐安装版本为 `2.1.2`（配套 `PySide6-Frameless-Kit==1.0.2`，导入名分别为 `fluentkit` 与 `framelesskit`）。请直接从 PyPI 安装该版本；请勿安装存在旧缓存污染的首版 `2.0.0` / `1.0.0`。如需离线安装，请按 [源码安装](#/source-install) 本地构建 wheel。',
          '基础控件无须 `numpy` 即可直接导入（M1 已完成 `numpy` / `vispy` 懒加载隔离，M11 延迟加载图像处理依赖，M19 进一步启用 PEP 562 顶层按需导出，基础导入约 79–95 ms）。三维场景数据组件与部分数据能力按需依赖 `numpy`，真实 3D 渲染与 `AcrylicLabel` 需要安装 `[full]`，压缩 PCD 读取另需可选 `open3d`。'
        ],
        switcher: {
          id: 'install-edition',
          label: '安装版本',
          options: [
            {
              key: 'lite',
              label: '精简版（基础控件）',
              lang: 'shell',
              note: '基础依赖：`PySide6>=6.5.0`、`PySide6-Frameless-Kit==1.0.2`、`darkdetect`（基础控件无须 `numpy`；三维数据组件按需补充 `numpy`）。',
              code: 'pip install PySide6-Fluent-Kit==2.1.2'
            },
            {
              key: 'full',
              label: '完整版 [full]',
              lang: 'shell',
              note: '额外依赖：`scipy`、`pillow`、`colorthief`、`PySide6-Addons`、`vispy>=0.9.0`、`numpy>=1.20.0`、`PyOpenGL>=3.1.0`（压缩 PCD 另需可选 `open3d`）。',
              code: 'pip install "PySide6-Fluent-Kit[full]==2.1.2"'
            }
          ]
        },
        callout: {
          type: 'warn',
          text: '若环境中此前误装了首版 `2.0.0` / `1.0.0`（其中曾误含 `qfluentwidgets` / `qframelesswindow_liber` 文件），请先执行 `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit`，再安装 `PySide6-Fluent-Kit==2.1.2` 与 `PySide6-Frameless-Kit==1.0.2`。若同一环境同时装有上游 `PySide6-Fluent-Widgets`，请再执行 `pip install --force-reinstall PySide6-Fluent-Widgets` 核对并恢复上游文件。版本变更见 [更新说明](#/changelog)。'
        }
      },
      {
        id: 'download-gallery',
        heading: '运行或获取 Gallery 桌面演示',
        paragraphs: [
          '统一桌面 **Liber Gallery** 集成 13 个功能类别、294 个控件级入口、双区主题设计器与窗口材质实时切换。当前可通过本地源码直接启动，或查看 GitHub Releases 获取可用安装包：'
        ],
        table: {
          headers: ['方式', '说明或地址'],
          rows: [
            ['本地源码直接启动（推荐）', '`python -B examples/liber_gallery/main.py`（或 `python -B -m examples.liber_gallery`）'],
            ['本地打包 Windows x64 安装包', '`python -B packaging/build_gallery_installer.py --mode prod --installer full`'],
            ['GitHub Releases 列表', 'https://github.com/liberalchang/PySide6-Fluent-Kit/releases'],
            ['PyPI 项目页', 'https://pypi.org/project/PySide6-Fluent-Kit/']
          ]
        },
        callout: {
          type: 'info',
          text: '如需查看本地打包脚本参数与自检命令，请参阅 [源码安装](#/source-install)；如需跳过完整编译检查构建计划，可执行 `python -B packaging/build_gallery_installer.py --dry-run`。'
        }
      },
      {
        id: 'import-rules',
        heading: '导入路径约定',
        paragraphs: [
          '以下二开或可选依赖子包未在顶层 `fluentkit/__init__.py` 自动导出，请按表显式导入：'
        ],
        table: {
          headers: ['模块或能力', '是否顶层导出', '推荐导入路径'],
          rows: [
            ['官方通用控件、窗口、`Vispy`、`ChatConversationView`', '是', '`from fluentkit import ...`'],
            ['流式对话（WebEngine）', '否', '`from fluentkit.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE`'],
            ['ECharts 图表与管理', '否', '`from fluentkit.components.charts import EChartsWidget, register_chart`'],
            ['ECharts 严格生命周期容器', '否', '`from fluentkit.components.charts.echarts_widget_strict import EChartsWidgetStrict`'],
            ['QML Hybrid 混合窗口', '否', '`from fluentkit.hybrid import FluentHybridWindow, HybridSplashScreen`'],
            ['命令栏 / 工具面板 View 封装', '否', '`fluentkit.components.widgets.command_bar_views` / `tool_panel_views`'],
            ['亚克力标签 `AcrylicLabel`', '否', '`from fluentkit.components.widgets.acrylic_label import AcrylicLabel`'],
            ['亚克力材质 / 多媒体', '否', '`fluentkit.components.material` / `fluentkit.multimedia`'],
            ['数据工作区 / 远程选择器 / 异步向导 (M14/M22/M28)', '否', '`from fluentkit.components.data_workspace import RemoteMultiSelector, AsyncFormWizard, FluentTreeGrid`'],
            ['工作区与停靠外壳 (M14)', '否', '`from fluentkit.components.workspace import DocumentTabView, WorkspaceManager, ResponsiveWorkspace`'],
            ['多会话 AI 工作台 (M16)', '否', '`from fluentkit.components.conversations import ConversationWorkspace, VirtualMessageList`'],
            ['主题设计器 (M13)', '否', '`from fluentkit.components.theme_designer import ThemeDesignerWidget, ThemeDesignerDialog`'],
            ['窗口材质控制器与表面解析', '否', '`fluentkit.window.material_controller` / `fluentkit.common.material_surface`']
          ]
        }
      },
      {
        id: 'minimal-app',
        heading: '最小窗口示例',
        paragraphs: [
          '以下为完整可独立运行示例：创建带侧栏导航、主题切换与 `InfoBar` 反馈的 `FluentWindow`。'
        ],
        codeBlocks: [
          {
            lang: 'python',
            kind: 'standalone',
            title: 'app.py',
            code: `import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout
from fluentkit import (
    FluentWindow, FluentIcon, PrimaryPushButton,
    SubtitleLabel, Theme, setTheme, setThemeColor, toggleTheme, InfoBar
)


class HomePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("homePage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 36, 36, 36)
        layout.setSpacing(14)
        layout.addWidget(SubtitleLabel("欢迎使用 PySide6-Fluent-Kit", self))

        btn = PrimaryPushButton(FluentIcon.CONSTRACT, "切换亮暗主题", self)
        btn.clicked.connect(lambda: (
            toggleTheme(),
            InfoBar.success("已切换", "主题样式已更新", parent=self)
        ))
        layout.addWidget(btn)
        layout.addStretch(1)


class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Quick Start")
        self.resize(900, 600)
        self.addSubInterface(HomePage(self), FluentIcon.HOME, "首页")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    setTheme(Theme.DARK)
    setThemeColor("#009faa")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())`
          }
        ]
      },
      {
        id: 'faq',
        heading: '常见问题排查',
        bullets: [
          '使用三维场景数据组件报 `ModuleNotFoundError: No module named numpy`：基础控件无须 `numpy`，按需执行 `pip install numpy` 或改用 `[full]`。',
          '提示找不到二开控件：确认加载的是 `PySide6-Fluent-Kit`（`python -c "import fluentkit as q; print(q.__version__, q.__file__)"`）。',
          '内置文案仍为英文：为 `QApplication` 安装 `FluentTranslator()`。',
          '`StreamingChatView` 或 `EChartsWidget` 缺少 WebEngine：确保已安装 `PySide6-Addons`（提供 `QtWebEngine`）。',
          '`VispyWidget2D` / `VispyWidget3D` 或 `VispySceneView` 提示不可用：执行 `pip install "PySide6-Fluent-Kit[full]"` 补齐 `vispy` 与 `PyOpenGL`（压缩 PCD 读取另需 `open3d`）。'
        ]
      }
    ]
  },

  {
    id: 'source-install',
    title: '源码安装',
    category: '快速入门',
    topGroup: 'install',
    lead: '需要调试控件源码、验证最新提交或构建离线 wheel 包供其他桌面工程使用时，统一使用项目根目录 `.venv`。',
    sections: [
      {
        id: 'clone-venv',
        heading: '克隆仓库与创建 .venv',
        paragraphs: [
          '项目维护分支为 `PySide6`，推荐 Python 3.11+。本项目不再使用 conda，统一使用 `.venv`。'
        ],
        codeBlocks: [
          {
            lang: 'shell',
            title: '准备开发虚拟环境',
            code: `git clone -b PySide6 --single-branch https://github.com/liberalchang/PySide6-Frameless-Kit.git
git clone -b PySide6 --single-branch https://github.com/liberalchang/PySide6-Fluent-Kit.git
cd PySide6-Fluent-Kit

python -m venv .venv
.venv\\Scripts\\activate
pip install -U pip setuptools wheel
pip install -e ../PySide6-Frameless-Kit
pip install -r requirements.txt`
          }
        ]
      },
      {
        id: 'editable',
        heading: '可编辑安装',
        switcher: {
          id: 'editable-mode',
          label: '可编辑安装选项',
          options: [
            {
              key: 'lite',
              label: '精简可编辑',
              lang: 'shell',
              note: '源码分支基础控件无须 `numpy`（M1 已按需懒加载隔离）；三维场景数据组件需要 `numpy`，真实 3D 渲染需要 `vispy`，压缩 PCD 需要 `open3d`。',
              code: 'pip install -e .'
            },
            {
              key: 'full',
              label: '完整可编辑 [full]',
              lang: 'shell',
              note: '同步安装 `vispy`、`numpy`、`scipy`、`pillow`、`colorthief` 与 `PyOpenGL`。',
              code: 'pip install -e ".[full]"'
            }
          ]
        },
        paragraphsAfter: [
          '安装后建议在仓库外目录运行一次导入检查，确认实际生效的包路径与版本号：'
        ],
        codeBlocks: [
          {
            lang: 'shell',
            title: '核对安装来源与版本',
            code: `python -c "import fluentkit as q; print(q.__version__, q.__file__)"`
          }
        ]
      },
      {
        id: 'wheel',
        heading: '构建本地 Wheel',
        paragraphs: [
          'Windows PowerShell 不会替 `pip` 展开字面量通配符 `*`。以下脚本先校验存在唯一 wheel 文件，再卸载旧包并安装新包，避免卸载后安装失败：'
        ],
        codeBlocks: [
          {
            lang: 'powershell',
            title: 'PEP 517 打包与安全安装（PowerShell）',
            code: `pip install -U build wheel twine
python -m build --sdist --wheel

$wheels = @(Get-ChildItem dist\\pyside6_fluent_kit-*-py3-none-any.whl)
if ($wheels.Count -ne 1) { throw "期望唯一 wheel，实际找到 $($wheels.Count) 个" }
$whl = $wheels[0].FullName

pip uninstall -y PySide6-Fluent-Kit
# 源码分支基础控件无须 numpy；三维数据组件需 numpy，真实 3D 渲染需 vispy，压缩 PCD 需 open3d：
pip install $whl
# 如需完整依赖：
# pip install "\${whl}[full]"`
          }
        ],
        callout: {
          type: 'warn',
          text: 'Windows 长路径提示：`fluentkit/components/chat_web/web/vendor/katex/fonts/` 下包含较长文件名。直接运行 `python -m build` 在临时解压 sdist 时可能触发 WinError 206，建议始终显式加上 `--sdist --wheel`。'
        }
      },
      {
        id: 'examples',
        heading: '运行示例与验证脚本',
        codeBlocks: [
          {
            lang: 'shell',
            title: '运行统一桌面 Gallery 与二开示例',
            code: `.venv\\Scripts\\activate
# 统一桌面 Gallery（合并官方/增强/二开全部演示，在仓库根目录执行）
python examples\\liber_gallery\\main.py
# 或
python -m examples.liber_gallery

# 旧入口默认转发到统一 Gallery
python examples\\gallery\\demo.py
# 旧版上游 Gallery（仅兼容保留）
python examples\\gallery\\demo.py --legacy

# 二开测试示例（详见 tests/TESTS_SUMMARY.md）
python tests\\test_sortable_table.py
python tests\\test_color_pickers.py
python tests\\test_command_bar_advanced.py`
          }
        ],
        paragraphsAfter: [
          '统一桌面 Gallery 左上提供“全部类别”与 13 个功能类别网格（含输入、布局、卡片与设置、数据与表单、导航、菜单与命令、窗口、反馈与弹窗、图标、外观与媒体、图表、绘图与三维、AI 对话），左下展示同类控件列表（294 个控件级入口，兼容 53 个原始演示），搜索栏常驻并提供来源筛选（全部来源 / 官方 / 增强 / 二开）与重置，右侧同步展示实时演示、示例代码、API 与说明及属性编辑页。支持 `Ctrl+K` 聚焦搜索、`Esc` 清空、`Tab` 顺序焦点与方向键 / `Enter` 切换。兼容 API 保留 `selectEntry()` / `entrySelected`（仅父演示切换触发）与 `currentPreview()` 原版页面适配，并新增 `selectItem()` / `itemSelected` / `visibleItemIds()` / `activeItemId()`。',
          'M14–M16 与 M22/M28 扩展入口保留各自独立子包与离线示例：`python -m examples.workspace.m14_workspace_demo`、`python examples/data_workspace/m14_data_workspace_demo.py`、`python -B examples/app_workflows/filter_batch_edit_app.py`、`python -B examples/app_workflows/drop_import_pipeline_app.py`、`python -B examples/app_workflows/remote_selector_app.py`、`python -B examples/app_workflows/async_form_wizard_app.py`、`python examples/vispy/m15_stream_demo.py`、`python examples/vispy/m15_project_demo.py`、`python examples/vispy/m15_surface_pick_demo.py` 与 `python examples/widgets/m16_conversations_demo.py`。',
          '预编译 Gallery Windows x64 安装包通过 GitHub Releases 页面（https://github.com/liberalchang/PySide6-Fluent-Kit/releases ）分发；如目标版本暂无预编译资产，可直接运行 `python -B examples/liber_gallery/main.py` 启动。如需本地打包，可通过 `packaging/build_gallery_installer.py`（Nuitka standalone + Inno Setup 6）构建，并通过 `packaging/gallery_entry.py --smoke-report`（可选 `--smoke-items`、`--smoke-items-only`）验证 53 个原始演示、12 个原版 `GalleryInterface` 页面与全部控件级目标。绘图工作台在桌面 Gallery 下提供 `vispy-2d-3d-drawing/drawing-view-workbench`（示例场景）与 `vispy-2d-3d-drawing/drawing-view-workbench-blank`（空白画布从零绘制）两个入口，两个业务组合示例在 `file-manager-page/paged-data-workspace` 内提供按需启动入口。'
        ]
      },
      {
        id: 'publish',
        heading: '发版校验与上传 PyPI',
        paragraphs: [
          '发版前统一更新 `fluentkit/_version.py` 中的语义化版本号（当前版本 `2.1.2`），`setup.py` 与包入口共用该单一版本源，先推送对应 Git 标签 `v<version>`，并通过 `twine check --strict`：'
        ],
        codeBlocks: [
          {
            lang: 'powershell',
            title: '校验并上传',
            code: `.\\.venv\\Scripts\\twine.exe check --strict dist\\*

$env:TWINE_USERNAME = "__token__"
$env:TWINE_PASSWORD = "<你的-PyPI-Token>"
.\\.venv\\Scripts\\twine.exe upload dist\\*`
          }
        ]
      }
    ]
  },

  {
    id: 'changelog',
    title: '更新说明',
    category: '快速入门',
    topGroup: 'guide',
    lead: '按版本倒序记录 `PySide6-Fluent-Kit`（当前版本 `2.1.2`，`2026-12-31`）及历史版本的主要变更。',
    sections: [
      {
        id: 'v2-1-2',
        heading: '2.1.2（2026-12-31，Windows 对话框关闭 HWND 误重建修复补丁版）',
        paragraphs: [
          'PyPI：`https://pypi.org/project/PySide6-Fluent-Kit/2.1.2/`；配套窗口依赖：`PySide6-Frameless-Kit==1.0.2`（导入名 `framelesskit`）；GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          'Windows 原生框架生命周期修复：通过 `internalWinId()` 解析原生窗口句柄，在对话框关闭/销毁的瞬态 `WinIdChange` 中跳过主题同步，避免同级控件被提升为残留原生子 HWND；事件过滤器与批量同步仅处理已创建窗口，保留显式 API 创建路径；`DWMMenu` 的 `WinIdChange` 阴影处理避免 `winId()` 重入。',
          '回归测试：新增关闭期 apply/filter/sync、菜单生命周期及真实 Windows 环境下 `FluentWindow` 对话框关闭场景回归测试（`tests/test_native_frame_theme.py`）。'
        ]
      },
      {
        id: 'v2-1-1',
        heading: '2.1.1（2026-12-31，PyPI 元数据与搜索发现优化补丁版）',
        paragraphs: [
          'PyPI：`https://pypi.org/project/PySide6-Fluent-Kit/2.1.1/`；配套窗口依赖：`PySide6-Frameless-Kit==1.0.2`（导入名 `framelesskit`）；GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          'PyPI 与包元数据：扩充 `setup.py` keywords、description、classifiers 与 project_urls；README 增加徽章、Qt 6 / WinUI 3 / Windows 11 Mica·Acrylic 关键词及英文文档站与 llms.txt 入口。',
          '文档站搜索发现：新增英文落地页 `/en/`、`llms.txt`、Atom 更新订阅 `feed.xml`、IndexNow 验证与 Pages 部署后自动提交；首页与静态页补充 SoftwareApplication / BreadcrumbList / FAQPage 结构化数据、og:image 与 hreflang；首页加入 Bing `msvalidate.01` 验证。',
          '测试稳定性：修复 Linux CI 无中文字体环境下自动展开宽度字体回归用例误判。',
          'Gallery 打包图标修复：打包脚本、Inno Setup 与冻结入口统一使用新的多尺寸 Liber Gallery 图标（含 256px），移除旧 packaging/assets/gallery.ico。'
        ]
      },
      {
        id: 'v2-1-0',
        heading: '2.1.0（2026-12-31，窗口材质合成、标题栏与自适应导航增强）',
        paragraphs: [
          'PyPI：`https://pypi.org/project/PySide6-Fluent-Kit/2.1.0/`；配套窗口依赖：`PySide6-Frameless-Kit==1.0.2`（导入名 `framelesskit`）；GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          '窗口材质与标题栏修复：Qt 6.10+ 恢复 `Qt.NoTitleBarBackgroundHint` 并在原生 HWND 清除 `WS_SYSMENU`，同时消除最小化/最大化/关闭按钮重影与 Mica / Mica Alt / Acrylic 原生透明合成回归；修复 Filled 侧栏与窄窗 MENU 浮层背景、`DrawerWindow` 材质接线与 Hybrid 材质刷新路径；侧栏与窄窗 MENU 统一位于完整标题栏下方。',
          '导航自适应（可选开启）：`FluentWindow` / `SplitFluentWindow` / `FilledFluentWindow` / `FilledSplitFluentWindow` 新增 `autoResizeNavigation` / `autoExpandWidth` / `autoDetectContentMinimumWidth`；`NavigationPanel` / `NavigationInterface` 支持自动展开宽度、内容最小宽度感知与迟滞区间自动展开/折叠，`NavigationWidget` 支持逐实例 `setExpandWidth()`。',
          'Liber Gallery 与文档：新增自适应侧栏与内容最小宽度约束演示，更新 Gallery 图标并设置 Windows 任务栏图标；新增窗口标题栏/导航回归与云母/亚克力窄窗材质测试；补充问题排查记录与桌面像素验收脚本。'
        ]
      },
      {
        id: 'v2-0-2',
        heading: '2.0.2（2026-12-30，打包隔离、配置迁移保护与国际化修复）',
        paragraphs: [
          'PyPI：`https://pypi.org/project/PySide6-Fluent-Kit/2.0.2/`；配套窗口依赖：`PySide6-Frameless-Kit==1.0.2`（导入名 `framelesskit`）；GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          '打包防回归与严格审计：`setup.py` 新增隔离暂存目录 `_CleanStageBdistWheel` 与原子落盘校验，收紧 `build_and_verify_wheel.py` / `verify_m29_release_candidate.py` / `check_resources.py` 全归档白名单与 `dist-info` 身份审计。',
          '配置迁移与国际化修复：`QConfig` 自动迁移旧组 `QFluentWidgets` 至 `FluentKit` 并在首次 `save()` 前生成 `.legacy-backup` 备份；`FluentTranslator` 新增语言级回退（修复 `ar_EG` / `ar_SA` 等阿拉伯语区域）并清理失败实例。',
          '文档、链接与测试清理：修正文档版本、下载入口与共存指引，修复 SEO 残句，`tests/test_m15_project.py` 改为自包含联测，清理 11 个无引用旧手工脚本并新增清理回归测试。'
        ]
      },
      {
        id: 'v2-0-1',
        heading: '2.0.1（2026-12-30，干净重打包修订版）',
        paragraphs: [
          'PyPI：`https://pypi.org/project/PySide6-Fluent-Kit/2.0.1/`；配套窗口依赖：`PySide6-Frameless-Kit==1.0.1`（导入名 `framelesskit`）；GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          '打包修复：收紧 `setup.py` 包发现为 `find_packages(include=["fluentkit", "fluentkit.*"])` 并以干净目录重建，修复首版 `2.0.0` wheel 误包含旧包 `qfluentwidgets` 文件的问题。',
          '依赖更新：切换为干净重打包的 `PySide6-Frameless-Kit==1.0.1`。'
        ]
      },
      {
        id: 'v2-0-0',
        heading: '2.0.0（2026-12-30，全面独立命名与版本化迁移；已由 2.0.1 替代）',
        paragraphs: [
          '注意：首版 `2.0.0` 与窗口库 `1.0.0` 的 PyPI 构建误带入旧缓存文件，请改用 `PySide6-Fluent-Kit==2.0.1` 与 `PySide6-Frameless-Kit==1.0.1`。GitHub Releases：https://github.com/liberalchang/PySide6-Fluent-Kit/releases 。'
        ],
        bullets: [
          '独立包名与导入名：PyPI 分发包名迁移为 `PySide6-Fluent-Kit`，Python 顶层包迁移为 `fluentkit`，源码目录移除旧包名转发壳。',
          '独立版本号与依赖：启用语义化版本 `2.0.0`，配套窗口库切换为 `PySide6-Frameless-Kit==1.0.0`。',
          '资源与文档站同步：Qt 翻译资源重命名为 `fluentkit.<locale>.ts/.qm` 并重编 `resource.py`；`.ui` 提升控件头切换为 `<header>fluentkit</header>`；文档站品牌、规范 URL、SEO 描述与静态页页脚目录全面同步。'
        ]
      },
      {
        id: 'v1-11-3-post6',
        heading: '1.11.3.post6（2026-12-30，M18–M29 稳定性、性能、无障碍、API 治理与业务组合）',
        paragraphs: [
          '历史版本（改名前分发包 `PySide6-Fluent-Widgets-Liber`）。Git Tag：`v1.11.3.post6`；配套窗口依赖：`PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0`；完整历史记录见仓库 `CHANGELOG.md`。'
        ],
        bullets: [
          '稳定性与数据正确性（M18 / M24）：根治 PySide6 6.12.1 `destroyed(QObject*)` 销毁期包装重建引发的 Windows `0xC0000374` 崩溃（统一迁移至 `destroyed[()]` 零位置参数回调）；修复 `ComboBoxBase` 同名项错选、前导空格与弹出期删项越界（[下拉框](#/combos)）；修复 `ModelComboBoxBase` 参数位次、假值、批插反序与外部模型变更同步；修复 `DataEditHistory` / `PagedDataSourceController` / `FilterBatchEditPage` 乐观锁撤销覆盖（引入 `peekUndo` / `commitUndo`）与 `DropImportPipeline` 写入回调异常恢复（[数据工作区](#/data-workspace)）。',
          '性能与缓存治理（M19 / M25）：启用 PEP 562 顶层惰性导出，基础导入由 ~514 ms 降至 ~79–95 ms（零重型可选依赖预载）；共享 `RoundMenu` O(N) 批量布局使千项普通单选由 ~3.50 s 降至 ~84 ms（千项多选 ~18 ms，[提示与菜单](#/flyout-menu)）；10 万行筛选改用异步可取消分块扫描（主线程发起 ~6 ms，端到端 ~25 ms）；`AsyncPagedWindowCache` 支持令牌作用域回收与缩容越界裁切（[数据工作区](#/data-workspace/RequestEpochGuard)）。',
          '页面适配、无障碍与国际化（M20 / M26）：25 项 P1 控件无障碍、设计令牌、三档密度与对比度统一；`RoundTabBar` 支持 320px 活动标签优先宽度、双语溢出菜单与 125%–200% 字体缩放（[标签页与滚动](#/tabs-scroll)）；`DropImportPipeline`（640×520）与 `FilterBatchEdit`（960×680）完成自适应布局与动态双语切换不重置编辑状态，新增 `scripts/verify_m26_a11y_layout.py` 与读屏手工验收脚本。',
          '架构边界、API 治理与持续集成（M21 / M27）：`fluentkit.components.data_workspace` 启用惰性导出（仅导 `workflow_guard` 零 `QtWidgets`/`QtGui`）；拆分 6 个大文件（`workbench.py`、`designer_window.py`、`scene_view.py`、`feedback_progress.py`、`inputs_combos.py`、`feedback_notification.py`）；公开 API 维持 **731 项**（531 可检调用中 **505** 项完整注解、21 项部分注解、仅 5 项外部/Qt 未注解）；新增测试分类严格门禁与 `scripts/benchmark_m27_trends.py` 性能趋势基准。',
          '常用业务组合（M22 / M28）：新增 [RemoteSearchSelector](#/data-workspace/RemoteSearchSelector)（`RemoteSingleSelector` / `RemoteMultiSelector` + 10 万条按页加载、业务 ID 保真、跨页保留已选、失效项解释与一键清理）与 [AsyncFormWizard](#/data-workspace/AsyncFormWizard)（同步+异步双阶段校验、提交前复验并撤销过期审批、草稿保留与快照恢复、取消重入、失败重试幂等），配套独立示例（[AppWorkflows](#/data-workspace/AppWorkflows)）与 Gallery 按需启动入口（`file-manager-page/paged-data-workspace`）。',
          '发布、文档站补齐与长期支持（M23 / M29）：新增 `scripts/check_clean_checkout_links.py` 干净检出链接门禁与 `scripts/verify_m29_release_candidate.py` 候选包哈希/资源/平台矩阵可追溯校验；GitHub Pages 新增 [数据工作区 (M14/M22/M28)](#/data-workspace)、[工作区与停靠外壳 (M5/M14)](#/workspace-tools) 与 [多会话 AI 工作台 (M8/M16)](#/ai-conversations) 3 个专页，补齐材质 API、设计令牌、DrawingView 扩展协议与 12 项缺失顶层控件/别名（共 57 个静态页）。'
        ]
      },
      {
        id: 'v1-11-3-post5',
        aliases: ['ext-controls-2026-12-29'],
        heading: '1.11.3.post5（2026-12-29，112 项扩展 Fluent 控件与 GitHub Pages 同步）',
        paragraphs: [
          '历史版本（改名前分发包 `PySide6-Fluent-Widgets-Liber`，PyPI：`https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post5/`，Git Tag：`v1.11.3.post5`）。完整历史链接见仓库 `CHANGELOG.md`。'
        ],
        bullets: [
          '完成 **112 项扩展 Fluent 控件**实现（达成原站 131 项 PRO 对标清单全覆盖）、11 个单元测试文件及 Liber Gallery 交互预览合入（扩展至 13 个功能类别、294 个控件级入口，顶层导出 731 项）。',
          '修复隐藏轮播未暂停、`QWidget` 样式保留与 `RoundProgressInfoBar` 进度环/标题间距问题。',
          '补齐 17 张真实 Windows Qt 渲染总览截图（`docs/site/assets/ext/*.png`）并同步至 16 个官方控件页与 [扩展颜色选择器](#/color-pickers) 页，完整对照表见 [差异与覆盖清单](#/differences/ext-pro-parity-112)。',
          '覆盖 [按钮](#/buttons)、[复选框与开关](#/selection)、[下拉框](#/combos)、[滑动条与数值输入](#/sliders)、[文本与标签输入](#/text-inputs)、[卡片与布局](#/cards-layout)、[Fluent 窗口](#/windows)、[导航组件](#/navigation-widgets)、[消息条与徽标](#/feedback)、[进度指示](#/progress)、[列表、树与表格](#/data-views)、[标签页、翻页与滚动](#/tabs-scroll)、[日期与时间](#/date-time)、[弹窗与对话框](#/dialogs)、[设置卡片](#/settings) 与 [亚克力与多媒体](#/material-media)。'
        ]
      },
      {
        id: 'v1-11-3-post4',
        heading: '1.11.3.post4（2026-12-28，修复 Linux 下 Hybrid 窗口 QtQml 导入崩溃）',
        paragraphs: [
          '历史版本（改名前分发包 `PySide6-Fluent-Widgets-Liber`，PyPI：`https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post4/`，Git Tag：`v1.11.3.post4`）。完整历史链接见仓库 `CHANGELOG.md`。'
        ],
        bullets: [
          '修复 Linux/离屏环境中在多个界面测试后首次切换到 Hybrid 窗口入口时，`PySide6.QtQml` 在 `PySide6.QtQuickWidgets` 之后首次导入触发段错误的问题：调整 `fluentkit/hybrid/fluent_hybrid_window.py` 导入顺序，先导入 `QtQml.QQmlPropertyMap` 再导入 `QtQuickWidgets.QQuickWidget`。',
          '行为与公开 API 保持不变；本版本替换 1.11.3.post3，其余内容与 1.11.3.post3 相同。'
        ]
      },
      {
        id: 'v1-11-3-post3',
        heading: '1.11.3.post3（2026-12-28，Fluent 材质、DrawingView 工作台与文档站扩充）',
        paragraphs: [
          '历史版本（改名前分发包 `PySide6-Fluent-Widgets-Liber`，PyPI：`https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post3/`；配套旧窗口包 PyPI：`https://pypi.org/project/PySide6-Frameless-Window-Liber/0.8.2.post1/`，Git Tag：`v1.11.3.post3`）。完整历史链接见仓库 `CHANGELOG.md`。'
        ],
        bullets: [
          'Fluent 窗口材质与控件表面：新增统一 `WindowMaterialController` 与 `material_policy` / `material_surface`（`surface_spec`、`surface_color`、`effects_allowed`、`subscribe_material_surface`），支持 `solid` / `mica` / `mica_alt` / `acrylic` / `high_contrast` 及 `base` / `nav` / `content` / `card` / `input` / `popup` / `data` 角色与交互状态；窗口仓库新增 DWM SystemBackdrop（属性 38）与旧版 WCA 回退、回读诊断及清理 API；新增 `windowMaterial` 配置并兼容旧 `windowEffect` 迁移。',
          '材质适配覆盖容器、导航、基础控件、菜单/提示/抽屉/弹出层安全采样与数据/专业模块（表格绘制缓存）；Gallery 新增窗口材质验收页，主题设计器接入材质桥接；修复云母悬停提示黑框、非全屏滚动条与控件重叠、暗色滚动条/弹层/高对比度样式，左侧导航与底部状态栏跟随 `fluentMaterial` 动态刷新。',
          'DrawingView 二维绘图工作台：功能区域 `Z`、空白画布从零绘制与按需底图、路径自动建站（约束校验、冲突双选项与原子撤销）、路径正向/反向/双向方向（属性面板、对象列表、叠加层箭头与 SVG 标记）、对象重命名与相机实时同步；批量删除/改色/图层显隐与覆盖层缓存优化。',
          '其他增强与修复：Vispy 线框/实体模式、法线光照、ColorBar 与 PCD 分块读取器注册；新增 `ResponsiveWorkspace`；修复 M14/M15/M16 演示暗色主题与原生标题栏同步跳过隐藏子对话框。',
          '文档站与发布：GitHub Pages 文档站补齐 43 个官方开源控件（含 `ComboBoxMenu` 原站 `ComboMenu` 差异说明）、新增 6 个独立指南页（图标、主题与样式、QConfig 配置、Qt Designer 提升控件、国际化与翻译、常见问题 FAQ）与 PRO 覆盖对照表，共 54 个静态页；控件库依赖切换为历史版本 `PySide6-Frameless-Window-Liber==0.8.2.post1`。'
        ]
      },
      {
        id: 'drawing-workbench-2026-12-28',
        heading: '2026-12-28 · DrawingView 工作台与交互增强明细',
        bullets: [
          '原生 Fluent 二维绘图工作台 `DrawingViewWorkbench`：左侧工具导轨集成选择(`V`) / 平移(`H`) / 功能区域(`Z`) / 站点(`S`) / 路径(`A`) / 矩形(`R`) / 多边形(`G`) / 折线(`L`) / 椭圆(`O`) / 曲线(`B`) / 点(`P`)，较矮视口显示 `↓ 更多工具` 滚动提示（[Vispy 绘图](#/vispy/DrawingViewWorkbench)）。',
          '功能区域工具（`Z`）：画布上方上下文栏支持切换矩形/多边形（`set_zone_shape`）与 5 种预设（`zone` 功能区 / `staging` 备货区 / `slot` 库位 / `review` 复核区 / `charge` 充电区，`set_zone_preset`），以一步可撤销事务写入 `zones` 层并赋予语义名称、配色与 `userData={"role":"zone","zoneType":...}`。',
          '空白画布与从零绘制：`DrawingViewWorkbench(blank=True)` / `new_blank_scene()` / 顶栏「空白」清空示例对象、关系、底图配准与历史，保留 4 个语义空图层且 SVG/叠加层无示例底图残留；`load_demo_basemap_only()` / 图层栏「示例底图」按需加载底图，`reset_demo_scene()` 恢复完整示例（[空白画布](#/vispy/DrawingViewWorkbenchBlank)）。',
          '路径自动建站、约束校验与方向：路径工具（`A`）支持已有站点吸附及空白处自动建站（单步原子撤销，`Esc` 中途取消零残留，受 `stations`/`paths` 锁定或隐藏保护）；定长+定角与已有站点冲突时触发 `STATION_LENGTH_CONFLICT` 双选项且零提交，仅定长按点击方向截取、仅定角投影至射线。新增正向 `forward` / 反向 `reverse` / 双向 `bidirectional` 路径方向（属性面板下拉框、对象列表后缀、叠加层箭头与 SVG `marker-start`/`marker-end`，一步撤销且锁定禁用）。',
          '对象重命名与实时相机同步：属性面板「名称」支持重命名；监听 Vispy `camera.transform.changed` -> `cameraChanged` 即时同步叠加层、点阵缓存、缩放百分比与底部 X/Y 读数（空闲悬停跳过全量叠加层重绘）；`InteractiveDrawingWidget` 新增 `show_coord_label`、`setCoordLabelVisible()` / `isCoordLabelVisible()`、`setPathDirection()` / `getPathDirection()`，工作台默认隐藏旧浮动坐标标签避免与右下角缩放条重叠。'
        ]
      },
      {
        id: 'v1-11-3-post2',
        heading: '1.11.3.post2（2026-12-26，M10–M17、Gallery G1–G5 与 M13 重构）',
        paragraphs: [
          '历史版本（改名前分发包 `PySide6-Fluent-Widgets-Liber`，PyPI：`https://pypi.org/project/PySide6-Fluent-Widgets-Liber/1.11.3.post2/`，Git Tag：`v1.11.3.post2`）。完整历史链接见仓库 `CHANGELOG.md`。'
        ],
        bullets: [
          'M10 稳定性与工程治理：提供 Vispy 加载任务句柄、按路径等待文件释放与全部任务排空通知；统一静态版本源至 `fluentkit/_version.py` 并新增资源一致性检查、干净构建/双环境 wheel 验证及 CI 工作流。',
          'M11 启动性能与资源优化：延迟加载图像处理依赖（基础导入不再预载 NumPy/PIL/SciPy/colorthief），新增 QSS 与 SVG 缓存、Gallery 页面复用策略与性能基准。',
          'M12 核心架构与兼容迁移：拆分资产读取器、数据网格、命令栏、布局与菜单，保留原导入路径并增加公开 API 快照校验。',
          'M13 设计体系与主题设计器双区重构：重构为左侧设置 + 右侧实时预览 + 固定底栏与三档响应式断点，提供中文目录（29 颜色 + 99 尺寸 + 7 动效 + 6 常用）、行内编辑、7 类动效预览、草稿局部求值、槽位清除、合并与三方冲突检测、Fluent `SpinBox`/`ScrollArea`/`ComboBox`/`RoundMenu` 替换及真实 Windows DWM Mica/Acrylic 材质与安全降级恢复；明确标注右侧「预览示例 · 项目管理」为模拟示例页。',
          'M14 数据与工作区：新增异步分页数据源、安全过滤 AST、表单绑定、文档标签、停靠布局恢复与任务/日志/通知中心（修复 `examples/workspace/m14_workspace_demo.py` 中 `density()` 导入错误并完成暗色主题适配）。',
          'M15 工程可视化：新增分块点云流式读取、表面拾取、测量与场景工程，OBJ/XYZ/LAS 扩展读取器显式注册（[绘图扩展](#/liber-drawing)）。',
          'M16 AI 交互组件 2.0：新增多会话工作区，支持离线回放、虚拟化长消息列表、工具审批与附件卡片（[AI 扩展](#/liber-ai)）。',
          'M17 开发者生态与交付：在 Liber Gallery 中为 `NumberBox`、`FluentDataGrid`、`EChartsWidget` 增加延迟加载属性编辑页，提供项目模板、示例校验与离线发布演练工具。',
          'Liber Gallery G1–G5 重构与暗色适配：桌面导航升级为 13 个功能类别与 179 个控件级入口（兼容 53 个原始演示：17 官方 + 5 增强 + 31 二开），支持常驻搜索、来源筛选与重置；将原生控件迁移至 `fluentkit` 并完成暗色主题适配，预编译安装包通过 GitHub Releases 分发。',
          'Windows 原生标题栏暗色同步：普通 `QWidget`/`QDialog` 原生边框窗口随主题自动切换 DWM 暗色标题栏，顶层导出 `applyNativeWindowFrameTheme`、`syncNativeWindowFrames`、`installNativeWindowFrameSync`（[通用与主题](#/common-utils)）。',
          '修复：`fluentkit.hybrid` 自动导入 `resource_qml` 并修复 Qt 6.12+ Windows QRhi/OpenGL 冲突（[Hybrid 窗口](#/hybrid-window)）；修复 `Drawer` 关闭按钮布尔槽与 `DrawerWindow` 主题背景（[抽屉窗口](#/drawer-window)）；修复 `FluentIcon.STOP_WATCH` 深浅主题路径大小写问题。'
        ]
      },
      {
        id: 'v1-11-3-post1',
        heading: '1.11.3.post1（历史基线：Liber 二开与 M1–M9 增强）',
        paragraphs: [
          '基于上游 `v1.11.3`（`d6f5a01`）维护，保留全部共享模块并扩展二开组件库与 M1–M9 路线图能力；统一桌面 Gallery 提供 13 个功能类别与控件级导航，兼容 53 个原始演示（17 官方 + 5 增强 + 31 二开）及 M14–M16 扩展入口（在线文档站保留原有 11 个分组与路由）。'
        ],
        bullets: [
          '数据可视化与工程三维：`VispyWidget2D` / `VispyWidget3D` / `DrawingView` / `InteractiveDrawingWidget`（[Vispy 绘图](#/vispy)），多格式三维场景 `read_asset` / `VispySceneView` / `ScenePropertyPanel` / `LayerPanel` / `AxisIndicator` / `ViewCube` / `ScaleBar` / `MeasureTool`（[绘图扩展](#/liber-drawing)），以及 `EChartsWidget` / `EChartsWidgetStrict` / `ChartManager`（[ECharts 图表](#/echarts)、[图表扩展](#/liber-charts)）。',
          '聊天与 AI 辅助：WebEngine 流式对话 `StreamingChatView`（[流式对话](#/chat-streaming)），纯 Qt 原生对话 `ChatConversationView` / `ChatMessageWidget` / `CodeBlockWidget` / `ChatBubble`（[原生对话](#/chat-native)），以及原生流式 `AssistantPanel` / `ToolCallCard` / `DiffView` / `ApprovalCard` / `CitationView`（[AI 扩展](#/liber-ai)）。',
          '窗口与导航：`TopNavigationFluentWindow` / `TopNavigationBar` 及轻量模式（[顶部导航](#/top-navigation)、[导航扩展](#/liber-navigation)），`DrawerWindow` / `Drawer`（[抽屉窗口](#/drawer-window)），`FluentHybridWindow` / `HybridSplashScreen`（[Hybrid 窗口](#/hybrid-window)），`MenuBar` / `MenuBarItem`（[菜单栏](#/menu-bar)），[窗口扩展](#/liber-windows)。',
          '命令体系与工具面板：`VerticalCommandBar` / `ResponsiveCommandBar` / `MovableCommandBar` 及 `*CommandBarView`（[命令栏](#/command-bar)），`CommandManager` / `CommandPalette`（[命令扩展](#/liber-command)），`VerticalToolPanel` 及多种 `ToolPanelView`（[工具面板](#/tool-panel)）。',
          '数据、表单与布局：`SortableTableWidget` / `SortableTableView`（[数据视图](#/data-views)），`FluentDataGrid` / `PropertyGrid` / `FluentForm` 与文件管理组合页（[数据扩展](#/liber-data)），`FluentSplitter` / `DragOnlySplitter`（[分割器](#/splitter)），`AdaptiveLayout` / `AdaptiveGridLayout` / `ListDetailsView` / `FluentDockWidget`（[布局扩展](#/liber-layout)）。',
          '输入、反馈、颜色与图标：`LabelLineEdit`（[文本输入](#/text-inputs)），`ClickableSlider` / `ToolTipSlider`（[滑动条](#/sliders)），`NumberBox` / `UnitSpinBox` / `PathPicker` / `ChatInput`（[输入扩展](#/liber-input)），`CircleColorPicker` / `ScreenColorPicker` / `ColorButton` / `ColorPalette` / `DropDownColorPalette`（[颜色选择器](#/color-pickers)），`StateView` / `EmptyState` / `Skeleton` / `StatusBadge` / `Tag` / `StatusBar`（[反馈扩展](#/liber-feedback)），`AntDesignIcon`（600 个）与 `DrawIcon`（9 个）（[扩展图标](#/extra-icons)、[图标扩展](#/liber-icons)）。',
          '设计令牌与稳定性：新增语义色/尺寸/三档密度/减少动效（`designTokens`，见 [通用与主题](#/common-utils)）、`numpy`/`vispy` 可选懒加载、Vispy `depth_mask` 修复、`BreadcrumbBar` 像素字号修复与统一桌面 Gallery。'
        ]
      },
      {
        id: 'v1-11-3',
        heading: 'v1.11.3（上游基线）',
        bullets: [
          '修复 macOS 上 `ToolTip` 原生阴影渲染异常（[提示与浮出](#/flyout-menu)）。',
          '修复下拉菜单按钮禁用样式与 `Pivot` 导航项位置问题（[导航组件](#/navigation-widgets)）。'
        ]
      },
      {
        id: 'v1-11-2',
        heading: 'v1.11.2（上游基线）',
        bullets: [
          '新组件：添加自适应流式布局 `AdaptiveFlowLayout`（[卡片与布局](#/cards-layout)）。',
          '新特性：支持设置 `AcrylicBrush` 最大图片分辨率（[亚克力与多媒体](#/material-media)）。',
          '修复：`FastCalendarPicker` 部分日期无法选择问题（[日期与时间](#/date-time)）。'
        ]
      },
      {
        id: 'v1-11-0',
        heading: 'v1.11.0（上游基线）',
        bullets: [
          '新组件：添加 `FluentTitleBarButton`（[Fluent 窗口](#/windows)）。',
          '新特性：添加波兰语翻译（[主题与配置](#/common-utils)）；优化平滑滚动算法在高分屏下的性能（[标签页与滚动](#/tabs-scroll)）。'
        ]
      },
      {
        id: 'v1-10-5',
        heading: 'v1.10.5（上游基线）',
        bullets: [
          '新组件：添加 `FluentWidget` 组件（[Fluent 窗口](#/windows)）。'
        ]
      },
      {
        id: 'v1-10-3',
        heading: 'v1.10.3（上游基线）',
        bullets: [
          '新特性：添加侧边导航菜单折叠状态记忆功能，优化 `NavigationBar` 指示器动画（[导航组件](#/navigation-widgets)）。'
        ]
      },
      {
        id: 'v1-10-0',
        heading: 'v1.10.0（上游基线）',
        bullets: [
          '新组件：添加 `NavigationUserCard` 组件（[导航组件](#/navigation-widgets)）。',
          '新特性：添加侧边导航栏分组标题、日期时间连续滚动（[日期与时间](#/date-time)）、重载 `FluentWindow` 添加子界面方法（[Fluent 窗口](#/windows)），优化指示器滑动动画并修复工具提示抢焦点。'
        ]
      },
      {
        id: 'v1-9-2',
        heading: 'v1.9.2（上游基线）',
        bullets: [
          '新特性：添加 `ExpandGroupSettingCard` 快捷插入分组（[设置卡片](#/settings)）。',
          '修复：修复多列树状组件背景绘制问题与 `FluentWindow` 使用 WebEngine 的背景问题（[Fluent 窗口](#/windows)）。'
        ]
      },
      {
        id: 'v1-9-1',
        heading: 'v1.9.1（上游基线）',
        bullets: [
          '修复：圆角菜单样式、工具提示窗口置顶（[提示与菜单](#/flyout-menu)）、样式表管理器遍历、颜色对话框光标位置（[弹窗与对话框](#/dialogs)）及文件夹设置卡字体颜色（[设置卡片](#/settings)）。'
        ]
      },
      {
        id: 'v1-9-0',
        heading: 'v1.9.0（上游基线）',
        bullets: [
          '新特性：添加自定义组件库字体功能（[主题与配置](#/common-utils)）。',
          '修复：按钮图标为空布局、菜单快捷键文本截断、macOS 主题监听器及 `InfoBar` 打包 RuntimeError（[消息条与徽标](#/feedback)）。'
        ]
      },
      {
        id: 'v1-8-7',
        heading: 'v1.8.7（上游基线）',
        bullets: [
          '修复：多列树状组件背景重叠问题（[列表、树与表格](#/data-views)）。'
        ]
      },
      {
        id: 'v1-8-6',
        heading: 'v1.8.6（上游基线）',
        bullets: [
          '新组件：添加支持数据模型的下拉框 `ModelComboBox` 与可编辑 `EditableModelComboBox`（[下拉框](#/combos)）。',
          '修复：手风琴组件折叠与表格组件设置文本颜色报错（[列表、树与表格](#/data-views)）。'
        ]
      },
      {
        id: 'v1-8-4',
        heading: 'v1.8.4（上游基线）',
        bullets: [
          '新特性：动态显示侧边导航界面滚动条（[导航组件](#/navigation-widgets)）。',
          '修复：头像组件更新图像后尺寸问题（[标签与图标](#/labels-icons)）与动态添加侧边导航子菜单布局问题。'
        ]
      },
      {
        id: 'v1-8-3',
        heading: 'v1.8.3（上游基线）',
        bullets: [
          '修复：播放栏时间格式化（[亚克力与多媒体](#/material-media)）及子菜单在屏幕边缘覆盖父菜单问题（[提示与菜单](#/flyout-menu)）。'
        ]
      },
      {
        id: 'v1-8-2',
        heading: 'v1.8.2（上游基线）',
        bullets: [
          '新特性：禁用 `FluentWindow` 弹出动画（[Fluent 窗口](#/windows)），自定义滚动条颜色和显示模式（[标签页与滚动](#/tabs-scroll)）。',
          '修复：`Flyout` 在 macOS 下中文输入法问题与 `TreeWidget` / `TreeView` 悬浮及折叠问题（[列表、树与表格](#/data-views)）。'
        ]
      },
      {
        id: 'v1-8-1',
        heading: 'v1.8.1（上游基线）',
        bullets: [
          '修复：图标字体模糊问题（[标签与图标](#/labels-icons)）。'
        ]
      },
      {
        id: 'v1-8-0',
        heading: 'v1.8.0（上游基线）',
        bullets: [
          '新特性：支持图标字体（[标签与图标](#/labels-icons)）、自定义视图/导航/输入框/复选框/单选/滑动条/开关/数字框/日期选择器多项颜色（[主题与配置](#/common-utils)）、`ScrollArea` 平滑滚动模式（[标签页与滚动](#/tabs-scroll)）及拖拽遮罩对话框（[弹窗与对话框](#/dialogs)）。',
          '修复：`TreeWidget` 单击箭头无法折叠与 `FastCalendarPicker` 关闭后无响应问题。'
        ]
      },
      {
        id: 'v1-7-7',
        heading: 'v1.7.7（上游基线）',
        bullets: [
          '新特性：添加西班牙语翻译（[主题与配置](#/common-utils)）。',
          '修复：编辑框补全问题（[文本与标签输入](#/text-inputs)）。'
        ]
      },
      {
        id: 'v1-7-6',
        heading: 'v1.7.6（上游基线）',
        bullets: [
          '新特性：支持移除 `FluentWindow` 子界面（[Fluent 窗口](#/windows)）及重置日历/时间选择器（[日期与时间](#/date-time)）。'
        ]
      },
      {
        id: 'v1-7-5',
        heading: 'v1.7.5（上游基线）',
        bullets: [
          '新特性：添加 `InfoBar` 桌面通知（[消息条与徽标](#/feedback)），更新工具提示样式（[提示与菜单](#/flyout-menu)）。',
          '修复：菜单工具提示、多媒体播放按钮重复触发及 `HyperlinkButton` 禁用图标颜色。'
        ]
      },
      {
        id: 'v1-7-4',
        heading: 'v1.7.4（上游基线）',
        bullets: [
          '新组件：添加 `SimpleExpandGroupSettingCard`（[设置卡片](#/settings)）。',
          '新特性：支持禁用下拉框选项（[下拉框](#/combos)）；修复导航栏滚动与自动扩展、`FastCalendarPicker` 首日选择问题。'
        ]
      },
      {
        id: 'v1-7-3',
        heading: 'v1.7.3（上游基线）',
        bullets: [
          '修复：表格项工具提示未及时隐藏问题（[列表、树与表格](#/data-views)）。'
        ]
      },
      {
        id: 'v1-7-2',
        heading: 'v1.7.2（上游基线）',
        bullets: [
          '新特性：重绘单选按钮（[复选框与开关](#/selection)）、表格项工具提示（[列表、树与表格](#/data-views)）与输入框 Error 状态（[文本与标签输入](#/text-inputs)）。',
          '修复：`InfoBar` 退出主进程与 macOS 深色对话框聚焦框问题。'
        ]
      },
      {
        id: 'v1-7-1',
        heading: 'v1.7.1（上游基线）',
        bullets: [
          '新特性：头像组件支持显示名称（[标签与图标](#/labels-icons)）。',
          '修复：`FlipView` 圆角裁剪（[标签页与滚动](#/tabs-scroll)）、`Pivot` 布局、列表/表格不可选模式及设置卡样式与高度计算。'
        ]
      },
      {
        id: 'v1-7-0',
        heading: 'v1.7.0（上游基线）',
        bullets: [
          '新组件：添加快速日历选择器 `FastCalendarPicker`（[日期与时间](#/date-time)）与富文本浏览器 `TextBrowser`（[文本与标签输入](#/text-inputs)）。',
          '新特性：系统主题监听器（[主题与配置](#/common-utils)）、下拉框 `activated` 信号（[下拉框](#/combos)）、输入框自定义动作、对话框点击遮罩关闭与表单验证（[弹窗与对话框](#/dialogs)）、`ImageLabel` 任意分辨率及 `Pivot`/`BreadcrumbBar` 项文本设置。'
        ]
      },
      {
        id: 'v1-6-0',
        heading: 'v1.6.0（上游基线）',
        bullets: [
          '新组件：添加分组卡片组件 `GroupHeaderCardWidget`（[卡片与布局](#/cards-layout)）。',
          '新特性：俄语翻译（[主题与配置](#/common-utils)）、滚动区域透明背景、`FlowLayout` 插入、`FlipView` 惰性加载（[标签页与滚动](#/tabs-scroll)）、`FluentWindow` 默认浅色背景及 `FluentIconBase` 亮暗颜色。',
          '修复：滚动事件拦截、`Pivot`/`SegmentedWidget` 位置偏移、`VideoWidget` 停止播放、对话框 `QPainter::begin` 与 `MessageBoxBase` 重复信号。'
        ]
      }
    ]
  },

  {
    id: 'differences',
    title: '差异与覆盖清单',
    category: '快速入门',
    topGroup: 'guide',
    lead: '本页保留 `1.11.3.post1` 历史基线相对上游 `v1.11.3` 的模块统计与文档覆盖分类；当前版本为 `2.0.0`（已完成 112 项 PRO 对标扩展控件与 3 个业务子包专页全量补齐，57 个静态页），各版本变更详情见 [更新说明](#/changelog)。',
    sections: [
      {
        id: 'module-diff',
        heading: '相对上游模块统计',
        table: {
          headers: ['统计项', '数值', '说明'],
          rows: [
            ['上游 `.py` 文件数（`upstream/PySide6` `d6f5a01`）', '103', '含 `__init__.py` 与 `_rc/resource.py`'],
            ['当前分支 `.py` 文件数（`HEAD`）', '189', '删除 0 个上游文件'],
            ['共享 `.py` 模块', '103', '其中 85 个有修改、18 个保持原样'],
            ['新增 `.py` 模块合计', '86', '二开基线 56 + M1–M9 新增 30，完整分布见下表']
          ]
        }
      },
      {
        id: 'added-groups',
        heading: '86 个新增模块精确分布（二开基线 56 + M1–M9 新增 30）',
        table: {
          headers: ['模块路径', '新增文件数', '组成与核心内容'],
          rows: [
            ['`fluentkit/components/widgets/`', '25', '基线 6（`chat`、`command_bar_views`、`label_line_edit`、`menu_bar`、`tool_panel`、`tool_panel_views`）+ M3/M4/M6/M8 新增 19（`number_box`、`unit_spin_box`、`path_picker`、`chat_input`、`data_grid`、`property_grid`、`fluent_form`、`state_view`、`skeleton`、`status_badge`、`status_bar`、`tag`、`command_manager`、`command_palette`、`ai_cards`、`assistant_panel`、`diff_view`、`_m3_utils`、`_m4_utils`）'],
            ['`fluentkit/components/vispy/` + `vispy/drawing/`', '20', '基线 14（`VispyWidget2D/3D`、`DrawingView`、`InteractiveDrawingWidget`）+ M7/M9 新增 6（`scene_assets`、`scene_view`、`layer_panel`、`scene_overlays`、`measure_tool`、`scene_property_panel`）'],
            ['`fluentkit/components/charts/` + `charts/presets/` + `common/chart_resource.py`', '18', '基线 17 + 1：`EChartsWidget`、`EChartsWidgetStrict`、`ChartManager` 与预设库'],
            ['`fluentkit/hybrid/`', '8', '基线 8：`FluentHybridWindow`、`HybridSplashScreen` 与 QML 桥接'],
            ['`fluentkit/components/layout/`', '5', '基线 1（`splitter.py`）+ M5 新增 4（`adaptive_layout`、`fluent_dock_widget`、`list_details_view`、`_m5_utils`）'],
            ['`fluentkit/components/dialog_box/`', '4', '基线 4：`circle_color_picker`、`color_palette`、`color_picker_button`、`screen_color_picker`'],
            ['`fluentkit/components/chat_web/`', '3', '基线 3：`__init__.py`、`chat_bridge`、`streaming_chat_view`'],
            ['`fluentkit/common/design_tokens.py`', '1', 'M2 新增：统一语义色、尺寸、三档密度与减少动效令牌'],
            ['`fluentkit/components/navigation/`', '1', '基线 1：`top_navigation_bar.py`'],
            ['`fluentkit/window/`', '1', '基线 1：`drawer_window.py`']
          ]
        }
      },
      {
        id: 'coverage-policy',
        heading: '控件收录与例外说明',
        table: {
          headers: ['类别', '代表类名 / 符号', '文档处理方式'],
          rows: [
            ['面向用户的可视控件', '按钮全系列、输入、导航、反馈、数据视图、弹窗、设置卡、Vispy、ECharts、Chat、ToolPanel 等', '提供类名直达锚点/别名、对应预览图（同族变体共用已标注组合图）、API 规格与示例'],
            ['公开兼容别名', '`ToggleButton`（`TogglePushButton`）、`CodeBlock`（`CodeBlockWidget`）、`QmlSplashScreen`（`HybridSplashScreen`）', '在对应主控件 `aliases` 中收录，可搜索并直接定位到主控件锚点'],
            ['内部辅助子控件 / 基类', '`BreadcrumbItem`、`PivotItem`、`SegmentedItem`、`TabItem`、`CircleColorItem`、`FluentTitleBarButton`、`FluentLabelBase`、`MaskDialogBase`、`SplitWidgetBase`、`CommandButton`、`MoreToolsButton`、`LineEditButton`、`NavigationWidget`、`NavigationTreeWidgetBase`、`DragOnlySplitterHandle`、`FluentSplitterHandle`、`CollapseButton`、`PickerBase`、`PickerPanel`、`DatePickerBase`', '不单独作为独立页凑数；仅在父组件说明中提及'],
            ['非视觉 / 枚举 / 管理 API', '`qconfig`、`Router`、`Theme`、`FluentTranslator`、`ChartManager`、`WEBENGINE_AVAILABLE`、`VISPY_AVAILABLE`、`DockPosition`、`ChatRole`', '在对应功能页给出签名与完整用法']
          ]
        }
      },
      {
        id: 'roadmap-m1-m9',
        heading: 'M1–M9 路线图里程碑与文档入口',
        paragraphs: [
          '上表 `103 / 86 / 189` 为相对 `upstream/PySide6`（`d6f5a01` / v1.11.3）的完整统计（二开基线 56 + M1–M9 新增 30）。M1–M9 批次主要能力与文档入口如下（完整版本条目见 [更新说明](#/changelog)）：'
        ],
        table: {
          headers: ['里程碑', '主要能力与修复', '文档站入口'],
          rows: [
            ['M1 稳定性', '修复 `SortableTableWidget` 数据丢失/三态排序、`CommandBar` 增删、`Drawer` 缩放与主题、`numpy`/`vispy` 可选懒加载、`ChartManager` 信号泄漏', '查看 [数据](#/liber-data)、[命令](#/liber-command)、[图表](#/liber-charts)'],
            ['M2 设计体系', '统一语义色/尺寸/三档密度/减少动效（`designTokens`），`TopNavigationBar` 轻量模式与键盘焦点', '查看 [导航](#/liber-navigation)'],
            ['M3 通用状态与输入', '`StateView`、`EmptyState`、`Skeleton`、`StatusBadge`、`Tag`、`StatusBar`、`NumberBox`、`UnitSpinBox`、`PathPicker`', '查看 [反馈](#/liber-feedback)、[输入](#/liber-input)'],
            ['M4 数据与表单', '`FluentDataGrid`（含可选行高/交替背景/分隔线配置）、`PropertyGrid`、`FluentForm`', '查看 [数据](#/liber-data)'],
            ['M5 专业布局', '`AdaptiveLayout`、`AdaptiveGridLayout`、`AdaptivePanel`、`ListDetailsView`、`FluentDockWidget`', '查看 [布局](#/liber-layout)'],
            ['M6 命令体系', '`CommandManager`、`CommandPalette`、响应式溢出 `CommandBar`', '查看 [命令](#/liber-command)'],
            ['M7 工程可视化', '`read_asset`、`VispySceneView`、`LayerPanel`、`AxisIndicator`/`ViewCube`/`ScaleBar`、`MeasureTool` 与 GL `depth_mask` 泄漏修复', '查看 [绘图](#/liber-drawing)'],
            ['M8 AI 辅助', '原生流式 `AssistantPanel`、`ChatInput`、`SuggestionCard`、`ToolCallCard`、`DiffView`、`ApprovalCard`、`CitationView`', '查看 [AI](#/liber-ai)'],
            ['M9 统一 Gallery 与文档同源', '建立统一桌面 Gallery（53 个原始演示：17 官方 + 5 增强 + 31 二开）、文件管理组合页、`ScenePropertyPanel` 三维属性联动、`AntDesignIcon`/`DrawIcon` 图标浏览器、`EChartsWidget` 配置挂载修复与文档站同源同步；桌面导航现采用 13 个功能类别与控件级入口并兼容 M14–M16 扩展入口，文档站保留原有 11 个分组、旧路由与截图路径；Windows 演示安装包通过 GitHub Releases 分发', '查看 [数据](#/liber-data)、[绘图](#/liber-drawing)、[图标](#/liber-icons)、[窗口](#/liber-windows)、[源码安装](#/source-install)']
          ]
        }
      },
      {
        id: 'pro-coverage',
        heading: '与原站 PRO 同名/等价控件对照',
        paragraphs: [
          '除全部开源控件外，当前仓库二开版还提供了 10 个与原站 PRO 同名、9 个功能等价或更完整的控件实现（不包含 Drag-and-Drop 上传类组件，`PathPicker` 目前仅支持点击浏览选择路径）：'
        ],
        table: {
          headers: ['状态', '原站 PRO 类名', '当前仓库实现', '文档入口'],
          rows: [
            ['同名已实现', '`CircleColorPicker`', '`CircleColorPicker`', '[扩展颜色选择器](#/color-pickers)'],
            ['同名已实现', '`DropDownColorPalette`', '`DropDownColorPalette` / `ColorPalette`', '[扩展颜色选择器](#/color-pickers)'],
            ['同名已实现', '`ScreenColorPicker`', '`ScreenColorPicker`', '[扩展颜色选择器](#/color-pickers)'],
            ['同名已实现', '`Drawer`', '`Drawer` / `DrawerWindow`', '[抽屉窗口](#/drawer-window)'],
            ['同名已实现', '`LabelLineEdit`', '`LabelLineEdit`', '[文本与标签输入](#/text-inputs)'],
            ['同名已实现', '`MenuBar`', '`MenuBar` / `MenuBarItem`', '[菜单栏](#/menu-bar)'],
            ['同名已实现', '`Skeleton`', '`Skeleton` / `SkeletonShape`（基类与形状，不含预设文章骨架子类）', '[反馈扩展](#/liber-feedback)'],
            ['同名已实现', '`Tag`', '`Tag` / `TagVariant`', '[反馈扩展](#/liber-feedback)'],
            ['同名已实现', '`ToolTipSlider`', '`ToolTipSlider`', '[滑动条与数值](#/sliders)'],
            ['同名已实现', '`TopNavigationBar`', '`TopNavigationBar`（支持完整与轻量模式）', '[顶部导航](#/top-navigation)'],
            ['等价/相近', '`ChartWidget`', '`EChartsWidget` / `EChartsWidgetStrict` + `ChartManager`', '[ECharts 图表](#/echarts)'],
            ['等价/相近', '`ChatTextEdit` / `SimpleChatTextEdit`', '`ChatInput`', '[AI 助手与卡片](#/liber-ai)'],
            ['等价/相近', '`ChatWidget`', '`ChatConversationView` / `StreamingChatView` / `AssistantPanel`', '[原生对话](#/chat-native) / [流式对话](#/chat-streaming)'],
            ['等价/相近', '`DropDownColorPicker`', '`ColorPickerFlyoutView` / `ColorButton` / `ColorDialogButton`', '[扩展颜色选择器](#/color-pickers)'],
            ['等价/相近', '`EmptyStatusWidget`', '`EmptyState` / `StateView`', '[反馈扩展](#/liber-feedback)'],
            ['等价/相近', '`SlideAniStackedWidget`', '`TransitionStackedWidget` / `EntranceTransitionStackedWidget` / `DrillInTransitionStackedWidget`', '[标签页与滚动](#/tabs-scroll)'],
            ['等价/相近', '`Splitter`', '`FluentSplitter` / `DragOnlySplitter`', '[分割器](#/splitter)'],
            ['等价/相近', '`TopFluentWindow`', '`TopNavigationFluentWindow`', '[顶部导航](#/top-navigation)']
          ]
        }
      },
      {
        id: 'runtime-boundaries',
        aliases: ['preview-coverage'],
        heading: '当前验证边界',
        bullets: [
          '所有静态预览图均为当前源码真实渲染截图；按钮主要变体、顶部导航、抽屉窗口、原生与 WebEngine 流式对话、命令栏/工具面板 View 封装均已配对应预览图。',
          '部分运行在可选依赖上的示例受环境边界限制：`VispyWidget2D/3D` 与 `InteractiveDrawingWidget` 的真实 OpenGL 渲染需用户安装 `[full]` 后在支持 GPU/OpenGL 的桌面环境验证。',
          '`EChartsWidget` 需要 `QtWebEngine`，实例化时必须传入有效的 `QWidget` 父对象；Windows 桌面与离屏最终图表交互绘制建议结合 `tests/echarts_test.py` 验证。',
          '`ScreenColorPicker` 预览展示触发控件外观，点击后进入全屏放大镜吸色叠层（支持滚轮缩放与 `Esc` 取消），需在真实桌面环境体验。'
        ]
      },
      {
        id: 'ext-pro-parity-112',
        heading: '扩展控件全量补齐（112 项 PRO 对标控件）',
        paragraphs: [
          '全部 112 项原站 PRO 对标控件均已在 `fluentkit` 中完成实现、单元测试与 Liber Gallery 交互预览，并按分类同步至对应文档页与真实 Qt 渲染总览图。连同既有 10 项同名实现与 9 项等价/相近实现，已完整覆盖原站 131 项 PRO 控件清单。'
        ],
        table: {
          headers: ['文档页面', '新增控件数', '主要控件'],
          rows: [
            ['[按钮](#/buttons)', '13', '`FilledPushButton`、`OutlinedPushButton`、`TextPushButton`、`RoundPushButton`、`GlassPushButton`、`LuminaPushButton`、`HyperlinkToolButton`、`TransparentCircleToolButton`、`Chip` 等'],
            ['[复选框与开关](#/selection)', '2', '`SubtitleCheckBox`、`SubtitleRadioButton`'],
            ['[下拉框](#/combos)', '5', '`FontComboBox`、`MultiSelectionComboBox`、`TransparentComboBox`、`TreeComboBox`、`MultiSelectionTreeComboBox`'],
            ['[滑动条与数值输入](#/sliders)', '1', '`RangeSlider`'],
            ['[文本与标签输入](#/text-inputs)', '6', '`CodeEdit`、`PinBox`、`TokenLineEdit`、`OutlinedTextEdit`、`OutlinedPlainTextEdit`、`OutlinedTextBrowser`'],
            ['[卡片与布局](#/cards-layout)', '4', '`WaterfallLayout`、`AccentCardWidget`、`DashboardCardWidget`、`ContentDashboardCardWidget`'],
            ['[Fluent 窗口](#/windows)', '5', '`FilledFluentWindow`、`FilledMSFluentWindow`、`FilledSplitFluentWindow`、`FluentMainWindow`、`GuideWindow`'],
            ['[导航组件](#/navigation-widgets)', '6', '`FilledNavigationBar`、`FilledMSNavigationBar`、4 种 `LiteFilter` 变体'],
            ['[消息条与徽标](#/feedback)', '13', '`Toast`、`ProgressToast`、`IndeterminateProgressToast`、`SimpleToastView`、`ProgressInfoBar`、`RoundProgressInfoBar`、`NoInternetStatusWidget`、3 种骨架与 3 种评分组件'],
            ['[进度指示](#/progress)', '6', '`FilledProgressBar`、`ProgressPushButton`、`IndeterminateProgressPushButton`、`StepProgressBar`、`MultiSegmentProgressRing`、`RadialGauge`'],
            ['[列表、树与表格](#/data-views)', '12', '`RoundList*`、`TransparentRoundList*`、`CategoryCardList*`、`RoundTable*`、`LineTable*`、`GridTable*`'],
            ['[标签页、翻页与滚动](#/tabs-scroll)', '9', '`RoundTabBar`、`RoundTabWidget`、`Pager`、3 种 `Carousel`、`TimeLineWidget`、`TimeLineCard`、`ToolBox`'],
            ['[日期与时间](#/date-time)', '3', '`ProCalendarPicker`、`RangeCalendarPicker`、`CalendarTimePicker`'],
            ['[弹窗与对话框](#/dialogs)', '5', '`FlyoutDialog`、`TopNavigationDialog`、`IndeterminateProgressRingDialog`、`ShortcutPicker`、`ShortcutDialog`'],
            ['[设置卡片](#/settings)', '6', '`MultiSelectionComboBoxSettingCard`、`ShortcutSettingCard`、4 种颜色设置卡'],
            ['[扩展颜色选择器](#/color-pickers)', '5', '`CustomDropDownColorPalette`、`CustomDropDownColorPicker`、3 种 `CircleColorPicker`'],
            ['[亚克力与多媒体](#/material-media)', '11', '`AvatarPicker`、`ImageCropper`、`ImageComparisonSlider`、`ImageMagnifierWidget`、`TextWatermarkWidget`、`ImageWatermarkWidget`、`AudiowaveformWidget`、4 种拖放选择器']
          ]
        }
      },
      {
        id: 'm18-m29-and-subpackages',
        heading: 'M18–M29 演进与业务子包覆盖矩阵（1.11.3.post6）',
        paragraphs: [
          '除顶层 `fluentkit.__all__` 731 项导出外，`1.11.3.post6` 文档站已完成以下独立业务子包、工作流示例与内部/兼容符号的逐项核对与补齐：'
        ],
        table: {
          headers: ['模块 / 子包', '导出数', '文档入口', '说明'],
          rows: [
            ['`fluentkit.components.data_workspace`', '54', '[数据工作区与业务组合](#/data-workspace)', 'M14 树形/冻结列/筛选/属性检查器、M22 守卫与缓存、M28 `RemoteSearchSelector` & `AsyncFormWizard`'],
            ['`fluentkit.components.workspace`', '38', '[工作区与停靠外壳](#/workspace-tools)', 'M14 多文档标签、快照预设、响应式工作区、自动隐藏停靠、撤销重做、任务/日志/通知中心'],
            ['`fluentkit.components.conversations`', '60', '[多会话 AI 工作台](#/ai-conversations)', 'M16 虚拟消息列表、可编辑审批、附件、三维场景引用、事件协调器与回放器'],
            ['`fluentkit.components.theme_designer`', '3', '[主题与样式](#/theme)', 'M13 双区主题设计器与状态标本面板'],
            ['`examples.app_workflows`', '10', '[M22/M28 示例](#/data-workspace/AppWorkflows)', '10 万行批量编辑、拖拽导入流水线、远程搜索选择器与异步表单步骤向导'],
            ['`fluentkit.common.material_*` / `window.material_controller`', '40+', '[通用与主题](#/common-utils/WindowMaterialAPIs)', '统一窗口材质模式、策略探测、表面角色/状态解析与原生 DWM 控制器'],
            ['`fluentkit.components.vispy.drawing` / `workbench`', '76 / 40', '[Vispy 绘图](#/vispy/DrawingWorkbenchAPI)', '功能区域 `Z`、空白画布、路径方向/自动建站、底图配准、`ColorPopover` 与扩展协议'],
            ['`fluentkit.components.vispy.{streaming,surface_picker,scene_project,io_ext}`', '80+', '[M15 工程三维进阶](#/vispy/VispyM15Extensions)', '分块点云流式与预算、表面拾取/裁剪面、场景工程保存重链接与 OBJ/XYZ/LAS 扩展读取']
          ]
        },
        bullets: [
          '明确排除项说明（不建独立控件页）：① 顶层模块重导出（`color_dialog`、`flow_layout`、`router`、`animation`、`image_utils` 等，属于包内子模块引用而非控件类）；② Python 标准库/Qt 重导出（`List`、`Path`、`Signal`、`deepcopy`、`qVersion`、`QT_VERSION`、`ALERT`）；③ 内部子控件/手柄/基类（`CircleColorItem`、`FluentSplitterHandle`、`DragOnlySplitterHandle`、`MoreToolsButton`、`LineEditButton`、`TabItem`、`PickerPanel`、`SplitWidgetBase`），仅在父控件页或本页说明；④ 公开兼容别名 `ToggleButton`（即 `TogglePushButton`）、`CodeBlock`（即 `CodeBlockWidget`）、`QmlSplashScreen`（即 `HybridSplashScreen`）已在对应主控件锚点 `aliases` 中收录，可搜索直达。'
        ]
      }
    ]
  },

  {
    id: 'icon',
    title: '图标指南',
    category: '通用与扩展图标',
    topGroup: 'official',
    module: 'fluentkit.common.icon',
    importHint: 'from fluentkit import FluentIcon, FluentIconBase, ColoredFluentIcon, IconWidget',
    origin: 'official',
    lead: '全面介绍内置 `FluentIcon`（174 个）、适配原生 Qt 控件、图标改色与 `ColoredFluentIcon`、自定义 SVG 枚举与图标字体以及 SVG 位图缓存。扩展图标库见 [AntDesignIcon 与 DrawIcon](#/extra-icons)，控件展示组件 `IconWidget` 见 [标签与图标](#/labels-icons)。',
    sections: [
      {
        id: 'builtin-icons',
        heading: '内置 FluentIcon 与扩展图标库',
        paragraphs: [
          '`FluentIcon` 内置 174 个随亮/暗主题自动切换配色的矢量 SVG 图标，可直接传入 `PushButton`、`ToolButton`、`Action`、`NavigationInterface`、`IconWidget` 等所有 Fluent 组件。官方 Gallery 聚合演示入口 `official-icons` 对应 `examples.gallery.app.view.icon_interface.IconInterface`。',
          '此外，二开版在 `fluentkit.common.icon` 中新增了两套继承自 `FluentIconBase` 的扩展图标枚举：`AntDesignIcon`（600 个）与 `DrawIcon`（9 个绘图工具专用图标），详见 [AntDesignIcon 与 DrawIcon](#/extra-icons) 与 [图标库浏览器](#/liber-icons)。'
        ],
        table: {
          headers: ['图标类 / 工具', '数量 / 作用', '导入路径'],
          rows: [
            ['`FluentIcon`', '174 个官方 Fluent SVG 图标', '`from fluentkit import FluentIcon`'],
            ['`AntDesignIcon`', '600 个 Ant Design SVG 图标（如 `ZOOMIN`、`API`）', '`from fluentkit import AntDesignIcon`'],
            ['`DrawIcon`', '9 个二维绘图图标（`LINE`、`RECTANGLE` 等）', '`from fluentkit import DrawIcon`'],
            ['`Icon` / `toQIcon`', '将任意 `FluentIconBase` 或路径转为 `QIcon`', '`from fluentkit import Icon` / `from fluentkit.common.icon import toQIcon`']
          ]
        },
        codeBlocks: [
          {
            title: '在 Fluent 组件中使用内置图标',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import PushButton, ToolButton, Action, FluentIcon, Theme

btn = PushButton(FluentIcon.FOLDER, "打开目录")
tool = ToolButton(FluentIcon.SETTING)
action = Action(FluentIcon.SAVE, "保存")

# 显式导出指定主题下的 QIcon
light_qicon = FluentIcon.GITHUB.icon(Theme.LIGHT)
dark_qicon = FluentIcon.GITHUB.icon(Theme.DARK)`
          }
        ]
      },
      {
        id: 'native-qt',
        heading: '适配 Qt 原生组件',
        paragraphs: [
          '原生 `QPushButton`、`QToolButton`、`QAction` 接收的是 `QIcon` 而非枚举对象。调用 `icon.icon()` 或 `icon.qicon()` 即可生成随主题自动重绘的 `QIcon`（内部通过 `FluentIconEngine` 实现）。若按钮位于反转背景上（例如强调色底面），可调用 `qicon(reverse=True)` 自动反色。'
        ],
        codeBlocks: [
          {
            title: '传入原生 QPushButton / QAction',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton
from fluentkit import FluentIcon

native_btn = QPushButton(FluentIcon.SEARCH.icon(), "原生按钮")
# 传入 reverse=True 让图标在深浅主题下取反色
act = QAction(FluentIcon.ADD.qicon(reverse=True), "新建")`
          }
        ]
      },
      {
        id: 'custom-svg-color',
        heading: '自定义图标、改色与图标字体',
        bullets: [
          '单次改色：使用 `FluentIcon.HEART.colored(lightColor, darkColor)` 返回 `ColoredFluentIcon`，自动按亮/暗主题渲染对应颜色。',
          '自定义 SVG 图标集：继承 `FluentIconBase` 并重写 `path(self, theme=Theme.AUTO) -> str`，返回本地或 Qt 资源路径（如 `:/icons/...`）。',
          '自定义图标字体：继承 `FluentFontIconBase`，实现 `path()` 与 `iconNameMapPath()`，通过 `fromName()` 与 `bold()` 创建矢量字形图标。',
          'SVG 渲染缓存：`fluentkit.common.icon` 提供 `isSvgCacheEnabled()`、`setSvgCacheEnabled()`、`configureSvgCache()`、`clearSvgCache()`、`svgCacheStats()` 用于控制与监控 SVG 位图缓存（默认上限 8 MB）。'
        ],
        codeBlocks: [
          {
            title: '改色图标与自定义 FluentIconBase 枚举',
            lang: 'python',
            kind: 'snippet',
            code: `from enum import Enum
from PySide6.QtGui import QColor
from fluentkit import FluentIcon, FluentIconBase, Theme, ToolButton

# 1. 为内置图标指定亮/暗主题颜色
fav_icon = FluentIcon.HEART.colored(QColor("#e81123"), QColor("#ff5b6e"))
fav_btn = ToolButton(fav_icon)

# 2. 自定义 SVG 图标枚举
class AppIcon(FluentIconBase, Enum):
    LOGO = "logo"

    def path(self, theme=Theme.AUTO):
        suffix = "dark" if theme == Theme.DARK else "light"
        return f":/app/icons/{self.value}_{suffix}.svg"`
          }
        ]
      }
    ]
  },

  {
    id: 'theme',
    title: '主题与样式',
    category: '通用与扩展图标',
    topGroup: 'official',
    module: 'fluentkit.common.{style_sheet, theme_listener, font, design_tokens}',
    importHint: 'from fluentkit import setTheme, setThemeColor, Theme, SystemThemeListener, setCustomStyleSheet',
    origin: 'official',
    lead: '系统说明亮/暗/跟随系统三种主题模式、主题强调色、Windows 原生标题栏暗色同步、自定义 QSS 样式表、全局字体与 M13 主题设计器。基础 API 速览见 [主题、配置与路由](#/common-utils)。',
    sections: [
      {
        id: 'switch-theme',
        heading: '切换主题与主题色',
        paragraphs: [
          '通过 `setTheme(Theme.LIGHT | Theme.DARK | Theme.AUTO, save=False, lazy=False)` 与 `toggleTheme()` 切换全局明暗模式；通过 `setThemeColor(color, save=False, lazy=False)` 更改强调色，控件会自动重绘并刷新 QSS。',
          '当主题切换时，仓库内置的 `qconfig.themeChanged` 钩子会自动通过 `applyNativeWindowFrameTheme` 同步 Windows 原生标题栏暗色外观。'
        ],
        codeBlocks: [
          {
            title: '主题与强调色切换示例',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtGui import QColor
from fluentkit import (
    Theme, setTheme, toggleTheme, setThemeColor,
    isDarkTheme, isDarkThemeMode, themeColor,
)

setTheme(Theme.DARK)            # 立即切换至暗色主题
setThemeColor(QColor("#009faa"))  # 也可以传 "#009faa"
toggleTheme()                   # 在亮/暗之间切换
print("dark?", isDarkTheme(), "mode dark?", isDarkThemeMode(), "accent:", themeColor().name())`
          }
        ]
      },
      {
        id: 'follow-system',
        heading: '跟随系统主题（SystemThemeListener）',
        paragraphs: [
          '使用 `setTheme(Theme.AUTO)` 可在启动时匹配操作系统明暗偏好；若需要在应用运行期间实时响应系统主题切换，请启动 `SystemThemeListener` 后台监听线程，并在窗口关闭时调用 `terminate()`。'
        ],
        codeBlocks: [
          {
            title: '监听系统深浅色变化',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import FluentWindow, SystemThemeListener, Theme, setTheme

class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        setTheme(Theme.AUTO)
        self.themeListener = SystemThemeListener(self)
        self.themeListener.start()

    def closeEvent(self, e):
        self.themeListener.terminate()
        self.themeListener.deleteLater()
        super().closeEvent(e)`
          }
        ]
      },
      {
        id: 'custom-qss',
        heading: '自定义样式表与动态刷新',
        paragraphs: [
          '直接调用 `widget.setStyleSheet(...)` 会覆盖控件内置的 Fluent QSS。推荐使用 `setCustomStyleSheet(widget, lightQss, darkQss)`、`CustomStyleSheet(widget)` 或 `StyleSheetFile(path)` / `FluentStyleSheet`，让自定义样式与主题切换自动叠加。',
          '性能与调试接口：`fluentkit.common.style_sheet` 提供 `batchStyleSheetUpdates()` 批量合并刷新，以及 `setStyleSheetDevMode(True)` 方便开发期直接读取包内 `_rc/qss/` 源文件。'
        ],
        codeBlocks: [
          {
            title: '为控件叠加亮/暗自定义 QSS',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import PushButton, setCustomStyleSheet, StyleSheetFile
from fluentkit.common.style_sheet import addStyleSheet

btn = PushButton("自定义圆角")
setCustomStyleSheet(
    btn,
    "PushButton { border-radius: 10px; background: #e6f7f8; }",
    "PushButton { border-radius: 10px; background: #163338; }",
)

# 也可追加自定义 .qss 文件（随主题切换保留）
# addStyleSheet(btn, StyleSheetFile("styles/custom.qss"))`
          }
        ]
      },
      {
        id: 'font-and-designer',
        heading: '全局字体、设计令牌与主题设计器',
        bullets: [
          '字体辅助函数（`fluentkit.common.font`）：`getFont(fontSize=14, weight=QFont.Normal)`、`setFont(widget, fontSize=14, weight=QFont.Normal)`、`setFontFamilies(families)`、`fontFamilies()`、`fontPixelSize(font)`。',
          '设计令牌（M2/M13）：支持 `setDensity(DensityMode.COMPACT | STANDARD | COMFORTABLE)`、`setReducedMotion(bool)`、`resetDesignTokens()`。',
          '主题设计器子包（非顶层导出）：可通过 `from fluentkit.components.theme_designer import ThemeDesignerWidget, ThemeDesignerDialog, StateSpecimenPanel` 嵌入应用或以弹窗形式可视化调试语义色、密度、动效与材质预览。'
        ],
        codeBlocks: [
          {
            title: '配置字体与打开主题设计器',
            lang: 'python',
            kind: 'snippet',
            code: `from fluentkit import DensityMode, setDensity, setFontFamilies
from fluentkit.components.theme_designer import ThemeDesignerDialog

setFontFamilies(["Segoe UI", "Microsoft YaHei", "PingFang SC"])
setDensity(DensityMode.STANDARD)

# parent 为有效主窗口
# dlg = ThemeDesignerDialog(parent=window)
# dlg.exec()`
          }
        ]
      }
    ]
  },

  {
    id: 'config',
    title: 'QConfig 配置',
    category: '通用与扩展图标',
    topGroup: 'official',
    module: 'fluentkit.common.config',
    importHint: 'from fluentkit import QConfig, ConfigItem, OptionsConfigItem, RangeConfigItem, ColorConfigItem, qconfig',
    origin: 'official',
    lead: '基于 `QConfig`、`ConfigItem`、校验器（Validator）与序列化器（Serializer）构建类型安全的应用配置模型，并直接绑定设置卡片自动持久化为 JSON。相关设置卡片见 [设置卡片](#/settings)。',
    sections: [
      {
        id: 'config-design',
        heading: '核心概念与类型',
        paragraphs: [
          '一个配置项由 `group`（分组）、`name`（键名）、`default`（默认值）、`validator`（合法性校验与自动修正）和 `serializer`（JSON 序列化/反序列化）组成。全局单例 `qconfig` 已内置 `themeMode`、`themeColor`、`fontFamilies`、`windowEffect`、`windowMaterial` 五个框架配置项。'
        ],
        table: {
          headers: ['类型', '用途', '配套校验器 / 序列化器'],
          rows: [
            ['`ConfigItem`', '通用字符串、布尔、路径或列表配置项', '`BoolValidator`、`FolderValidator`、`FolderListValidator`'],
            ['`OptionsConfigItem`', '枚举或固定候选项配置项', '`OptionsValidator`、`EnumSerializer`'],
            ['`RangeConfigItem`', '带上下界的数值配置项', '`RangeValidator(min, max)`'],
            ['`ColorConfigItem`', '`QColor` 十六进制颜色配置项', '内置 `ColorValidator` 与 `ColorSerializer`']
          ]
        }
      },
      {
        id: 'config-usage',
        heading: '建模、加载与绑定设置卡片',
        paragraphs: [
          '继承 `QConfig` 声明类属性即可定义应用配置。应用启动时调用 `qconfig.load(path, cfg)` 加载 JSON（不存在或字段缺失时自动回退默认值）；通过 `qconfig.get(item)` / `qconfig.set(item, value, save=True)` 读写，并监听 `item.valueChanged`、`qconfig.themeChanged` 或 `qconfig.appRestartSig`。'
        ],
        codeBlocks: [
          {
            title: '完整 QConfig 建模与持久化示例',
            lang: 'python',
            kind: 'snippet',
            code: `from enum import Enum
from fluentkit import (
    QConfig, ConfigItem, OptionsConfigItem, RangeConfigItem, ColorConfigItem,
    BoolValidator, OptionsValidator, RangeValidator, EnumSerializer,
    qconfig, SwitchSettingCard, FluentIcon,
)

class ExportFormat(Enum):
    PNG = "png"
    SVG = "svg"

class AppConfig(QConfig):
    autoSave = ConfigItem("General", "AutoSave", True, BoolValidator())
    dpiScale = RangeConfigItem("Display", "DpiScale", 100, RangeValidator(75, 200))
    exportFormat = OptionsConfigItem(
        "Export", "Format", ExportFormat.PNG,
        OptionsValidator(ExportFormat), EnumSerializer(ExportFormat),
        restart=False,
    )
    accentColor = ColorConfigItem("Theme", "Accent", "#009faa")

cfg = AppConfig()
qconfig.load("config/app_config.json", cfg)

# 读取与修改（自动校验并写入 JSON）
print("autoSave:", qconfig.get(cfg.autoSave))
qconfig.set(cfg.dpiScale, 125)

# 直接绑定到设置卡片
auto_save_card = SwitchSettingCard(
    icon=FluentIcon.SAVE,
    title="自动保存",
    content="编辑后自动写入本地配置",
    configItem=cfg.autoSave,
)`
          }
        ]
      }
    ]
  },

  {
    id: 'designer',
    title: 'Qt Designer 提升控件',
    category: '快速入门',
    topGroup: 'guide',
    origin: 'official',
    lead: '面向使用 Qt Designer（`.ui` 文件）可视化排版的开发者，介绍如何将原生 Qt 控件提升（Promote）为 `fluentkit` 控件并配合 `pyside6-uic` 编译使用。',
    sections: [
      {
        id: 'designer-promote',
        heading: '控件提升基本步骤',
        bullets: [
          '1. 在 Qt Designer 中拖入语义对应的原生基类控件（见下表）。',
          '2. 右键控件 → 选择「提升为…」（Promote to…）。',
          '3. 「提升的类名称」填写目标 Fluent 类名（如 `PushButton`、`LineEdit`、`CardWidget`）；「头文件」统一填写 `fluentkit`（子包控件填写实际子模块路径，如 `fluentkit.components.material`）。',
          '4. 勾选「全局包含」（Global include），点击「添加」→「提升」。',
          '5. 使用 `pyside6-uic main_window.ui -o ui_main_window.py` 生成 Python 代码后，直接导入使用。'
        ],
        table: {
          headers: ['Qt Designer 基类', '可提升为的 Fluent 控件', '头文件（Header）'],
          rows: [
            ['`QPushButton`', '`PushButton`、`PrimaryPushButton`、`TransparentPushButton`、`HyperlinkButton`、`ToggleButton`', '`fluentkit`'],
            ['`QToolButton`', '`ToolButton`、`PrimaryToolButton`、`TransparentToolButton`', '`fluentkit`'],
            ['`QLineEdit`', '`LineEdit`、`SearchLineEdit`、`PasswordLineEdit`、`LabelLineEdit`', '`fluentkit`'],
            ['`QComboBox`', '`ComboBox`、`EditableComboBox`、`ModelComboBox`', '`fluentkit`'],
            ['`QCheckBox` / `QRadioButton`', '`CheckBox` / `RadioButton`', '`fluentkit`'],
            ['`QSlider` / `QSpinBox`', '`Slider`、`ToolTipSlider` / `SpinBox`、`CompactSpinBox`', '`fluentkit`'],
            ['`QLabel`', '`BodyLabel`、`TitleLabel`、`SubtitleLabel`、`CaptionLabel`、`StrongBodyLabel`', '`fluentkit`'],
            ['`QFrame` / `QWidget`', '`CardWidget`、`ElevatedCardWidget`、`SimpleCardWidget`、`HeaderCardWidget`', '`fluentkit`'],
            ['`QScrollArea`', '`ScrollArea`、`SmoothScrollArea`、`SingleDirectionScrollArea`', '`fluentkit`'],
            ['`QListWidget` / `QTableWidget` / `QTreeWidget`', '`ListWidget` / `TableWidget`、`SortableTableWidget` / `TreeWidget`', '`fluentkit`']
          ]
        }
      },
      {
        id: 'designer-example',
        heading: '加载编译后的界面',
        paragraphs: [
          '当 `.ui` 文件中包含了 Fluent 控件提升记录时，生成的 `Ui_*.py` 会在底部自动生成 `from fluentkit import ...`。若在 `FluentWindow` 子页面中使用 `.ui`，建议将子页面根控件设为普通 `QWidget` 并设置唯一的 `objectName`。'
        ],
        codeBlocks: [
          {
            title: '编译并挂载 UI 文件示例',
            lang: 'shell',
            code: `pyside6-uic pages/home.ui -o pages/ui_home.py`
          },
          {
            title: '在 FluentWindow 中挂载子页面',
            lang: 'python',
            kind: 'snippet',
            code: `from PySide6.QtWidgets import QWidget
from fluentkit import FluentWindow, FluentIcon
# from pages.ui_home import Ui_HomePage

class HomePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("homePage")
        # self.ui = Ui_HomePage()
        # self.ui.setupUi(self)

class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.addSubInterface(HomePage(self), FluentIcon.HOME, "首页")`
          }
        ]
      }
    ]
  },

  {
    id: 'i18n',
    title: '国际化与翻译',
    category: '快速入门',
    topGroup: 'guide',
    module: 'fluentkit.common.translator',
    importHint: 'from fluentkit import FluentTranslator',
    origin: 'official',
    lead: '介绍如何使用 `FluentTranslator` 加载组件库内置多语言翻译，以及如何与业务自身的 `.qm` 文件配合实现完整国际化。',
    sections: [
      {
        id: 'i18n-builtin',
        heading: '内置语言包与 FluentTranslator',
        paragraphs: [
          '`FluentTranslator` 继承自 `QTranslator`，构造时自动加载 `:/qm/i18n/fluentkit.<locale>.qm`。未传入 `locale` 时默认使用系统 `QLocale()`。当前仓库内置以下 8 种语言资源（位于 `fluentkit/_rc/i18n/`）：'
        ],
        bullets: [
          '中文：`zh_CN`、`zh_TW`、`zh_HK`',
          '英文 / 欧洲语言：`en_US`、`es_ES`、`pl_PL`、`ru_RU`',
          '阿拉伯语：`ar_AR`（`FluentTranslator` 支持语言级回退，`ar_EG`、`ar_SA` 等阿拉伯语地区 `QLocale` 会自动回退加载 `fluentkit.ar_AR.qm`）'
        ]
      },
      {
        id: 'i18n-usage',
        heading: '同时加载组件库与应用翻译',
        paragraphs: [
          '务必在创建任何窗口或控件**之前**将 `FluentTranslator` 与业务 `QTranslator` 安装到 `QApplication` 实例上。若需配合 `QConfig` 让用户切换语言，可记录语言代码并在重启后按该 `QLocale` 安装翻译器。'
        ],
        codeBlocks: [
          {
            title: '加载内置 FluentTranslator 与自定义 .qm',
            lang: 'python',
            kind: 'snippet',
            code: `import sys
from PySide6.QtCore import QLocale, QTranslator
from PySide6.QtWidgets import QApplication
from fluentkit import FluentTranslator

app = QApplication(sys.argv)

# 1. 安装 fluentkit 内置翻译（如强制简体中文，或省略参数跟随系统）
locale = QLocale(QLocale.Chinese, QLocale.China)
fluent_translator = FluentTranslator(locale)
app.installTranslator(fluent_translator)

# 2. 安装业务应用自己的翻译文件
app_translator = QTranslator()
if app_translator.load(f":/app/i18n/myapp.{locale.name()}.qm"):
    app.installTranslator(app_translator)`
          }
        ]
      },
      {
        id: 'i18n-extract',
        heading: '提取与编译业务翻译',
        codeBlocks: [
          {
            title: 'PySide6 翻译文件生成命令',
            lang: 'shell',
            code: `# 从源码提取待翻译字符串到 .ts
pyside6-lupdate main.py -ts i18n/myapp.zh_CN.ts
# 编译 .ts 为运行时加载的 .qm
pyside6-lrelease i18n/myapp.zh_CN.ts -qm i18n/myapp.zh_CN.qm`
          }
        ]
      }
    ]
  },

  {
    id: 'faq',
    title: '常见问题 FAQ',
    category: '快速入门',
    topGroup: 'guide',
    origin: 'official',
    lead: '汇总与 PySide6-Fluent-Widgets / qfluentwidgets 的关系与替代选择、安装冲突、无边框/材质背景、高分屏缩放、可选依赖缺失、PyInstaller/打包与控件构造注意事项等高频问题。',
    sections: [
      {
        id: 'faq-install',
        heading: '1. 误装首版 2.0.0 / 1.0.0 或与上游包共存异常',
        paragraphs: [
          '自干净修订版 `PySide6-Fluent-Kit==2.0.1` 与 `PySide6-Frameless-Kit==1.0.1` 起，导入名分别为 `fluentkit` 与 `framelesskit`，无旧包名兼容垫片，可与上游 `PySide6-Fluent-Widgets`（导入名 `qfluentwidgets`）安全共存。若此前误装了首版 `2.0.0` / `1.0.0`，请执行 `pip uninstall -y PySide6-Fluent-Kit PySide6-Frameless-Kit` 后重装 `2.1.2` + `1.0.2`；若同环境安装了上游 `PySide6-Fluent-Widgets`，请再执行 `pip install --force-reinstall PySide6-Fluent-Widgets` 核对恢复上游文件。'
        ]
      },
      {
        id: 'faq-numpy',
        heading: '2. 导入基础控件需要 numpy / vispy 吗？',
        paragraphs: [
          '不需要。基础控件与 `fluentkit` 顶层导入已实现懒加载隔离，精简安装即可直接运行。仅在需要三维场景（`VispyWidget2D/3D`、`VispySceneView`）、`AcrylicLabel` 高斯模糊或 `EChartsWidget`（需 `PySide6-Addons` / `QtWebEngine`）时按需安装 `[full]` 或对应依赖。'
        ]
      },
      {
        id: 'faq-mica-acrylic',
        heading: '3. Windows 上 Mica / Acrylic 背景未生效或变纯色',
        bullets: [
          'Mica 主要在 Windows 11 上受系统桌面合成器支持；Windows 10、远程桌面或开启系统「高对比度/节能」时会按材质策略自动回退为纯色背景。',
          '若应用为 `FluentWidget` / `FluentWindow`，可通过 `win.setMaterialMode("mica")` / `"acrylic"` / `"solid"` 显式测试，并检查系统个性化设置中是否开启「透明效果」。',
          '`AcrylicLabel` 依赖 `scipy`、`pillow`、`colorthief`；缺失依赖时 `AcrylicBrush.isAvailable()` 返回 `False` 并降级绘制。'
        ]
      },
      {
        id: 'faq-hidpi',
        heading: '4. 高分屏缩放异常或图标发虚',
        paragraphs: [
          'PySide6（Qt 6）默认已开启高 DPI 缩放。请在创建 `QApplication` 之前设置 `QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)` 以减少 125% / 150% 缩放下的取整抖动；图标优先使用矢量 `FluentIcon` / `AntDesignIcon` / `DrawIcon`，避免低分辨率 PNG 放大。'
        ]
      },
      {
        id: 'faq-parent',
        heading: '5. MessageBoxBase / ColorDialog / EChartsWidget 构造报错',
        bullets: [
          '`MessageBoxBase`、`ColorDialog` 与 `FolderListDialog` 构造时依赖父窗口尺寸与遮罩挂载，请务必传入有效的顶层 `QWidget` 作为 `parent`。',
          'Windows 下 `EChartsWidget(parent)` 必须传入已绑定窗口的有效 `QWidget` 父对象（底层无边框 WebEngine 桥接会访问 `parent.window()`）。'
        ]
      },
      {
        id: 'faq-stylesheet',
        heading: '6. 自定义 setStyleSheet 后亮/暗主题切换失效',
        paragraphs: [
          '直接调用原生 `widget.setStyleSheet(...)` 会覆盖 Fluent 内置样式且无法感知主题变化。请改用 `setCustomStyleSheet(widget, lightQss, darkQss)` 或 `addStyleSheet(widget, ...)`（详见 [主题与样式](#/theme)）。'
        ]
      },
      {
        id: 'faq-subpackage',
        heading: '7. 为什么某些亚克力、多媒体或扩展类无法从顶层导入？',
        paragraphs: [
          '`fluentkit.components.material`（如 `AcrylicMenu`、`AcrylicBrush`、`AcrylicWidget`、`AcrylicComboBoxSettingCard`）、`fluentkit.multimedia`（如 `MediaPlayer`、`VideoWidget`）、`fluentkit.components.theme_designer`、`fluentkit.components.charts`、`fluentkit.components.chat_web` 等均按需从各自子包导入，以控制启动耗时与可选依赖边界。'
        ]
      },
      {
        id: 'faq-packaging',
        heading: '8. 打包 exe（PyInstaller / Nuitka）缺少资源或 QSS',
        bullets: [
          '确保完整收集 `fluentkit/_rc/`（含 QSS、i18n `.qm`、图标与资源）以及若使用 `StreamingChatView` 需包含 `fluentkit/components/chat_web/web/` 静态资源。',
          '若从源码构建 wheel，建议使用 `python -m build --sdist --wheel`；遇到 Windows 长路径报错时请在仓库短路径或开启系统 LongPathsEnabled 后构建。'
        ]
      },
      {
        id: 'faq-chat-theme',
        heading: '9. StreamingChatView.setTheme 传字符串不生效',
        paragraphs: [
          '`StreamingChatView.setTheme(dark: bool, accent: str = None)` 的第一个参数是布尔值（`True` 为暗色，`False` 为亮色），不是 `"dark"` / `"light"` 字符串。详见 [流式对话 (WebEngine)](#/chat-streaming)。'
        ]
      },
      {
        id: 'faq-alternative',
        heading: '10. PySide6-Fluent-Kit 与 PySide6-Fluent-Widgets 是什么关系？可以作为 PySide6 Fluent UI 替代吗？',
        paragraphs: [
          '`PySide6-Fluent-Kit`（`fluentkit`）是面向 PySide6 / Qt 6 的现代 Fluent Widgets / Fluent UI 控件库，源自 zhiyiYo/PyQt-Fluent-Widgets（GPLv3）并经过独立重构与扩展，提供 131+ 控件、Windows 11 Mica / Acrylic 窗口材质、主题设计器、数据工作区、Vispy 2D/3D、ECharts、AI 对话与 Liber Gallery 桌面演示。',
          '它使用独立分发包名 `PySide6-Fluent-Kit` 与导入命名空间 `fluentkit` / `framelesskit`，没有旧包名兼容垫片，可与上游 `PySide6-Fluent-Widgets`（`qfluentwidgets`）在同一环境安全共存；需要从上游迁移或寻找 PySide6 Fluent Widgets / Fluent UI 现代替代方案时，可参考 [快速使用](#/quick-start) 与 [项目简介](#/about)。'
        ]
      }
    ]
  }
];
