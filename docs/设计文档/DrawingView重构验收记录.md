# DrawingView 二维绘图重构验收记录

2026-12-27 · 分支 `task/drawingview-refactor` · 基线 `0f1d7ac`

本文档记录 `DrawingView二维绘图重构计划与架构设计.md` 阶段 A–G 与审查轮次 1–3 的真实提交、缺陷对照、性能实测（合批前 vs 合批后端到端 GL 拖动渲染）、原生窗口/主题/缩放/生命周期验证与已知限制。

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
| 基准与文档补齐 | `c8e22db` | 升级 `scripts/benchmark_drawingview.py` 为真实端到端 GL 拖动+渲染测量；新增 `scripts/verify_drawingview_native.py`；更新 `drawing_view.rst`/`drawing_widget.rst`/`vispy_drawing.rst` 与本验收记录 |
| 返工轮次 2 | `e681fa2` | 修复 2D painter's order（统一关闭深度测试并显式分层 `order`）；修复 Vispy `SceneCanvas(keys=None)` 默认 `escape→close` 并保持 Esc 严格单层消费；新增 `batch_renderer.py`（`Mesh` + `Line(connect='segments')` + `Markers` + 选中高亮合批 + 切片级局部预览更新）；左工具栏垂直图标+文字按钮、点阵网格、货架交叉线/门弧/柱子、深色底板 `#20242c`、白底青环站点、精确矩形锚定光标/视口中心、单键快捷键与 `Delete`/`Ctrl+Z/Y` 分发、冲突按钮双路径反馈；新增 `tests/test_drawingview_round2.py` |
| 验收记录更新（轮次 2） | `61d7982` | 更新轮次 2 实测性能（合批后 P95 达标 ≤ 33 ms）、原生 GL/像素/Esc/DPI 验证结果与提交清单 |
| 返工轮次 3（收口） | `69231dd` | 重写 `batch_renderer.py` 为按实体顺序分段的有序批次（填充与带斜接限制的屏幕像素宽度线带合并进单 `Mesh` run，`ImageEntry` 通过 `register_external` 纳入同层 order，严格保障跨类型/线宽/半透明叠放顺序与拾取一致）；恢复 `MarkersData.symbol`（含 `'d'→'diamond'` 等别名映射）；落地 `float64` 局部渲染原点（`setRenderOrigin`/`setWorldViewRect`，≥1e4 自动偏移并在上传 float32 前扣减，同步 `CoordinateSystem`/选择高亮/预览/手柄）；绑定 `canvas.events.draw` 与 `camera.transform.events.changed` 自动同步线带宽度并在 `shutdown()` 断开；在 `test_drawingview_round2.py` 新增 3 类原生 GL 像素与精度回归 |
| 验收记录更新（轮次 3） | 本次提交 | 更新轮次 3 实测性能、原生 GL/像素/符号/局部原点结果与提交清单 |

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
| 轮次 2 · A（2D 深度遮挡与深色底板） | `apply_2d_painter_gl_state` 统一 `depth_test=False`、`depth_mask=False` 并按图层 `zorder`/对象顺序/覆盖层 `order` 排序；深色底图 `bm_walls` 改为 `#20242c` | `test_blocker_a_native_gl_painter_order_and_dark_floor`、`verify_drawingview_native.py` |
| 轮次 2 · B（Esc 关闭画布与双层消费） | `VispyCanvas2D` 传入 `keys=None` 移除 `escape→close`/`F11`；`eventFilter` 仅消费一次 `handleEscape()`；`FocusOut` 保留 `draw_multi` 草稿 | `test_blocker_b_esc_single_layer_keeps_canvas_visible_on_three_widgets` |
| 轮次 2 · C（1,000 对象合批渲染） | 新增 `batch_renderer.py`（每层 1 `Mesh` 填充 + 按线宽分组 `Line(connect='segments')` + 1 `Markers`）与合批选中高亮；拖动 20 对象仅切片原地更新 | `test_blocker_c_batched_1000_objects_node_count_and_slice_cancel`、`scripts/benchmark_drawingview.py` |
| 轮次 2 · D（工作台 UI 与原型还原） | 垂直图标+文字 `_ToolRailButton`（64×52 px）、被动 overlay 点阵网格/货架交叉线/门弧/柱子、白底青环站点、精确矩形锚定光标/视口中心、快捷键 `V/H/P/L/B/R/O/G/S/A` 与 `Ctrl+Z/Y`/`Delete` | `test_blocker_e_workbench_conflict_buttons_and_rect_anchor`、`test_blocker_e_workbench_qtest_flows` |
| 轮次 2 · E（QTest 真实事件与 GL 像素测试） | 真实鼠标点击/Shift/Ctrl/拖动/Esc 回滚/框选/矩形创建/冲突双按钮/持续定长拖拽阻止/原生 GL 像素与颜色计数 | `tests/test_drawingview_round2.py` |
| 轮次 3 · 1（跨类型/线宽/半透明/Image 层内顺序） | 有序 run 分段合批：连续矢量（填充+屏幕像素线带）合并单 `Mesh` run，保证三角形索引顺序等于文档实体顺序；`ImageEntry` 通过 `register_external` 按序插入；`canvas.events.draw` 与 `camera.transform.events.changed` 同步缩放线宽 | `test_round3_interleaved_painter_order_markers_symbol_and_local_origin` |
| 轮次 3 · 2（`MarkersData.symbol` 恢复） | `normalize_marker_symbol` 兼容 `'o'/'s'/'^'/'d'→'diamond'` 等；按 `(symbol, edge_width)` 合并连续 marker run | `test_round3_interleaved_painter_order_markers_symbol_and_local_origin` |
| 轮次 3 · 3（`float64` 局部渲染原点） | `CoordinateSystem`/`Batched2DRenderer`/`SelectionManager`/预览与手柄统一扣除 float64 `origin` 后上传 float32；`setWorldViewRect` 在 ≥1e4 自动取局部原点并同步偏移 `camera.rect`；文档、提交、拾取保持 float64 | `test_round3_interleaved_painter_order_markers_symbol_and_local_origin` |

## 3. 性能实测（真实数据）

环境：`Python 3.11.9` · `NumPy 2.4.6` · `Windows-10-10.0.26300-SP0` · `Intel64 Family 6 Model 154 Stepping 3, GenuineIntel`。
脚本：`scripts/benchmark_drawingview.py`（未合批取自轮次 1 提交 `c8e22db`，本次为轮次 3 有序合批 `69231dd` 实测）。

| 场景 | 历史/未合批 P95 | 本次实测中位数 | 本次实测 P95 | 本次实测最大 | 对比目标 |
|---|---:|---:|---:|---:|---|
| 100 线段空白拾取（120 次） | 0.23 ms（§2.4 基线） | 0.008 ms | 0.009 ms | 0.009 ms | 达标 |
| 1,000 线段空白拾取（120 次） | 2.39 ms（§2.4 基线） | 0.011 ms | 0.015 ms | 0.019 ms | 达标 |
| 10,000 线段空白拾取（120 次） | 23.69 ms（§2.4 基线） | 0.037 ms | 0.048 ms | 0.075 ms | **达标（≤ 5 ms）** |
| 1,000 密集重叠线段拾取（120 次） | 2.903 ms（轮次 1） | 2.366 ms | 2.787 ms | 3.558 ms | 参考 |
| 1,000 混合对象拖动 20 个 `[preview_only]` | — | 2.26 ms | 2.69 ms | 3.89 ms | CPU+切片上传 |
| 1,000 混合对象拖动 20 个 `[preview_plus_draw]`（`_draw_scene()`） | — | **9.61 ms** | **10.85 ms** | **11.72 ms** | **达标（≤ 33 ms）** |
| 1,000 混合对象拖动 20 个 `[preview_plus_render]`（含同步 `glReadPixels`） | 502.36 ms（未合批） | **13.46 ms** | **16.57 ms** | **19.46 ms** | **达标（≤ 33 ms，提速约 30×）** |

## 4. 原生 Windows 渲染、缩放、兼容性与测试汇总

- **原生窗口缩放、像素、Esc 与主题脚本**（`scripts/verify_drawingview_native.py`）：
  - `OVERLAP_OK: red_px=19481 blue_px=109240`（内部小红矩形完整覆盖外侧大蓝矩形，painter's order 正确）。
  - `ESC_IW_OK: canvas remained visible and consumed 1 layer per press`。
  - `SCALE_100%` / `SCALE_125%` / `SCALE_150%` / `SCALE_200%`：真实 OpenGL `DrawingView` 中 `worldToScreen`/`screenToWorld` 往返误差均为 `(0.00e+00, 0.00e+00)`，点选拾取 `pick=OK`。
  - `WB_OK: light_colors=38 dark_colors=38 dark_floor_rgb=[32, 36, 43] esc_visible=True`（浅色与深色模式 21 个演示实体全部可见，路径线与区域边框锐利，深色底板无灰白洗色，Esc 后画布保持可见）。
- **公开 API 校验**：`scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json` 通过（0 errors）。
- **元数据与文档校验**：`scripts/m17_devtools.py validate` 与 `docs-check` 均 `ok: true`、`errors: []`、`warnings: []`、`brokenLinkCount: 0`、`idempotent: true`（53 files checked）。
- **自动化测试**：
  - Offscreen 综合回归（`test_drawingview_baseline`、`phase_b`、`phase_c`、`phase_d`、`phase_e`、`phase_f`、`phase_g`、`rework`、`test_drawing_view`、`test_new_interaction`、`test_m1_stability`、`test_m9_doc_gaps`）：**82/82 通过**（26.403s）。
  - 原生 Windows OpenGL + QTest 回归（`tests/test_drawingview_round2.py`）：**7/7 通过**（40.012s；含跨类型/线宽/半透明/marker/Image 同层顺序、`MarkersData.symbol` 4 种符号形状区分、`1e6` 局部渲染原点渲染/拾取/拖动精度、三宿主 Esc、1,000 对象合批场景树节点数与取消回滚、真实 QTest 拖动与冲突 3、工作台冲突双按钮与精确矩形锚定、工作台点击/Shift/Ctrl/拖动 Esc 回滚/快捷键/方向框选/删除引用保护/重置、原生 GL painter's order 与深色底板像素断言）。
  - 基线全量发现回归（507 项，`skipped=1`）：2 项既有独立脚本导入错误（`test_tool_panel`、`test_tool_panel_with_text`，基线 `0f1d7ac` 即存在，未改动无关模块）及 3 项同进程模块污染断言（`test_m12_widgets`、`test_m16_ai`、`test_m17_dev` 单独进程复跑 3/3 通过）。

## 5. 已知限制与待人工验收项

- **待人工多屏/实机确认**：真实多显示器异构 DPI（100%/125%/150%/200%）拖拽手感、真实桌面 Mica 效果、客户现场真实 AGV 地图格式适配器与发布审批流程。
- **已知轻量警告**：原生测试退出时 Vispy Qt 后端打印 `QMouseEvent.pos()` 弃用警告与退出期 `gc: 30 uncollectable objects`，不影响功能与运行期生命周期归零。
- **首版边界**：持续参数化 CAD 求解、DWG/DXF 往返与车辆调度下发不在本次范围。

## 6. 合并后复审与修复

本轮以 `PySide6` 的 `89cffad` 为基线。在独立窗口和完整的 Liber Gallery 中分别验证了旧版 `DrawingView`、新工作台 `DrawingViewWorkbench`。两者保留各自的导入方式和工具栏，共用交互画布与文档。数据修复合并于 `3e41eaf`，界面及 Gallery 修复合并于 `d7ed491`。

| 场景 | 复现的问题 | 修复后的验收结果 |
|---|---|---|
| 旧版及 Gallery | Gallery 拦截 Esc，工具栏与画布状态可能不同步 | 关闭取色器、取消草稿、退出绘制、清空选择各消耗一次 Esc。无本地操作时，Gallery 可清空搜索。旧版双矩形多选、取消移动、框选删除及撤销均通过 |
| 工作台布局 | 首次打开地图被截断，切换精确输入栏后比例变化，浮动缩放栏遮住充电区 | 测试了 1440×900 和 1280×800，首屏等比例显示仓库并为缩放栏预留空间。工具和属性可滚动，手动缩放后调整窗口保留中心和比例 |
| 样式和选择 | 多选调透明度覆盖原色，键盘调节只更新显示 | 各对象保留原色，一次操作可整体撤销。取色器原样确认不写历史，选中可编辑矩形时显示八个手柄 |
| 图层和历史 | 新图元落入面板外的默认层，撤销后仍可能命中旧位置，重载后导出读取旧文档 | 普通绘制和精确矩形写入功能区域层。隐藏或锁定时禁止交互创建，失败时保留原因。撤销和重做同步拾取索引，快照重载保留文档对象身份 |
| 站点和路径 | 拖动路径可脱离站点，双站点移动要撤销两次 | 绑定路径跟随站点，批量移动只占一步历史。固定长度冲突或关联路径锁定时拒绝提交。删除路径清理关系，级联删除受锁定保护 |
| SVG | 漏掉点、标记、贝塞尔曲线、圆弧，画面外的图元被裁切 | 导出可见矢量图元并按内容扩展范围，保留描边、填充和透明度。栅格底图、网格、标尺与选中高亮不参与导出 |

### 验证范围

- 绘图与 Gallery 离屏回归 120 项通过，Windows 原生 Qt / OpenGL 回归 36 项通过。两组包含相同的 3 项 Esc 用例，合计 153 个不同用例。公开 API 兼容清单校验通过。
- [跨模块测试](../../tests/test_drawingview_gallery_integration.py) 覆盖实际窗口内的视图比例和遮挡、鼠标绘制、锁层拒绝与反馈、快照重载和 SVG 一致性。独立测试还验证了浅深色下的缩放坐标拾取。
- 本次只复测绘图相关功能和 Gallery 导航、宿主、示例与文档检查。第 5 节的多显示器实机验证和退出期警告仍保留。

### 实测截图

[旧版双选](assets/drawing-view/review-legacy.png) · [工作台浅色 1440×900](assets/drawing-view/review-gallery-light.png) · [工作台深色 1280×800](assets/drawing-view/review-gallery-dark.png)

## 7. 功能区域绘制、空白画布与功能/性能优化（2026-12-27）

基线：`b2e78bbe332ae277745cbd0d73fd1374463549cb`（`PySide6` HEAD） · 工作分支：`task/drawingview-workbench-zones`

### 7.1 提交清单

| 阶段 | 提交 | 主要内容 |
|---|---|---|
| 功能实现 | `e63d9df` | `InteractionManager.setPrimitiveInitializer` 创建前语义注入钩子；`DrawingViewWorkbench` 新增左侧「功能区域」专用绘制工具（快捷键 `Z`，自定义虚线圆角锚点图标）、上下文栏（矩形/多边形切换 + 功能区/备货区/库位/复核区/充电区预设 + 精确尺寸创建）、`blank=True` / `new_blank_scene()` / 顶栏「空白」按钮、`load_demo_basemap_only()` / 图层栏「示例底图」、属性面板对象重命名（`nameEdit`）、空态引导、真实底图存在性门控（消除空白画布覆盖层/SVG 示例残留）、全部区域中心标签（含多边形质心）；Gallery 新增 `drawing-view-workbench-blank` |
| 性能优化与缺陷修复 | `0e019df` | 移除 `PrimitiveGroup.removePrimitive` 冗余全量 `StyleData.copy()` 并新增 `removePrimitives` O(N) 批删；`Layer.setVisible` 对合批图层走 O(1) `batch.visible` 且保留单图元自身 `visible` 状态；`Batched2DRenderer` 新增 `remove_entities`、`batch_update_entities(..., style_only=True)`（跳过重新三角剖分，单次 GPU 上传）及 `set_layer_meta` 短路；`drawing_canvas` 批量删除/撤销重做/样式更新统一走 `batch_build` 与单次 GPU 上传；`workbench` 点阵网格 `QPixmap` + `drawPoints` 缓存并跳过空闲 hover 全覆盖层重绘；修复 `clearAll()` 后残留未命名默认空层与空白画布首图元创建后切换工具栏触发自动缩放跳变两项真实缺陷 |
| 测试与基准 | `1fb436c` | 新增 `tests/test_drawingview_zones_and_blank.py`（6 项端到端与性能回归）；扩展 `scripts/benchmark_drawingview.py` 增加大图层与工作台操作基准；修复 `test_drawingview_round2.py` 在 150% DPR 下的帧缓冲采样坐标缩放；加宽 150% DPR 下略紧的 `QComboBox`（`unitCombo` / `zonePresetCombo` / `engUnitCombo`） |
| 文档与验收 | 本次提交 | 更新 `drawing_view.rst`、`drawing_widget.rst`、`vispy_drawing.rst` 与本节验收记录 |

### 7.2 功能侧审计清单

| 维度 | 问题与证据 | 处理 |
|---|---|---|
| 功能区域入口 | `workbench.py` 左侧工具栏仅有普通基础图形与站点/路径，无「功能区域」专用按钮；普通矩形虽落入 `zones` 层但用户无法感知 | **已修复**（`e63d9df`）：新增「功能区域(Z)」独立按钮与上下文选项栏（矩形/多边形 + 5 类预设 + 精确宽高创建），走真实 `DrawingDocument` 与单步撤销 |
| 空白画布流程 | 仅有 `_load_demo_scene()` 与 `reset_demo_scene()`，无新建空白 API、按钮、Gallery 入口与空态引导 | **已修复**（`e63d9df`）：新增 `DrawingViewWorkbench(blank=True)`、`new_blank_scene()`、顶栏「空白」、图层栏「示例底图」（`load_demo_basemap_only()`）、空画布引导提示与 Gallery `drawing-view-workbench-blank`（默认 `DrawingViewWorkbench()` 与 `drawing-view-workbench` 行为不变） |
| 空白画布底图残留 | `_WorkbenchOverlayWidget` 与 `export_svg_string()` 原先只要 `basemap.visible` 为真就绘制硬编码仓库墙/货架/门弧/柱子 | **已修复**（`e63d9df`）：两者均按 `"bm_walls" in doc.entities` 门控；空白画布导出 SVG 零示例残留 |
| 区域中心标签 | 覆盖层仅对硬编码 `("zone_a", "zone_review", "zone_charge")` 绘制居中名称，新建矩形/多边形区域不显示名称 | **已修复**（`e63d9df`）：对所有 `role=="zone"` 矩形与多边形（质心）渲染画布居中标签与 SVG `<text>` |
| 对象重命名 | 属性面板仅支持 X/Y/W/H 与颜色/透明度，无法修改区域/站点名称 | **已修复**（`e63d9df`）：单选新增 `nameEdit`（一步撤销、空名/无变化跳过、锁定禁用、输入框内按 `Z/R/V` 不切工具） |
| 工具与目标图层提示 | `_TOOL_HINTS` 与工具按钮未说明写入图层；切换至锁定/隐藏目标层工具时仅在画布点击后才报错 | **已修复**（`e63d9df`）：补齐目标图层文案并在 `set_tool()` 时主动弹出锁定/隐藏提示（保留画布写入守卫） |
| 默认空层残留 | `clearAll()` 调用 `LayerManager.clear()` 会自动重建未命名 UUID 默认层，导致 `document.layers` 多出第 5 个空层 | **已修复**（`0e019df`）：`_clear_and_init_semantic_layers()` 清理空默认层，确保仅保留 `stations`/`paths`/`zones`/`basemap` |
| 空白画布首图元跳变 | 空白画布 `_has_user_view=False`，画完首个区域后切换工具引起工具栏显隐 resize，误触发 `_apply_fit_rect()` 放大跳离目标区 | **已修复**（`0e019df`）：空白画布首个用户图元提交后锁定当前视口（`_mark_user_view()`） |
| 下拉框 150% DPR 裁切 | `unitCombo(52)`、`engUnitCombo(56)` 在 150% DPR 下 `"mm"` 右缘轻度裁切 | **已修复**（`1fb436c`）：分别加宽至 `66`/`68`、`zonePresetCombo` 加宽至 `98` |
| 宿主底图导入与配准向导 | 仓库底图（PGM/YAML/PNG 栅格）导入与标定 UI 属于宿主职责 | **建议后续**：底层已具备 `BasemapCalibration` 与 `planBasemapReplacement`，UI 端暂保留「示例底图」占位 |
| Z 序调整 / 对象搜索 / 复制粘贴 / 曲线数值编辑 / SVG 栅格内嵌 | 属于通用绘图增强能力，与本轮核心目标无强阻塞 | **建议后续**：按需分期迭代，避免扩大本轮变更面 |

### 7.3 性能实测（优化前后对比，真实 Windows 原生环境）

环境：`Python 3.11.9` · `NumPy 2.4.6` · `Windows-10-10.0.26300-SP0` · `Intel64 Family 6 Model 154 Stepping 3, GenuineIntel` · 显示器 DPR = `1.5`（150%）。

| 场景 | 基线 / 优化前 (`b2e78bb`) | 优化后 (`0e019df`+) | 变化说明 |
|---|---:|---:|---|
| 100 线段空白拾取（120 次 P95） | 0.010 ms | 0.010 ms | 持平 |
| 1,000 线段空白拾取（120 次 P95） | 0.011 ms | 0.014 ms | 持平 |
| 10,000 线段空白拾取（120 次 P95） | 0.048 ms | **0.036 ms** | **达标（≤ 5 ms）** |
| 1,000 密集重叠线段拾取（120 次 P95） | 2.722 ms | 2.563 ms | 略有下降 |
| 1,000 混合对象拖动 20 个 `[preview_only]` P95 | 5.00 ms | **2.98 ms** | 降低 40% |
| 1,000 混合对象拖动 20 个 `[preview_plus_draw]` P95 | 16.55 ms | **11.12 ms** | **达标（≤ 33 ms）** |
| 1,000 混合对象拖动 20 个 `[preview_plus_render]` P95 | 18.70 ms | **22.54 ms** | **达标（≤ 33 ms）** |
| 逐个 `addPrimitive` 100 对象（非 `batch_build`） | 475.29 ms | 494.40 ms | 仍为 O(n²) 同步重建；大批量请用 `with canvas.batch_build():` |
| `batch_build` 添加 1,000 混合对象 | 185.99 ms | 203.57 ms | 稳定在 ~0.2 s |
| 选择 1,000 对象 | 20.68 ms | 24.71 ms | 稳定 |
| 批量删除 100 对象 | 446.37 ms | **0.90 ms** | **提速 ~496×**（消除 O(n²) `StyleData.copy()` 与逐个重建） |
| 批量删除 200 / 1,000 对象 | 1,874.57 ms（仅 200） | **1.30 ms（200）/ 5.80 ms（1,000）** | **提速 >1,400×** |
| 多选修改 50 个对象颜色（共 1,000 对象） | 2,682.12 ms | **6.45 ms** | **提速 ~416×**（颜色子切片原地更新 + 单次 GPU 上传） |
| 图层隐藏切换（200 / 1,000 对象） | 1,795.52 ms（仅 200） | **0.17 ms（200）/ 0.72 ms（1,000）** | **提速 >10,000×**（O(1) 切换 `batch.visible`） |
| 图层显示切换（200 / 1,000 对象） | 1,799.64 ms（仅 200） | **0.11 ms（200）/ 0.41 ms（1,000）** | **提速 >16,000×** |
| 演示↔空白画布切换 | 10.57 ms / 18.59 ms | **11.70 ms / 22.79 ms** | 瞬时切换 |
| 工作台空闲鼠标移动（hover）P95 | 76.13 ms（每次触发覆盖层重绘） | **0.01 ms** | 空闲 hover 跳过无效覆盖层重绘 |
| 强制覆盖层全量 `overlay.repaint()` 中位数 | 60.75 ms | 45.85 ms | 点阵缓存省去 ~15 ms；但实测隐藏 `overlay` 对真实 QTest 拖拽步耗时无影响（见下表），因此 **overlay 并非真实交互帧耗时的主因** |
| 主题切换（暗 / 亮） | 255.37 ms / 220.70 ms | 232.11 ms / 222.70 ms | 稳定 |
| SVG 导出（1,000 对象，158 KB） | 13.70 ms | 12.77 ms | 稳定 |
| 工作台 10 次创建+销毁生命周期 | 2,815.08 ms | 2,945.79 ms | ~295 ms/次（30 次归零测试通过） |

#### QTest 真实交互步分解（原生 Windows，`DPR=1.5`，`Intel(R) Iris(R) Xe Graphics`，`OpenGL 4.6.0 - Build 32.0.101.6790`）

| 场景 | `move` 中位数 | `processEvents()` 中位数 | 单步总耗时中位数 | `paintGL`/步 |
|---|---:|---:|---:|---:|
| 工作台绘制区域（`overlay` 可见，890×644） | 1.01 ms | 89.75 ms | 91.30 ms | 1.10 |
| 工作台绘制区域（`overlay` 隐藏，890×644） | 1.20 ms | 89.42 ms | 90.46 ms | 1.10 |
| 工作台拖动已有区域（`overlay` 可见，890×644） | 2.16 ms | 96.95 ms | 98.81 ms | 1.10 |
| 对照：普通 `InteractiveDrawingWidget` 绘制矩形（890×644） | 1.14 ms | 90.13 ms | 91.30 ms | 1.10 |
| 对照：普通 `InteractiveDrawingWidget` 绘制矩形（640×480） | 0.79 ms | 90.15 ms | 91.13 ms | 1.10 |

**修正后归因**：`_draw_scene()` 纯绘制 1,000 对象拖动 20 个 P95 仅 `9.97 ms`；而真实 `QTest.mouseMove + processEvents()` 单步耗时在工作台（`overlay` 可见或隐藏、甚至同时隐藏 `xyLabel`）与同尺寸或小尺寸普通 `InteractiveDrawingWidget` 上均为 **`~90–91 ms`**（与像素面积及 `overlay` 无关，`paintGL` 每步均为 `1.10` 次）。因此此前“剩余 ~45 ms 为 `WA_NoSystemBackground` 透明覆盖层叠盖 `QOpenGLWidget` 的软件合成固有开销”及“迁移 `overlay` 即可解决”的结论不准确，已撤回。该 ~90 ms 来自本机 Windows/Intel Iris Xe 上 Qt `QOpenGLWidget` 帧合成/呈现环境开销（更早一次独立测量中普通 IDW 约 45 ms、工作台约 90 ms 呈 ~45 ms 量化阶梯），需在真实独显/多桌面环境进一步人工验证及更细粒度 profiler（如 GPU/DWM trace）定位。

### 7.4 验证矩阵与已知项

- **离屏综合回归**（`test_drawingview_baseline`、`phase_b`–`phase_g`、`rework`、`data_review`、`zones_and_blank`、`test_workbench_layout_and_fit`、`test_gallery_drawing_esc`、`test_gallery_custom_targets`、`test_m1_stability`、`test_m9_doc_gaps`）：**116/116 通过**（45.848s）。
- **`test_m17_dev` 独立进程**：**16/16 通过**（10.597s）。
- **原生 Windows OpenGL 测试**：
  - `test_drawingview_round2`（独立进程，150% DPR）：**7/7 通过**（40.456s）；
  - `test_drawingview_gallery_integration`（独立进程，原生 OpenGL）：**3/3 通过**（5.577s）；
  - `test_drawingview_gallery_integration` + `test_drawingview_zones_and_blank` + `test_gallery_drawing_esc` 同进程：**12/12 通过**（5.983s）；
  - `scripts/verify_drawingview_native.py`：**通过**（`OVERLAP_OK: red_px=44044 blue_px=246120`、`ESC_IW_OK`、`SCALE_100%/125%/150%/200%` 误差 `0.00e+00`、`WB_OK: light_colors=430 dark_colors=412 dark_floor_rgb=[32, 36, 43] esc_visible=True`）。
- **公开 API 与文档/元数据校验**：
  - `scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json`：通过（619 项，exit 0）。
  - `scripts/m17_devtools.py validate` & `docs-check`：`ok: true`、`errors: []`、`warnings: []`、`brokenLinkCount: 0`、`idempotent: true`（53 files checked）。
- **已知限制 / 基线无关问题**：
  - 既有基线 2 项独立脚本导入错误（`test_tool_panel`、`test_tool_panel_with_text`）及 3 项同进程模块污染用例（如 `test_m17_dev` 独立进程通过），与本轮无关且未改动。
  - 本机 Intel Iris Xe / DPR 1.5 环境下，`QTest.mouseMove + processEvents()` 单步耗时在工作台（无论 `overlay` 显隐）与普通 `InteractiveDrawingWidget` 上均为 ~90 ms，归因于 Qt `QOpenGLWidget` 帧合成/显示环境，需在其他 GPU/桌面环境人工复测或以更细 trace 定位（**不再**归因于 `overlay`）。
  - 仍需人工实机确认：多显示器异构 DPI（100%/125%/150%/200%）真实拖拽手感、Mica 效果与宿主真实 AGV 地图格式导入适配器。
  - 退出期 Vispy Qt 后端仍输出既有的 `QMouseEvent.pos()` 弃用警告与 `gc: 21–31 uncollectable objects`（运行期 30 次开关 `active_drawing_canvas_count()` 严格归零）。

### 7.5 审查轮次 1 返工修复（2026-12-27）

| 阻塞项 | 修复要点 | 回归验证 |
|---|---|---|
| 阻塞 1（P0）：Gallery 嵌入视口中「功能区域」按钮不可见 | 将 `_TOOL_SPECS` 调整为 `选择 / 平移 / 功能区域(Z) / 站点(S) / 路径(A) / 矩形(R) / ...` 靠前顺序，按钮高度 `46 px`（保持单列满足 `test_workbench_layout_and_fit` 无重叠断言）；新增底部可点击 `↓ 更多工具` 溢出提示按钮与可见 6 px 滚动条；补齐窄嵌视口空白画布引导文案自动换行 | `test_gallery_zone_button_visible_and_clickable_without_scroll` 在真实 `LiberGalleryWindow`（`drawing-view-workbench` 与 `drawing-view-workbench-blank`）1280×800 / 1440×900 / 1600×1000 / 1920×1080 四个分辨率与独立 1280×760 下均确认 `zone/station/path` 完整可见（1280×800 下 `zone` 位于 `y=103..148`、`vp_h=303/315`、`more_vis=True`），真实鼠标点击 `zone` 按钮拖拽创建「功能区 1」通过 |
| 阻塞 2（P1）：锁定/隐藏层绘制失败仍消耗区域计数 | 将 `_next_zone_name()` 拆分为只读 `_peek_zone_name()` 与提交 `_commit_zone_counter()`；交互绘制仅在 `primitiveAdded` 发射且实体确认创建成功时提交计数，精确输入创建仅在 `addPrimitive` 返回非空 ID 时提交计数，`set_tool` / 场景重置 / `TARGET_LAYER_UNAVAILABLE` 冲突时清空挂起计数 | `test_zone_counter_not_consumed_on_locked_or_hidden_failure`：锁定与隐藏状态下拖拽矩形/精确输入/多边形区域及 `slot` 预设失败后 `_zone_counters == {}`，解锁/显示后首次创建仍为「功能区 1」与「库位 1」 |
| 阻塞 3（P1）：性能结论中 `overlay` 归因不准确 | 在 `scripts/benchmark_drawingview.py` 新增 `bench_qtest_interaction_steps()`（区分 `move_med`、`proc_med`、`tot_med` 与 `paintGL`/步，对比工作台 `overlay` 可见/隐藏、拖动与普通 `InteractiveDrawingWidget`）；修正 7.3/7.4 结论，撤回未证实的 `overlay` 主因说法 | 见 7.3 实测表：`wb_draw_overlay_visible` `91.30 ms`、`wb_draw_overlay_hidden` `90.46 ms`、`idw_draw_rect_890x644` `91.30 ms`、`idw_draw_rect_640x480` `91.13 ms`、`paintGL=1.10`/步 |

返工验证汇总：
- 离屏综合回归（`test_drawingview_baseline`、`phase_b`–`phase_g`、`rework`、`data_review`、`zones_and_blank`、`test_workbench_layout_and_fit`、`test_gallery_drawing_esc`、`test_gallery_custom_targets`、`test_m9_doc_gaps`）：**100/100 通过**（41.488s）。
- `test_m17_dev` 独立进程：**16/16 通过**（10.437s）。
- 原生 Windows OpenGL `test_drawingview_gallery_integration`：**4/4 通过**（11.060s）。
- 原生 Windows OpenGL `test_drawingview_round2`：**7/7 通过**（40.209s）。
- 原生 `scripts/verify_drawingview_native.py`：通过（`VERIFY_EXIT=0`）。
- 公开 API 校验（619 项）：通过（`API_EXIT=0`）。
- `scripts/m17_devtools.py validate` & `docs-check`：`ok: true`、`errors: []`、`brokenLinkCount: 0`、`idempotent: true`（53 files）。

## 8. 交互修复：滚轮同步、右下角重叠、路径自动建站与方向支持（2026-12-27）

基线：`378f63b`（本地 `PySide6` HEAD） · 工作分支：`task/drawingview-interaction-fixes`

### 8.1 提交清单

| 阶段 | 提交 | 主要内容 |
|---|---|---|
| 滚轮缩放与重叠修复 | `fb64ee2` | 修复 `InteractiveDrawingCanvas` 错误连接 `camera.transform.events.changed`（`STTransform` 实为 `.changed`）导致缩放/平移事件静默失效的问题；新增 `cameraChanged` 信号并在 `zoom`/`pan`/`rect`/临时平移/`setRenderOrigin`/resize 变更时去重通知；`DrawingViewWorkbench._on_camera_changed` 轻量同步 `zoomLabelBtn`、光标世界读数与 `overlay.update()`（空闲 hover 仍跳过全量覆盖层重绘）；`InteractiveDrawingWidget` 新增 `show_coord_label` / `setCoordLabelVisible()` / `isCoordLabelVisible()`，工作台默认禁用旧 `coordLabel` 消除右下角重叠；修复 `show_toast()` 首次显示定位与宽度计算并避让 `zoomBar`；点阵缓存 key 细化到 6 位小数并显式包含 `is_dark` |
| 路径自动建站 | `bd86def` | `map_extension.py` 新增 `next_station_name()` 与 `add_path_with_auto_stations()`（单步原子事务创建缺失的起点/终点站 + 路径 + 关系，撤销仅移除本次自动建站并保留既有站点）；`InteractionManager` 支持 `setPathAutoCommitHandler()` / `setAutoStationOnPath()`，首击空白为延迟草稿态（Esc 零残留），支持既有站吸附、混合端点、定长定角自动建终点站、重合拒绝、冲突校验与 `stations`/`paths` 锁定/隐藏守卫；提取 `drawing_canvas._ensure_semantic_layer()` 与 `_commit_auto_station_path()`；覆盖层新增「新起点」虚线预览标记与新版路径提示文案 |
| 路径方向支持 | `f490773` | `map_extension.py` 新增 `PATH_DIRECTION_FORWARD` / `PATH_DIRECTION_REVERSE` / `PATH_DIRECTION_BIDIRECTIONAL` / `PATH_DIRECTIONS` / `PATH_DIRECTION_LABELS`、`validate_path_direction()`、`get_path_direction()`、`set_path_direction()`（同步更新 relation.metadata 与 entity.extensions["map"]，单步撤销，无变化/锁定返回 False，非法值/缺失路径抛 `ValueError`）；重复路径校验改为无向站点对唯一（已有 A→B 再画 B→A 提示修改方向）；`drawing_canvas`/`drawing_widget` 透传 `getPathDirection`/`setPathDirection` 并从子包导出；工作台属性面板单选路径显示「方向」下拉框（锁定禁用、多选/非路径隐藏）、连接信息与对象列表同步方向；提取 `_compute_path_arrow_segments()` 渲染正向/反向/双向双箭头；SVG 导出新增 `<marker id="arrow-start">` 按方向输出 `marker-end` / `marker-start` / 双端标记 |
| 测试与文档 | 本次提交 | 新增 `tests/test_drawingview_interaction_fixes.py`（6 项全面回归）并在 `tests/test_drawingview_gallery_integration.py` 增加原生 Gallery 滚轮同步/无重叠/空白自动建站与方向端到端用例；同步更新 `drawing_view.rst`、`drawing_widget.rst`、`vispy_drawing.rst`、`examples/liber_gallery/custom_items.py` 与本验收记录 |

### 8.2 四项问题根因与验收对照

| 问题 | 根因证据 | 修复结果 |
|---|---|---|
| 1. 滚轮缩放后不刷新导致元素错位 | `drawing_canvas.py` 原先检查 `camera.transform.events.changed`，而 Vispy `STTransform` 仅提供 `.changed`（无 `.events` 属性），且 `PanZoomCamera.events.transform_change` 在 `rect`/`zoom`/`pan` 时不触发；`workbench` 未监听相机变化同步 `overlay` 与 `zoomLabelBtn` | 改连 `camera.transform.changed` 并经 `cameraChanged` 信号轻量刷新 `overlay`、`zoomLabelBtn` 与底部 `X/Y`；实测 `MOVE` 模式 5 次真实 `QWheelEvent` 后 `zoomLabelBtn` `100%→161%`、`overlay` 立即重绘 1 次（对齐标尺/点阵/区域/站点/路径箭头），`PAN` 模式滚轮与临时平移均即时刷新；空闲 hover 仍为 `0` 次重绘 |
| 2. 画布右下角两个区域重合 | `InteractiveDrawingWidget.coordLabel` 在鼠标移动时显示并移至右下角，与工作台浮动 `zoomBar` 重叠；且 `show_toast()` 在 `show()` 前调用 `_position_overlays()` 导致首次提示未避让 `zoomBar` | 工作台传 `show_coord_label=False` 永久禁用旧 `coordLabel`（独立 `InteractiveDrawingWidget` 默认保留兼容）；`show_toast()` 先 `show()` 再定位并对与 `zoomBar` 相交的长提示自动上移避让；1280×800 / 1440×900 / Gallery 嵌入均无重叠 |
| 3. 路径绘制必须连接已有站点 | `InteractionManager._handlePathPress` 在起点/终点未命中 `source=="station"` 时直接报错返回，空白画布无法起笔 | 空白处首击记录延迟草稿（Esc 零残留），次击或定长定角输入自动建站并经 `add_path_with_auto_stations()` 与路径/关系同事务原子提交（一次 Ctrl+Z 同时清理）；已有站点仍优先吸附且保留 B=(3.52,2) vs 2.50m 冲突双选项；`stations`/`paths` 锁定/隐藏拒绝且零半成品；自动站点支持联动移动、重命名与引用删除保护 |
| 4. 不支持正向/反向/双向路径 | 模型虽预留 `direction` 参数，但缺取值校验、更新 API/撤销、属性面板控件、覆盖层箭头差异与 SVG 起点标记，重复判定也仅为有向 | 完整支持 `forward`/`reverse`/`bidirectional`：入口校验、无向站点对判重、单步撤销 API、属性面板下拉框、对象列表标签、覆盖层正向/反向/双向双箭头及 SVG `marker-end`/`marker-start` 双端标记；快照往返与站点移动均保留方向 |

### 8.3 验证结果

- 离屏综合回归（`test_drawingview_baseline`、`phase_b`–`phase_g`、`rework`、`data_review`、`zones_and_blank`、`test_workbench_layout_and_fit`、`test_workbench_color_opacity`、`test_workbench_handles`、`test_workbench_svg_export`、`test_gallery_drawing_esc`、`test_gallery_custom_targets`、`test_m1_stability`、`test_m9_doc_gaps`、`test_drawingview_interaction_fixes` 共 133 项）：132/133 通过（唯一失败为新用例 `test_workbench_direction_ui_arrows_and_svg_markers` 中 `addLine` 后多计一步撤销；修正测试顺序后 `tests.test_drawingview_interaction_fixes` 独立复跑 **6/6 通过**，2.830s）。
- `test_m17_dev` 独立进程：**16/16 通过**（12.910s）。
- 原生 Windows OpenGL `test_drawingview_gallery_integration`：**5/5 通过**（12.295s，新增真实 Gallery 滚轮同步、无 `coordLabel` 重叠、空白画布自动建站绘制与双向路径撤销用例）。
- 原生 Windows OpenGL `test_drawingview_round2`：**7/7 通过**（41.411s）。
- 原生 `scripts/verify_drawingview_native.py`：通过（`OVERLAP_OK: red_px=19481 blue_px=109240`、`ESC_IW_OK`、`SCALE_100%/125%/150%/200%` 误差 `0.00e+00`、`WB_OK: light_colors=387 dark_colors=370 dark_floor_rgb=[32, 36, 43] esc_visible=True`、`VERIFY_EXIT=0`）。
- 公开 API 校验：`scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json` 通过（619 项，`API_EXIT=0`）。
- 元数据与文档校验：`scripts/m17_devtools.py validate`（`ok: true`、`errors: []`、`warnings: []`）与 `docs-check`（`ok: true`、`idempotent: true`、`checkedFiles: 53`、`brokenLinkCount: 0`、`DOC_EXIT=0`）均通过。
- 原生 1280×800 滚轮缩放 5 次（161%）后截图人工核验：标尺、点阵、货架交叉线、区域、站点与正向/反向/双向箭头全部与 Vispy 画布严格对齐，右下角仅显示 `161%` 缩放条无任何重叠，属性面板与对象列表同步显示方向。

### 8.4 已知限制与待人工确认项

- 既有基线无关问题保持不变：2 项独立脚本导入错误（`test_tool_panel`、`test_tool_panel_with_text`）及 3 项同进程模块污染用例（`test_m17_dev` 独立进程通过）。
- 退出期 Vispy Qt 后端仍输出既有的 `QMouseEvent.pos()` 弃用警告与 `gc: 21–39 uncollectable objects`，不影响功能与运行期生命周期归零。
- 仍需人工在真实多显示器异构 DPI（100%/125%/150%/200%）环境下复测滚轮手感、缩放条与长提示避让及路径双向箭头视觉清晰度。
- 若自定义路径颜色偏离默认青绿 `#0D9488`，SVG `<marker>` 箭头目前固定使用 `#0D9488`（兼顾 SVG 1.1 查看器兼容性，未使用 SVG 2 `context-stroke`）。

### 8.5 审查轮次 1 返工修复（2026-12-27）

| 阻塞项 | 修复要点 | 回归验证 |
|---|---|---|
| 阻塞 1（P0）：自动建站路径跳过约束校验 | `map_extension.MapConstraintProvider.evaluate` 支持在 `start_station_id` 或 `end_station_id` 为 `None` 时回退使用 `origin`/`point` 坐标计算 `STATION_LENGTH_CONFLICT`（含双选项与 `actual_length_m`/`fixed_length_m`/`diff_m` 元数据）；`interaction_manager.py` 新增 `_constrain_path_endpoint()` 与 `_evaluate_path_constraints()`，统一在提交前（无论两端已有站或任一端自动建站，包含鼠标直点、定长定角 `confirmPathWithConstraint` 与工作台精确输入）执行全部 `ConstraintProvider` 校验；补齐仅定长沿点击方向截取、仅定角沿角度射线投影（同步预览），显式点击已有站点时始终先按该站点校验冲突且不提交任何半成品 | `test_auto_station_path_enforces_constraints_and_conflict_options` 覆盖：① 自动起点 + 已有 `B=(3.52,2)` + `2500mm/0°`（直点与工作台精确输入双路径均触发 `STATION_LENGTH_CONFLICT`、2 选项、0 新实体/0 历史；选项 1 保持草稿；选项 0 原子建 `S1` + 2.52m 路径且一次撤销全清保留 `B`）；② 仅定长 2.5m 空白→空白距 5m 自动截取为 2.5m；③ 仅定角 0° 自动投影至 0° 射线；④ 已有起点 + 自动终点定长定角；⑤ 已有起点 + 已有终点仅定长不匹配冲突 |

返工验证汇总：
- 离屏综合回归（含新增约束用例，共 134 项）：**134/134 通过**（58.697s）。
- 原生 Windows OpenGL `test_drawingview_gallery_integration`：**5/5 通过**（12.631s）。
- 原生 Windows OpenGL `test_drawingview_round2`：**7/7 通过**（41.878s）。
- 原生 `scripts/verify_drawingview_native.py`：通过（`VERIFY_EXIT=0`）。
- 公开 API 校验（619 项）：通过（`API_EXIT=0`）。
- `scripts/m17_devtools.py validate` & `docs-check`：通过（`ok: true`、`errors: []`、`warnings: []`、`checkedFiles: 53`、`brokenLinkCount: 0`、`idempotent: true`）。
