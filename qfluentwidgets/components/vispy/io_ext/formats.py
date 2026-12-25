# coding:utf-8
"""
M15.4 E 扩展格式枚举、能力矩阵与可选依赖探测

保持不修改 scene_assets.py 的 AssetFormat 枚举：
- 扩展格式通过 ExtAssetFormat（含 .value 属性）与现有 ScenePropertyPanel / SceneLayerInfo 兼容。
- 仅在调用探测函数时检查第三方包，不在模块导入时扫描第三方环境。
"""

from dataclasses import dataclass, field
from enum import Enum
import importlib.util
from typing import Callable, Dict, List, Optional, Tuple


class ExtAssetFormat(Enum):
    """M15 扩展三维场景资源格式枚举（与 AssetFormat 一样具备 .value）"""

    OBJ = "obj"
    XYZ = "xyz"
    LAS = "las"


@dataclass(frozen=True)
class FormatCapability:
    """格式支持能力、依赖与限制描述（供 UI、文档与未来 M12 注册表衔接使用）"""

    format_key: str
    extensions: Tuple[str, ...]
    data_kind: str  # "pointcloud" | "mesh" | "image" | "custom"
    origin: str  # "builtin_m7" | "ext_m15" | "custom"
    optional_dependencies: Tuple[str, ...] = ()
    supported_fields: Tuple[str, ...] = ()
    limitations: Tuple[str, ...] = ()
    reader_module: str = ""
    notes: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "format_key": self.format_key,
            "extensions": list(self.extensions),
            "data_kind": self.data_kind,
            "origin": self.origin,
            "optional_dependencies": list(self.optional_dependencies),
            "supported_fields": list(self.supported_fields),
            "limitations": list(self.limitations),
            "reader_module": self.reader_module,
            "notes": self.notes,
        }


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def optional_dependency_status() -> Dict[str, bool]:
    """按需探测扩展格式与可选分支依赖是否可用（不在包导入时调用）"""
    return {
        "numpy": _has_module("numpy"),
        "PIL": _has_module("PIL"),
        "open3d": _has_module("open3d"),
        "laspy": _has_module("laspy"),
        "lazrs": _has_module("lazrs"),
        "laszip": _has_module("laszip"),
    }


BUILTIN_FORMAT_CAPABILITIES: Tuple[FormatCapability, ...] = (
    FormatCapability(
        format_key="pcd",
        extensions=(".pcd",),
        data_kind="pointcloud",
        origin="builtin_m7",
        optional_dependencies=("open3d（仅 binary_compressed）",),
        supported_fields=("xyz", "rgb", "rgba", "r/g/b", "intensity"),
        limitations=("binary_compressed 需安装 open3d 且不保留 intensity",),
        reader_module="qfluentwidgets.components.vispy.scene_assets",
    ),
    FormatCapability(
        format_key="stl",
        extensions=(".stl",),
        data_kind="mesh",
        origin="builtin_m7",
        optional_dependencies=(),
        supported_fields=("vertices", "faces", "normals"),
        limitations=("不含颜色、材质与纹理；不猜测单位",),
        reader_module="qfluentwidgets.components.vispy.scene_assets",
    ),
    FormatCapability(
        format_key="ply",
        extensions=(".ply",),
        data_kind="mesh",
        origin="builtin_m7",
        optional_dependencies=(),
        supported_fields=("vertices", "faces", "vertex_colors", "normals"),
        limitations=("无三角面的纯点云 PLY 会显式报错",),
        reader_module="qfluentwidgets.components.vispy.scene_assets",
    ),
    FormatCapability(
        format_key="glb",
        extensions=(".glb",),
        data_kind="mesh",
        origin="builtin_m7",
        optional_dependencies=("PIL（优先，缺失回退 QImage）",),
        supported_fields=("nodes/TRS", "submeshes", "baseColor", "alpha/BLEND", "texcoords", "embedded_texture"),
        limitations=("静态 glTF 2.0；跳过外链 URI、动画、蒙皮与扩展",),
        reader_module="qfluentwidgets.components.vispy.scene_assets",
    ),
    FormatCapability(
        format_key="image",
        extensions=(".png", ".jpg", ".jpeg", ".bmp"),
        data_kind="image",
        origin="builtin_m7",
        optional_dependencies=("PySide6.QtGui.QImage",),
        supported_fields=("rgba", "alpha", "aspect_ratio", "plane"),
        limitations=("不猜测物理尺寸与世界坐标",),
        reader_module="qfluentwidgets.components.vispy.scene_assets",
    ),
)

EXT_FORMAT_CAPABILITIES: Tuple[FormatCapability, ...] = (
    FormatCapability(
        format_key="obj",
        extensions=(".obj",),
        data_kind="mesh",
        origin="ext_m15",
        optional_dependencies=("PIL（可选贴图解码，缺失回退 QImage）",),
        supported_fields=("v", "vt", "vn", "vertex_rgb", "f（三角扇剖分）", "o/g", "usemtl", "mtllib（Kd/d/Tr/map_Kd）"),
        limitations=(
            "无三角面的纯顶点 OBJ 显式报错",
            "仅解析本地同目录或相对路径 MTL/map_Kd，外链/缺失给出警告",
            "忽略平滑组/曲线/NURBS 等扩展指令",
        ),
        reader_module="qfluentwidgets.components.vispy.io_ext.obj_reader",
    ),
    FormatCapability(
        format_key="xyz",
        extensions=(".xyz",),
        data_kind="pointcloud",
        origin="ext_m15",
        optional_dependencies=(),
        supported_fields=("x y z", "intensity（第 4/7 列或表头映射）", "r g b（第 4-6 列，自动识别 0..1 / 0..255）"),
        limitations=(
            "纯文本 ASCII；不支持二进制格式",
            "非有限坐标行会被过滤并附警告",
            "通过 format_hint=ExtAssetFormat.XYZ 可读取 .txt/.asc 等自定义扩展名",
        ),
        reader_module="qfluentwidgets.components.vispy.io_ext.xyz_reader",
    ),
    FormatCapability(
        format_key="las",
        extensions=(".las", ".laz"),
        data_kind="pointcloud",
        origin="ext_m15",
        optional_dependencies=("laspy（读取 .laz / 压缩 LAS 或特殊格式）", "lazrs 或 laszip（LAZ 解压后端）"),
        supported_fields=("xyz（按头 scale/offset 精确换算）", "intensity", "rgb（uint16 归一化）", "header_bounds", "las_version"),
        limitations=(
            "未压缩 .las（1.0–1.4，点格式 0/1/2/3/6/7/8/9/10）内置纯 Python+NumPy 读取，无额外依赖",
            ".laz 或压缩点格式（format_id >= 128）需可选依赖 laspy[lazrs]，缺失抛出 SceneError(MISSING_DEPENDENCY)",
            "不猜测坐标系/EPSGs 单位换算",
        ),
        reader_module="qfluentwidgets.components.vispy.io_ext.las_reader",
    ),
)
