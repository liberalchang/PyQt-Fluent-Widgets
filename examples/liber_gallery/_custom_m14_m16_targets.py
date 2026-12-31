# coding:utf-8
"""On-demand launchers and inline runners for M14-M16 custom Gallery entries.

All heavy imports (data_workspace, workspace, vispy streaming/picking/project,
conversations) are deferred until the user clicks a launch/run button.
No GPU context, WebEngine process, external window, or worker thread is created
when merely displaying the preview card.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import shutil
import tempfile
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from .preview_i18n import is_english, t
from .previews import preview_page

from fluentkit import (
    BodyLabel,
    CaptionLabel,
    CardWidget,
    FluentIcon,
    PlainTextEdit,
    PrimaryPushButton,
    PushButton,
    StatusBadge,
    StatusLevel,
    StrongBodyLabel,
)


def _module_available(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except Exception:
        return False


def _attach_window_list_cleanup(outer: QWidget, windows: List[QWidget]) -> None:
    outer._cleaned = False
    outer._spawned_windows = windows

    def _cleanup() -> None:
        if outer._cleaned:
            return
        outer._cleaned = True
        for win in list(windows):
            try:
                fn = getattr(win, "cleanup", None)
                if callable(fn):
                    fn()
            except Exception:
                pass
            try:
                win.close()
            except Exception:
                pass
            try:
                win.deleteLater()
            except Exception:
                pass
        windows.clear()

    outer.cleanup = _cleanup


def _build_launcher_card(
    *,
    title: str,
    subtitle: str,
    highlights: List[str],
    button_text: str,
    window_factory: Callable[[], QWidget],
    required_modules: List[str],
    install_hint: str = "",
    parent: Optional[QWidget] = None,
) -> QWidget:
    """Build an on-demand launcher panel that never spawns windows until clicked."""
    outer, root = preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    card = CardWidget(outer)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(10)

    head_row = QHBoxLayout()
    head_row.addWidget(StrongBodyLabel(title, card), 1)
    missing = [m for m in required_modules if not _module_available(m)]
    badge = StatusBadge(
        t("依赖就绪（按需启动）", "Dependencies ready (on-demand)") if not missing else t(f"缺少依赖: {', '.join(missing)}", f"Missing dependencies: {', '.join(missing)}"),
        level=StatusLevel.SUCCESS if not missing else StatusLevel.WARNING,
        parent=card,
        showDot=True,
    )
    head_row.addWidget(badge)
    lay.addLayout(head_row)

    sub = BodyLabel(subtitle, card)
    sub.setWordWrap(True)
    lay.addWidget(sub)

    if highlights:
        bullet_text = "\n".join(f"• {line}" for line in highlights)
        hl = CaptionLabel(bullet_text, card)
        hl.setWordWrap(True)
        lay.addWidget(hl)

    if missing and install_hint:
        hint = CaptionLabel(t(f"安装提示：{install_hint}", f"Install hint: {install_hint}"), card)
        hint.setWordWrap(True)
        lay.addWidget(hint)

    spawned: List[QWidget] = []
    status = CaptionLabel(
        t("尚未启动独立窗口；默认不初始化 GPU、WebEngine 或后台线程。", "No standalone window launched yet; GPU, WebEngine and background threads are not initialized by default.")
        if not missing
        else t("当前环境缺少可选依赖，仍可查看 API 与示例代码。", "Optional dependencies are missing; API and sample code remain available."),
        card,
    )
    status.setWordWrap(True)

    btn_row = QHBoxLayout()
    launch_btn = PrimaryPushButton(button_text, card, FluentIcon.APPLICATION)
    launch_btn.setEnabled(not missing)
    close_btn = PushButton("关闭已启动窗口", card, FluentIcon.CLOSE)
    close_btn.setEnabled(False)
    btn_row.addWidget(launch_btn)
    btn_row.addWidget(close_btn)
    btn_row.addStretch(1)
    lay.addLayout(btn_row)
    lay.addWidget(status)

    def _close_existing() -> None:
        alive = list(spawned)
        spawned.clear()
        for win in alive:
            try:
                fn = getattr(win, "cleanup", None)
                if callable(fn):
                    fn()
            except Exception:
                pass
            try:
                win.close()
            except Exception:
                pass
            try:
                win.deleteLater()
            except Exception:
                pass
        close_btn.setEnabled(False)
        launch_btn.setText(button_text)
        status.setText(t("已关闭演示窗口并释放资源。", "Closed demo windows and released resources."))

    def _launch() -> Optional[QWidget]:
        if outer._cleaned:
            return None
        if spawned:
            win = spawned[0]
            try:
                win.show()
                win.raise_()
                win.activateWindow()
                status.setText(t(f"已置顶正在运行的窗口：{win.windowTitle()}", f"Raised running window: {win.windowTitle()}"))
                return win
            except RuntimeError:
                spawned.clear()
        try:
            win = window_factory()
            spawned.append(win)
            win.show()
            close_btn.setEnabled(True)
            launch_btn.setText(f"置顶：{title}")
            status.setText(t(f"已启动真实演示窗口：{win.windowTitle()}（关闭页面或切换时自动清理）。", f"Launched real demo window: {win.windowTitle()} (auto-cleaned on page close/switch)."))
            return win
        except ImportError as exc:
            status.setText(t(f"缺少可选依赖：{exc}", f"Missing optional dependency: {exc}") + (f" · {install_hint}" if install_hint else ""))
        except Exception as exc:
            status.setText(t(f"启动失败：{type(exc).__name__}: {exc}", f"Launch failed: {type(exc).__name__}: {exc}"))
        return None

    launch_btn.clicked.connect(_launch)
    close_btn.clicked.connect(_close_existing)

    root.addWidget(card)
    root.addStretch(1)

    _attach_window_list_cleanup(outer, spawned)
    outer._launch_button = launch_btn
    outer._close_button = close_btn
    outer._status_label = status
    outer._missing_deps = missing
    outer._launch_demo = _launch
    outer._close_demo = _close_existing
    return outer


def build_m28_remote_selector_launcher(parent: Optional[QWidget] = None) -> QWidget:
    """Build an on-demand launcher card for the M28 RemoteSearchSelector demo."""

    def _factory() -> QWidget:
        from examples.app_workflows.remote_selector_app import RemoteSelectorDemoWindow

        return RemoteSelectorDemoWindow()

    return _build_launcher_card(
        title="远程搜索选择器 (M28)",
        subtitle="复用 examples/app_workflows/remote_selector_app.py 的 RemoteSelectorDemoWindow，演示十万级按需分页单选/多选、同名异 ID 精确保真与失效项一键清理。",
        highlights=[
            "RemoteSingleSelector / RemoteMultiSelector + Deterministic100kRemoteOptionSource",
            "RequestEpochGuard 丢弃乱序过期响应，AsyncPagedWindowCache 有界 LRU 缓存",
            "支持慢速乱序、查询错误、空结果与服务端失效项故障注入",
        ],
        button_text="启动远程搜索选择器示例 (M28)",
        window_factory=_factory,
        required_modules=["fluentkit.components.data_workspace"],
        parent=parent,
    )


def build_m28_async_wizard_launcher(parent: Optional[QWidget] = None) -> QWidget:
    """Build an on-demand launcher card for the M28 AsyncFormWizard demo."""

    def _factory() -> QWidget:
        from examples.app_workflows.async_form_wizard_app import AsyncFormWizardDemoWindow

        return AsyncFormWizardDemoWindow()

    return _build_launcher_card(
        title="异步表单步骤向导 (M28)",
        subtitle="复用 examples/app_workflows/async_form_wizard_app.py 的 AsyncFormWizardDemoWindow，演示同步+异步校验、取消重入、草稿快照恢复与幂等提交。",
        highlights=[
            "AsyncFormWizard + WizardStepSpec / WizardValidationResult / WizardDraftSnapshot",
            "RequestEpochGuard 阻断过期校验回调，SubmissionLock 防止重复写入",
            "支持慢速/乱序校验、校验/提交故障注入与草稿快照导出恢复",
        ],
        button_text="启动异步表单步骤向导示例 (M28)",
        window_factory=_factory,
        required_modules=["fluentkit.components.data_workspace"],
        parent=parent,
    )


def _strip_embedded_card_padding(card_widget: QWidget) -> None:
    lay = card_widget.layout()
    if lay is None:
        return
    lay.setContentsMargins(0, 0, 0, 0)
    if lay.count() > 0:
        last_item = lay.itemAt(lay.count() - 1)
        if last_item is not None and last_item.spacerItem() is not None:
            lay.takeAt(lay.count() - 1)


def _build_m14_paged_data_workspace(parent: Optional[QWidget] = None) -> QWidget:
    def _factory() -> QWidget:
        from examples.data_workspace.m14_data_workspace_demo import build_demo_window

        return build_demo_window()

    outer = _build_launcher_card(
        title="分页数据工作区 (M14)",
        subtitle="复用 examples/data_workspace/m14_data_workspace_demo.py 的真实组合窗口，展示十万级异步分页数据、多选属性检查、懒加载树网格与虚拟化列表。",
        highlights=[
            "FileManagerPage + 100,000 条 MockPagedDataSource + FilterBuilder 条件构造器",
            "PropertyInspector 多选混合值保护编辑",
            "FluentTreeGrid 懒加载子节点 + VirtualListView 虚拟滚动",
            "FrozenColumnTableView 冻结列与 GroupedDataModel 分组视图",
        ],
        button_text="启动分页数据工作区示例 (M14)",
        window_factory=_factory,
        required_modules=["fluentkit.components.data_workspace"],
        parent=parent,
    )

    remote_card = build_m28_remote_selector_launcher(outer)
    wizard_card = build_m28_async_wizard_launcher(outer)
    _strip_embedded_card_padding(remote_card)
    _strip_embedded_card_padding(wizard_card)

    root_lay = outer.layout()
    if isinstance(root_lay, QVBoxLayout):
        insert_at = max(0, root_lay.count() - 1)
        root_lay.insertWidget(insert_at, remote_card)
        root_lay.insertWidget(insert_at + 1, wizard_card)

    base_cleanup = outer.cleanup

    def _combined_cleanup() -> None:
        base_cleanup()
        remote_card.cleanup()
        wizard_card.cleanup()

    outer.cleanup = _combined_cleanup
    outer._m28_remote_selector_card = remote_card
    outer._m28_remote_selector_button = remote_card._launch_button
    outer._m28_remote_selector_launch = remote_card._launch_demo
    outer._m28_remote_selector_close = remote_card._close_demo
    outer._m28_async_wizard_card = wizard_card
    outer._m28_async_wizard_button = wizard_card._launch_button
    outer._m28_async_wizard_launch = wizard_card._launch_demo
    outer._m28_async_wizard_close = wizard_card._close_demo
    return outer


def _build_m14_multi_doc_workspace(parent: Optional[QWidget] = None) -> QWidget:
    def _factory() -> QWidget:
        from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow

        return WorkspaceDemoWindow()

    return _build_launcher_card(
        title="多文档工作区 (M14)",
        subtitle="复用 examples/workspace/m14_workspace_demo.py 的 WorkspaceDemoWindow，集成停靠面板、多文档草稿隔离、撤销重做与任务/日志/通知中心。",
        highlights=[
            "DocumentTabView 多文档页签、脏状态保护与草稿恢复",
            "FluentDockHost + AutoHideDockManager 自动隐藏停靠区",
            "CommandManager / ResponsiveCommandBar / CommandPalette 命令同步",
            "TaskCenter / LogConsole / NotificationCenter 协作面板与工作区预设",
        ],
        button_text="启动多文档工作区示例 (M14)",
        window_factory=_factory,
        required_modules=["fluentkit.components.workspace"],
        parent=parent,
    )


def _build_m15_pointcloud_streaming(parent: Optional[QWidget] = None) -> QWidget:
    def _factory() -> QWidget:
        from examples.vispy.m15_stream_demo import M15StreamDemoWindow

        return M15StreamDemoWindow(sample_points=50_000)

    return _build_launcher_card(
        title=t("分块点云流式加载 (M15)", "Chunked Point Cloud Streaming (M15)"),
        subtitle=t("复用 examples/vispy/m15_stream_demo.py 的 M15StreamDemoWindow。默认不自动初始化 OpenGL/GPU 或后台加载线程；点击启动后在窗口内手动触发分块加载。", "Reuses M15StreamDemoWindow from examples/vispy/m15_stream_demo.py. OpenGL/GPU and background loading threads stay idle by default; launch the window and trigger chunked loading manually."),
        highlights=[
            t("StreamingSceneView 分块读取二进制 PCD 与首块到达提示", "StreamingSceneView reads binary PCD chunks and reports first-chunk arrival"),
            t("LOD 与视锥裁剪实时开关、有界队列与 GPU 内存预算统计", "Live LOD and frustum-culling toggles, bounded queue and GPU memory budget"),
            t("支持随时取消加载、清空场景并回收旧代次分块缓冲", "Cancel loading anytime, clear the scene and recycle old chunk buffers"),
            t("默认以 50,000 合成点启动，兼顾响应速度与真实流式管线", "Starts with 50,000 synthetic points for responsiveness and a real streaming pipeline"),
        ],
        button_text=t("启动分块点云流式加载演示 (M15)", "Launch Chunked Point Cloud Streaming (M15)"),
        window_factory=_factory,
        required_modules=["numpy", "vispy"],
        install_hint='pip install -e ".[full]"',
        parent=parent,
    )


def _build_m15_surface_picking(parent: Optional[QWidget] = None) -> QWidget:
    def _factory() -> QWidget:
        from examples.vispy.m15_surface_pick_demo import M15SurfacePickDemo

        return M15SurfacePickDemo()

    return _build_launcher_card(
        title=t("表面拾取与测量 (M15)", "Surface Picking & Measurement (M15)"),
        subtitle=t("复用 examples/vispy/m15_surface_pick_demo.py 的 M15SurfacePickDemo。按需启动真实三维视口，避免切换列表时提前初始化 OpenGL。", "Reuses M15SurfacePickDemo from examples/vispy/m15_surface_pick_demo.py. Launches the real 3D viewport on demand without initializing OpenGL when switching entries."),
        highlights=[
            t("网格 / 点云 / 半透明玻璃层射线拾取与粗层近似提示", "Ray picking across mesh/point-cloud/translucent layers with coarse-layer approximation hints"),
            t("距离 / 夹角 / 面积测量（含共面性与自交警告）", "Distance, angle and area measurement with coplanarity and self-intersection warnings"),
            t("Z 轴剖切面穿透前层拾取后层、三维标注与 TransformGizmo 撤销", "Z clipping plane pierces front layers, 3D annotations and TransformGizmo undo"),
            t("主从双视口联动（从视图保持顶视朝向，销毁自动解绑）", "Linked master/secondary viewports with automatic unbind on destroy"),
        ],
        button_text=t("启动表面拾取与测量演示 (M15)", "Launch Surface Picking & Measurement (M15)"),
        window_factory=_factory,
        required_modules=["numpy", "vispy"],
        install_hint='pip install -e ".[full]"',
        parent=parent,
    )


def _build_m15_scene_project(parent: Optional[QWidget] = None) -> QWidget:
    """Inline interactive runner for M15 SceneProject save/move/relink/export flow."""
    outer, root = preview_page(parent, margins=(16, 16, 16, 16), spacing=12)

    card = CardWidget(outer)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(20, 18, 20, 18)
    lay.setSpacing(10)

    missing = [m for m in ("numpy", "vispy") if not _module_available(m)]
    head_row = QHBoxLayout()
    head_row.addWidget(StrongBodyLabel(t("场景工程与导出 (M15)", "Scene Project & Export (M15)"), card), 1)
    head_row.addWidget(
        StatusBadge(
            t("依赖就绪（按需执行）", "Dependencies ready (on-demand)") if not missing else t(f"缺少依赖: {', '.join(missing)}", f"Missing dependencies: {', '.join(missing)}"),
            level=StatusLevel.SUCCESS if not missing else StatusLevel.WARNING,
            parent=card,
            showDot=True,
        )
    )
    lay.addLayout(head_row)

    desc = BodyLabel(
        t("复用 examples/vispy/m15_project_demo.py 的真实工程流程：默认不创建 GPU 视口，点击运行后在独立临时目录生成 8 类样例资产（PCD/STL/PLY/GLB/PNG/OBJ/XYZ/LAS），验证工程清单保存、目录移动恢复、缺失资源重连与图层导出，结束后立即释放视口。",
          "Reuses the real project workflow from examples/vispy/m15_project_demo.py. No GPU viewport is created by default; clicking Run creates eight sample asset types in a temporary directory and verifies project manifest save, move recovery, missing-resource relinking and layer export, then releases the viewport."),
        card,
    )
    desc.setWordWrap(True)
    lay.addWidget(desc)

    if missing:
        hint = CaptionLabel('安装提示：pip install -e ".[full]"', card)
        hint.setWordWrap(True)
        lay.addWidget(hint)

    btn_row = QHBoxLayout()
    run_btn = PrimaryPushButton(t("运行场景工程闭环演示", "Run Scene Project Flow"), card, FluentIcon.PLAY)
    run_btn.setEnabled(not missing)
    clear_btn = PushButton(t("清空日志", "Clear Log"), card)
    btn_row.addWidget(run_btn)
    btn_row.addWidget(clear_btn)
    btn_row.addStretch(1)
    lay.addLayout(btn_row)

    log_box = PlainTextEdit(card)
    log_box.setReadOnly(True)
    log_box.setMinimumHeight(180)
    log_box.setPlaceholderText(t("点击「运行场景工程闭环演示」查看真实保存、移动重连与导出结果…", "Click Run Scene Project Flow to see real save, move/relink and export results…"))
    lay.addWidget(log_box, 1)

    status = CaptionLabel(t("尚未运行（零 GPU 初始化）。", "Not run yet (zero GPU initialization)."), card)
    lay.addWidget(status)

    outer._cleaned = False

    def _run_flow() -> Dict[str, object]:
        if outer._cleaned:
            return {"ok": False, "reason": "cleaned"}
        lines: List[str] = []
        result: Dict[str, object] = {"ok": False}
        tmp = tempfile.TemporaryDirectory(prefix="liber_m15_proj_")
        try:
            from examples.vispy.m15_project_demo import _make_sample_files
            from fluentkit.components.vispy.io_ext import export_layer, optional_dependency_status
            from fluentkit.components.vispy.measure_tool import MeasureTool
            from fluentkit.components.vispy.scene_assets import ColorMode, LayerTransform
            from fluentkit.components.vispy.scene_project import (
                AnnotationAnchor,
                AnnotationRecord,
                SceneProject,
                load_and_apply_scene_project,
                relink_resource,
                save_scene_project,
            )
            from fluentkit.components.vispy.scene_view import VispySceneView

            lines.append(f"可选依赖状态: {optional_dependency_status()}")
            base = Path(tmp.name)
            proj_dir = base / "scene_orig"
            files = _make_sample_files(proj_dir / "assets")
            proj_file = proj_dir / "demo.fluent3d.json"

            project = SceneProject(name="M15 演示场景", unit="m")
            g_main = project.add_group("主图层", group_id="g_main")
            g_ext = project.add_group("扩展格式", group_id="g_ext", parent_id="g_main")
            resources = {k: project.add_resource(v, base_dir=proj_dir) for k, v in files.items()}
            project.add_layer_instance(
                resources["pcd"].resource_id,
                layer_id="pcd_1",
                name="点云实例1",
                group_id=g_main.group_id,
                order=0,
            )
            project.add_layer_instance(
                resources["pcd"].resource_id,
                layer_id="pcd_2",
                name="点云实例2（共享源）",
                group_id=g_main.group_id,
                order=1,
                transform=LayerTransform(position=(5.0, 0.0, 0.0)),
                color_mode=ColorMode.HEIGHT,
            )
            for idx, k in enumerate(("stl", "ply", "glb", "png", "obj", "xyz", "las"), start=2):
                project.add_layer_instance(
                    resources[k].resource_id,
                    layer_id=f"lyr_{k}",
                    name=f"{k.upper()} 图层",
                    group_id=g_ext.group_id if k in ("obj", "xyz", "las") else g_main.group_id,
                    order=idx,
                )
            project.annotations.append(
                AnnotationRecord(
                    annotation_id="m_1",
                    kind="distance",
                    unit="m",
                    anchors=[
                        AnnotationAnchor(position=(0, 0, 0), layer_id="pcd_1", geometry_kind="point", geometry_index=0),
                        AnnotationAnchor(position=(3, 4, 0), layer_id="pcd_1", geometry_kind="point", geometry_index=4),
                    ],
                )
            )
            save_scene_project(project, proj_file)
            lines.append(f"已保存工程清单: {proj_file.name}（{len(project.resources)} 资源 / {len(project.layers)} 图层）")

            moved = base / "scene_moved"
            shutil.copytree(proj_dir, moved)
            missing_target = moved / "assets" / "示例XYZ.xyz"
            backup_xyz = base / "示例XYZ_重新找回.xyz"
            shutil.move(str(missing_target), str(backup_xyz))

            sv = VispySceneView()
            mt = MeasureTool(sv, unit="m")
            try:
                loaded, report = load_and_apply_scene_project(moved / "demo.fluent3d.json", sv, mt)
                lines.append(
                    f"移动后恢复: 成功 {len(report.loaded_layers)} 层, "
                    f"缺失 {len(report.missing_resources)} 源, 测量总长={mt.summary()['formatted_total']}"
                )
                rel_rep = relink_resource(
                    loaded,
                    resources["xyz"].resource_id,
                    backup_xyz,
                    scene_view=sv,
                    runtime_layer_map=report.loaded_layers,
                    base_dir=moved,
                )
                lines.append(f"重连缺失源: {rel_rep.relinked_layers} -> 当前场景层数 {len(sv.layers())}")

                exp_rep = export_layer(sv, report.loaded_layers["pcd_1"], base / "exported_pcd.xyz", include_header=True)
                lines.append(
                    f"导出完成: {Path(exp_rep.output_path).name}, 字段={exp_rep.exported_fields}, "
                    f"采样={exp_rep.source_is_sampled}"
                )
                result = {
                    "ok": True,
                    "loaded_layers": len(report.loaded_layers),
                    "missing_before_relink": len(report.missing_resources),
                    "relinked_layers": list(rel_rep.relinked_layers),
                    "layers_after_relink": len(sv.layers()),
                    "exported_file": Path(exp_rep.output_path).name,
                }
            finally:
                try:
                    mt.destroy()
                except Exception:
                    pass
                try:
                    sv.shutdown()
                except Exception:
                    pass
            status.setText("闭环执行成功，临时视口与目录已释放。")
        except ImportError as exc:
            lines.append(f"缺少可选依赖: {exc}")
            status.setText(f"缺少可选依赖：{exc}")
        except Exception as exc:
            lines.append(f"执行失败: {type(exc).__name__}: {exc}")
            status.setText(f"执行失败：{type(exc).__name__}: {exc}")
        finally:
            try:
                tmp.cleanup()
            except Exception:
                pass
        log_box.setPlainText("\n".join(lines))
        return result

    run_btn.clicked.connect(_run_flow)
    clear_btn.clicked.connect(lambda: (log_box.clear(), status.setText("已清空日志。")))

    root.addWidget(card, 1)

    def _cleanup() -> None:
        outer._cleaned = True

    outer.cleanup = _cleanup
    outer._run_button = run_btn
    outer._log_box = log_box
    outer._status_label = status
    outer._missing_deps = missing
    outer._run_demo_flow = _run_flow
    return outer


def _build_m16_multi_conversation(parent: Optional[QWidget] = None) -> QWidget:
    def _factory() -> QWidget:
        from examples.widgets.m16_conversations_demo import M16ConversationsDemoWindow

        return M16ConversationsDemoWindow()

    return _build_launcher_card(
        title="多会话协作工作台 (M16)",
        subtitle="复用 examples/widgets/m16_conversations_demo.py 的 M16ConversationsDemoWindow（离线回放、无网络请求、不加载 QtWebEngine）。",
        highlights=[
            "ConversationCoordinator + ConversationWorkspace 并发会话 A/B 切换",
            "MockEventReplayer 回放样例事件流与流式渲染",
            "VirtualMessageList 支持 100 / 10,000 条长会话虚拟滚动",
            "JsonFilePersistenceAdapter 快照保存重载与 M14/M15 宿主桥接",
        ],
        button_text="启动多会话协作工作台 (M16)",
        window_factory=_factory,
        required_modules=["fluentkit.components.conversations"],
        parent=parent,
    )


M14_M16_FACTORIES: Dict[tuple[str, str], Callable[[Optional[QWidget]], QWidget]] = {
    ("file-manager-page", "paged-data-workspace"): _build_m14_paged_data_workspace,
    ("fluent-dock-widget", "multi-doc-workspace"): _build_m14_multi_doc_workspace,
    ("scene-viewer-page", "pointcloud-streaming"): _build_m15_pointcloud_streaming,
    ("scene-viewer-page", "surface-picking"): _build_m15_surface_picking,
    ("scene-viewer-page", "scene-project"): _build_m15_scene_project,
    ("assistant-panel", "multi-conversation"): _build_m16_multi_conversation,
}
