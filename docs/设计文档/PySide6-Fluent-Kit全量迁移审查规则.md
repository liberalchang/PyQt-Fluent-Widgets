# PySide6-Fluent-Kit & PySide6-Frameless-Kit 全量迁移审查规则

> 适用范围：方案 1 全方位更名与独立版本化迁移（仓库名、PyPI 分发名、源码目录名、Python 导入名、Qt 资源与翻译、`.ui`、测试、示例、打包脚本、文档站与 SEO）。
> 执行方式：`/work-op`（项目主工作区下 `bot: null` 的 `task/*` 子工作树），由 `agy`（`antigravity`，`gemini-helium`，`high`）执行迁移与测试，协调者负责独立复核、合并审核与最终放行。
> **硬约束**：worker 阶段严禁执行 `git push`、GitHub 远端改名、PyPI 发布、删除用户既有未跟踪文件或修改另一仓库文件。

---

## 一、冻结命名契约（唯一真源，严禁擅自改名）

| 维度 | 窗口库（原 `PyQt-Frameless-Window`） | 控件库（原 `PyQt-Fluent-Widgets`） |
| --- | --- | --- |
| GitHub 仓库 | `liberalchang/PySide6-Frameless-Kit` | `liberalchang/PySide6-Fluent-Kit` |
| PyPI 分发名 | `PySide6-Frameless-Kit` | `PySide6-Fluent-Kit` |
| Python 导入包名 / 顶层目录 | `framelesskit` | `fluentkit` |
| 独立版本号（PEP 440 / SemVer） | `1.0.0`（不再使用 `0.8.2.post*`） | `2.0.0`（不再使用 `1.11.3.post*`） |
| 依赖声明 | — | `PySide6-Frameless-Kit==1.0.0`（或 `>=1.0.0,<2.0.0`，须与 `setup.py` / `requirements.txt` 统一） |
| 在线文档站 URL | `https://liberalchang.github.io/PySide6-Fluent-Kit/`（引用主站） | `https://liberalchang.github.io/PySide6-Fluent-Kit/` |
| Release 标签规划 | `v1.0.0` | `v2.0.0` |
| Gallery 安装包命名 | — | `PySide6-Fluent-Kit-Gallery_Setup_2.0.0_x64.exe` |
| 兼容旧包名转发壳 | **禁止保留**（确保可与官方 `qfluentwidgets` 同环境共存） | **禁止保留**（确保可与官方 `qfluentwidgets` 同环境共存） |

> 注：以上 PyPI 名称 `PySide6-Fluent-Kit`、`PySide6-Frameless-Kit`、`fluentkit`、`framelesskit` 与 GitHub 仓库名 `liberalchang/PySide6-Fluent-Kit`、`liberalchang/PySide6-Frameless-Kit` 均已在 2026-12-30 实测未占用。

---

## 二、允许保留的例外项（仅限以下 4 类，除此之外零容忍）

1. **法律与开源协议原文**：`LICENSE` 文件全文保持原样。
2. **GPLv3 最小上游归属致谢**：`README.md`、`README.en.md` 底部（及 `NOTICE` 若存在）保留一句简短版权归属说明，例如 `Originally derived from zhiyiYo/PyQt-Fluent-Widgets (GPLv3)` / `zhiyiYo/PyQt-Frameless-Window (GPLv3)`，且不得作为项目主品牌出现在标题、导航栏或 SEO 描述首句。
3. **历史事实记录**：`CHANGELOG.md` 中 `v1.11.3.post6` 及更早历史版本条目、以及历史已发布的旧版本链接（历史事实不篡改）；但当前新版本（窗口库 `1.0.0`、控件库 `2.0.0`）条目必须使用全新命名与 URL。
4. **只读参考归档文本 / 既有未跟踪文件**：仓库内 `docs/zhiyiyo-*.txt` 等历史参考档案及工作区既有未跟踪文件（`docs/promo/`、`docs/其它/*.mp4`、评审报告等）**不得修改或删除**。

---

## 三、硬性审查门槛（7 项全部通过方可合并）

### Gate 1：目录与包名彻底迁移
- 窗口库：`git mv qframelesswindow_liber framelesskit`，顶层不再存在 `qframelesswindow_liber/` 或 `qframelesswindow/`。
- 控件库：`git mv qfluentwidgets fluentkit`，顶层不再存在 `qfluentwidgets/`。
- 严禁遗留兼容转发包/垫片（`qfluentwidgets/__init__.py`、`qframelesswindow_liber/__init__.py`），确保最终 wheel 中顶层包唯一为 `framelesskit` / `fluentkit`，可与官方 `PySide6-Fluent-Widgets` 在同一 `.venv` 中无冲突共存。

### Gate 2：代码、测试、示例、脚本、打包零漏改
全仓检索以下旧标识（排除第二节 4 类例外项及 `docs/site/pages/*.html` 由脚本重生的内容前先查源文件）：
- `qfluentwidgets` / `qframelesswindow_liber` / `qframelesswindow`
- `PySide6-Fluent-Widgets-Liber` / `PySide6-Frameless-Window-Liber`
- `PyQt-Fluent-Widgets` / `PyQt-Frameless-Window`（非 GPLv3 致谢与历史条目处）
- `QFluentWidgets`（品牌词位置应替换为 `PySide6-Fluent-Kit`）
- 特别重点复核：
  - `tests/` 中的 `importlib.import_module(...)`、`mock.patch(...)`、`monkeypatch.setattr(...)` 字符串路径（此前统计 ≥ 14 个文件）。
  - `examples/liber_gallery/` 中 `catalog.py`、`extended_items.py`、`dev_metadata.py`、`gallery_navigation.py` 中的 `module`、`importPath`、`code` 字符串。
  - `scripts/` 中的 `check_resources.py`、`check_public_api.py`、`sync_liber_docs.py`、`m17_devtools.py`、`scaffold_component.py`。
  - `packaging/` 中的 `build_gallery_installer.py`、`gallery_entry.py`、`installer/gallery.iss`（包括 `--include-package=fluentkit`、`--include-package=framelesskit`、拷贝目录与校验逻辑）。
  - `setup.py` 中的 `name`、`packages`、`package_data`、`install_requires`、`url`、`project_urls`、`long_description` 链接重写规则。
  - 全部 `.qss` / `.css` / `.qml` / `.js` / `.html` 中的硬编码旧包名/旧路径。

### Gate 3：Qt 资源、翻译、QML 与 `.ui` 完整重编与校验
- 控件库 `fluentkit/_rc/resource.qrc` 前缀保持 `qss` / `qm` / `icon` / `html` 清晰结构；将 `i18n/qfluentwidgets.*.ts/.qm` 全部 `git mv` 重命名为 `i18n/fluentkit.*.ts/.qm`。
- 更新 `resource.qrc` 中所有 `qfluentwidgets.*.qm` 条目 → `fluentkit.*.qm`。
- 更新 `fluentkit/common/translator.py` 中 `:/qm/i18n/qfluentwidgets.{locale.name()}.qm` → `:/qm/i18n/fluentkit.{locale.name()}.qm`。
- 使用 `.venv/Scripts/pyside6-rcc.exe` 重新编译 `fluentkit/_rc/resource.py`（以及 `fluentkit/hybrid/resource_qml.py` 若涉及修改）。
- 窗口库如涉及 `framelesskit/_rc/resource.qrc` 或 `resource.py` 修改，同样使用 `pyside6-rcc.exe` 重编并验证。
- 更新 `examples/window/` 下 3 个 `.ui` 文件（`FocusInterface.ui`、`StopWatchInterface.ui`、`LoginWindow.ui`）中 `<header>qfluentwidgets</header>` → `<header>fluentkit</header>`。
- 顺带清理文档示例中的无效资源路径 `:/qfluentwidgets/images/logo.png`（库源码中不存在）。
- 控件库运行 `python -B scripts/check_resources.py` 必须 0 错误通过。

### Gate 4：独立版本号与公开 API 快照一致
- 窗口库：`setup.py`（及 `_version.py` 如存在）统一为 `1.0.0`，无 `.post*` 后缀。
- 控件库：`fluentkit/_version.py`、`packaging/build_gallery_installer.py`、`packaging/installer/gallery.iss`、`scripts/m17_devtools.py`、`tests/fixtures/m12_public_api_manifest.json` 统一为 `2.0.0`，不再对照上游 `1.11.3`。
- 公开 API 清单中所有 `module` / `symbol` / `packageVersion` 同步为 `fluentkit` 与 `2.0.0`；运行 `python -B scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json` 必须通过，且基础导入预热保持 `numpy=False, vispy=False, open3d=False, PIL=False`。

### Gate 5：文档、GitHub Pages 与 SEO 同步优化
- `README.md` 与 `README.en.md` 保持精简结构：主品牌为 `PySide6-Fluent-Kit`，不罗列过程性里程碑代号（M10–M29 / G1–G5），安装命令使用 `PySide6-Fluent-Kit` 与 `from fluentkit import ...`，底部保留 GPLv3 上游致谢。
- `docs/site/`：
  - 顶栏品牌由 `QFluentWidgets` 改为 `PySide6-Fluent-Kit`。
  - 规范 URL、`canonical`、`og:url`、`sitemap.xml`、`robots.txt`、`app.js`、`generate_seo.mjs` 统一指向 `https://liberalchang.github.io/PySide6-Fluent-Kit/` 与新仓库地址 `https://github.com/liberalchang/PySide6-Fluent-Kit`。
  - **顺手修复本次 SEO 诊断发现的 3 个问题**：
    1. 在 `index.html` 可见页脚区域渲染精简的 `pages/*.html` 真实 HTML 内链（不再只藏在 `<noscript>` 里）。
    2. `generate_seo.mjs` 的 `meta description` 去除 `M10–M29`/`post6` 等内部代号，改为按语义标点截断（禁止半词硬截断）。
    3. `pages/*.html` 顶部品牌链接指向 `../` / `./about.html`（不再把权重导回 `#/about` Hash URL）。
  - 执行 `python scripts/sync_liber_docs.py` 与连续两次 `node docs/site/scripts/generate_seo.mjs`，验证 **字节级幂等**；`node --check` 覆盖全部 JS/MJS 0 错误。
  - 保持无“尚未发布/未发布”违规文案（沿用 `GitHubPages文档审核标准.md`）。

### Gate 6：全量测试、打包 dry-run 与双轮子干净环境验证
- **窗口库**：
  - 全量验证 `import framelesskit` 及核心类实例化/平台模块导入通过。
  - `python -m build --sdist --wheel` 与 `twine check --strict dist/*` 通过。
- **控件库**：
  - 全量相关单元测试（含 `test_controls_*`、`test_gallery_*`、`test_m12_widgets` 单独运行、`test_m12_public_api`、`test_m9_doc_gaps`）全部通过；若有依赖旧包名/旧版本号的测试断言须同步更新但**不得弱化测试强度**。
  - `python -B scripts/check_resources.py` 与 `python -B scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json` 通过。
  - `python -B packaging/build_gallery_installer.py --dry-run` 通过且正确指向 `fluentkit`、`framelesskit`、`2.0.0`。
  - `python -m build --sdist --wheel` 与 `twine check --strict dist/*` 通过。
- **联合干净环境验收（协调者合并审核阶段必做）**：
  - 在临时隔离 venv 中安装刚刚构建的 `pyside6_frameless_kit-1.0.0-*.whl` 与 `pyside6_fluent_kit-2.0.0-*.whl`，验证 `import framelesskit, fluentkit`、`framelesskit.__version__ == "1.0.0"`、`fluentkit.__version__ == "2.0.0"`、`pip check` 无冲突、且基础导入不加载 `numpy`/`vispy`/`open3d`/`PIL`。

### Gate 7：分支与范围纪律
- 每个 worker 仅在其分配的 `task/*` worktree 内提交（或按 brief 要求只提交本工作树变更），**禁止**：
  - 修改另一仓库或主工作树
  - 执行 `git push`、创建/推送 tag、重命名 GitHub 远端仓库、上传 PyPI
  - 将临时构建产物（`dist/`、`build/`、`*.egg-info/`）提交进 Git
  - 夹带无意义的无关重构或格式化噪音

---

## 四、Worker 回报必需证据

1. 修改/重命名文件汇总及与本规则 Gate 1–7 的逐项对照结果。
2. 全仓残留旧词检索命令与命中统计（明确区分允许的 4 类例外 vs 0 个未豁免命中）。
3. 资源重编（`pyside6-rcc` / `.ui` / `check_resources.py`）与 `check_public_api.py` 命令及原始退出码/摘要。
4. 全部运行的测试命令、通过数/失败数/跳过数与退出码（明确标注已知离屏/可选依赖边界）。
5. Wheel/sdist 构建路径、`twine check --strict` 结果、`build_gallery_installer.py --dry-run` 关键输出。
6. `git status -sb`、`git log -3 --oneline` 与提交 SHA；明确未执行 push / 远端改名 / PyPI 发布。
7. 任何遗留风险、需协调者人工确认的边界或待外部执行项（如远端 GitHub 改名、GSC/Bing 重新提交 sitemap、PyPI 新包发布）。

---

## 五、协调者最终合并审核与后续发布流程

1. 独立复核两个 `task/*` 工作树的 `git diff --stat`、残留词扫描、资源与 API 检查。
2. 独立执行两仓 wheel/sdist 干净构建 + 临时隔离 venv 联合安装验收 + 关键测试复跑。
3. 审核通过后 `--no-ff` 合入各自本地 `PySide6` 分支。
4. 经用户最终确认后，再执行：GitHub 远端双仓改名 → 推送代码与新 tag（`v1.0.0` / `v2.0.0`）→ PyPI 发布新包 → 打包并发布新版 Gallery Release → 在 GSC / Bing 提交新 Pages sitemap 与 IndexNow。
