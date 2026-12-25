# coding:utf-8
"""Target widget factory for all 17 official Liber Gallery parent demos.

Contract:
    create_target(item: dict, parent=None) -> QWidget

Where ``item`` is the merged navigation item dict produced by
``gallery_navigation.py`` (containing ``entryId``, ``itemId``, ``targetKey``,
``previewFactory``, etc.). Heavy optional dependencies (e.g. QtMultimedia) and
upstream Gallery resources are imported lazily only when a target is created.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from PySide6.QtWidgets import QWidget

from ._official_target_base import _build_dependency_fallback


def _resolve_item_key(item: Dict[str, Any]) -> tuple[str, str, str]:
    entry_id = str(item.get("entryId") or item.get("id") or "")
    target_key = str(item.get("targetKey") or "")
    item_id = str(item.get("itemId") or (f"{entry_id}/{target_key}" if target_key else entry_id))
    return entry_id, target_key, item_id


def create_target(item: Dict[str, Any], parent: Optional[QWidget] = None) -> QWidget:
    """Create an interactive QWidget preview for an official navigation item.

    - Unsplit items (``targetKey == ''``) reuse the original upstream or extra
      preview factory directly.
    - Split items under the 10 embedded upstream parent demos return a compact
      ``GalleryInterface`` subclass directly so ``isinstance(w, GalleryInterface)``
      is True for both default and split child items.
    - Split items under the 5 extra/supplement official parent demos return
      focused interactive cards with graceful dependency fallback where needed.
    """
    entry_id, target_key, item_id = _resolve_item_key(item)

    if not target_key:
        factory_key = str(item.get("previewFactory") or "")
        if not factory_key:
            return _build_dependency_fallback(
                "预览不可用",
                f"缺少官方预览工厂：{item_id}",
                parent=parent,
            )
        from .official_loader import create_official_preview, is_official_factory

        if is_official_factory(factory_key):
            return create_official_preview(factory_key, parent)
        from .previews import create_preview_widget

        return create_preview_widget(factory_key, parent)

    try:
        from ._official_embedded_targets import EMBEDDED_BUILDERS

        builder = EMBEDDED_BUILDERS.get(item_id)
        if builder is None:
            from ._official_extra_targets import EXTRA_BUILDERS

            builder = EXTRA_BUILDERS.get(item_id)
        if builder is None:
            return _build_dependency_fallback(
                "未找到官方控件示例",
                f"未注册的目标：{item_id}",
                "请检查 official_items.py 与 official_targets.py 是否同步。",
                parent,
            )
        return builder(item, parent)
    except Exception as exc:
        return _build_dependency_fallback(
            "预览加载失败",
            f"创建 {item_id} 时发生错误：{exc}",
            str(item.get("extraDep") or ""),
            parent,
        )


def supported_item_ids() -> frozenset[str]:
    """Return all registered split official ``itemId`` values."""
    from ._official_embedded_targets import EMBEDDED_BUILDERS
    from ._official_extra_targets import EXTRA_BUILDERS

    return frozenset((*EMBEDDED_BUILDERS.keys(), *EXTRA_BUILDERS.keys()))
