# coding:utf-8
"""
M15.4 E 扩展格式注册表与统一调度入口

设计契约（与 M12.2 规划对齐，便于未来无缝合入 vispy/assets/registry.py）：
- 保留 scene_assets.py 五类内置格式（PCD/STL/PLY/GLB/IMAGE）并直接委托原 read_asset()；
- 扩展注册 OBJ、XYZ、LAS 读取器，读取器签名统一为 reader(path, options) -> SceneAsset；
- 重复注册相同格式键或扩展名时显式抛出 ValueError；
- 首版使用内部注册，不在启动时扫描第三方包。
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from ..scene_assets import AssetFormat, ReadOptions, SceneAsset, SceneError, read_asset
from .formats import (
    BUILTIN_FORMAT_CAPABILITIES,
    EXT_FORMAT_CAPABILITIES,
    ExtAssetFormat,
    FormatCapability,
)
from .las_reader import read_las
from .obj_reader import read_obj
from .xyz_reader import read_xyz

ReaderFn = Callable[[Path, ReadOptions], SceneAsset]


@dataclass
class ReaderSpec:
    """单个格式读取器注册项（与 M12 registry 提案对齐）"""

    format_key: str
    enum_value: Any
    extensions: Tuple[str, ...]
    reader: ReaderFn
    capability: FormatCapability


_BUILTIN_READERS: Dict[str, ReaderSpec] = {}
_EXT_READERS: Dict[str, ReaderSpec] = {}
_EXT_BY_SUFFIX: Dict[str, str] = {}


def _delegate_builtin(path: Path, options: ReadOptions) -> SceneAsset:
    return read_asset(path, options)


def _init_default_registry() -> None:
    if _BUILTIN_READERS:
        return
    enum_by_key = {
        "pcd": AssetFormat.PCD,
        "stl": AssetFormat.STL,
        "ply": AssetFormat.PLY,
        "glb": AssetFormat.GLB,
        "image": AssetFormat.IMAGE,
    }
    for cap in BUILTIN_FORMAT_CAPABILITIES:
        spec = ReaderSpec(
            format_key=cap.format_key,
            enum_value=enum_by_key[cap.format_key],
            extensions=cap.extensions,
            reader=_delegate_builtin,
            capability=cap,
        )
        _BUILTIN_READERS[cap.format_key] = spec
        for ext in cap.extensions:
            _EXT_BY_SUFFIX[ext.lower()] = cap.format_key

    ext_map = {
        "obj": (ExtAssetFormat.OBJ, read_obj),
        "xyz": (ExtAssetFormat.XYZ, read_xyz),
        "las": (ExtAssetFormat.LAS, read_las),
    }
    for cap in EXT_FORMAT_CAPABILITIES:
        enum_val, fn = ext_map[cap.format_key]
        register_reader(
            cap.format_key,
            extensions=cap.extensions,
            reader=fn,
            enum_value=enum_val,
            capability=cap,
        )


def register_reader(
    format_key: str,
    *,
    extensions: Sequence[str],
    reader: ReaderFn,
    enum_value: Any = None,
    capability: Optional[FormatCapability] = None,
    data_kind: str = "custom",
) -> ReaderSpec:
    """注册新格式读取器；重复键或重复扩展名显式抛出 ValueError"""
    _init_default_registry()
    key = str(format_key or "").strip().lower()
    if not key:
        raise ValueError("format_key 不能为空")
    if key in _BUILTIN_READERS or key in _EXT_READERS:
        raise ValueError(f"格式键已注册，禁止重复注册: {key}")

    norm_exts: List[str] = []
    seen_exts = set()
    for raw_ext in extensions:
        ext = str(raw_ext or "").strip().lower()
        if not ext:
            raise ValueError(f"格式 {key} 包含空扩展名")
        if not ext.startswith("."):
            ext = "." + ext
        if ext in seen_exts:
            continue
        if ext in _EXT_BY_SUFFIX:
            owner = _EXT_BY_SUFFIX[ext]
            raise ValueError(f"扩展名 {ext} 已被格式 {owner} 占用，禁止重复注册")
        seen_exts.add(ext)
        norm_exts.append(ext)

    if not norm_exts:
        raise ValueError(f"格式 {key} 至少需要声明一个扩展名")

    cap = capability or FormatCapability(
        format_key=key,
        extensions=tuple(norm_exts),
        data_kind=data_kind,
        origin="custom",
        reader_module=getattr(reader, "__module__", ""),
    )
    spec = ReaderSpec(
        format_key=key,
        enum_value=enum_value if enum_value is not None else key,
        extensions=tuple(norm_exts),
        reader=reader,
        capability=cap,
    )
    _EXT_READERS[key] = spec
    for ext in norm_exts:
        _EXT_BY_SUFFIX[ext] = key
    return spec


def unregister_reader(format_key: str) -> bool:
    """移除扩展或自定义读取器（不允许移除 M7 五类内置格式）"""
    _init_default_registry()
    key = str(format_key or "").strip().lower()
    if key in _BUILTIN_READERS:
        raise ValueError(f"禁止移除内置 M7 格式读取器: {key}")
    spec = _EXT_READERS.pop(key, None)
    if spec is None:
        return False
    for ext in spec.extensions:
        if _EXT_BY_SUFFIX.get(ext) == key:
            _EXT_BY_SUFFIX.pop(ext, None)
    return True


def list_readers() -> List[ReaderSpec]:
    """返回全部已注册格式（内置 5 类 + 扩展 + 自定义）"""
    _init_default_registry()
    return list(_BUILTIN_READERS.values()) + list(_EXT_READERS.values())


def supported_extensions() -> Tuple[str, ...]:
    _init_default_registry()
    return tuple(sorted(_EXT_BY_SUFFIX.keys()))


def format_capabilities() -> List[FormatCapability]:
    return [spec.capability for spec in list_readers()]


def detect_any_format(
    path: Union[str, Path],
    hint: Optional[Union[AssetFormat, ExtAssetFormat, str]] = None,
) -> Any:
    """识别内置五类或扩展/自定义格式，返回 AssetFormat / ExtAssetFormat / 自定义键"""
    _init_default_registry()
    if hint is not None:
        if isinstance(hint, (AssetFormat, ExtAssetFormat)):
            return hint
        key = str(hint).strip().lower()
        if key in _BUILTIN_READERS:
            return _BUILTIN_READERS[key].enum_value
        if key in _EXT_READERS:
            return _EXT_READERS[key].enum_value
        raise SceneError(
            f"未知的格式提示: {hint!r}",
            code="UNSUPPORTED_FORMAT",
            source=str(path),
            hint=f"已注册格式: {', '.join(s.format_key for s in list_readers())}",
        )

    suffix = Path(path).suffix.lower()
    key = _EXT_BY_SUFFIX.get(suffix)
    if key is None:
        raise SceneError(
            f"不支持的文件格式: {suffix or '(无扩展名)'}",
            code="UNSUPPORTED_FORMAT",
            source=str(path),
            hint=f"支持的格式: {', '.join(supported_extensions())}",
        )
    if key in _BUILTIN_READERS:
        return _BUILTIN_READERS[key].enum_value
    return _EXT_READERS[key].enum_value


def read_any_asset(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """统一读取入口：内置五类直走 scene_assets.read_asset，扩展/自定义走注册读取器"""
    _init_default_registry()
    opts = options or ReadOptions()
    src_path = Path(path)
    if not src_path.exists():
        raise SceneError(
            f"文件不存在: {src_path}",
            code="FILE_NOT_FOUND",
            source=str(src_path),
            asset_format=opts.format_hint.value if hasattr(opts.format_hint, "value") else opts.format_hint,
        )
    if not src_path.is_file():
        raise SceneError(
            f"路径不是文件: {src_path}",
            code="NOT_A_FILE",
            source=str(src_path),
            asset_format=opts.format_hint.value if hasattr(opts.format_hint, "value") else opts.format_hint,
        )

    fmt = detect_any_format(src_path, opts.format_hint)
    key = fmt.value if hasattr(fmt, "value") else str(fmt).lower()

    if key in _BUILTIN_READERS:
        # 保留 M7 原生读取路径与所有行为
        return read_asset(src_path, opts)

    spec = _EXT_READERS.get(key)
    if spec is None:
        raise SceneError(
            f"未注册的资源格式: {key}",
            code="UNSUPPORTED_FORMAT",
            source=str(src_path),
            asset_format=key,
        )
    return spec.reader(src_path, opts)


def register_extended_readers(
    registry: Any,
    *,
    formats: Optional[Sequence[str]] = None,
) -> List[str]:
    """
    供 M12 AssetRegistry 显式调用的注册入口（避免导入时自动修改全局状态）。

    严格按 M12 签名以三个位置参数调用：
        registry.register(asset_format, suffixes, reader)

    具备原子性保障：
    - 先校验全部格式键存在且不重复，并在宿主提供 has_format / suffix_map 时预检冲突；
    - 任一项注册失败时，按逆序调用 registry.unregister(key) 回滚本批已注册项后重新抛错。
    """
    _init_default_registry()
    if formats is None:
        selected = list(_EXT_READERS.keys())
    else:
        selected = []
        seen_keys = set()
        for raw in formats:
            key = str(raw or "").strip().lower()
            if not key:
                raise ValueError("formats 中包含空的格式键")
            if key in seen_keys:
                raise ValueError(f"formats 中存在重复格式键: {key}")
            seen_keys.add(key)
            selected.append(key)

    specs: List[ReaderSpec] = []
    for key in selected:
        spec = _EXT_READERS.get(key)
        if spec is None:
            raise ValueError(f"未知的扩展格式键: {key}（可选: {', '.join(_EXT_READERS.keys())}）")
        specs.append(spec)

    # 预检宿主注册表冲突，避免中途失败触发部分写入
    has_format_fn = getattr(registry, "has_format", None)
    suffix_map_fn = getattr(registry, "suffix_map", None)
    existing_suffixes: Optional[Dict[str, Any]] = None
    if callable(suffix_map_fn):
        raw_map = suffix_map_fn()
        if isinstance(raw_map, dict):
            existing_suffixes = {str(k).strip().lower(): v for k, v in raw_map.items()}

    for spec in specs:
        if callable(has_format_fn) and has_format_fn(spec.format_key):
            raise ValueError(f"格式键已注册，禁止重复注册: {spec.format_key!r}")
        if existing_suffixes is not None:
            for sfx in spec.extensions:
                norm_sfx = sfx.lower()
                if norm_sfx in existing_suffixes:
                    raise ValueError(
                        f"扩展名 {norm_sfx!r} 已被格式 {existing_suffixes[norm_sfx]!r} 注册，无法再次注册到 {spec.format_key!r}"
                    )

    registered: List[str] = []
    try:
        for spec in specs:
            registry.register(spec.format_key, spec.extensions, spec.reader)
            registered.append(spec.format_key)
    except Exception:
        unregister_fn = getattr(registry, "unregister", None)
        if callable(unregister_fn):
            for done_key in reversed(registered):
                try:
                    unregister_fn(done_key)
                except Exception:
                    pass
        raise
    return registered


def export_m12_registry_specs() -> List[Dict[str, Any]]:
    """导出可供 M12 AssetRegistry 直接按位置参数挂载的规范字典"""
    _init_default_registry()
    out: List[Dict[str, Any]] = []
    for spec in _EXT_READERS.values():
        out.append(
            {
                "asset_format": spec.format_key,
                "format_key": spec.format_key,
                "suffixes": list(spec.extensions),
                "extensions": list(spec.extensions),
                "reader": spec.reader,
                "description": f"{spec.format_key.upper()} 扩展读取器（{', '.join(spec.extensions)}）",
                "signature": "reader(path: Path, options: ReadOptions) -> SceneAsset",
                "capability": spec.capability.to_dict(),
            }
        )
    return out
