# coding:utf-8
"""Focused Vispy / 3D overlay / 2D-3D drawing target factories for Liber Gallery.

Imports ``numpy`` and ``vispy`` lazily inside factory functions and degrades
cleanly via ``build_dependency_fallback`` when optional dependencies are missing.
Every returned widget exposes a safe idempotent ``cleanup()`` method.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable, Dict, Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from fluentkit import CaptionLabel, PushButton

from .preview_i18n import is_english, t
from .previews import build_dependency_fallback, preview_page


def _missing_vispy_fallback(title: str, exc: Exception, parent: Optional[QWidget]) -> QWidget:
    return build_dependency_fallback(
        t(title, title) if not title.isascii() else title,
        t(f"无法加载 Vispy / NumPy 组件：{exc}", f"Failed to load Vispy / NumPy components: {exc}"),
        t('请安装完整依赖：pip install -e ".[full]"', 'Install full dependencies: pip install -e ".[full]"'),
        parent,
    )


def _load_sample_scene(scene, tmp_dir: Path, kinds=("pcd", "stl")) -> str:
    from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
    from fluentkit import ReadOptions, read_asset

    first_lid = ""
    samples = generate_synthetic_samples(tmp_dir)
    for k in kinds:
        if k in samples:
            opts = ReadOptions(sample_step=4) if k == "pcd" else None
            asset = read_asset(samples[k], opts) if opts is not None else read_asset(samples[k])
            lid = scene.add_asset(asset)
            first_lid = first_lid or lid
    return first_lid


def _attach_scene_cleanup(outer: QWidget, scene, overlay=None, tmp=None, destroy_obj=None) -> None:
    outer._cleaned = False

    def _cleanup() -> None:
        if outer._cleaned:
            return
        outer._cleaned = True
        if overlay is not None:
            for fn_name in ("unbind_scene", "destroy"):
                fn = getattr(overlay, fn_name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
                    break
        if destroy_obj is not None:
            fn = getattr(destroy_obj, "destroy", None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass
        try:
            scene.shutdown()
        except Exception:
            pass
        if tmp is not None:
            try:
                tmp.cleanup()
            except Exception:
                pass

    outer.cleanup = _cleanup


def _target_layer_panel(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import LayerPanel, VispySceneView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少三维可视化依赖", "Missing 3D visualization dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=10, orientation="horizontal")

    tmp = tempfile.TemporaryDirectory(prefix="liber_layer_panel_")
    scene = VispySceneView(outer)
    panel = LayerPanel(scene, outer)
    panel.setMinimumWidth(260)
    panel.setMaximumWidth(340)

    try:
        first_lid = _load_sample_scene(scene, Path(tmp.name), ("pcd", "stl", "ply"))
    except Exception:
        first_lid = ""

    lay.addWidget(panel)
    lay.addWidget(scene, 1)

    _attach_scene_cleanup(outer, scene, overlay=panel, tmp=tmp)

    def _fit() -> None:
        if not outer._cleaned and first_lid:
            try:
                scene.fit_layer(first_lid)
            except Exception:
                pass

    QTimer.singleShot(0, _fit)
    outer.sceneView = scene
    outer.layerPanel = panel
    return outer


def _target_axis_indicator(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import AxisIndicator, VispySceneView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少三维可视化依赖", "Missing 3D visualization dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    tmp = tempfile.TemporaryDirectory(prefix="liber_axis_")
    scene = VispySceneView(outer)
    try:
        _load_sample_scene(scene, Path(tmp.name), ("stl",))
    except Exception:
        pass
    axis = AxisIndicator(scene, outer)
    hud = QHBoxLayout()
    hud.addWidget(axis)
    hud.addWidget(CaptionLabel(t("AxisIndicator：随相机姿态实时旋转的三轴方向指示器。", "AxisIndicator: 3-axis orientation indicator rotating with camera pose."), outer))
    hud.addStretch(1)
    lay.addWidget(scene, 1)
    lay.addLayout(hud)

    _attach_scene_cleanup(outer, scene, overlay=axis, tmp=tmp)
    outer.sceneView = scene
    outer.axisIndicator = axis
    return outer


def _target_view_cube(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import ViewCube, VispySceneView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少三维可视化依赖", "Missing 3D visualization dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    tmp = tempfile.TemporaryDirectory(prefix="liber_viewcube_")
    scene = VispySceneView(outer)
    try:
        _load_sample_scene(scene, Path(tmp.name), ("stl",))
    except Exception:
        pass
    cube = ViewCube(scene, outer, language="en" if is_english() else "zh")
    hud = QHBoxLayout()
    hud.addWidget(cube)
    hud.addWidget(CaptionLabel(t("ViewCube：点击立方体各面切换标准观察视角。", "ViewCube: click cube faces to switch standard views."), outer))
    hud.addStretch(1)
    lay.addWidget(scene, 1)
    lay.addLayout(hud)

    _attach_scene_cleanup(outer, scene, overlay=cube, tmp=tmp)
    outer.sceneView = scene
    outer.viewCube = cube
    return outer


def _target_scale_bar(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import ScaleBar, VispySceneView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少三维可视化依赖", "Missing 3D visualization dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    tmp = tempfile.TemporaryDirectory(prefix="liber_scalebar_")
    scene = VispySceneView(outer)
    try:
        _load_sample_scene(scene, Path(tmp.name), ("stl",))
    except Exception:
        pass
    bar = ScaleBar(scene, unit="m", parent=outer)
    hud = QHBoxLayout()
    hud.addWidget(CaptionLabel(t("ScaleBar：随相机缩放自动调整长度单位标尺。", "ScaleBar: scale ruler that adjusts with camera zoom."), outer))
    hud.addStretch(1)
    hud.addWidget(bar)
    lay.addWidget(scene, 1)
    lay.addLayout(hud)

    _attach_scene_cleanup(outer, scene, overlay=bar, tmp=tmp)
    outer.sceneView = scene
    outer.scaleBar = bar
    return outer


def _target_measure_tool(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import MeasureTool, VispySceneView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少三维可视化依赖", "Missing 3D visualization dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(12, 12, 12, 12), spacing=8)

    tmp = tempfile.TemporaryDirectory(prefix="liber_measure_")
    scene = VispySceneView(outer)
    try:
        _load_sample_scene(scene, Path(tmp.name), ("pcd",))
    except Exception:
        pass

    measure = MeasureTool(scene, unit="m", parent=outer)
    measure.add_point((0.0, 0.0, 0.0))
    measure.add_point((3.0, 4.0, 0.0))

    summary = CaptionLabel(t("示例测距：2 点 · 5.000 m", "Example measurement: 2 points · 5.000 m"), outer)
    measure.measurementChanged.connect(
        lambda data: summary.setText(t(f"测距：{data['point_count']} 点 · {data['formatted_total']}", f"Measurement: {data['point_count']} points · {data['formatted_total']}"))
    )

    mbar = QHBoxLayout()
    add_btn = PushButton(t("添加测距点", "Add Point"), outer)
    clear_btn = PushButton(t("清除测距", "Clear Measurement"), outer)
    add_btn.clicked.connect(lambda: measure.add_point((3.0, 4.0, 2.0)))
    clear_btn.clicked.connect(measure.clear)
    mbar.addWidget(summary, 1)
    mbar.addWidget(add_btn)
    mbar.addWidget(clear_btn)

    lay.addWidget(scene, 1)
    lay.addLayout(mbar)

    _attach_scene_cleanup(outer, scene, tmp=tmp, destroy_obj=measure)
    outer.sceneView = scene
    outer.measureTool = measure
    outer.summaryLabel = summary
    return outer


def _attach_simple_vispy_cleanup(outer: QWidget, widget) -> None:
    outer._cleaned = False

    def _cleanup() -> None:
        if outer._cleaned:
            return
        outer._cleaned = True
        for fn_name in ("shutdown", "close"):
            fn = getattr(widget, fn_name, None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass

    outer.cleanup = _cleanup


def _target_vispy_2d(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np
        import vispy  # noqa: F401
        from fluentkit import VispyWidget2D
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 Vispy / NumPy 依赖", "Missing Vispy / NumPy dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=6)
    w2d = VispyWidget2D(outer)
    xs = np.linspace(0, 10, 120)
    w2d.add_line(np.column_stack([xs, np.sin(xs)]), color="#009faa", width=2.5)
    lay.addWidget(w2d, 1)
    outer.w2d = w2d
    _attach_simple_vispy_cleanup(outer, w2d)
    return outer


def _target_vispy_3d(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np
        import vispy  # noqa: F401
        from fluentkit import VispyWidget3D
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 Vispy / NumPy 依赖", "Missing Vispy / NumPy dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=6)
    w3d = VispyWidget3D(outer)
    t3 = np.linspace(0, 4 * np.pi, 180)
    helix = np.column_stack([np.cos(t3) * 2.0, np.sin(t3) * 2.0, np.linspace(-2.0, 2.0, 180)])
    w3d.add_axes(2.2)
    w3d.add_line3d(helix, color="#009faa", width=3.0)
    rng = np.random.default_rng(7)
    pts3 = rng.uniform(-2.2, 2.2, size=(60, 3))
    cols3 = np.column_stack([
        (pts3[:, 0] + 2.2) / 4.4,
        (pts3[:, 1] + 2.2) / 4.4,
        (pts3[:, 2] + 2.2) / 4.4,
        np.ones(len(pts3)),
    ])
    w3d.add_points(pts3, colors=cols3, sizes=7.0)
    w3d.auto_range()
    lay.addWidget(w3d, 1)
    outer.w3d = w3d
    _attach_simple_vispy_cleanup(outer, w3d)
    return outer


def _target_drawing_view(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        import vispy  # noqa: F401
        from fluentkit import DrawingView
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 Vispy / NumPy 依赖", "Missing Vispy / NumPy dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=6)
    dv = DrawingView(outer)
    lay.addWidget(dv, 1)
    outer.dv = dv
    _attach_simple_vispy_cleanup(outer, dv)
    return outer


def _target_drawing_view_workbench(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 DrawingView 工作台依赖", "Missing DrawingView Workbench dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(0, 0, 0, 0), spacing=0)
    wb = DrawingViewWorkbench(outer, language="en" if is_english() else "zh")
    lay.addWidget(wb, 1)
    outer.wb = wb
    outer.shot_text_inventory = wb.shot_text_inventory
    _attach_simple_vispy_cleanup(outer, wb)
    return outer


def _target_drawing_view_workbench_blank(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np  # noqa: F401
        from fluentkit.components.vispy.drawing.workbench import DrawingViewWorkbench
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 DrawingView 工作台依赖", "Missing DrawingView Workbench dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(0, 0, 0, 0), spacing=0)
    wb = DrawingViewWorkbench(outer, blank=True, language="en" if is_english() else "zh")
    lay.addWidget(wb, 1)
    outer.wb = wb
    outer.shot_text_inventory = wb.shot_text_inventory
    _attach_simple_vispy_cleanup(outer, wb)
    return outer


def _target_interactive_drawing_widget(parent: Optional[QWidget] = None) -> QWidget:
    try:
        import numpy as np
        import vispy  # noqa: F401
        from fluentkit import InteractiveDrawingWidget
    except Exception as exc:
        return _missing_vispy_fallback(t("缺少 Vispy / NumPy 依赖", "Missing Vispy / NumPy dependencies"), exc, parent)

    outer, lay = preview_page(parent, margins=(10, 10, 10, 10), spacing=6)
    idw = InteractiveDrawingWidget(outer)
    try:
        idw.addRectangle((-30.0, -20.0), (28.0, 20.0))
        idw.addCircle((22.0, 10.0), 12.0)
        idw.addLine(np.array([[-35.0, 25.0], [0.0, -5.0], [35.0, 25.0]], dtype=float))
        idw.addPolygon(np.array([[-10.0, -28.0], [10.0, -28.0], [0.0, -12.0]], dtype=float))
    except Exception:
        pass
    lay.addWidget(idw, 1)
    outer.idw = idw
    _attach_simple_vispy_cleanup(outer, idw)
    return outer


VISPY_TARGET_FACTORIES: Dict[tuple[str, str], Callable[[Optional[QWidget]], QWidget]] = {
    ("scene-overlays-measure", "layer-panel"): _target_layer_panel,
    ("scene-overlays-measure", "axis-indicator"): _target_axis_indicator,
    ("scene-overlays-measure", "view-cube"): _target_view_cube,
    ("scene-overlays-measure", "scale-bar"): _target_scale_bar,
    ("scene-overlays-measure", "measure-tool"): _target_measure_tool,
    ("vispy-2d-3d-drawing", "vispy-widget-2d"): _target_vispy_2d,
    ("vispy-2d-3d-drawing", "vispy-widget-3d"): _target_vispy_3d,
    ("vispy-2d-3d-drawing", "drawing-view"): _target_drawing_view,
    ("vispy-2d-3d-drawing", "drawing-view-workbench"): _target_drawing_view_workbench,
    ("vispy-2d-3d-drawing", "drawing-view-workbench-blank"): _target_drawing_view_workbench_blank,
    ("vispy-2d-3d-drawing", "interactive-drawing-widget"): _target_interactive_drawing_widget,
}
