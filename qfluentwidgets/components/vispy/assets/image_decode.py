# coding:utf-8
"""共用图片解码能力（Pillow 可选 + Qt QImage 回退），供 GLB 纹理与图片读取器复用"""

import importlib
import io
from typing import Tuple

import numpy as np


def _qimage_to_rgba_array(image) -> Tuple[np.ndarray, bool]:
    from PySide6.QtGui import QImage

    has_alpha_format = image.hasAlphaChannel()
    rgba_img = image.convertToFormat(QImage.Format_RGBA8888)
    width = rgba_img.width()
    height = rgba_img.height()
    bytes_per_line = rgba_img.bytesPerLine()
    ptr = rgba_img.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8, count=height * bytes_per_line)
    arr = arr.reshape((height, bytes_per_line))
    if bytes_per_line > width * 4:
        arr = arr[:, : width * 4]
    rgba = arr.reshape((height, width, 4)).copy()
    has_alpha = bool(has_alpha_format or (rgba[:, :, 3] < 255).any())
    return rgba, has_alpha


def decode_image_qimage(raw_bytes: bytes, *, flip_v: bool = False) -> Tuple[np.ndarray, bool]:
    """直接使用 Qt QImage 解码图片字节为 (H, W, 4) uint8 RGBA 数组"""
    from PySide6.QtGui import QImage

    qimg = QImage()
    if not qimg.loadFromData(raw_bytes) or qimg.isNull():
        raise ValueError("QImage 无法解码图片数据")
    rgba, has_alpha = _qimage_to_rgba_array(qimg)
    if flip_v:
        rgba = rgba[::-1].copy()
    return rgba, has_alpha


def _decode_image_bytes(raw_bytes: bytes, *, flip_v: bool = False) -> Tuple[np.ndarray, bool]:
    """解码图片字节为 (H, W, 4) uint8 RGBA 数组，优先 Pillow，缺失时回退 QImage"""
    try:
        pil_mod = importlib.import_module("PIL.Image")
        with pil_mod.open(io.BytesIO(raw_bytes)) as img:
            has_alpha_mode = img.mode in ("RGBA", "LA", "PA") or (
                img.mode == "P" and "transparency" in img.info
            )
            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8).copy()
            has_alpha = bool(has_alpha_mode or (rgba[:, :, 3] < 255).any())
    except ImportError:
        from PySide6.QtGui import QImage

        qimg = QImage()
        if not qimg.loadFromData(raw_bytes) or qimg.isNull():
            raise ValueError("QImage 无法解码内嵌图片数据")
        rgba, has_alpha = _qimage_to_rgba_array(qimg)
    except Exception as exc:
        raise ValueError(f"图片解码失败: {exc}") from exc

    if flip_v:
        rgba = rgba[::-1].copy()
    return rgba, has_alpha
