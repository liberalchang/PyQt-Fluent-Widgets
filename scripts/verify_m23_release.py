# coding:utf-8
"""Repeatable M23 release verification harness (Multi-DPI, IME, QAccessible, Maximize/Restore).

Works under both ``QT_QPA_PLATFORM=windows`` (using ``Qt.WA_DontShowOnScreen`` so
windows never steal focus) and ``QT_QPA_PLATFORM=offscreen``.

Every DPI scale runs in an isolated subprocess with ``QT_SCALE_FACTOR=<scale>``
and ``QT_ENABLE_HIGHDPI_SCALING=1`` because Qt fixes scale factors at
``QApplication`` creation time.

Usage:
    python -B scripts/verify_m23_release.py --platform auto --scales 1.0,1.25,1.5,2.0
    python -B scripts/verify_m23_release.py --platform windows --screenshots-dir out --output report.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


DEFAULT_SCALES = (1.0, 1.25, 1.5, 2.0)

UNTESTED_BOUNDARIES: Dict[str, str] = {
    "physical_mixed_dpi_drag": (
        "Not automated: requires 2+ physical displays with different OS DPI scales "
        "and manual mouse drag across monitors."
    ),
    "live_screen_reader_audio": (
        "not_automated_manual_required: Narrator / NVDA live speech output and reading "
        "order require manual verification."
    ),
    "linux_native_desktop_gui": (
        "Not automated on Windows host: requires Linux X11/Wayland native desktop run."
    ),
    "macos": (
        "Not automated on Windows host: requires macOS Cocoa native desktop run."
    ),
    "full_nuitka_inno_gui_install_uninstall": (
        "Not automated here: requires full Nuitka build plus Inno Setup GUI "
        "install/uninstall cycle on clean Windows."
    ),
}


def _resolve_platform(requested: str) -> str:
    req = (requested or "auto").strip().lower()
    if req in ("windows", "offscreen"):
        return req
    env_plat = os.environ.get("QT_QPA_PLATFORM", "").strip().lower()
    if env_plat:
        return env_plat
    return "windows" if sys.platform == "win32" else "offscreen"


def _parse_scales(raw: str) -> List[float]:
    scales: List[float] = []
    for part in (raw or "").split(","):
        text = part.strip()
        if not text:
            continue
        val = float(text)
        if val <= 0:
            raise ValueError(f"Scale must be positive, got {val!r}")
        scales.append(val)
    if not scales:
        raise ValueError("At least one scale factor must be provided.")
    return scales


def _ensure_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication(sys.argv[:1])


def _flush(rounds: int = 3) -> None:
    from PySide6.QtCore import QCoreApplication, QEvent

    app = _ensure_app()
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _prepare_offscreen_show(widget) -> None:
    from PySide6.QtCore import Qt

    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    widget.show()


def _rect_dict(rect) -> Dict[str, int]:
    return {
        "x": int(rect.x()),
        "y": int(rect.y()),
        "width": int(rect.width()),
        "height": int(rect.height()),
        "right": int(rect.right()),
    }


def _collect_screens() -> List[Dict[str, Any]]:
    from PySide6.QtGui import QGuiApplication

    primary = QGuiApplication.primaryScreen()
    out: List[Dict[str, Any]] = []
    for screen in QGuiApplication.screens():
        out.append(
            {
                "name": screen.name(),
                "geometry": _rect_dict(screen.geometry()),
                "availableGeometry": _rect_dict(screen.availableGeometry()),
                "logicalDotsPerInch": float(screen.logicalDotsPerInch()),
                "devicePixelRatio": float(screen.devicePixelRatio()),
                "primary": screen is primary,
            }
        )
    return out


def _pixmap_stats(widget, save_path: Optional[Path] = None) -> Dict[str, Any]:
    from PySide6.QtGui import QImage

    pix = widget.grab()
    is_null = pix.isNull()
    img = pix.toImage() if not is_null else QImage()
    non_blank = False
    unique_samples = 0

    if not is_null and not img.isNull() and img.width() > 0 and img.height() > 0:
        argb = img.convertToFormat(QImage.Format.Format_ARGB32)
        w = argb.width()
        h = argb.height()
        step_x = max(1, w // 40)
        step_y = max(1, h // 40)
        samples = set()
        for y in range(0, h, step_y):
            for x in range(0, w, step_x):
                samples.add(int(argb.pixel(x, y)))
                if len(samples) >= 3:
                    break
            if len(samples) >= 3:
                break
        unique_samples = len(samples)
        non_blank = unique_samples > 1

    saved = False
    if save_path is not None and not is_null:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        saved = bool(pix.save(str(save_path), "PNG"))

    return {
        "is_null": bool(is_null),
        "width": int(img.width()) if not img.isNull() else 0,
        "height": int(img.height()) if not img.isNull() else 0,
        "dpr": float(pix.devicePixelRatio()) if not is_null else 0.0,
        "non_blank": bool(non_blank),
        "unique_samples": int(unique_samples),
        "saved": bool(saved),
        "path": str(save_path) if save_path is not None else None,
    }


def _build_release_controls(parent):
    from PySide6.QtCore import QDate, Qt
    from qfluentwidgets.components.widgets.feedback_notification import Pager
    from qfluentwidgets.components.widgets.feedback_progress import ProgressPushButton
    from qfluentwidgets.components.widgets.inputs_combos import MultiSelectionComboBox
    from qfluentwidgets.components.widgets.inputs_editors import PinBox
    from qfluentwidgets.components.widgets.inputs_selection import RangeSlider
    from qfluentwidgets.components.widgets.inputs_shortcuts import ShortcutPicker
    from qfluentwidgets.components.widgets.media_calendar_pickers import ProCalendarPicker
    from qfluentwidgets.components.widgets.media_drop_widgets import DropSingleFileWidget
    from qfluentwidgets.components.widgets.views_tabs import RoundTabBar

    combo = MultiSelectionComboBox(parent)
    combo.setPlaceholderText("Select tags")
    combo.addItems(["Release", "Windows", "DPI", "A11y", "IME"])
    combo.setIndexSelected(0, True)
    combo.setIndexSelected(2, True)

    slider = RangeSlider(Qt.Orientation.Horizontal, parent)
    slider.setRange(0, 100)
    slider.setMinimumSpan(10)
    slider.setValues(20, 80)

    pin = PinBox(length=6, numericOnly=True, masked=True, parent=parent)
    pin.setText("123456")

    calendar = ProCalendarPicker(parent)
    calendar.setDate(QDate(2026, 12, 29))

    pager = Pager(
        100,
        parent=parent,
        showFirstLast=True,
        showTotalText=False,
        showJumpInput=False,
    )
    pager.setCurrentPage(46)

    tab_bar = RoundTabBar(parent)
    tab_bar.addTab("overview", "Overview")
    tab_bar.addTab("layout", "Layout")
    tab_bar.addTab("verify", "Verify")

    drop_widget = DropSingleFileWidget(parent)

    shortcut = ShortcutPicker("Ctrl+Shift+K", parent)

    progress_btn = ProgressPushButton("Publishing", parent, useAni=False)
    progress_btn.setValue(65)

    return {
        "MultiSelectionComboBox": combo,
        "RangeSlider": slider,
        "PinBox": pin,
        "ProCalendarPicker": calendar,
        "Pager": pager,
        "RoundTabBar": tab_bar,
        "DropSingleFileWidget": drop_widget,
        "ShortcutPicker": shortcut,
        "ProgressPushButton": progress_btn,
    }


def _check_surface_geometry(host, controls: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    host_w = int(host.width())
    host_h = int(host.height())
    metrics: Dict[str, Any] = {}
    errors: List[str] = []

    for name, widget in controls.items():
        geom = widget.geometry()
        valid_size = geom.width() > 0 and geom.height() > 0
        # Widget right edge mapped into host coordinates
        top_left = widget.mapTo(host, widget.rect().topLeft())
        right_edge = int(top_left.x() + geom.width())
        bottom_edge = int(top_left.y() + geom.height())
        no_h_overflow = right_edge <= host_w
        no_v_overflow = bottom_edge <= host_h

        metrics[name] = {
            "x": int(top_left.x()),
            "y": int(top_left.y()),
            "width": int(geom.width()),
            "height": int(geom.height()),
            "right": right_edge,
            "bottom": bottom_edge,
            "valid_size": bool(valid_size),
            "no_horizontal_overflow": bool(no_h_overflow),
            "no_vertical_overflow": bool(no_v_overflow),
        }
        if not valid_size:
            errors.append(f"{name} collapsed: {geom.width()}x{geom.height()}")
        if not no_h_overflow:
            errors.append(f"{name} horizontal overflow: right={right_edge} > host_w={host_w}")

    return metrics, errors


def _smoke_m22_pages() -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    errors: List[str] = []

    # FilterBatchEditPage
    try:
        from examples.app_workflows.filter_batch_edit_app import FilterBatchEditPage

        page = FilterBatchEditPage(totalRows=200, pageSize=50, autoFetch=False)
        try:
            page.resize(960, 680)
            _prepare_offscreen_show(page)
            _flush()
            results["FilterBatchEditPage"] = {
                "ok": page.width() > 0 and page.height() > 0,
                "size": [int(page.width()), int(page.height())],
            }
        finally:
            if hasattr(page, "dispose"):
                page.dispose()
            page.close()
            page.deleteLater()
            _flush()
    except Exception as exc:
        errors.append(f"FilterBatchEditPage: {type(exc).__name__}: {exc}")
        results["FilterBatchEditPage"] = {"ok": False, "error": str(exc)}

    # DropImportPipelinePage
    try:
        from examples.app_workflows.drop_import_pipeline_app import DropImportPipelinePage

        page = DropImportPipelinePage()
        try:
            page.resize(960, 680)
            _prepare_offscreen_show(page)
            _flush()
            results["DropImportPipelinePage"] = {
                "ok": page.width() > 0 and page.height() > 0,
                "size": [int(page.width()), int(page.height())],
            }
        finally:
            if hasattr(page, "shutdown"):
                page.shutdown()
            page.close()
            page.deleteLater()
            _flush()
    except Exception as exc:
        errors.append(f"DropImportPipelinePage: {type(exc).__name__}: {exc}")
        results["DropImportPipelinePage"] = {"ok": False, "error": str(exc)}

    return {"ok": len(errors) == 0, "pages": results, "errors": errors}


def _smoke_gallery_window() -> Dict[str, Any]:
    try:
        from examples.liber_gallery.gallery_window import LiberGalleryWindow

        win = LiberGalleryWindow()
        try:
            win.resize(1200, 760)
            _prepare_offscreen_show(win)
            _flush(4)
            ok = win.width() > 0 and win.height() > 0
            return {
                "ok": bool(ok),
                "size": [int(win.width()), int(win.height())],
                "dpr": float(win.devicePixelRatioF()),
            }
        finally:
            if hasattr(win, "cleanup"):
                win.cleanup()
            win.close()
            win.deleteLater()
            _flush(4)
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def run_dpi_worker(scale: float, screenshots_dir: Optional[str]) -> Dict[str, Any]:
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    app = _ensure_app()
    pct = int(round(scale * 100))
    ss_dir = Path(screenshots_dir) if screenshots_dir else None
    errors: List[str] = []

    screens = _collect_screens()
    primary_dpr = next((s["devicePixelRatio"] for s in screens if s["primary"]), 1.0)

    # Standard surface (960x680)
    std_host = QWidget()
    std_host.setObjectName("m23StandardHost")
    std_layout = QVBoxLayout(std_host)
    std_layout.setContentsMargins(16, 16, 16, 16)
    std_layout.setSpacing(10)
    std_controls = _build_release_controls(std_host)
    for w in std_controls.values():
        std_layout.addWidget(w)
    std_host.resize(960, 680)
    _prepare_offscreen_show(std_host)
    _flush(4)

    actual_dpr = float(std_host.devicePixelRatioF())
    std_metrics, std_errors = _check_surface_geometry(std_host, std_controls)
    std_png = (ss_dir / f"dpi_{pct}_standard.png") if ss_dir is not None else None
    std_img = _pixmap_stats(std_host, save_path=std_png)
    errors.extend([f"standard: {e}" for e in std_errors])
    if std_img["is_null"] or not std_img["non_blank"]:
        errors.append(f"standard grab blank or null: {std_img}")
    if std_png is not None and not std_img["saved"]:
        errors.append(f"failed to save screenshot: {std_png}")

    std_host.close()
    std_host.deleteLater()
    _flush()

    # Narrow surface (320x560)
    narrow_host = QWidget()
    narrow_host.setObjectName("m23NarrowHost")
    narrow_layout = QVBoxLayout(narrow_host)
    narrow_layout.setContentsMargins(12, 12, 12, 12)
    narrow_layout.setSpacing(8)
    narrow_controls = _build_release_controls(narrow_host)
    for w in narrow_controls.values():
        narrow_layout.addWidget(w)
    narrow_host.resize(320, 560)
    _prepare_offscreen_show(narrow_host)
    _flush(4)

    narrow_metrics, narrow_errors = _check_surface_geometry(narrow_host, narrow_controls)
    narrow_png = (ss_dir / f"dpi_{pct}_narrow.png") if ss_dir is not None else None
    narrow_img = _pixmap_stats(narrow_host, save_path=narrow_png)
    errors.extend([f"narrow: {e}" for e in narrow_errors])
    if narrow_img["is_null"] or not narrow_img["non_blank"]:
        errors.append(f"narrow grab blank or null: {narrow_img}")
    if narrow_png is not None and not narrow_img["saved"]:
        errors.append(f"failed to save screenshot: {narrow_png}")

    pager_narrow = narrow_metrics.get("Pager", {})
    if pager_narrow and pager_narrow.get("right", 9999) > 320:
        errors.append(f"narrow Pager(100) page 46 overflow: right={pager_narrow.get('right')} > 320")

    narrow_host.close()
    narrow_host.deleteLater()
    _flush()

    if actual_dpr <= 0:
        errors.append(f"invalid actual_dpr: {actual_dpr}")

    m22_smoke = _smoke_m22_pages()
    if not m22_smoke["ok"]:
        errors.extend([f"m22_smoke: {e}" for e in m22_smoke["errors"]])

    gallery_smoke: Optional[Dict[str, Any]] = None
    if abs(scale - 1.0) < 1e-6:
        gallery_smoke = _smoke_gallery_window()
        if not gallery_smoke["ok"]:
            errors.append(f"gallery_smoke: {gallery_smoke.get('error', 'failed')}")

    return {
        "ok": len(errors) == 0,
        "platform": app.platformName(),
        "requested_scale": float(scale),
        "actual_dpr": actual_dpr,
        "primary_screen_dpr": float(primary_dpr),
        "qt_scale_factor_env": os.environ.get("QT_SCALE_FACTOR"),
        "qt_enable_highdpi_scaling_env": os.environ.get("QT_ENABLE_HIGHDPI_SCALING"),
        "screens": screens,
        "standard": {
            "host_size": [960, 680],
            "controls": std_metrics,
            "image": std_img,
        },
        "narrow": {
            "host_size": [320, 560],
            "controls": narrow_metrics,
            "image": narrow_img,
        },
        "m22_smoke": m22_smoke,
        "gallery_smoke": gallery_smoke,
        "errors": errors,
    }


def _send_ime_composition(widget, preedit: str, commit: str) -> None:
    from PySide6.QtGui import QInputMethodEvent
    from PySide6.QtWidgets import QApplication

    widget.setFocus()
    _flush(2)
    pre_event = QInputMethodEvent(preedit, [])
    QApplication.sendEvent(widget, pre_event)
    _flush(2)
    commit_event = QInputMethodEvent()
    commit_event.setCommitString(commit)
    QApplication.sendEvent(widget, commit_event)
    _flush(2)


def run_ime_checks() -> Dict[str, Any]:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QAccessible
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget
    from qfluentwidgets.components.widgets.inputs_editors import (
        CodeEdit,
        PinBox,
        TokenLineEdit,
    )
    from qfluentwidgets.components.widgets.line_edit import LineEdit, SearchLineEdit

    host = QWidget()
    layout = QVBoxLayout(host)
    line_edit = LineEdit(host)
    search_edit = SearchLineEdit(host)
    token_edit = TokenLineEdit(host)
    code_edit = CodeEdit(host)
    pin_box = PinBox(length=4, numericOnly=True, masked=True, parent=host)

    for w in (line_edit, search_edit, token_edit, code_edit, pin_box):
        layout.addWidget(w)

    host.resize(420, 380)
    _prepare_offscreen_show(host)
    _flush(3)

    checks: Dict[str, Any] = {}
    errors: List[str] = []

    try:
        # 1. LineEdit
        _send_ime_composition(line_edit, "zhongwen", "中文发布验证")
        le_text = line_edit.text()
        le_ok = "中文发布验证" in le_text and "zhongwen" not in le_text
        checks["LineEdit"] = {"ok": le_ok, "text": le_text}
        if not le_ok:
            errors.append(f"LineEdit IME failed: {le_text!r}")

        # 2. SearchLineEdit
        _send_ime_composition(search_edit, "shaixuan", "筛选条件")
        se_text = search_edit.text()
        se_ok = se_text == "筛选条件"
        checks["SearchLineEdit"] = {"ok": se_ok, "text": se_text}
        if not se_ok:
            errors.append(f"SearchLineEdit IME failed: {se_text!r}")

        # 3. TokenLineEdit (inline editor receives IME, Return commits token)
        _send_ime_composition(token_edit.lineEdit, "biaoqian", "发布标签")
        inline_text = token_edit.lineEdit.text()
        QTest.keyClick(token_edit.lineEdit, Qt.Key.Key_Return)
        _flush(2)
        tokens = token_edit.tokens()
        te_ok = "发布标签" in tokens
        checks["TokenLineEdit"] = {
            "ok": te_ok,
            "inline_text_before_commit": inline_text,
            "tokens": tokens,
        }
        if not te_ok:
            errors.append(
                f"TokenLineEdit IME failed: inline={inline_text!r}, tokens={tokens!r}"
            )

        # 4. CodeEdit
        _send_ime_composition(code_edit, "zhushi", "中文注释")
        ce_text = code_edit.toPlainText()
        ce_ok = "中文注释" in ce_text and "zhushi" not in ce_text
        checks["CodeEdit"] = {"ok": ce_ok, "text": ce_text}
        if not ce_ok:
            errors.append(f"CodeEdit IME failed: {ce_text!r}")

        # 5. PinBox (focused digit cell IME commit + masked privacy)
        cells = pin_box.cells()
        _send_ime_composition(cells[0], "5", "5")
        pin_text = pin_box.text()
        echo_masked = cells[0].echoMode() == QLineEdit.EchoMode.Password
        iface = QAccessible.queryAccessibleInterface(cells[0])
        val_text = iface.text(QAccessible.Text.Value) if iface is not None else ""
        a11y_masked = ("5" not in val_text) and (
            bool(iface.state().passwordEdit) if iface is not None else False
        )
        pin_ok = pin_text == "5" and echo_masked and a11y_masked and pin_box.isMasked()
        checks["PinBox"] = {
            "ok": pin_ok,
            "text": pin_text,
            "masked": bool(pin_box.isMasked()),
            "echo_mode_password": bool(echo_masked),
            "accessible_value_masked": bool(a11y_masked),
            "note": (
                "_PinCell sets maxLength=1 and uses QLineEdit IME handling; "
                "single-digit IME commit updates cell cleanly without leaking masked digit."
            ),
        }
        if not pin_ok:
            errors.append(
                f"PinBox IME/privacy failed: text={pin_text!r}, "
                f"echo_masked={echo_masked}, a11y_masked={a11y_masked}, val={val_text!r}"
            )
    finally:
        host.close()
        host.deleteLater()
        _flush(3)

    return {"ok": len(errors) == 0, "controls": checks, "errors": errors}


def run_a11y_checks() -> Dict[str, Any]:
    from PySide6.QtCore import QDate, QLocale, Qt
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from qfluentwidgets.components.widgets.feedback_notification import Pager
    from qfluentwidgets.components.widgets.inputs_editors import PinBox
    from qfluentwidgets.components.widgets.inputs_selection import RangeSlider
    from qfluentwidgets.components.widgets.media_calendar_pickers import ProCalendarPicker
    from qfluentwidgets.components.widgets.media_drop_widgets import DropSingleFileWidget
    from qfluentwidgets.components.widgets.views_tabs import RoundTabBar

    orig_locale = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))

    host = QWidget()
    layout = QVBoxLayout(host)
    slider = RangeSlider(Qt.Orientation.Horizontal, host)
    slider.setRange(0, 100)
    slider.setMinimumSpan(10)
    slider.setValues(20, 80)

    pin = PinBox(length=4, numericOnly=True, masked=True, parent=host)
    pin.setText("9482")

    pager = Pager(100, parent=host)
    pager.setCurrentPage(46)

    tab_bar = RoundTabBar(host)
    tab_overview = tab_bar.addTab("overview", "Overview")
    tab_settings = tab_bar.addTab("settings", "Settings")

    drop_widget = DropSingleFileWidget(host)
    calendar = ProCalendarPicker(host)
    calendar.setDate(QDate(2026, 12, 29))

    for w in (slider, pin, pager, tab_bar, drop_widget, calendar):
        layout.addWidget(w)

    host.resize(480, 420)
    _prepare_offscreen_show(host)
    _flush(3)

    checks: Dict[str, Any] = {}
    errors: List[str] = []

    try:
        # 1. RangeSlider: 2 child Slider interfaces with valueInterface()
        slider_iface = QAccessible.queryAccessibleInterface(slider)
        child_sliders = []
        if slider_iface is not None:
            for i in range(slider_iface.childCount()):
                child = slider_iface.child(i)
                if child is not None and child.role() == QAccessible.Role.Slider:
                    child_sliders.append(child)
        slider_ok = len(child_sliders) == 2
        slider_details: Dict[str, Any] = {"child_slider_count": len(child_sliders)}
        if slider_ok:
            low_vi = child_sliders[0].valueInterface()
            high_vi = child_sliders[1].valueInterface()
            if low_vi is None or high_vi is None:
                slider_ok = False
                errors.append("RangeSlider child slider missing valueInterface()")
            else:
                low_before = (low_vi.currentValue(), low_vi.minimumValue(), low_vi.maximumValue())
                high_before = (high_vi.currentValue(), high_vi.minimumValue(), high_vi.maximumValue())
                low_vi.setCurrentValue(35)
                high_vi.setCurrentValue(90)
                _flush(2)
                slider_ok = (
                    low_before == (20, 0, 70)
                    and high_before == (80, 30, 100)
                    and low_vi.currentValue() == 35
                    and high_vi.currentValue() == 90
                    and slider.values() == (35, 90)
                )
                slider_details.update(
                    {
                        "low_before": list(low_before),
                        "high_before": list(high_before),
                        "after_values": list(slider.values()),
                    }
                )
        checks["RangeSlider"] = {"ok": slider_ok, **slider_details}
        if not slider_ok:
            errors.append(f"RangeSlider QAccessible check failed: {slider_details}")

        # 2. PinBox: cell accessible names with index/position + masked privacy
        pin_cells = pin.cells()
        cell_names = []
        cell_leaks = []
        cell_pwd_states = []
        for idx, cell in enumerate(pin_cells):
            iface = QAccessible.queryAccessibleInterface(cell)
            name = iface.text(QAccessible.Text.Name) if iface is not None else cell.accessibleName()
            val = iface.text(QAccessible.Text.Value) if iface is not None else ""
            pwd_flag = bool(iface.state().passwordEdit) if iface is not None else False
            digit = "9482"[idx]
            cell_names.append(name)
            cell_pwd_states.append(pwd_flag)
            if digit in val or "9482" in name or digit in name.split("of")[0]:
                cell_leaks.append({"index": idx, "name": name, "value": val})
        pin_names_ok = all(
            bool(n.strip()) and str(i + 1) in n for i, n in enumerate(cell_names)
        )
        pin_ok = pin_names_ok and all(cell_pwd_states) and not cell_leaks
        checks["PinBox"] = {
            "ok": pin_ok,
            "cell_names": cell_names,
            "password_states": cell_pwd_states,
            "leaks": cell_leaks,
        }
        if not pin_ok:
            errors.append(f"PinBox QAccessible check failed: {checks['PinBox']}")

        # 3. Pager: descriptive prev/next accessible names
        prev_iface = QAccessible.queryAccessibleInterface(pager.prevButton)
        next_iface = QAccessible.queryAccessibleInterface(pager.nextButton)
        prev_name = prev_iface.text(QAccessible.Text.Name) if prev_iface else pager.prevButton.accessibleName()
        next_name = next_iface.text(QAccessible.Text.Name) if next_iface else pager.nextButton.accessibleName()
        pager_ok = (
            bool(prev_name.strip())
            and prev_name.strip() not in ("‹", "<")
            and len(prev_name.strip()) > 1
            and bool(next_name.strip())
            and next_name.strip() not in ("›", ">")
            and len(next_name.strip()) > 1
        )
        checks["Pager"] = {"ok": pager_ok, "prev_name": prev_name, "next_name": next_name}
        if not pager_ok:
            errors.append(f"Pager QAccessible check failed: prev={prev_name!r}, next={next_name!r}")

        # 4. RoundTabBar: tab accessible names synced with tab text
        tab_results = []
        tab_ok = True
        for item, expected in ((tab_overview, "Overview"), (tab_settings, "Settings")):
            iface = QAccessible.queryAccessibleInterface(item)
            name = iface.text(QAccessible.Text.Name) if iface is not None else item.accessibleName()
            matched = name == expected and item.accessibleName() == expected
            tab_ok = tab_ok and matched
            tab_results.append({"expected": expected, "accessible_name": name, "matched": matched})
        checks["RoundTabBar"] = {"ok": tab_ok, "tabs": tab_results}
        if not tab_ok:
            errors.append(f"RoundTabBar QAccessible check failed: {tab_results}")

        # 5. DropSingleFileWidget & ProCalendarPicker
        for label, widget in (
            ("DropSingleFileWidget", drop_widget),
            ("ProCalendarPicker", calendar),
        ):
            iface = QAccessible.queryAccessibleInterface(widget)
            name = iface.text(QAccessible.Text.Name) if iface is not None else ""
            raw_name = widget.accessibleName()
            ok = bool(raw_name.strip()) and bool(name.strip())
            checks[label] = {
                "ok": ok,
                "accessible_name": raw_name,
                "qaccessible_name": name,
            }
            if not ok:
                errors.append(f"{label} QAccessible name empty: raw={raw_name!r}, qacc={name!r}")
    finally:
        host.close()
        host.deleteLater()
        QLocale.setDefault(orig_locale)
        _flush(3)

    return {
        "ok": len(errors) == 0,
        "live_screen_reader_audio": "not_automated_manual_required",
        "controls": checks,
        "errors": errors,
    }


def _make_win11_env():
    from qfluentwidgets.common.material_policy import MaterialEnvironment, SystemConstraints

    return MaterialEnvironment(
        platform="win32",
        qpaPlatform="windows",
        isOffscreen=False,
        windowsBuild=26300,
        supportsDwmSystemBackdrop=True,
        supportsLegacyMica=True,
        supportsLegacyAcrylic=True,
        allowLegacyCompat=False,
        constraints=SystemConstraints(
            highContrast=False,
            transparencyEnabled=True,
            transparencyVerified=True,
            powerSaver=False,
            powerSaverVerified=True,
        ),
    )


def _make_recording_applier(calls: List[Tuple[int, str, bool]]):
    from qfluentwidgets.window.platform.backdrop import (
        EXPECTED_DWM_BACKDROP_READBACK,
        BackdropResult,
    )

    def _apply(hwnd, mode, *, dark=False):
        calls.append((int(hwnd), str(mode), bool(dark)))
        return BackdropResult(
            accepted=True,
            backend="dwm" if mode != "solid" else "solid",
            readback=EXPECTED_DWM_BACKDROP_READBACK.get(mode),
            reason="",
            code=0,
        )

    return _apply


def run_maximize_restore_checks() -> Dict[str, Any]:
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets import FluentWidget, FluentWindow
    from qfluentwidgets.common.design_tokens import MaterialMode
    from qfluentwidgets.window.material_controller import WindowMaterialController

    results: Dict[str, Any] = {}
    errors: List[str] = []

    for cls_name, cls in (("FluentWidget", FluentWidget), ("FluentWindow", FluentWindow)):
        calls: List[Tuple[int, str, bool]] = []
        win = cls()
        try:
            ctrl = win.materialController()
            if not isinstance(ctrl, WindowMaterialController):
                raise TypeError(f"{cls_name}.materialController() returned {type(ctrl)}")

            # Phase A: default unmocked native/offscreen transition smoke
            win.resize(800, 560)
            _prepare_offscreen_show(win)
            _flush(3)
            win.showMaximized()
            QApplication.sendEvent(win, QEvent(QEvent.Type.WindowStateChange))
            _flush(3)
            win.showNormal()
            QApplication.sendEvent(win, QEvent(QEvent.Type.WindowStateChange))
            _flush(3)
            unmocked_geom = _rect_dict(win.geometry())
            unmocked_ok = unmocked_geom["width"] > 0 and unmocked_geom["height"] > 0

            # Phase B: deterministic WindowMaterialController Mica/Acrylic reapply
            ctrl.set_environment_provider(_make_win11_env)
            ctrl.set_backdrop_applier(_make_recording_applier(calls))

            win.setMicaEffectEnabled(True)
            _flush(3)
            init_res = win.materialResult()

            calls_before_max = len(calls)
            win.showMaximized()
            QApplication.sendEvent(win, QEvent(QEvent.Type.WindowStateChange))
            _flush(3)
            max_res = ctrl.refresh(force=True)
            _flush(2)
            calls_after_max = len(calls)

            calls_before_restore = len(calls)
            win.showNormal()
            QApplication.sendEvent(win, QEvent(QEvent.Type.WindowStateChange))
            _flush(3)
            restore_res = ctrl.refresh(force=True)
            _flush(2)
            calls_after_restore = len(calls)
            restored_geom = _rect_dict(win.geometry())

            # Clean solid fallback
            win.setMicaEffectEnabled(False)
            _flush(2)
            solid_res = win.materialResult()

            ok = (
                unmocked_ok
                and init_res.effective == MaterialMode.MICA
                and init_res.appliedToWindow
                and max_res.effective == MaterialMode.MICA
                and max_res.appliedToWindow
                and calls_after_max > calls_before_max
                and restore_res.effective == MaterialMode.MICA
                and restore_res.appliedToWindow
                and calls_after_restore > calls_before_restore
                and restored_geom["width"] > 0
                and restored_geom["height"] > 0
                and solid_res.effective == MaterialMode.SOLID
                and not solid_res.appliedToWindow
            )
            results[cls_name] = {
                "ok": bool(ok),
                "unmocked_geometry_after_restore": unmocked_geom,
                "restored_geometry": restored_geom,
                "mica_init_effective": init_res.effective.value,
                "mica_max_effective": max_res.effective.value,
                "mica_restore_effective": restore_res.effective.value,
                "solid_effective": solid_res.effective.value,
                "applier_call_count": len(calls),
            }
            if not ok:
                errors.append(f"{cls_name} maximize/restore check failed: {results[cls_name]}")
        except Exception as exc:
            msg = f"{cls_name}: {type(exc).__name__}: {exc}"
            errors.append(msg)
            results[cls_name] = {"ok": False, "error": msg}
        finally:
            win.close()
            win.deleteLater()
            _flush(4)

    return {"ok": len(errors) == 0, "windows": results, "errors": errors}


def run_interactive_worker() -> Dict[str, Any]:
    app = _ensure_app()
    ime = run_ime_checks()
    a11y = run_a11y_checks()
    max_restore = run_maximize_restore_checks()
    ok = bool(ime["ok"] and a11y["ok"] and max_restore["ok"])
    return {
        "ok": ok,
        "platform": app.platformName(),
        "ime": ime,
        "accessibility": a11y,
        "maximize_restore": max_restore,
    }


def _run_worker_subprocess(
    worker_args: List[str],
    platform: str,
    scale: Optional[float] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    fd, tmp_path = tempfile.mkstemp(prefix="m23_worker_", suffix=".json")
    os.close(fd)
    try:
        cmd = [
            sys.executable,
            "-B",
            "-X",
            "faulthandler",
            str(Path(__file__).resolve()),
            "--platform",
            platform,
            "--worker-output",
            tmp_path,
            *worker_args,
        ]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["QT_QPA_PLATFORM"] = platform
        env["QT_ENABLE_HIGHDPI_SCALING"] = "1"
        if scale is not None:
            env["QT_SCALE_FACTOR"] = str(scale)
        else:
            env.pop("QT_SCALE_FACTOR", None)

        existing_pp = env.get("PYTHONPATH", "")
        repo_str = str(REPO_ROOT)
        if repo_str not in existing_pp.split(os.pathsep):
            env["PYTHONPATH"] = (
                f"{repo_str}{os.pathsep}{existing_pp}" if existing_pp else repo_str
            )

        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        raw = Path(tmp_path).read_text(encoding="utf-8") if Path(tmp_path).exists() else ""
        if raw.strip():
            payload = json.loads(raw)
        else:
            payload = {
                "ok": False,
                "errors": [
                    f"Worker produced empty output (exit={proc.returncode}): "
                    f"stderr={proc.stderr.strip()[:500]!r}"
                ],
            }
        payload["exit_code"] = proc.returncode
        if proc.returncode != 0:
            payload["ok"] = False
            if proc.stderr.strip():
                payload.setdefault("stderr_tail", proc.stderr.strip()[-1000:])
        return payload
    finally:
        try:
            Path(tmp_path).unlink(missing_ok=True)
        except OSError:
            pass


def _print_summary(report: Dict[str, Any]) -> None:
    print(f"M23 Release Verification | platform={report['platform']} | ok={report['ok']}")
    for entry in report.get("dpi", []):
        status = "PASS" if entry.get("ok") else "FAIL"
        req = entry.get("requested_scale")
        dpr = entry.get("actual_dpr")
        std_img = entry.get("standard", {}).get("image", {})
        nar_img = entry.get("narrow", {}).get("image", {})
        print(
            f"  [DPI {int(round(req * 100)):3d}%] {status} "
            f"(requested={req}, actual_dpr={dpr}, "
            f"std={std_img.get('width')}x{std_img.get('height')}, "
            f"narrow={nar_img.get('width')}x{nar_img.get('height')})"
        )
        if entry.get("errors"):
            for err in entry["errors"]:
                print(f"      - {err}")
    for section in ("ime", "accessibility", "maximize_restore"):
        sec = report.get(section, {})
        status = "PASS" if sec.get("ok") else "FAIL"
        print(f"  [{section}] {status}")
        for err in sec.get("errors", []):
            print(f"      - {err}")
    print(f"  [untested_boundaries] {', '.join(report.get('untested_boundaries', {}).keys())}")
    print(f"  elapsed={report.get('elapsed_seconds', 0):.2f}s")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="M23 Windows Real-Machine Release Verification Harness"
    )
    parser.add_argument(
        "--platform",
        choices=("windows", "offscreen", "auto"),
        default="auto",
        help="Qt QPA platform to use (default: auto).",
    )
    parser.add_argument(
        "--scales",
        default=",".join(str(s) for s in DEFAULT_SCALES),
        help="Comma-separated DPI scale factors (default: 1.0,1.25,1.5,2.0).",
    )
    parser.add_argument(
        "--screenshots-dir",
        default=None,
        help="Optional directory to save rendered PNG screenshots per DPI scale.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional JSON report output file path.",
    )
    parser.add_argument(
        "--worker-mode",
        choices=("dpi", "interactive"),
        default=None,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--worker-output",
        default=None,
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)
    platform = _resolve_platform(args.platform)

    # Internal isolated worker mode
    if args.worker_mode is not None:
        os.environ["QT_QPA_PLATFORM"] = platform
        if args.worker_mode == "dpi":
            result = run_dpi_worker(args.scale, args.screenshots_dir)
        else:
            result = run_interactive_worker()
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.worker_output:
            Path(args.worker_output).write_text(text, encoding="utf-8")
        else:
            print(text)
        return 0 if result.get("ok") else 1

    # Orchestrator mode
    started = time.perf_counter()
    scales = _parse_scales(args.scales)
    dpi_results: List[Dict[str, Any]] = []

    for scale in scales:
        worker_args = ["--worker-mode", "dpi", "--scale", str(scale)]
        if args.screenshots_dir:
            worker_args.extend(["--screenshots-dir", str(Path(args.screenshots_dir).resolve())])
        res = _run_worker_subprocess(worker_args, platform=platform, scale=scale)
        dpi_results.append(res)

    interactive = _run_worker_subprocess(
        ["--worker-mode", "interactive"], platform=platform, scale=None
    )

    overall_ok = (
        all(entry.get("ok") for entry in dpi_results)
        and bool(interactive.get("ok"))
    )
    report: Dict[str, Any] = {
        "ok": overall_ok,
        "platform": platform,
        "requested_scales": scales,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "dpi": dpi_results,
        "ime": interactive.get("ime", {"ok": False, "errors": ["missing ime section"]}),
        "accessibility": interactive.get(
            "accessibility", {"ok": False, "errors": ["missing accessibility section"]}
        ),
        "maximize_restore": interactive.get(
            "maximize_restore",
            {"ok": False, "errors": ["missing maximize_restore section"]},
        ),
        "untested_boundaries": UNTESTED_BOUNDARIES,
    }

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    _print_summary(report)
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
