# coding:utf-8
"""
M15.3 三维场景工程文件模块（scene_project）

提供带 schemaVersion 的声明式场景工程清单，资源引用与图层实例分离，
支持：
- 多图层实例共享同一资源引用
- 稳定 layer_id、resource_id、group_id、层级分组与显隐级联
- 变换、着色模式、采样选项、坐标约定、相机参数与三维标注锚点持久化
- 严禁序列化 GPU 句柄或 Python 活对象（保存与校验阶段显式拒绝）
- 优先相对路径、工程目录整体迁移恢复、外部路径解析回调
- 缺失源文件保留可重新关联的占位项，单资源失败不中断其余图层
- 缺失源重新关联（relink）与标注几何索引有效性复核
- 基于现有 VispySceneView 与 MeasureTool 接口无侵入适配（不修改原组件）
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

from .scene_assets import (
    AssetFormat,
    AxisUp,
    ColorMode,
    ImagePlaneData,
    LayerTransform,
    MeshData,
    PointCloudData,
    ReadOptions,
    SceneAsset,
    SceneError,
    read_asset,
)

SCENE_PROJECT_SCHEMA_VERSION = "1.0.0"
SCENE_PROJECT_SCHEMA_MAJOR = 1


class SceneProjectError(Exception):
    """场景工程校验、加载、保存或重连异常"""

    def __init__(
        self,
        reason: str,
        *,
        code: str = "PROJECT_ERROR",
        path: str = "",
        hint: str = "",
    ):
        self.code = code
        self.reason = reason
        self.path = path
        self.hint = hint
        msg = f"{reason}（建议：{hint}）" if hint else reason
        super().__init__(msg)

    def to_dict(self) -> Dict[str, str]:
        return {
            "code": self.code,
            "reason": self.reason,
            "path": self.path,
            "hint": self.hint,
        }


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _ensure_json_safe(value: Any, field_name: str = "value") -> Any:
    """递归校验对象严格可 JSON 序列化，拒绝 GPU 句柄或 Python 活对象"""
    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        fv = float(value)
        if not math.isfinite(fv):
            raise SceneProjectError(
                f"字段 {field_name} 包含非有限数值: {value!r}",
                code="INVALID_VALUE",
            )
        return fv
    if isinstance(value, np.ndarray):
        if value.size > 10000:
            raise SceneProjectError(
                f"字段 {field_name} 包含大型 ndarray（size={value.size}），禁止直接写入工程清单",
                code="UNSERIALIZABLE_OBJECT",
                hint="请通过资源文件路径引用几何数据",
            )
        return _ensure_json_safe(value.tolist(), field_name)
    if isinstance(value, (list, tuple)):
        return [_ensure_json_safe(v, f"{field_name}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            if not isinstance(k, str):
                raise SceneProjectError(
                    f"字段 {field_name} 的字典键必须为字符串，实际为 {type(k).__name__}",
                    code="UNSERIALIZABLE_OBJECT",
                )
            out[k] = _ensure_json_safe(v, f"{field_name}.{k}")
        return out
    raise SceneProjectError(
        f"字段 {field_name} 包含不可序列化的对象类型 {type(value).__name__}（禁止写入 GPU 句柄或 Python 活对象）",
        code="UNSERIALIZABLE_OBJECT",
        hint="请仅保存纯 JSON 基础类型、枚举值或数值数组",
    )


def _compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _format_to_str(fmt: Any) -> str:
    if fmt is None:
        return ""
    if hasattr(fmt, "value"):
        return str(fmt.value).lower()
    return str(fmt).lower()


def _read_options_to_dict(options: Optional[ReadOptions]) -> Dict[str, Any]:
    opts = options or ReadOptions()
    return {
        "sample_step": int(opts.sample_step),
        "max_points": int(opts.max_points) if opts.max_points is not None else None,
        "scale": float(opts.scale),
        "target_up": opts.target_up,
        "convert_yup_to_zup": opts.convert_yup_to_zup,
        "image_plane_scale": float(opts.image_plane_scale),
        "image_plane": str(opts.image_plane),
        "flip_image_v": bool(opts.flip_image_v),
        "allow_open3d": bool(opts.allow_open3d),
        "format_hint": _format_to_str(opts.format_hint) or None,
    }


def _read_options_from_dict(data: Optional[Mapping[str, Any]]) -> ReadOptions:
    if not data:
        return ReadOptions()
    hint_raw = data.get("format_hint")
    hint_val: Any = None
    if hint_raw:
        hint_str = str(hint_raw).lower()
        try:
            hint_val = AssetFormat(hint_str)
        except ValueError:
            hint_val = hint_str
    return ReadOptions(
        sample_step=int(data.get("sample_step", 1)),
        max_points=int(data["max_points"]) if data.get("max_points") is not None else None,
        scale=float(data.get("scale", 1.0)),
        target_up=data.get("target_up"),
        convert_yup_to_zup=data.get("convert_yup_to_zup"),
        image_plane_scale=float(data.get("image_plane_scale", 1.0)),
        image_plane=str(data.get("image_plane", "xz")),
        flip_image_v=bool(data.get("flip_image_v", True)),
        allow_open3d=bool(data.get("allow_open3d", True)),
        format_hint=hint_val,
    )


def _transform_to_dict(transform: Optional[LayerTransform]) -> Dict[str, Any]:
    xf = transform or LayerTransform()
    return {
        "position": [float(v) for v in xf.position],
        "rotation_deg": [float(v) for v in xf.rotation_deg],
        "scale": [float(v) for v in xf.scale],
        "matrix": xf.matrix.tolist() if xf.matrix is not None else None,
    }


def _transform_from_dict(data: Optional[Mapping[str, Any]]) -> LayerTransform:
    if not data:
        return LayerTransform()
    pos = data.get("position", (0.0, 0.0, 0.0))
    rot = data.get("rotation_deg", (0.0, 0.0, 0.0))
    scl = data.get("scale", (1.0, 1.0, 1.0))
    mat_raw = data.get("matrix")
    mat = np.asarray(mat_raw, dtype=np.float64) if mat_raw is not None else None
    return LayerTransform(
        position=(float(pos[0]), float(pos[1]), float(pos[2])),
        rotation_deg=(float(rot[0]), float(rot[1]), float(rot[2])),
        scale=(float(scl[0]), float(scl[1]), float(scl[2])),
        matrix=mat,
    )


def _to_portable_path(target: Union[str, Path], base_dir: Optional[Path]) -> Tuple[str, str]:
    """仅当目标位于 base_dir 内时保存相对 POSIX 路径，否则标记为 absolute 交宿主显式解析"""
    src_path = Path(target)
    if base_dir is not None:
        try:
            abs_base = base_dir.resolve()
            abs_target = src_path.resolve() if src_path.is_absolute() else (abs_base / src_path).resolve()
            rel = abs_target.relative_to(abs_base)
            return rel.as_posix(), "relative"
        except (ValueError, OSError):
            try:
                return str(src_path.resolve()), "absolute"
            except OSError:
                pass
    return str(src_path), "absolute"


def _resolve_resource_path(
    resource: "ResourceRef",
    base_dir: Optional[Path] = None,
    external_path_resolver: Optional[Callable[["ResourceRef"], Optional[Union[str, Path]]]] = None,
    *,
    allow_external_paths: bool = False,
    allow_relative_escape: bool = False,
) -> Tuple[Optional[Path], str]:
    """
    安全解析资源路径，返回 (resolved_path_or_None, block_reason)。

    策略：
    - 包含空字符、为空或未知非法路径：拒绝并给出原因。
    - 相对路径：
      - 若在 base_dir 内：直接解析。
      - 若通过 '..' 逃逸出 base_dir：默认拒绝自动访问，交由 external_path_resolver 显式解析。
    - 绝对/外部路径：
      - 优先交由 external_path_resolver 显式解析；
      - 未提供解析回调且 allow_external_paths=False（当 base_dir 存在）时拒绝自动读取并给出提示。
    """
    raw_str = str(resource.path or "").strip()
    if not raw_str or "\x00" in raw_str:
        return None, f"资源路径为空或包含非法字符: {raw_str!r}"

    raw = Path(raw_str)
    if raw.is_absolute():
        if external_path_resolver is not None:
            ext = external_path_resolver(resource)
            if ext is None:
                return None, f"外部绝对路径未获宿主解析授权: {raw_str}"
            return Path(ext), ""
        if base_dir is not None and not allow_external_paths:
            return None, f"外部绝对路径需宿主 external_path_resolver 显式解析（已阻止自动读取）: {raw_str}"
        return raw, ""

    if base_dir is not None:
        try:
            abs_base = base_dir.resolve()
            candidate = (abs_base / raw).resolve()
        except OSError as exc:
            return None, f"无法解析相对路径 {raw_str}: {exc}"

        try:
            candidate.relative_to(abs_base)
            is_inside = True
        except ValueError:
            is_inside = False

        if not is_inside and not allow_relative_escape:
            if external_path_resolver is not None:
                ext = external_path_resolver(resource)
                if ext is None:
                    return None, f"相对路径逃逸工程根目录且未获宿主解析授权: {raw_str}"
                return Path(ext), ""
            return None, f"相对路径超出工程根目录，需宿主 external_path_resolver 显式解析: {raw_str}"

        if candidate.exists():
            return candidate, ""
        if external_path_resolver is not None:
            ext = external_path_resolver(resource)
            if ext is not None:
                return Path(ext), ""
        return candidate, ""

    # 无 base_dir 时的相对路径：优先委托宿主，否则检查父级跳转
    if external_path_resolver is not None:
        ext = external_path_resolver(resource)
        if ext is not None:
            return Path(ext), ""
    if ".." in raw.parts and not allow_relative_escape:
        return None, f"未指定工程根目录且相对路径包含父级跳转，需宿主 external_path_resolver 显式解析: {raw_str}"
    return raw, ""


@dataclass
class ResourceRef:
    """可被多个图层实例共享的资源引用"""

    resource_id: str
    path: str
    format: str = ""
    name: str = ""
    path_mode: str = "relative"
    read_options: Dict[str, Any] = field(default_factory=lambda: _read_options_to_dict(None))
    sha256: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_read_options(self) -> ReadOptions:
        return _read_options_from_dict(self.read_options)

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "resourceId": self.resource_id,
                "path": self.path,
                "format": _format_to_str(self.format),
                "name": self.name or Path(self.path).name,
                "pathMode": self.path_mode,
                "readOptions": self.read_options,
                "sha256": self.sha256,
                "metadata": self.metadata,
            },
            f"resource[{self.resource_id}]",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ResourceRef":
        rid = str(data.get("resourceId") or "").strip()
        path = str(data.get("path") or "").strip()
        if not rid:
            raise SceneProjectError("资源引用缺少 resourceId", code="MISSING_FIELD")
        if not path:
            raise SceneProjectError(f"资源引用 {rid} 缺少 path", code="MISSING_FIELD")
        return cls(
            resource_id=rid,
            path=path,
            format=_format_to_str(data.get("format")),
            name=str(data.get("name") or Path(path).name),
            path_mode=str(data.get("pathMode") or ("absolute" if Path(path).is_absolute() else "relative")),
            read_options=dict(data.get("readOptions") or _read_options_to_dict(None)),
            sha256=str(data["sha256"]) if data.get("sha256") else None,
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class LayerGroup:
    """图层分组定义（支持嵌套与显隐控制）"""

    group_id: str
    name: str
    parent_id: Optional[str] = None
    visible: bool = True
    expanded: bool = True
    order: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "groupId": self.group_id,
                "name": self.name,
                "parentId": self.parent_id,
                "visible": bool(self.visible),
                "expanded": bool(self.expanded),
                "order": int(self.order),
                "metadata": self.metadata,
            },
            f"group[{self.group_id}]",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "LayerGroup":
        gid = str(data.get("groupId") or "").strip()
        if not gid:
            raise SceneProjectError("图层分组缺少 groupId", code="MISSING_FIELD")
        return cls(
            group_id=gid,
            name=str(data.get("name") or gid),
            parent_id=str(data["parentId"]) if data.get("parentId") else None,
            visible=bool(data.get("visible", True)),
            expanded=bool(data.get("expanded", True)),
            order=int(data.get("order", 0)),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class LayerInstance:
    """图层实例定义（与 ResourceRef 解耦，多实例可共享同一源）"""

    layer_id: str
    resource_id: str
    name: str = ""
    group_id: Optional[str] = None
    order: int = 0
    visible: bool = True
    transform: Dict[str, Any] = field(default_factory=lambda: _transform_to_dict(None))
    color_mode: str = ColorMode.ORIGINAL.value
    solid_color: Tuple[float, float, float, float] = (0.2, 0.6, 0.95, 1.0)
    point_size: float = 3.0
    source_up: str = AxisUp.UNKNOWN.value
    target_up: str = AxisUp.Z_UP.value
    axis_converted: bool = False
    read_options: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_transform(self) -> LayerTransform:
        return _transform_from_dict(self.transform)

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "layerId": self.layer_id,
                "resourceId": self.resource_id,
                "name": self.name or self.layer_id,
                "groupId": self.group_id,
                "order": int(self.order),
                "visible": bool(self.visible),
                "transform": self.transform,
                "colorMode": str(self.color_mode or ColorMode.ORIGINAL.value),
                "solidColor": [float(v) for v in self.solid_color],
                "pointSize": float(self.point_size),
                "sourceUp": str(self.source_up or AxisUp.UNKNOWN.value),
                "targetUp": str(self.target_up or AxisUp.Z_UP.value),
                "axisConverted": bool(self.axis_converted),
                "readOptions": self.read_options,
                "metadata": self.metadata,
            },
            f"layer[{self.layer_id}]",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "LayerInstance":
        lid = str(data.get("layerId") or "").strip()
        rid = str(data.get("resourceId") or "").strip()
        if not lid:
            raise SceneProjectError("图层实例缺少 layerId", code="MISSING_FIELD")
        if not rid:
            raise SceneProjectError(f"图层实例 {lid} 缺少 resourceId", code="MISSING_FIELD")
        sc = data.get("solidColor", [0.2, 0.6, 0.95, 1.0])
        if len(sc) == 3:
            sc = [sc[0], sc[1], sc[2], 1.0]
        return cls(
            layer_id=lid,
            resource_id=rid,
            name=str(data.get("name") or lid),
            group_id=str(data["groupId"]) if data.get("groupId") else None,
            order=int(data.get("order", 0)),
            visible=bool(data.get("visible", True)),
            transform=dict(data.get("transform") or _transform_to_dict(None)),
            color_mode=str(data.get("colorMode") or ColorMode.ORIGINAL.value),
            solid_color=(float(sc[0]), float(sc[1]), float(sc[2]), float(sc[3])),
            point_size=float(data.get("pointSize", 3.0)),
            source_up=str(data.get("sourceUp") or AxisUp.UNKNOWN.value),
            target_up=str(data.get("targetUp") or AxisUp.Z_UP.value),
            axis_converted=bool(data.get("axisConverted", False)),
            read_options=dict(data["readOptions"]) if isinstance(data.get("readOptions"), Mapping) else None,
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class AnnotationAnchor:
    """标注或测量的几何锚点"""

    position: Tuple[float, float, float]
    layer_id: Optional[str] = None
    geometry_kind: str = ""  # "", "point", "vertex", "face"
    geometry_index: Optional[int] = None
    valid: bool = True
    invalid_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "position": [float(v) for v in self.position],
                "layerId": self.layer_id,
                "geometryKind": self.geometry_kind,
                "geometryIndex": int(self.geometry_index) if self.geometry_index is not None else None,
                "valid": bool(self.valid),
                "invalidReason": self.invalid_reason,
            },
            "anchor",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AnnotationAnchor":
        pos = data.get("position")
        if not isinstance(pos, Sequence) or len(pos) != 3:
            raise SceneProjectError("标注锚点 position 必须是长度为 3 的坐标序列", code="INVALID_VALUE")
        return cls(
            position=(float(pos[0]), float(pos[1]), float(pos[2])),
            layer_id=str(data["layerId"]) if data.get("layerId") else None,
            geometry_kind=str(data.get("geometryKind") or ""),
            geometry_index=int(data["geometryIndex"]) if data.get("geometryIndex") is not None else None,
            valid=bool(data.get("valid", True)),
            invalid_reason=str(data.get("invalidReason") or ""),
        )


@dataclass
class AnnotationRecord:
    """三维标注 / 测量记录"""

    annotation_id: str
    kind: str = "distance"  # "distance" | "point" | "note"
    label: str = ""
    anchors: List[AnnotationAnchor] = field(default_factory=list)
    unit: str = ""
    valid: bool = True
    invalid_reason: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "annotationId": self.annotation_id,
                "kind": self.kind,
                "label": self.label,
                "anchors": [a.to_dict() for a in self.anchors],
                "unit": self.unit,
                "valid": bool(self.valid),
                "invalidReason": self.invalid_reason,
                "metadata": self.metadata,
            },
            f"annotation[{self.annotation_id}]",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AnnotationRecord":
        aid = str(data.get("annotationId") or "").strip()
        if not aid:
            raise SceneProjectError("标注缺少 annotationId", code="MISSING_FIELD")
        anchors = [AnnotationAnchor.from_dict(a) for a in (data.get("anchors") or [])]
        return cls(
            annotation_id=aid,
            kind=str(data.get("kind") or "distance"),
            label=str(data.get("label") or ""),
            anchors=anchors,
            unit=str(data.get("unit") or ""),
            valid=bool(data.get("valid", True)),
            invalid_reason=str(data.get("invalidReason") or ""),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass
class CameraRecord:
    """纯数据相机快照"""

    center: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    distance: float = 100.0
    elevation: float = 30.0
    azimuth: float = 45.0
    fov: float = 45.0
    view_mode: str = "free"
    scale_factor: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return _ensure_json_safe(
            {
                "center": [float(v) for v in self.center],
                "distance": float(self.distance),
                "elevation": float(self.elevation),
                "azimuth": float(self.azimuth),
                "fov": float(self.fov),
                "viewMode": str(self.view_mode or "free"),
                "scaleFactor": float(self.scale_factor),
            },
            "camera",
        )

    @classmethod
    def from_dict(cls, data: Optional[Mapping[str, Any]]) -> "CameraRecord":
        if not data:
            return cls()
        c = data.get("center", (0.0, 0.0, 0.0))
        return cls(
            center=(float(c[0]), float(c[1]), float(c[2])),
            distance=float(data.get("distance", 100.0)),
            elevation=float(data.get("elevation", 30.0)),
            azimuth=float(data.get("azimuth", 45.0)),
            fov=float(data.get("fov", 45.0)),
            view_mode=str(data.get("viewMode") or "free"),
            scale_factor=float(data.get("scaleFactor", 1.0)),
        )

    @classmethod
    def from_camera_state(cls, state: Any) -> "CameraRecord":
        return cls(
            center=(float(state.center[0]), float(state.center[1]), float(state.center[2])),
            distance=float(state.distance),
            elevation=float(state.elevation),
            azimuth=float(state.azimuth),
            fov=float(state.fov),
            view_mode=str(getattr(state, "view_mode", "free")),
            scale_factor=float(getattr(state, "scale_factor", 1.0)),
        )


@dataclass
class PlaceholderLayer:
    """恢复时创建的图层占位项（文件缺失或加载失败时保留，用于重连）"""

    layer_id: str
    resource_id: str
    name: str
    expected_path: str
    group_id: Optional[str]
    status: str  # "pending" | "ready" | "missing" | "error"
    reason: str = ""
    runtime_layer_id: str = ""


@dataclass
class RestoreReport:
    """工程恢复结果报告"""

    schema_version: str
    placeholders: List[PlaceholderLayer] = field(default_factory=list)
    loaded_layers: Dict[str, str] = field(default_factory=dict)  # project_layer_id -> runtime_layer_id
    runtime_to_project: Dict[str, str] = field(default_factory=dict)
    missing_resources: List[Dict[str, str]] = field(default_factory=list)
    failed_resources: List[Dict[str, str]] = field(default_factory=list)
    invalid_annotations: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    read_count_by_resource: Dict[str, int] = field(default_factory=dict)
    camera_restored: bool = False
    annotations_restored: int = 0


@dataclass
class RelinkReport:
    """缺失资源重新关联报告"""

    resource_id: str
    old_path: str
    new_path: str
    relinked_layers: List[str] = field(default_factory=list)  # project_layer_ids
    runtime_layer_map: Dict[str, str] = field(default_factory=dict)
    checked_annotations: int = 0
    invalidated_annotations: List[Dict[str, str]] = field(default_factory=list)
    restored_annotations: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _check_anchor_against_asset(anchor: AnnotationAnchor, asset: SceneAsset) -> Tuple[bool, str]:
    """核查标注几何索引是否仍适用于给定资源数据"""
    kind = (anchor.geometry_kind or "").lower()
    idx = anchor.geometry_index
    if not kind or idx is None:
        return True, ""

    payload = asset.payload
    if idx < 0:
        return False, f"几何索引不能为负数（{kind}={idx}）"

    if kind == "point":
        if not isinstance(payload, PointCloudData):
            return False, f"标注引用了点索引 #{idx}，但当前资源不是点云"
        if idx >= payload.point_count:
            extra = ""
            if payload.raw_point_count > payload.point_count:
                extra = f"（当前为采样数据，原始 {payload.raw_point_count} 点，已加载 {payload.point_count} 点）"
            return False, f"点索引 #{idx} 越界（有效范围 0..{max(0, payload.point_count - 1)}）{extra}"
        return True, ""

    if kind == "vertex":
        if not isinstance(payload, MeshData):
            return False, f"标注引用了顶点索引 #{idx}，但当前资源不是网格"
        if idx >= payload.vertex_count:
            return False, f"顶点索引 #{idx} 越界（有效范围 0..{max(0, payload.vertex_count - 1)}）"
        return True, ""

    if kind == "face":
        if not isinstance(payload, MeshData):
            return False, f"标注引用了三角面索引 #{idx}，但当前资源不是网格"
        if idx >= payload.face_count:
            return False, f"三角面索引 #{idx} 越界（有效范围 0..{max(0, payload.face_count - 1)}）"
        return True, ""

    return False, f"未知几何索引类型: {kind}"


@dataclass
class SceneProject:
    """声明式三维场景工程清单"""

    name: str = "Untitled Scene"
    schema_version: str = SCENE_PROJECT_SCHEMA_VERSION
    project_id: str = ""
    description: str = ""
    unit: str = ""
    target_up: str = AxisUp.Z_UP.value
    resources: List[ResourceRef] = field(default_factory=list)
    groups: List[LayerGroup] = field(default_factory=list)
    layers: List[LayerInstance] = field(default_factory=list)
    camera: CameraRecord = field(default_factory=CameraRecord)
    annotations: List[AnnotationRecord] = field(default_factory=list)
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_resource(self, resource_id: str) -> Optional[ResourceRef]:
        for res in self.resources:
            if res.resource_id == resource_id:
                return res
        return None

    def get_group(self, group_id: str) -> Optional[LayerGroup]:
        for g in self.groups:
            if g.group_id == group_id:
                return g
        return None

    def get_layer(self, layer_id: str) -> Optional[LayerInstance]:
        for lyr in self.layers:
            if lyr.layer_id == layer_id:
                return lyr
        return None

    def layers_for_resource(self, resource_id: str) -> List[LayerInstance]:
        return [lyr for lyr in self.layers if lyr.resource_id == resource_id]

    def effective_layer_visible(self, layer_id: str) -> bool:
        """结合祖先分组显隐计算图层实际可见性"""
        lyr = self.get_layer(layer_id)
        if lyr is None or not lyr.visible:
            return False
        group_map = {g.group_id: g for g in self.groups}
        visited = set()
        gid = lyr.group_id
        while gid:
            if gid in visited:
                break
            visited.add(gid)
            grp = group_map.get(gid)
            if grp is None:
                break
            if not grp.visible:
                return False
            gid = grp.parent_id
        return True

    def add_group(
        self,
        name: str,
        *,
        group_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        visible: bool = True,
        expanded: bool = True,
        order: Optional[int] = None,
    ) -> LayerGroup:
        if parent_id is not None and self.get_group(parent_id) is None:
            raise SceneProjectError(f"父分组不存在: {parent_id}", code="UNKNOWN_REFERENCE")
        existing = {g.group_id for g in self.groups}
        gid = group_id or self._next_unique_id("group", existing)
        if gid in existing:
            raise SceneProjectError(f"分组 ID 重复: {gid}", code="DUPLICATE_ID")
        grp = LayerGroup(
            group_id=gid,
            name=name,
            parent_id=parent_id,
            visible=bool(visible),
            expanded=bool(expanded),
            order=len(self.groups) if order is None else int(order),
        )
        self.groups.append(grp)
        self.updated_at = _utc_now_iso()
        return grp

    def add_resource(
        self,
        path: Union[str, Path],
        *,
        resource_id: Optional[str] = None,
        format: str = "",
        name: Optional[str] = None,
        read_options: Optional[ReadOptions] = None,
        base_dir: Optional[Path] = None,
        compute_sha256: bool = False,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> ResourceRef:
        existing = {r.resource_id for r in self.resources}
        rid = resource_id or self._next_unique_id("res", existing)
        if rid in existing:
            raise SceneProjectError(f"资源 ID 重复: {rid}", code="DUPLICATE_ID")
        portable, path_mode = _to_portable_path(path, base_dir)
        fmt = _format_to_str(format)
        if not fmt:
            suffix = Path(path).suffix.lower().lstrip(".")
            fmt = "image" if suffix in ("png", "jpg", "jpeg", "bmp") else suffix
        digest = None
        if compute_sha256 and Path(path).is_file():
            digest = _compute_sha256(Path(path))
        res = ResourceRef(
            resource_id=rid,
            path=portable,
            format=fmt,
            name=name or Path(path).name,
            path_mode=path_mode,
            read_options=_read_options_to_dict(read_options),
            sha256=digest,
            metadata=dict(metadata or {}),
        )
        self.resources.append(res)
        self.updated_at = _utc_now_iso()
        return res

    def add_layer_instance(
        self,
        resource_id: str,
        *,
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
        group_id: Optional[str] = None,
        order: Optional[int] = None,
        visible: bool = True,
        transform: Optional[LayerTransform] = None,
        color_mode: Union[ColorMode, str] = ColorMode.ORIGINAL,
        solid_color: Tuple[float, float, float, float] = (0.2, 0.6, 0.95, 1.0),
        point_size: float = 3.0,
        read_options: Optional[ReadOptions] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> LayerInstance:
        res = self.get_resource(resource_id)
        if res is None:
            raise SceneProjectError(f"资源引用不存在: {resource_id}", code="UNKNOWN_REFERENCE")
        if group_id is not None and self.get_group(group_id) is None:
            raise SceneProjectError(f"图层分组不存在: {group_id}", code="UNKNOWN_REFERENCE")
        existing = {lyr.layer_id for lyr in self.layers}
        lid = layer_id or self._next_unique_id("layer", existing)
        if lid in existing:
            raise SceneProjectError(f"图层 ID 重复: {lid}", code="DUPLICATE_ID")
        cm = color_mode.value if isinstance(color_mode, ColorMode) else str(color_mode)
        lyr = LayerInstance(
            layer_id=lid,
            resource_id=resource_id,
            name=name or res.name or lid,
            group_id=group_id,
            order=len(self.layers) if order is None else int(order),
            visible=bool(visible),
            transform=_transform_to_dict(transform),
            color_mode=cm,
            solid_color=(
                float(solid_color[0]),
                float(solid_color[1]),
                float(solid_color[2]),
                float(solid_color[3]) if len(solid_color) >= 4 else 1.0,
            ),
            point_size=float(point_size),
            target_up=self.target_up,
            read_options=_read_options_to_dict(read_options) if read_options is not None else None,
            metadata=dict(metadata or {}),
        )
        self.layers.append(lyr)
        self.updated_at = _utc_now_iso()
        return lyr

    @staticmethod
    def _next_unique_id(prefix: str, existing: set) -> str:
        idx = 1
        while f"{prefix}_{idx}" in existing:
            idx += 1
        return f"{prefix}_{idx}"

    def validate(self) -> None:
        """严格校验 schemaVersion、引用完整性、ID 唯一性及无循环分组"""
        parts = str(self.schema_version or "").split(".")
        if not parts or not parts[0].isdigit():
            raise SceneProjectError(
                f"无效的 schemaVersion: {self.schema_version!r}",
                code="INVALID_SCHEMA_VERSION",
            )
        major = int(parts[0])
        if major != SCENE_PROJECT_SCHEMA_MAJOR:
            raise SceneProjectError(
                f"不支持的场景工程版本 schemaVersion={self.schema_version}（当前支持主版本 {SCENE_PROJECT_SCHEMA_MAJOR}.x）",
                code="UNSUPPORTED_SCHEMA_VERSION",
            )

        res_ids = set()
        for r in self.resources:
            if r.resource_id in res_ids:
                raise SceneProjectError(f"重复的资源 ID: {r.resource_id}", code="DUPLICATE_ID")
            res_ids.add(r.resource_id)

        grp_map: Dict[str, LayerGroup] = {}
        for g in self.groups:
            if g.group_id in grp_map:
                raise SceneProjectError(f"重复的分组 ID: {g.group_id}", code="DUPLICATE_ID")
            grp_map[g.group_id] = g

        for g in self.groups:
            if g.parent_id is not None and g.parent_id not in grp_map:
                raise SceneProjectError(
                    f"分组 {g.group_id} 引用了不存在的父分组 {g.parent_id}",
                    code="UNKNOWN_REFERENCE",
                )
            # 环检测
            seen = {g.group_id}
            curr = g.parent_id
            while curr is not None:
                if curr in seen:
                    raise SceneProjectError(
                        f"分组层级存在循环引用: {g.group_id}",
                        code="CYCLIC_GROUP",
                    )
                seen.add(curr)
                curr = grp_map[curr].parent_id

        lyr_ids = set()
        for lyr in self.layers:
            if lyr.layer_id in lyr_ids:
                raise SceneProjectError(f"重复的图层 ID: {lyr.layer_id}", code="DUPLICATE_ID")
            lyr_ids.add(lyr.layer_id)
            if lyr.resource_id not in res_ids:
                raise SceneProjectError(
                    f"图层 {lyr.layer_id} 引用了不存在的资源 {lyr.resource_id}",
                    code="UNKNOWN_REFERENCE",
                )
            if lyr.group_id is not None and lyr.group_id not in grp_map:
                raise SceneProjectError(
                    f"图层 {lyr.layer_id} 引用了不存在的分组 {lyr.group_id}",
                    code="UNKNOWN_REFERENCE",
                )

        ann_ids = set()
        for ann in self.annotations:
            if ann.annotation_id in ann_ids:
                raise SceneProjectError(f"重复的标注 ID: {ann.annotation_id}", code="DUPLICATE_ID")
            ann_ids.add(ann.annotation_id)

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        payload = {
            "schemaVersion": self.schema_version,
            "projectId": self.project_id,
            "name": self.name,
            "description": self.description,
            "unit": self.unit,
            "targetUp": self.target_up,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at,
            "resources": [r.to_dict() for r in self.resources],
            "groups": [g.to_dict() for g in sorted(self.groups, key=lambda x: x.order)],
            "layers": [l.to_dict() for l in sorted(self.layers, key=lambda x: x.order)],
            "camera": self.camera.to_dict(),
            "annotations": [a.to_dict() for a in self.annotations],
            "metadata": self.metadata,
        }
        return _ensure_json_safe(payload, "project")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "SceneProject":
        if not isinstance(data, Mapping):
            raise SceneProjectError("工程清单根节点必须是 JSON 对象", code="INVALID_FORMAT")
        schema_ver = data.get("schemaVersion")
        if not schema_ver:
            raise SceneProjectError("工程清单缺少 schemaVersion 字段", code="MISSING_FIELD")
        parts = str(schema_ver).split(".")
        if not parts[0].isdigit() or int(parts[0]) != SCENE_PROJECT_SCHEMA_MAJOR:
            raise SceneProjectError(
                f"不支持的场景工程版本 schemaVersion={schema_ver}（当前支持主版本 {SCENE_PROJECT_SCHEMA_MAJOR}.x）",
                code="UNSUPPORTED_SCHEMA_VERSION",
            )
        proj = cls(
            name=str(data.get("name") or "Untitled Scene"),
            schema_version=str(schema_ver),
            project_id=str(data.get("projectId") or ""),
            description=str(data.get("description") or ""),
            unit=str(data.get("unit") or ""),
            target_up=str(data.get("targetUp") or AxisUp.Z_UP.value),
            resources=[ResourceRef.from_dict(r) for r in (data.get("resources") or [])],
            groups=[LayerGroup.from_dict(g) for g in (data.get("groups") or [])],
            layers=[LayerInstance.from_dict(l) for l in (data.get("layers") or [])],
            camera=CameraRecord.from_dict(data.get("camera")),
            annotations=[AnnotationRecord.from_dict(a) for a in (data.get("annotations") or [])],
            created_at=str(data.get("createdAt") or _utc_now_iso()),
            updated_at=str(data.get("updatedAt") or _utc_now_iso()),
            metadata=dict(data.get("metadata") or {}),
        )
        proj.validate()
        return proj

    def revalidate_annotations_for_layer(self, layer_id: str, asset: SceneAsset) -> Tuple[List[Dict[str, str]], List[str]]:
        """校验引用了指定图层的标注几何索引，返回 (新失效列表, 恢复有效列表)"""
        invalidated: List[Dict[str, str]] = []
        restored: List[str] = []
        for ann in self.annotations:
            touched = False
            was_valid = ann.valid
            for anchor in ann.anchors:
                if anchor.layer_id == layer_id:
                    touched = True
                    ok, reason = _check_anchor_against_asset(anchor, asset)
                    anchor.valid = ok
                    anchor.invalid_reason = reason
            if not touched:
                continue
            bad = [a.invalid_reason for a in ann.anchors if not a.valid and a.invalid_reason]
            ann.valid = len(bad) == 0
            ann.invalid_reason = "; ".join(bad)
            if not ann.valid:
                invalidated.append(
                    {
                        "annotation_id": ann.annotation_id,
                        "layer_id": layer_id,
                        "reason": ann.invalid_reason,
                    }
                )
            elif not was_valid and ann.valid:
                restored.append(ann.annotation_id)
        return invalidated, restored


def _default_reader(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """延迟优先使用 io_ext.read_any_asset（保留 M7 五类格式并支持 OBJ/XYZ/LAS）"""
    try:
        from .io_ext.registry import read_any_asset

        return read_any_asset(path, options)
    except ImportError:
        return read_asset(path, options)


def save_scene_project(
    project: SceneProject,
    path: Union[str, Path],
    *,
    rewrite_relative_paths: bool = False,
    source_base_dir: Optional[Path] = None,
    allow_external_paths: bool = True,
    allow_relative_escape: bool = True,
) -> Path:
    """校验并以原子替换方式保存 SceneProject（写入失败不会损坏已有目标文件）"""
    dest = Path(path)
    # 先在内存中完成完整校验与 JSON 序列化，失败时完全不触碰磁盘
    snapshot = SceneProject.from_dict(project.to_dict())
    if rewrite_relative_paths:
        for res in snapshot.resources:
            resolved, _block = _resolve_resource_path(
                res,
                base_dir=source_base_dir,
                allow_external_paths=allow_external_paths,
                allow_relative_escape=allow_relative_escape,
            )
            if resolved is not None:
                portable, mode = _to_portable_path(resolved, dest.parent)
                res.path = portable
                res.path_mode = mode
    snapshot.updated_at = _utc_now_iso()
    data = snapshot.to_dict()
    encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=str(dest.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())
        os.replace(str(tmp_path), str(dest))
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise

    # 仅在原子替换成功后回写调用方对象中的路径和时间戳
    if rewrite_relative_paths:
        for orig_res, snap_res in zip(project.resources, snapshot.resources):
            orig_res.path = snap_res.path
            orig_res.path_mode = snap_res.path_mode
    project.updated_at = snapshot.updated_at
    return dest


def load_scene_project(path: Union[str, Path]) -> SceneProject:
    """读取并严格校验 SceneProject JSON 清单"""
    src = Path(path)
    if not src.exists():
        raise SceneProjectError(f"工程文件不存在: {src}", code="FILE_NOT_FOUND", path=str(src))
    try:
        raw_text = src.read_text(encoding="utf-8")
    except OSError as exc:
        raise SceneProjectError(f"无法读取工程文件: {exc}", code="READ_ERROR", path=str(src)) from exc
    except UnicodeDecodeError as exc:
        raise SceneProjectError(f"工程文件编码无效（期望 UTF-8）: {exc}", code="ENCODING_ERROR", path=str(src)) from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SceneProjectError(
            f"工程清单 JSON 解析失败: {exc}",
            code="INVALID_JSON",
            path=str(src),
        ) from exc

    return SceneProject.from_dict(data)


def capture_scene_project(
    scene_view: Any,
    measure_tool: Any = None,
    *,
    name: str = "Scene Project",
    project_path: Optional[Union[str, Path]] = None,
    unit: str = "",
    groups: Optional[Sequence[LayerGroup]] = None,
    layer_group_map: Optional[Mapping[str, str]] = None,
    runtime_to_project_layer_id: Optional[Mapping[str, str]] = None,
    resource_options: Optional[Mapping[str, ReadOptions]] = None,
    annotations: Optional[Sequence[AnnotationRecord]] = None,
    compute_sha256: bool = False,
) -> SceneProject:
    """从现有 VispySceneView（及可选 MeasureTool）捕获声明式 SceneProject"""
    base_dir = Path(project_path).parent if project_path is not None else None
    project = SceneProject(
        name=name,
        unit=unit or (getattr(measure_tool, "unit", "") if measure_tool is not None else ""),
        target_up=str(getattr(scene_view, "target_up", AxisUp.Z_UP.value)),
    )
    if groups:
        for g in groups:
            project.groups.append(LayerGroup.from_dict(g.to_dict()))

    res_key_to_id: Dict[Tuple[str, str], str] = {}
    runtime_to_proj: Dict[str, str] = {}
    layers = scene_view.layers()
    for order_idx, info in enumerate(layers):
        src = str(info.source or "")
        if not src:
            continue
        opts = (resource_options or {}).get(src)
        if opts is None:
            meta = info.metadata or {}
            step = int(meta.get("sample_step", 1)) if "sample_step" in meta else 1
            opts = ReadOptions(sample_step=max(1, step))
        opts_dict = _read_options_to_dict(opts)
        norm_key = (str(Path(src).resolve()) if Path(src).exists() else src, json.dumps(opts_dict, sort_keys=True))
        rid = res_key_to_id.get(norm_key)
        if rid is None:
            res_meta = _extract_json_safe_metadata(info.metadata or {})
            res = project.add_resource(
                src,
                format=_format_to_str(info.asset_format),
                name=Path(src).name,
                read_options=opts,
                base_dir=base_dir,
                compute_sha256=compute_sha256,
                metadata=res_meta,
            )
            rid = res.resource_id
            res_key_to_id[norm_key] = rid

        preferred_lid = (runtime_to_project_layer_id or {}).get(info.layer_id) or info.layer_id
        if project.get_layer(preferred_lid) is not None:
            preferred_lid = None  # 自动分配唯一 ID

        gid = (layer_group_map or {}).get(info.layer_id) or (
            (layer_group_map or {}).get(preferred_lid) if preferred_lid else None
        )
        lyr = project.add_layer_instance(
            rid,
            layer_id=preferred_lid,
            name=info.name,
            group_id=gid,
            order=order_idx,
            visible=info.visible,
            transform=info.transform,
            color_mode=info.color_mode,
            solid_color=info.solid_color,
            point_size=info.point_size,
        )
        lyr.source_up = str(info.source_up or AxisUp.UNKNOWN.value)
        lyr.target_up = str(info.target_up or project.target_up)
        lyr.axis_converted = bool(info.axis_converted)
        runtime_to_proj[info.layer_id] = lyr.layer_id

    project.camera = CameraRecord.from_camera_state(scene_view.camera_state)

    if annotations:
        for ann in annotations:
            project.annotations.append(AnnotationRecord.from_dict(ann.to_dict()))
    elif measure_tool is not None and getattr(measure_tool, "points", None):
        pts = list(measure_tool.points)
        if pts:
            anchors = [
                AnnotationAnchor(position=tuple(float(v) for v in pt.position))
                for pt in pts
            ]
            label = ""
            if hasattr(measure_tool, "summary"):
                label = str(measure_tool.summary().get("formatted_total") or "")
            project.annotations.append(
                AnnotationRecord(
                    annotation_id="measure_1",
                    kind="distance" if len(anchors) >= 2 else "point",
                    label=label,
                    anchors=anchors,
                    unit=str(getattr(measure_tool, "unit", "")),
                )
            )

    project.validate()
    return project


def _extract_json_safe_metadata(meta: Mapping[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in meta.items():
        if not isinstance(k, str):
            continue
        try:
            out[k] = _ensure_json_safe(v, f"metadata.{k}")
        except SceneProjectError:
            continue
    return out


def apply_scene_project(
    project: SceneProject,
    scene_view: Any,
    measure_tool: Any = None,
    *,
    base_dir: Optional[Union[str, Path]] = None,
    external_path_resolver: Optional[Callable[[ResourceRef], Optional[Union[str, Path]]]] = None,
    allow_external_paths: bool = False,
    allow_relative_escape: bool = False,
    clear_existing: bool = True,
    preserve_existing_on_all_failed: bool = True,
    reader: Optional[Callable[[Union[str, Path], Optional[ReadOptions]], SceneAsset]] = None,
) -> RestoreReport:
    """
    按 M15.3 恢复顺序将 SceneProject 恢复到 VispySceneView（及可选 MeasureTool）：
    1. 校验版本与引用（失败时绝不破坏用户现有图层）
    2. 建立图层占位
    3. 分批读取（共享资源只读一次；相对路径逃逸/外部路径交由宿主解析；单资源失败不中断其余图层）
    4. 应用图层状态（若 preserve_existing_on_all_failed=True 且工程有图层但全部失败，保留现有场景）
    5. 恢复相机与标注（检查几何索引有效性并输出提示）
    """
    # 1. 校验版本与引用（任何校验失败都在改动 scene_view 前直接抛错）
    project.validate()
    base_path = Path(base_dir) if base_dir is not None else None
    load_fn = reader or _default_reader

    report = RestoreReport(schema_version=project.schema_version)

    # 2. 建立图层占位
    ordered_layers = sorted(project.layers, key=lambda l: l.order)
    placeholder_map: Dict[str, PlaceholderLayer] = {}
    for lyr in ordered_layers:
        res = project.get_resource(lyr.resource_id)
        if res is not None:
            resolved_preview, block_reason = _resolve_resource_path(
                res,
                base_path,
                external_path_resolver,
                allow_external_paths=allow_external_paths,
                allow_relative_escape=allow_relative_escape,
            )
            expected = str(resolved_preview) if resolved_preview is not None else res.path
        else:
            expected = ""
            block_reason = "引用资源不存在"
        ph = PlaceholderLayer(
            layer_id=lyr.layer_id,
            resource_id=lyr.resource_id,
            name=lyr.name,
            expected_path=expected,
            group_id=lyr.group_id,
            status="pending",
            reason=block_reason,
        )
        placeholder_map[lyr.layer_id] = ph
        report.placeholders.append(ph)

    # 3. 预读取全部资源（在清空现有场景前完成读取，确保工程整体损坏时不破坏用户现有图层）
    resource_assets: Dict[Tuple[str, str], SceneAsset] = {}
    resource_errors: Dict[Tuple[str, str], Tuple[str, str]] = {}  # key -> ("missing"|"error", reason)
    layer_load_plan: List[Tuple[LayerInstance, SceneAsset]] = []

    for lyr in ordered_layers:
        res = project.get_resource(lyr.resource_id)
        if res is None:
            continue
        ph = placeholder_map[lyr.layer_id]
        opts_dict = lyr.read_options if lyr.read_options is not None else res.read_options
        cache_key = (res.resource_id, json.dumps(opts_dict, sort_keys=True))

        if cache_key not in resource_assets and cache_key not in resource_errors:
            resolved, block_reason = _resolve_resource_path(
                res,
                base_path,
                external_path_resolver,
                allow_external_paths=allow_external_paths,
                allow_relative_escape=allow_relative_escape,
            )
            if block_reason:
                resource_errors[cache_key] = ("missing", block_reason)
                report.missing_resources.append(
                    {
                        "resource_id": res.resource_id,
                        "path": res.path,
                        "resolved_path": "",
                        "reason": block_reason,
                    }
                )
            elif resolved is None or not resolved.exists() or not resolved.is_file():
                reason = f"源文件不存在: {resolved}"
                resource_errors[cache_key] = ("missing", reason)
                report.missing_resources.append(
                    {
                        "resource_id": res.resource_id,
                        "path": res.path,
                        "resolved_path": str(resolved or ""),
                        "reason": reason,
                    }
                )
            else:
                opts = _read_options_from_dict(opts_dict)
                if res.format and opts.format_hint is None:
                    try:
                        opts.format_hint = AssetFormat(res.format)
                    except ValueError:
                        opts.format_hint = res.format  # type: ignore[assignment]
                try:
                    asset = load_fn(resolved, opts)
                    resource_assets[cache_key] = asset
                    report.read_count_by_resource[res.resource_id] = (
                        report.read_count_by_resource.get(res.resource_id, 0) + 1
                    )
                except Exception as exc:
                    reason = str(exc)
                    resource_errors[cache_key] = ("error", reason)
                    report.failed_resources.append(
                        {
                            "resource_id": res.resource_id,
                            "path": str(resolved),
                            "reason": reason,
                        }
                    )

        if cache_key in resource_errors:
            status, reason = resource_errors[cache_key]
            ph.status = status
            ph.reason = reason
            report.warnings.append(f"图层 {lyr.name}（{lyr.layer_id}）未加载：{reason}")
            continue

        layer_load_plan.append((lyr, resource_assets[cache_key]))

    # 若工程声明了图层但全部读取失败/缺失，默认保留用户现有场景不被破坏
    if clear_existing and preserve_existing_on_all_failed and ordered_layers and not layer_load_plan:
        report.warnings.append("工程中全部图层均缺失或读取失败，已保留当前现有场景不被清空")
        return report

    if clear_existing:
        scene_view.clear_scene()
        if measure_tool is not None and hasattr(measure_tool, "clear"):
            measure_tool.clear()

    # 4. 挂载图层并应用状态
    ordered_runtime_ids: List[str] = []
    for lyr, asset in layer_load_plan:
        ph = placeholder_map[lyr.layer_id]
        eff_visible = project.effective_layer_visible(lyr.layer_id)
        runtime_id = scene_view.add_asset(
            asset,
            transform=lyr.to_transform(),
            name=lyr.name,
            visible=eff_visible,
            fit=False,
        )
        ph.status = "ready"
        ph.runtime_layer_id = runtime_id
        report.loaded_layers[lyr.layer_id] = runtime_id
        report.runtime_to_project[runtime_id] = lyr.layer_id
        ordered_runtime_ids.append(runtime_id)

        try:
            scene_view.set_color_mode(
                runtime_id,
                lyr.color_mode,
                color=lyr.solid_color,
                point_size=lyr.point_size,
            )
        except Exception as exc:
            report.warnings.append(
                f"图层 {lyr.name}（{lyr.layer_id}）不支持着色模式 {lyr.color_mode}，已回退 original: {exc}"
            )
            try:
                scene_view.set_color_mode(runtime_id, ColorMode.ORIGINAL, point_size=lyr.point_size)
            except Exception:
                pass

        # 校核标注几何索引
        inv, _ = project.revalidate_annotations_for_layer(lyr.layer_id, asset)
        for item in inv:
            report.invalid_annotations.append(item)
            report.warnings.append(f"标注 {item['annotation_id']} 失效：{item['reason']}")

    if ordered_runtime_ids and hasattr(scene_view, "reorder_layers"):
        scene_view.reorder_layers(ordered_runtime_ids)

    # 5. 恢复相机与标注
    cam = project.camera
    scene_view.set_camera_state(
        center=cam.center,
        distance=cam.distance,
        elevation=cam.elevation,
        azimuth=cam.azimuth,
        fov=cam.fov,
    )
    report.camera_restored = True

    if measure_tool is not None:
        if project.unit:
            measure_tool.set_unit(project.unit)
        restored_measure = False
        for ann in project.annotations:
            if ann.kind in ("distance", "point") and ann.anchors and not restored_measure:
                if ann.unit:
                    measure_tool.set_unit(ann.unit)
                for anchor in ann.anchors:
                    measure_tool.add_point(anchor.position)
                restored_measure = True
                report.annotations_restored += 1
            elif ann.anchors:
                report.annotations_restored += 1
    else:
        report.annotations_restored = len(project.annotations)

    # 检查引用了缺失图层或未知图层的标注锚点，保留失效提示
    for ann in project.annotations:
        for anchor in ann.anchors:
            if anchor.layer_id and anchor.layer_id not in report.loaded_layers:
                ph = placeholder_map.get(anchor.layer_id)
                if ph is not None and ph.status in ("missing", "error"):
                    anchor.valid = False
                    anchor.invalid_reason = f"关联图层缺失（{ph.reason}）"
                    ann.valid = False
                    ann.invalid_reason = anchor.invalid_reason
                elif ph is None:
                    anchor.valid = False
                    anchor.invalid_reason = f"关联图层不存在: {anchor.layer_id}"
                    ann.valid = False
                    ann.invalid_reason = anchor.invalid_reason
                else:
                    continue
                item = {
                    "annotation_id": ann.annotation_id,
                    "layer_id": anchor.layer_id,
                    "reason": ann.invalid_reason,
                }
                report.invalid_annotations.append(item)
                report.warnings.append(f"标注 {ann.annotation_id} 失效：{ann.invalid_reason}")

    return report


def load_and_apply_scene_project(
    path: Union[str, Path],
    scene_view: Any,
    measure_tool: Any = None,
    *,
    external_path_resolver: Optional[Callable[[ResourceRef], Optional[Union[str, Path]]]] = None,
    allow_external_paths: bool = False,
    allow_relative_escape: bool = False,
    clear_existing: bool = True,
    preserve_existing_on_all_failed: bool = True,
    reader: Optional[Callable[[Union[str, Path], Optional[ReadOptions]], SceneAsset]] = None,
) -> Tuple[SceneProject, RestoreReport]:
    """安全加载并应用场景工程：JSON/版本损坏时直接抛错，绝不触碰用户现有图层"""
    proj_path = Path(path)
    project = load_scene_project(proj_path)
    report = apply_scene_project(
        project,
        scene_view,
        measure_tool,
        base_dir=proj_path.parent,
        external_path_resolver=external_path_resolver,
        allow_external_paths=allow_external_paths,
        allow_relative_escape=allow_relative_escape,
        clear_existing=clear_existing,
        preserve_existing_on_all_failed=preserve_existing_on_all_failed,
        reader=reader,
    )
    return project, report


def relink_resource(
    project: SceneProject,
    resource_id: str,
    new_path: Union[str, Path],
    *,
    scene_view: Any = None,
    runtime_layer_map: Optional[Dict[str, str]] = None,
    base_dir: Optional[Union[str, Path]] = None,
    reader: Optional[Callable[[Union[str, Path], Optional[ReadOptions]], SceneAsset]] = None,
    compute_sha256: bool = False,
) -> RelinkReport:
    """
    重新关联缺失资源：
    - 更新 ResourceRef 路径（优先相对于 base_dir）
    - 重新读取文件并更新元数据
    - 若传入 scene_view，则挂载/替换所有共享该资源的图层实例，保留顺序/变换/着色/显隐
    - 对所有引用相关图层的标注执行几何索引有效性复核，失效项保留并明确标注原因
    """
    res = project.get_resource(resource_id)
    if res is None:
        raise SceneProjectError(f"资源引用不存在: {resource_id}", code="UNKNOWN_REFERENCE")

    new_file = Path(new_path)
    if not new_file.exists() or not new_file.is_file():
        raise SceneProjectError(f"重连目标文件不存在: {new_file}", code="FILE_NOT_FOUND", path=str(new_file))

    load_fn = reader or _default_reader
    old_path = res.path
    base_path = Path(base_dir) if base_dir is not None else None
    portable, mode = _to_portable_path(new_file, base_path)

    # 先验证新文件可读取
    opts = res.to_read_options()
    if res.format and opts.format_hint is None:
        try:
            opts.format_hint = AssetFormat(res.format)
        except ValueError:
            opts.format_hint = res.format  # type: ignore[assignment]
    asset = load_fn(new_file, opts)

    res.path = portable
    res.path_mode = mode
    res.name = new_file.name
    res.format = _format_to_str(asset.asset_format) or res.format
    res.metadata = _extract_json_safe_metadata(asset.metadata or {})
    if compute_sha256:
        res.sha256 = _compute_sha256(new_file)
    project.updated_at = _utc_now_iso()

    report = RelinkReport(
        resource_id=resource_id,
        old_path=old_path,
        new_path=res.path,
    )

    affected_layers = sorted(project.layers_for_resource(resource_id), key=lambda l: l.order)
    layer_map = runtime_layer_map if runtime_layer_map is not None else {}

    for lyr in affected_layers:
        report.relinked_layers.append(lyr.layer_id)
        lyr_asset = asset
        if lyr.read_options is not None and lyr.read_options != res.read_options:
            lyr_asset = load_fn(new_file, _read_options_from_dict(lyr.read_options))

        # 更新图层场景实例
        if scene_view is not None:
            old_runtime_id = layer_map.get(lyr.layer_id)
            if old_runtime_id and hasattr(scene_view, "remove_layer"):
                scene_view.remove_layer(old_runtime_id)

            eff_visible = project.effective_layer_visible(lyr.layer_id)
            new_runtime_id = scene_view.add_asset(
                lyr_asset,
                transform=lyr.to_transform(),
                name=lyr.name,
                visible=eff_visible,
                fit=False,
            )
            layer_map[lyr.layer_id] = new_runtime_id
            report.runtime_layer_map[lyr.layer_id] = new_runtime_id

            try:
                scene_view.set_color_mode(
                    new_runtime_id,
                    lyr.color_mode,
                    color=lyr.solid_color,
                    point_size=lyr.point_size,
                )
            except Exception as exc:
                report.warnings.append(
                    f"重连图层 {lyr.name}（{lyr.layer_id}）后无法恢复着色模式 {lyr.color_mode}: {exc}"
                )

        # 复核引用该图层的标注索引
        for ann in project.annotations:
            if any(a.layer_id == lyr.layer_id for a in ann.anchors):
                report.checked_annotations += 1
        inv, rest = project.revalidate_annotations_for_layer(lyr.layer_id, lyr_asset)
        report.invalidated_annotations.extend(inv)
        report.restored_annotations.extend(rest)

    if scene_view is not None and hasattr(scene_view, "reorder_layers"):
        ordered_rids = [
            layer_map[l.layer_id]
            for l in sorted(project.layers, key=lambda x: x.order)
            if l.layer_id in layer_map
        ]
        if ordered_rids:
            scene_view.reorder_layers(ordered_rids)

    return report


def set_group_visible(
    project: SceneProject,
    group_id: str,
    visible: bool,
    scene_view: Any = None,
    runtime_layer_map: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """设置分组显隐并级联同步至场景视图内所有子分组与图层"""
    grp = project.get_group(group_id)
    if grp is None:
        raise SceneProjectError(f"分组不存在: {group_id}", code="UNKNOWN_REFERENCE")
    grp.visible = bool(visible)
    project.updated_at = _utc_now_iso()

    # 找出所有后代分组
    children_map: Dict[str, List[str]] = {}
    for g in project.groups:
        if g.parent_id:
            children_map.setdefault(g.parent_id, []).append(g.group_id)

    affected_groups = set()
    stack = [group_id]
    while stack:
        curr = stack.pop()
        if curr in affected_groups:
            continue
        affected_groups.add(curr)
        stack.extend(children_map.get(curr, []))

    affected_layers: List[str] = []
    for lyr in project.layers:
        if lyr.group_id in affected_groups:
            affected_layers.append(lyr.layer_id)
            if scene_view is not None and runtime_layer_map and lyr.layer_id in runtime_layer_map:
                scene_view.set_layer_visible(
                    runtime_layer_map[lyr.layer_id],
                    project.effective_layer_visible(lyr.layer_id),
                )
    return affected_layers
