# coding:utf-8
"""Reproducible native Windows verification probe for M13 (P1-1).

Runs non-destructive checks under the real Windows Qt platform plugin and records
honest PASS / FAIL / BLOCKED statuses. Never fabricates visual, screen-reader,
or interactive Chinese IME results that require a human observer.
"""

import argparse
import ctypes
from ctypes import wintypes
import datetime
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _query_system_high_contrast() -> Dict[str, Any]:
    if sys.platform != "win32":
        return {"supported": False, "active": False}
    try:
        class HIGHCONTRASTW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("dwFlags", wintypes.DWORD),
                ("lpszDefaultScheme", wintypes.LPWSTR),
            ]

        hc = HIGHCONTRASTW()
        hc.cbSize = ctypes.sizeof(hc)
        SPI_GETHIGHCONTRAST = 0x0042
        ok = ctypes.windll.user32.SystemParametersInfoW(SPI_GETHIGHCONTRAST, hc.cbSize, ctypes.byref(hc), 0)
        HCF_HIGHCONTRASTON = 0x00000001
        return {
            "supported": True,
            "queryOk": bool(ok),
            "active": bool(hc.dwFlags & HCF_HIGHCONTRASTON),
            "flags": int(hc.dwFlags),
        }
    except Exception as exc:
        return {"supported": True, "queryOk": False, "error": str(exc)}


def _query_dwm_int_attr(hwnd: int, attr: int) -> Dict[str, Any]:
    if sys.platform != "win32" or not hwnd:
        return {"ok": False, "reason": "not-win32-or-null-hwnd"}
    try:
        val = ctypes.c_int(-1)
        fn = ctypes.windll.dwmapi.DwmGetWindowAttribute
        fn.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        fn.restype = ctypes.c_long
        hr = int(fn(wintypes.HWND(int(hwnd)), wintypes.DWORD(int(attr)), ctypes.byref(val), wintypes.DWORD(4)))
        return {"ok": hr == 0, "hresult": hr, "value": int(val.value)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _check_input_desktop() -> Dict[str, Any]:
    if sys.platform != "win32":
        return {"available": False, "reason": "not-win32"}
    try:
        user32 = ctypes.windll.user32
        hdesk = user32.OpenInputDesktop(0, False, 0x0100)
        if hdesk:
            user32.CloseDesktop(hdesk)
            return {"available": True}
        err = ctypes.GetLastError()
        return {"available": False, "winError": int(err), "reason": "OpenInputDesktop returned NULL"}
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def run_probe() -> Dict[str, Any]:
    # Ensure we test the real platform plugin unless caller explicitly forced one
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QApplication, QColorDialog, QWidget

    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.design_tokens import (
        MaterialMode,
        MotionToken,
        resetDesignTokens,
        setMaterialMode,
        setReducedMotion,
    )
    from qfluentwidgets.common.style_sheet import setTheme, setThemeColor
    from qfluentwidgets.common.theme_a11y import (
        apply_native_window_frame_theme,
        apply_window_material_effect,
        audit_theme_contrast,
        audit_widget_accessibility,
        detect_material_support,
        dpi_scale_snapshot,
        restore_window_material_effect,
    )
    from qfluentwidgets.components.theme_designer import (
        StateSpecimenPanel,
        ThemeDesignerWidget,
    )
    from qfluentwidgets.components.widgets.fluent_form import (
        FluentForm,
        FormFieldSpec,
        FormFieldType,
    )

    app = QApplication.instance() or QApplication([])
    platform_name = app.platformName().lower()

    def flush():
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()

    caps = detect_material_support()
    screens = [
        {
            "name": s.name(),
            "geometry": list(s.geometry().getRect()),
            "devicePixelRatio": round(float(s.devicePixelRatio()), 3),
            "logicalDpiX": round(float(s.logicalDotsPerInchX()), 1),
            "logicalDpiY": round(float(s.logicalDotsPerInchY()), 1),
            "physicalDpiX": round(float(s.physicalDotsPerInchX()), 1),
            "physicalDpiY": round(float(s.physicalDotsPerInchY()), 1),
        }
        for s in app.screens()
    ]

    report: Dict[str, Any] = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(),
        "environment": {
            "platform": platform_name,
            "sysPlatform": sys.platform,
            "windowsBuild": caps.windowsBuild,
            "supportsMica": caps.supportsMica,
            "supportsAcrylic": caps.supportsAcrylic,
            "systemHighContrast": _query_system_high_contrast(),
            "inputDesktop": _check_input_desktop(),
            "screens": screens,
        },
        "checks": {},
    }

    resetDesignTokens()
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    flush()

    # 1. Native title bar dark mode DWM sync
    if sys.platform == "win32" and platform_name == "windows":
        win = QWidget()
        win.setAttribute(Qt.WA_DontShowOnScreen, True)
        win.resize(400, 300)
        win.show()
        flush()
        hwnd = int(win.winId())
        dark_ok = apply_native_window_frame_theme(win, is_dark=True)
        dark_attr = _query_dwm_int_attr(hwnd, 20)
        light_ok = apply_native_window_frame_theme(win, is_dark=False)
        light_attr = _query_dwm_int_attr(hwnd, 20)

        # 2. Native material apply & restore (API + DWM attribute readback only; visual blur unverified)
        mat_results: List[Dict[str, Any]] = []
        for mode in (MaterialMode.MICA, MaterialMode.ACRYLIC, MaterialMode.HIGH_CONTRAST, MaterialMode.SOLID):
            res = apply_window_material_effect(win, mode, is_dark=False)
            bt = _query_dwm_int_attr(hwnd, 38)
            mat_results.append(
                {
                    "requested": res.requested.value,
                    "effective": res.effective.value,
                    "appliedToWindow": res.appliedToWindow,
                    "backend": res.backend,
                    "note": res.note,
                    "dwmBackdropType": bt,
                }
            )
        restore_res = restore_window_material_effect(win, MaterialMode.SOLID, is_dark=False)

        win.close()
        win.deleteLater()
        flush()

        report["checks"]["dwmTitleBarSync"] = {
            "status": "passed_api" if (dark_ok and light_ok) else "failed",
            "darkCallOk": dark_ok,
            "darkAttr20": dark_attr,
            "lightCallOk": light_ok,
            "lightAttr20": light_attr,
            "note": "API/DWM attribute check only; visual focus/unfocus appearance requires interactive desktop.",
        }
        report["checks"]["dwmMaterialBackdrop"] = {
            "status": "passed_api" if all(
                r["appliedToWindow"] for r in mat_results if r["requested"] in ("mica", "acrylic")
            ) else "failed",
            "results": mat_results,
            "restoreBackend": restore_res.backend,
            "visualVerification": "blocked_no_interactive_desktop_capture",
        }
    else:
        report["checks"]["dwmTitleBarSync"] = {"status": "blocked", "reason": f"platform={platform_name}"}
        report["checks"]["dwmMaterialBackdrop"] = {"status": "blocked", "reason": f"platform={platform_name}"}

    # 3. High-contrast contrast audit (token-level)
    setMaterialMode(MaterialMode.HIGH_CONTRAST)
    hc_light = [r for r in audit_theme_contrast(Theme.LIGHT) if not r.passed]
    hc_dark = [r for r in audit_theme_contrast(Theme.DARK) if not r.passed]
    setMaterialMode(MaterialMode.SOLID)
    report["checks"]["highContrastTokens"] = {
        "status": "passed" if (not hc_light and not hc_dark) else "failed",
        "lightFailures": [r.pairId for r in hc_light],
        "darkFailures": [r.pairId for r in hc_dark],
        "systemHighContrastToggle": "blocked_requires_manual_os_setting",
    }

    # 4. Multi-screen logical metrics snapshot (no live drag across physical monitors)
    probe_w = QWidget()
    probe_w.setAttribute(Qt.WA_DontShowOnScreen, True)
    probe_w.resize(200, 120)
    probe_w.show()
    flush()
    snap = dpi_scale_snapshot(probe_w)
    probe_w.close()
    probe_w.deleteLater()
    report["checks"]["dpiMetrics"] = {
        "status": "partial",
        "screenCount": len(screens),
        "primarySnapshot": {
            "dpr": snap.dpr,
            "logicalDpiX": snap.logicalDpiX,
            "logicalDpiY": snap.logicalDpiY,
            "lineHeightPx": snap.lineHeightPx,
            "elidedSample": snap.elidedSample,
        },
        "observedHardwareDprs": sorted({s["devicePixelRatio"] for s in screens}),
        "missingHardwareDprs": [
            d for d in (1.0, 1.25, 1.5, 2.0) if d not in {s["devicePixelRatio"] for s in screens}
        ],
        "crossMonitorLiveDrag": "blocked_requires_interactive_desktop",
    }

    # 5. Qt QAccessible bridge check for FluentForm error & StateSpecimenPanel
    form = FluentForm(
        [
            FormFieldSpec(
                key="device_id",
                label="设备编号",
                fieldType=FormFieldType.TEXT,
                required=True,
                value="",
            )
        ]
    )
    form.setAttribute(Qt.WA_DontShowOnScreen, True)
    form.show()
    flush()
    form_valid = form.validate()
    field_w = form.fieldWidget("device_id")
    iface = QAccessible.queryAccessibleInterface(field_w)
    acc_before = {
        "hasInterface": iface is not None,
        "name": iface.text(QAccessible.Name) if iface else field_w.accessibleName(),
        "description": iface.text(QAccessible.Description) if iface else field_w.accessibleDescription(),
    }
    form.setValue("device_id", "DEV-001")
    form.validateField("device_id")
    flush()
    acc_after = {
        "name": iface.text(QAccessible.Name) if iface else field_w.accessibleName(),
        "description": iface.text(QAccessible.Description) if iface else field_w.accessibleDescription(),
    }
    form.close()
    form.deleteLater()

    panel = StateSpecimenPanel(themeOverride=Theme.LIGHT)
    panel.setAttribute(Qt.WA_DontShowOnScreen, True)
    panel.resize(900, 820)
    panel.show()
    flush()
    a11y_warnings = [
        {"widget": i.widgetName, "class": i.widgetClass, "message": i.message}
        for i in audit_widget_accessibility(panel)
        if i.severity == "warning"
    ]
    panel.cleanup()
    panel.close()
    panel.deleteLater()

    report["checks"]["accessibilityBridge"] = {
        "status": "partial",
        "formInvalidAsExpected": not form_valid,
        "fluentFormErrorExposed": acc_before,
        "fluentFormCleared": acc_after,
        "specimenWarningCount": len(a11y_warnings),
        "narratorOrNvdaLiveSpeech": "blocked_requires_manual_screen_reader",
    }

    # 6. ThemeDesigner breakpoints, motion slider, reduced motion, IME flags & QColorDialog
    designer = ThemeDesignerWidget()
    designer.setAttribute(Qt.WA_DontShowOnScreen, True)
    designer.resize(760, 680)
    designer.show()
    flush()
    narrow_mode = designer._active_layout_tier
    designer.resize(960, 700)
    flush()
    medium_mode = designer._active_layout_tier
    designer.resize(1180, 740)
    flush()
    wide_mode = designer._active_layout_tier

    designer.specimenPanel.motionContextPreview.setToken(MotionToken.PAGE, baseMs=250, draftMs=250)
    setReducedMotion(True)
    flush()
    isolated_rm_dur = designer.specimenPanel.motionContextPreview.effectiveDuration()
    setReducedMotion(False)
    designer._set_reduced_motion(True)
    flush()
    designer_rm_dur = designer.specimenPanel.motionContextPreview.effectiveDuration()
    designer._set_reduced_motion(False)
    flush()

    ime_search = bool(designer.tokenSearch.testAttribute(Qt.WA_InputMethodEnabled))
    ime_hint = designer.tokenSearch.inputMethodHints().value

    color_dlg = QColorDialog(designer)
    color_dlg_created = color_dlg is not None
    color_dlg.close()
    color_dlg.deleteLater()

    designer.cleanup()
    designer.close()
    designer.deleteLater()
    resetDesignTokens()
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    flush()

    report["checks"]["designerResponsiveAndMotion"] = {
        "status": "partial",
        "layoutModes": {"760x680": narrow_mode, "960x700": medium_mode, "1180x740": wide_mode},
        "isolatedGlobalReducedMotionPageMs": isolated_rm_dur,
        "designerReducedMotionEffectivePageMs": designer_rm_dur,
        "tokenSearchImeEnabled": ime_search,
        "tokenSearchInputMethodHints": ime_hint,
        "colorDialogCreated": color_dlg_created,
        "manualDrawerSliderAndColorPicker": "blocked_requires_interactive_desktop",
        "chineseImeCandidateWindow": "blocked_requires_interactive_ime",
    }

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run M13 native Windows verification probe.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write JSON report",
    )
    args = parser.parse_args()
    report = run_probe()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote native verification report to {args.output}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
