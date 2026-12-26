# coding:utf-8
"""
M15 真实表面拾取与测量交互独立示例

可从仓库根目录直接启动：
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe examples/vispy/m15_surface_pick_demo.py

无 GPU 离屏冒烟：
    QT_QPA_PLATFORM=offscreen PYTHONPATH=. python examples/vispy/m15_surface_pick_demo.py --smoke

演示内容：
- 真实三角网格（含旋转与非均匀缩放）、双层遮挡、半透明玻璃层、采样点云（粗层近似标记）与图片平面
- 拾取模式切换：自动 / 水平面 / 网格 / 点云
- 测量模式切换：距离 / 角度 / 面积（含共面性与自交提示）
- 交互模式切换：单选/多选 / 框选 / 测量 / 三维标注 / 漫游
- 剖切面控制：启用后自动穿透被剖切掉的前层命中后层
- 坐标变换操控与撤销
- 主从双视口联动（从视图仅同步中心与距离，保留顶视图朝向）
"""

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    AssetFormat,
    AxisIndicator,
    BodyLabel,
    CaptionLabel,
    CheckBox,
    ComboBox,
    DensityMode,
    ImagePlaneData,
    LayerPanel,
    LayerTransform,
    MeasureTool,
    MeshData,
    PointCloudData,
    PushButton,
    ScaleBar,
    SceneAsset,
    SemanticColor,
    Slider,
    StatusBadge,
    StatusBar,
    StatusLevel,
    SubMeshData,
    Theme,
    ViewCube,
    VispySceneView,
    colorToQss,
    designTokens,
    isDarkThemeMode,
    semanticColor,
    setDensity,
    setTheme,
)
from qfluentwidgets.components.vispy.scene_interaction import (
    AnnotationManager,
    ClipPlaneController,
    MultiViewportSync,
    TransformGizmoController,
    ViewportInteractionController,
)
from qfluentwidgets.components.vispy.surface_picker import (
    PickMode,
    PickOptions,
    SurfacePicker,
)


def _make_quad_mesh(name: str, z: float, half: float, color) -> SceneAsset:
    verts = np.array(
        [
            [-half, -half, z],
            [half, -half, z],
            [half, half, z],
            [-half, half, z],
        ],
        dtype=np.float32,
    )
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    translucent = color[3] < 0.99
    sub = SubMeshData(name=name, vertices=verts, faces=faces, color=color, translucent=translucent)
    return SceneAsset(
        asset_format=AssetFormat.STL,
        source=f"synthetic://{name}",
        name=name,
        payload=MeshData(submeshes=[sub]),
    )


def _make_sample_pointcloud() -> SceneAsset:
    xs = np.linspace(-2.5, 2.5, 11)
    ys = np.linspace(-2.5, 2.5, 11)
    gx, gy = np.meshgrid(xs, ys)
    gz = 0.35 * np.sin(gx) * np.cos(gy) + 0.5
    xyz = np.column_stack((gx.ravel(), gy.ravel(), gz.ravel())).astype(np.float32)
    return SceneAsset(
        asset_format=AssetFormat.PCD,
        source="synthetic://sampled_cloud",
        name="采样点云(step=2)",
        payload=PointCloudData(
            xyz=xyz,
            raw_point_count=len(xyz) * 2,
            sample_step=2,
        ),
        metadata={"is_coarse_lod": True},
    )


def _make_sample_image_plane() -> SceneAsset:
    rgba = np.zeros((16, 16, 4), dtype=np.uint8)
    rgba[:, :, 0] = 60
    rgba[:, :, 1] = 170
    rgba[:, :, 2] = 240
    rgba[:, :, 3] = 255
    rgba[:8, :8, 0] = 245
    rgba[:8, :8, 1] = 120
    rgba[:8, :8, 2] = 70
    corners = np.array(
        [
            [3.2, -1.5, 0.0],
            [5.2, -1.5, 0.0],
            [5.2, 0.5, 0.0],
            [3.2, 0.5, 0.0],
        ],
        dtype=np.float32,
    )
    return SceneAsset(
        asset_format=AssetFormat.IMAGE,
        source="synthetic://image_plane",
        name="标定图片平面",
        payload=ImagePlaneData(rgba=rgba, width=16, height=16, has_alpha=False, corners=corners),
    )


class M15SurfacePickDemo(QWidget):
    """M15 真实表面拾取、测量与多视口联动演示窗口"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("M15 真实表面拾取与测量交互示例")
        self.resize(1360, 820)
        self.setObjectName("m15SurfacePickDemo")
        self.setAttribute(Qt.WA_StyledBackground, True)

        # 主/从双视口
        self.sceneView = VispySceneView(self)
        self.secondaryView = VispySceneView(self)

        # M15 核心与扩展控制器
        self.picker = SurfacePicker(self.sceneView, parent=self)
        self.measureTool = MeasureTool(
            self.sceneView,
            unit="m",
            unit_scale=1.0,
            unit_source="synthetic_demo",
            pick_mode=PickMode.AUTO,
            measurement_mode="distance",
            parent=self,
        )
        # 共享同一个 picker 以便剖切/不可选规则统一生效
        self.measureTool._picker = self.picker
        self.annotations = AnnotationManager(self.sceneView, parent=self)
        self.clipController = ClipPlaneController(self.sceneView, self.picker, parent=self)
        self.gizmo = TransformGizmoController(self.sceneView, parent=self)
        self.viewportSync = MultiViewportSync(
            sync_camera=True,
            sync_selection=True,
            sync_visibility=True,
            parent=self,
        )
        self.interaction = ViewportInteractionController(
            self.sceneView,
            picker=self.picker,
            measure_tool=self.measureTool,
            annotation_manager=self.annotations,
            parent=self,
        )

        # 辅助控件
        self.layerPanel = LayerPanel(self.sceneView, self)
        self.axisIndicator = AxisIndicator(self.sceneView, self)
        self.viewCube = ViewCube(self.sceneView, self)
        self.scaleBar = ScaleBar(self.sceneView, unit="m", parent=self)
        self.statusBar = StatusBar(self)
        self.backendBadge = StatusBadge(
            "降级模式" if self.sceneView.is_degraded else "Vispy 就绪",
            StatusLevel.WARNING if self.sceneView.is_degraded else StatusLevel.SUCCESS,
            parent=self.statusBar,
        )
        self.infoLabel = CaptionLabel("", self.statusBar)
        self.statusBar.addWidget(self.backendBadge)
        self.statusBar.addWidget(self.infoLabel, stretch=1)

        self.front_layer_id = ""
        self.rear_layer_id = ""
        self.glass_layer_id = ""
        self.cloud_layer_id = ""
        self.image_layer_id = ""

        self._build_ui()
        designTokens.subscribe(self, self._apply_theme)
        self._apply_theme()
        self._populate_scene()
        self._bind_signals()
        self._setup_viewport_sync()
        self._update_status("就绪：可切换拾取/测量/交互模式，拖动滑块测试剖切穿透。")

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # 顶部控制栏
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        toolbar.addWidget(CaptionLabel("拾取:", self))
        self.pickModeCombo = ComboBox(self)
        self.pickModeCombo.addItem("自动 (网格/点云)", userData=PickMode.AUTO.value)
        self.pickModeCombo.addItem("水平面 Z=0", userData=PickMode.PLANE.value)
        self.pickModeCombo.addItem("仅网格表面", userData=PickMode.MESH.value)
        self.pickModeCombo.addItem("仅点云", userData=PickMode.POINTCLOUD.value)
        toolbar.addWidget(self.pickModeCombo)

        toolbar.addWidget(CaptionLabel("测量:", self))
        self.measureModeCombo = ComboBox(self)
        self.measureModeCombo.addItem("距离", userData="distance")
        self.measureModeCombo.addItem("夹角", userData="angle")
        self.measureModeCombo.addItem("面积", userData="area")
        toolbar.addWidget(self.measureModeCombo)

        toolbar.addWidget(CaptionLabel("交互:", self))
        self.interactionModeCombo = ComboBox(self)
        self.interactionModeCombo.addItem("单选/多选", userData="select")
        self.interactionModeCombo.addItem("框选", userData="box_select")
        self.interactionModeCombo.addItem("测量加点", userData="measure")
        self.interactionModeCombo.addItem("三维标注", userData="annotate")
        self.interactionModeCombo.addItem("漫游", userData="orbit")
        toolbar.addWidget(self.interactionModeCombo)

        self.translucentCheck = CheckBox("允许拾取透明层", self)
        toolbar.addWidget(self.translucentCheck)

        self.clipCheck = CheckBox("启用 Z 剖切", self)
        toolbar.addWidget(self.clipCheck)
        self.clipSlider = Slider(Qt.Horizontal, self)
        self.clipSlider.setRange(-20, 40)
        self.clipSlider.setValue(30)
        self.clipSlider.setFixedWidth(120)
        toolbar.addWidget(self.clipSlider)
        self.clipValueLabel = CaptionLabel("Z >= 3.0m", self)
        toolbar.addWidget(self.clipValueLabel)

        self.btnMoveX = PushButton("前层 +X", self)
        self.btnUndoGizmo = PushButton("撤销变换", self)
        self.btnClearMeasure = PushButton("清空测量", self)
        self.btnTheme = PushButton("切换主题", self)
        for btn in (self.btnMoveX, self.btnUndoGizmo, self.btnClearMeasure, self.btnTheme):
            toolbar.addWidget(btn)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        # 中部拆分：图层面板 + 主视口 + 从视口
        splitter = QSplitter(Qt.Horizontal, self)
        splitter.setObjectName("m15Splitter")
        splitter.setHandleWidth(4)
        splitter.addWidget(self.layerPanel)

        mainWrap = QWidget(self)
        mainWrap.setObjectName("m15MainWrap")
        mainLayout = QVBoxLayout(mainWrap)
        mainLayout.setContentsMargins(0, 0, 0, 0)
        mainLayout.addWidget(self.sceneView, 1)
        overlayBar = QHBoxLayout()
        overlayBar.addWidget(self.axisIndicator)
        overlayBar.addWidget(self.viewCube)
        overlayBar.addWidget(self.scaleBar)
        overlayBar.addStretch(1)
        mainLayout.addLayout(overlayBar)
        splitter.addWidget(mainWrap)

        secWrap = QWidget(self)
        secWrap.setObjectName("m15SecWrap")
        secLayout = QVBoxLayout(secWrap)
        secLayout.setContentsMargins(0, 0, 0, 0)
        secLayout.addWidget(CaptionLabel("联动从视口（顶视：同步中心与距离）", secWrap))
        secLayout.addWidget(self.secondaryView, 1)
        splitter.addWidget(secWrap)

        splitter.setSizes([250, 740, 340])
        root.addWidget(splitter, 1)

        # 底部状态与读数
        self.readoutLabel = BodyLabel("拾取结果: - | 测量: -", self)
        root.addWidget(self.readoutLabel)
        root.addWidget(self.statusBar)

    def _apply_theme(self, *_args) -> None:
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        handle = colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, widget=self))
        self.setStyleSheet(
            f"""
            QWidget#m15SurfacePickDemo {{
                background-color: {bg};
                color: {fg};
            }}
            QWidget#m15MainWrap, QWidget#m15SecWrap {{
                background-color: transparent;
            }}
            QSplitter#m15Splitter::handle {{
                background-color: {handle};
            }}
            """
        )
        self.sceneView.set_theme(isDarkThemeMode())
        self.secondaryView.set_theme(isDarkThemeMode())

    def _populate_scene(self) -> None:
        rear_asset = _make_quad_mesh("后层网格", z=0.0, half=2.2, color=(0.25, 0.55, 0.90, 1.0))
        front_asset = _make_quad_mesh("前层网格(非均匀缩放)", z=0.0, half=1.2, color=(0.92, 0.45, 0.25, 1.0))
        glass_asset = _make_quad_mesh("透明玻璃层", z=2.8, half=1.8, color=(0.45, 0.90, 0.95, 0.35))
        cloud_asset = _make_sample_pointcloud()
        image_asset = _make_sample_image_plane()

        front_xf = LayerTransform(position=(0.0, 0.0, 1.5), rotation_deg=(0.0, 15.0, 0.0), scale=(1.2, 0.8, 1.0))
        self.rear_layer_id = self.sceneView.add_asset(rear_asset)
        self.front_layer_id = self.sceneView.add_asset(front_asset, transform=front_xf)
        self.glass_layer_id = self.sceneView.add_asset(glass_asset)
        self.cloud_layer_id = self.sceneView.add_asset(cloud_asset)
        self.image_layer_id = self.sceneView.add_asset(image_asset)

        # 从视口镜像同一组图层（保持顶视）
        self.secondaryView.add_asset(rear_asset)
        self.secondaryView.add_asset(front_asset, transform=front_xf)
        self.secondaryView.add_asset(glass_asset)
        self.secondaryView.add_asset(cloud_asset)
        self.secondaryView.add_asset(image_asset)

        self.sceneView.set_camera_state(center=(0.0, 0.0, 1.0), distance=12.0, elevation=32.0, azimuth=38.0, fov=45.0)
        self.secondaryView.set_view("top")
        self.secondaryView.set_camera_state(center=(0.0, 0.0, 1.0), distance=12.0, fov=0.0)
        self.gizmo.attach_layer(self.front_layer_id)

    def _setup_viewport_sync(self) -> None:
        self.viewportSync.add_viewport(self.sceneView, sync_orientation=True, sync_zoom=True)
        # 从视图保持顶视朝向，仅同步中心与缩放距离
        self.viewportSync.add_viewport(self.secondaryView, sync_orientation=False, sync_zoom=True)

    def _bind_signals(self) -> None:
        self.pickModeCombo.currentIndexChanged.connect(self._apply_pick_options)
        self.translucentCheck.toggled.connect(self._apply_pick_options)
        self.measureModeCombo.currentIndexChanged.connect(
            lambda: self.measureTool.set_measurement_mode(self.measureModeCombo.currentData())
        )
        self.interactionModeCombo.currentIndexChanged.connect(
            lambda: self.interaction.set_mode(self.interactionModeCombo.currentData())
        )
        self.clipCheck.toggled.connect(self._apply_clip_plane)
        self.clipSlider.valueChanged.connect(self._apply_clip_plane)
        self.btnMoveX.clicked.connect(lambda: self.gizmo.apply_axis_delta("x", 0.5, mode="translate"))
        self.btnUndoGizmo.clicked.connect(self.gizmo.undo)
        self.btnClearMeasure.clicked.connect(self.measureTool.clear)
        self.btnTheme.clicked.connect(lambda: setTheme(Theme.LIGHT if isDarkThemeMode() else Theme.DARK))

        self.interaction.pickCompleted.connect(self._on_pick_result)
        self.interaction.boxSelectCompleted.connect(self._on_box_select)
        self.measureTool.measurementChanged.connect(self._on_measure_changed)

    def _apply_pick_options(self) -> None:
        mode_val = self.pickModeCombo.currentData()
        mode = PickMode(mode_val)
        opts = PickOptions(
            mode=mode,
            include_translucent=self.translucentCheck.isChecked(),
            point_radius_px=10.0,
        )
        self.measureTool.set_pick_mode(mode)
        self.interaction.set_pick_options(opts)
        self._update_status(f"拾取模式已切换为: {mode.value}，允许透明层={opts.include_translucent}")

    def _apply_clip_plane(self) -> None:
        z_val = self.clipSlider.value() / 10.0
        enabled = self.clipCheck.isChecked()
        self.clipValueLabel.setText(f"Z <= {z_val:.1f}m" if enabled else "未启用")
        if enabled:
            # 保留 Z <= z_val（即法向 -Z）
            self.clipController.set_axis_plane("z", z_val, name="demo_z", flip=True, enabled=True)
            self._update_status(f"已启用 Z 剖切（保留 Z <= {z_val:.1f}m）")
        else:
            self.clipController.set_plane_enabled("demo_z", False)
            self._update_status("已关闭 Z 剖切")

    def _on_pick_result(self, res) -> None:
        if not res.hit:
            self.readoutLabel.setText(f"拾取未命中 ({res.reason})")
            return
        approx = " [近似/粗层]" if res.approximate else ""
        self.readoutLabel.setText(
            f"命中 {res.layer_id} idx={res.primitive_index} "
            f"pos=({res.position[0]:.2f}, {res.position[1]:.2f}, {res.position[2]:.2f}) "
            f"d={res.distance:.2f}{approx}"
        )

    def _on_box_select(self, res) -> None:
        self._update_status(f"框选完成：图层={res.layer_ids} 总计={res.total_count} 项")

    def _on_measure_changed(self, summary: dict) -> None:
        mode = summary.get("measurement_mode", "distance")
        if mode == "distance":
            msg = f"测距: {summary.get('formatted_total', '-')}"
        elif mode == "angle":
            ang = summary.get("angle")
            msg = f"夹角: {ang.angle_deg:.2f}°" if ang and ang.valid else "夹角: 需 3 点"
        else:
            msg = f"面积: {summary.get('formatted_area', '需 3 点')}"
        warns = summary.get("warnings") or []
        if warns:
            msg += f" | 警告: {'; '.join(warns)}"
        self.readoutLabel.setText(msg)

    def _update_status(self, text: str) -> None:
        suffix = "（降级模式：无 Vispy）" if self.sceneView.is_degraded else ""
        self.infoLabel.setText(f"{text}{suffix}")

    def closeEvent(self, event) -> None:
        self.interaction.destroy()
        self.viewportSync.destroy()
        self.gizmo.destroy()
        self.clipController.destroy()
        self.annotations.destroy()
        self.measureTool.destroy()
        self.picker.destroy()
        self.sceneView.shutdown()
        self.secondaryView.shutdown()
        super().closeEvent(event)


def main() -> int:
    parser = argparse.ArgumentParser(description="M15 真实表面拾取与测量交互示例")
    parser.add_argument("--smoke", action="store_true", help="离屏冒烟后立即退出")
    args = parser.parse_args()

    app = QApplication.instance() or QApplication(sys.argv)
    setDensity(DensityMode.STANDARD)
    win = M15SurfacePickDemo()
    win.show()
    app.processEvents()
    if args.smoke:
        win.close()
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
