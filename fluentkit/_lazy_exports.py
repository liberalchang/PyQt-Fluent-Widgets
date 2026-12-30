"""Shared helpers for PEP 562 module-level lazy exports."""

from __future__ import annotations

import importlib
import importlib.util
from collections.abc import Iterable, Mapping


def build_lazy_map(
    groups: Mapping[str, Iterable[str]],
    modules: Iterable[str] = (),
) -> dict[str, tuple[str, str | None]]:
    """Build a `{export_name: (module_path, attr_name_or_None)}` table.

    `groups` maps a relative or absolute module path to the symbols re-exported
    from it. `modules` lists submodule names exported as module objects
    (`'.<name>' -> None`).
    """
    table: dict[str, tuple[str, str | None]] = {}
    for mod_name in modules:
        table[mod_name] = (f".{mod_name}", None)
    for mod_path, names in groups.items():
        for name in names:
            table[name] = (mod_path, name)
    return table


def extend_lazy_map(
    target: dict[str, tuple[str, str | None]],
    base_package: str,
    source_map: Mapping[str, tuple[str, str | None]],
    *,
    exclude: Iterable[str] = (),
) -> None:
    """Merge `source_map` into `target` with relative paths resolved to `base_package`."""
    skip = set(exclude)
    for name, (mod_path, attr_name) in source_map.items():
        if name in skip:
            continue
        if mod_path.startswith("."):
            mod_path = importlib.util.resolve_name(mod_path, base_package)
        target[name] = (mod_path, attr_name)


def resolve_lazy(
    package_name: str,
    package_globals: dict,
    lazy_map: Mapping[str, tuple[str, str | None]],
    name: str,
):
    """Resolve and cache a lazily exported attribute or submodule."""
    spec = lazy_map.get(name)
    if spec is None:
        raise AttributeError(f"module {package_name!r} has no attribute {name!r}")
    mod_path, attr_name = spec
    mod = importlib.import_module(mod_path, package_name)
    value = mod if attr_name is None else getattr(mod, attr_name)
    package_globals[name] = value
    return value


def lazy_dir(
    package_globals: Mapping[str, object],
    lazy_map: Mapping[str, tuple[str, str | None]],
    extra: Iterable[str] = (),
) -> list:
    """Return sorted directory entries including lazy exports."""
    names = set(package_globals) | set(lazy_map)
    if extra:
        names.update(extra)
    return sorted(names)
