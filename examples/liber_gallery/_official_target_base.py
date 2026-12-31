# coding:utf-8
"""Shared helpers and compact GalleryInterface host for official Gallery targets."""

from __future__ import annotations

from typing import Callable, List, Optional

from PySide6.QtCore import Qt, QThread, QUrl
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from fluentkit import (
    BodyLabel,
    CaptionLabel,
    EmptyState,
    FluentIcon,
    SimpleCardWidget,
    StrongBodyLabel,
)

from .official_loader import ensure_official_translators


def _make_sample_pixmap(width: int = 96, height: int = 96, color: str = "#009faa") -> QPixmap:
    pm = QPixmap(width, height)
    pm.fill(QColor(color))
    return pm


def _load_qrc_pixmap(qrc_path: str, width: int = 320, height: int = 200, fallback_color: str = "#009faa") -> QPixmap:
    ensure_official_translators()
    pm = QPixmap(qrc_path)
    if pm.isNull():
        return _make_sample_pixmap(width, height, fallback_color)
    return pm


def _build_dependency_fallback(title: str, reason: str, hint: str = "", parent: Optional[QWidget] = None) -> QWidget:
    box = SimpleCardWidget(parent)
    box.setObjectName("GalleryDependencyFallback")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(20, 20, 20, 20)
    desc = f"{reason}\n{hint}".strip()
    empty = EmptyState(
        title=title,
        description=desc,
        icon=FluentIcon.INFO,
        parent=box,
    )
    lay.addWidget(empty, 1)
    return box


def _attach_cleanup(widget: QWidget, callbacks: Optional[List[Callable[[], None]]] = None) -> QWidget:
    """Attach an idempotent cleanup() stopping QThreads and running extra callbacks."""
    state = {"cleaned": False}
    extra = list(callbacks or [])

    def _cleanup() -> None:
        if state["cleaned"]:
            return
        state["cleaned"] = True
        for cb in extra:
            try:
                cb()
            except Exception:
                pass
        try:
            for th in widget.findChildren(QThread):
                try:
                    if th.isRunning():
                        th.blockSignals(True)
                        th.requestInterruption()
                        if not th.wait(3000):
                            th.terminate()
                            th.wait(1000)
                except Exception:
                    pass
        except RuntimeError:
            pass
        try:
            widget.close()
        except RuntimeError:
            pass

    widget.cleanup = _cleanup  # type: ignore[attr-defined]
    return widget


def _attach_window_cleanup(host: QWidget, spawned: List[QWidget]) -> QWidget:
    def _close_spawned() -> None:
        while spawned:
            w = spawned.pop()
            try:
                w.close()
                w.deleteLater()
            except RuntimeError:
                pass

    return _attach_cleanup(host, [_close_spawned])


def _make_card_host(
    title: str,
    subtitle: str = "",
    parent: Optional[QWidget] = None,
) -> tuple[QWidget, QVBoxLayout]:
    outer = SimpleCardWidget(parent)
    outer.setObjectName("GalleryPreviewPage")
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(10)

    lay.addWidget(StrongBodyLabel(title, outer))
    if subtitle:
        sub = CaptionLabel(subtitle, outer)
        sub.setWordWrap(True)
        sub.setObjectName("GalleryCardCaption")
        lay.addWidget(sub)

    return outer, lay


def _create_gallery_control_host(
    title: str,
    subtitle: str,
    content: QWidget,
    *,
    parent: Optional[QWidget] = None,
    source_path: str = "",
    stretch: int = 0,
    callbacks: Optional[List[Callable[[], None]]] = None,
) -> QWidget:
    """Wrap a focused official control inside a compact GalleryInterface subclass.

    Hides the large upstream ToolBar to avoid duplicate headers inside Liber
    Gallery while keeping ``isinstance(widget, GalleryInterface)`` True so
    existing M9 compatibility assertions pass without extra wrapper layers.
    """
    ensure_official_translators()
    from examples.gallery.app.view.gallery_interface import GalleryInterface

    class _CompactOfficialGalleryInterface(GalleryInterface):
        def __init__(self, t: str, st: str, p: Optional[QWidget] = None):
            super().__init__(title=t, subtitle=st, parent=p)
            self.setObjectName("compactOfficialGalleryInterface")
            self.toolBar.hide()
            self.setViewportMargins(0, 0, 0, 0)
            self.vBoxLayout.setSpacing(14)
            self.vBoxLayout.setContentsMargins(16, 14, 16, 16)

        def resizeEvent(self, e):
            # Skip base toolBar resize when hidden, keep ScrollArea resize intact
            super(GalleryInterface, self).resizeEvent(e)

    host = _CompactOfficialGalleryInterface(title, subtitle, parent)
    host.addExampleCard(
        title,
        content,
        source_path or "https://github.com/liberalchang/PySide6-Fluent-Kit/tree/PySide6/examples",
        stretch=stretch,
    )
    host.primaryControl = content  # type: ignore[attr-defined]
    return _attach_cleanup(host, callbacks)


def _create_gallery_widget_host(
    title: str,
    subtitle: str,
    content: QWidget,
    *,
    parent: Optional[QWidget] = None,
    callbacks: Optional[List[Callable[[], None]]] = None,
) -> QWidget:
    """Wrap a focused official control in a themed compact FluentKit card (for non-12 demos)."""
    outer = SimpleCardWidget(parent)
    outer.setObjectName("GalleryPreviewPage")
    lay = QVBoxLayout(outer)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(10)
    lay.addWidget(StrongBodyLabel(title, outer))
    if subtitle:
        sub = CaptionLabel(subtitle, outer)
        sub.setWordWrap(True)
        sub.setObjectName("GalleryCardCaption")
        lay.addWidget(sub)
    lay.addWidget(content, 1)
    outer.primaryControl = content  # type: ignore[attr-defined]
    return _attach_cleanup(outer, callbacks)


def _labeled_row(label_text: str, widget: QWidget, parent: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    lbl = BodyLabel(label_text, parent)
    lbl.setMinimumWidth(96)
    row.addWidget(lbl)
    row.addWidget(widget)
    row.addStretch(1)
    return row


def _safe_qurl(url_str: str) -> QUrl:
    return QUrl(url_str)
