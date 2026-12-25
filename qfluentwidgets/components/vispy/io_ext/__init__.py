# coding:utf-8
"""
M15.4 E 扩展格式读取器、注册表与图层导出模块（独立子包，不修改 scene_assets.py）
"""

from .exporters import ExportReport, export_asset, export_layer
from .formats import (
    BUILTIN_FORMAT_CAPABILITIES,
    EXT_FORMAT_CAPABILITIES,
    ExtAssetFormat,
    FormatCapability,
    optional_dependency_status,
)
from .las_reader import read_las
from .obj_reader import read_obj
from .registry import (
    ReaderSpec,
    detect_any_format,
    export_m12_registry_specs,
    format_capabilities,
    list_readers,
    read_any_asset,
    register_extended_readers,
    register_reader,
    supported_extensions,
    unregister_reader,
)
from .xyz_reader import read_xyz

__all__ = [
    "ExtAssetFormat",
    "FormatCapability",
    "BUILTIN_FORMAT_CAPABILITIES",
    "EXT_FORMAT_CAPABILITIES",
    "optional_dependency_status",
    "ReaderSpec",
    "register_reader",
    "unregister_reader",
    "list_readers",
    "supported_extensions",
    "format_capabilities",
    "detect_any_format",
    "read_any_asset",
    "register_extended_readers",
    "export_m12_registry_specs",
    "read_obj",
    "read_xyz",
    "read_las",
    "ExportReport",
    "export_asset",
    "export_layer",
]
