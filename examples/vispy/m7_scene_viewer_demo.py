# coding:utf-8
"""
M7 工程可视化组合示例

可从仓库根目录直接启动：
    python examples/vispy/m7_scene_viewer_demo.py

运行时在临时目录合成五类测试样例（PCD / STL / PLY / GLB / PNG），
演示多格式混合显示、显隐切换、定位适配、变换、临时改色与材质恢复、
视角立方体/坐标轴/比例尺联动、测距与清除、移除/清空以及无 Vispy 降级状态提示。
"""

import json
from pathlib import Path
import struct
import sys
import tempfile
from typing import Dict

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets import (
    Action,
    AxisIndicator,
    ColorMode,
    CommandBar,
    DensityMode,
    FluentIcon,
    LayerPanel,
    LayerTransform,
    MeasureTool,
    ReadOptions,
    ScaleBar,
    ScenePropertyPanel,
    StatusBadge,
    StatusBar,
    StatusLevel,
    Theme,
    SemanticColor,
    ViewCube,
    VispySceneView,
    colorToQss,
    designTokens,
    isDarkThemeMode,
    semanticColor,
    setDensity,
    setTheme,
)


def _write_synthetic_pcd(path: Path) -> Path:
    """合成带 RGB 与 intensity 的 ASCII PCD 点云"""
    xs, ys = np.meshgrid(np.linspace(-2.0, 2.0, 10), np.linspace(-2.0, 2.0, 10))
    xs = xs.ravel()
    ys = ys.ravel()
    zs = 0.5 * np.sin(xs) + 0.5 * np.cos(ys)
    lines = [
        "# .PCD v0.7 - Synthetic demo point cloud",
        "VERSION 0.7",
        "FIELDS x y z rgb intensity",
        "SIZE 4 4 4 4 4",
        "TYPE F F F F F",
        "COUNT 1 1 1 1 1",
        f"WIDTH {len(xs)}",
        "HEIGHT 1",
        "VIEWPOINT 0 0 0 1 0 0 0",
        f"POINTS {len(xs)}",
        "DATA ascii",
    ]
    for i, (x, y, z) in enumerate(zip(xs, ys, zs)):
        r = int(np.clip((x + 2.0) / 4.0 * 255, 0, 255))
        g = int(np.clip((y + 2.0) / 4.0 * 255, 0, 255))
        b = int(np.clip((z + 1.0) / 2.0 * 255, 0, 255))
        packed_u32 = (r << 16) | (g << 8) | b
        packed_f32 = struct.unpack("<f", struct.pack("<I", packed_u32))[0]
        intensity = float(i) / float(max(1, len(xs) - 1))
        lines.append(f"{x:.4f} {y:.4f} {z:.4f} {packed_f32:.8e} {intensity:.4f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _write_synthetic_stl(path: Path) -> Path:
    """合成 Binary STL 立方体"""
    v = np.array(
        [
            [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
            [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],
        ],
        dtype=np.float32,
    )
    tris = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3),
        (1, 2, 6), (1, 6, 5),
    ]
    buf = bytearray(80)
    buf[0:14] = b"Synthetic Cube"
    buf.extend(struct.pack("<I", len(tris)))
    for i0, i1, i2 in tris:
        p0, p1, p2 = v[i0], v[i1], v[i2]
        n = np.cross(p1 - p0, p2 - p0)
        ln = np.linalg.norm(n)
        if ln > 1e-8:
            n = n / ln
        buf.extend(struct.pack("<12fH", n[0], n[1], n[2], *p0, *p1, *p2, 0))
    path.write_bytes(bytes(buf))
    return path


def _write_synthetic_ply(path: Path) -> Path:
    """合成带顶点色的 ASCII PLY 三棱锥"""
    text = "\n".join([
        "ply",
        "format ascii 1.0",
        "comment synthetic colored pyramid",
        "element vertex 4",
        "property float x",
        "property float y",
        "property float z",
        "property uchar red",
        "property uchar green",
        "property uchar blue",
        "element face 4",
        "property list uchar int vertex_indices",
        "end_header",
        "0.0 0.0 0.0 255 64 64",
        "1.2 0.0 0.0 64 220 96",
        "0.6 1.2 0.0 64 128 255",
        "0.6 0.4 1.5 255 210 64",
        "3 0 2 1",
        "3 0 1 3",
        "3 1 2 3",
        "3 2 0 3",
        "",
    ])
    path.write_text(text, encoding="utf-8")
    return path


def _make_png_bytes(width: int = 64, height: int = 48, alpha: bool = True) -> bytes:
    """生成带方向标记与可选透明通道的 PNG 字节"""
    from PySide6.QtCore import QBuffer, QIODevice

    img = QImage(width, height, QImage.Format_RGBA8888)
    img.fill(QColor(30, 90, 160, 190 if alpha else 255))
    painter = QPainter(img)
    painter.fillRect(0, 0, width // 2, height // 2, QColor(235, 95, 70, 220 if alpha else 255))
    painter.fillRect(width // 2, height // 2, width // 2, height // 2, QColor(70, 200, 120, 160 if alpha else 255))
    painter.setPen(QColor(255, 255, 255, 255))
    painter.drawText(6, 18, "TOP")
    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def _write_synthetic_glb(path: Path) -> Path:
    """合成静态 glTF 2.0 GLB：双层级节点 + 不透明子网格 + 半透明子网格 + 内嵌纹理"""
    # 简单的单三角形与双三角形四边形数据
    quad_pos = np.array(
        [[-0.5, -0.5, 0.0], [0.5, -0.5, 0.0], [0.5, 0.5, 0.0], [-0.5, 0.5, 0.0]],
        dtype=np.float32,
    )
    quad_uv = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=np.float32)
    quad_idx = np.array([0, 1, 2, 0, 2, 3], dtype=np.uint16)

    tex_bytes = _make_png_bytes(32, 32, alpha=True)

    blob = bytearray()

    def append_bytes(data: bytes) -> tuple:
        while len(blob) % 4 != 0:
            blob.append(0)
        offset = len(blob)
        blob.extend(data)
        return offset, len(data)

    pos_off, pos_len = append_bytes(quad_pos.tobytes())
    uv_off, uv_len = append_bytes(quad_uv.tobytes())
    idx_off, idx_len = append_bytes(quad_idx.tobytes())
    tex_off, tex_len = append_bytes(tex_bytes)

    gltf = {
        "asset": {"version": "2.0", "generator": "PySide6-Fluent-Widgets M7 Demo"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"name": "RootGroup", "translation": [0.0, 0.5, 0.0], "children": [1, 2, 3]},
            {"name": "OpaquePlate", "mesh": 0, "translation": [-1.2, 0.0, 0.0]},
            {"name": "TranslucentShield", "mesh": 1, "translation": [0.0, 0.3, 0.0]},
            {"name": "TexturedPanel", "mesh": 2, "translation": [1.2, 0.0, 0.0]},
        ],
        "meshes": [
            {"primitives": [{"attributes": {"POSITION": 0}, "indices": 2, "material": 0}]},
            {"primitives": [{"attributes": {"POSITION": 0}, "indices": 2, "material": 1}]},
            {"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 2}]},
        ],
        "materials": [
            {"name": "Steel", "pbrMetallicRoughness": {"baseColorFactor": [0.25, 0.55, 0.9, 1.0]}},
            {"name": "Glass", "alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorFactor": [0.2, 0.9, 0.7, 0.45]}},
            {"name": "Badge", "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "baseColorTexture": {"index": 0}}},
        ],
        "textures": [{"source": 0}],
        "images": [{"bufferView": 3, "mimeType": "image/png"}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_off, "byteLength": pos_len},
            {"buffer": 0, "byteOffset": uv_off, "byteLength": uv_len},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": idx_len},
            {"buffer": 0, "byteOffset": tex_off, "byteLength": tex_len},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC2"},
            {"bufferView": 2, "componentType": 5123, "count": 6, "type": "SCALAR"},
        ],
        "buffers": [{"byteLength": len(blob)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    while len(blob) % 4 != 0:
        blob.append(0)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(blob)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    json_chunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    bin_chunk = struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    path.write_bytes(header + json_chunk + bin_chunk)
    return path


def _write_synthetic_png(path: Path) -> Path:
    path.write_bytes(_make_png_bytes(120, 80, alpha=True))
    return path


def generate_synthetic_samples(output_dir: Path) -> Dict[str, Path]:
    """生成五类合成三维测试样例（含中文目录/文件名测试友好）"""
    output_dir.mkdir(parents=True, exist_ok=True)
    return {
        "pcd": _write_synthetic_pcd(output_dir / "示例点云.pcd"),
        "stl": _write_synthetic_stl(output_dir / "示例立方体.stl"),
        "ply": _write_synthetic_ply(output_dir / "彩色三棱锥.ply"),
        "glb": _write_synthetic_glb(output_dir / "组合模型.glb"),
        "png": _write_synthetic_png(output_dir / "参考标定图.png"),
    }


class M7SceneViewerDemo(QWidget):
    """M7 工程可视化组合示例窗口"""

    def __init__(self, temp_dir: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("PySide6-Fluent-Widgets · M7 工程可视化示例")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(1160, 720)
        self._sample_dir = temp_dir
        self._samples = generate_synthetic_samples(temp_dir)
        self._density_cycle = [DensityMode.STANDARD, DensityMode.COMPACT, DensityMode.COMFORTABLE]
        self._density_idx = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # 顶部命令栏
        self.commandBar = CommandBar(self)
        self.commandBar.setAttribute(Qt.WA_StyledBackground, True)
        self.commandBar.addAction(Action(FluentIcon.ADD, "加载五类样例", triggered=self.load_all_samples))
        self.commandBar.addAction(Action(FluentIcon.FIT_PAGE, "适配可见", triggered=lambda: self.sceneView.fit_visible()))
        self.commandBar.addSeparator()
        self.commandBar.addAction(Action(FluentIcon.VIEW, "顶视", triggered=lambda: self.sceneView.set_view("top")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "前视", triggered=lambda: self.sceneView.set_view("front")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "侧视", triggered=lambda: self.sceneView.set_view("side")))
        self.commandBar.addAction(Action(FluentIcon.VIEW, "自由", triggered=lambda: self.sceneView.set_view("free")))
        self.commandBar.addSeparator()
        self.commandBar.addAction(Action(FluentIcon.SYNC, "高度着色", triggered=self._tint_selected_height))
        self.commandBar.addAction(Action(FluentIcon.UPDATE, "恢复材质", triggered=self._reset_selected_material))
        self.commandBar.addAction(Action(FluentIcon.ADD_TO, "示例测距", triggered=self._run_demo_measure))
        self.commandBar.addAction(Action(FluentIcon.CLOSE, "清除测距", triggered=lambda: self.measureTool.clear()))
        self.commandBar.addAction(Action(FluentIcon.DELETE, "清空场景", triggered=lambda: self.sceneView.clear_scene()))
        self.commandBar.addSeparator()
        self.commandBar.addAction(Action(FluentIcon.SYNC, "切换主题", triggered=self._toggle_theme))
        self.commandBar.addAction(Action(FluentIcon.SYNC, "切换密度", triggered=self._cycle_density))
        root.addWidget(self.commandBar)

        # 中间主工作区（三栏：图层 | 视口 + 视角辅助 | 属性）
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)

        self.sceneView = VispySceneView(self.splitter)
        self.layerPanel = LayerPanel(self.sceneView, self.splitter)
        self.layerPanel.setMinimumWidth(240)

        viewport_container = QWidget(self.splitter)
        vp_layout = QVBoxLayout(viewport_container)
        vp_layout.setContentsMargins(0, 0, 0, 0)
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
        self.propertyPanel.setMinimumWidth(260)

        self.splitter.addWidget(self.layerPanel)
        self.splitter.addWidget(viewport_container)
        self.splitter.addWidget(self.propertyPanel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([280, 560, 300])
        root.addWidget(self.splitter, 1)

        # 测量控制器
        self.measureTool = MeasureTool(self.sceneView, unit="m", parent=self)
        self.measureTool.measurementChanged.connect(self._on_measure_changed)

        # 底部状态栏
        self.statusBar = StatusBar(self)
        self.backendBadge = StatusBadge(
            "降级模式（无 Vispy）" if self.sceneView.is_degraded else "Vispy 渲染",
            level=StatusLevel.WARNING if self.sceneView.is_degraded else StatusLevel.SUCCESS,
            parent=self.statusBar,
        )
        self.infoLabel = QLabel("就绪：点击「加载五类样例」开始体验", self.statusBar)
        self.statusBar.addWidget(self.backendBadge)
        self.statusBar.addWidget(self.infoLabel, stretch=1)
        root.addWidget(self.statusBar)

        self.sceneView.loadFinished.connect(self._on_load_finished)
        self.sceneView.loadFailed.connect(self._on_load_failed)
        self.sceneView.layersChanged.connect(self._update_status_summary)

        designTokens.subscribe(self, self._apply_theme)
        self._apply_theme()

        # 默认加载五类合成样例
        self.load_all_samples()

    def _apply_theme(self, *_args) -> None:
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        surface = colorToQss(semanticColor(SemanticColor.BG_ALT, widget=self))
        border = colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, widget=self))
        text_fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.setStyleSheet(f"M7SceneViewerDemo {{ background-color: {bg}; }}")
        self.commandBar.setStyleSheet(
            f"CommandBar {{ background-color: {surface}; border: 1px solid {border}; border-radius: 6px; }}"
        )
        self.infoLabel.setStyleSheet(f"color: {text_fg}; background: transparent;")
        self.sceneView.set_theme(isDarkThemeMode())

    def load_all_samples(self) -> None:
        self.sceneView.clear_scene()
        self.sceneView.load_file(
            self._samples["pcd"],
            ReadOptions(sample_step=1),
            transform=LayerTransform(position=(-3.0, 0.0, 0.0)),
        )
        self.sceneView.load_file(
            self._samples["stl"],
            transform=LayerTransform(position=(0.0, 0.0, 0.0)),
        )
        self.sceneView.load_file(
            self._samples["ply"],
            transform=LayerTransform(position=(2.2, 0.0, 0.0)),
        )
        self.sceneView.load_file(
            self._samples["glb"],
            transform=LayerTransform(position=(0.0, 2.5, 0.0)),
        )
        self.sceneView.load_file(
            self._samples["png"],
            ReadOptions(image_plane_scale=0.02, image_plane="xz"),
            transform=LayerTransform(position=(3.8, 0.0, 0.0)),
            fit=True,
        )

    def _on_load_finished(self, job_id: str, layer_id: str) -> None:
        info = self.sceneView.get_layer(layer_id)
        name = info.name if info else layer_id
        self.infoLabel.setText(f"已加载：{name}（{job_id} -> {layer_id}）")

    def _on_load_failed(self, job_id: str, source: str, reason: str, hint: str) -> None:
        self.infoLabel.setText(f"加载失败：{reason} {hint}".strip())

    def _update_status_summary(self) -> None:
        layers = self.sceneView.layers()
        vis = sum(1 for item in layers if item.visible)
        stats = self.sceneView.get_resource_stats()
        self.infoLabel.setText(
            f"{len(layers)} 个图层 · {vis} 个可见 · 活跃对象 {stats['active_visuals']} · 后端 {self.sceneView.render_backend}"
        )

    def _tint_selected_height(self) -> None:
        lid = self.sceneView.selected_layer_id
        if not lid:
            return
        try:
            self.sceneView.set_color_mode(lid, ColorMode.HEIGHT)
            self.infoLabel.setText(f"已对 {lid} 临时应用高度着色（未破坏原始材质）")
        except ValueError as exc:
            self.infoLabel.setText(str(exc))

    def _reset_selected_material(self) -> None:
        lid = self.sceneView.selected_layer_id
        if lid:
            self.sceneView.reset_material(lid)
            self.infoLabel.setText(f"已恢复 {lid} 的原始颜色/贴图")

    def _run_demo_measure(self) -> None:
        self.measureTool.clear()
        self.measureTool.add_point((0.0, 0.0, 0.0))
        self.measureTool.add_point((3.0, 0.0, 0.0))
        self.measureTool.add_point((3.0, 4.0, 0.0))

    def _on_measure_changed(self, summary: dict) -> None:
        self.infoLabel.setText(
            f"测距：{summary['point_count']} 点 · 累计 {summary['formatted_total']}"
        )

    def _toggle_theme(self) -> None:
        setTheme(Theme.LIGHT if isDarkThemeMode() else Theme.DARK)

    def _cycle_density(self) -> None:
        self._density_idx = (self._density_idx + 1) % len(self._density_cycle)
        setDensity(self._density_cycle[self._density_idx])

    def closeEvent(self, event) -> None:
        self.propertyPanel.shutdown()
        self.layerPanel.unbind_scene()
        self.measureTool.destroy()
        self.sceneView.shutdown()
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    with tempfile.TemporaryDirectory(prefix="qfw_m7_demo_") as tmp:
        window = M7SceneViewerDemo(Path(tmp))
        window.show()
        return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
