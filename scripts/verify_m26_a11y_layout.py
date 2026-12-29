# coding:utf-8
"""M26.4 reusable layout, hit-test, clipping, accessibility, contrast & keyboard audit harness.

Can be imported by unit tests or executed directly as a CLI tool under either
``QT_QPA_PLATFORM=windows`` (using ``Qt.WA_DontShowOnScreen``) or
``QT_QPA_PLATFORM=offscreen``.

Example CLI usage::

    python -B scripts/verify_m26_a11y_layout.py --platform offscreen --scenes all \
        --screenshots-dir build/m26_shots --output build/m26_audit.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Generic Qt helpers
# ---------------------------------------------------------------------------
_INTERACTIVE_BASE_CLASSES: Tuple[str, ...] = (
    "QAbstractButton",
    "QLineEdit",
    "QComboBox",
    "QSlider",
    "QCheckBox",
    "QRadioButton",
    "QSpinBox",
    "QDoubleSpinBox",
    "QAbstractItemView",
    "QTabBar",
)

_TAB_ITEM_CLASS_TOKENS: Tuple[str, ...] = (
    "TabItem",
    "TabButton",
)

_COMPOSITE_OWNER_CLASSES: Tuple[str, ...] = (
    "QComboBox",
    "QSpinBox",
    "QDoubleSpinBox",
    "QLineEdit",
    "QAbstractItemView",
    "QScrollBar",
)

MANUAL_BOUNDARIES: Tuple[str, ...] = (
    "narrator_nvda_live_audio",
    "physical_keyboard_ime_candidate_window",
)


def _flush_events(app=None) -> None:
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    app = app or QApplication.instance()
    if app is None:
        return
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def _widget_label(w) -> str:
    cls = w.metaObject().className()
    obj = w.objectName()
    if obj:
        return f"{cls}#{obj}"
    text = ""
    if hasattr(w, "text") and callable(w.text):
        try:
            text = str(w.text() or "").strip()
        except Exception:
            text = ""
    if text:
        short = text if len(text) <= 28 else text[:25] + "..."
        return f"{cls}({short!r})"
    return cls


def _is_interactive_widget(w) -> bool:
    if any(w.inherits(cls) for cls in _INTERACTIVE_BASE_CLASSES):
        return True
    cls_name = w.metaObject().className()
    if any(tok in cls_name for tok in _TAB_ITEM_CLASS_TOKENS):
        return True
    return False


def _is_internal_subwidget(w, root) -> bool:
    """Skip internal helper sub-widgets owned by composite widgets."""
    parent = w.parentWidget()
    while parent is not None and parent is not root:
        # Allow tab items/buttons inside a tab bar to be audited against each other
        if parent.inherits("QTabBar"):
            return False
        if any(parent.inherits(cls) for cls in _COMPOSITE_OWNER_CLASSES):
            return True
        parent = parent.parentWidget()
    return False


def _visible_rect_in_root(w, root):
    """Map ``w.rect()`` into ``root`` coordinates, clipped by every ancestor up to ``root``."""
    from PySide6.QtCore import QRect

    if w is None or root is None:
        return QRect()
    if w is not root and not w.isVisibleTo(root):
        return QRect()
    if w.width() <= 0 or w.height() <= 0:
        return QRect()

    rect = QRect(0, 0, w.width(), w.height())
    cur = w
    while cur is not root:
        parent = cur.parentWidget()
        if parent is None:
            return QRect()
        rect = rect.translated(cur.pos())
        parent_bounds = QRect(0, 0, parent.width(), parent.height())
        rect = rect.intersected(parent_bounds)
        if rect.isEmpty():
            return QRect()
        cur = parent
    return rect


def _collect_interactive_widgets(root) -> List[Any]:
    from PySide6.QtWidgets import QWidget

    collected: List[Any] = []
    for w in root.findChildren(QWidget):
        if not _is_interactive_widget(w):
            continue
        if not w.isVisibleTo(root):
            continue
        if _is_internal_subwidget(w, root):
            continue
        collected.append(w)
    return collected


def _are_related(a, b) -> bool:
    return a is b or a.isAncestorOf(b) or b.isAncestorOf(a)


def _is_widget_effectively_visible(w) -> bool:
    return bool(w is not None and w.isVisible() and w.width() > 0 and w.height() > 0)


# ---------------------------------------------------------------------------
# Reusable Audit Primitives
# ---------------------------------------------------------------------------
def find_sibling_overlaps(
    root,
    *,
    widgets: Optional[Sequence[Any]] = None,
    min_intersection_px: int = 2,
) -> List[Dict[str, Any]]:
    """Detect visible non-ancestor/non-descendant widgets whose clipped rects overlap.

    Coordinates are mapped into ``root`` and intersected with every ancestor /
    scroll-viewport clip rectangle so scrolled-off items are not falsely flagged.
    """
    candidates = list(widgets) if widgets is not None else _collect_interactive_widgets(root)
    entries: List[Tuple[Any, Any]] = []
    for w in candidates:
        if w is None or w is root:
            continue
        if not w.isVisibleTo(root):
            continue
        rect = _visible_rect_in_root(w, root)
        if rect.width() < min_intersection_px or rect.height() < min_intersection_px:
            continue
        entries.append((w, rect))

    overlaps: List[Dict[str, Any]] = []
    n = len(entries)
    for i in range(n):
        w1, r1 = entries[i]
        for j in range(i + 1, n):
            w2, r2 = entries[j]
            if _are_related(w1, w2):
                continue
            inter = r1.intersected(r2)
            if inter.width() >= min_intersection_px and inter.height() >= min_intersection_px:
                overlaps.append(
                    {
                        "a": _widget_label(w1),
                        "b": _widget_label(w2),
                        "aClass": w1.metaObject().className(),
                        "bClass": w2.metaObject().className(),
                        "aRect": [r1.x(), r1.y(), r1.width(), r1.height()],
                        "bRect": [r2.x(), r2.y(), r2.width(), r2.height()],
                        "intersection": [inter.x(), inter.y(), inter.width(), inter.height()],
                    }
                )
    return overlaps


def check_hit_targets(root, widgets: Sequence[Any]) -> List[Dict[str, Any]]:
    """Confirm each visible widget's clipped center point hits itself or a descendant."""
    from PySide6.QtCore import Qt

    failures: List[Dict[str, Any]] = []
    for w in widgets:
        if w is None or w is root:
            continue
        if not w.isVisibleTo(root):
            continue
        vis_rect = _visible_rect_in_root(w, root)
        if vis_rect.isEmpty():
            continue
        pt = vis_rect.center()
        hit = root.childAt(pt)
        if hit is w or (hit is not None and w.isAncestorOf(hit)):
            continue
        # Transparent-for-mouse A11y proxy children (e.g. RangeSlider handle sliders)
        # intentionally delegate hit-testing to their owning parent control.
        if (
            hit is not None
            and w.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            and hit.isAncestorOf(w)
        ):
            continue
        failures.append(
            {
                "widget": _widget_label(w),
                "widgetClass": w.metaObject().className(),
                "point": [pt.x(), pt.y()],
                "hit": _widget_label(hit) if hit is not None else None,
                "hitClass": hit.metaObject().className() if hit is not None else None,
                "reason": "obstructed" if hit is not None else "no_hit",
            }
        )
    return failures


def _find_ancestor_with_attr(widget, attr: str):
    cur = widget.parentWidget()
    while cur is not None:
        if hasattr(cur, attr):
            return cur
        cur = cur.parentWidget()
    return None


def check_text_clipping(widgets: Sequence[Any]) -> List[Dict[str, Any]]:
    """Detect visible buttons whose width is narrower than ``sizeHint().width() - 2``."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QAbstractButton

    clipped: List[Dict[str, Any]] = []
    for w in widgets:
        if w is None or not isinstance(w, QAbstractButton):
            continue
        if not _is_widget_effectively_visible(w):
            continue
        text = str(w.text() or "").strip()
        if not text:
            continue
        actual_w = int(w.width())
        # Adaptive eliding tab items (e.g. _RoundTabItem): TabItem.sizeHint() returns
        # maximumWidth() (220px), while M26.1 intentionally elides inactive tabs with
        # Qt.ElideRight when full titles remain accessible via toolTip, accessibleName,
        # and the RoundTabBar overflow menu / horizontal viewport. Active tabs must still
        # satisfy min(preferredTabWidth(), tabMaximumWidth).
        cls_name = w.metaObject().className()
        if any(tok in cls_name for tok in _TAB_ITEM_CLASS_TOKENS) and hasattr(w, "preferredTabWidth"):
            is_selected = bool(getattr(w, "isSelected", False))
            tab_bar = _find_ancestor_with_attr(w, "overflowButton")
            if not is_selected:
                tip = str(w.toolTip() or "").strip()
                a11y = str(w.accessibleName() or "").strip()
                overflow_btn = getattr(tab_bar, "overflowButton", None) if tab_bar is not None else None
                has_overflow = bool(overflow_btn is not None and overflow_btn.isVisible())
                if tip == text and a11y == text and (has_overflow or actual_w >= int(w.minimumWidth())):
                    continue
            else:
                bar_max = (
                    int(tab_bar.tabMaximumWidth())
                    if tab_bar is not None and hasattr(tab_bar, "tabMaximumWidth")
                    else int(w.maximumWidth())
                )
                target_w = min(int(w.preferredTabWidth()), bar_max)
                if actual_w < target_w - 2:
                    clipped.append(
                        {
                            "widget": _widget_label(w),
                            "widgetClass": cls_name,
                            "text": text,
                            "width": actual_w,
                            "sizeHintWidth": target_w,
                            "deficit": target_w - actual_w,
                        }
                    )
                continue
        hint_w = int(w.sizeHint().width())
        if actual_w < hint_w - 2:
            # Compact fixed-square buttons (e.g. _PagerButton with '‹'/'1') may inherit
            # a larger QPushButton sizeHint without actually clipping their short label.
            is_fixed_w = (w.minimumWidth() == w.maximumWidth()) and (0 < w.maximumWidth() < 100000)
            if is_fixed_w and len(text) <= 3:
                fm = QFontMetrics(w.font())
                if fm.horizontalAdvance(text) + 4 <= actual_w:
                    continue
            clipped.append(
                {
                    "widget": _widget_label(w),
                    "widgetClass": cls_name,
                    "text": text,
                    "width": actual_w,
                    "sizeHintWidth": hint_w,
                    "deficit": hint_w - actual_w,
                }
            )
    return clipped


def check_accessible_names(widgets: Sequence[Any]) -> List[Dict[str, Any]]:
    """Verify every visible widget has a non-empty accessibleName or QAccessible Name."""
    from PySide6.QtGui import QAccessible

    missing: List[Dict[str, Any]] = []
    for w in widgets:
        if w is None or not _is_widget_effectively_visible(w):
            continue
        name = str(w.accessibleName() or "").strip()
        if not name:
            try:
                iface = QAccessible.queryAccessibleInterface(w)
                if iface is not None and iface.isValid():
                    name = str(iface.text(QAccessible.Name) or "").strip()
            except Exception:
                name = ""
        if not name:
            text = ""
            if hasattr(w, "text") and callable(w.text):
                try:
                    text = str(w.text() or "").strip()
                except Exception:
                    text = ""
            missing.append(
                {
                    "widget": _widget_label(w),
                    "widgetClass": w.metaObject().className(),
                    "text": text,
                    "toolTip": str(w.toolTip() or "").strip(),
                }
            )
    return missing


def check_wcag_contrasts(widget) -> Dict[str, Any]:
    """Verify semantic & control-state WCAG contrast across Light, Dark, and High Contrast."""
    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.design_tokens import MaterialMode, SemanticColor, designTokens, semanticColor
    from qfluentwidgets.common.material_surface import clear_surface_cache, control_state_spec
    from qfluentwidgets.common.theme_a11y import composite_color, contrast_ratio

    prev_mode = designTokens.materialMode()
    modes_spec: Tuple[Tuple[str, Any, Any], ...] = (
        ("light", Theme.LIGHT, MaterialMode.SOLID),
        ("dark", Theme.DARK, MaterialMode.SOLID),
        ("high_contrast_light", Theme.LIGHT, MaterialMode.HIGH_CONTRAST),
        ("high_contrast_dark", Theme.DARK, MaterialMode.HIGH_CONTRAST),
    )

    modes_result: Dict[str, Dict[str, Any]] = {}
    all_failures: List[Dict[str, Any]] = []

    def _opaque(fg, base):
        return fg if fg.alpha() == 255 else composite_color(fg, base)

    try:
        for mode_key, theme, mat_mode in modes_spec:
            designTokens.setMaterialMode(mat_mode)
            clear_surface_cache()

            base = semanticColor(SemanticColor.BG_BASE, theme, widget)
            surface = _opaque(semanticColor(SemanticColor.BG_SURFACE, theme, widget), base)
            text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, theme, widget)
            text_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, theme, widget)
            accent = _opaque(semanticColor(SemanticColor.ACCENT, theme, widget), surface)
            text_on_accent = semanticColor(SemanticColor.TEXT_ON_ACCENT, theme, widget)

            input_focus_spec = control_state_spec(widget, "input", focused=True, theme=theme)
            card_normal_spec = control_state_spec(widget, "card", theme=theme)
            focus_ring = input_focus_spec.focusRing
            card_fg = card_normal_spec.foreground
            card_bg = _opaque(card_normal_spec.background, base)

            checks_spec = (
                ("body_on_surface", text_primary, surface, 4.5),
                ("body_on_base", text_primary, base, 4.5),
                ("secondary_on_surface", text_secondary, surface, 4.5),
                ("accent_on_surface", accent, surface, 3.0),
                ("text_on_accent", text_on_accent, accent, 3.0),
                ("focus_ring_on_surface", focus_ring, surface, 3.0),
                ("card_text_on_bg", card_fg, card_bg, 4.5),
            )

            mode_checks: List[Dict[str, Any]] = []
            mode_ok = True
            for check_id, fg, bg, min_ratio in checks_spec:
                ratio = round(float(contrast_ratio(fg, bg)), 2)
                passed = ratio >= min_ratio
                entry = {
                    "id": check_id,
                    "mode": mode_key,
                    "ratio": ratio,
                    "minRequired": min_ratio,
                    "fgHex": _opaque(fg, bg).name().upper(),
                    "bgHex": bg.name().upper(),
                    "passed": passed,
                }
                mode_checks.append(entry)
                if not passed:
                    mode_ok = False
                    all_failures.append(entry)

            modes_result[mode_key] = {"ok": mode_ok, "checks": mode_checks}
    finally:
        designTokens.setMaterialMode(prev_mode)
        clear_surface_cache()

    return {
        "ok": len(all_failures) == 0,
        "modes": modes_result,
        "failures": all_failures,
    }


def check_tab_and_esc(
    root,
    focus_start,
    expected_esc_target=None,
    *,
    max_tabs: int = 16,
) -> Dict[str, Any]:
    """Verify Tab advances focus cleanly without trapping and Escape closes/returns focus."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if root is not None and not root.isVisible():
        root.show()
    _flush_events(app)

    focus_start.setFocus(Qt.FocusReason.TabFocusReason)
    _flush_events(app)

    def _focused():
        if app is None:
            return None
        fw = app.focusWidget()
        if fw is None and root is not None:
            fw = root.focusWidget()
        return fw

    start_fw = _focused() or focus_start
    visited_objs: List[Any] = [start_fw]
    visited_labels: List[str] = [_widget_label(start_fw)]
    cycled = False
    trapped = False

    cur = start_fw
    for _ in range(max(1, int(max_tabs))):
        QTest.keyClick(cur, Qt.Key.Key_Tab)
        _flush_events(app)
        nxt = _focused()
        if nxt is None:
            trapped = True
            break
        if nxt is start_fw and len(visited_objs) >= 2:
            cycled = True
            break
        if nxt is cur:
            trapped = True
            break
        if nxt in visited_objs:
            cycled = True
            visited_objs.append(nxt)
            visited_labels.append(_widget_label(nxt))
            break
        visited_objs.append(nxt)
        visited_labels.append(_widget_label(nxt))
        cur = nxt

    unique_count = len({id(w) for w in visited_objs})

    esc_source = _focused() or cur
    QTest.keyClick(esc_source, Qt.Key.Key_Escape)
    _flush_events(app)

    popup_after = app.activePopupWidget() if app is not None else None
    esc_after = _focused()
    if expected_esc_target is not None:
        esc_matched = bool(
            esc_after is not None
            and (esc_after is expected_esc_target or expected_esc_target.isAncestorOf(esc_after))
        )
    else:
        esc_matched = True

    ok = (unique_count >= 2) and (not trapped) and (popup_after is None) and esc_matched
    return {
        "ok": ok,
        "visitedCount": unique_count,
        "visited": visited_labels,
        "cycled": cycled,
        "trapped": trapped,
        "popupClosed": popup_after is None,
        "escFocusAfter": _widget_label(esc_after) if esc_after is not None else None,
        "escMatchedTarget": esc_matched,
    }


# ---------------------------------------------------------------------------
# M26 Target Scenes & CLI Runner
# ---------------------------------------------------------------------------
def _apply_env_state(locale_code: str, theme_mode: str) -> Any:
    from PySide6.QtCore import QLocale
    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.design_tokens import MaterialMode, designTokens
    from qfluentwidgets.common.material_surface import clear_surface_cache
    from qfluentwidgets.common.style_sheet import setTheme

    if locale_code == "zh_CN":
        loc = QLocale(QLocale.Language.Chinese, QLocale.Country.China)
    else:
        loc = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
    QLocale.setDefault(loc)

    if theme_mode == "dark":
        setTheme(Theme.DARK, save=False)
        designTokens.setMaterialMode(MaterialMode.SOLID)
    elif theme_mode == "high_contrast":
        setTheme(Theme.LIGHT, save=False)
        designTokens.setMaterialMode(MaterialMode.HIGH_CONTRAST)
    else:
        setTheme(Theme.LIGHT, save=False)
        designTokens.setMaterialMode(MaterialMode.SOLID)
    clear_surface_cache()
    return loc


def _prepare_window_for_platform(win, is_windows_native: bool) -> None:
    from PySide6.QtCore import Qt

    if is_windows_native:
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)


def _save_screenshot(widget, screenshots_dir: Optional[Path], filename: str) -> Optional[str]:
    if screenshots_dir is None:
        return None
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    out = screenshots_dir / filename
    pix = widget.grab()
    if not pix.isNull() and pix.save(str(out)):
        return str(out)
    return None


def _build_panel_showcase(loc, locale_code: str):
    """Build 320x560 9-control P1 showcase + RoundTabBar with long titles & 125% font."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget
    from qfluentwidgets import (
        Chip,
        DropSingleFileWidget,
        MultiSelectionComboBox,
        PinBox,
        RangeCalendarPicker,
        RangeSlider,
        RoundTabBar,
        ShortcutPicker,
        TokenLineEdit,
        TransparentComboBox,
    )

    is_zh = locale_code == "zh_CN"
    outer = QWidget()
    outer.setObjectName("m26PanelShowcase")
    outer.setLocale(loc)
    outer.resize(320, 560)
    outer_lay = QVBoxLayout(outer)
    outer_lay.setContentsMargins(0, 0, 0, 0)
    outer_lay.setSpacing(0)

    scroll = QScrollArea(outer)
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    outer_lay.addWidget(scroll, 1)

    host = QWidget()
    host.setLocale(loc)
    base_font = host.font()
    px = base_font.pixelSize()
    if px > 0:
        base_font.setPixelSize(max(10, int(round(px * 1.25))))
    else:
        pt = base_font.pointSizeF() if base_font.pointSizeF() > 0 else 9.0
        base_font.setPointSizeF(round(pt * 1.25, 1))
    host.setFont(base_font)

    lay = QVBoxLayout(host)
    lay.setContentsMargins(10, 10, 10, 10)
    lay.setSpacing(8)

    tabs = RoundTabBar(host)
    tabs.setObjectName("m26PanelRoundTabBar")
    tabs.setLocale(loc)
    tabs.setFont(base_font)
    if is_zh:
        tab_titles = (
            ("t1", "系统偏好与高级无障碍显示设置"),
            ("t2", "拖拽导入流水线异常恢复与重试记录"),
            ("t3", "跨页批量编辑乐观锁冲突处理面板"),
        )
    else:
        tab_titles = (
            ("t1", "Export Report - Summary View"),
            ("t2", "Export Report - Detail View"),
            ("t3", "Export Report - Audit Trail"),
        )
    for key, title in tab_titles:
        tabs.addTab(key, title)
    tabs.setCurrentIndex(0)
    lay.addWidget(tabs)

    row1 = QHBoxLayout()
    row1.setSpacing(6)
    ms = MultiSelectionComboBox(host)
    ms.setLocale(loc)
    ms.addItems(["设计", "开发", "测试"] if is_zh else ["Design", "Dev", "QA"])
    ms.setSelectedTexts(["设计"] if is_zh else ["Design"])
    tc = TransparentComboBox(host)
    tc.setLocale(loc)
    tc.addItems(["全部", "进行中"] if is_zh else ["All", "Active"])
    row1.addWidget(ms, 1)
    row1.addWidget(tc, 1)
    lay.addLayout(row1)

    chip = Chip("无障碍校验" if is_zh else "A11y Audit", host, closable=True)
    chip.setLocale(loc)
    chip.setCheckable(True)
    chip.setChecked(True)
    lay.addWidget(chip)

    sp = ShortcutPicker(parent=host)
    sp.setLocale(loc)
    sp.setShortcut("Ctrl+K")
    lay.addWidget(sp)

    rcp = RangeCalendarPicker(host)
    rcp.setLocale(loc)
    lay.addWidget(rcp)

    rs = RangeSlider(Qt.Orientation.Horizontal, host)
    rs.setLocale(loc)
    rs.setRange(0, 100)
    rs.setValues(20, 80)
    lay.addWidget(rs)

    pin = PinBox(length=6, parent=host, masked=True)
    pin.setLocale(loc)
    pin.setText("246810")
    lay.addWidget(pin)

    tle = TokenLineEdit(host)
    tle.setLocale(loc)
    tle.setTokens(["Fluent", "M26"])
    lay.addWidget(tle)

    drop = DropSingleFileWidget(parent=host)
    drop.setLocale(loc)
    lay.addWidget(drop)

    lay.addStretch(1)
    scroll.setWidget(host)
    return outer, tabs


def _audit_single_case(
    scene: str,
    locale_code: str,
    theme_mode: str,
    *,
    is_windows_native: bool,
    screenshots_dir: Optional[Path],
    app,
) -> Dict[str, Any]:
    loc = _apply_env_state(locale_code, theme_mode)
    theme_tag = {"light": "light", "dark": "dark", "high_contrast": "hc"}[theme_mode]
    lang_tag = "zh" if locale_code == "zh_CN" else "en"

    win = None
    focus_start = None
    expected_esc = None
    size_tag = ""
    try:
        if scene == "drop":
            from examples.app_workflows.drop_import_pipeline_app import DropImportPipelineWindow

            size_tag = "640x520"
            win = DropImportPipelineWindow(locale=loc)
            if hasattr(win.page, "setLanguage"):
                win.page.setLanguage(locale_code)
            _prepare_window_for_platform(win, is_windows_native)
            win.resize(640, 520)
            win.show()
            _flush_events(app)
            root = win.page
            focus_start = getattr(root, "browseBtn", None) or getattr(root, "preflightBtn", None)
        elif scene == "batch":
            from examples.app_workflows.filter_batch_edit_app import FilterBatchEditPage

            size_tag = "960x680"
            win = FilterBatchEditPage(totalRows=500, pageSize=50, language=locale_code, autoFetch=True)
            _prepare_window_for_platform(win, is_windows_native)
            win.resize(960, 680)
            win.show()
            _flush_events(app)
            root = win
            focus_start = getattr(root, "searchEdit", None)
        elif scene == "panel":
            size_tag = "320x560"
            win, focus_start = _build_panel_showcase(loc, locale_code)
            _prepare_window_for_platform(win, is_windows_native)
            win.resize(320, 560)
            win.show()
            _flush_events(app)
            root = win
        else:
            raise ValueError(f"Unknown scene: {scene}")

        interactive = _collect_interactive_widgets(root)
        overlaps = find_sibling_overlaps(root, widgets=interactive)
        hit_failures = check_hit_targets(root, interactive)
        clipped_buttons = check_text_clipping(interactive)
        missing_a11y = check_accessible_names(interactive)
        contrast = check_wcag_contrasts(root)
        shot_name = f"{scene}_{lang_tag}_{theme_tag}_{size_tag}.png"
        shot_path = _save_screenshot(win, screenshots_dir, shot_name)
        if focus_start is None and interactive:
            focus_start = interactive[0]
        tab_esc = (
            check_tab_and_esc(root, focus_start, expected_esc_target=expected_esc)
            if focus_start is not None
            else {"ok": False, "reason": "no_focus_start"}
        )

        case_ok = (
            len(overlaps) == 0
            and len(hit_failures) == 0
            and len(clipped_buttons) == 0
            and len(missing_a11y) == 0
            and bool(contrast["ok"])
            and bool(tab_esc.get("ok", False))
        )
        return {
            "ok": case_ok,
            "scene": scene,
            "locale": locale_code,
            "theme": theme_mode,
            "size": [int(win.width()), int(win.height())],
            "interactiveCount": len(interactive),
            "overlapCount": len(overlaps),
            "overlaps": overlaps,
            "hitFailureCount": len(hit_failures),
            "hitFailures": hit_failures,
            "clippedButtonCount": len(clipped_buttons),
            "clippedButtons": clipped_buttons,
            "missingA11yCount": len(missing_a11y),
            "missingA11y": missing_a11y,
            "contrast": contrast,
            "tabEsc": tab_esc,
            "screenshot": shot_path,
        }
    finally:
        if win is not None:
            for attr in ("shutdown", "dispose"):
                fn = getattr(win, attr, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
            win.close()
            win.deleteLater()
            _flush_events(app)


def run_cli_audit(
    *,
    scenes: Sequence[str] = ("drop", "batch", "panel"),
    platform_choice: str = "auto",
    screenshots_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    if platform_choice in ("windows", "offscreen"):
        os.environ["QT_QPA_PLATFORM"] = platform_choice

    from PySide6.QtCore import QLocale
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.design_tokens import resetDesignTokens
    from qfluentwidgets.common.material_surface import clear_surface_cache
    from qfluentwidgets.common.style_sheet import setTheme

    app = QApplication.instance() or QApplication([])
    orig_locale = QLocale()
    platform_name = app.platformName().lower()
    is_windows_native = platform_name == "windows"

    results: Dict[str, Dict[str, Any]] = {}
    all_ok = True
    try:
        for scene in scenes:
            for locale_code in ("zh_CN", "en_US"):
                for theme_mode in ("light", "dark", "high_contrast"):
                    key = f"{scene}:{locale_code}:{theme_mode}"
                    res = _audit_single_case(
                        scene,
                        locale_code,
                        theme_mode,
                        is_windows_native=is_windows_native,
                        screenshots_dir=screenshots_dir,
                        app=app,
                    )
                    results[key] = res
                    if not res["ok"]:
                        all_ok = False
    finally:
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        QLocale.setDefault(orig_locale)
        clear_surface_cache()
        _flush_events(app)

    return {
        "ok": all_ok,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(),
        "platform": platform_name,
        "scenes": results,
        "summary": {
            "totalCases": len(results),
            "passedCases": sum(1 for r in results.values() if r["ok"]),
            "failedCases": sum(1 for r in results.values() if not r["ok"]),
        },
        "manual_boundaries": list(MANUAL_BOUNDARIES),
    }


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="M26.4 layout/hit-test/clipping/a11y/contrast/keyboard audit harness"
    )
    parser.add_argument(
        "--platform",
        choices=("auto", "windows", "offscreen"),
        default="auto",
        help="Qt platform plugin to use (default: auto)",
    )
    parser.add_argument(
        "--scenes",
        choices=("all", "drop", "batch", "panel"),
        default="all",
        help="Target M26 scenes to audit (default: all)",
    )
    parser.add_argument(
        "--screenshots-dir",
        type=Path,
        default=None,
        help="Optional directory to save PNG screenshots",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write JSON audit report",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = _parse_args(argv)
    target_scenes = ("drop", "batch", "panel") if args.scenes == "all" else (args.scenes,)
    report = run_cli_audit(
        scenes=target_scenes,
        platform_choice=args.platform,
        screenshots_dir=args.screenshots_dir,
    )
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    print(
        json.dumps(
            {
                "ok": report["ok"],
                "platform": report["platform"],
                "summary": report["summary"],
                "manual_boundaries": report["manual_boundaries"],
            },
            ensure_ascii=False,
        )
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
