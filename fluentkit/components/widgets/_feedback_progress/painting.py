# coding:utf-8
"""QPainter rendering helpers for progress buttons, bars, steppers, rings, and radial gauges."""

import math
from typing import List, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

from ....common.design_tokens import SemanticColor, designMetric, semanticColor
from ....common.font import getFont
from ....common.material_surface import (
    SurfaceRole,
    SurfaceState,
    control_state_spec,
    is_high_contrast,
    paint_focus_ring,
    surface_spec,
)
from ....common.style_sheet import isDarkTheme
from ....common.theme_a11y import composite_color, contrast_ratio
from .common import best_foreground, clamp, theme_enum


def _control_radius(widget) -> float:
    radius = float(designMetric("controlRadius", widget, 4))
    if int(designMetric("controlHeight", widget, 32)) == 32 and radius == 4.0:
        return 5.0
    return radius


def paint_progress_push_button(widget, painter: QPainter) -> None:
    span = widget._maximum - widget._minimum
    ratio = 0.0 if span <= 0 else clamp((widget._animatedValue - widget._minimum) / span, 0.0, 1.0)
    painter.setRenderHints(QPainter.Antialiasing)

    rect = QRectF(widget.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
    hc = is_high_contrast(widget)
    radius = _control_radius(widget)
    state_spec = control_state_spec(
        widget,
        SurfaceRole.INPUT,
        hovered=widget.isHover,
        pressed=widget.isPressed,
        focused=widget.hasFocus(),
        disabled=not widget.isEnabled(),
        error=widget._isError,
    )
    fill_overlay = QColor()
    if ratio > 0.0:
        painter.save()
        if not widget.isEnabled():
            painter.setOpacity(0.4)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip_path)

        color = QColor(widget.barColor())
        if widget._barStyle == "bottom":
            bar_h = 4.0 if hc else 3.0
            bar_rect = QRectF(rect.left(), rect.bottom() - bar_h, rect.width() * ratio, bar_h)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRect(bar_rect)
        else:
            color.setAlpha(64 if hc else (72 if isDarkTheme() else 56))
            fill_overlay = QColor(color)
            fill_rect = QRectF(rect.left(), rect.top(), rect.width() * ratio, rect.height())
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRect(fill_rect)

            edge = QColor(widget.barColor())
            painter.setBrush(edge)
            edge_h = 3.5 if hc else 2.5
            painter.drawRect(QRectF(rect.left(), rect.bottom() - edge_h, rect.width() * ratio, edge_h))
        painter.restore()

    if widget._showProgressText and span > 0:
        ptxt = widget._progressText()
        if ptxt:
            painter.save()
            font_sz = max(11, int(designMetric("inputFontSize", widget, 13)) - 1)
            painter.setFont(getFont(font_sz, QFont.DemiBold))
            bg_for_text = state_spec.background
            if fill_overlay.isValid() and ratio > 0.8:
                bg_for_text = composite_color(fill_overlay, state_spec.background)
            fg = best_foreground(bg_for_text, preferred=state_spec.foreground, minRatio=4.5)
            if not widget.isEnabled():
                fg.setAlpha(95)
            painter.setPen(fg)
            text_rect = QRectF(rect.left() + 8, rect.top(), rect.width() - 18, rect.height())
            painter.drawText(text_rect, Qt.AlignRight | Qt.AlignVCenter, ptxt)
            painter.restore()

    if widget.hasFocus():
        paint_focus_ring(painter, widget, radius)


def paint_indeterminate_push_button(widget, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    if not widget.isEnabled():
        painter.setOpacity(0.45)

    d = float(widget._spinnerSize)
    if widget.text():
        tw = widget.fontMetrics().horizontalAdvance(widget.text())
        total_w = d + 8.0 + tw
        sx = max(8.0, (widget.width() - total_w) / 2.0 - 10.0)
    else:
        sx = (widget.width() - d) / 2.0
    sy = (widget.height() - d) / 2.0
    arc_rect = QRectF(sx, sy, d, d)

    hc = is_high_contrast(widget)
    track = (
        surface_spec(widget, SurfaceRole.INPUT, SurfaceState.NORMAL).border
        if hc
        else (QColor(255, 255, 255, 48) if isDarkTheme() else QColor(0, 0, 0, 32))
    )
    painter.setPen(QPen(track, widget._strokeWidth, Qt.SolidLine, Qt.RoundCap))
    painter.drawEllipse(arc_rect)

    pen = QPen(widget.spinnerColor(), widget._strokeWidth, Qt.SolidLine, Qt.RoundCap)
    painter.setPen(pen)
    start_deg = int((-widget._spinAngle + 90.0) * 16)
    painter.drawArc(arc_rect, start_deg, -110 * 16)

    if widget.hasFocus():
        paint_focus_ring(painter, widget, _control_radius(widget))


def paint_filled_progress_bar(widget, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    if not widget.isEnabled():
        painter.setOpacity(0.45)

    r = widget.borderRadius()
    rect = QRectF(widget.rect())
    hc = is_high_contrast(widget)
    spec = surface_spec(
        widget, SurfaceRole.CONTENT, SurfaceState.ERROR if widget._isError else SurfaceState.NORMAL
    )

    bc = spec.background if hc else (widget.darkBackgroundColor if isDarkTheme() else widget.lightBackgroundColor)
    painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
    painter.setBrush(bc)
    painter.drawRoundedRect(rect, r, r)

    span = widget.maximum() - widget.minimum()
    if span > 0:
        ratio = clamp((widget._val - widget.minimum()) / span, 0.0, 1.0)
        fill_w = rect.width() * ratio
        fill_color = widget.barColor()
        if fill_w > 0:
            clip = QPainterPath()
            clip.addRoundedRect(rect, r, r)
            painter.save()
            painter.setClipPath(clip)
            painter.setPen(Qt.NoPen)
            painter.setBrush(fill_color)
            painter.drawRoundedRect(
                QRectF(rect.left(), rect.top(), max(fill_w, min(rect.height(), fill_w)), rect.height()), r, r
            )
            painter.restore()

        if widget.isTextVisible():
            txt = widget.valText()
            if txt:
                painter.setFont(widget.font())
                track_fg = best_foreground(bc, preferred=spec.foreground, minRatio=4.5)
                fill_fg = best_foreground(fill_color, minRatio=4.5)
                if fill_w <= 0:
                    painter.setPen(track_fg)
                    painter.drawText(rect, Qt.AlignCenter, txt)
                elif ratio >= 1.0:
                    painter.setPen(fill_fg)
                    painter.drawText(rect, Qt.AlignCenter, txt)
                else:
                    painter.save()
                    painter.setClipRect(QRectF(rect.left() + fill_w, rect.top(), rect.width() - fill_w, rect.height()))
                    painter.setPen(track_fg)
                    painter.drawText(rect, Qt.AlignCenter, txt)
                    painter.restore()

                    painter.save()
                    painter.setClipRect(QRectF(rect.left(), rect.top(), fill_w, rect.height()))
                    painter.setPen(fill_fg)
                    painter.drawText(rect, Qt.AlignCenter, txt)
                    painter.restore()

    if widget.hasFocus():
        paint_focus_ring(painter, widget, r)


def paint_step_progress_bar(widget, painter: QPainter, step_status_cls) -> List[QPointF]:
    painter.setRenderHints(QPainter.Antialiasing)
    if not widget.isEnabled():
        painter.setOpacity(0.45)

    n = len(widget._steps)
    node_centers: List[QPointF] = []
    if n == 0:
        if widget.hasFocus():
            paint_focus_ring(painter, widget, 6.0)
        return node_centers

    dark = isDarkTheme()
    hc = is_high_contrast(widget)
    spec = surface_spec(widget, SurfaceRole.CONTENT, SurfaceState.NORMAL)
    accent = widget._accentColor()
    error_color = widget._errorColor()
    on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, theme_enum(), widget)
    track_color = spec.border if hc else (QColor(255, 255, 255, 45) if dark else QColor(0, 0, 0, 36))
    text_primary = spec.foreground
    text_secondary = spec.secondaryForeground
    r = float(widget._nodeRadius)

    if widget._orientation == Qt.Horizontal:
        margin_x = max(r + 24.0, widget.width() / (2.0 * n))
        y = r + 8.0
        span = max(0.0, widget.width() - 2.0 * margin_x)
        for i in range(n):
            cx = widget.width() / 2.0 if n == 1 else margin_x + span * (i / (n - 1))
            node_centers.append(QPointF(cx, y))
    else:
        x = r + 10.0
        margin_y = r + 12.0
        span = max(0.0, widget.height() - 2.0 * margin_y)
        for i in range(n):
            cy = margin_y if n == 1 else margin_y + span * (i / (n - 1))
            node_centers.append(QPointF(x, cy))

    for i in range(n - 1):
        p1, p2 = node_centers[i], node_centers[i + 1]
        line_color = accent if widget.stepStatus(i) == step_status_cls.COMPLETED else track_color
        painter.setPen(QPen(line_color, 2.0, Qt.SolidLine, Qt.RoundCap))
        if widget._orientation == Qt.Horizontal:
            painter.drawLine(QPointF(p1.x() + r + 4, p1.y()), QPointF(p2.x() - r - 4, p2.y()))
        else:
            painter.drawLine(QPointF(p1.x(), p1.y() + r + 4), QPointF(p2.x(), p2.y() - r - 4))

    for i, step in enumerate(widget._steps):
        c = node_centers[i]
        status = widget.stepStatus(i)
        node_rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)

        if status == step_status_cls.COMPLETED:
            painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
            painter.setBrush(accent)
            painter.drawEllipse(node_rect)
            check_fg = best_foreground(accent, preferred=on_accent, minRatio=4.5)
            painter.setPen(QPen(check_fg, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path = QPainterPath()
            path.moveTo(c.x() - r * 0.4, c.y() + r * 0.02)
            path.lineTo(c.x() - r * 0.1, c.y() + r * 0.34)
            path.lineTo(c.x() + r * 0.42, c.y() - r * 0.3)
            painter.drawPath(path)
        elif status == step_status_cls.ERROR:
            painter.setPen(QPen(spec.border, spec.borderWidth) if hc else Qt.NoPen)
            painter.setBrush(error_color)
            painter.drawEllipse(node_rect)
            err_fg = best_foreground(error_color, minRatio=4.5)
            painter.setPen(QPen(err_fg, 2.0, Qt.SolidLine, Qt.RoundCap))
            d = r * 0.34
            painter.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
            painter.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
        elif status == step_status_cls.ACTIVE:
            node_bg = spec.background if hc else (QColor(255, 255, 255, 20) if dark else QColor(255, 255, 255))
            effective_bg = composite_color(node_bg, spec.background)
            painter.setPen(QPen(accent, 2.5 if hc else 2.0))
            painter.setBrush(node_bg)
            painter.drawEllipse(node_rect)
            active_fg = (
                accent
                if contrast_ratio(accent, effective_bg) >= 3.0
                else best_foreground(effective_bg, preferred=text_primary, minRatio=4.5)
            )
            painter.setFont(getFont(max(10, widget._titleFontSize - 1), QFont.DemiBold))
            painter.setPen(active_fg)
            painter.drawText(node_rect, Qt.AlignCenter, str(i + 1))
        else:
            hover_bg = spec.background if hc else (QColor(255, 255, 255, 18) if dark else QColor(0, 0, 0, 12))
            painter.setPen(QPen(track_color, float(spec.borderWidth) if hc else 1.5))
            painter.setBrush(hover_bg if (widget._clickable and i == widget._hoverIndex) else Qt.NoBrush)
            painter.drawEllipse(node_rect)
            painter.setFont(getFont(max(10, widget._titleFontSize - 1), QFont.Normal))
            painter.setPen(text_secondary)
            painter.drawText(node_rect, Qt.AlignCenter, str(i + 1))

        title_color = (
            text_primary
            if status in (step_status_cls.ACTIVE, step_status_cls.COMPLETED)
            else (error_color if status == step_status_cls.ERROR else text_secondary)
        )
        title_font = getFont(widget._titleFontSize, QFont.DemiBold if status == step_status_cls.ACTIVE else QFont.Normal)
        desc_font = getFont(widget._descFontSize, QFont.Normal)

        if widget._orientation == Qt.Horizontal:
            cell_w = max(54.0, widget.width() / n - 8.0)
            title_rect = QRectF(c.x() - cell_w / 2.0, c.y() + r + 5.0, cell_w, 18.0)
            painter.setFont(title_font)
            painter.setPen(title_color)
            painter.drawText(title_rect, Qt.AlignCenter, painter.fontMetrics().elidedText(step.title, Qt.ElideRight, int(cell_w)))
            if step.description:
                desc_rect = QRectF(c.x() - cell_w / 2.0, title_rect.bottom() + 1.0, cell_w, 16.0)
                painter.setFont(desc_font)
                painter.setPen(text_secondary)
                painter.drawText(
                    desc_rect, Qt.AlignCenter, painter.fontMetrics().elidedText(step.description, Qt.ElideRight, int(cell_w))
                )
        else:
            tx = c.x() + r + 12.0
            tw = max(40.0, widget.width() - tx - 8.0)
            ty = c.y() - (16.0 if step.description else 9.0)
            painter.setFont(title_font)
            painter.setPen(title_color)
            painter.drawText(
                QRectF(tx, ty, tw, 18.0),
                Qt.AlignLeft | Qt.AlignVCenter,
                painter.fontMetrics().elidedText(step.title, Qt.ElideRight, int(tw)),
            )
            if step.description:
                painter.setFont(desc_font)
                painter.setPen(text_secondary)
                painter.drawText(
                    QRectF(tx, ty + 18.0, tw, 16.0),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    painter.fontMetrics().elidedText(step.description, Qt.ElideRight, int(tw)),
                )

    if widget.hasFocus():
        paint_focus_ring(painter, widget, 6.0)
    return node_centers


def paint_multi_segment_ring(widget, painter: QPainter) -> List[Tuple[float, float]]:
    painter.setRenderHints(QPainter.Antialiasing)
    if not widget.isEnabled():
        painter.setOpacity(0.45)

    cw = float(widget._strokeWidth)
    side = min(widget.width(), widget.height()) - cw - 6.0
    rc = QRectF((widget.width() - side) / 2.0, (widget.height() - side) / 2.0, side, side)

    bc = widget.darkBackgroundColor if isDarkTheme() else widget.lightBackgroundColor
    painter.setPen(QPen(bc, cw, Qt.SolidLine, Qt.FlatCap))
    painter.drawArc(rc, 0, 360 * 16)

    arc_spans: List[Tuple[float, float]] = []
    tot = widget.total()
    active_segs = [s for s in widget._segments if s.value > 0]
    if tot > 0 and active_segs:
        gap = widget._gapAngle if len(active_segs) > 1 else 0.0
        cursor = 0.0
        for i, seg in enumerate(widget._segments):
            if seg.value <= 0:
                arc_spans.append((cursor, 0.0))
                continue
            raw_span = clamp(seg.value / tot * 360.0, 0.0, 360.0 - cursor)
            draw_span = max(0.0, raw_span - gap) * widget._animFactor
            arc_spans.append((cursor, raw_span))
            if draw_span > 0.1:
                pen_w = cw + (2.0 if i == widget._hoverIndex else 0.0)
                color = seg.color.lighter(112) if i == widget._hoverIndex else seg.color
                painter.setPen(QPen(color, pen_w, Qt.SolidLine, Qt.FlatCap))
                qt_start = int((90.0 - cursor - gap / 2.0) * 16)
                painter.drawArc(rc, qt_start, -int(draw_span * 16))
            cursor += raw_span

    if widget._textVisible:
        spec = surface_spec(widget, SurfaceRole.CONTENT, SurfaceState.NORMAL)
        sum_val = sum(s.value for s in widget._segments)
        title = widget._centerTitle if widget._centerTitle else f"{sum_val:g}"
        inner_rect = rc.adjusted(cw, cw, -cw, -cw)
        if widget._centerSubtitle:
            painter.setFont(getFont(18, QFont.DemiBold))
            painter.setPen(spec.foreground)
            painter.drawText(inner_rect.adjusted(0, -10, 0, -6), Qt.AlignCenter, title)
            painter.setFont(getFont(11, QFont.Normal))
            painter.setPen(spec.secondaryForeground)
            painter.drawText(inner_rect.adjusted(0, 16, 0, 8), Qt.AlignCenter, widget._centerSubtitle)
        else:
            painter.setFont(getFont(18, QFont.DemiBold))
            painter.setPen(spec.foreground)
            painter.drawText(inner_rect, Qt.AlignCenter, title)

    if widget.hasFocus():
        paint_focus_ring(painter, widget, min(widget.width(), widget.height()) / 2.0)
    return arc_spans


def paint_radial_gauge(widget, painter: QPainter) -> None:
    painter.setRenderHints(QPainter.Antialiasing)
    if not widget.isEnabled():
        painter.setOpacity(0.45)

    dark = isDarkTheme()
    cw = widget._strokeWidth
    side = min(widget.width(), widget.height()) - cw - 12.0
    cx, cy = widget.width() / 2.0, widget.height() / 2.0
    radius = max(10.0, side / 2.0)
    rc = QRectF(cx - radius, cy - radius, side, side)

    track = QColor(255, 255, 255, 34) if dark else QColor(0, 0, 0, 26)
    painter.setPen(QPen(track, cw, Qt.SolidLine, Qt.RoundCap))
    painter.drawArc(rc, int(widget._startAngle * 16), -int(widget._spanAngle * 16))

    span = widget._maximum - widget._minimum
    ratio = 0.0 if span <= 0 else clamp((widget._animatedValue - widget._minimum) / span, 0.0, 1.0)
    active_color = widget._activeColorForValue(widget._animatedValue)

    if ratio > 0.0:
        painter.setPen(QPen(active_color, cw, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rc, int(widget._startAngle * 16), -int(widget._spanAngle * ratio * 16))

    if widget._showTicks and widget._tickCount >= 2:
        tick_color = QColor(255, 255, 255, 95) if dark else QColor(0, 0, 0, 80)
        painter.setPen(QPen(tick_color, 1.5, Qt.SolidLine, Qt.RoundCap))
        r_outer = radius - cw / 2.0 - 4.0
        r_inner = r_outer - 6.0
        for i in range(widget._tickCount):
            t = i / (widget._tickCount - 1)
            rad = math.radians(widget._startAngle - widget._spanAngle * t)
            p1 = QPointF(cx + r_inner * math.cos(rad), cy - r_inner * math.sin(rad))
            p2 = QPointF(cx + r_outer * math.cos(rad), cy - r_outer * math.sin(rad))
            painter.drawLine(p1, p2)

    if widget._showNeedle:
        rad = math.radians(widget._startAngle - widget._spanAngle * ratio)
        n_len = radius - cw - 6.0
        tip = QPointF(cx + n_len * math.cos(rad), cy - n_len * math.sin(rad))
        painter.setPen(QPen(active_color, 2.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx, cy), tip)
        painter.setPen(Qt.NoPen)
        painter.setBrush(active_color)
        painter.drawEllipse(QPointF(cx, cy), 4.0, 4.0)

    spec = surface_spec(widget, SurfaceRole.CONTENT, SurfaceState.NORMAL)
    val_text = f"{widget._value:g}{widget._unit}"
    painter.setFont(getFont(max(12, int(side * 0.17)), QFont.DemiBold))
    painter.setPen(spec.foreground)
    painter.drawText(QRectF(cx - radius * 0.75, cy - radius * 0.22, radius * 1.5, radius * 0.48), Qt.AlignCenter, val_text)

    if widget._title:
        painter.setFont(getFont(11, QFont.Normal))
        painter.setPen(spec.secondaryForeground)
        painter.drawText(QRectF(cx - radius * 0.85, cy + radius * 0.36, radius * 1.7, 20.0), Qt.AlignCenter, widget._title)

    if widget.hasFocus():
        paint_focus_ring(painter, widget, 8.0)
