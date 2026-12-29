# coding:utf-8
"""Internal themed pager button and rebuild helper for ``Pager``."""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QPushButton, QWidget

from ....common.font import setFont
from ....common.material_surface import SurfaceState, is_high_contrast, subscribe_material_surface
from ..label import BodyLabel
from .common import (
    is_zh_locale,
    loc_text,
    measure_button_width,
    measure_total_width,
    pager_density_metrics,
    resolve_pager_plan,
    update_pager_a11y_texts,
)
from .painting import paint_pager_button


class _PagerButton(QPushButton):
    """Internal themed button used by Pager."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None, isNav: bool = False):
        super().__init__(text, parent)
        self._isNav = isNav
        self._isActive = False
        self._radius = 6.0
        self.setCheckable(False)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        setFont(self, 12, QFont.Medium)
        subscribe_material_surface(self, self.update)

    def applyMetrics(self, width: int, height: int, fontSize: int, radius: float):
        self._radius = float(radius)
        setFont(self, fontSize, QFont.Medium)
        self.setFixedSize(max(24, int(width)), max(24, int(height)))

    def setActive(self, active: bool):
        self._isActive = bool(active)
        self.update()

    def isActive(self) -> bool:
        return self._isActive

    def _resolvedState(self) -> SurfaceState:
        if not self.isEnabled():
            return SurfaceState.DISABLED
        if self.isDown():
            return SurfaceState.PRESSED
        if self.underMouse():
            return SurfaceState.HOVER
        if self._isActive:
            return SurfaceState.SELECTED
        return SurfaceState.NORMAL

    def paintEvent(self, e):
        painter = QPainter(self)
        paint_pager_button(self, painter)


def rebuild_pager(pager) -> None:
    btn_h, _base_spacing, font_size, radius, _ellipsis_w, jump_w, jump_h = pager_density_metrics(pager)
    eff_width = pager._constrainedWidth if (pager._constrainedWidth is not None and pager._constrainedWidth > 0) else None
    show_tot, show_fl, show_jmp, tokens, b_size, sp, ell_w, tot_txt = resolve_pager_plan(pager, eff_width)
    hc = is_high_contrast(pager)
    render_key = (
        pager._pageCount, pager._currentPage, pager._totalItems,
        show_tot, show_fl, show_jmp, tuple(tokens), b_size, btn_h, sp, ell_w, font_size, radius, tot_txt, hc,
        is_zh_locale(pager),
    )
    has_pages = pager._pageCount > 0
    if render_key == pager._lastRenderKey:
        pager.firstButton.setEnabled(has_pages and pager._currentPage > 1)
        pager.prevButton.setEnabled(has_pages and pager._currentPage > 1)
        pager.nextButton.setEnabled(has_pages and pager._currentPage < pager._pageCount)
        pager.lastButton.setEnabled(has_pages and pager._currentPage < pager._pageCount)
        pager.jumpEdit.setEnabled(has_pages)
        update_pager_a11y_texts(pager)
        return
    pager._lastRenderKey = render_key

    pager.hBoxLayout.setSpacing(sp)
    pager.pagesLayout.setSpacing(sp)
    for nav_btn in (pager.firstButton, pager.prevButton, pager.nextButton, pager.lastButton):
        nav_btn.applyMetrics(b_size, btn_h, font_size, radius)

    pager._clearPageWidgets()
    for tok in tokens:
        if tok is None:
            lbl = BodyLabel("…", pager)
            lbl.setFixedSize(ell_w, btn_h)
            lbl.setAlignment(Qt.AlignCenter)
            setFont(lbl, font_size)
            lbl.setAccessibleName(loc_text(pager, "省略页码", "More pages"))
            pager.pagesLayout.addWidget(lbl)
            pager._pageWidgets.append(lbl)
        else:
            btn_w = measure_button_width(pager, str(tok), b_size, font_size)
            btn = _PagerButton(str(tok), pager)
            btn.applyMetrics(btn_w, btn_h, font_size, radius)
            btn.setActive(tok == pager._currentPage)
            if tok == pager._currentPage:
                btn.setAccessibleName(loc_text(pager, f"第 {tok} 页，当前页", f"Page {tok}, current page"))
            else:
                btn.setAccessibleName(loc_text(pager, f"跳转到第 {tok} 页", f"Go to page {tok}"))
            btn.clicked.connect(lambda _checked=False, p=tok: pager.setCurrentPage(p))
            pager.pagesLayout.addWidget(btn)
            pager._pageWidgets.append(btn)

    pager.firstButton.setVisible(show_fl)
    pager.lastButton.setVisible(show_fl)
    pager.firstButton.setEnabled(has_pages and pager._currentPage > 1)
    pager.prevButton.setEnabled(has_pages and pager._currentPage > 1)
    pager.nextButton.setEnabled(has_pages and pager._currentPage < pager._pageCount)
    pager.lastButton.setEnabled(has_pages and pager._currentPage < pager._pageCount)

    pager.totalLabel.setVisible(show_tot)
    if show_tot:
        pager.totalLabel.setText(tot_txt)
        pager.totalLabel.setFixedWidth(measure_total_width(pager, tot_txt, font_size))
        setFont(pager.totalLabel, font_size)

    pager.jumpEdit.setFixedSize(jump_w, jump_h)
    pager.jumpEdit.setVisible(show_jmp)
    pager.jumpEdit.setEnabled(has_pages)
    update_pager_a11y_texts(pager)
    pager.updateGeometry()
