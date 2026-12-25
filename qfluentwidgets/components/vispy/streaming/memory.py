# coding:utf-8
"""
进程内存与点云容量估算工具（无外部依赖）。

- Windows 上通过 ctypes 调用 GetProcessMemoryInfo 获取真实 WorkingSet 与 PeakWorkingSet
- 显存指标在无法查询时明确返回 {"status": "unmeasured", ...}，绝不伪造数值
"""

import ctypes
import sys
from typing import Any, Dict


if sys.platform == "win32":
    from ctypes import wintypes

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    _GetCurrentProcess = ctypes.windll.kernel32.GetCurrentProcess
    _GetCurrentProcess.restype = wintypes.HANDLE
    _GetProcessMemoryInfo = ctypes.windll.psapi.GetProcessMemoryInfo
    _GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_PROCESS_MEMORY_COUNTERS),
        wintypes.DWORD,
    ]
    _GetProcessMemoryInfo.restype = wintypes.BOOL


def query_process_memory() -> Dict[str, Any]:
    """查询当前进程工作集与峰值工作集（字节）。"""
    if sys.platform == "win32":
        try:
            counters = _PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            handle = _GetCurrentProcess()
            if _GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return {
                    "working_set_bytes": int(counters.WorkingSetSize),
                    "peak_working_set_bytes": int(counters.PeakWorkingSetSize),
                    "pagefile_bytes": int(counters.PagefileUsage),
                    "method": "win32_psapi",
                }
        except Exception as exc:  # pragma: no cover
            return {
                "working_set_bytes": None,
                "peak_working_set_bytes": None,
                "method": "unavailable",
                "reason": str(exc),
            }
    try:
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF)
        scale = 1 if sys.platform == "darwin" else 1024
        peak = int(usage.ru_maxrss * scale)
        return {
            "working_set_bytes": None,
            "peak_working_set_bytes": peak,
            "method": "posix_ru_maxrss",
        }
    except Exception as exc:
        return {
            "working_set_bytes": None,
            "peak_working_set_bytes": None,
            "method": "unavailable",
            "reason": str(exc),
        }


def query_gpu_memory_info() -> Dict[str, Any]:
    """查询可用显存信息；离屏或缺少驱动扩展时显式返回 unmeasured。"""
    return {
        "status": "unmeasured",
        "reason": "当前渲染后端未提供可靠的跨驱动显存查询接口（离屏/无原生 GL 扩展）",
    }


def estimate_pointcloud_bytes(
    num_points: int,
    *,
    has_rgb: bool = True,
    has_intensity: bool = False,
) -> Dict[str, Any]:
    """估算点云纯数组占用（不含 Python 对象、空间索引与显存拷贝）。"""
    n = max(0, int(num_points))
    xyz_bytes = n * 3 * 4
    rgb_bytes = n * 3 * 4 if has_rgb else 0
    intensity_bytes = n * 4 if has_intensity else 0
    single_bytes = xyz_bytes + rgb_bytes + intensity_bytes
    return {
        "num_points": n,
        "xyz_bytes": xyz_bytes,
        "rgb_bytes": rgb_bytes,
        "intensity_bytes": intensity_bytes,
        "single_copy_bytes": single_bytes,
        "double_copy_bytes": single_bytes * 2,
        "single_copy_mib": round(single_bytes / (1024.0 * 1024.0), 2),
        "double_copy_mib": round((single_bytes * 2) / (1024.0 * 1024.0), 2),
    }
