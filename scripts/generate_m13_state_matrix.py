# coding:utf-8
"""Reproducible generator for the M13 24-combination state matrix archive.

Matrix: 2 themes (light, dark) x 3 densities (compact, standard, comfortable)
        x 4 logical DPR scales (100%, 125%, 150%, 200%).

Note: Under QT_QPA_PLATFORM=offscreen this validates logical rendering via
QImage.setDevicePixelRatio(), NOT physical Windows multi-monitor DPI scaling.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def generate_state_matrix(
    output_dir: Path,
    *,
    logical_width: int = 900,
    logical_height: int = 700,
    save_images: bool = True,
    max_save_width: int = 0,
    platform_hint: str = "offscreen",
) -> Dict:
    """Render the 24-combo matrix and write screenshots plus manifest.json."""
    if platform_hint and "QT_QPA_PLATFORM" not in os.environ:
        os.environ["QT_QPA_PLATFORM"] = platform_hint

    from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from qfluentwidgets.common.config import Theme
    from qfluentwidgets.common.design_tokens import (
        DensityMode,
        designMetric,
        resetDesignTokens,
        setDensity,
    )
    from qfluentwidgets.common.style_sheet import setTheme, setThemeColor
    from qfluentwidgets.common.theme_a11y import (
        audit_theme_contrast,
        audit_widget_accessibility,
        dpi_scale_snapshot,
    )
    from qfluentwidgets.components.theme_designer import StateSpecimenPanel

    app = QApplication.instance() or QApplication([])
    platform_name = app.platformName().lower()

    def flush():
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()

    output_dir = Path(output_dir)
    if save_images:
        output_dir.mkdir(parents=True, exist_ok=True)

    resetDesignTokens()
    setTheme(Theme.LIGHT, save=False)
    setThemeColor("#009faa", save=False)
    flush()

    panel = StateSpecimenPanel(themeOverride=Theme.LIGHT)
    if platform_name == "windows":
        # Render with real Windows fonts without disturbing the user's visible desktop.
        panel.setAttribute(Qt.WA_DontShowOnScreen, True)
    panel.resize(logical_width, logical_height)
    panel.show()
    flush()

    entries: List[Dict] = []
    themes = [("light", Theme.LIGHT), ("dark", Theme.DARK)]
    densities = [
        ("compact", DensityMode.COMPACT),
        ("standard", DensityMode.STANDARD),
        ("comfortable", DensityMode.COMFORTABLE),
    ]
    scales = [1.0, 1.25, 1.5, 2.0]

    try:
        for theme_name, theme_enum in themes:
            panel.setThemeOverride(theme_enum)
            setTheme(theme_enum, save=False)
            flush()
            contrast = audit_theme_contrast(theme_enum, panel)
            failed_pairs = [
                {"pairId": r.pairId, "ratio": r.ratio, "minRequired": r.minRequired}
                for r in contrast
                if not r.passed
            ]
            for density_name, density_enum in densities:
                setDensity(density_enum)
                flush()
                a11y_warnings = [
                    {"widget": i.widgetName, "class": i.widgetClass, "message": i.message}
                    for i in audit_widget_accessibility(panel)
                    if i.severity == "warning"
                ]
                for scale in scales:
                    pct = int(round(scale * 100))
                    px_w = int(round(logical_width * scale))
                    px_h = int(round(logical_height * scale))
                    img = QImage(px_w, px_h, QImage.Format_ARGB32)
                    img.setDevicePixelRatio(scale)
                    img.fill(Qt.transparent)
                    painter = QPainter(img)
                    try:
                        panel.render(painter, QPoint(0, 0))
                    finally:
                        painter.end()

                    if img.isNull():
                        raise RuntimeError(f"Failed to render {theme_name}/{density_name}/dpr{pct}")

                    out_img = img
                    if max_save_width > 0 and img.width() > max_save_width:
                        out_img = img.scaledToWidth(max_save_width, Qt.SmoothTransformation)

                    filename = f"{theme_name}_{density_name}_dpr{pct}.png"
                    size_bytes = 0
                    sha256_hex = ""
                    if save_images:
                        file_path = output_dir / filename
                        if not out_img.save(str(file_path), "PNG"):
                            raise RuntimeError(f"Failed to save {file_path}")
                        raw = file_path.read_bytes()
                        size_bytes = len(raw)
                        sha256_hex = hashlib.sha256(raw).hexdigest()

                    snap = dpi_scale_snapshot(panel)
                    entries.append(
                        {
                            "file": filename,
                            "theme": theme_name,
                            "density": density_name,
                            "logicalDpr": scale,
                            "dprPercent": pct,
                            "renderedSize": [px_w, px_h],
                            "savedSize": [out_img.width(), out_img.height()],
                            "bytes": size_bytes,
                            "sha256": sha256_hex,
                            "metrics": {
                                "tableRowHeight": panel.dataGrid.rowHeight(0),
                                "navItemHeight": int(designMetric("navItemHeight", panel, 48)),
                                "commandBarHeight": int(designMetric("commandBarHeight", panel, 34)),
                                "controlHeight": int(designMetric("controlHeight", panel, 32)),
                            },
                            "fontLineHeightPx": snap.lineHeightPx,
                            "contrastPassed": len(failed_pairs) == 0,
                            "contrastFailedPairs": failed_pairs,
                            "a11yWarningCount": len(a11y_warnings),
                        }
                    )
    finally:
        panel.cleanup()
        panel.close()
        panel.deleteLater()
        resetDesignTokens()
        setTheme(Theme.LIGHT, save=False)
        setThemeColor("#009faa", save=False)
        flush()

    total_bytes = sum(e["bytes"] for e in entries)
    manifest = {
        "schemaVersion": 1,
        "platform": platform_name,
        "isLogicalDprOnly": True,
        "usesNativeFonts": platform_name == "windows",
        "logicalSize": [logical_width, logical_height],
        "maxSaveWidth": max_save_width,
        "combinationCount": len(entries),
        "totalImageBytes": total_bytes,
        "note": (
            "Logical DPR renders via QImage.setDevicePixelRatio() (WA_DontShowOnScreen when using "
            "the Windows platform plugin for real system fonts). Does not substitute for physical "
            "Windows multi-monitor DPI drag verification."
        ),
        "entries": entries,
    }

    if save_images:
        manifest_path = output_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate M13 24-combo state matrix archive.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "docs" / "设计文档" / "assets" / "m13_state_matrix",
        help="Output directory for PNGs and manifest.json",
    )
    parser.add_argument("--width", type=int, default=900, help="Logical viewport width")
    parser.add_argument("--height", type=int, default=820, help="Logical viewport height")
    parser.add_argument(
        "--max-save-width",
        type=int,
        default=720,
        help="Downscale saved PNG width to limit repository binary size (0 keeps full pixel size)",
    )
    parser.add_argument(
        "--platform",
        default="offscreen",
        help="Qt platform plugin if QT_QPA_PLATFORM is unset",
    )
    args = parser.parse_args()

    manifest = generate_state_matrix(
        args.output_dir,
        logical_width=args.width,
        logical_height=args.height,
        save_images=True,
        max_save_width=args.max_save_width,
        platform_hint=args.platform,
    )
    mb = manifest["totalImageBytes"] / (1024.0 * 1024.0)
    print(
        f"Generated {manifest['combinationCount']} combinations in {args.output_dir} "
        f"(platform={manifest['platform']}, total={mb:.2f} MiB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
