window.DOCS_GUIDES = [
  {
    id: 'about',
    title: '项目简介',
    category: '快速入门',
    topGroup: 'guide',
    isHome: true,
    lead: '`PySide6-Fluent-Widgets-Liber` 是基于上游 `PyQt-Fluent-Widgets` 的 `PySide6` 分支维护的二次开发组件库。在保留全部 103 个共享模块的基础上，新增 56 个二开模块，涵盖 Vispy 2D/3D、ECharts、流式与原生对话、QML Hybrid、可排序表格、增强命令栏、工具面板、分割器与扩展颜色选择器。',
    stats: [
      { num: '1.11.3.post1', label: 'PEP 440 当前版本' },
      { num: '103', label: '上游共享 .py 模块' },
      { num: '56', label: '二开新增 .py 模块' },
      { num: 'qfluentwidgets', label: 'Python 导入包名' }
    ],
    callout: {
      type: 'warn',
      text: '分发包名使用 `PySide6-Fluent-Widgets-Liber` 以区分官方 PyPI 包，Python 导入包名仍为 `qfluentwidgets`，切勿与官方 `PySide6-Fluent-Widgets` 混装。PyPI 已发布版 `1.11.3.post1` 导入顶层包时会加载 `components.vispy`，精简安装需补装 `numpy`；最新 `PySide6` 源码分支已完成 M1–M9（含 `numpy`/`vispy` 懒加载隔离及统一 Gallery 等新能力），尚未发布到 PyPI。'
    },
    overviewItems: [
      {
        title: '快速使用',
        desc: '通过 PyPI 安装已发布版 `1.11.3.post1`（精简版附 `numpy` 或 `[full]`），运行最小 `FluentWindow` 示例并核对子包导入路径。',
        href: '#/quick-start',
        linkText: '进入快速使用'
      },
      {
        title: '源码安装',
        desc: '使用 Python 3.11+ 与 `.venv` 安装最新 `PySide6` 源码分支（含 M1–M9 尚未发版能力与统一 Gallery），支持构建本地 wheel。',
        href: '#/source-install',
        linkText: '查看源码安装'
      },
      {
        title: '新增与增强组件 (M1–M9)',
        desc: '已并入左侧各功能分组：查看扩展输入、数据网格/属性/表单、自适应与停靠布局、命令体系、三维场景与 AI 助手。',
        href: '#/liber-data',
        linkText: '查看数据与表单'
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
          '工程可视化扩展：`VispyWidget2D`、`VispyWidget3D`、`InteractiveDrawingWidget` 与 `EChartsWidget`（含 `ChartManager` 及 10+ 类预设图表）。',
          '双栈聊天组件：WebEngine 驱动的 `StreamingChatView`（Markdown / 高亮 / KaTeX 流式渲染）与纯 Qt 原生 `ChatConversationView`。',
          '窗口与布局增强：`TopNavigationFluentWindow`、`DrawerWindow`、`FluentHybridWindow`、`FluentSplitter`、`DragOnlySplitter`、`MenuBar`。',
          '高频交互升级：`SortableTableWidget`、`MovableCommandBar`、`ResponsiveCommandBar`、`VerticalToolPanel`、`LabelLineEdit`、`ToolTipSlider`。',
          '源码分支 M1–M9 路线图新增（尚未发布至 PyPI `1.11.3.post1`）：`numpy`/`vispy` 懒加载、`designTokens` 密度与动效、通用状态/输入、`FluentDataGrid`/`PropertyGrid`/`FluentForm`、自适应与停靠布局、`CommandManager`/`CommandPalette`、`VispySceneView`/`ScenePropertyPanel`、原生流式 `AssistantPanel`；统一桌面演示 Gallery 已合并官方/增强/二开全部演示（安装包后续通过 GitHub Releases 分发）。'
        ]
      },
      {
        id: 'repos',
        heading: '仓库与资源',
        table: {
          headers: ['用途', '地址或说明'],
          rows: [
            ['维护仓库（PySide6）', 'https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6'],
            ['在线文档站（GitHub Pages）', 'https://liberalchang.github.io/PyQt-Fluent-Widgets/'],
            ['PyPI 页面', 'https://pypi.org/project/PySide6-Fluent-Widgets-Liber/'],
            ['官方上游仓库', 'https://github.com/zhiyiYo/PyQt-Fluent-Widgets/tree/PySide6'],
            ['Gitee 旧存档', '已停止维护，仅作历史存档']
          ]
        }
      },
      {
        id: 'license',
        heading: '许可证与问题反馈',
        paragraphs: [
          '非商业用途遵循 GPLv3 许可证；商用授权请参考上游 QFluentWidgets 说明。上游版权归 zhiyiYo，本仓库二次开发部分由 liber 维护。',
          '反馈二开问题时，请附上操作系统、包版本（如 `1.11.3.post1`）、最小复现代码与步骤，联系 `changxianglong@outlook.com` 或提交 GitHub Issue。'
        ]
      }
    ]
  },

  {
    id: 'quick-start',
    title: '快速使用',
    category: '快速入门',
    topGroup: 'install',
    lead: '两步接入 `PySide6-Fluent-Widgets-Liber`：安装对应依赖，然后从 `qfluentwidgets` 或对应子包导入控件。',
    sections: [
      {
        id: 'pypi-install',
        heading: '通过 PyPI 安装',
        paragraphs: [
          '当前已发布的 `1.11.3.post1` 在 `qfluentwidgets/__init__.py` 导入链中会直接加载 `components.vispy.vispy_canvas`（顶层 `import numpy`）。因此新环境精简安装需同时安装 `numpy`；如需 `AcrylicLabel` 或 `Vispy` 完整 2D/3D 绘图，请安装 `[full]`。'
        ],
        switcher: {
          id: 'install-edition',
          label: '安装版本',
          options: [
            {
              key: 'lite',
              label: '精简版（含 numpy）',
              lang: 'shell',
              note: '基础依赖：`PySide6`、`PySideSix-Frameless-Window>=0.8.0`、`darkdetect`；当前版本还需补装 `numpy`。',
              code: 'pip install PySide6-Fluent-Widgets-Liber numpy -i https://pypi.org/simple/'
            },
            {
              key: 'full',
              label: '完整版 [full]',
              lang: 'shell',
              note: '额外依赖：`scipy`、`pillow`、`colorthief`、`PySide6-Addons`、`vispy>=0.9.0`、`numpy>=1.20.0`、`PyOpenGL>=3.1.0`。',
              code: 'pip install "PySide6-Fluent-Widgets-Liber[full]" -i https://pypi.org/simple/'
            }
          ]
        },
        callout: {
          type: 'warn',
          text: '如果当前环境已安装官方 `PySide6-Fluent-Widgets`，请先执行 `pip uninstall -y PySide6-Fluent-Widgets` 再安装本包。注意：M1–M9 新增组件（如 `FluentDataGrid`、`PropertyGrid`、`FluentForm`、`CommandManager`、`CommandPalette`、`AdaptiveLayout`、`VispySceneView`、`ScenePropertyPanel`、`AssistantPanel` 与统一 `Liber Gallery`）目前仅位于 `PySide6` 源码分支，尚未发布至 PyPI `1.11.3.post1`；如需使用请切换至「源码安装」页（`#/source-install`）。'
        }
      },
      {
        id: 'import-rules',
        heading: '导入路径约定',
        paragraphs: [
          '以下二开或可选依赖子包未在顶层 `qfluentwidgets/__init__.py` 自动导出，请按表显式导入：'
        ],
        table: {
          headers: ['模块或能力', '是否顶层导出', '推荐导入路径'],
          rows: [
            ['官方通用控件、窗口、`Vispy`、`ChatConversationView`', '是', '`from qfluentwidgets import ...`'],
            ['流式对话（WebEngine）', '否', '`from qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE`'],
            ['ECharts 图表与管理', '否', '`from qfluentwidgets.components.charts import EChartsWidget, register_chart`'],
            ['ECharts 严格生命周期容器', '否', '`from qfluentwidgets.components.charts.echarts_widget_strict import EChartsWidgetStrict`'],
            ['QML Hybrid 混合窗口', '否', '`from qfluentwidgets.hybrid import FluentHybridWindow, HybridSplashScreen`'],
            ['命令栏 / 工具面板 View 封装', '否', '`qfluentwidgets.components.widgets.command_bar_views` / `tool_panel_views`'],
            ['亚克力标签 `AcrylicLabel`', '否', '`from qfluentwidgets.components.widgets.acrylic_label import AcrylicLabel`'],
            ['亚克力材质 / 多媒体', '否', '`qfluentwidgets.components.material` / `qfluentwidgets.multimedia`']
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
from qfluentwidgets import (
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
        layout.addWidget(SubtitleLabel("欢迎使用 PySide6-Fluent-Widgets-Liber", self))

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
          '新环境 `import qfluentwidgets` 报 `ModuleNotFoundError: No module named numpy`：当前 `1.11.3.post1` 基础元数据未声明 `numpy`，请执行 `pip install numpy` 或改用 `[full]`。',
          '提示找不到二开控件：确认加载的是 `PySide6-Fluent-Widgets-Liber`（`python -c "import qfluentwidgets as q; print(q.__version__, q.__file__)"`）。',
          '内置文案仍为英文：为 `QApplication` 安装 `FluentTranslator()`。',
          '`StreamingChatView` 或 `EChartsWidget` 缺少 WebEngine：确保已安装包含 `QtWebEngine` 的 PySide6 发行包。',
          '`VispyWidget2D` / `VispyWidget3D` 提示不可用：执行 `pip install "PySide6-Fluent-Widgets-Liber[full]"` 补齐 `vispy` 与 `PyOpenGL`。'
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
            code: `git clone -b PySide6 https://github.com/liberalchang/PyQt-Fluent-Widgets.git
cd PyQt-Fluent-Widgets

python -m venv .venv
.venv\\Scripts\\activate
pip install -U pip setuptools wheel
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
            code: `python -c "import qfluentwidgets as q; print(q.__version__, q.__file__)"`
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

$wheels = @(Get-ChildItem dist\\pyside6_fluent_widgets_liber-*-py3-none-any.whl)
if ($wheels.Count -ne 1) { throw "期望唯一 wheel，实际找到 $($wheels.Count) 个" }
$whl = $wheels[0].FullName

pip uninstall -y PySide6-Fluent-Widgets PySide6-Fluent-Widgets-Liber
# 源码分支基础控件无须 numpy；三维数据组件需 numpy，真实 3D 渲染需 vispy，压缩 PCD 需 open3d：
pip install $whl
# 如需完整依赖：
# pip install "\${whl}[full]"`
          }
        ],
        callout: {
          type: 'warn',
          text: 'Windows 长路径提示：`qfluentwidgets/components/chat_web/web/vendor/katex/fonts/` 下包含较长文件名。直接运行 `python -m build` 在临时解压 sdist 时可能触发 WinError 206，建议始终显式加上 `--sdist --wheel`。'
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
          '统一桌面 Gallery 也可通过 `packaging/build_gallery_installer.py` 本地打包为 Windows 安装包（Nuitka standalone + Inno Setup 6），安装包后续通过 GitHub Releases 分发。'
        ]
      },
      {
        id: 'publish',
        heading: '发版校验与上传 PyPI',
        paragraphs: [
          '发版前需同步更新 `setup.py` 与 `qfluentwidgets/__init__.py` 中的 PEP 440 版本号（如 `1.11.3.post1`），并通过 `twine check --strict`：'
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
    id: 'differences',
    title: '差异与覆盖清单',
    category: '快速入门',
    topGroup: 'guide',
    lead: '本页记录已发布基线 `1.11.3.post1` 相对 `upstream/PySide6`（`d6f5a01` / v1.11.3）的精确模块统计、文档覆盖分类，以及当前 `PySide6` 源码分支新增的 M1–M9 路线图与依赖/预览边界。',
    sections: [
      {
        id: 'module-diff',
        heading: '相对上游模块统计',
        table: {
          headers: ['统计项', '数值', '说明'],
          rows: [
            ['上游 `.py` 文件数（`upstream/PySide6` `d6f5a01`）', '103', '含 `__init__.py` 与 `_rc/resource.py`'],
            ['当前分支 `.py` 文件数（`HEAD`）', '159', '删除 0 个上游文件'],
            ['共享 `.py` 模块', '103', '其中 85 个有修改、18 个保持原样'],
            ['二开新增 `.py` 模块', '56', '完整分布见下表']
          ]
        }
      },
      {
        id: 'added-groups',
        heading: '56 个新增模块精确分布',
        table: {
          headers: ['模块路径', '新增文件数', '核心内容'],
          rows: [
            ['`qfluentwidgets/components/charts/` + `charts/presets/` + `common/chart_resource.py`', '18', '4 + 13 + 1：`EChartsWidget`、`EChartsWidgetStrict`、`ChartManager` 与预设库'],
            ['`qfluentwidgets/components/vispy/` + `vispy/drawing/`', '14', '5 + 9：`VispyWidget2D/3D`、`DrawingView`、`InteractiveDrawingWidget`'],
            ['`qfluentwidgets/hybrid/`', '8', '`FluentHybridWindow`、`HybridSplashScreen` 与 QML 桥接'],
            ['`qfluentwidgets/components/widgets/`', '6', '`chat.py`、`command_bar_views.py`、`label_line_edit.py`、`menu_bar.py`、`tool_panel.py`、`tool_panel_views.py`'],
            ['`qfluentwidgets/components/dialog_box/`', '4', '`circle_color_picker.py`、`color_palette.py`、`color_picker_button.py`、`screen_color_picker.py`'],
            ['`qfluentwidgets/components/chat_web/`', '3', '`__init__.py`、`chat_bridge.py`、`streaming_chat_view.py`'],
            ['`qfluentwidgets/components/layout/`', '1', '`splitter.py`'],
            ['`qfluentwidgets/components/navigation/`', '1', '`top_navigation_bar.py`'],
            ['`qfluentwidgets/window/`', '1', '`drawer_window.py`']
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
            ['内部辅助子控件 / 基类', '`BreadcrumbItem`、`PivotItem`、`SegmentedItem`、`TabItem`、`CircleColorItem`、`FluentTitleBarButton`、`FluentLabelBase`、`MaskDialogBase`、`SplitWidgetBase`、`ToggleButton`、`CommandButton`、`MoreToolsButton`、`LineEditButton`、`NavigationWidget`、`NavigationTreeWidgetBase`、`DragOnlySplitterHandle`、`FluentSplitterHandle`、`CollapseButton`、`PickerBase`、`PickerPanel`、`DatePickerBase`', '不单独作为独立页凑数；仅在父组件说明中提及'],
            ['非视觉 / 枚举 / 管理 API', '`qconfig`、`Router`、`Theme`、`FluentTranslator`、`ChartManager`、`WEBENGINE_AVAILABLE`、`VISPY_AVAILABLE`、`DockPosition`、`ChatRole`', '在对应功能页给出签名与完整用法']
          ]
        }
      },
      {
        id: 'roadmap-m1-m9',
        heading: 'M1–M9 源码分支里程碑与文档入口（未发布至 PyPI 1.11.3.post1）',
        paragraphs: [
          '上表 `103 / 56 / 159` 为 `1.11.3.post1` 发版基线统计。当前 `PySide6` 源码分支已继续合并以下 M1–M9 批次，尚未发布到 PyPI；可通过源码安装与统一桌面 Gallery 体验：'
        ],
        table: {
          headers: ['里程碑', '主要能力与修复', '文档站入口'],
          rows: [
            ['M1 稳定性', '修复 `SortableTableWidget` 数据丢失/三态排序、`CommandBar` 增删、`Drawer` 缩放与主题、`numpy`/`vispy` 可选懒加载、`ChartManager` 信号泄漏', '查看 `#/liber-data`、`#/liber-command`、`#/liber-charts`'],
            ['M2 设计体系', '统一语义色/尺寸/三档密度/减少动效（`designTokens`），`TopNavigationBar` 轻量模式与键盘焦点', '查看 `#/liber-navigation`'],
            ['M3 通用状态与输入', '`StateView`、`EmptyState`、`Skeleton`、`StatusBadge`、`Tag`、`StatusBar`、`NumberBox`、`UnitSpinBox`、`PathPicker`', '查看 `#/liber-feedback`、`#/liber-input`'],
            ['M4 数据与表单', '`FluentDataGrid`（含可选行高/交替背景/分隔线配置）、`PropertyGrid`、`FluentForm`', '查看 `#/liber-data`'],
            ['M5 专业布局', '`AdaptiveLayout`、`AdaptiveGridLayout`、`AdaptivePanel`、`ListDetailsView`、`FluentDockWidget`', '查看 `#/liber-layout`'],
            ['M6 命令体系', '`CommandManager`、`CommandPalette`、响应式溢出 `CommandBar`', '查看 `#/liber-command`'],
            ['M7 工程可视化', '`read_asset`、`VispySceneView`、`LayerPanel`、`AxisIndicator`/`ViewCube`/`ScaleBar`、`MeasureTool` 与 GL `depth_mask` 泄漏修复', '查看 `#/liber-drawing`'],
            ['M8 AI 辅助', '原生流式 `AssistantPanel`、`ChatInput`、`SuggestionCard`、`ToolCallCard`、`DiffView`、`ApprovalCard`、`CitationView`', '查看 `#/liber-ai`'],
            ['M9 文档补齐与统一 Gallery', '统一桌面 Gallery 合并官方/增强/二开全部演示（含文件管理组合页、`ScenePropertyPanel` 三维属性联动、`EChartsWidget` 配置挂载修复与文档站同源同步；演示安装包后续通过 GitHub Releases 分发）', '查看 `#/liber-data`、`#/liber-drawing`、`#/source-install`']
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
      }
    ]
  }
];
