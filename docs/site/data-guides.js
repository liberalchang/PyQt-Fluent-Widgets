window.DOCS_GUIDES = [
  {
    id: 'about',
    title: '项目简介',
    category: '快速入门',
    topGroup: 'guide',
    isHome: true,
    lead: '`PySide6-Fluent-Widgets-Liber` 是基于上游 `PyQt-Fluent-Widgets` 的 `PySide6` 分支维护的二次开发组件库。在完整保留官方 103 个共享模块的基础上，新增 56 个二开模块，涵盖 Vispy 2D/3D、ECharts、流式与原生对话、QML Hybrid、可排序表格、增强命令栏、工具面板、分割器与扩展颜色选择器。',
    stats: [
      { num: '1.11.3.post1', label: 'PEP 440 当前版本' },
      { num: '103', label: '上游共享 .py 模块' },
      { num: '56', label: '二开新增 .py 模块' },
      { num: 'qfluentwidgets', label: 'Python 导入包名' }
    ],
    callout: {
      type: 'warn',
      text: '分发包名使用 `PySide6-Fluent-Widgets-Liber` 以区分官方 PyPI 包，但 Python 导入包名仍为 `qfluentwidgets`。切勿与官方 `PySide6-Fluent-Widgets` 或其他 Qt 绑定版本混装在同一环境中。'
    },
    overviewItems: [
      {
        title: '快速使用',
        desc: '通过 PyPI 安装精简版或 `[full]` 完整版，运行最小 `FluentWindow` 示例并配置主题与扩展图标。',
        href: '#/quick-start',
        linkText: '进入快速使用'
      },
      {
        title: '源码安装',
        desc: '使用 Python 3.11+ 与项目根目录 `.venv` 进行可编辑安装，构建本地 wheel 并避开 Windows 长路径限制。',
        href: '#/source-install',
        linkText: '查看源码安装'
      },
      {
        title: '官方控件',
        desc: '按分类逐控件查阅按钮、输入、卡片布局、窗口导航、反馈浮层、数据视图、日期时间、弹窗与设置卡片。',
        href: '#/buttons',
        linkText: '浏览官方控件'
      },
      {
        title: '二开控件',
        desc: '查阅 Vispy、ECharts、`StreamingChatView`、`ChatConversationView`、`DrawerWindow`、`FluentSplitter` 等真实签名与预览图。',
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
          '高频交互升级：`SortableTableWidget`、`MovableCommandBar`、`ResponsiveCommandBar`、`VerticalToolPanel`、`LabelLineEdit`、`ToolTipSlider`。'
        ]
      },
      {
        id: 'repos',
        heading: '仓库与资源',
        table: {
          headers: ['用途', '地址或说明'],
          rows: [
            ['维护仓库（PySide6）', 'https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6'],
            ['在线文档站', 'https://liberalchang.github.io/PyQt-Fluent-Widgets/'],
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
    lead: '两步即可接入 `PySide6-Fluent-Widgets-Liber`：通过 PyPI 安装对应依赖版本，然后从 `qfluentwidgets`（或对应子包）导入控件。',
    sections: [
      {
        id: 'pypi-install',
        heading: '通过 PyPI 安装',
        paragraphs: [
          '常规 Fluent 界面选择精简版即可；需要 `AcrylicLabel` 亚克力模糊或 `VispyWidget2D` / `VispyWidget3D` 绘图时请安装 `[full]`。'
        ],
        switcher: {
          id: 'install-edition',
          label: '安装版本',
          options: [
            {
              key: 'lite',
              label: '精简版',
              lang: 'shell',
              note: '依赖：`PySide6`、`PySideSix-Frameless-Window>=0.8.0`、`darkdetect`。',
              code: 'pip install PySide6-Fluent-Widgets-Liber -i https://pypi.org/simple/'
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
          text: '如果当前环境已安装官方 `PySide6-Fluent-Widgets`，请先执行 `pip uninstall -y PySide6-Fluent-Widgets` 再安装本包。'
        }
      },
      {
        id: 'import-rules',
        heading: '重要导入路径约定',
        paragraphs: [
          '并非所有二开子包都被顶层 `qfluentwidgets/__init__.py` 自动导出。以下子包需显式导入，避免因可选依赖缺失影响基础启动速度：'
        ],
        table: {
          headers: ['模块或能力', '是否顶层导出', '推荐导入路径'],
          rows: [
            ['官方通用控件、窗口、`Vispy`、`ChatConversationView`', '是', '`from qfluentwidgets import ...`'],
            ['流式对话（WebEngine）', '否', '`from qfluentwidgets.components.chat_web import StreamingChatView, WEBENGINE_AVAILABLE`'],
            ['ECharts 图表与管理', '否', '`from qfluentwidgets.components.charts import EChartsWidget, register_chart`'],
            ['QML Hybrid 混合窗口', '否', '`from qfluentwidgets.hybrid import FluentHybridWindow, HybridSplashScreen`'],
            ['命令栏 / 工具面板 View 封装', '否', '`qfluentwidgets.components.widgets.{command_bar_views,tool_panel_views}`'],
            ['亚克力标签 `AcrylicLabel`', '否', '`from qfluentwidgets.components.widgets.acrylic_label import AcrylicLabel`'],
            ['亚克力材质 / 多媒体', '否', '`qfluentwidgets.components.material` / `qfluentwidgets.multimedia`']
          ]
        }
      },
      {
        id: 'minimal-app',
        heading: '最小窗口示例',
        paragraphs: [
          '以下代码创建一个带侧栏导航、主题切换与 `InfoBar` 反馈的 `FluentWindow`：'
        ],
        codeBlocks: [
          {
            lang: 'python',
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
          '提示找不到二开控件：确认执行环境加载的是 `PySide6-Fluent-Widgets-Liber`（`pip show PySide6-Fluent-Widgets-Liber` 与 `python -c "import qfluentwidgets as q; print(q.__version__, q.__file__)"`）。',
          '内置文案仍为英文：为 `QApplication` 安装 `FluentTranslator()`。',
          '`StreamingChatView` 或 `EChartsWidget` 缺少 WebEngine：确保已安装包含 `QtWebEngine` 的 PySide6 发行包。',
          '`VispyWidget2D` / `VispyWidget3D` 不可用：执行 `pip install "PySide6-Fluent-Widgets-Liber[full]"` 补齐 `vispy`、`numpy`、`PyOpenGL`。'
        ]
      }
    ]
  },

  {
    id: 'source-install',
    title: '源码安装',
    category: '快速入门',
    topGroup: 'install',
    lead: '需要调试控件源码、验证最新提交或构建离线 wheel 包供其他桌面工程使用时，统一使用项目根目录 `.venv` 进行安装。',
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
              note: '日常 UI 开发、调试及文档编写推荐。',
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
        codeBlocks: [
          {
            lang: 'shell',
            title: 'PEP 517 打包与本地安装',
            code: `pip install -U build wheel twine
python -m build --sdist --wheel

pip uninstall -y PySide6-Fluent-Widgets PySide6-Fluent-Widgets-Liber
pip install dist\\pyside6_fluent_widgets_liber-*-py3-none-any.whl
# 如需完整依赖：
# pip install "dist\\pyside6_fluent_widgets_liber-*-py3-none-any.whl[full]"`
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
            title: '运行 Gallery 与二开示例',
            code: `.venv\\Scripts\\activate
# 官方 Gallery 示例
cd examples\\gallery
python demo.py

# 二开测试示例（详见 tests/TESTS_SUMMARY.md）
cd ..\\..
python tests\\test_sortable_table.py
python tests\\test_color_pickers.py
python tests\\test_command_bar_advanced.py`
          }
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
    lead: '本页记录当前分支相对 `upstream/PySide6`（`d6f5a01` / v1.11.3）的精确模块统计，以及文档站实际覆盖范围与已知缺口。',
    sections: [
      {
        id: 'module-diff',
        heading: '相对上游模块统计（实际核对）',
        table: {
          headers: ['统计项', '数值', '说明'],
          rows: [
            ['上游 `.py` 文件数（`upstream/PySide6` `d6f5a01`）', '103', '含 `__init__.py` 与 `_rc/resource.py`'],
            ['当前分支 `.py` 文件数（`HEAD`）', '159', '删除 0 个上游文件'],
            ['共享 `.py` 模块', '103', '其中 85 个有修改、18 个保持原样'],
            ['二开新增 `.py` 模块', '56', '覆盖 `charts`、`chat_web`、`chat.py`、`vispy`、`hybrid`、`splitter` 等']
          ]
        }
      },
      {
        id: 'added-groups',
        heading: '56 个新增模块分布',
        table: {
          headers: ['模块路径', '新增文件数', '核心内容'],
          rows: [
            ['`qfluentwidgets/components/charts/` + `common/chart_resource.py`', '18', '`EChartsWidget`、`EChartsWidgetStrict`、`ChartManager` 及预设库'],
            ['`qfluentwidgets/components/vispy/`', '14', '`VispyWidget2D/3D`、`DrawingView`、`InteractiveDrawingWidget`'],
            ['`qfluentwidgets/hybrid/`', '8', '`FluentHybridWindow`、`HybridSplashScreen` 与 QML 桥接'],
            ['`qfluentwidgets/components/dialog_box/`', '4', '`CircleColorPicker`、`ColorPalette`、`ColorButton`、`ScreenColorPicker`'],
            ['`qfluentwidgets/components/widgets/`', '5', '`chat.py`、`command_bar_views.py`、`label_line_edit.py`、`menu_bar.py`、`tool_panel*.py`'],
            ['`qfluentwidgets/components/chat_web/`', '3', '`StreamingChatView`、`ChatBridge`（Markdown / 高亮 / KaTeX）'],
            ['`components/layout/`、`components/navigation/`、`window/`', '3', '`splitter.py`、`top_navigation_bar.py`、`drawer_window.py`']
          ]
        }
      },
      {
        id: 'preview-coverage',
        heading: '文档预览图覆盖与限制',
        bullets: [
          '继承原草稿 18 张 ASCII 命名实拍图/动图（Vispy、ECharts、TopNavigation、AcrylicNav、Hybrid、Splitter、MenuBar、CommandBar、ToolPanel、SortableTable、LabelLineEdit、ToolTipSlider、ColorPicker），未引入 40 MB 大型启动 GIF。',
          '本次通过 `QT_QPA_PLATFORM=offscreen` + 系统字体加载生成 15 张真实 Qt 控件预览图，覆盖按钮、输入、卡片、反馈与进度、导航、数据视图、日期时间、设置卡片、标签与扩展图标、`ChatConversationView`、`TopNavigationBar`、`DrawerWindow`。',
          '已知限制：`StreamingChatView` 依赖 `QtWebEngine` 页面渲染，`EChartsWidget` 与 `VispyWidget*` 依赖 WebEngine / OpenGL（当前 `.venv` 未安装 `vispy`），本次未在无头环境重新抓取这些模块的截图。'
        ]
      }
    ]
  }
];
