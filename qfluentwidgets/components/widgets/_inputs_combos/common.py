# coding:utf-8
"""Shared locale, accessibility, density, font, popup geometry, and tree helpers for combo boxes."""

import weakref
from typing import List, Optional, Sequence, Union

from PySide6.QtCore import QLocale, QPoint, QRect, Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QTreeWidgetItem, QWidget

from ....common.design_tokens import designMetric
from ....common.font import getFont
from ..acrylic_label import _is_qt_valid


def is_zh_locale(widget: Optional[QWidget] = None) -> bool:
    cur = widget
    while cur is not None and _is_qt_valid(cur):
        try:
            if cur.testAttribute(Qt.WidgetAttribute.WA_SetLocale):
                return cur.locale().name().lower().startswith("zh")
            if cur.isWindow():
                break
            cur = cur.parentWidget()
        except Exception:
            break
    try:
        return QLocale().name().lower().startswith("zh")
    except Exception:
        return False


def set_auto_accessible_name(widget: Optional[QWidget], name: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleName")
    current = widget.accessibleName()
    if current and current != last_auto:
        return
    if current != name:
        widget.setAccessibleName(name)
    widget.setProperty("_m20AutoAccessibleName", name)


def set_auto_accessible_description(widget: Optional[QWidget], desc: str) -> None:
    if widget is None or not _is_qt_valid(widget):
        return
    last_auto = widget.property("_m20AutoAccessibleDesc")
    current = widget.accessibleDescription()
    if current and current != last_auto:
        return
    if current != desc:
        widget.setAccessibleDescription(desc)
    widget.setProperty("_m20AutoAccessibleDesc", desc)


def apply_auto_fixed_height(widget: QWidget, height: int) -> None:
    if not _is_qt_valid(widget):
        return
    h = int(height)
    last_auto = widget.property("_m20AutoHeight")
    if last_auto is not None and (widget.minimumHeight() != last_auto or widget.maximumHeight() != last_auto):
        return
    if widget.minimumHeight() != h or widget.maximumHeight() != h:
        widget.setFixedHeight(h)
    widget.setProperty("_m20AutoHeight", h)


def set_auto_font(widget: QWidget, font: QFont) -> None:
    if not _is_qt_valid(widget):
        return
    widget._settingAutoFont = True
    try:
        widget.setFont(font)
    finally:
        widget._settingAutoFont = False


def combo_density_metrics(widget: Optional[QWidget]):
    ctrl_h = int(designMetric("controlHeight", widget=widget, default=32))
    font_px = int(designMetric("inputFontSize", widget=widget, default=13))
    pad_x = int(designMetric("inputPaddingX", widget=widget, default=10))
    radius = float(designMetric("controlRadius", widget=widget, default=4))
    return ctrl_h, font_px, pad_x, radius


def apply_combo_density(widget: QWidget, *, apply_font_callback=None) -> None:
    ctrl_h, font_px, _pad_x, _radius = combo_density_metrics(widget)
    apply_auto_fixed_height(widget, ctrl_h)
    if not getattr(widget, "_hasExplicitFont", False):
        if apply_font_callback is not None:
            apply_font_callback()
        else:
            set_auto_font(widget, getFont(font_px))


def refresh_combo_a11y(widget: QWidget, zh_name: str, zh_desc: str, en_name: str, en_desc: str) -> None:
    if is_zh_locale(widget):
        set_auto_accessible_name(widget, zh_name)
        set_auto_accessible_description(widget, zh_desc)
    else:
        set_auto_accessible_name(widget, en_name)
        set_auto_accessible_description(widget, en_desc)


def refresh_multi_combo_a11y(widget: QWidget, count: int, placeholder: str) -> None:
    if is_zh_locale(widget):
        prefix = f"{placeholder}，" if count == 0 and placeholder else ""
        set_auto_accessible_name(widget, "多选下拉框")
        set_auto_accessible_description(
            widget,
            f"{prefix}已选 {count} 项，按空格或下方向键展开，方向键和空格切换选择",
        )
    else:
        prefix = f"{placeholder}. " if count == 0 and placeholder else ""
        set_auto_accessible_name(widget, "Multi-selection combo box")
        set_auto_accessible_description(
            widget,
            f"{prefix}{count} selected. Press Space or Down Arrow to open, arrow keys and Space to toggle selection",
        )


def open_combo_popup_with_focus(combo) -> None:
    if not combo.isEnabled() or not combo.items:
        return
    combo._showComboMenu()
    menu = combo.dropMenu
    if menu is not None and _is_qt_valid(menu) and _is_qt_valid(menu.view):
        target_row = combo.currentIndex() if combo.currentIndex() >= 0 else 0
        if menu.view.count() > 0:
            menu.view.setCurrentRow(min(target_row, menu.view.count() - 1))
        menu.view.setFocus(Qt.FocusReason.PopupFocusReason)


def connect_menu_cleanup(combo, menu) -> None:
    """Connect zero-arg ``destroyed[()]`` and ``closedSignal`` to clear ``combo._dropMenu``."""
    self_ref = weakref.ref(combo)
    menu_ref = weakref.ref(menu)

    def _cleanup() -> None:
        w = self_ref()
        if w is not None and w._dropMenu is menu_ref():
            w._dropMenu = None

    menu.destroyed[()].connect(_cleanup)
    menu.closedSignal.connect(_cleanup)


def tree_item_path(item: QTreeWidgetItem, separator: str = " / ") -> str:
    parts: List[str] = []
    cur: Optional[QTreeWidgetItem] = item
    while cur is not None:
        parts.append(cur.text(0))
        cur = cur.parent()
    parts.reverse()
    return separator.join(parts)


def popup_screen_geometry(widget: QWidget) -> QRect:
    anchor_tl = widget.mapToGlobal(QPoint(0, 0))
    anchor_center = widget.mapToGlobal(QPoint(widget.width() // 2, widget.height() // 2))
    screen = (
        QGuiApplication.screenAt(anchor_center)
        or QGuiApplication.screenAt(anchor_tl)
        or widget.screen()
        or QGuiApplication.primaryScreen()
    )
    avail = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
    if not avail.isValid() or avail.width() <= 0 or avail.height() <= 0:
        avail = QRect(0, 0, 1920, 1080)
    return avail


def compute_popup_geometry(widget: QWidget, preferred_width: int, preferred_height: int) -> QRect:
    avail = popup_screen_geometry(widget)
    w = max(1, min(int(preferred_width), avail.width()))
    h = max(1, min(int(preferred_height), avail.height()))
    gap = 2

    anchor_tl = widget.mapToGlobal(QPoint(0, 0))
    x = anchor_tl.x()
    below_y = anchor_tl.y() + widget.height() + gap
    above_y = anchor_tl.y() - h - gap
    space_below = (avail.top() + avail.height()) - below_y
    space_above = (anchor_tl.y() - gap) - avail.top()

    if space_below >= h:
        y = below_y
    elif space_above >= h:
        y = above_y
    elif space_above > space_below:
        y = above_y
    else:
        y = below_y

    max_x = avail.left() + max(0, avail.width() - w)
    max_y = avail.top() + max(0, avail.height() - h)
    x = max(avail.left(), min(x, max_x))
    y = max(avail.top(), min(y, max_y))
    return QRect(x, y, w, h)


def find_tree_item_by_path(tree, path: Union[str, Sequence[str]], separator: str) -> Optional[QTreeWidgetItem]:
    if isinstance(path, str):
        raw = path.split(separator) if separator else [path]
        parts = [p.strip() for p in raw]
    else:
        parts = list(path)
    parts = [p for p in parts if p]
    if not parts:
        return None

    current: Optional[QTreeWidgetItem] = None
    for i in range(tree.topLevelItemCount()):
        cand = tree.topLevelItem(i)
        if cand.text(0) == parts[0]:
            current = cand
            break
    if current is None:
        return None

    for segment in parts[1:]:
        found = None
        for i in range(current.childCount()):
            ch = current.child(i)
            if ch.text(0) == segment:
                found = ch
                break
        if found is None:
            return None
        current = found
    return current


def set_tree_descendants_state(parent: QTreeWidgetItem, state: Qt.CheckState) -> None:
    for i in range(parent.childCount()):
        child = parent.child(i)
        child.setCheckState(0, state)
        set_tree_descendants_state(child, state)


def update_tree_ancestors(item: Optional[QTreeWidgetItem]) -> None:
    cur = item
    while cur is not None:
        checked_count = 0
        partial_count = 0
        total = cur.childCount()
        for i in range(total):
            st = cur.child(i).checkState(0)
            if st == Qt.CheckState.Checked:
                checked_count += 1
            elif st == Qt.CheckState.PartiallyChecked:
                partial_count += 1
        if checked_count == total and total > 0:
            cur.setCheckState(0, Qt.CheckState.Checked)
        elif checked_count == 0 and partial_count == 0:
            cur.setCheckState(0, Qt.CheckState.Unchecked)
        else:
            cur.setCheckState(0, Qt.CheckState.PartiallyChecked)
        cur = cur.parent()
