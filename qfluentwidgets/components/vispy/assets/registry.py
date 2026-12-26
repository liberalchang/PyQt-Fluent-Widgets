# coding:utf-8
"""三维场景格式识别、读取器注册表、调度与错误翻译"""

from dataclasses import dataclass
from pathlib import Path
import threading
from typing import Callable, Dict, Iterable, Optional, Tuple, Union

from .errors import SceneError
from .models import AssetChunk, AssetFormat, SceneAsset
from .options import ReadOptions
from .readers.glb import _read_glb
from .readers.image import _read_image
from .readers.pcd import _read_pcd
from .readers.ply import _read_ply
from .readers.stl import _read_stl

FormatKey = Union[AssetFormat, str]
ReaderFn = Callable[[Path, ReadOptions], SceneAsset]
# M15 可选分块读取器签名 (path, options, ...) -> Iterable[AssetChunk]
ChunkReaderFn = Callable[..., Iterable]


def _read_pcd_chunks(
    path: Union[str, Path],
    options: Optional[ReadOptions] = None,
    *,
    chunk_points: int = 100_000,
    first_frame_points: int = 0,
    job_id: str = "",
    generation: int = 0,
    layer_id: str = "",
    stop_event: Optional[threading.Event] = None,
    include_raw_indices: bool = False,
    on_header: Optional[Callable[..., None]] = None,
    on_file_closed: Optional[Callable[[], None]] = None,
) -> Iterable[AssetChunk]:
    """未压缩二进制 PCD 分块读取器适配器（延迟导入，保持 assets 层零 Qt/Vispy 依赖）"""
    from ..streaming.pcd_stream import iter_pcd_chunks

    for chunk in iter_pcd_chunks(
        path,
        options,
        chunk_points=chunk_points,
        first_frame_points=first_frame_points,
        job_id=job_id,
        generation=generation,
        layer_id=layer_id,
        stop_event=stop_event,
        include_raw_indices=include_raw_indices,
        on_header=on_header,
        on_file_closed=on_file_closed,
    ):
        meta = chunk.meta
        yield AssetChunk(
            task_id=meta.job_id,
            generation=meta.generation,
            layer_id=meta.layer_id,
            chunk_index=meta.chunk_index,
            raw_index_range=(meta.raw_start, meta.raw_end),
            payload=chunk,
            bounds=meta.bounds.copy() if meta.bounds is not None else None,
            attributes={
                "attributes": tuple(meta.attributes),
                "sample_step": meta.sample_step,
                "raw_count": meta.raw_count,
                "sampled_count": meta.sampled_count,
                "lod_level": meta.lod_level,
                "is_first_frame": meta.is_first_frame,
                "filtered_non_finite": meta.filtered_non_finite,
            },
            nbytes=chunk.actual_nbytes,
            ownership=meta.ownership.value,
        )


def _normalize_suffix(suffix: str) -> str:
    s = str(suffix).strip().lower()
    if not s:
        raise ValueError("文件扩展名不能为空")
    if not s.startswith("."):
        s = "." + s
    return s


def _normalize_format_key(asset_format: FormatKey) -> FormatKey:
    if isinstance(asset_format, AssetFormat):
        return asset_format
    key = str(asset_format).strip().lower()
    if not key:
        raise ValueError("格式键不能为空")
    return key


@dataclass(frozen=True)
class AssetFormatRegistration:
    """已注册格式描述"""

    asset_format: FormatKey
    suffixes: Tuple[str, ...]
    reader: ReaderFn
    chunk_reader: Optional[ChunkReaderFn] = None
    description: str = ""

    @property
    def supports_chunked(self) -> bool:
        return self.chunk_reader is not None


class AssetRegistry:
    """线程安全的三维资产读取器注册表（内置注册，启动时不扫描第三方包）"""

    def __init__(self):
        self._lock = threading.RLock()
        self._registrations: Dict[FormatKey, AssetFormatRegistration] = {}
        self._suffix_map: Dict[str, FormatKey] = {}

    def register(
        self,
        asset_format: FormatKey,
        suffixes: Iterable[str],
        reader: ReaderFn,
        *,
        chunk_reader: Optional[ChunkReaderFn] = None,
        description: str = "",
        replace: bool = False,
    ) -> AssetFormatRegistration:
        """注册格式与读取器；重复格式键或扩展名在 replace=False 时显式报错"""
        if not callable(reader):
            raise TypeError(f"reader 必须可调用，当前为 {type(reader).__name__}")
        if chunk_reader is not None and not callable(chunk_reader):
            raise TypeError(f"chunk_reader 必须可调用或为 None，当前为 {type(chunk_reader).__name__}")

        fmt = _normalize_format_key(asset_format)
        norm_suffixes = tuple(dict.fromkeys(_normalize_suffix(s) for s in suffixes))
        if not norm_suffixes:
            raise ValueError(f"格式 {fmt!r} 必须至少注册一个扩展名")

        with self._lock:
            existing = self._registrations.get(fmt)
            if existing is not None and not replace:
                raise ValueError(f"重复的资产格式键: {fmt!r}")

            for sfx in norm_suffixes:
                owner = self._suffix_map.get(sfx)
                if owner is not None and owner != fmt:
                    if not replace:
                        raise ValueError(
                            f"扩展名 {sfx!r} 已被格式 {owner!r} 注册，无法再次注册到 {fmt!r}"
                        )
                    raise ValueError(
                        f"扩展名 {sfx!r} 已被其他格式 {owner!r} 占用，请先注销该格式"
                    )

            if existing is not None and replace:
                for old_sfx in existing.suffixes:
                    if self._suffix_map.get(old_sfx) == fmt:
                        del self._suffix_map[old_sfx]

            reg = AssetFormatRegistration(
                asset_format=fmt,
                suffixes=norm_suffixes,
                reader=reader,
                chunk_reader=chunk_reader,
                description=description,
            )
            self._registrations[fmt] = reg
            for sfx in norm_suffixes:
                self._suffix_map[sfx] = fmt
            return reg

    def unregister(self, asset_format: FormatKey) -> bool:
        """注销指定格式及其扩展名映射"""
        fmt = _normalize_format_key(asset_format)
        with self._lock:
            reg = self._registrations.pop(fmt, None)
            if reg is None:
                return False
            for sfx in reg.suffixes:
                if self._suffix_map.get(sfx) == fmt:
                    del self._suffix_map[sfx]
            return True

    def has_format(self, asset_format: FormatKey) -> bool:
        fmt = _normalize_format_key(asset_format)
        with self._lock:
            return fmt in self._registrations

    def get(self, asset_format: FormatKey) -> Optional[AssetFormatRegistration]:
        fmt = _normalize_format_key(asset_format)
        with self._lock:
            return self._registrations.get(fmt)

    def formats(self) -> Tuple[FormatKey, ...]:
        with self._lock:
            return tuple(self._registrations.keys())

    def suffix_map(self) -> Dict[str, FormatKey]:
        with self._lock:
            return dict(self._suffix_map)

    def supports_chunked(self, asset_format: FormatKey) -> bool:
        reg = self.get(asset_format)
        return bool(reg and reg.supports_chunked)

    def get_chunk_reader(self, asset_format: FormatKey) -> Optional[ChunkReaderFn]:
        reg = self.get(asset_format)
        return reg.chunk_reader if reg is not None else None

    def detect_format(
        self,
        path: Union[str, Path],
        hint: Optional[FormatKey] = None,
    ) -> FormatKey:
        """识别资源格式；显式 hint 优先于文件扩展名"""
        if hint is not None:
            return hint
        suffix = Path(path).suffix.lower()
        with self._lock:
            fmt = self._suffix_map.get(suffix)
            supported = sorted(self._suffix_map.keys())
        if fmt is None:
            raise SceneError(
                f"不支持的文件格式: {suffix or '(无扩展名)'}",
                code="UNSUPPORTED_FORMAT",
                source=str(path),
                hint=f"支持的格式: {', '.join(supported)}",
            )
        return fmt

    def read(self, path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
        """同步读取三维场景资源，返回不依赖画布的 SceneAsset 纯数据对象"""
        opts = options or ReadOptions()
        src_path = Path(path)
        if not src_path.exists():
            raise SceneError(
                f"文件不存在: {src_path}",
                code="FILE_NOT_FOUND",
                source=str(src_path),
                asset_format=opts.format_hint,
            )
        if not src_path.is_file():
            raise SceneError(
                f"路径不是文件: {src_path}",
                code="NOT_A_FILE",
                source=str(src_path),
                asset_format=opts.format_hint,
            )

        fmt = self.detect_format(src_path, opts.format_hint)
        lookup_key = fmt if isinstance(fmt, AssetFormat) else _normalize_format_key(fmt)
        with self._lock:
            reg = self._registrations.get(lookup_key)
        if reg is None:
            raise SceneError(
                f"不支持的资源格式: {fmt}",
                code="UNSUPPORTED_FORMAT",
                source=str(src_path),
                asset_format=fmt,
            )

        try:
            return reg.reader(src_path, opts)
        except (SceneError, ValueError):
            raise
        except OSError as exc:
            raise SceneError(
                f"读取文件失败: {exc}",
                code="IO_ERROR",
                source=str(src_path),
                asset_format=fmt,
            ) from exc


def create_default_registry() -> AssetRegistry:
    """构建仅包含五类内置格式读取器的独立注册表"""
    registry = AssetRegistry()
    # 按 M12.2 迁移顺序注册：STL -> IMAGE -> PLY -> PCD -> GLB
    registry.register(
        AssetFormat.STL,
        (".stl",),
        _read_stl,
        description="STL 三角网格（ASCII / Binary）",
    )
    registry.register(
        AssetFormat.IMAGE,
        (".png", ".jpg", ".jpeg", ".bmp"),
        _read_image,
        description="三维图片平面（PNG / JPG / JPEG / BMP）",
    )
    registry.register(
        AssetFormat.PLY,
        (".ply",),
        _read_ply,
        description="PLY 网格（ASCII / Binary LE/BE）",
    )
    registry.register(
        AssetFormat.PCD,
        (".pcd",),
        _read_pcd,
        chunk_reader=_read_pcd_chunks,
        description="PCD 点云（ASCII / Binary；未压缩 binary 支持分块流式；binary_compressed 可选 Open3D）",
    )
    registry.register(
        AssetFormat.GLB,
        (".glb",),
        _read_glb,
        description="静态 glTF 2.0 二进制网格",
    )
    return registry


default_registry = create_default_registry()
_FORMAT_BY_SUFFIX: Dict[str, FormatKey] = default_registry._suffix_map


def get_reader_registry() -> AssetRegistry:
    """返回默认全局读取器注册表"""
    return default_registry


def register_reader(
    asset_format: FormatKey,
    suffixes: Iterable[str],
    reader: ReaderFn,
    *,
    chunk_reader: Optional[ChunkReaderFn] = None,
    description: str = "",
    replace: bool = False,
) -> AssetFormatRegistration:
    """在默认注册表上注册新的资产格式读取器"""
    return default_registry.register(
        asset_format,
        suffixes,
        reader,
        chunk_reader=chunk_reader,
        description=description,
        replace=replace,
    )


def unregister_reader(asset_format: FormatKey) -> bool:
    """从默认注册表移除指定格式读取器"""
    return default_registry.unregister(asset_format)


def supports_chunked_read(asset_format: FormatKey) -> bool:
    """查询格式是否已注册可选分块读取能力（M15 预留）"""
    return default_registry.supports_chunked(asset_format)


def detect_asset_format(
    path: Union[str, Path],
    hint: Optional[FormatKey] = None,
) -> FormatKey:
    """识别资源格式；显式 hint 优先于文件扩展名"""
    return default_registry.detect_format(path, hint)


def read_asset(path: Union[str, Path], options: Optional[ReadOptions] = None) -> SceneAsset:
    """
    同步读取三维场景资源，返回不依赖画布的 SceneAsset 纯数据对象。

    内置支持格式：PCD / STL / PLY / GLB / PNG / JPG / JPEG / BMP。
    """
    return default_registry.read(path, options)
