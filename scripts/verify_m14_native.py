# coding:utf-8
"""Native Windows verification helper for M14 workspace boundaries.

Runs real Qt Windows platform checks without modifying user settings or files:
  1. Connected physical monitors, geometry, availableGeometry, and DPR
  2. ResponsiveWorkspace breakpoint transitions on native Windows platform
  3. Real floating QDockWidget cross-monitor placement, title bar bounds, and
     simulated secondary-monitor disconnect clamping back to primary screen
  4. Keyboard focus / accessibility metadata audit for Narrator/NVDA readiness

Usage:
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B scripts/verify_m14_native.py
"""
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from examples.workspace.m14_workspace_demo import WorkspaceDemoWindow
from qfluentwidgets.components.workspace import ScreenReference


def _pump(ms: int = 80):
    QApplication.processEvents()
    QTest.qWait(ms)
    QApplication.processEvents()


def _rect_dict(r: QRect) -> Dict[str, int]:
    return {"x": r.x(), "y": r.y(), "w": r.width(), "h": r.height()}


def _collect_screens() -> List[Dict[str, Any]]:
    primary = QGuiApplication.primaryScreen()
    out: List[Dict[str, Any]] = []
    for s in QGuiApplication.screens():
        out.append({
            "name": s.name(),
            "geometry": _rect_dict(s.geometry()),
            "availableGeometry": _rect_dict(s.availableGeometry()),
            "devicePixelRatio": float(s.devicePixelRatio()),
            "logicalDotsPerInch": float(s.logicalDotsPerInch()),
            "primary": s is primary,
        })
    return out


def _verify_a11y_metadata(win: WorkspaceDemoWindow) -> Dict[str, Any]:
    buttons = [
        win.responsiveWorkspace.openNavigationButton(),
        win.responsiveWorkspace.openDetailsButton(),
        win.responsiveWorkspace.navigationBackButton(),
        win.responsiveWorkspace.inspectorBackButton(),
        win.autoHideManager.stripButton("outline"),
    ]
    missing: List[str] = []
    checked: List[Dict[str, Any]] = []
    for btn in buttons:
        if btn is None:
            continue
        name = btn.accessibleName() or btn.text()
        has_strong_focus = bool(btn.focusPolicy() & Qt.FocusPolicy.TabFocus)
        checked.append({
            "objectName": btn.objectName(),
            "accessibleName": btn.accessibleName(),
            "text": btn.text(),
            "tabFocusable": has_strong_focus,
        })
        if not name or not has_strong_focus:
            missing.append(btn.objectName() or btn.text())
    return {
        "checkedCount": len(checked),
        "missing": missing,
        "controls": checked,
        "spokenScreenReaderVerified": False,
        "note": "仅校验 Qt 无障碍属性与 Tab 焦点策略；真实 Narrator/NVDA 语音播报顺序仍需人工开启读屏器验证。",
    }


def main() -> int:
    app = QApplication(sys.argv)
    platform = app.platformName()
    screens_info = _collect_screens()
    qt_screens = QGuiApplication.screens()
    primary = QGuiApplication.primaryScreen()
    secondaries = [s for s in qt_screens if s is not primary]

    report: Dict[str, Any] = {
        "platform": platform,
        "screens": screens_info,
        "responsiveCheck": {},
        "dualMonitorCheck": {},
        "accessibilityMetadata": {},
        "blockedManualChecks": [
            "真实物理拔插第二显示器（仅在双屏实机上完成跨屏移动与断开模拟夹回）",
            "125% 与 200% DPI（当前物理显示器实测为 150% 与 100%）",
            "人工鼠标拖拽 QDockWidget 跨屏停靠与标签合并手感",
            "真实读屏器（Narrator/NVDA）语音播报顺序",
        ],
    }

    win = WorkspaceDemoWindow()
    win.show()
    _pump(120)

    # 1. Responsive breakpoint check on real Windows platform
    win.resize(1280, 760)
    _pump(100)
    bp_wide = win.responsiveWorkspace.breakpoint().value
    win_wide_preset = win.responsiveWorkspace.expandedPreset()
    page_a = win.documentTabs.document("doc-a").widget
    page_a.filterEdit.setText("native:check")

    win.resize(860, 760)
    _pump(100)
    bp_med = win.responsiveWorkspace.breakpoint().value
    med_ins_vis = win.responsiveWorkspace.isInspectorVisible()

    win.resize(540, 760)
    _pump(100)
    bp_compact = win.responsiveWorkspace.breakpoint().value
    win.responsiveWorkspace.openDetails()
    _pump(80)
    in_details = win.responsiveWorkspace.compactPane().value
    win.responsiveWorkspace.closeDetails()
    _pump(80)
    back_pane = win.responsiveWorkspace.compactPane().value

    win.resize(1280, 760)
    _pump(100)
    bp_back_wide = win.responsiveWorkspace.breakpoint().value
    filter_kept = page_a.filterEdit.text() == "native:check"
    preset_intact = win.responsiveWorkspace.expandedPreset() == win_wide_preset

    report["responsiveCheck"] = {
        "wideBreakpoint": bp_wide,
        "mediumBreakpoint": bp_med,
        "mediumInspectorAutoCollapsed": not med_ins_vis,
        "compactBreakpoint": bp_compact,
        "compactDetailsPane": in_details,
        "compactReturnPane": back_pane,
        "restoredWideBreakpoint": bp_back_wide,
        "filterPreserved": filter_kept,
        "widePresetIntact": preset_intact,
        "mainWindowDpr": float(win.devicePixelRatio()),
    }

    # 2. Real dual-monitor floating dock check (when >= 2 monitors exist)
    if secondaries and primary is not None:
        sec = secondaries[0]
        sec_avail = sec.availableGeometry()
        pri_avail = primary.availableGeometry()

        win.move(pri_avail.x() + 40, pri_avail.y() + 40)
        _pump(100)
        main_pri_dpr = float(win.devicePixelRatio())

        dock = win.propsDock
        dock.setFloating(True)
        dock.resize(360, 420)
        target_x = sec_avail.x() + 80
        target_y = sec_avail.y() + 80
        dock.move(target_x, target_y)
        _pump(150)

        float_geom = dock.geometry()
        float_frame = dock.frameGeometry()
        float_screen = dock.screen().name() if dock.screen() is not None else ""
        float_dpr = float(dock.devicePixelRatio())
        titlebar_height = float_geom.y() - float_frame.y()

        # Move main window to secondary monitor and back to verify live DPR change
        win.move(sec_avail.x() + 120, sec_avail.y() + 60)
        _pump(150)
        main_sec_dpr = float(win.devicePixelRatio())
        win.move(pri_avail.x() + 40, pri_avail.y() + 40)
        _pump(150)
        main_return_dpr = float(win.devicePixelRatio())

        # Capture snapshot with floating dock on secondary, then simulate disconnect -> clamp to primary
        snap = win.workspaceManager.captureSnapshot("dual_native")
        pri_ref = ScreenReference(
            name=primary.name(),
            x=primary.geometry().x(),
            y=primary.geometry().y(),
            w=primary.geometry().width(),
            h=primary.geometry().height(),
            primary=True,
            devicePixelRatio=float(primary.devicePixelRatio()),
            availableRect=_rect_dict(pri_avail),
        )
        win.workspaceManager.setScreenProvider(lambda: [pri_ref])
        restore_report = win.workspaceManager.restoreSnapshot(snap)
        _pump(120)
        clamped_geom = dock.geometry()
        inside_primary = pri_avail.intersects(
            QRect(clamped_geom.x(), clamped_geom.y(), clamped_geom.width(), 32)
        )

        # Restore dock back to docked state
        dock.setFloating(False)
        win.workspaceManager.setScreenProvider(None)

        report["dualMonitorCheck"] = {
            "executed": True,
            "primaryScreen": primary.name(),
            "secondaryScreen": sec.name(),
            "mainDprOnPrimary": main_pri_dpr,
            "mainDprOnSecondary": main_sec_dpr,
            "mainDprAfterReturn": main_return_dpr,
            "floatingDockScreen": float_screen,
            "floatingDockDpr": float_dpr,
            "floatingDockGeometry": _rect_dict(float_geom),
            "floatingDockFrameGeometry": _rect_dict(float_frame),
            "observedTitleBarHeightPx": titlebar_height,
            "disconnectRestoreOk": restore_report.ok,
            "disconnectAdjustedWindows": restore_report.adjustedWindows,
            "clampedGeometry": _rect_dict(clamped_geom),
            "clampedTitleBarInsidePrimary": inside_primary,
        }
    else:
        report["dualMonitorCheck"] = {
            "executed": False,
            "reason": f"检测到 {len(qt_screens)} 台显示器，无法执行真实双屏跨屏验证。",
        }

    # 3. Accessibility metadata check
    report["accessibilityMetadata"] = _verify_a11y_metadata(win)

    win.responsiveWorkspace.dispose()
    win.close()
    _pump(50)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
