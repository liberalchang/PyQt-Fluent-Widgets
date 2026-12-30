# coding:utf-8
"""图片平面读取器（QImage 解码，支持中文路径）"""

from pathlib import Path

from ..errors import SceneError
from ..image_decode import decode_image_qimage
from ..models import AssetFormat, AxisUp, ImagePlaneData, SceneAsset, build_image_plane_corners
from ..options import ReadOptions


def _read_image(path: Path, options: ReadOptions) -> SceneAsset:
    raw = path.read_bytes()
    if len(raw) == 0:
        raise SceneError(
            "图片文件为空（0 字节）",
            code="EMPTY_FILE",
            source=str(path),
            asset_format=AssetFormat.IMAGE,
        )

    try:
        rgba, has_alpha = decode_image_qimage(raw, flip_v=options.flip_image_v)
    except ValueError as exc:
        raise SceneError(
            "无法解码图片文件（数据损坏或格式不支持）",
            code="INVALID_IMAGE",
            source=str(path),
            asset_format=AssetFormat.IMAGE,
            hint="支持 PNG / JPG / JPEG / BMP 格式",
        ) from exc

    pixel_scale = options.normalized_image_scale() * options.normalized_scale()
    plane = (options.image_plane or "xz").lower()
    if plane not in ("xz", "xy", "yz"):
        plane = "xz"

    corners = build_image_plane_corners(rgba.shape[1], rgba.shape[0], pixel_scale, plane)
    payload = ImagePlaneData(
        rgba=rgba,
        width=rgba.shape[1],
        height=rgba.shape[0],
        has_alpha=has_alpha,
        pixel_scale=pixel_scale,
        plane=plane,
        corners=corners,
    )
    metadata = {
        "width": int(rgba.shape[1]),
        "height": int(rgba.shape[0]),
        "has_alpha": has_alpha,
        "plane": plane,
        "pixel_scale": pixel_scale,
        "aspect_ratio": float(rgba.shape[1]) / float(max(1, rgba.shape[0])),
    }
    return SceneAsset(
        asset_format=AssetFormat.IMAGE,
        source=str(path),
        name=path.name,
        payload=payload,
        source_up=AxisUp.UNKNOWN.value,
        current_up=AxisUp.UNKNOWN.value,
        axis_converted=False,
        unit_hint=None,
        scale_applied=options.normalized_scale(),
        local_bounds=payload.bounds,
        warnings=[],
        metadata=metadata,
    )
