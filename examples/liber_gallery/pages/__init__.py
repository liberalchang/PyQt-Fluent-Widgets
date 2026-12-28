# coding:utf-8
"""Composite demo pages embedded in Liber Gallery.

Exports are resolved lazily (PEP 562) so importing FileManagerPage does not
eagerly pull in SceneViewerPage and the optional vispy/numpy stack.
"""

__all__ = ["FileManagerPage", "SceneViewerPage", "WindowMaterialPage"]


def __getattr__(name: str):
    if name == "FileManagerPage":
        from .file_manager_page import FileManagerPage
        return FileManagerPage
    if name == "SceneViewerPage":
        from .scene_viewer_page import SceneViewerPage
        return SceneViewerPage
    if name == "WindowMaterialPage":
        from .window_material_page import WindowMaterialPage
        return WindowMaterialPage
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(list(globals().keys()) + __all__)
