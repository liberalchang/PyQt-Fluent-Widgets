# coding:utf-8
"""
M15 分块点云流式加载与渲染预算独立演示。

运行方式：
    python examples/vispy/m15_stream_demo.py
"""

from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QVBoxLayout, QWidget

from qfluentwidgets import (
    CaptionLabel,
    PushButton,
    SemanticColor,
    colorToQss,
    designTokens,
    isDarkThemeMode,
    semanticColor,
)
from qfluentwidgets.components.vispy.scene_assets import ReadOptions
from qfluentwidgets.components.vispy.streaming import (
    LoadTicket,
    RenderBudget,
    StreamMetrics,
    StreamingSceneView,
    generate_synthetic_binary_pcd,
)


class M15StreamDemoWindow(QWidget):
    """演示首帧显示、进度、LOD/视锥裁剪、预算回收、取消与清空。"""

    def __init__(self, *, sample_points: int = 200_000):
        super().__init__()
        self.setWindowTitle("M15 分块点云流式加载与渲染预算演示")
        self.resize(1080, 720)
        self.setObjectName("m15StreamDemo")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._sample_points = int(sample_points)
        self._temp_dir = tempfile.TemporaryDirectory(prefix="qfw_m15_demo_")
        self._pcd_path = Path(self._temp_dir.name) / f"demo_{self._sample_points}.pcd"
        self._current_ticket: LoadTicket | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        toolbar = QHBoxLayout()
        self.btnLoad = PushButton("分块加载点云", self)
        self.btnCancel = PushButton("取消加载", self)
        self.btnClear = PushButton("清空场景", self)
        self.btnToggleLod = PushButton("LOD: 开", self)
        self.btnToggleFrustum = PushButton("视锥裁剪: 开", self)
        self.btnLoad.clicked.connect(self.startDemoLoad)
        self.btnCancel.clicked.connect(self.cancelDemoLoad)
        self.btnClear.clicked.connect(self.clearScene)
        self.btnToggleLod.clicked.connect(self.toggleLod)
        self.btnToggleFrustum.clicked.connect(self.toggleFrustum)
        for btn in (self.btnLoad, self.btnCancel, self.btnClear, self.btnToggleLod, self.btnToggleFrustum):
            toolbar.addWidget(btn)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        budget = RenderBudget(
            chunk_points=50_000,
            first_frame_points=10_000,
            max_queue_chunks=4,
            max_queue_bytes=16 * 1024 * 1024,
            max_cpu_resident_bytes=64 * 1024 * 1024,
            max_gpu_resident_bytes=64 * 1024 * 1024,
            max_upload_chunks_per_tick=2,
            lod_enabled=True,
            frustum_culling_enabled=True,
        )
        self.sceneView = StreamingSceneView(self, budget=budget)
        self.sceneView.firstFrameReady.connect(self._on_first_frame)
        self.sceneView.progressChanged.connect(self._on_progress)
        self.sceneView.streamFinished.connect(self._on_finished)
        self.sceneView.streamCancelled.connect(self._on_cancelled)
        self.sceneView.streamFailed.connect(self._on_failed)
        root.addWidget(self.sceneView, 1)

        self.statusLabel = CaptionLabel("就绪：点击「分块加载点云」生成并流式载入样本", self)
        self.statusLabel.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        root.addWidget(self.statusLabel)

        self._lod_enabled = True
        self._frustum_enabled = True
        designTokens.subscribe(self, self._apply_theme)
        self._apply_theme()

    def _apply_theme(self, *_args) -> None:
        bg = colorToQss(semanticColor(SemanticColor.BG_BASE, widget=self))
        fg = colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, widget=self))
        self.setStyleSheet(
            f"""
            QWidget#m15StreamDemo {{
                background-color: {bg};
                color: {fg};
            }}
            """
        )
        self.sceneView.set_theme(isDarkThemeMode())

    def ensure_sample(self) -> Path:
        if not self._pcd_path.exists():
            generate_synthetic_binary_pcd(self._pcd_path, self._sample_points, seed=42)
        return self._pcd_path

    def startDemoLoad(self) -> LoadTicket:
        path = self.ensure_sample()
        self.statusLabel.setText(f"正在流式读取: {path.name} ({self._sample_points:,} 点)")
        self._current_ticket = self.sceneView.load_pointcloud_stream(
            path,
            ReadOptions(sample_step=1),
            fit=True,
        )
        return self._current_ticket

    def cancelDemoLoad(self) -> None:
        if self._current_ticket is not None:
            self.sceneView.cancel_stream(self._current_ticket.job_id)

    def clearScene(self) -> None:
        self.sceneView.clear_scene()
        self.statusLabel.setText("场景已清空，旧代次分块与 GPU 缓冲已回收")

    def toggleLod(self) -> None:
        self._lod_enabled = not self._lod_enabled
        self.sceneView.set_lod_enabled(self._lod_enabled)
        self.btnToggleLod.setText(f"LOD: {'开' if self._lod_enabled else '关'}")

    def toggleFrustum(self) -> None:
        self._frustum_enabled = not self._frustum_enabled
        self.sceneView.set_frustum_culling_enabled(self._frustum_enabled)
        self.btnToggleFrustum.setText(f"视锥裁剪: {'开' if self._frustum_enabled else '关'}")

    def _on_first_frame(self, job_id: str, layer_id: str, elapsed_ms: float) -> None:
        self.statusLabel.setText(f"首块数据到达 ({elapsed_ms:.1f} ms，非已呈现帧) · {job_id} / {layer_id}")

    def _on_progress(self, job_id: str, loaded: int, total: int, fraction: float) -> None:
        stats = self.sceneView.get_stream_stats()
        gpu_mib = stats["gpu_resident_bytes"] / (1024.0 * 1024.0)
        self.statusLabel.setText(
            f"加载中 {fraction * 100:.0f}% ({loaded:,}/{total:,}) · "
            f"块 {stats['active_chunks']} · 可见 {stats['visible_chunks']} / 裁剪 {stats['culled_chunks']} · "
            f"GPU {gpu_mib:.1f} MiB"
        )

    def _on_finished(self, job_id: str, layer_id: str, metrics: StreamMetrics) -> None:
        gpu_mib = metrics.gpu_resident_bytes / (1024.0 * 1024.0)
        rel_mib = metrics.gpu_released_bytes / (1024.0 * 1024.0)
        self.statusLabel.setText(
            f"完成 {job_id} · {metrics.loaded_point_count:,} 点 · "
            f"首块 {metrics.first_chunk_ms or metrics.first_frame_ms or 0:.1f} ms · 总耗时 {metrics.ready_ms or 0:.1f} ms · "
            f"GPU {gpu_mib:.1f} MiB (已释放 {rel_mib:.1f} MiB)"
        )

    def _on_cancelled(self, job_id: str, _source: str) -> None:
        self.statusLabel.setText(f"已取消: {job_id}")

    def _on_failed(self, job_id: str, _source: str, reason: str) -> None:
        self.statusLabel.setText(f"失败 {job_id}: {reason}")

    def cleanup(self) -> None:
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


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = M15StreamDemoWindow()
    win.show()
    win.startDemoLoad()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
