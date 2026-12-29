# coding:utf-8
"""QPainter rendering helpers for ProgressInfoBar, Toast views, and Pager controls."""

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from ....common.design_tokens import SemanticColor, designMetric, semanticColor
from ....common.material_surface import (
    SurfaceRole,
    SurfaceState,
    is_high_contrast,
    paint_focus_ring,
    surface_spec,
)
from ....common.style_sheet import isDarkTheme
from .common import best_foreground, theme_enum


def paint_progress_info_bar(widget, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    if is_high_contrast(widget) and widget.progressBar.isError():
        spec = surface_spec(widget, SurfaceRole.POPUP, SurfaceState.ERROR)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(QRectF(widget.rect()).adjusted(1.0, 1.0, -1.0, -1.0), 6.0, 6.0)
    if widget.hasFocus():
        paint_focus_ring(painter, widget, 6.0)


def paint_round_progress_info_bar(widget, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    state = SurfaceState.ERROR if widget.progressBar.isError() else SurfaceState.NORMAL
    spec = surface_spec(widget, SurfaceRole.POPUP, state)
    bg = (widget.darkBackgroundColor if isDarkTheme() else widget.lightBackgroundColor) or spec.background
    painter.setBrush(bg)
    painter.setPen(QPen(spec.border, spec.borderWidth))
    rect = QRectF(widget.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
    r = min(float(widget.borderRadius), rect.height() / 2.0)
    painter.drawRoundedRect(rect, r, r)
    if widget.hasFocus():
        paint_focus_ring(painter, widget, r)


def paint_toast_surface(
    widget,
    painter: QPainter,
    *,
    is_error: bool = False,
    border_radius: int = 8,
    light_bg: Optional[QColor] = None,
    dark_bg: Optional[QColor] = None,
) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    spec = surface_spec(widget, SurfaceRole.POPUP, SurfaceState.ERROR if is_error else SurfaceState.NORMAL)
    if light_bg is not None and dark_bg is not None:
        bg = dark_bg if isDarkTheme() else light_bg
    else:
        bg = spec.background
    painter.setBrush(bg)
    painter.setPen(QPen(spec.border, spec.borderWidth))
    painter.drawRoundedRect(
        QRectF(widget.rect()).adjusted(1.0, 1.0, -1.0, -1.0),
        float(border_radius),
        float(border_radius),
    )
    if widget.hasFocus():
        paint_focus_ring(painter, widget, float(border_radius))


def paint_pager_button(btn, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    if not btn.isEnabled():
        painter.setOpacity(0.42)

    dark = isDarkTheme()
    hc = is_high_contrast(btn)
    spec = surface_spec(btn, SurfaceRole.INPUT, btn._resolvedState())
    rect = QRectF(btn.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
    r = btn._radius

    if btn._isActive:
        accent = spec.accent
        painter.setBrush(accent)
        painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
        painter.drawRoundedRect(rect, r, r)
        on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, theme_enum(), btn)
        fg = best_foreground(accent, preferred=on_accent, minRatio=4.5)
    else:
        if hc:
            bg = spec.background
            painter.setPen(QPen(spec.border, spec.borderWidth))
        else:
            if btn.isDown() and btn.isEnabled():
                bg = QColor(255, 255, 255, 26) if dark else QColor(0, 0, 0, 18)
            elif btn.underMouse() and btn.isEnabled():
                bg = QColor(255, 255, 255, 16) if dark else QColor(0, 0, 0, 10)
            else:
                bg = QColor(0, 0, 0, 0)
            painter.setPen(Qt.NoPen)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, r, r)
        fg = spec.foreground

    painter.setPen(fg)
    painter.setFont(btn.font())
    painter.drawText(rect, Qt.AlignCenter, btn.text())

    if btn.hasFocus():
        paint_focus_ring(painter, btn, r)


def paint_pager_focus(widget, painter: QPainter) -> None:
    if widget.hasFocus():
        painter.setRenderHints(QPainter.Antialiasing)
        paint_focus_ring(painter, widget, float(designMetric("controlRadius", widget, 4)))
