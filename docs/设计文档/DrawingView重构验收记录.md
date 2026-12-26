# DrawingView 二维绘图重构验收记录

2026-12-27 · 分支 `task/drawingview-refactor` · 基线 `0f1d7ac`

本文档记录 `DrawingView二维绘图重构计划与架构设计.md` 阶段 A–G 的实现提交、D01–D12 修复对照、性能实测、原生窗口与兼容性验证结果，以及仍需人工确认的项。

## 1. 阶段提交清单

| 阶段 | 提交 | 主要内容 |
|---|---|---|
| A · 固化基线 | `83fac74` | 新增 `tests/_drawing_helpers.py`、`tests/test_drawingview_baseline.py`，固化 D01–D12 复现与双站点合成夹具 |
| B · 矩形完整链路 | `6178a77` | 新增 `color_utils.py`、`document.py`、`geometry.py`；打通文档/会话/缓存/撤销重做与统一提交链路；修复 D03、D05、D06、D07、D11、D12；修正 `CoordinateSystem.worldToScreen` 与 `screenToWorld` 互逆 |
| C · 选择与绘制 | `492867e` | 升级 `selection_manager.py`（向量化 NumPy bbox 粗筛 + 精测 + 单一选择信号 + 逻辑像素容差）、`interaction_manager.py`（完整手势状态机、分层 Esc、修饰键、方向框选、手柄拖动、双击去重）；修复 D01–D04、D07–D10；将 `test_drawingview_baseline.py` 切换为目标行为断言 |
| D · 样式与宿主 | `7bd3dad` | 新增 `extensions.py`（§7.2 六类扩展协议与异类多选公共样式汇总）；补齐 `removeLayer`/`clearAll` 隐藏对象清理、原子版本化快照加载、§7.3 最小组合试验 |
| E · 稳定发布 | `ffb951f` | 新增 `workbench.py`（按 `prototype-v1` 构建的原生 Fluent 工作台、棋盘取色、图层可见/锁定、引用删除保护、SVG 导出、深浅主题与幂等 `shutdown`）；注册 Gallery 入口 `drawing-view-workbench`；新增 `scripts/benchmark_drawingview.py`；修正 `docs/source/components/drawing_view.rst` 错误导入 |
| F · 工程扩展 | `fb7ce11` | 新增 `engineering.py`（单位转换、精确尺寸/极坐标解析、正交约束、端点/中点/圆心/交点/网格捕捉、单次定长定角冲突校验、关联尺寸标注） |
| G · 地图扩展 | `a7b586e` | 新增 `map_extension.py`（§7.1 旋转与半像素偏移底图配准、站点/路径/区域建模、站点优先捕捉、重复路径阻止、站点移动联动更新一步撤销、引用删除保护与级联删除一步撤销、底图替换核对方案、未知扩展属性往返保留） |

## 2. D01–D12 修复对照

| 编号 | 修复要点 | 回归测试 |
|---|---|---|
| D01 | `DrawingView` 默认激活「选择」工具（`MOVE`），提供 `legacy_defaults=True` 兼容选项；显式 `InteractionMode.DEFAULT` 保持平移 | `test_d01_mode_semantics_and_toolbar_default_select` |
| D02 | 归一化修饰键；Shift 追加、Ctrl 切换（同时按优先 Ctrl）；空白修饰点击保持原选择；框选按方向与修饰键计算并/对称差 | `test_d02_ctrl_multiselect_works`、`test_d02_ctrl_shift_modifiers_and_ctrl_precedence` |
| D03 | 拖动仅发 `dragPreviewMoved` 预览，不写模型；Esc 恢复快照并保持原选择，释放才一次性提交 | `test_d03_drag_cancel_emits_no_committed_move` |
| D04 | `SelectionManager.setSelection` 为唯一写入入口，一次框选仅发一次 `selectionChanged` | `test_d04_box_select_emits_single_selection_signal` |
| D05 | `ColorPickerButton` 启用 `ColorDialog(..., enableAlpha=True)`、棋盘底预览与浮点 RGBA；未改确定保留原 Alpha，取消零提交；工作台 `ColorPopover` 同规 | `test_d05_color_picker_enables_alpha_and_preserves_original`、`test_d05_color_picker_button_preserves_alpha_and_cancels_cleanly`、`test_workbench_demo_color_popover_delete_protection_and_svg` |
| D06 | `updatePrimitive(style=...)` 经 `style_to_visual_kwargs` 同步模型与 Visual；未知字段/非法值抛出 `ValueError` | `test_d06_update_primitive_style_syncs_model_and_visual` |
| D07 | `setCreateHandles` 改为临时编辑辅助层开关，不再生成孤立 `PointData`；修正 `ConfigPanel._onHandlesChanged` 枚举整数比较并双向同步；`CircleData.radius` 统一规整为二元组 | `test_d07_create_handles_does_not_spawn_extra_primitives`、`test_d07_config_panel_handles_checkbox_sync` |
| D08 | 图层 `visible`/`locked` 统一过滤点选、框选、程序化选择、移动与修剪 | `test_d08_box_select_skips_locked_layer`、`test_d08_locked_and_hidden_layer_filter_everything` |
| D09 | 空心形状内部不命中；框选区分左→右 `contain` 与右→左 `intersect`，对粗筛结果执行线段/多边形精确复核 | `test_d09_hollow_rect_and_diagonal_bbox_miss`、`test_d09_exact_hit_hollow_rect_concave_poly_and_direction_box` |
| D10 | 拾取容差（5 px）、高亮外扩（3 px）、手柄直径（8 px）、多边形闭合半径（6 px）全部按逻辑像素换算 | `test_d10_polygon_close_threshold_uses_logical_pixels` |
| D11 | `canvas.addPrimitive`/`removePrimitives` 统一发出 `primitiveAdded`/`primitiveRemoved`，Widget 仅转发一次 | `test_d11_interactive_create_and_remove_emit_widget_signals`、`test_rectangle_full_lifecycle_d03_d06_d07_d11_d12` |
| D12 | `handleMouseRelease` 始终先更新释放点 `_current_pos` 再结束拖动建形；拒绝退化形状且不产生空历史 | `test_d12_rect_press_release_without_move_creates_rect` |

## 3. 性能实测（CPU 拾取与拖动预览）

环境：`Python 3.11.9` · `NumPy 2.4.6` · `Windows-10-10.0.26300-SP0` · `Intel64 Family 6 Model 154 Stepping 3, GenuineIntel`。
脚本：`scripts/benchmark_drawingview.py`（预热 10 次，采样 120 次，`scale_factor=0.05`）。

| 场景 | 基线 P95（§2.4） | 重构后中位数 | 重构后 P95 | 重构后最大 |
|---|---:|---:|---:|---:|
| 100 线段空白拾取 | 0.23 ms | 0.008 ms | 0.009 ms | 0.012 ms |
| 1,000 线段空白拾取 | 2.39 ms | 0.010 ms | 0.012 ms | 0.056 ms |
| 10,000 线段空白拾取 | 23.69 ms | 0.030 ms | 0.035 ms | 0.074 ms |
| 1,000 密集重叠线段拾取 | — | 2.456 ms | 2.865 ms | 3.195 ms |
| 1,000 混合对象中拖动 20 个（CPU 预览计算） | — | 0.415 ms | 0.527 ms | 0.646 ms |

## 4. 原生窗口、兼容性与测试结果

- **原生 Windows OpenGL / 主题检查**：
  - `DrawingView` 真实窗口 `1080×660`：`worldToScreen`/`screenToWorld` 往返误差 `< 1e-4`；深色模式 `bgcolor.rgba = (0.1255, 0.1255, 0.1255, 1.0)`。
  - `DrawingViewWorkbench` 真实窗口 `1280×760`：浅色模式像素 `(300,300)` 为 `#ffffff`，深色模式为 `#20242c`（无白底残留）。
- **公开 API 校验**（`scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json`）：通过；顶层 619 项一致、身份校验 27 项通过、基础导入预热 `{'numpy': False, 'vispy': False, 'open3d': False, 'PIL': False}`。
- **元数据与文档校验**（`scripts/m17_devtools.py validate` / `docs-check`）：全部 `ok: true`、`errors: []`、`brokenLinkCount: 0`、`idempotent: true`。
- **专项测试**：
  - `test_drawingview_baseline` + `test_drawingview_phase_b` + `test_drawingview_phase_c`：27/27 通过。
  - `test_drawingview_phase_d`：5/5 通过。
  - `test_drawingview_phase_e`：4/4 通过（含 30 次工作台开关生命周期）。
  - `test_drawingview_phase_f`：4/4 通过。
  - `test_drawingview_phase_g`：3/3 通过。
  - `test_m1_stability.TestM1Stability.test_p1_04_drawing_view_config_panel_theme`：通过。
  - `test_m9_doc_gaps`：15/15 通过。
- **全量回归**（`unittest discover -s tests -p "test_*.py"`）：共运行 507 项（`skipped=1`），其中 5 项失败/错误均为既有环境或同进程隔离原因：
  - `test_tool_panel`、`test_tool_panel_with_text`：仓库既有独立 GUI 脚本，从顶层 `qfluentwidgets` 导入未导出的 `ToolPanel`（本次未改动 `qfluentwidgets/__init__.py` 与 `tool_panel`）。
  - `test_m12_widgets.test_no_vispy_loaded`、`test_m16_ai.test_explicit_import_and_no_webengine_or_global_export`、`test_m17_dev.test_designer_pilot_plugins_lightweight_and_ui_loadable`：同进程中前序测试已导入 `vispy`/`QtWebEngineWidgets`；单独进程复跑 3/3 全部通过。

## 5. 已知限制与需人工验收项

- **Gallery 工作台画布渲染**：`DrawingViewWorkbench` 当前使用高 DPI `QPainter` 交互画布配合 `DrawingDocument`/Undo-Redo 模型渲染「一号仓库布局」（确保文字、虚线、标尺、圆弧在深浅主题与离屏环境均清晰无伪影），并保留延迟创建的 `InteractiveDrawingWidget` 兼容句柄；经典 `DrawingView` 与 `InteractiveDrawingWidget` 仍直接基于 Vispy OpenGL 渲染。
- **待人工实机确认**：多屏异构 DPI（100% / 125% / 150% / 200%）缩放拖拽手感、真实桌面 Mica/毛玻璃效果、真实客户 AGV 地图格式适配器与业务发布校验。
- **首版边界**：持续参数化 CAD 约束求解、DWG/DXF 往返与车辆调度下发不在本次范围。
