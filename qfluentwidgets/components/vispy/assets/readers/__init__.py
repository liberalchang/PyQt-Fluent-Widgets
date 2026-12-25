# coding:utf-8
"""内置三维场景格式读取器集合（仅依赖共享类型与工具，不反向依赖视图或注册表）"""

from .glb import _read_glb
from .image import _read_image
from .pcd import _read_pcd
from .ply import _read_ply
from .stl import _read_stl

__all__ = [
    "_read_stl",
    "_read_image",
    "_read_ply",
    "_read_pcd",
    "_read_glb",
]
