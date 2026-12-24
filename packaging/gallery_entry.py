# coding:utf-8
"""Standalone entry point for Nuitka-packaged Liber Unified Gallery.

Works cleanly from any working directory (including read-only Program Files)
without referencing the source repository or development virtual environment.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys


def _bootstrap_paths() -> Path:
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        base_dir = Path(sys.executable).resolve().parent
    else:
        base_dir = Path(__file__).resolve().parents[1]

    base_str = str(base_dir)
    if base_str not in sys.path:
        sys.path.insert(0, base_str)

    # Ensure QtWebEngine can locate its helper process & resources inside dist dir
    if sys.platform == "win32":
        for rel in (
            ("PySide6", "QtWebEngineProcess.exe"),
            ("QtWebEngineProcess.exe",),
        ):
            proc = base_dir.joinpath(*rel)
            if proc.exists():
                os.environ.setdefault("QTWEBENGINEPROCESS_PATH", str(proc))
                break

    return base_dir


def _nuitka_keep_imports() -> None:
    """Import stdlib/runtime modules required by uncompiled qfluentwidgets/examples trees.

    Must actually execute (never ``if False:``) so Nuitka keeps them in the bundle.
    """
    import abc  # noqa: F401
    import base64  # noqa: F401
    import bisect  # noqa: F401
    import collections  # noqa: F401
    import colorsys  # noqa: F401
    import concurrent.futures  # noqa: F401
    import contextlib  # noqa: F401
    import copy  # noqa: F401
    import csv  # noqa: F401
    import ctypes  # noqa: F401
    import ctypes.wintypes  # noqa: F401
    import dataclasses  # noqa: F401
    import datetime  # noqa: F401
    import decimal  # noqa: F401
    import enum  # noqa: F401
    import fnmatch  # noqa: F401
    import functools  # noqa: F401
    import glob  # noqa: F401
    import gzip  # noqa: F401
    import hashlib  # noqa: F401
    import heapq  # noqa: F401
    import html  # noqa: F401
    import importlib  # noqa: F401
    import importlib.util  # noqa: F401
    import inspect  # noqa: F401
    import io  # noqa: F401
    import itertools  # noqa: F401
    import json  # noqa: F401
    import logging  # noqa: F401
    import math  # noqa: F401
    import mimetypes  # noqa: F401
    import platform  # noqa: F401
    import queue  # noqa: F401
    import random  # noqa: F401
    import re  # noqa: F401
    import shutil  # noqa: F401
    import stat  # noqa: F401
    import string  # noqa: F401
    import struct  # noqa: F401
    import tempfile  # noqa: F401
    import textwrap  # noqa: F401
    import threading  # noqa: F401
    import time  # noqa: F401
    import traceback  # noqa: F401
    import typing  # noqa: F401
    import unicodedata  # noqa: F401
    import urllib.parse  # noqa: F401
    import uuid  # noqa: F401
    import warnings  # noqa: F401
    import weakref  # noqa: F401
    import xml.etree.ElementTree  # noqa: F401
    import zlib  # noqa: F401
    import shiboken6  # noqa: F401


def _run_smoke_report(app, win, report_path: Path) -> int:
    """Optional automated verification mode for frozen exe packaging checks."""
    import json
    from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer
    from PySide6.QtWidgets import QLabel
    from examples.liber_gallery.catalog import ALL_ENTRIES

    def _pump(ms: int = 80):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()

    _pump(250)
    errors = []
    switched = 0
    vispy_check = {}
    echarts_check = {}

    for entry in ALL_ENTRIES:
        eid = str(entry["id"])
        if not win.selectEntry(eid):
            errors.append(f"select_failed:{eid}")
            continue
        _pump(120 if eid in ("scene-viewer-page", "echarts-chart") else 40)
        preview = win.currentPreview()
        labels = [lb.text() for lb in preview.findChildren(QLabel)] if preview else []
        if any(tok in labels for tok in ("预览加载失败", "未注册预览", "缺少可选依赖")):
            errors.append(f"fallback:{eid}:{labels[:4]}")
        else:
            switched += 1

        if eid == "scene-viewer-page" and preview is not None:
            _pump(250)
            sv = getattr(preview, "sceneView", None)
            vispy_check["backend"] = getattr(sv, "backend_name", None) if sv else None
            vispy_check["layers"] = len(sv.layers()) if sv else 0
            degraded_attr = getattr(sv, "is_degraded", True) if sv else True
            vispy_check["is_degraded"] = bool(degraded_attr() if callable(degraded_attr) else degraded_attr)
            # Check initial, maximized, shrink, restore non-blank samples
            def _unique_colors(w):
                img = w.grab().toImage()
                cols = set()
                step_x = max(1, img.width() // 24)
                step_y = max(1, img.height() // 24)
                for y in range(0, img.height(), step_y):
                    for x in range(0, img.width(), step_x):
                        cols.add(img.pixelColor(x, y).rgb())
                return len(cols)
            win.showMaximized()
            _pump(350)
            vispy_check["colors_max"] = _unique_colors(sv) if sv else 0
            win.showNormal()
            win.resize(960, 680)
            _pump(300)
            vispy_check["colors_shrink"] = _unique_colors(sv) if sv else 0
            win.resize(1280, 820)
            _pump(300)
            vispy_check["colors_restore"] = _unique_colors(sv) if sv else 0

        if eid == "echarts-chart" and preview is not None:
            mount_fn = getattr(preview, "_mount_real", None)
            if callable(mount_fn):
                mount_fn()
                _pump(2000)
            info_lbl = getattr(preview, "_info_label", None)
            info_txt = info_lbl.text() if info_lbl else ""
            echarts_check["info"] = info_txt
            echarts_check["mounted"] = bool(
                getattr(preview, "_mounted_state", {}).get("chart") is not None
            )
            echarts_check["failed"] = "失败" in info_txt

    win.cleanup()
    win.close()
    _pump(200)

    import qfluentwidgets
    report = {
        "frozen": bool(getattr(sys, "frozen", False) or "__compiled__" in globals()),
        "exe": sys.executable,
        "cwd": os.getcwd(),
        "qfluentwidgets_file": str(getattr(qfluentwidgets, "__file__", "")),
        "total_entries": len(ALL_ENTRIES),
        "switched_ok": switched,
        "errors": errors,
        "vispy": vispy_check,
        "echarts": echarts_check,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if (not errors and echarts_check.get("mounted") and not echarts_check.get("failed")) else 2


def main() -> int:
    _bootstrap_paths()
    _nuitka_keep_imports()

    smoke_report: Path | None = None
    if "--smoke-report" in sys.argv:
        idx = sys.argv.index("--smoke-report")
        if idx + 1 < len(sys.argv):
            smoke_report = Path(sys.argv[idx + 1])

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    # Share OpenGL contexts cleanly across QtWebEngine / Vispy widgets
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    QApplication.setAttribute(Qt.AA_DontCreateNativeWidgetSiblings, True)

    from examples.liber_gallery.official_loader import (
        ensure_official_translators,
        official_logo_icon,
    )
    from examples.liber_gallery.gallery_window import LiberGalleryWindow

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("PySide6-Fluent-Widgets-Liber Gallery")
    app.setOrganizationName("PySide6-Fluent-Widgets-Liber")

    ensure_official_translators(app)
    icon = official_logo_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    win = LiberGalleryWindow()
    win.show()
    if smoke_report is not None:
        return _run_smoke_report(app, win, smoke_report)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
