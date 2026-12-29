# coding:utf-8
"""Shared state, locale, accessibility, high-contrast, positioning, and pager planning helpers."""

import weakref
from typing import List, Optional, Tuple

from PySide6.QtCore import QLocale, QObject
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import QWidget

from ....common.config import Theme
from ....common.design_tokens import SemanticColor, designMetric, semanticColor
from ....common.material_surface import is_high_contrast
from ....common.style_sheet import isDarkTheme
from ....common.theme_a11y import composite_color, contrast_ratio
from ..info_bar import InfoBarPosition


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def theme_enum() -> Theme:
    return Theme.DARK if isDarkTheme() else Theme.LIGHT


def best_foreground(
    bg: QColor,
    preferred: Optional[QColor] = None,
    minRatio: float = 4.5,
    fallback: Optional[QColor] = None,
) -> QColor:
    """Return an opaque foreground color with highest contrast against ``bg``."""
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


def sync_bar_high_contrast(owner: QWidget, bar, active_flag_attr: str) -> None:
    """Apply semantic high-contrast bar color while active, restoring prior custom colors on exit."""
    hc = is_high_contrast(owner)
    applied = getattr(owner, active_flag_attr, False)
    saved_attr = f"{active_flag_attr}_saved"
    if hc:
        if not applied:
            prev_light = QColor(getattr(bar, "_lightBarColor", QColor()))
            prev_dark = QColor(getattr(bar, "_darkBarColor", QColor()))
            setattr(owner, saved_attr, (prev_light, prev_dark))
        accent = semanticColor(SemanticColor.ACCENT, theme_enum(), owner)
        bar.setCustomBarColor(accent, accent)
        setattr(owner, active_flag_attr, True)
    elif applied:
        prev = getattr(owner, saved_attr, (QColor(), QColor()))
        bar.setCustomBarColor(prev[0], prev[1])
        setattr(owner, saved_attr, (QColor(), QColor()))
        setattr(owner, active_flag_attr, False)


def progress_state_description(
    widget: QWidget,
    minimum: int,
    maximum: int,
    progress_ratio: float,
    bar,
) -> str:
    span = maximum - minimum
    pct = int(round(progress_ratio * 100)) if span > 0 else 0
    if bar.isError():
        state = loc_text(widget, "出错", "Error")
    elif bar.isPaused():
        state = loc_text(widget, "已暂停", "Paused")
    else:
        state = loc_text(widget, "进行中", "In progress")
    return f"{pct}% - {state}" if span > 0 else state


def position_toast_in_parent(toast: QWidget, position: InfoBarPosition, margin: int = 20) -> None:
    p = toast.parentWidget()
    if p is None or position == InfoBarPosition.NONE:
        return
    pw, ph = p.width(), p.height()
    w, h = toast.width(), toast.height()
    if position == InfoBarPosition.TOP:
        toast.move((pw - w) // 2, margin)
    elif position == InfoBarPosition.BOTTOM:
        toast.move((pw - w) // 2, max(margin, ph - h - margin))
    elif position == InfoBarPosition.TOP_LEFT:
        toast.move(margin, margin)
    elif position == InfoBarPosition.BOTTOM_LEFT:
        toast.move(margin, max(margin, ph - h - margin))
    elif position == InfoBarPosition.BOTTOM_RIGHT:
        toast.move(max(margin, pw - w - margin), max(margin, ph - h - margin))
    else:
        toast.move(max(margin, pw - w - margin), margin)


def pager_density_metrics(widget: QWidget) -> Tuple[int, int, int, float, int, int, int]:
    ctrl_h = int(designMetric("controlHeight", widget, 32))
    btn_h = 28 if ctrl_h <= 28 else (40 if ctrl_h >= 40 else 32)
    spacing = 2 if ctrl_h <= 28 else (6 if ctrl_h >= 40 else 4)
    font_sz = int(designMetric("navFontSize", widget, 12))
    radius = float(designMetric("controlRadius", widget, 4))
    if ctrl_h == 32 and radius == 4.0:
        radius = 6.0
    ellipsis_w = max(16, btn_h - 10)
    jump_w = 42 if ctrl_h <= 28 else (56 if ctrl_h >= 40 else 48)
    jump_h = max(24, btn_h - 4)
    return btn_h, spacing, font_sz, radius, ellipsis_w, jump_w, jump_h


def measure_button_width(widget: QWidget, text: str, base_size: int, font_size: int) -> int:
    f = QFont(widget.font())
    f.setPixelSize(font_size)
    f.setWeight(QFont.Medium)
    return max(base_size, QFontMetrics(f).horizontalAdvance(text) + 12)


def measure_total_width(widget: QWidget, text: str, font_size: int) -> int:
    f = QFont(widget.font())
    f.setPixelSize(font_size)
    return QFontMetrics(f).horizontalAdvance(text) + 10


def compute_pager_tokens(page_count: int, current_page: int, max_vis: int) -> List[Optional[int]]:
    if page_count <= 0:
        return []
    cur = max(1, min(current_page, page_count))
    if page_count <= max_vis:
        return list(range(1, page_count + 1))

    inner_slots = max(1, max_vis - 2)
    half = inner_slots // 2
    left_bound = 2
    right_bound = page_count - 1

    start = max(left_bound, cur - half)
    end = start + inner_slots - 1
    if end > right_bound:
        end = right_bound
        start = max(left_bound, end - inner_slots + 1)

    tokens: List[Optional[int]] = [1]
    if start > left_bound:
        tokens.append(None)
        start = min(end, start + 1)
    if end < right_bound:
        end = max(start, end - 1)
    tokens.extend(range(start, end + 1))
    if end < right_bound:
        tokens.append(None)
    tokens.append(page_count)
    return tokens


def estimate_pager_plan_width(
    widget: QWidget,
    show_total: bool,
    show_first_last: bool,
    show_jump: bool,
    tokens: List[Optional[int]],
    btn_size: int,
    spacing: int,
    font_size: int,
    ellipsis_w: int,
    jump_w: int,
    total_text: str,
) -> int:
    parts: List[int] = []
    if show_total:
        parts.append(measure_total_width(widget, total_text, font_size))
    if show_first_last:
        parts.append(btn_size)
    parts.append(btn_size)  # prev
    for tok in tokens:
        if tok is None:
            parts.append(ellipsis_w)
        else:
            parts.append(measure_button_width(widget, str(tok), btn_size, font_size))
    parts.append(btn_size)  # next
    if show_first_last:
        parts.append(btn_size)
    if show_jump:
        parts.append(jump_w)
    if not parts:
        return 0
    return sum(parts) + spacing * (len(parts) - 1)


def resolve_pager_plan(pager, available_width: Optional[int]):
    btn_h, spacing, font_size, _radius, ellipsis_w, jump_w, _jump_h = pager_density_metrics(pager)
    total_text = pager._totalDisplayText()
    full_tokens = compute_pager_tokens(pager._pageCount, pager._currentPage, pager._maxVisiblePages)

    def _make(show_tot, show_fl, show_jmp, toks, b_size, sp, ell_w, tot_txt=total_text):
        return (show_tot, show_fl, show_jmp, toks, b_size, sp, ell_w, tot_txt)

    if available_width is None or available_width <= 0:
        return _make(
            pager._showTotalText, pager._showFirstLast, pager._showJumpInput, full_tokens, btn_h, spacing, ellipsis_w
        )

    w = int(available_width)
    compact_total = f"{pager._currentPage} / {pager._pageCount}"
    candidates = [
        _make(pager._showTotalText, pager._showFirstLast, pager._showJumpInput, full_tokens, btn_h, spacing, ellipsis_w),
    ]
    if pager._showJumpInput:
        candidates.append(_make(pager._showTotalText, pager._showFirstLast, False, full_tokens, btn_h, spacing, ellipsis_w))
    if pager._showFirstLast:
        candidates.append(_make(pager._showTotalText, False, False, full_tokens, btn_h, spacing, ellipsis_w))

    t5 = compute_pager_tokens(pager._pageCount, pager._currentPage, 5) if pager._maxVisiblePages > 5 else full_tokens
    if pager._maxVisiblePages > 5:
        candidates.append(_make(pager._showTotalText, False, False, t5, btn_h, spacing, ellipsis_w))

    compact_sp = max(2, min(spacing, 4))
    compact_ell = max(14, ellipsis_w - 4)
    compact_btn = max(26, min(btn_h, 32))
    if pager._pageCount > 0:
        if pager._showTotalText:
            candidates.append(_make(True, False, False, t5, btn_h, compact_sp, compact_ell, compact_total))
            candidates.append(_make(True, False, False, t5, compact_btn, compact_sp, compact_ell, compact_total))
        else:
            candidates.append(_make(False, False, False, t5, btn_h, compact_sp, compact_ell))
            candidates.append(_make(False, False, False, t5, compact_btn, compact_sp, compact_ell))

        minimal_toks = (
            [pager._currentPage, pager._pageCount] if pager._currentPage != pager._pageCount else [pager._pageCount]
        )
        candidates.append(_make(True, False, False, [], btn_h, compact_sp, compact_ell, compact_total))
        candidates.append(_make(True, False, False, [], compact_btn, compact_sp, compact_ell, compact_total))
        if not pager._showTotalText and len(minimal_toks) >= 1:
            candidates.append(_make(False, False, False, minimal_toks, compact_btn, compact_sp, compact_ell))
        candidates.append(_make(True, False, False, [], 24, 2, 12, compact_total))
    else:
        candidates.append(_make(pager._showTotalText, False, False, [], compact_btn, compact_sp, compact_ell, compact_total))

    for cand in candidates:
        show_tot, show_fl, show_jmp, toks, b_size, sp, ell_w, tot_txt = cand
        needed = estimate_pager_plan_width(
            pager, show_tot, show_fl, show_jmp, toks, b_size, sp, font_size, ell_w, jump_w, tot_txt
        )
        if needed <= w:
            return cand
    return candidates[-1]


def update_pager_a11y_texts(pager) -> None:
    first_txt = loc_text(pager, "第一页", "First page")
    prev_txt = loc_text(pager, "上一页", "Previous page")
    next_txt = loc_text(pager, "下一页", "Next page")
    last_txt = loc_text(pager, "最后一页", "Last page")
    for btn, txt in (
        (pager.firstButton, first_txt),
        (pager.prevButton, prev_txt),
        (pager.nextButton, next_txt),
        (pager.lastButton, last_txt),
    ):
        btn.setToolTip(txt)
        btn.setAccessibleName(txt)

    pager.jumpEdit.setPlaceholderText(loc_text(pager, "跳转", "Go"))
    pager.jumpEdit.setAccessibleName(loc_text(pager, "跳转到页码", "Jump to page"))
    if pager._pageCount > 0:
        pager.jumpEdit.setAccessibleDescription(
            loc_text(
                pager,
                f"输入 1 到 {pager._pageCount} 的页码并按回车跳转",
                f"Enter a page number from 1 to {pager._pageCount} and press Enter",
            )
        )
        summary = loc_text(
            pager,
            f"第 {pager._currentPage} 页，共 {pager._pageCount} 页",
            f"Page {pager._currentPage} of {pager._pageCount}",
        )
        if pager._totalItems is not None:
            summary += loc_text(pager, f"，共 {pager._totalItems} 项", f" ({pager._totalItems} items)")
    else:
        pager.jumpEdit.setAccessibleDescription(loc_text(pager, "暂无分页", "No pages available"))
        summary = loc_text(pager, "暂无分页", "No pages")

    pager.setAccessibleName(loc_text(pager, "分页导航", "Pagination"))
    pager.setAccessibleDescription(summary)
    pager.totalLabel.setAccessibleName(summary)
