# coding:utf-8
"""Platform backdrop adapter delegating native DWM/WCA calls to qframelesswindow_liber.

All ctypes, DWM, WCA, and native backdrop writes live in the window package
(`qframelesswindow_liber.windows.backdrop.apply_backdrop`). This module only
normalizes results, lazy-loads on Windows, and supports test/parallel injection.
"""

from contextlib import contextmanager
from dataclasses import dataclass
import sys
from typing import Any, Callable, Optional


VALID_BACKDROP_MODES = frozenset({"solid", "mica", "mica_alt", "acrylic"})

EXPECTED_DWM_BACKDROP_READBACK = {
    "solid": 1,     # DWMSBT_NONE
    "mica": 2,      # DWMSBT_MAINWINDOW
    "acrylic": 3,   # DWMSBT_TRANSIENTWINDOW
    "mica_alt": 4,  # DWMSBT_TABBEDWINDOW
}


@dataclass(frozen=True)
class BackdropResult:
    """Contract-compatible result returned by the backdrop adapter."""

    accepted: bool
    backend: str
    readback: Optional[int] = None
    reason: str = ""
    code: int = 0


_injected_applier: Optional[Callable[..., Any]] = None
_injected_forgetter: Optional[Callable[[int], Any]] = None


def set_backdrop_applier(
    applier: Optional[Callable[..., Any]],
    *,
    forgetter: Optional[Callable[[int], Any]] = None,
) -> None:
    """Install (or clear with None) a global backdrop applier (and optional hwnd forgetter)."""
    global _injected_applier, _injected_forgetter
    _injected_applier = applier
    _injected_forgetter = forgetter


def get_backdrop_applier() -> Optional[Callable[..., Any]]:
    """Return the currently injected global backdrop applier, if any."""
    return _injected_applier


@contextmanager
def override_backdrop_applier(
    applier: Optional[Callable[..., Any]],
    *,
    forgetter: Optional[Callable[[int], Any]] = None,
):
    """Temporarily override the global backdrop applier within a with-block."""
    prev_app = _injected_applier
    prev_fgt = _injected_forgetter
    set_backdrop_applier(applier, forgetter=forgetter)
    try:
        yield
    finally:
        set_backdrop_applier(prev_app, forgetter=prev_fgt)


def _load_window_package_applier() -> Optional[Callable[..., Any]]:
    """Lazily resolve qframelesswindow_liber.windows.backdrop.apply_backdrop on Windows."""
    if sys.platform != "win32":
        return None
    try:
        from qframelesswindow_liber.windows.backdrop import apply_backdrop

        return apply_backdrop
    except Exception:
        return None


def _load_window_package_forgetter() -> Optional[Callable[[int], Any]]:
    """Lazily resolve qframelesswindow_liber.windows.backdrop.forget_hwnd on Windows."""
    if sys.platform != "win32":
        return None
    try:
        from qframelesswindow_liber.windows.backdrop import forget_hwnd

        return forget_hwnd
    except Exception:
        return None


def forget_native_hwnd(
    hwnd: int,
    *,
    forgetter: Optional[Callable[[int], Any]] = None,
) -> None:
    """Notify the native window package to drop tracked state for a stale/destroyed HWND."""
    try:
        hwnd_int = int(hwnd)
    except Exception:
        return
    if hwnd_int <= 0:
        return
    fn = forgetter if forgetter is not None else (_injected_forgetter or _load_window_package_forgetter())
    if fn is None:
        return
    try:
        fn(hwnd_int)
    except Exception:
        pass


def has_native_backdrop_api(applier: Optional[Callable[..., Any]] = None) -> bool:
    """Return True if an explicit applier or window-package backdrop API is available."""
    if applier is not None or _injected_applier is not None:
        return True
    return _load_window_package_applier() is not None


def _coerce_backdrop_result(raw: Any) -> BackdropResult:
    """Coerce a window-package dataclass (or compatible mapping/object) to BackdropResult."""
    if isinstance(raw, BackdropResult):
        return raw
    if isinstance(raw, dict):
        accepted = bool(raw.get("accepted", False))
        backend = str(raw.get("backend", "unknown"))
        rb = raw.get("readback", None)
        reason = str(raw.get("reason", ""))
        code = int(raw.get("code", 0))
        return BackdropResult(
            accepted=accepted,
            backend=backend,
            readback=int(rb) if rb is not None else None,
            reason=reason,
            code=code,
        )

    accepted = bool(getattr(raw, "accepted", False))
    backend = str(getattr(raw, "backend", "unknown"))
    rb = getattr(raw, "readback", None)
    reason = str(getattr(raw, "reason", ""))
    code = int(getattr(raw, "code", 0))
    return BackdropResult(
        accepted=accepted,
        backend=backend,
        readback=int(rb) if rb is not None else None,
        reason=reason,
        code=code,
    )


def apply_native_backdrop(
    hwnd: int,
    mode: str,
    *,
    dark: bool = False,
    applier: Optional[Callable[..., Any]] = None,
) -> BackdropResult:
    """Invoke the window package's backdrop contract for `(hwnd, mode, *, dark=False)`."""
    mode_str = str(mode or "").strip().lower()
    if mode_str not in VALID_BACKDROP_MODES:
        return BackdropResult(
            accepted=False,
            backend="invalid",
            readback=None,
            reason=f"invalid_mode:{mode_str}",
            code=-1,
        )

    try:
        hwnd_int = int(hwnd)
    except Exception:
        hwnd_int = 0

    if hwnd_int <= 0:
        return BackdropResult(
            accepted=False,
            backend="none",
            readback=None,
            reason="invalid_hwnd",
            code=-1,
        )

    fn = applier if applier is not None else (_injected_applier or _load_window_package_applier())
    if fn is None:
        if sys.platform != "win32":
            return BackdropResult(
                accepted=(mode_str == "solid"),
                backend="solid" if mode_str == "solid" else "unsupported",
                readback=None,
                reason="" if mode_str == "solid" else "unsupported_platform",
                code=0 if mode_str == "solid" else -1,
            )
        return BackdropResult(
            accepted=False,
            backend="unavailable",
            readback=None,
            reason="backdrop_api_unavailable",
            code=-1,
        )

    try:
        raw = fn(hwnd_int, mode_str, dark=bool(dark))
        return _coerce_backdrop_result(raw)
    except Exception as exc:
        return BackdropResult(
            accepted=False,
            backend="error",
            readback=None,
            reason=f"exception:{exc}",
            code=-1,
        )
