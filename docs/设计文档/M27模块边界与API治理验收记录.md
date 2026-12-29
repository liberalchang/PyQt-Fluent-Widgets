# M27 模块边界、API 治理与持续集成验收记录

- 里程碑：M27（模块边界、API 与持续集成）
- 基线提交：`10df574`（M26 合并后）
- 环境：Windows / Python 3.11.9 / PySide6 6.12.1 / PySide6-Frameless-Window-Liber 0.8.2.post1
- 原始脱敏校验数据：[verification.json](./assets/m27/verification.json)

## 一、交付范围与核心改动

| 子任务 | 核心变更 | 主要交付文件 |
|---|---|---|
| **M27.1 数据子包惰性导出与统一守卫收敛** | `data_workspace/__init__.py` 切换至 `_lazy_exports`（保留全部 43 项 `__all__` 符号与对象身份）；双应用工作流 `FilterBatchEditPage` 与 `DropImportPipelinePage` 统一接入 `RequestEpochGuard` 与 `SubmissionLock`，不叠加第二套缓存；新增跨应用一致性契约测试（乱序响应、重复提交幂等、取消重入、失败重试）。 | `qfluentwidgets/components/data_workspace/__init__.py`、`examples/app_workflows/filter_batch_edit_app.py`、`examples/app_workflows/drop_import_pipeline_app.py`、`tests/test_m27_lazy_and_workflow_contract.py` |
| **M27.2 三大千行热点模块拆分** | 将 `feedback_progress.py`（2,066 → 817 行）、`inputs_combos.py`（1,878 → 658 行）与 `feedback_notification.py`（1,869 → 813 行）拆入私有子包 `_feedback_progress/`、`_inputs_combos/`、`_feedback_notification/`；全部 19 个公开类保持原始 `__module__`、对象身份与 Qt 信号；同步补齐 `ProgressToast` / `IndeterminateProgressToast` 注解与零参 `destroyed[()]` 清理。 | `qfluentwidgets/components/widgets/{feedback_progress,inputs_combos,feedback_notification}.py`、3 个私有子包、`tests/test_m27_hotspot_split.py` |
| **M27.3 公开 API 类型注解治理** | 在不改动运行时行为与 `@singledispatchmethod` 分发的前提下，为 52 个模块补齐公开 `__init__`、函数及关键实例方法注解，新增 M27 阈值与运行时实例化安全回归。 | 52 个 `qfluentwidgets/**` 模块、`tests/test_m27_typing_thresholds.py` |
| **M27.4 测试分类门禁与性能趋势基准** | 为 `run_test_suites.py` 增加 `audit_classification` 与 `--check-classification` 严控未分类/缺失/重叠测试文件；新增 `benchmark_m27_trends.py` 覆盖基础导入+首按钮绘制、千项单选/多选组合框与 `adjustSize` 调用次数不变量、10 万行筛选查询与缓存治理及基线趋势对比；补齐 `tests.yml` 文档/示例触发与分类门禁、`performance.yml` M27 趋势步骤。 | `scripts/run_test_suites.py`、`scripts/benchmark_m27_trends.py`、`.github/workflows/tests.yml`、`.github/workflows/performance.yml`、`tests/test_m27_ci_and_perf_trends.py` |

## 二、M27 完成条件逐项对照

| M27 目标指标 | 计划要求 | 本次实测结果 | 判定 |
|---|---|---|---|
| 公开 API 清单与身份校验 | 保留 731 项 + 27 项身份 | 顶层 **731** 项、身份一致 **27** 项，可选重依赖预热全 `False` | 通过 |
| 固定 531 分母类型注解 | 完整注解 ≥ 450、未注解 ≤ 30 | 可检 **531** 项：完整 **505**（95.1%）、部分 **21**、未注解 **5**（仅 5 个外部/Qt 符号） | 通过 |
| 仅导入守卫不加载 `QtWidgets` | 无 `PySide6.QtWidgets` | 直接导入 `workflow_guard` 与包级导入 `data_workspace` 均仅加载 **16** 个库子模块（原 75 个），Qt 仅加载 `PySide6.QtCore`，`QtWidgets=False`、`QtGui=False` | 通过 |
| 双示例一致性契约 | 同组乱序/重试/取消用例一致 | `test_m27_lazy_and_workflow_contract.py` 5/5 通过，双示例均持有并驱动 `RequestEpochGuard` 与 `SubmissionLock` | 通过 |
| 热点拆分与打包发现 | 拆分 3 个高频千行文件 | `feedback_progress.py` 817 行、`inputs_combos.py` 658 行、`feedback_notification.py` 813 行；`setuptools.find_packages()` 完整收录全部 3 个新私有子包 | 通过 |
| 测试分类门禁与 CI 触发 | 检出未分类测试、示例/文档触发 | `run_test_suites.py --check-classification` 核查 **140** 个测试文件（106 full + 34 legacy，0 未分类/0 缺失/0 重叠）；`tests.yml` 覆盖 `examples/app_workflows/**`、`examples/liber_gallery/**`、`docs/设计文档/**`、`docs/site/**` | 通过 |

## 三、M27 性能趋势与算法不变量实测

执行命令：`python -B scripts/benchmark_m27_trends.py --samples 3 --tolerance-factor 2.0 --enforce-gates`

| 指标 | 实测值 | 硬不变量 / 门禁状态 |
|---|---:|---|
| 基础导入 `base_import_ms` | **95.063 ms**（14 个 `qfluentwidgets` 子模块） | 7 项可选重依赖均为 `False`（PASS） |
| 首个按钮创建与绘制 `first_button_ms` | **202.441 ms**（导入+首按钮合计 **299.749 ms**） | PASS |
| 导入后工作集 `ws_after_import_mib` | **38.10 MiB** | ≤ 80.0 MiB（PASS） |
| 千项普通 `ComboBox` 打开中位数 | **84.044 ms** | 中间 `adjustSize` = **0**，总调用 **5** 次（PASS） |
| 千项 `MultiSelectionComboBox` 打开中位数 | **18.426 ms** | 中间 `adjustSize` = **0**，总调用 **3** 次（PASS） |
| 10 万行带条件搜索主线程发起 / 端到端中位数 | **6.138 ms** / **25.523 ms**（最长停顿 39.113 ms） | 驻留 1 页 / 100 行（PASS） |
| 异步分页缓存 200 页 + 缩容至 50 行 | `activeScopes = 0`，越界残留 = **0** | PASS |

## 四、全量回归与门禁验证

- **全量 offscreen 回归（`--tier full --jobs 6`）**：**106 / 106** 模块执行完毕（103 passed + 3 passed_with_skips，共 **966** 项测试，8 项 OpenGL/Vispy 在 offscreen 下按预期跳过），**0** 断言失败、**0** 崩溃、**0** 超时。
- **Windows 原生隔离补测（`QT_QPA_PLATFORM=windows --jobs 1`）**：**11 / 11** 模块全部通过（共 **73** 项测试，**0** 跳过），覆盖 4 个 M27 套件（21/21）、4 个 M26 套件（23/23）及全部 3 个 OpenGL/Vispy 套件（29/29）。
- **M18 双缓存稳定性验证（`verify_m18_stability.py --rounds 1`）**：4 / 4 通过。
- **DevTools 校验（`m17_devtools.py validate` & `docs-check`）**：0 错误、0 警告，Gallery 运行时映射 `294 / 294`，文档链接检查 59 文件 0 断链。

## 五、已确认的外部验证边界

- GitHub Actions 远端工作流（`.github/workflows/tests.yml` 与 `.github/workflows/performance.yml`）已在本地完成 YAML 结构、路径触发、分类门禁与基准脚本实测，实际云端 runner 执行结果需待后续推送分支后在远端 CI 确认。
