# coding:utf-8
"""Internal colormap, shading, material snapshot, and color-mode mixin for VispySceneView."""

import math
from typing import Any, Dict, Optional, Sequence, Tuple, Union

import numpy as np

from .scene_assets import (
    ColorMode,
    ImagePlaneData,
    MeshData,
    PointCloudData,
    SceneAsset,
    SubMeshData,
)


def _normalize_rgba(color: Union[str, Sequence[float]]) -> Tuple[float, float, float, float]:
    if isinstance(color, str):
        from PySide6.QtGui import QColor

        qc = QColor(color)
        if not qc.isValid():
            return (0.2, 0.6, 0.95, 1.0)
        return (qc.redF(), qc.greenF(), qc.blueF(), qc.alphaF())
    vals = [float(v) for v in color]
    if len(vals) == 3:
        vals.append(1.0)
    if len(vals) != 4:
        raise ValueError(f"颜色值长度必须为 3 或 4，当前为 {color!r}")
    if any(v > 1.0 for v in vals):
        vals = [v / 255.0 for v in vals]
    return tuple(max(0.0, min(1.0, v)) for v in vals)  # type: ignore[return-value]


def sample_scalar_colormap(t: float) -> Tuple[float, float, float]:
    """按归一化标量 t in [0, 1] 采样伪彩 RGB（与 _scalar_to_colormap 严格一致）"""
    u = max(0.0, min(1.0, float(t)))
    r = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 3.0)))
    g = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 2.0)))
    b = max(0.0, min(1.0, 1.5 - abs(4.0 * u - 1.0)))
    return (r, g, b)


def scalar_to_colormap_with_range(
    values: np.ndarray,
) -> Tuple[np.ndarray, Optional[float], Optional[float]]:
    """简洁的蓝-青-绿-黄-红伪彩色映射，同时返回 (vmin, vmax) 供色阶条同步。"""
    arr = np.asarray(values, dtype=np.float32)
    if arr.size == 0:
        return np.empty((0, 4), dtype=np.float32), None, None
    finite = np.isfinite(arr)
    if not finite.any():
        rgba = np.full((arr.size, 4), 0.5, dtype=np.float32)
        rgba[:, 3] = 1.0
        return rgba, None, None
    v_min = float(np.nanmin(arr))
    v_max = float(np.nanmax(arr))
    span = v_max - v_min
    if not math.isfinite(span) or span < 1e-12:
        t = np.full(arr.shape, 0.5, dtype=np.float32)
    else:
        t = np.clip((arr - v_min) / span, 0.0, 1.0)

    r = np.clip(1.5 - np.abs(4.0 * t - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * t - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * t - 1.0), 0.0, 1.0)
    a = np.ones_like(t, dtype=np.float32)
    return np.column_stack((r, g, b, a)).astype(np.float32), v_min, v_max


def _scalar_to_colormap(values: np.ndarray) -> np.ndarray:
    """简洁的蓝-青-绿-黄-红伪彩色映射（无 matplotlib 依赖）"""
    rgba, _, _ = scalar_to_colormap_with_range(values)
    return rgba


def compute_lambertian_colors(
    base_rgba: np.ndarray,
    normals: np.ndarray,
    light_dir: Sequence[float] = (1.0, 1.0, 1.0),
    ambient: float = 0.28,
) -> np.ndarray:
    """基于法线与方向光的纯 NumPy Lambertian 着色（不修改输入数组）"""
    base = np.asarray(base_rgba, dtype=np.float32)
    norms = np.asarray(normals, dtype=np.float32)
    if base.ndim == 1:
        base = np.tile(base.reshape(1, -1), (len(norms), 1))
    if base.shape[0] != norms.shape[0] or norms.ndim != 2 or norms.shape[1] != 3:
        raise ValueError(f"法线数组形状 {norms.shape} 与颜色数量 {base.shape[0]} 不匹配")
    ld = np.asarray(light_dir, dtype=np.float32)
    ld_len = float(np.linalg.norm(ld))
    if not math.isfinite(ld_len) or ld_len < 1e-8:
        ld = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    else:
        ld = ld / ld_len
    lengths = np.linalg.norm(norms, axis=1, keepdims=True)
    unit_n = np.where(lengths > 1e-8, norms / np.maximum(lengths, 1e-8), 0.0)
    ndotl = np.abs(unit_n @ ld)
    amb = max(0.0, min(1.0, float(ambient)))
    factor = np.clip(amb + (1.0 - amb) * ndotl, 0.0, 1.0).reshape(-1, 1)
    out = base.copy()
    out[:, :3] = np.clip(out[:, :3] * factor, 0.0, 1.0)
    return out.astype(np.float32)


def _snapshot_asset(asset: SceneAsset) -> SceneAsset:
    """浅层隔离并复制可变数组引用，确保外部或临时改色不会污染原始数据"""
    payload = asset.payload
    if isinstance(payload, PointCloudData):
        new_payload = PointCloudData(
            xyz=payload.xyz.copy(),
            rgb=payload.rgb.copy() if payload.rgb is not None else None,
            intensity=payload.intensity.copy() if payload.intensity is not None else None,
            raw_point_count=payload.raw_point_count,
            point_count=payload.point_count,
            sample_step=payload.sample_step,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    elif isinstance(payload, MeshData):
        new_subs = []
        for sm in payload.submeshes:
            new_subs.append(
                SubMeshData(
                    name=sm.name,
                    vertices=sm.vertices.copy(),
                    faces=sm.faces.copy(),
                    color=tuple(sm.color),
                    vertex_colors=sm.vertex_colors.copy() if sm.vertex_colors is not None else None,
                    normals=sm.normals.copy() if sm.normals is not None else None,
                    translucent=sm.translucent,
                    render_order=sm.render_order,
                    texture=sm.texture.copy() if sm.texture is not None else None,
                    texcoords=sm.texcoords.copy() if sm.texcoords is not None else None,
                    bounds=sm.bounds.copy() if sm.bounds is not None else None,
                )
            )
        new_payload = MeshData(
            submeshes=new_subs,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    elif isinstance(payload, ImagePlaneData):
        new_payload = ImagePlaneData(
            rgba=payload.rgba.copy(),
            width=payload.width,
            height=payload.height,
            has_alpha=payload.has_alpha,
            pixel_scale=payload.pixel_scale,
            plane=payload.plane,
            corners=payload.corners.copy() if payload.corners is not None else None,
            bounds=payload.bounds.copy() if payload.bounds is not None else None,
        )
    else:
        raise TypeError(f"不支持的 SceneAsset payload 类型: {type(payload)!r}")

    return SceneAsset(
        asset_format=asset.asset_format,
        source=asset.source,
        name=asset.name,
        payload=new_payload,
        source_up=asset.source_up,
        current_up=asset.current_up,
        axis_converted=asset.axis_converted,
        unit_hint=asset.unit_hint,
        scale_applied=asset.scale_applied,
        local_bounds=asset.local_bounds.copy() if asset.local_bounds is not None else None,
        warnings=list(asset.warnings),
        metadata=dict(asset.metadata),
    )


def _snapshot_materials(asset: SceneAsset) -> Dict[str, Any]:
    """保存原始材质快照用于 reset_material 无损恢复"""
    payload = asset.payload
    if isinstance(payload, PointCloudData):
        return {
            "kind": "pointcloud",
            "rgb": payload.rgb.copy() if payload.rgb is not None else None,
            "intensity": payload.intensity.copy() if payload.intensity is not None else None,
        }
    if isinstance(payload, MeshData):
        return {
            "kind": "mesh",
            "submeshes": [
                {
                    "color": tuple(sm.color),
                    "vertex_colors": sm.vertex_colors.copy() if sm.vertex_colors is not None else None,
                    "texture": sm.texture.copy() if sm.texture is not None else None,
                    "texcoords": sm.texcoords.copy() if sm.texcoords is not None else None,
                    "translucent": sm.translucent,
                }
                for sm in payload.submeshes
            ],
        }
    if isinstance(payload, ImagePlaneData):
        return {
            "kind": "image",
            "rgba": payload.rgba.copy(),
            "has_alpha": payload.has_alpha,
        }
    return {"kind": "unknown"}


class _SceneViewMaterialMixin:
    """Plain Python mixin providing point-cloud/mesh/image coloring, render mode, and lighting.

    Declares NO PySide6 Signal attributes (all Signals live on VispySceneView).
    """

    def _initial_pointcloud_colors_with_meta(
        self, payload: PointCloudData
    ) -> Tuple[Any, Optional[str], Optional[Tuple[float, float]]]:
        if payload.rgb is not None:
            alpha = np.ones((len(payload.rgb), 1), dtype=np.float32)
            return np.hstack((payload.rgb, alpha)).astype(np.float32), None, None
        if payload.intensity is not None:
            colors, vmin, vmax = scalar_to_colormap_with_range(payload.intensity)
            srange = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            return colors, "intensity", srange
        colors, vmin, vmax = scalar_to_colormap_with_range(payload.xyz[:, 2])
        srange = (vmin, vmax) if (vmin is not None and vmax is not None) else None
        return colors, "height", srange

    def _initial_pointcloud_colors(self, payload: PointCloudData) -> Any:
        colors, _, _ = self._initial_pointcloud_colors_with_meta(payload)
        return colors

    def set_color_mode(
        self,
        layer_id: str,
        mode: Union[ColorMode, str],
        color: Optional[Union[str, Sequence[float]]] = None,
        point_size: Optional[float] = None,
    ) -> bool:
        """临时覆盖图层着色模式或点大小，不破坏原始颜色/贴图"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False

        cm = mode if isinstance(mode, ColorMode) else ColorMode(str(mode).lower())
        supported = rec.asset.available_color_modes()
        if cm not in supported:
            raise ValueError(
                f"图层 {rec.name} 不支持着色模式 {cm.value}，可用模式: {[m.value for m in supported]}"
            )

        if color is not None:
            rec.solid_color = _normalize_rgba(color)
        if point_size is not None:
            rec.point_size = max(0.5, float(point_size))

        rec.color_mode = cm
        payload = rec.asset.payload

        if isinstance(payload, PointCloudData):
            s_field: Optional[str] = None
            s_range: Optional[Tuple[float, float]] = None
            if cm == ColorMode.ORIGINAL:
                disp, s_field, s_range = self._initial_pointcloud_colors_with_meta(payload)
            elif cm == ColorMode.SOLID:
                disp = np.tile(np.array(rec.solid_color, dtype=np.float32), (len(payload.xyz), 1))
            elif cm == ColorMode.HEIGHT:
                disp, vmin, vmax = scalar_to_colormap_with_range(payload.xyz[:, 2])
                s_field = "height"
                s_range = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            elif cm == ColorMode.RGB and rec.material_snapshot.get("rgb") is not None:
                rgb = rec.material_snapshot["rgb"]
                alpha = np.ones((len(rgb), 1), dtype=np.float32)
                disp = np.hstack((rgb, alpha)).astype(np.float32)
            elif cm == ColorMode.INTENSITY and rec.material_snapshot.get("intensity") is not None:
                disp, vmin, vmax = scalar_to_colormap_with_range(rec.material_snapshot["intensity"])
                s_field = "intensity"
                s_range = (vmin, vmax) if (vmin is not None and vmax is not None) else None
            else:
                disp, s_field, s_range = self._initial_pointcloud_colors_with_meta(payload)

            if s_field is not None and s_range is not None:
                rec.asset.metadata["scalar_field"] = s_field
                rec.asset.metadata["scalar_range"] = s_range
                rec.asset.metadata["colormap"] = "jet_simple"
            else:
                rec.asset.metadata.pop("scalar_field", None)
                rec.asset.metadata.pop("scalar_range", None)

            if rec.lighting_enabled and rec.asset.metadata.get("normals") is not None:
                disp = compute_lambertian_colors(disp, rec.asset.metadata["normals"], rec.light_dir)

            rec.active_display_colors = disp
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(colors=disp, sizes=rec.point_size)
        elif isinstance(payload, MeshData):
            orig_subs = rec.material_snapshot["submeshes"]
            display_list = []
            mesh_vmin: Optional[float] = None
            mesh_vmax: Optional[float] = None
            if cm == ColorMode.HEIGHT and payload.submeshes:
                all_z = np.concatenate([sm.vertices[:, 2] for sm in payload.submeshes if len(sm.vertices) > 0])
                if all_z.size > 0 and np.isfinite(all_z).any():
                    mesh_vmin = float(np.nanmin(all_z))
                    mesh_vmax = float(np.nanmax(all_z))
            if cm == ColorMode.HEIGHT and mesh_vmin is not None and mesh_vmax is not None:
                rec.asset.metadata["scalar_field"] = "height"
                rec.asset.metadata["scalar_range"] = (mesh_vmin, mesh_vmax)
                rec.asset.metadata["colormap"] = "jet_simple"
            else:
                rec.asset.metadata.pop("scalar_field", None)
                rec.asset.metadata.pop("scalar_range", None)
            for idx, (sm, orig) in enumerate(zip(payload.submeshes, orig_subs)):
                if cm == ColorMode.ORIGINAL:
                    display_list.append(
                        {
                            "color": orig["color"],
                            "vertex_colors": orig["vertex_colors"],
                            "texture": orig["texture"],
                            "texcoords": orig["texcoords"],
                            "translucent": orig["translucent"],
                        }
                    )
                elif cm == ColorMode.SOLID:
                    display_list.append(
                        {
                            "color": rec.solid_color,
                            "vertex_colors": None,
                            "texture": None,
                            "texcoords": None,
                            "translucent": rec.solid_color[3] < 0.99,
                        }
                    )
                elif cm == ColorMode.HEIGHT:
                    vc = _scalar_to_colormap(sm.vertices[:, 2])
                    display_list.append(
                        {
                            "color": (1.0, 1.0, 1.0, 1.0),
                            "vertex_colors": vc,
                            "texture": None,
                            "texcoords": None,
                            "translucent": False,
                        }
                    )
                elif cm == ColorMode.VERTEX and orig["vertex_colors"] is not None:
                    display_list.append(
                        {
                            "color": (1.0, 1.0, 1.0, 1.0),
                            "vertex_colors": orig["vertex_colors"],
                            "texture": None,
                            "texcoords": None,
                            "translucent": orig["translucent"],
                        }
                    )
                else:
                    display_list.append(
                        {
                            "color": orig["color"],
                            "vertex_colors": orig["vertex_colors"],
                            "texture": orig["texture"],
                            "texcoords": orig["texcoords"],
                            "translucent": orig["translucent"],
                        }
                    )

                if not self._is_degraded and self.canvas is not None and idx < len(rec.visual_ids):
                    entry = self.canvas.entries.get(rec.visual_ids[idx])
                    if entry is not None and hasattr(entry, "set_material"):
                        d = display_list[-1]
                        entry.set_material(
                            color=d["color"],
                            vertex_colors=d["vertex_colors"],
                            texture=d["texture"],
                            texcoords=d["texcoords"],
                            translucent=d["translucent"],
                        )
            rec.active_display_colors = display_list
        elif isinstance(payload, ImagePlaneData):
            orig_rgba = rec.material_snapshot["rgba"]
            if cm == ColorMode.ORIGINAL:
                disp_rgba = orig_rgba.copy()
                rec.active_display_colors = None
            else:
                tint = np.array(rec.solid_color, dtype=np.float32).reshape((1, 1, 4))
                disp_rgba = np.clip(orig_rgba.astype(np.float32) * tint, 0.0, 255.0).astype(np.uint8)
                rec.active_display_colors = disp_rgba
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(rgba=disp_rgba)

        if not self._is_degraded and self.canvas is not None and self.canvas.canvas:
            self.canvas.canvas.update()
        self.layersChanged.emit()
        return True

    def reset_material(self, layer_id: str) -> bool:
        """恢复图层原始颜色、顶点色、透明度和贴图"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        rec.solid_color = (0.2, 0.6, 0.95, 1.0)
        rec.point_size = 3.0
        result = self.set_color_mode(layer_id, ColorMode.ORIGINAL)
        rec.active_display_colors = None
        return result

    def set_render_mode(
        self,
        layer_id: str,
        mode: str,
        *,
        color: Optional[Union[str, Sequence[float]]] = None,
        width: Optional[float] = None,
    ) -> bool:
        """切换网格图层线框/实体渲染模式：'solid' | 'wireframe' | 'solid_wireframe'"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        mode_norm = str(mode or "solid").lower()
        if mode_norm not in ("solid", "wireframe", "solid_wireframe"):
            raise ValueError(f"不支持的渲染模式: {mode!r}，可选: ('solid', 'wireframe', 'solid_wireframe')")
        if not isinstance(rec.asset.payload, MeshData):
            raise ValueError(f"图层 {rec.name} 不是网格类型，不支持渲染模式 {mode_norm}")

        if color is not None:
            rec.wireframe_color = _normalize_rgba(color)
        if width is not None:
            rec.wireframe_width = max(0.5, float(width))
        rec.render_mode = mode_norm
        rec.asset.metadata["render_mode"] = mode_norm

        if not self._is_degraded and self.canvas is not None:
            for vid in rec.visual_ids:
                entry = self.canvas.entries.get(vid)
                if entry is not None and hasattr(entry, "set_render_mode"):
                    entry.set_render_mode(
                        mode_norm,
                        color=rec.wireframe_color,
                        width=rec.wireframe_width,
                    )
            if self.canvas.canvas:
                self.canvas.canvas.update()
        self.layersChanged.emit()
        return True

    def set_lighting(
        self,
        layer_id: str,
        enabled: bool,
        *,
        shading: Optional[str] = None,
        light_dir: Optional[Sequence[float]] = None,
        ambient: float = 0.28,
    ) -> bool:
        """开关并配置图层法线方向光照（网格支持 smooth/flat/none；点云需 metadata['normals']）"""
        rec = self._layers.get(layer_id)
        if rec is None:
            return False
        en = bool(enabled)
        if shading is not None:
            sh = str(shading).lower()
            if sh not in ("smooth", "flat", "none"):
                raise ValueError(f"不支持的着色模式: {shading!r}，可选: ('smooth', 'flat', 'none')")
            rec.shading_mode = sh
        if light_dir is not None:
            if len(light_dir) != 3:
                raise ValueError("light_dir 必须包含 3 个分量 (x, y, z)")
            rec.light_dir = (float(light_dir[0]), float(light_dir[1]), float(light_dir[2]))

        payload = rec.asset.payload
        if isinstance(payload, MeshData):
            rec.lighting_enabled = en
            rec.asset.metadata["lighting_enabled"] = en
            rec.asset.metadata["shading_mode"] = rec.shading_mode
            rec.asset.metadata["light_dir"] = list(rec.light_dir)
            if not self._is_degraded and self.canvas is not None:
                for vid in rec.visual_ids:
                    entry = self.canvas.entries.get(vid)
                    if entry is not None and hasattr(entry, "set_lighting"):
                        entry.set_lighting(en, shading=rec.shading_mode, light_dir=rec.light_dir)
                if self.canvas.canvas:
                    self.canvas.canvas.update()
            self.layersChanged.emit()
            return True

        if isinstance(payload, PointCloudData):
            normals = rec.asset.metadata.get("normals")
            if en and normals is None:
                raise ValueError(f"点云图层 {rec.name} 不含法线数据（metadata['normals']），无法启用法线光照")
            rec.lighting_enabled = en
            rec.asset.metadata["lighting_enabled"] = en
            rec.asset.metadata["light_dir"] = list(rec.light_dir)
            # 基于当前着色模式重新计算，不修改原始 RGB
            if rec.color_mode == ColorMode.ORIGINAL:
                base, _, _ = self._initial_pointcloud_colors_with_meta(payload)
            elif rec.color_mode == ColorMode.SOLID:
                base = np.tile(np.array(rec.solid_color, dtype=np.float32), (len(payload.xyz), 1))
            elif rec.color_mode == ColorMode.HEIGHT:
                base = _scalar_to_colormap(payload.xyz[:, 2])
            elif rec.color_mode == ColorMode.RGB and rec.material_snapshot.get("rgb") is not None:
                rgb = rec.material_snapshot["rgb"]
                base = np.hstack((rgb, np.ones((len(rgb), 1), dtype=np.float32))).astype(np.float32)
            elif rec.color_mode == ColorMode.INTENSITY and rec.material_snapshot.get("intensity") is not None:
                base = _scalar_to_colormap(rec.material_snapshot["intensity"])
            else:
                base, _, _ = self._initial_pointcloud_colors_with_meta(payload)

            disp = compute_lambertian_colors(base, normals, rec.light_dir, ambient=ambient) if en else base
            rec.active_display_colors = disp
            if not self._is_degraded and self.canvas is not None and rec.visual_ids:
                entry = self.canvas.entries.get(rec.visual_ids[0])
                if entry is not None:
                    entry.update_data(colors=disp, sizes=rec.point_size)
                if self.canvas.canvas:
                    self.canvas.canvas.update()
            self.layersChanged.emit()
            return True

        raise ValueError(f"图层 {rec.name} 类型不支持法线光照")
