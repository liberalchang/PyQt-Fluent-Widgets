# coding: utf-8
"""Color conversion utilities for DrawingView.

Internal standard: sRGB straight-alpha float RGBA in [0.0, 1.0].
Explicit constructors ``rgba_float`` and ``rgba_u8`` eliminate the ambiguity
between integer tuples like ``(1, 0, 0, 1)`` (near-transparent dark red in u8)
and float tuples like ``(1.0, 0.0, 0.0, 1.0)`` (opaque red).
"""
from __future__ import annotations

import math
from typing import Any, Sequence, Tuple, Union

from PySide6.QtGui import QColor

RGBAFloat = Tuple[float, float, float, float]


def _validate_finite(value: float, name: str) -> float:
    f = float(value)
    if not math.isfinite(f):
        raise ValueError(f"颜色分量 {name} 必须是有限数值: {value!r}")
    return f


def rgba_float(r: float, g: float, b: float, a: float = 1.0) -> RGBAFloat:
    """Construct validated sRGB straight-alpha float RGBA in [0.0, 1.0]."""
    rf = _validate_finite(r, "r")
    gf = _validate_finite(g, "g")
    bf = _validate_finite(b, "b")
    af = _validate_finite(a, "a")
    for ch_name, ch_val in (("r", rf), ("g", gf), ("b", bf), ("a", af)):
        if ch_val < 0.0 or ch_val > 1.0:
            raise ValueError(f"浮点颜色分量 {ch_name} 超出 [0, 1]: {ch_val}")
    return (rf, gf, bf, af)


def rgba_u8(r: int, g: int, b: int, a: int = 255) -> RGBAFloat:
    """Construct float RGBA from explicit 8-bit integer channels [0, 255]."""
    out = []
    for ch_name, ch_val in (("r", r), ("g", g), ("b", b), ("a", a)):
        if isinstance(ch_val, bool) or not isinstance(ch_val, (int,)):
            # Accept exact integer floats? No, stay strict on explicit u8 API.
            raise ValueError(f"8位颜色分量 {ch_name} 必须是整数: {ch_val!r}")
        if ch_val < 0 or ch_val > 255:
            raise ValueError(f"8位颜色分量 {ch_name} 超出 [0, 255]: {ch_val}")
        out.append(ch_val / 255.0)
    return (out[0], out[1], out[2], out[3])


def rgba_from_hex(hex_str: str, alpha: float = 1.0) -> RGBAFloat:
    """Parse ``#RGB``, ``#RRGGBB`` or ``#RRGGBBAA`` into float RGBA."""
    s = str(hex_str).strip()
    if s.startswith("#"):
        s = s[1:]
    if len(s) == 3:
        r = int(s[0] * 2, 16) / 255.0
        g = int(s[1] * 2, 16) / 255.0
        b = int(s[2] * 2, 16) / 255.0
        a = _validate_finite(alpha, "alpha")
    elif len(s) == 6:
        r = int(s[0:2], 16) / 255.0
        g = int(s[2:4], 16) / 255.0
        b = int(s[4:6], 16) / 255.0
        a = _validate_finite(alpha, "alpha")
    elif len(s) == 8:
        r = int(s[0:2], 16) / 255.0
        g = int(s[2:4], 16) / 255.0
        b = int(s[4:6], 16) / 255.0
        a = int(s[6:8], 16) / 255.0
    else:
        raise ValueError(f"无效的 HEX 颜色字符串: {hex_str!r}")
    return rgba_float(r, g, b, max(0.0, min(1.0, a)))


def rgba_to_hex(rgba: Sequence[float], include_alpha: bool = False) -> str:
    """Format float RGBA tuple as ``#RRGGBB`` (or ``#RRGGBBAA``)."""
    r, g, b, a = normalize_rgba_float(rgba)
    ri = int(round(max(0.0, min(1.0, r)) * 255))
    gi = int(round(max(0.0, min(1.0, g)) * 255))
    bi = int(round(max(0.0, min(1.0, b)) * 255))
    if include_alpha:
        ai = int(round(max(0.0, min(1.0, a)) * 255))
        return f"#{ri:02X}{gi:02X}{bi:02X}{ai:02X}"
    return f"#{ri:02X}{gi:02X}{bi:02X}"


def rgba_to_qcolor(rgba: Sequence[float]) -> QColor:
    """Convert float RGBA (0-1) to QColor using float API (no premature 8-bit loss)."""
    r, g, b, a = normalize_rgba_float(rgba)
    return QColor.fromRgbF(r, g, b, a)


def qcolor_to_rgba(color: QColor) -> RGBAFloat:
    """Convert QColor to float RGBA (0-1) using float API."""
    if not color.isValid():
        raise ValueError(f"无效的 QColor: {color!r}")
    return (float(color.redF()), float(color.greenF()), float(color.blueF()), float(color.alphaF()))


def normalize_rgba_float(color: Any) -> RGBAFloat:
    """Normalize a strict float RGBA/RGB sequence, QColor, or HEX string to float RGBA.

    Integer tuples are interpreted as 8-bit [0, 255] ONLY by ``normalize_legacy_color``;
    here tuples containing floats are validated as [0, 1] and all-int tuples as [0, 255]
    only when any channel > 1.0, otherwise preserved via ``normalize_legacy_color``.
    """
    if isinstance(color, QColor):
        return qcolor_to_rgba(color)
    if isinstance(color, str):
        return rgba_from_hex(color)
    if isinstance(color, (tuple, list)):
        if len(color) not in (3, 4):
            raise ValueError(f"颜色元组长度必须为 3 或 4: {color!r}")
        if all(isinstance(c, int) and not isinstance(c, bool) for c in color):
            r, g, b = color[0], color[1], color[2]
            a = color[3] if len(color) == 4 else 255
            return rgba_u8(r, g, b, a)
        r = _validate_finite(color[0], "r")
        g = _validate_finite(color[1], "g")
        b = _validate_finite(color[2], "b")
        a = _validate_finite(color[3], "a") if len(color) == 4 else 1.0
        return rgba_float(r, g, b, a)
    raise ValueError(f"不支持的颜色值: {color!r}")


def normalize_legacy_color(color: Any) -> RGBAFloat:
    """Convert legacy color input cleanly into float RGBA (0-1).

    Legacy rule (per design §5.1):
    - ``QColor``: use ``redF/greenF/blueF/alphaF``.
    - ``str``: parse HEX or QColor name.
    - ``tuple``/``list`` where ALL elements are ``int``: treat as 8-bit [0, 255]
      (so ``(1, 0, 0, 1)`` is NOT misread as near-transparent dark red float).
    - ``tuple``/``list`` with any ``float``: treat as normalized [0.0, 1.0] unless
      a value exceeds 1.0 (in which case reject as ambiguous/invalid).
    """
    if isinstance(color, QColor):
        return qcolor_to_rgba(color)
    if isinstance(color, str):
        s = color.strip()
        if s.startswith("#"):
            return rgba_from_hex(s)
        qc = QColor(s)
        if not qc.isValid():
            raise ValueError(f"无效的颜色名称: {color!r}")
        return qcolor_to_rgba(qc)
    if isinstance(color, (tuple, list)):
        if len(color) not in (3, 4):
            raise ValueError(f"颜色元组长度必须为 3 或 4: {color!r}")
        if all(isinstance(c, int) and not isinstance(c, bool) for c in color):
            r, g, b = color[0], color[1], color[2]
            a = color[3] if len(color) == 4 else 255
            return rgba_u8(r, g, b, a)
        r = _validate_finite(color[0], "r")
        g = _validate_finite(color[1], "g")
        b = _validate_finite(color[2], "b")
        a = _validate_finite(color[3], "a") if len(color) == 4 else 1.0
        return rgba_float(r, g, b, a)
    raise ValueError(f"不支持的颜色值: {color!r}")


def is_transparent(rgba: Sequence[float], epsilon: float = 1e-4) -> bool:
    """Return True when alpha is effectively zero."""
    _, _, _, a = normalize_legacy_color(rgba)
    return a <= epsilon


def rgba_equal(c1: Sequence[float], c2: Sequence[float], tol: float = 1e-6) -> bool:
    """Compare two RGBA colors within tolerance."""
    a = normalize_legacy_color(c1)
    b = normalize_legacy_color(c2)
    return all(abs(x - y) <= tol for x, y in zip(a, b))
