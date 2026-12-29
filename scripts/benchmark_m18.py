"""Measure popup construction and Gallery caching against the M18 baselines."""

import json
import os
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def measure_popups(app):
    from PySide6.QtCore import QCoreApplication, QEvent

    import qfluentwidgets

    start = perf_counter()
    first = qfluentwidgets.MultiSelectionComboBox()
    first_create_ms = round((perf_counter() - start) * 1000, 2)

    def open_once(size, combo):
        combo.addItems(map(str, range(size)))
        combo.setMaxVisibleItems(8)
        combo.show()
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        start = perf_counter()
        combo.showPopup()
        app.processEvents()
        elapsed = (perf_counter() - start) * 1000
        if combo._dropMenu.view.count() != size:
            raise RuntimeError("Incomplete popup")
        combo._dropMenu.close()
        combo.close()
        combo.deleteLater()
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        return round(elapsed, 2)

    open_once(10, first)
    del first
    times = {size: [] for size in (100, 500, 1000)}
    for _ in range(5):
        for size, samples in times.items():
            samples.append(open_once(size, qfluentwidgets.MultiSelectionComboBox()))
    return {**summarize(times), "first_resolve_and_create_ms": first_create_ms}


def measure_pages(app, capacity):
    from PySide6.QtCore import QCoreApplication, QEvent

    from examples.liber_gallery.gallery_window import LiberGalleryWindow
    from scripts.benchmark_gallery import _flush_events

    window = LiberGalleryWindow(maxCachedPages=capacity)
    window.show()
    app.processEvents()
    times = {key: [] for key in ("number-box", "fluent-data-grid", "file-manager-page")}
    for _ in range(4):
        for key, samples in times.items():
            start = perf_counter()
            if not window.selectEntry(key):
                raise RuntimeError(f"Unreachable Gallery page: {key}")
            app.processEvents()
            window.grab()
            _flush_events(app, QCoreApplication, QEvent)
            samples.append(round((perf_counter() - start) * 1000, 2))
    stats = window.lifecycleStats()
    window.close()
    _flush_events(app, QCoreApplication, QEvent)
    return {**summarize(times), "lifecycle": stats}


def summarize(times):
    return {
        "samples_ms": times,
        "median_ms": {key: round(median(values), 2) for key, values in times.items()},
    }


def main():
    if len(sys.argv) == 2:
        from PySide6.QtWidgets import QApplication

        app = QApplication([])
        mode = sys.argv[1]
        result = measure_popups(app) if mode == "popup" else measure_pages(app, int(mode))
    else:
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(ROOT))
        result = {}
        for mode in ("popup", "2", "3"):
            raw = subprocess.check_output(
                [sys.executable, "-B", str(Path(__file__).resolve()), mode],
                cwd=ROOT,
                env=env,
            )
            result[mode] = json.loads(raw)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
