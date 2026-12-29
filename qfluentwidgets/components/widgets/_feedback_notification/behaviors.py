# coding:utf-8
"""Pure-Python behavior mixins for ``ProgressInfoBar``, ``Toast``, ``ProgressToast``, and ``Pager``."""

from typing import List, Optional, Union

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QWidget

from ....common.icon import FluentIconBase
from ..info_bar import InfoBarIcon, InfoBarPosition, InfoIconWidget
from .common import (
    clamp,
    compute_pager_tokens,
    estimate_pager_plan_width,
    measure_button_width,
    measure_total_width,
    pager_density_metrics,
    position_toast_in_parent,
    resolve_pager_plan,
    update_pager_a11y_texts,
)
from .pager_widgets import rebuild_pager


class _DeterminateProgressMixin:
    """Shared determinate range/value/progress/state API for progress notifications."""

    def _onProgressDisplayUpdated(self) -> None:
        pass

    def _autoCloseTimer(self):
        return None

    def minimum(self) -> int:
        return self.progressBar.minimum()

    def maximum(self) -> int:
        return self.progressBar.maximum()

    def setRange(self, minimum: int, maximum: int):
        mn = int(minimum)
        mx = max(mn, int(maximum))
        previous = self.value()
        self.progressBar.setRange(mn, mx)
        self.setValue(previous)

    def value(self) -> int:
        return self.progressBar.value()

    def setValue(self, value: int):
        mn, mx = self.minimum(), self.maximum()
        clamped = int(clamp(value, mn, mx))
        old = self.progressBar.value()
        self.progressBar.setValue(clamped)
        self._onProgressDisplayUpdated()
        self._updateA11y()
        if clamped != old:
            self.valueChanged.emit(clamped)
        if clamped != old and mx > mn and clamped >= mx:
            self.finished.emit()
            timer = self._autoCloseTimer()
            if self._autoCloseOnFinish and timer is not None:
                timer.start(350)

    def progress(self) -> float:
        span = self.maximum() - self.minimum()
        return 0.0 if span <= 0 else clamp((self.value() - self.minimum()) / span, 0.0, 1.0)

    def setProgress(self, ratio: float):
        span = self.maximum() - self.minimum()
        self.setValue(int(round(self.minimum() + span * clamp(float(ratio), 0.0, 1.0))))

    def setAutoCloseOnFinish(self, autoClose: bool):
        self._autoCloseOnFinish = bool(autoClose)

    def pause(self):
        self.progressBar.pause()
        self._updateA11y()

    def resume(self):
        self.progressBar.resume()
        self._updateA11y()

    def error(self):
        self.progressBar.error()
        self._updateA11y()


class _ToastBehaviorMixin:
    """Lifecycle, timer, hover-pause, positioning, and content API for ``Toast``."""

    def title(self) -> str:
        return self._title

    def setTitle(self, title: str):
        self._title = str(title)
        self.titleLabel.setText(self._title)
        self.titleLabel.setVisible(bool(self._title))
        self._updateA11y()
        self.adjustSize()

    def content(self) -> str:
        return self._content

    def setContent(self, content: str):
        self._content = str(content)
        self.contentLabel.setText(self._content)
        self.contentLabel.setVisible(bool(self._content))
        self._updateA11y()
        self.adjustSize()

    def setIcon(self, icon: Union[InfoBarIcon, FluentIconBase, QIcon, str, None]):
        self._icon = icon
        if self.iconWidget is not None:
            self.iconWidget.icon = icon
            self.iconWidget.setVisible(icon is not None)
            self.iconWidget.update()
        elif icon is not None:
            self.iconWidget = InfoIconWidget(icon, self)
            self.iconWidget.setFixedSize(32, 32)
            self.topLayout.insertWidget(0, self.iconWidget, 0, Qt.AlignTop)

    def duration(self) -> int:
        return self._duration

    def setDuration(self, duration: int):
        self._duration = int(duration)
        self._remainingMs = max(0, self._duration)
        if self._duration <= 0:
            self._dismissTimer.stop()
        elif self.isVisible():
            self._dismissTimer.start(self._duration)

    def isClosable(self) -> bool:
        return self._isClosable

    def setClosable(self, closable: bool):
        self._isClosable = bool(closable)
        self.closeButton.setVisible(self._isClosable)

    def position(self) -> InfoBarPosition:
        return self._position

    def addWidget(self, widget: QWidget, stretch: int = 0):
        self.actionLayout.addWidget(widget, stretch, Qt.AlignVCenter)
        self.adjustSize()

    def setCustomBackgroundColor(self, light, dark):
        self._lightBg = QColor(light)
        self._darkBg = QColor(dark)
        self.update()

    def _startDismissTimer(self, ms: int):
        if ms > 0 and not self._isClosing:
            self._dismissTimer.start(ms)

    def _onTimeout(self):
        self.timedOut.emit()
        self.dismiss()

    def dismiss(self):
        if self._isClosing:
            return
        self._isClosing = True
        self._stopTimers()
        self.closed.emit()
        self.close()

    def fadeOut(self, duration: int = 180):
        if self._isClosing:
            return
        self._isClosing = True
        self._dismissTimer.stop()
        try:
            self.opacityAni.stop()
            self.opacityAni.setDuration(max(1, int(duration)))
            self.opacityAni.setStartValue(self.opacityEffect.opacity())
            self.opacityAni.setEndValue(0.0)
            self.opacityAni.finished.connect(self._finishFadeOut)
            self.opacityAni.start()
        except RuntimeError:
            self.close()

    def _finishFadeOut(self):
        self.closed.emit()
        self.close()

    def enterEvent(self, e):
        if self._pauseOnHover and self._dismissTimer.isActive():
            self._remainingMs = max(50, self._dismissTimer.remainingTime())
            self._dismissTimer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self._pauseOnHover and self._duration > 0 and not self._isClosing and not self._dismissTimer.isActive():
            self._startDismissTimer(self._remainingMs)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)

    def _positionInParent(self):
        position_toast_in_parent(self, self._position)

    def showEvent(self, e):
        self._isClosing = False
        self.adjustSize()
        self._positionInParent()
        super().showEvent(e)
        if self._duration > 0:
            self._remainingMs = self._duration
            self._startDismissTimer(self._duration)

    def hideEvent(self, e):
        self._dismissTimer.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        self._stopTimers()
        super().closeEvent(e)


class _PagerBehaviorMixin:
    """Pagination navigation, responsive sizing, and rebuild delegation for ``Pager``."""

    def _onSurfaceChanged(self):
        self._lastRenderKey = None
        self._rebuild()

    def _densityMetrics(self):
        return pager_density_metrics(self)

    def _measureButtonWidth(self, text: str, baseSize: int, fontSize: int) -> int:
        return measure_button_width(self, text, baseSize, fontSize)

    def _totalDisplayText(self) -> str:
        if self._totalItems is not None:
            return f"{self._currentPage} / {self._pageCount} ({self._totalItems})"
        return f"{self._currentPage} / {self._pageCount}"

    def _measureTotalWidth(self, text: str, fontSize: int) -> int:
        return measure_total_width(self, text, fontSize)

    def _updateA11yTexts(self):
        update_pager_a11y_texts(self)

    def _computeTokensForMax(self, maxVis: int) -> List[Optional[int]]:
        return compute_pager_tokens(self._pageCount, self._currentPage, maxVis)

    def pageNumbers(self, maxVisible: Optional[int] = None) -> List[Optional[int]]:
        maxVis = self._maxVisiblePages if maxVisible is None else max(3, int(maxVisible))
        return compute_pager_tokens(self._pageCount, self._currentPage, maxVis)

    def _estimatePlanWidth(self, showTotal: bool, showFirstLast: bool,
                           showJump: bool, tokens: List[Optional[int]],
                           btnSize: int, spacing: int, fontSize: int,
                           ellipsisW: int, jumpW: int, totalText: str) -> int:
        return estimate_pager_plan_width(
            self, showTotal, showFirstLast, showJump, tokens, btnSize, spacing, fontSize, ellipsisW, jumpW, totalText
        )

    def _resolveResponsivePlan(self, availableWidth: Optional[int]):
        return resolve_pager_plan(self, availableWidth)

    def sizeHint(self) -> QSize:
        btnH, spacing, fontSize, _radius, ellipsisW, jumpW, _jumpH = pager_density_metrics(self)
        tokens = compute_pager_tokens(self._pageCount, self._currentPage, self._maxVisiblePages)
        w = estimate_pager_plan_width(
            self, self._showTotalText, self._showFirstLast, self._showJumpInput,
            tokens, btnH, spacing, fontSize, ellipsisW, jumpW, self._totalDisplayText(),
        )
        return QSize(max(120, w), btnH)

    def minimumSizeHint(self) -> QSize:
        btnH, _spacing, fontSize, _radius, _ellipsisW, _jumpW, _jumpH = pager_density_metrics(self)
        minW = estimate_pager_plan_width(
            self, True, False, False, [], 24, 2, fontSize, 12, 0, f"{self._currentPage} / {self._pageCount}"
        )
        return QSize(max(96, minW), btnH)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        newW = e.size().width()
        if newW > 0 and newW != self._constrainedWidth:
            self._constrainedWidth = newW
            self._rebuild()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.LocaleChange, QEvent.LanguageChange) and hasattr(self, "firstButton"):
            update_pager_a11y_texts(self)
            self._lastRenderKey = None
            self._rebuild()

    def _clearPageWidgets(self):
        while self.pagesLayout.count():
            w = self.pagesLayout.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._pageWidgets.clear()

    def _rebuild(self):
        rebuild_pager(self)

    def _onJumpSubmitted(self):
        raw = self.jumpEdit.text().strip()
        if not raw:
            return
        try:
            page = int(raw)
        except ValueError:
            self.jumpEdit.clear()
            return
        self.jumpEdit.clear()
        self.setCurrentPage(page)

    def pageCount(self) -> int:
        return self._pageCount

    def setPageCount(self, count: int):
        self._totalItems = None
        self._applyPageCount(count)

    def _applyPageCount(self, count: int):
        self._pageCount = max(0, int(count))
        oldPage = self._currentPage
        if self._pageCount == 0:
            self._currentPage = 0
        elif self._currentPage < 1:
            self._currentPage = 1
        elif self._currentPage > self._pageCount:
            self._currentPage = self._pageCount
        self._rebuild()
        if self._currentPage != oldPage:
            self.currentPageChanged.emit(self._currentPage)

    def totalItems(self) -> Optional[int]:
        return self._totalItems

    def setTotalItems(self, total: int):
        self._totalItems = max(0, int(total))
        self._applyPageCount((self._totalItems + self._pageSize - 1) // self._pageSize)

    def pageSize(self) -> int:
        return self._pageSize

    def setPageSize(self, size: int):
        self._pageSize = max(1, int(size))
        if self._totalItems is not None:
            self.setTotalItems(self._totalItems)

    def currentPage(self) -> int:
        return self._currentPage

    def setCurrentPage(self, page: int):
        newPage = 0 if self._pageCount == 0 else int(clamp(page, 1, self._pageCount))
        changed = newPage != self._currentPage
        self._currentPage = newPage
        self._rebuild()
        if changed:
            self.currentPageChanged.emit(self._currentPage)

    def nextPage(self):
        if self._pageCount > 0 and self._currentPage < self._pageCount:
            self.setCurrentPage(self._currentPage + 1)

    def previousPage(self):
        if self._pageCount > 0 and self._currentPage > 1:
            self.setCurrentPage(self._currentPage - 1)

    def firstPage(self):
        if self._pageCount > 0:
            self.setCurrentPage(1)

    def lastPage(self):
        if self._pageCount > 0:
            self.setCurrentPage(self._pageCount)

    def setMaxVisiblePages(self, count: int):
        self._maxVisiblePages = max(5, int(count))
        self._rebuild()

    def setShowFirstLast(self, show: bool):
        self._showFirstLast = bool(show)
        self._rebuild()

    def setShowJumpInput(self, show: bool):
        self._showJumpInput = bool(show)
        self._rebuild()

    def setShowTotalText(self, show: bool):
        self._showTotalText = bool(show)
        self._rebuild()

    def keyPressEvent(self, e):
        if not self.isEnabled() or self._pageCount == 0:
            return super().keyPressEvent(e)
        if e.key() in (Qt.Key_Left, Qt.Key_PageUp):
            self.previousPage()
            e.accept()
        elif e.key() in (Qt.Key_Right, Qt.Key_PageDown):
            self.nextPage()
            e.accept()
        elif e.key() == Qt.Key_Home:
            self.firstPage()
            e.accept()
        elif e.key() == Qt.Key_End:
            self.lastPage()
            e.accept()
        else:
            super().keyPressEvent(e)
