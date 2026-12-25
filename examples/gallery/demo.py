# coding:utf-8
"""Gallery 启动入口。

默认启动统一桌面 Gallery（``examples/liber_gallery``，13 个功能类别、控件级导航与实时参数）。
如需启动原上游 Gallery 示例，可传入 ``--legacy``：

    python demo.py
    python demo.py --legacy
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Optional

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]


def _run_legacy(argv: List[str]) -> int:
    """启动旧版上游 Gallery（保留原功能，仅通过 --legacy 进入）。"""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))

    from PySide6.QtCore import Qt, QTranslator
    from PySide6.QtWidgets import QApplication
    from qfluentwidgets import FluentTranslator

    from app.common.config import cfg
    from app.view.main_window import MainWindow

    # enable dpi scale
    if cfg.get(cfg.dpiScale) != "Auto":
        os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
        os.environ["QT_SCALE_FACTOR"] = str(cfg.get(cfg.dpiScale))

    # create application
    app = QApplication([sys.argv[0], *argv])
    app.setAttribute(Qt.AA_DontCreateNativeWidgetSiblings)

    # internationalization
    locale = cfg.get(cfg.language).value
    translator = FluentTranslator(locale)
    galleryTranslator = QTranslator()
    galleryTranslator.load(locale, "gallery", ".", ":/gallery/i18n")

    app.installTranslator(translator)
    app.installTranslator(galleryTranslator)

    # create main window
    w = MainWindow()
    w.show()
    return app.exec()


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--legacy" in args:
        args.remove("--legacy")
        return _run_legacy(args)

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from examples.liber_gallery.main import main as unified_gallery_main

    return unified_gallery_main()


if __name__ == "__main__":
    raise SystemExit(main())
