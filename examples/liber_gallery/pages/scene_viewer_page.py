# coding:utf-8
"""3D file viewer composite page for Liber Gallery (Plan 4.1 / Vispy 2.3)."""

from pathlib import Path
import tempfile
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    Action,
    AxisIndicator,
    CaptionLabel,
    ColorMode,
    CommandBar,
    DragOnlySplitter,
    FluentIcon,
    LayerPanel,
    LayerTransform,
    MeasureTool,
    ReadOptions,
    ScaleBar,
    ScenePropertyPanel,
    SemanticColor,
    StatusBadge,
    StatusBar,
    StatusLevel,
    ViewCube,
    VispySceneView,
    colorToQss,
    designTokens,
    isDarkThemeMode,
    semanticColor,
)
from examples.vispy.m7_scene_viewer_demo import generate_synthetic_samples
from qfluentwidgets.components.vispy.streaming import (
    PointCloudStreamController,
    RenderBudget,
    StreamMetrics,
    generate_synthetic_binary_pcd,
)


class SceneViewerPage(QWidget):
    """Reusable 3-column 3D scene viewer: LayerPanel | Viewport+HUD | ScenePropertyPanel."""

    def __init__(self, parent: Optional[QWidget] = None, *, autoLoadSamples: bool = True):
        super().__init__(parent)
        self.setObjectName("SceneViewerPage")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._temp_dir = tempfile.TemporaryDirectory(prefix="qfw_gallery_3d_")
        self._samples = generate_synthetic_samples(Path(self._temp_dir.name))
        self._cleaned = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        self.commandBar = CommandBar(self)
        self.commandBar.addAction(Action(FluentIcon.ADD, "加载五类样例", triggered=self.loadAllSamples))
        self.commandBar.addAction(Action(FluentIcon.CLOUD, "分块点云", triggered=self.loadStreamSample))
        self.commandBar.addAction(Action(FluentIcon.FIT_PAGE, "适配可见", triggered=lambda: self.sceneView.fit_visible()))
        self.commandBar.addSeparator()
        self.commandBar.addAction(Action(FluentIcon.VIEW, "顶视", triggered=lambda: self.sceneView.set_view("top")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "前视", triggered=lambda: self.sceneView.set_view("front")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "侧视", triggered=lambda: self.sceneView.set_view("side")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "自由", triggered=lambda: self.sceneView.set_view("free")))
        self.commandBar.addSeparator()
        self.commandBar.addAction(Action(FluentIcon.SYNC, "高度着色", triggered=self._tint_selected_height))
        self.commandBar.addAction(Action(FluentIcon.UPDATE, "恢复材质", triggered=self.resetSelectedMaterial))
        self.commandBar.addAction(Action(FluentIcon.ADD_TO, "示例测距", triggered=self.runDemoMeasure))
        self.commandBar.addAction(Action(FluentIcon.CLOSE, "清除测距", triggered=lambda: self.measureTool.clear()))
        self.commandBar.addAction(Action(FluentIcon.DELETE, "清空场景", triggered=self.clearScene))
        root.addWidget(self.commandBar)

        self.splitter = DragOnlySplitter(Qt.Horizontal, self)
        self.splitter.setHandleWidth(6)
        self.splitter.setChildrenCollapsible(False)

        self.sceneView = VispySceneView(self.splitter)
        self.layerPanel = LayerPanel(self.sceneView, self.splitter)
        self.layerPanel.setMinimumWidth(220)

        viewport_container = QWidget(self.splitter)
        vp_layout = QVBoxLayout(viewport_container)
        vp_layout.setContentsMargins(0, 0, 0, 0)
        vp_layout.setSpacing(6)
        vp_layout.addWidget(self.sceneView, 1)

        hud_row = QHBoxLayout()
        self.axisIndicator = AxisIndicator(self.sceneView, viewport_container)
        self.viewCube = ViewCube(self.sceneView, viewport_container)
        self.scaleBar = ScaleBar(self.sceneView, unit="m", parent=viewport_container)
        hud_row.addWidget(self.axisIndicator)
        hud_row.addWidget(self.viewCube)
        hud_row.addStretch(1)
        hud_row.addWidget(self.scaleBar)
        vp_layout.addLayout(hud_row)

        self.propertyPanel = ScenePropertyPanel(self.sceneView, self.splitter, showSearch=True)
        self.propertyPanel.setMinimumWidth(240)

        self.splitter.addWidget(self.layerPanel)
        self.splitter.addWidget(viewport_container)
        self.splitter.addWidget(self.propertyPanel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([260, 460, 350])
        root.addWidget(self.splitter, 1)

        self.measureTool = MeasureTool(self.sceneView, unit="m", parent=self)
        self.measureTool.measurementChanged.connect(self._on_measure_changed)

        self.streamController = PointCloudStreamController(
            self.sceneView,
            parent=self,
            budget=RenderBudget(
                chunk_points=25_000,
                first_frame_points=10_000,
                max_queue_chunks=4,
                max_queue_bytes=16 * 1024 * 1024,
                max_cpu_resident_bytes=64 * 1024 * 1024,
                max_gpu_resident_bytes=64 * 1024 * 1024,
                max_upload_chunks_per_tick=2,
            ),
        )
        self.streamController.firstFrameReady.connect(self._on_stream_first_frame)
        self.streamController.progressChanged.connect(self._on_stream_progress)
        self.streamController.streamFinished.connect(self._on_stream_finished)
        self.streamController.streamFailed.connect(self._on_stream_failed)
        self._stream_sample_path: Optional[Path] = None

        self.statusBar = StatusBar(self)
        self.backendBadge = StatusBadge(
            "降级模式（无 Vispy）" if self.sceneView.is_degraded else "Vispy 渲染",
            level=StatusLevel.WARNING if self.sceneView.is_degraded else StatusLevel.SUCCESS,
            parent=self.statusBar,
        )
        self.infoLabel = CaptionLabel("就绪", self.statusBar)
        self.statusBar.addWidget(self.backendBadge)
        self.statusBar.addWidget(self.infoLabel, stretch=1)
        root.addWidget(self.statusBar)

        self.sceneView.layersChanged.connect(self._update_status_summary)
        designTokens.subscribe(self, self._apply_style)
        self._apply_style()

        if autoLoadSamples:
            self.loadAllSamples()

    def _apply_style(self, *_args):
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.setStyleSheet(f"#SceneViewerPage {{ background-color: {bg}; }}")
        self.commandBar.setStyleSheet(
            f"CommandBar {{ background-color: {surface}; border: 1px solid {border}; border-radius: 6px; }}"
        )
        self.infoLabel.setStyleSheet(f"color: {fg}; background: transparent;")
        self.sceneView.set_theme(isDarkThemeMode())

    def clearScene(self) -> None:
        self.streamController.clear_all()
        self.sceneView.clear_scene()
        self._update_status_summary()

    def loadStreamSample(self, *, num_points: int = 80_000):
        """增量入口：通过独立控制器流式加载分块二进制 PCD，不影响默认五类样例。"""
        if self._stream_sample_path is None or not self._stream_sample_path.exists():
            self._stream_sample_path = Path(self._temp_dir.name) / "stream_sample.pcd"
            generate_synthetic_binary_pcd(self._stream_sample_path, num_points, seed=42)
        self.infoLabel.setText(f"分块加载中：{self._stream_sample_path.name}")
        return self.streamController.start_stream(
            self._stream_sample_path,
            ReadOptions(sample_step=1),
            fit=True,
        )

    def _on_stream_first_frame(self, job_id: str, _layer_id: str, elapsed_ms: float) -> None:
        self.infoLabel.setText(f"分块首块到达 ({elapsed_ms:.1f} ms，非已呈现帧) · {job_id}")

    def _on_stream_progress(self, job_id: str, loaded: int, total: int, fraction: float) -> None:
        self.infoLabel.setText(f"分块加载 {fraction * 100:.0f}% ({loaded:,}/{total:,}) · {job_id}")

    def _on_stream_finished(self, job_id: str, _layer_id: str, metrics: StreamMetrics) -> None:
        self.infoLabel.setText(
            f"分块完成 {job_id} · {metrics.loaded_point_count:,} 点 · 首块 {metrics.first_chunk_ms or metrics.first_frame_ms or 0:.1f} ms"
        )

    def _on_stream_failed(self, job_id: str, _source: str, reason: str) -> None:
        self.infoLabel.setText(f"分块失败 {job_id}: {reason}")

    def loadAllSamples(self) -> None:
        self.streamController.clear_all()
        self.sceneView.clear_scene()
        # Synchronous read + add_asset guarantees deterministic offscreen & preview loading
        from qfluentwidgets import read_asset

        placements = [
            ("pcd", ReadOptions(sample_step=1), LayerTransform(position=(-3.0, 0.0, 0.0))),
            ("stl", ReadOptions(), LayerTransform(position=(0.0, 0.0, 0.0))),
            ("ply", ReadOptions(), LayerTransform(position=(2.2, 0.0, 0.0))),
            ("glb", ReadOptions(), LayerTransform(position=(0.0, 2.5, 0.0))),
            ("png", ReadOptions(image_plane_scale=0.02, image_plane="xz"), LayerTransform(position=(3.8, 0.0, 0.0))),
        ]
        for key, opts, xform in placements:
            asset = read_asset(self._samples[key], opts)
            self.sceneView.add_asset(asset, transform=xform, fit=(key == "png"))
        self._update_status_summary()

    def _tint_selected_height(self) -> None:
        lid = self.sceneView.selected_layer_id
        if not lid:
            return
        try:
            self.sceneView.set_color_mode(lid, ColorMode.HEIGHT)
        except ValueError as exc:
            self.infoLabel.setText(str(exc))

    def resetSelectedMaterial(self) -> None:
        lid = self.sceneView.selected_layer_id
        if lid:
            self.sceneView.reset_material(lid)

    def runDemoMeasure(self) -> None:
        self.measureTool.clear()
        self.measureTool.add_point((0.0, 0.0, 0.0))
        self.measureTool.add_point((3.0, 0.0, 0.0))
        self.measureTool.add_point((3.0, 4.0, 0.0))

    def _on_measure_changed(self, summary: dict) -> None:
        self.infoLabel.setText(
            f"测距：{summary['point_count']} 点 · 累计 {summary['formatted_total']}"
        )

    def _update_status_summary(self) -> None:
        layers = self.sceneView.layers()
        vis = sum(1 for item in layers if item.visible)
        self.infoLabel.setText(
            f"{len(layers)} 个图层 · {vis} 个可见 · 后端 {self.sceneView.render_backend}"
        )

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        try:
            self.propertyPanel.shutdown()
        except Exception:
            pass
        try:
            self.layerPanel.unbind_scene()
        except Exception:
            pass
        try:
            self.measureTool.destroy()
        except Exception:
            pass
        try:
            self.streamController.shutdown()
        except Exception:
            pass
        try:
            self.sceneView.shutdown()
        except Exception:
            pass
        try:
            self._temp_dir.cleanup()
        except Exception:
            pass

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)
