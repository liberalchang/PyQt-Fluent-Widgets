# M21 API、持续集成验收记录与第二次全维度复评

2026-12-29 · Windows · Python 3.11.9 · PySide6 6.12.1

**M21 全部指标超额达成，项目第二次全维度复评综合得分由 76.25（post5 基线）/ 79.10（M18）提升至 87.05 / 100。** 33+ 个专题测试模块与示例目录触发已完整接入 CI 并配备区分跳过/崩溃/超时/断言失败的结构化测试运行器；294 项运行时 Gallery 目录均已建立父级、文档、公开类、测试与离屏预览验证映射；531 项公开可检调用完整注解提升至 386 项（72.7%）、未注解降至 62 项；三大超 2,000 行热点模块均已拆至 1,400 行以内并保持原公开路径与信号绑定不变。

## 一、四项工程交付成果

基于 M20 合并提交 `6da6203`，按文件无重叠并行调度 4 组 agy（`gemini-helium` / `high`）开发测试，协调者完成联调修复、全量回归与打包验证。

| 方向 | 关键改动 | 核心指标 | 新增/更新测试 |
|---|---|---|---|
| CI 与结构化测试运行器 | 新增 `scripts/run_test_suites.py`（支持 `fast`/`specialized`/`full`/`slim`/`native` 五档与 5 类状态区分：`passed`/`passed_with_skips`/`assertion_failure`/`crash`/`timeout`）；升级 `.github/workflows/tests.yml`（接入 33+ 专题模块、`examples/liber_gallery/**` 与 `scripts/**` 路径触发、每日定时与 API/Devtools 检查）；更新 `tests/test_fix_verification.py` 为真实 `WindowMaterialController` 最大化/还原材质行为校验；同步更新 `tests/test_m10_release.py` 工作流断言 | `full` 覆盖 **85 模块**（含 33 专题、11 扩展、40 里程碑、1 独立验证）；5 类状态合成测试全过 | `tests/test_m21_ci_runner.py`（4 例）、`tests/test_fix_verification.py`（3 例） |
| 294 项运行时目录与文档映射 | 在 `examples/liber_gallery/dev_metadata.py` 新增纯 Python `build_runtime_catalog_map`/`validate_runtime_catalog_map` 与惰性 Qt `verify_runtime_previews`；在 `scripts/m17_devtools.py` 的 `validate` 中接入 `runtimeCatalog` 并新增 `catalog-map [--verify-previews]` 子命令 | **294 / 294** 项父级、43 个文档页、68 个测试模块、公开 API 与离屏预览验证全部通过（0 失败、0 回退错误） | `tests/test_m21_catalog_map.py`（6 例） |
| 公开 API 类型注解 | 对 23 个核心公开模块补齐准确类型注解（保护 `@singledispatchmethod` 重载、M18 零参 `destroyed[()]`、M19 延迟导入与 `menu.py` 导出边界） | 固定分母 **531** 项：`annotated_full` **251 → 386**（目标 ≥320），`unannotated` **167 → 62**（目标 <100）；731 项顶层与 27 项身份校验通过 | `tests/test_m21_typing_api.py`（4 例） |
| 超 2,000 行热点模块拆分 | 按职责拆出 10 个内部私有子模块（`_workbench_*.py`×4、`_designer_*.py`×3、`_scene_view_*.py`×3），保留主类 Qt `Signal` 声明、原模块导入路径、对象身份与延迟依赖隔离 | `workbench.py` **3,419 → 1,398**；`designer_window.py` **3,237 → 1,367**；`scene_view.py` **2,095 → 1,032** | `tests/test_m21_hotspot_split.py`（8 例） |

### 联调与审核修复

- 联调期间及时发现并修正 `vispy/scene_view.py` 拆分中丢失的 `SceneLayerInfo` `@dataclass` 装饰器及 `VispySceneView.layers` 残留 `@property`，恢复 531 项可检调用与 `test_m12_public_api` 100% 通过。
- 全量首轮捕获 2 处断言失败并全部修复：`qfluentwidgets/components/widgets/menu.py` 将 `Optional` 改为已导入的 `Union[..., None]` 消除模块命名空间泄露；`tests/test_m10_release.py` 同步校验新工作流的 `scripts/run_test_suites.py --tier full/slim` 接入。
- 扩充 `scripts/run_test_suites.py` 的 `FAST_SUITES`（纳入全部 4 组 M21 测试）与 `NATIVE_SUITES`（纳入 3 组 OpenGL/DrawingView 原生套件）。

## 二、自动化验收汇总

| 验收项目 | 结果 |
|---|---:|
| 全量结构化回归（`scripts/run_test_suites.py --tier full`） | ✅ **85 / 85 模块通过**（`passed=82, passed_with_skips=3, assertion_failure=0, crash=0, timeout=0`，811 例中离屏通过 803、跳过 8） |
| Windows 原生及 OpenGL 补测 | ✅ **8 / 8 通过**（与离屏合集 **811 / 811 全部通过**） |
| M18 双缓存崩溃稳定性复测 | ✅ **8 / 8 进程通过**（默认 4 + 空缓存 4，80 例） |
| 公开 API 与类型注解 | ✅ **731 顶层 / 27 身份 / 531 可检（完整 386、部分 83、未注解 62）**，重依赖零预载 |
| 294 项运行时目录与预览验证 | ✅ **294 / 294 全部通过**（`validate`、`catalog-map --verify-previews`、`docs-check` 59 文件 0 断链） |
| Wheel 构建与严格资源校验 | ✅ **333 Python 文件 / 1,775 主资源 / 42 样式枚举 / 1,566 图标渲染 / 31 Web 资源全部通过** |

完整逐模块数据见 [verification.json](assets/m21/verification.json)。

## 三、第二次全维度项目复评（M21 里程碑节点）

沿用 [项目全维度评审与 M18–M23 开发计划](项目全维度评审与M18-M23开发计划.md) 的相同 10 维度与权重独立复评：

| 维度 | 权重 | post5 基线 | M18 复评 | **M21 复评** | 复评依据与剩余边界 |
|---|---:|---:|---:|---:|---|
| 架构与依赖边界 | 12% | 8.0 | 8.0 | **9.0** | M19 全量 11 包 PEP 562 按需导出 + 6 项重依赖零预载；M21 拆分三大热点模块且零私有泄露 |
| 可维护性与 API | 9% | 7.0 | 7.0 | **8.5** | 公开完整注解 47.3%→72.7%（386/531），未注解 167→62；三大文件均降至 <1,400 行；仍有 83 项部分注解与历史代码风格提示 |
| 常用控件广度 | 14% | 9.0 | 9.0 | **9.0** | 203 开源 + 122 同名 PRO + 9 近似 + 专业子包，294 项运行时目录全覆验 |
| 性能与内存 | 12% | 8.0 | 8.0 | **9.0** | 千项多选 858.93→18.96 ms（M20 复测 19.23 ms），Gallery 缓存 3/10/0，基础导入 532.98→83.96 ms，工作集 76.32→31.82 MiB |
| Fluent 一致性与布局 | 11% | 7.5 | 7.5 | **8.5** | M20 完成全部 25 个 P1 控件浅/深 × 3 密度 × 正常/高对比度与 320px 窄屏适配；P2/P3 仍可渐进统一 |
| 正确性与生命周期 | 12% | 6.0 | 8.0 | **8.5** | M18 根治 0xC0000374 与组合框/日历/换肤缺陷，M19–M21 全量 85 模块 0 崩溃；进程退出 GC 告警与 Qt 弃用提示尚存 |
| 键盘、读屏与本地化 | 9% | 6.5 | 7.0 | **8.5** | M20 落地 RangeSlider 原生双端 `QAccessibleValueInterface`、PinBox 脱敏位序、日历区域对齐与 25 控件双语无障碍；真实读屏语音与 `.qm` 目录留待后续 |
| 自动化与回归防护 | 8% | 8.0 | 8.0 | **9.0** | M21 接入 85 模块 / 33+ 专题与 Gallery 触发，5 类状态结构化运行器落地；远端 GitHub Actions 尚待推送触发 |
| 文档、示例与开发体验 | 7% | 8.5 | 8.5 | **9.0** | 294/294 运行时目录、文档、测试、预览全链路闭环，59 文件 0 断链；业务组合示例待 M22 |
| 安装、跨平台与长期维护 | 6% | 7.5 | 7.5 | **7.5** | 本机 Wheel/资源/精简安装通过；多 Python 版本、Linux/macOS 真机、多 DPI 缩放与安装卸载留待 M23 |
| **综合加权总分** | **100%** | **76.25** | **79.10** | **87.05** | **较基线提升 +10.80 分，无发布级 P0 阻塞项** |

## 四、已知边界

- 远端 GitHub Actions（Ubuntu/Windows）尚未推送运行，本机已对 `.github/workflows/tests.yml` 做严格 YAML 解析、路径/分层校验及本地全量等效执行。
- 历史 GC 退出告警与少量 `QHoverEvent`/`QDragEnterEvent` 弃用提示保持与基线一致。
- 应用级端到端业务组合（筛选/分页/批量编辑/冲突恢复、拖放/预检/取消/重试）与跨平台/多 DPI/真机安装验收将分别在 **M22** 与 **M23** 完成。
