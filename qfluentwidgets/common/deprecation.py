# coding:utf-8
"""Caller-locating deprecation warning helpers for migration periods (M12.1).

Design goals:
- Emit standard ``DeprecationWarning`` (or a caller-specified warning category)
  with ``stacklevel`` pointing at the caller rather than this helper.
- Deduplicate repeated warnings per process by default (``once=True``) to avoid
  spamming users or test logs.
- Record emitted keys only *after* ``warnings.warn`` returns so ``-W error``
  mode raises consistently on assertions instead of silently swallowing later
  calls.
- Provide ``reset_deprecation_warnings()`` for deterministic tests.
"""

from functools import wraps
from typing import Any, Callable, Optional, Set, Type, TypeVar
import warnings

F = TypeVar("F", bound=Callable[..., Any])

_EMITTED_WARNINGS: Set[str] = set()


def format_deprecation_message(
    old_name: str,
    replacement: Optional[str] = None,
    *,
    since: Optional[str] = None,
    remove_in: Optional[str] = None,
    details: Optional[str] = None,
) -> str:
    """Format a consistent deprecation message with optional migration hints."""
    parts = [f"{old_name} 已废弃"]
    if replacement:
        parts.append(f"请改用 {replacement}")
    meta = []
    if since:
        meta.append(f"自 {since} 起")
    if remove_in:
        meta.append(f"计划于 {remove_in} 移除")
    message = "，".join(parts)
    if meta:
        message = f"{message}（{'，'.join(meta)}）"
    if details:
        message = f"{message}。{details}"
    return message


def warn_deprecated(
    old_name: str,
    replacement: Optional[str] = None,
    *,
    since: Optional[str] = None,
    remove_in: Optional[str] = None,
    details: Optional[str] = None,
    stacklevel: int = 2,
    once: bool = True,
    key: Optional[str] = None,
    category: Type[Warning] = DeprecationWarning,
) -> bool:
    """Emit a deprecation warning aimed at the caller.

    Returns ``True`` if ``warnings.warn`` was invoked, or ``False`` if it was
    suppressed by per-process deduplication (``once=True``).
    """
    level = max(1, int(stacklevel))
    dedupe_key = key or f"{category.__module__}.{category.__qualname__}:{old_name}:{replacement or ''}"
    if once and dedupe_key in _EMITTED_WARNINGS:
        return False

    message = format_deprecation_message(
        old_name,
        replacement,
        since=since,
        remove_in=remove_in,
        details=details,
    )
    warnings.warn(message, category, stacklevel=level)
    if once:
        _EMITTED_WARNINGS.add(dedupe_key)
    return True


def warn_deprecated_attr(
    module_name: str,
    attr_name: str,
    replacement: Optional[str] = None,
    *,
    since: Optional[str] = None,
    remove_in: Optional[str] = None,
    details: Optional[str] = None,
    stacklevel: int = 3,
    once: bool = True,
    category: Type[Warning] = DeprecationWarning,
) -> bool:
    """Emit a warning from a module-level ``__getattr__`` compatibility hook.

    The default ``stacklevel=3`` skips ``warn_deprecated_attr`` and the module's
    ``__getattr__`` frame so the warning points directly at the importing or
    attribute-accessing caller.
    """
    return warn_deprecated(
        f"{module_name}.{attr_name}",
        replacement,
        since=since,
        remove_in=remove_in,
        details=details,
        stacklevel=stacklevel + 1,
        once=once,
        category=category,
    )


def deprecated(
    replacement: Optional[str] = None,
    *,
    name: Optional[str] = None,
    since: Optional[str] = None,
    remove_in: Optional[str] = None,
    details: Optional[str] = None,
    once: bool = True,
    category: Type[Warning] = DeprecationWarning,
) -> Callable[[F], F]:
    """Decorator marking a function or method as deprecated."""

    def decorator(func: F) -> F:
        old_name = name or f"{func.__module__}.{func.__qualname__}"

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            warn_deprecated(
                old_name,
                replacement,
                since=since,
                remove_in=remove_in,
                details=details,
                stacklevel=3,
                once=once,
                category=category,
            )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator


def deprecated_alias(
    old_name: str,
    target: F,
    *,
    replacement: Optional[str] = None,
    since: Optional[str] = None,
    remove_in: Optional[str] = None,
    details: Optional[str] = None,
    once: bool = True,
    category: Type[Warning] = DeprecationWarning,
) -> F:
    """Create a forwarding callable alias that warns and delegates to ``target``."""
    target_name = replacement or f"{target.__module__}.{target.__qualname__}"

    @wraps(target)
    def alias_wrapper(*args: Any, **kwargs: Any) -> Any:
        warn_deprecated(
            old_name,
            target_name,
            since=since,
            remove_in=remove_in,
            details=details,
            stacklevel=3,
            once=once,
            category=category,
        )
        return target(*args, **kwargs)

    return alias_wrapper  # type: ignore[return-value]


def reset_deprecation_warnings() -> None:
    """Clear the per-process deduplication cache (intended for tests)."""
    _EMITTED_WARNINGS.clear()


__all__ = [
    "format_deprecation_message",
    "warn_deprecated",
    "warn_deprecated_attr",
    "deprecated",
    "deprecated_alias",
    "reset_deprecation_warnings",
]
