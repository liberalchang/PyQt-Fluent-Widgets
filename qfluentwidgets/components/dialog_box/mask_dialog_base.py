# coding:utf-8
from typing import Optional
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QEvent, QPoint
from PySide6.QtGui import QColor, QResizeEvent
from PySide6.QtWidgets import (QDialog, QGraphicsDropShadowEffect,
                             QGraphicsOpacityEffect, QHBoxLayout, QWidget, QFrame)

from ...common.config import isDarkTheme
from ..widgets.acrylic_label import (
    _is_high_contrast_mode,
    _is_qt_valid,
    _popup_border_color,
    _popup_effects_allowed,
    _popup_mask_color,
    _popup_surface_color,
    _qcolor_to_qss_rgba,
    _resolve_host_window,
    _sync_popup_material_property,
)


class MaskDialogBase(QDialog):
    """ Dialog box base class with a mask """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent=parent)
        self._isClosableOnMaskClicked = False
        self._isDraggable = False
        self._dragPos = QPoint()
        self._customMaskColor = False
        self._surfaceStyleSheet = ""
        self._fadeAni = None
        self._shadowEffect = None
        self._popupSurfaceColor = None
        self._popupEffectsAllowed = True
        self._hBoxLayout = QHBoxLayout(self)
        self.windowMask = QWidget(self)

        # dialog box in the center of mask, all widgets take it as parent
        self.widget = QFrame(self, objectName='centerWidget')
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())

        self.windowMask.resize(self.size())
        self._hBoxLayout.addWidget(self.widget)
        self.setShadowEffect()
        self._syncPopupSurface()

        self.window().installEventFilter(self)
        self.windowMask.installEventFilter(self)
        self.widget.installEventFilter(self)

    def _syncPopupSurface(self):
        host = _resolve_host_window(self)
        _sync_popup_material_property(self, host=host)
        bg = _popup_surface_color(self, "popup", host=host)
        bg.setAlpha(255)
        border = _popup_border_color(self, host=host)
        self._popupSurfaceColor = bg
        self._popupEffectsAllowed = _popup_effects_allowed(self, host=host)
        hc = _is_high_contrast_mode(self, host=host)

        if not self._customMaskColor and _is_qt_valid(self.windowMask):
            mask = _popup_mask_color(self, host=host)
            self.windowMask.setStyleSheet(f"background: {_qcolor_to_qss_rgba(mask)};")

        if _is_qt_valid(self.widget):
            cur_ss = self.widget.styleSheet()
            if not cur_ss or cur_ss == self._surfaceStyleSheet:
                bw = 2 if hc else 1
                self._surfaceStyleSheet = (
                    f"QFrame#centerWidget {{ background-color: {_qcolor_to_qss_rgba(bg)}; "
                    f"border: {bw}px solid {_qcolor_to_qss_rgba(border)}; border-radius: 10px; }}"
                )
                self.widget.setStyleSheet(self._surfaceStyleSheet)

        if _is_qt_valid(self._shadowEffect):
            self._shadowEffect.setEnabled(not hc)

    def setShadowEffect(self, blurRadius=60, offset=(0, 10), color=QColor(0, 0, 0, 100)):
        """ add shadow to dialog """
        shadowEffect = QGraphicsDropShadowEffect(self.widget)
        shadowEffect.setBlurRadius(blurRadius)
        shadowEffect.setOffset(*offset)
        shadowEffect.setColor(color)
        self._shadowEffect = shadowEffect
        self.widget.setGraphicsEffect(None)
        self.widget.setGraphicsEffect(shadowEffect)
        if _is_high_contrast_mode(self):
            shadowEffect.setEnabled(False)

    def setMaskColor(self, color: QColor):
        """ set the color of mask """
        self._customMaskColor = True
        self.windowMask.setStyleSheet(f"""
            background: rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})
        """)

    def _stopFadeAnimation(self):
        if _is_qt_valid(self._fadeAni):
            try:
                self._fadeAni.stop()
            except RuntimeError:
                pass
        self._fadeAni = None

    def showEvent(self, e):
        """ fade in """
        self._syncPopupSurface()
        self._stopFadeAnimation()
        opacityEffect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(opacityEffect)
        opacityAni = QPropertyAnimation(opacityEffect, b'opacity', self)
        opacityAni.setStartValue(0)
        opacityAni.setEndValue(1)
        opacityAni.setDuration(200)
        opacityAni.setEasingCurve(QEasingCurve.InSine)
        opacityAni.finished.connect(self._clearFadeEffect)
        self._fadeAni = opacityAni
        opacityAni.start()
        super().showEvent(e)

    def _clearFadeEffect(self):
        if _is_qt_valid(self):
            self.setGraphicsEffect(None)

    def done(self, code):
        """ fade out """
        self._stopFadeAnimation()
        if not _is_qt_valid(self):
            return
        if not self.isVisible():
            self._onDone(code)
            return
        self.widget.setGraphicsEffect(None)
        opacityEffect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(opacityEffect)
        opacityAni = QPropertyAnimation(opacityEffect, b'opacity', self)
        opacityAni.setStartValue(1)
        opacityAni.setEndValue(0)
        opacityAni.setDuration(100)
        opacityAni.finished.connect(lambda: self._onDone(code))
        self._fadeAni = opacityAni
        opacityAni.start()

    def _onDone(self, code):
        if not _is_qt_valid(self):
            return
        self.setGraphicsEffect(None)
        QDialog.done(self, code)

    def isClosableOnMaskClicked(self):
        return self._isClosableOnMaskClicked

    def setClosableOnMaskClicked(self, isClosable: bool):
        self._isClosableOnMaskClicked = isClosable

    def setDraggable(self, draggable: bool):
        self._isDraggable = draggable

    def isDraggable(self) -> bool:
        return self._isDraggable

    def resizeEvent(self, e):
        self.windowMask.resize(self.size())

    def eventFilter(self, obj, e: QEvent):
        if obj is self.window():
            if e.type() == QEvent.Resize:
                re = QResizeEvent(e)
                self.resize(re.size())
        elif obj is self.windowMask:
            if e.type() == QEvent.MouseButtonRelease and e.button() == Qt.LeftButton \
                    and self.isClosableOnMaskClicked():
                self.reject()
        elif obj is self.widget and self.isDraggable():
            if e.type() == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
                if not self.widget.childrenRegion().contains(e.pos()):
                    self._dragPos = e.pos()
                    return True
            elif e.type() == QEvent.MouseMove and not self._dragPos.isNull():
                pos = self.widget.pos() + e.pos() - self._dragPos
                pos.setX(max(0, min(pos.x(), self.width() - self.widget.width())))
                pos.setY(max(0, min(pos.y(), self.height() - self.widget.height())))

                self.widget.move(pos)
                return True
            elif e.type() == QEvent.MouseButtonRelease:
                self._dragPos = QPoint()

        return super().eventFilter(obj, e)
