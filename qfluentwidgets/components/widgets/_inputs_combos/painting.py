# coding:utf-8
"""QPainter rendering helpers for combo box buttons and tree popup frames."""

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QPushButton

from ....common.icon import FluentIcon as FIF
from ....common.icon import isDarkTheme
from ....common.material_surface import (
    SurfaceRole,
    control_state_spec,
    has_user_custom_qss,
    paint_focus_ring,
)
from .common import combo_density_metrics


def paint_combo_button(
    widget: QPushButton,
    painter: QPainter,
    *,
    transparent: bool,
    hovered: bool,
    pressed: bool,
    focused: bool,
    enabled: bool,
    is_placeholder: bool,
    arrow_y: float,
    text: str,
    pad_x: int,
    radius: float,
) -> None:
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    spec = control_state_spec(
        widget,
        SurfaceRole.INPUT,
        hovered=hovered,
        pressed=pressed,
        focused=focused,
        disabled=not enabled,
    )
    inset = max(0.75, spec.borderWidth / 2.0)
    rect = QRectF(widget.rect()).adjusted(inset, inset, -inset, -inset)

    if transparent:
        if spec.highContrast:
            painter.setBrush(spec.background if (hovered or pressed) else Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(spec.border, spec.borderWidth))
            painter.drawRoundedRect(rect, radius, radius)
        elif enabled and (hovered or pressed):
            nav_spec = control_state_spec(
                widget, SurfaceRole.NAV, hovered=hovered, pressed=pressed, disabled=False
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(nav_spec.background)
            painter.drawRoundedRect(rect, radius, radius)
    else:
        painter.setBrush(spec.background)
        painter.setPen(QPen(spec.border, spec.borderWidth))
        painter.drawRoundedRect(rect, radius, radius)
        if not spec.highContrast and spec.borderBottom != spec.border and rect.width() > 2 * radius:
            painter.setPen(QPen(spec.borderBottom, 1.0))
            painter.drawLine(
                QPoint(int(round(rect.left() + radius)), int(round(rect.bottom()))),
                QPoint(int(round(rect.right() - radius)), int(round(rect.bottom()))),
            )

    fg = spec.secondaryForeground if (enabled and is_placeholder) else spec.foreground
    painter.setFont(widget.font())
    painter.setPen(fg)
    right_reserve = 26.0
    text_rect = QRectF(
        float(pad_x),
        0.0,
        max(0.0, widget.width() - float(pad_x) - right_reserve),
        float(widget.height()),
    )
    elided = widget.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
    painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), elided)

    chevron = spec.foreground if (not enabled or spec.highContrast) else spec.secondaryForeground
    arrow_rect = QRectF(widget.width() - 22.0, widget.height() / 2.0 - 5.0 + arrow_y, 10.0, 10.0)
    painter.save()
    painter.setOpacity(chevron.alphaF())
    FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
    painter.restore()

    if focused and enabled:
        painter.setOpacity(1.0)
        paint_focus_ring(painter, widget, radius)


def paint_combo_event(widget: QPushButton, event, *, transparent: bool) -> None:
    """Paint a combo box button, honoring user-supplied QSS when present."""
    _ctrl_h, _font_px, pad_x, radius = combo_density_metrics(widget)
    hovered = widget.isHover
    pressed = widget.isPressed
    focused = widget.hasFocus()
    enabled = widget.isEnabled()
    arrow_y = widget.arrowAni.y

    if has_user_custom_qss(widget):
        QPushButton.paintEvent(widget, event)
        painter = QPainter(widget)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing)
        spec = control_state_spec(
            widget, SurfaceRole.INPUT, hovered=hovered, pressed=pressed, focused=focused, disabled=not enabled
        )
        chevron = spec.foreground if not enabled else spec.secondaryForeground
        arrow_rect = QRectF(widget.width() - 22.0, widget.height() / 2.0 - 5.0 + arrow_y, 10.0, 10.0)
        painter.setOpacity(chevron.alphaF())
        FIF.ARROW_DOWN.render(painter, arrow_rect, fill=chevron.name())
        if focused and enabled:
            painter.setOpacity(1.0)
            paint_focus_ring(painter, widget, radius)
        return

    painter = QPainter(widget)
    paint_combo_button(
        widget,
        painter,
        transparent=transparent,
        hovered=hovered,
        pressed=pressed,
        focused=focused,
        enabled=enabled,
        is_placeholder=bool(widget.property("isPlaceholderText")),
        arrow_y=arrow_y,
        text=widget.text(),
        pad_x=pad_x,
        radius=radius,
    )


def paint_tree_popup_frame(frame) -> None:
    painter = QPainter(frame)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    is_dark = isDarkTheme()
    bg = QColor(44, 44, 44) if is_dark else QColor(249, 249, 249)
    border = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 26)
    painter.setBrush(bg)
    painter.setPen(QPen(border, 1.0))
    painter.drawRoundedRect(QRectF(frame.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 7.0, 7.0)
