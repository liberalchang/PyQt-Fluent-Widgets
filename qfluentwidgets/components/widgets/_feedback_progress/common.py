# coding:utf-8
"""Shared state, color, locale, accessibility, density, and geometry helpers for progress controls."""

import math
import weakref
from typing import Callable, List, Optional, Sequence, Tuple, Type

from PySide6.QtCore import QLocale, QObject, QPointF, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from ....common.config import Theme
from ....common.design_tokens import SemanticColor, designMetric, semanticColor
from ....common.material_surface import SurfaceRole, SurfaceState, surface_spec
from ....common.style_sheet import isDarkTheme, themeColor
from ....common.theme_a11y import composite_color, contrast_ratio


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def resolve_color(custom: QColor, fallback: QColor) -> QColor:
    return custom if custom.isValid() else fallback


def theme_enum() -> Theme:
    return Theme.DARK if isDarkTheme() else Theme.LIGHT


def semantic_accent(widget: QWidget, customLight: QColor, customDark: QColor) -> QColor:
    custom = customDark if isDarkTheme() else customLight
    if custom.isValid():
        return QColor(custom)
    return surface_spec(widget, SurfaceRole.CONTENT, SurfaceState.NORMAL).accent


def semantic_error(widget: QWidget) -> QColor:
    return semanticColor(SemanticColor.ERROR, theme_enum(), widget)


def semantic_warning(widget: QWidget) -> QColor:
    return semanticColor(SemanticColor.WARNING, theme_enum(), widget)


def resolve_bar_color(
    widget: QWidget,
    is_error: bool,
    is_paused: bool,
    custom_light: QColor,
    custom_dark: QColor,
) -> QColor:
    if is_error:
        return semantic_error(widget)
    if is_paused:
        return semantic_warning(widget)
    return semantic_accent(widget, custom_light, custom_dark)


def best_foreground(
    bg: QColor,
    preferred: Optional[QColor] = None,
    minRatio: float = 4.5,
    fallback: Optional[QColor] = None,
) -> QColor:
    """Choose an opaque foreground color with highest contrast against ``bg``."""
    base_fb = fallback or (QColor("#202020") if isDarkTheme() else QColor("#ffffff"))
    base = bg if bg.alpha() == 255 else composite_color(bg, base_fb)
    if preferred is not None and preferred.isValid() and contrast_ratio(preferred, base) >= minRatio:
        return QColor(preferred)
    black = QColor(0, 0, 0)
    white = QColor(255, 255, 255)
    return black if contrast_ratio(black, base) >= contrast_ratio(white, base) else white


def is_zh_locale(widget: Optional[QWidget] = None) -> bool:
    try:
        loc_name = (widget.locale().name() if widget is not None else QLocale().name()).lower()
    except Exception:
        loc_name = ""
    if not loc_name or loc_name == "c":
        try:
            loc_name = QLocale.system().name().lower()
        except Exception:
            loc_name = "en_us"
    return loc_name.startswith("zh")


def loc_text(widget: Optional[QWidget], zh: str, en: str) -> str:
    return zh if is_zh_locale(widget) else en


def connect_destroyed_cleanup(obj: QObject, method_name: str) -> None:
    """Connect zero-arg ``destroyed[()]`` to avoid PySide6 half-destroyed wrapper hazards."""
    ref = weakref.ref(obj)

    def _cleanup() -> None:
        w = ref()
        if w is not None:
            try:
                getattr(w, method_name)()
            except RuntimeError:
                pass

    obj.destroyed[()].connect(_cleanup)


def apply_button_density(widget: QWidget) -> int:
    ctrl_h = int(designMetric("controlHeight", widget, 32))
    min_h = 28 if ctrl_h <= 28 else (40 if ctrl_h >= 40 else 34)
    widget.setMinimumHeight(min_h)
    widget.updateGeometry()
    return ctrl_h


def format_progress_text(
    fmt: str,
    value: int,
    minimum: int,
    maximum: int,
    *,
    locale: Optional[QLocale] = None,
) -> str:
    span = maximum - minimum
    if span <= 0:
        return ""
    pct = int(round((value - minimum) * 100 / span))
    if locale is not None:
        loc = QLocale(locale)
        loc.setNumberOptions(loc.numberOptions() | QLocale.OmitGroupSeparator)
        return (
            fmt.replace("%m", loc.toString(span))
            .replace("%v", loc.toString(value))
            .replace("%p", loc.toString(pct))
        )
    return fmt.replace("%p", str(pct)).replace("%v", str(value)).replace("%m", str(span))


def update_progress_button_a11y(
    widget: QWidget,
    minimum: int,
    maximum: int,
    progress_ratio: float,
    is_error: bool,
    is_paused: bool,
) -> None:
    span = maximum - minimum
    pct = int(round(progress_ratio * 100)) if span > 0 else 0
    if is_error:
        state = loc_text(widget, "出错", "Error")
    elif is_paused:
        state = loc_text(widget, "已暂停", "Paused")
    else:
        state = loc_text(widget, "进度", "Progress")
    widget.setAccessibleDescription(f"{state}: {pct}%" if span > 0 else state)


def step_status_label(widget: QWidget, status_value: str) -> str:
    if status_value == "completed":
        return loc_text(widget, "已完成", "completed")
    if status_value == "active":
        return loc_text(widget, "进行中", "active")
    if status_value == "error":
        return loc_text(widget, "出错", "error")
    return loc_text(widget, "待处理", "pending")


def update_step_a11y(
    widget: QWidget,
    steps: Sequence,
    current_step: int,
    status_fn: Callable[[int], object],
) -> None:
    widget.setAccessibleName(loc_text(widget, "步骤进度条", "Step progress bar"))
    if not steps or current_step < 0:
        widget.setAccessibleDescription(loc_text(widget, "暂无步骤", "No steps"))
        return
    cur = steps[current_step]
    st_label = step_status_label(widget, status_fn(current_step).value)
    widget.setAccessibleDescription(
        loc_text(
            widget,
            f"第 {current_step + 1} / {len(steps)} 步：{cur.title}（{st_label}）",
            f"Step {current_step + 1} of {len(steps)}: {cur.title} ({st_label})",
        )
    )


def coerce_step_item(item, step_item_cls: Type, step_status_cls: Type):
    if isinstance(item, step_item_cls):
        return step_item_cls(item.title, item.description, item.status)
    if isinstance(item, dict):
        raw_status = item.get("status")
        status = None
        if isinstance(raw_status, step_status_cls):
            status = raw_status
        elif isinstance(raw_status, str):
            status = step_status_cls(raw_status.lower())
        return step_item_cls(str(item.get("title", "")), str(item.get("description", "")), status)
    if isinstance(item, (tuple, list)):
        title = str(item[0]) if len(item) >= 1 else ""
        desc = str(item[1]) if len(item) >= 2 else ""
        return step_item_cls(title, desc)
    return step_item_cls(str(item))


def coerce_ring_segment(item, ring_segment_cls: Type):
    if isinstance(item, ring_segment_cls):
        return ring_segment_cls(max(0.0, float(item.value)), QColor(item.color), str(item.label))
    if isinstance(item, dict):
        return ring_segment_cls(
            max(0.0, float(item.get("value", 0.0))),
            QColor(item.get("color", themeColor())),
            str(item.get("label", "")),
        )
    if isinstance(item, (tuple, list)):
        value = max(0.0, float(item[0])) if len(item) >= 1 else 0.0
        color = QColor(item[1]) if len(item) >= 2 else themeColor()
        label = str(item[2]) if len(item) >= 3 else ""
        return ring_segment_cls(value, color, label)
    raise TypeError(f"Unsupported segment specification: {item!r}")


def step_size_hint(widget: QWidget, count: int, has_desc: bool, orientation: Qt.Orientation) -> QSize:
    n = max(1, count)
    ctrl_h = int(designMetric("controlHeight", widget, 32))
    if ctrl_h <= 28:
        h_desc, h_plain, step_w, v_desc, v_plain = 68, 48, 98, 56, 42
    elif ctrl_h >= 40:
        h_desc, h_plain, step_w, v_desc, v_plain = 88, 66, 128, 72, 56
    else:
        h_desc, h_plain, step_w, v_desc, v_plain = 76, 56, 110, 64, 48
    if orientation == Qt.Horizontal:
        return QSize(n * step_w, h_desc if has_desc else h_plain)
    return QSize(220, n * (v_desc if has_desc else v_plain))


def step_minimum_size_hint(widget: QWidget, count: int, has_desc: bool, orientation: Qt.Orientation) -> QSize:
    ctrl_h = int(designMetric("controlHeight", widget, 32))
    h_desc, h_plain = (62, 44) if ctrl_h <= 28 else ((80, 60) if ctrl_h >= 40 else (70, 52))
    if orientation == Qt.Horizontal:
        return QSize(max(1, count) * 56, h_desc if has_desc else h_plain)
    return QSize(120, max(1, count) * (38 if ctrl_h <= 28 else (50 if ctrl_h >= 40 else 44)))


def hit_test_step_node(node_centers: Sequence[QPointF], node_radius: float, pos: QPointF) -> int:
    r = node_radius + 6
    r2 = r * r
    for i, c in enumerate(node_centers):
        dx = pos.x() - c.x()
        dy = pos.y() - c.y()
        if dx * dx + dy * dy <= r2:
            return i
    return -1


def hit_test_ring_segment(
    width: int,
    height: int,
    stroke_width: int,
    arc_spans: Sequence[Tuple[float, float]],
    pos: QPointF,
) -> int:
    cx, cy = width / 2.0, height / 2.0
    dx, dy = pos.x() - cx, pos.y() - cy
    dist = math.hypot(dx, dy)
    outer_r = min(width, height) / 2.0
    inner_r = outer_r - stroke_width - 4.0
    if not (inner_r <= dist <= outer_r + 2.0):
        return -1
    deg = (math.degrees(math.atan2(dx, -dy)) + 360.0) % 360.0
    for i, (start, span) in enumerate(arc_spans):
        if span > 0 and start <= deg <= start + span:
            return i
    return -1
