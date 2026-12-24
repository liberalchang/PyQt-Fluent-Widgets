# coding:utf-8
"""Direct launch entrypoint for Liber Gallery.

Usage from repo root:
    python examples/liber_gallery/main.py
    python -m examples.liber_gallery
"""

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtWidgets import QApplication
from examples.liber_gallery.gallery_window import LiberGalleryWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = LiberGalleryWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
