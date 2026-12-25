# coding:utf-8
"""
M15.3 & M15.4 C/E 端到端示例：
- 生成 5 类内置格式（PCD/STL/PLY/GLB/PNG）+ 3 类扩展格式（OBJ/XYZ/LAS）样例
- 构建含分组、共享资源、相机状态与测量标注的场景工程并保存
- 模拟整体移动目录、删除单个源文件、恢复占位、重新关联与图层导出

运行方式（无头离屏亦可验证）：
    $env:QT_QPA_PLATFORM='offscreen'
    $env:PYTHONPATH=(Get-Location).Path
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B examples/vispy/m15_project_demo.py
"""

import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from qfluentwidgets.components.vispy.io_ext import export_layer, optional_dependency_status
from qfluentwidgets.components.vispy.measure_tool import MeasureTool
from qfluentwidgets.components.vispy.scene_assets import ColorMode, LayerTransform
from qfluentwidgets.components.vispy.scene_project import (
    AnnotationAnchor,
    AnnotationRecord,
    SceneProject,
    load_and_apply_scene_project,
    relink_resource,
    save_scene_project,
)
from qfluentwidgets.components.vispy.scene_view import VispySceneView


def _make_sample_files(asset_dir: Path):
    asset_dir.mkdir(parents=True, exist_ok=True)
    # 1. PCD
    pcd = asset_dir / "示例点云.pcd"
    pts = [(i * 0.5, i * 0.2, i * 0.1) for i in range(10)]
    lines = [
        "VERSION 0.7",
        "FIELDS x y z intensity",
        "SIZE 4 4 4 4",
        "TYPE F F F F",
        "COUNT 1 1 1 1",
        f"WIDTH {len(pts)}",
        "HEIGHT 1",
        f"POINTS {len(pts)}",
        "DATA ascii",
    ] + [f"{x} {y} {z} {i * 2.0}" for i, (x, y, z) in enumerate(pts)]
    pcd.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. STL
    stl = asset_dir / "示例壳体.stl"
    buf = bytearray(80)
    buf.extend(struct.pack("<I12fH", 1, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 2, 0, 0))
    stl.write_bytes(bytes(buf))

    # 3. PLY
    ply = asset_dir / "示例网格.ply"
    ply.write_text(
        "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\n"
        "element face 1\nproperty list uchar int vertex_indices\nend_header\n"
        "0 0 0\n1 0 0\n0 1 1\n3 0 1 2\n",
        encoding="utf-8",
    )

    # 4. GLB
    glb = asset_dir / "示例装配.glb"
    verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype="<f4").tobytes()
    idx = np.array([0, 1, 2], dtype="<u2").tobytes() + b"\x00\x00"
    blob = verts + idx
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(verts), "target": 34962},
            {"buffer": 0, "byteOffset": len(verts), "byteLength": 6, "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
        ],
    }
    jb = json.dumps(gltf).encode("utf-8")
    jb += b" " * ((4 - len(jb) % 4) % 4)
    glb.write_bytes(
        struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(blob))
        + struct.pack("<II", len(jb), 0x4E4F534A) + jb
        + struct.pack("<II", len(blob), 0x004E4942) + blob
    )

    # 5. PNG
    png = asset_dir / "示例底图.png"
    img = QImage(16, 12, QImage.Format_RGBA8888)
    img.fill(QColor(40, 120, 210, 200))
    qb = QBuffer()
    qb.open(QIODevice.WriteOnly)
    img.save(qb, "PNG")
    png.write_bytes(bytes(qb.data()))

    # 6. OBJ
    obj = asset_dir / "示例OBJ.obj"
    obj.write_text("v 0 0 0\nv 2 0 0\nv 2 2 0\nv 0 2 0\nf 1 2 3 4\n", encoding="utf-8")

    # 7. XYZ
    xyz = asset_dir / "示例XYZ.xyz"
    xyz.write_text("x y z r g b\n0 0 0 255 0 0\n1 0 0 0 255 0\n0 1 0 0 0 255\n", encoding="utf-8")

    # 8. LAS 1.2 (Point Format 2)
    las = asset_dir / "示例LAS.las"
    hdr = bytearray(227)
    hdr[0:4] = b"LASF"
    hdr[24], hdr[25] = 1, 2
    struct.pack_into("<H", hdr, 94, 227)
    struct.pack_into("<I", hdr, 96, 227)
    hdr[104] = 2
    struct.pack_into("<H", hdr, 105, 26)
    struct.pack_into("<I", hdr, 107, 3)
    struct.pack_into("<ddd", hdr, 131, 0.01, 0.01, 0.01)
    struct.pack_into("<ddd", hdr, 155, 0.0, 0.0, 0.0)
    struct.pack_into("<dddddd", hdr, 179, 2.0, 0.0, 2.0, 0.0, 1.0, 0.0)
    body = bytearray()
    for i in range(3):
        rec = bytearray(26)
        struct.pack_into("<iiiH", rec, 0, i * 100, i * 50, i * 25, i * 10)
        struct.pack_into("<HHH", rec, 20, 65535, i * 20000, 0)
        body.extend(rec)
    las.write_bytes(bytes(hdr) + bytes(body))

    return {"pcd": pcd, "stl": stl, "ply": ply, "glb": glb, "png": png, "obj": obj, "xyz": xyz, "las": las}


def main():
    _app = QApplication.instance() or QApplication([])
    print("可选依赖状态:", optional_dependency_status())

    with tempfile.TemporaryDirectory(prefix="m15_demo_") as tmp:
        root = Path(tmp)
        proj_dir = root / "scene_orig"
        files = _make_sample_files(proj_dir / "assets")
        proj_file = proj_dir / "demo.fluent3d.json"

        project = SceneProject(name="M15 演示场景", unit="m")
        g_main = project.add_group("主图层", group_id="g_main")
        g_ext = project.add_group("扩展格式", group_id="g_ext", parent_id="g_main")

        resources = {k: project.add_resource(v, base_dir=proj_dir) for k, v in files.items()}
        project.add_layer_instance(
            resources["pcd"].resource_id, layer_id="pcd_1", name="点云实例1", group_id=g_main.group_id, order=0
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
        print(f"已保存工程清单: {proj_file}（{len(project.resources)} 个资源 / {len(project.layers)} 个图层实例）")

        # 模拟整体移动工程目录并删除单个源
        moved = root / "scene_moved"
        shutil.copytree(proj_dir, moved)
        missing_target = moved / "assets" / "示例XYZ.xyz"
        backup_xyz = root / "示例XYZ_重新找回.xyz"
        shutil.move(str(missing_target), str(backup_xyz))

        sv = VispySceneView()
        mt = MeasureTool(sv, unit="m")
        try:
            loaded, report = load_and_apply_scene_project(moved / "demo.fluent3d.json", sv, mt)
            print(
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
            print(f"重连缺失源: {rel_rep.relinked_layers} -> 当前场景层数 {len(sv.layers())}")

            exp_rep = export_layer(sv, report.loaded_layers["pcd_1"], root / "exported_pcd.xyz", include_header=True)
            print(
                f"导出完成: {exp_rep.output_path}, 字段={exp_rep.exported_fields}, "
                f"缺失属性={exp_rep.missing_attributes}, 采样={exp_rep.source_is_sampled}"
            )
        finally:
            mt.destroy()
            sv.shutdown()


if __name__ == "__main__":
    main()
