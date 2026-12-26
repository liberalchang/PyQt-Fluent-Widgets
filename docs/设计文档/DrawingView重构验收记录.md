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
