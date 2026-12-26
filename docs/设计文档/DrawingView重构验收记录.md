# DrawingView 二维绘图重构验收记录

2026-12-27 · 分支 `task/drawingview-refactor` · 基线 `0f1d7ac`

本文档记录 `DrawingView二维绘图重构计划与架构设计.md` 阶段 A–G 与审查轮次 1 返工的真实提交、缺陷对照、性能实测（含端到端 GL 拖动渲染瓶颈分析）、原生窗口/主题/缩放/生命周期验证与已知限制。

## 1. 提交清单

| 阶段 / 轮次 | 提交 | 主要内容 |
|---|---|---|
| A · 固化基线 | `83fac74` | 新增 `tests/_drawing_helpers.py`、`tests/test_drawingview_baseline.py`，固化 D01–D12 复现与双站点合成夹具 |
| B · 矩形完整链路 | `6178a77` | 新增 `color_utils.py`、`document.py`、`geometry.py`；打通文档/会话/缓存/撤销重做与统一提交链路；修复 `CoordinateSystem` 互逆 |
| C · 选择与绘制 | `492867e` | 升级 `selection_manager.py`、`interaction_manager.py`；修复 D01–D04、D07–D10；切换基线测试为目标行为断言 |
| D · 样式与宿主 | `7bd3dad` | 新增 `extensions.py`；补齐 `removeLayer`/`clearAll` 隐藏对象清理、原子版本化快照加载 |
| E · 稳定发布 | `ffb951f` | 新增 `workbench.py`、Gallery 入口 `drawing-view-workbench`、`scripts/benchmark_drawingview.py`、修正 `drawing_view.rst` 导入 |
| F · 工程扩展 | `fb7ce11` | 新增 `engineering.py`（单位转换、尺寸/极坐标解析、正交、五类捕捉、单次约束与尺寸标注） |
| G · 地图扩展 | `a7b586e` | 新增 `map_extension.py`（§7.1 底图配准、站点/路径/区域、联动与级联、底图替换核对、未知扩展往返） |
| 返工轮次 1 | `46219b1` | 彻底移除 `_WorkbenchObject`/`_undo_stack` 假模型，工作台重构为真实 `InteractiveDrawingWidget` + Vispy OpenGL + `DrawingDocument` + `SelectionManager` + `InteractionManager` + `ExtensionRegistry` + 被动 `QPainter` 覆盖层；新增对象列表（可定位隐藏/锁定对象）、可折叠「交互记录」、精确输入条与冲突解决按钮、完整底图/箭头 SVG 导出、图标+文字工具栏、中文徽标与挂锁图标；修复大点/大 marker/粗线拾取漏检、不透明度滑块/几何/线宽撤销纪律、空格临时平移、`clearAll` 逐 ID 信号、`legacy_incremental_move` 补偿、子包导出；新增 `test_drawingview_rework.py` 与端到端 §7.3/冲突回归 |
| 基准与文档补齐 | 本次提交 | 升级 `scripts/benchmark_drawingview.py` 为真实端到端 GL 拖动+渲染测量；新增 `scripts/verify_drawingview_native.py`；更新 `drawing_view.rst`/`drawing_widget.rst`/`vispy_drawing.rst` 与本验收记录 |

## 2. D01–D12 与审查返工项对照

| 编号 / 返工项 | 修复要点 | 回归测试 |
|---|---|---|
| D01 | `DrawingView` 默认激活「选择」（`MOVE`），提供 `legacy_defaults=True` 兼容；显式 `InteractionMode.DEFAULT` 保持平移 | `test_d01_mode_semantics_and_toolbar_default_select` |
| D02 | 归一化修饰键；Shift 追加、Ctrl 切换（同时按优先 Ctrl）；空白修饰点击保留选择 | `test_d02_ctrl_multiselect_works`、`test_d02_ctrl_shift_modifiers_and_ctrl_precedence` |
| D03 | 拖动仅发预览（或显式开启 `legacy_incremental_move` 增量补偿）；Esc 恢复快照并保留选择 | `test_d03_drag_cancel_emits_no_committed_move`、`test_blocker3_space_pan_clear_all_signals_and_legacy_incremental_move` |
| D04 | `SelectionManager.setSelection` 唯一写入入口，一次框选仅发一次 `selectionChanged` | `test_d04_box_select_emits_single_selection_signal` |
| D05 | `ColorPickerButton` 启用 `ColorDialog(..., enableAlpha=True)` 与浮点 RGBA；工作台 `ColorPopover` 棋盘底预览、未改确定保留原 Alpha、取消零提交 | `test_d05_color_picker_enables_alpha_and_preserves_original`、`test_workbench_uses_real_document_vispy_stack_and_svg` |
| D06 | `updatePrimitive(style=...)` 同步模型与 Visual；未知字段抛 `ValueError` | `test_d06_update_primitive_style_syncs_model_and_visual` |
| D07 | `setCreateHandles` 为临时编辑辅助层开关，不生成孤立点；修正 `ConfigPanel._onHandlesChanged` 枚举整数比较并双向同步 | `test_d07_create_handles_does_not_spawn_extra_primitives`、`test_d07_config_panel_handles_checkbox_sync` |
| D08 | 图层 `visible`/`locked` 统一过滤点选、框选、程序化选择与移动 | `test_d08_box_select_skips_locked_layer`、`test_d08_locked_and_hidden_layer_filter_everything` |
| D09 | 空心形状内部不命中；方向框选（左→右 `contain`、右→左 `intersect`）精确复核 | `test_d09_hollow_rect_and_diagonal_bbox_miss`、`test_d09_exact_hit_hollow_rect_concave_poly_and_direction_box` |
| D10 | 容差、高亮外扩、手柄直径、多边形闭合半径均按逻辑像素换算 | `test_d10_polygon_close_threshold_uses_logical_pixels` |
| D11 | `addPrimitive`/`removePrimitives`/`clearAll` 统一按实际增删 ID 逐一发 `primitiveAdded`/`primitiveRemoved` | `test_d11_interactive_create_and_remove_emit_widget_signals`、`test_blocker3_space_pan_clear_all_signals_and_legacy_incremental_move` |
| D12 | `handleMouseRelease` 始终先更新释放点坐标；拒绝退化形状且不入栈 | `test_d12_rect_press_release_without_move_creates_rect` |
| 阻塞项 1（工作台真实架构） | 删除 `_WorkbenchObject` 与 `_undo_stack`；演示场景/站点/路径/relations/底图全在 `wb.document` 与 Vispy 画布中 | `test_workbench_uses_real_document_vispy_stack_and_svg` |
| 阻塞项 2（§7.3 真实流程与 5 类冲突） | `ExtensionRegistry` 接入 `InteractiveDrawingCanvas`/`InteractionManager`；路径工具真实捕捉 A → `2500 mm / 0°` 约束 → 捕捉 B → 写入 `relations` → 一次撤销；5 类冲突全部经真实流程验证 | `test_blocker2_real_editor_section_7_3_end_to_end`、`test_blocker2_real_editor_conflicts_tab_cycle_and_calibration` |
| 阻塞项 3（大点漏检/属性撤销/空格平移） | `SelectionManager` 粗筛计入每个图元自身点径/marker/半线宽；工作台滑块释放提交一步、无变化不入栈；支持空格临时平移保留草稿 | `test_blocker3_large_point_marker_and_thick_line_pick`、`test_blocker3_workbench_property_undo_noop_and_slider_single_step`、`test_blocker3_space_pan_clear_all_signals_and_legacy_incremental_move` |
| 阻塞项 4（对象树/交互记录/导出/文档） | 右侧增加对象列表（可定位隐藏/锁定对象，画布仍不命中隐藏对象）；可折叠「交互记录」可复制；子包完整导出与 rst 指南更新 | `test_blocker4_object_tree_log_and_subpackage_exports` |
| 阻塞项 5（真实 GL 基准/生命周期/三宿主） | `active_drawing_canvas_count()` 30 次开关严格归零；3 个宿主（`DrawingView`、`InteractiveDrawingWidget`、`tests/drawing_app.py`）均完成真实绘制/选择/移动/撤销回归 | `test_workbench_lifecycle_30_cycles_returns_to_baseline`、`test_blocker5_three_hosts_real_edit_roundtrip` |

## 3. 性能实测（真实数据，含未达标项说明）

环境：`Python 3.11.9` · `NumPy 2.4.6` · `Windows-10-10.0.26300-SP0` · `Intel64 Family 6 Model 154 Stepping 3, GenuineIntel`。
脚本：`scripts/benchmark_drawingview.py`。

| 场景 | 基线 P95（§2.4） | 实测中位数 | 实测 P95 | 实测最大 | 对比目标 |
|---|---:|---:|---:|---:|---|
| 100 线段空白拾取（120 次） | 0.23 ms | 0.009 ms | 0.010 ms | 0.011 ms | 达标 |
| 1,000 线段空白拾取（120 次） | 2.39 ms | 0.011 ms | 0.013 ms | 0.015 ms | 达标 |
| 10,000 线段空白拾取（120 次） | 23.69 ms | 0.033 ms | 0.037 ms | 0.045 ms | **达标（≤ 5 ms）** |
| 1,000 密集重叠线段拾取（120 次） | — | 2.334 ms | 2.903 ms | 4.085 ms | 参考 |
| 1,000 混合对象拖动 20 个，**端到端原生 GL 拖动预览 + `canvas.render()`**（预热 5，采样 25） | — | **489.87 ms** | **502.36 ms** | **506.62 ms** | **未达标（目标 ≤ 33 ms）** |

**端到端 GL 拖动未达标原因分析**：
1. 当前每个矩形/线段分别创建独立 Vispy Visual（500 矩形 × 2 + 500 线段 = 1,500 个独立 SceneGraph 节点），每次帧渲染均遍历全部节点并下发独立 OpenGL draw call，Vispy Python 场景图遍历开销主导了帧耗时；
2. 测量调用了 `canvas.render()`，额外包含同步 `glReadPixels` 回读开销。
**后续优化建议**：在后续迭代中引入按图层/同样式合批渲染（`Line(connect='segments')`、合批三角形网格矩形，维护「对象 ID → 批次切片」映射），可将 1,500 次 draw call 降为 <10 次。

## 4. 原生 Windows 渲染、缩放、兼容性与测试汇总

- **原生窗口缩放与主题脚本**（`scripts/verify_drawingview_native.py`）：
  - `SCALE_100%` / `SCALE_125%` / `SCALE_150%` / `SCALE_200%`：真实 OpenGL `DrawingView` 中 `worldToScreen`/`screenToWorld` 往返误差均为 `(0.00e+00, 0.00e+00)`，点选拾取 `pick=OK`。
  - `THEME_OK`：`DrawingViewWorkbench` 浅色 GL 背景 `(0.961, 0.961, 0.961)` / 面板 `#ffffff`，深色 GL 背景 `(0.125, 0.125, 0.125)` / 面板 `#25272c`，无白底残留。
- **公开 API 校验**：`scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json` 通过（顶层 619 项一致、身份一致 27 项、`{'numpy': False, 'vispy': False, 'open3d': False, 'PIL': False}`）。
- **元数据与文档校验**：`scripts/m17_devtools.py validate` 与 `docs-check` 均 `ok: true`、`errors: []`、`brokenLinkCount: 0`、`idempotent: true`。
- **自动化测试**：
  - `test_drawingview_baseline` + `phase_b` + `phase_c` + `phase_d` + `phase_f` + `phase_g`：39/39 通过。
  - `test_drawingview_phase_e` + `test_drawingview_rework`：11/11 通过（含 30 次生命周期 `active_drawing_canvas_count()` 严格归零）。
  - `test_m9_doc_gaps`：15/15 通过；`test_m1_stability` ConfigPanel 主题测试通过。
  - 基线全量发现回归（507 项，`skipped=1`）：2 项既有独立脚本导入错误（`test_tool_panel`、`test_tool_panel_with_text`，基线 `0f1d7ac` 即存在，未改动无关模块）及 3 项同进程模块污染断言（`test_m12_widgets`、`test_m16_ai`、`test_m17_dev` 单独进程复跑 3/3 通过）。

## 5. 已知限制与待人工验收项

- **1,000+ 对象端到端 GL 拖动帧率**：当前未达 33 ms（实测 P95 = 502.36 ms），需后续做图层级合批渲染优化。
- **待人工多屏/实机确认**：真实多显示器异构 DPI（100%/125%/150%/200%）拖拽手感、真实桌面 Mica 效果、客户现场真实 AGV 地图格式适配器与发布审批流程。
- **首版边界**：持续参数化 CAD 求解、DWG/DXF 往返与车辆调度下发不在本次范围。
