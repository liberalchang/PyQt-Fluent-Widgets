# coding:utf-8
"""Per-control preview factory entrypoints backed by :mod:`preview_manifest`.

``create_widget_preview`` accepts a navigation ``itemId`` (including split
children such as ``enhanced-inputs/label-line-edit``), a merged component id
such as ``command-palette/command-manager``, a per-control preview key such as
``command_manager``, or a legacy overview preview factory key.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QWidget

from .preview_manifest import MANIFEST_BY_ID, preview_key_for


def create_widget_preview(widget_or_factory_key: str, parent: Optional[QWidget] = None) -> QWidget:
    """Create a standalone preview widget for one control or overview factory."""
    from .previews import create_preview_widget

    preview_key = preview_key_for(widget_or_factory_key)
    return create_preview_widget(preview_key, parent)


def known_widget_ids() -> frozenset[str]:
    return frozenset(MANIFEST_BY_ID)


__all__ = ["create_widget_preview", "known_widget_ids"]
