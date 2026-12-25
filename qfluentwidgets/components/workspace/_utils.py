# coding:utf-8
"""Shared helpers for M14 workspace components (no heavy dependencies)."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from ...common.config import qconfig
from ...common.design_tokens import SemanticColor, colorToQss, semanticColor
from ..layout._m5_utils import findFirstFocusable, isQtValid, safeDisconnect

__all__ = [
    "isQtValid",
    "safeDisconnect",
    "findFirstFocusable",
    "utcIsoNow",
    "atomicWriteText",
    "atomicWriteJson",
    "readJsonFile",
    "qrectToDict",
    "dictToQRect",
    "clampRectToScreens",
    "currentScreenDicts",
    "themeTokensDict",
]


def utcIsoNow() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomicWriteText(
    path: Union[str, os.PathLike],
    text: str,
    encoding: str = "utf-8",
) -> Path:
    """Atomically write text to `path` via a unique temp file + os.replace()."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".ws_tmp_",
        suffix=".tmp",
        dir=str(target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\n") as f:
            f.write(text)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(str(tmp_path), str(target))
        return target
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def atomicWriteJson(
    path: Union[str, os.PathLike],
    payload: Dict[str, Any],
    *,
    indent: int = 2,
) -> Path:
    """Atomically serialize a JSON dict to `path`."""
    text = json.dumps(payload, ensure_ascii=False, indent=indent)
    return atomicWriteText(path, text + "\n", encoding="utf-8")


def readJsonFile(path: Union[str, os.PathLike]) -> Dict[str, Any]:
    """Read and parse a UTF-8 JSON file, requiring a top-level dict."""
    target = Path(path)
    raw = target.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object at root of {target}, got {type(data).__name__}.")
    return data


def qrectToDict(rect: QRect) -> Dict[str, int]:
    """Convert QRect to a plain JSON-serializable dict."""
    return {
        "x": int(rect.x()),
        "y": int(rect.y()),
        "w": max(0, int(rect.width())),
        "h": max(0, int(rect.height())),
    }


def dictToQRect(data: Dict[str, Any]) -> QRect:
    """Convert a serialized rect dict to QRect."""
    return QRect(
        int(data.get("x", 0)),
        int(data.get("y", 0)),
        max(0, int(data.get("w", 0))),
        max(0, int(data.get("h", 0))),
    )


def _rectIntersection(
    a: Tuple[int, int, int, int],
    b: Tuple[int, int, int, int],
) -> Tuple[int, int]:
    """Return (width, height) of the intersection between two (x, y, w, h) rects."""
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax1 + max(0, aw), bx1 + max(0, bw))
    iy2 = min(ay1 + max(0, ah), by1 + max(0, bh))
    return max(0, ix2 - ix1), max(0, iy2 - iy1)


def _extractAvailableBounds(screen: Dict[str, Any]) -> Tuple[int, int, int, int]:
    avail = screen.get("availableRect")
    if isinstance(avail, dict) and avail.get("w", 0) > 0 and avail.get("h", 0) > 0:
        return (
            int(avail.get("x", 0)),
            int(avail.get("y", 0)),
            int(avail.get("w", 0)),
            int(avail.get("h", 0)),
        )
    return (
        int(screen.get("x", 0)),
        int(screen.get("y", 0)),
        max(1, int(screen.get("w", 1))),
        max(1, int(screen.get("h", 1))),
    )


def clampRectToScreens(
    rect: Dict[str, Any],
    screens: Sequence[Dict[str, Any]],
    *,
    titleBarHeight: int = 32,
    minVisibleWidth: int = 80,
) -> Tuple[Dict[str, int], bool]:
    """Ensure a window or floating dock title bar intersects an available screen.

    Returns (result_rect, was_adjusted).
    When no screen intersects sufficiently (e.g. a secondary monitor was disconnected),
    the rect is relocated onto the primary screen (or nearest available screen) and
    clamped so the title bar and window frame remain accessible.
    """
    x = int(rect.get("x", 0))
    y = int(rect.get("y", 0))
    w = max(1, int(rect.get("w", 1)))
    h = max(1, int(rect.get("h", 1)))
    original = {"x": x, "y": y, "w": w, "h": h}

    valid_screens = [s for s in screens if isinstance(s, dict)]
    if not valid_screens:
        return original, False

    bounds_list = [_extractAvailableBounds(s) for s in valid_screens]
    title_h = max(1, min(h, int(titleBarHeight)))
    title_rect = (x, y, w, title_h)
    req_w = min(w, max(1, int(minVisibleWidth)))
    req_h = min(title_h, 16)

    for bx, by, bw, bh in bounds_list:
        iw, ih = _rectIntersection(title_rect, (bx, by, bw, bh))
        if iw >= req_w and ih >= req_h:
            return original, False

    # Title bar is off-screen or too clipped; prefer primary screen, else nearest.
    target_idx = 0
    primary_indices = [i for i, s in enumerate(valid_screens) if s.get("primary")]
    if primary_indices:
        target_idx = primary_indices[0]
    else:
        cx = x + w / 2.0
        cy = y + h / 2.0
        best_dist = None
        for i, (bx, by, bw, bh) in enumerate(bounds_list):
            scx = bx + bw / 2.0
            scy = by + bh / 2.0
            dist = (cx - scx) ** 2 + (cy - scy) ** 2
            if best_dist is None or dist < best_dist:
                best_dist = dist
                target_idx = i

    sx, sy, sw, sh = bounds_list[target_idx]
    new_w = min(w, sw)
    new_h = min(h, sh)
    new_x = min(max(x, sx), sx + max(0, sw - new_w))
    new_y = min(max(y, sy), sy + max(0, sh - new_h))

    adjusted = {"x": int(new_x), "y": int(new_y), "w": int(new_w), "h": int(new_h)}
    return adjusted, (adjusted != original)


def currentScreenDicts() -> List[Dict[str, Any]]:
    """Capture currently connected Qt screens as serializable dicts."""
    screens = QGuiApplication.screens()
    primary = QGuiApplication.primaryScreen()
    result: List[Dict[str, Any]] = []
    for s in screens:
        geom = s.geometry()
        avail = s.availableGeometry()
        result.append(
            {
                "name": str(s.name() or ""),
                "x": int(geom.x()),
                "y": int(geom.y()),
                "w": max(0, int(geom.width())),
                "h": max(0, int(geom.height())),
                "availableRect": qrectToDict(avail),
                "primary": (s is primary),
                "devicePixelRatio": float(s.devicePixelRatio()),
            }
        )
    return result


def themeTokensDict(widget: Optional[QWidget] = None) -> Dict[str, str]:
    """Return common M2 semantic colors as QSS strings for the current theme."""
    theme = qconfig.theme
    return {
        "bgBase": colorToQss(semanticColor(SemanticColor.BG_BASE, theme=theme, widget=widget)),
        "bgAlt": colorToQss(semanticColor(SemanticColor.BG_ALT, theme=theme, widget=widget)),
        "bgSurface": colorToQss(semanticColor(SemanticColor.BG_SURFACE, theme=theme, widget=widget)),
        "bgElevated": colorToQss(semanticColor(SemanticColor.BG_ELEVATED, theme=theme, widget=widget)),
        "bgHover": colorToQss(semanticColor(SemanticColor.BG_HOVER, theme=theme, widget=widget)),
        "bgPressed": colorToQss(semanticColor(SemanticColor.BG_PRESSED, theme=theme, widget=widget)),
        "bgSelected": colorToQss(semanticColor(SemanticColor.BG_SELECTED, theme=theme, widget=widget)),
        "border": colorToQss(semanticColor(SemanticColor.BORDER_DEFAULT, theme=theme, widget=widget)),
        "borderSubtle": colorToQss(semanticColor(SemanticColor.BORDER_SUBTLE, theme=theme, widget=widget)),
        "borderStrong": colorToQss(semanticColor(SemanticColor.BORDER_STRONG, theme=theme, widget=widget)),
        "text": colorToQss(semanticColor(SemanticColor.TEXT_PRIMARY, theme=theme, widget=widget)),
        "textSec": colorToQss(semanticColor(SemanticColor.TEXT_SECONDARY, theme=theme, widget=widget)),
        "textDisabled": colorToQss(semanticColor(SemanticColor.TEXT_DISABLED, theme=theme, widget=widget)),
        "textOnAccent": colorToQss(semanticColor(SemanticColor.TEXT_ON_ACCENT, theme=theme, widget=widget)),
        "accent": colorToQss(semanticColor(SemanticColor.ACCENT, theme=theme, widget=widget)),
        "focusRing": colorToQss(semanticColor(SemanticColor.FOCUS_RING, theme=theme, widget=widget)),
        "info": colorToQss(semanticColor(SemanticColor.INFO, theme=theme, widget=widget)),
        "infoBg": colorToQss(semanticColor(SemanticColor.INFO_BG, theme=theme, widget=widget)),
        "success": colorToQss(semanticColor(SemanticColor.SUCCESS, theme=theme, widget=widget)),
        "successBg": colorToQss(semanticColor(SemanticColor.SUCCESS_BG, theme=theme, widget=widget)),
        "warning": colorToQss(semanticColor(SemanticColor.WARNING, theme=theme, widget=widget)),
        "warningBg": colorToQss(semanticColor(SemanticColor.WARNING_BG, theme=theme, widget=widget)),
        "error": colorToQss(semanticColor(SemanticColor.ERROR, theme=theme, widget=widget)),
        "errorBg": colorToQss(semanticColor(SemanticColor.ERROR_BG, theme=theme, widget=widget)),
    }
