# coding:utf-8
"""
M12.1 公共兼容清单生成与回归校验脚本

用法：
    # 生成清单快照
    python -B scripts/check_public_api.py --write tests/fixtures/m12_public_api_manifest.json

    # 校验当前代码（完整环境 + 子进程模拟精简环境）
    python -B scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json
"""

import argparse
import ast
from enum import Enum
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_SCHEMA_VERSION = 1

# 明确记录为历史/待确认导出的常见前缀或名称（不据此删除，仅做分类标记）
_COMPAT_ALIAS_NAMES = {
    "vispy",
}

_PUBLIC_SINGLETONS_AND_CONSTANTS = {
    "ALERT",
    "DENSITY_METRICS",
    "MOTION_DURATIONS",
    "VISPY_AVAILABLE",
    "designTokens",
    "qconfig",
    "qrouter",
}

# 因 acrylic_label 导入 common.image_utils 产生副作用，仅在 numpy+PIL 存在时泄露进顶层 __all__
_CONDITIONAL_LEAK_OPTIONAL = {
    "image_utils": "numpy+PIL",
}


def _symbol_kind(obj: Any) -> str:
    if inspect.ismodule(obj):
        return "module"
    if inspect.isclass(obj):
        if issubclass(obj, Enum):
            return "enum"
        return "class"
    if callable(obj):
        return "function"
    return "value"


def _canonical_module_and_attr(name: str, obj: Any, optional: Optional[str]) -> Tuple[str, str]:
    if inspect.ismodule(obj):
        return obj.__name__, ""
    mod_name = getattr(obj, "__module__", None)
    qual_name = getattr(obj, "__qualname__", None) or getattr(obj, "__name__", None)
    if mod_name:
        attr = name
        if qual_name and "." not in qual_name:
            attr = qual_name
        return str(mod_name), str(attr)
    if optional == "numpy":
        return "qfluentwidgets.components.vispy", name
    return "qfluentwidgets", name


def _classify_stability(name: str, kind: str, mod_name: str, optional: Optional[str]) -> str:
    if name in _CONDITIONAL_LEAK_OPTIONAL:
        return "legacy_review"
    if name in _COMPAT_ALIAS_NAMES:
        return "compat_alias"
    if name in _PUBLIC_SINGLETONS_AND_CONSTANTS:
        return "public"
    if optional == "numpy":
        # M7/Vispy 正式导出
        if kind in ("class", "enum", "function"):
            return "public"
        return "legacy_review"
    if mod_name.startswith("qfluentwidgets."):
        if kind in ("class", "enum"):
            return "public"
        if kind == "function" and not name.startswith("_"):
            return "public"
        if kind == "module":
            return "compat_alias"
    # 来自外部包或顶层值常量，标记为待确认历史导出（迁移期保留，不批量删除）
    return "legacy_review"


def _safe_signature(obj: Any) -> Optional[str]:
    if inspect.ismodule(obj):
        return None
    if not (inspect.isclass(obj) or callable(obj)):
        return None
    try:
        target = obj.__init__ if inspect.isclass(obj) and obj is not object else obj
        sig = str(inspect.signature(target))
    except (TypeError, ValueError):
        return None
    # 去掉易变的内存地址（例如默认值为 object 实例时）
    if " at 0x" in sig:
        return None
    return sig


def build_manifest() -> Dict[str, Any]:
    """收集当前 qfluentwidgets 顶层与 Vispy 资产模块的公共 API 清单"""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    import qfluentwidgets as q
    import qfluentwidgets.components as components
    import qfluentwidgets.components.vispy as vispy_pkg
    import qfluentwidgets.components.vispy.assets as assets_pkg
    import qfluentwidgets.components.vispy.scene_assets as scene_assets_mod

    base_set = set(q._BASE_EXPORTS)
    vispy_set = set(q._VISPY_EXPORTS) | {"vispy"}

    entries: Dict[str, Dict[str, Any]] = {}
    for name in sorted(set(q.__all__) | vispy_set):
        if name in _CONDITIONAL_LEAK_OPTIONAL:
            optional = _CONDITIONAL_LEAK_OPTIONAL[name]
        elif name in vispy_set and name not in base_set:
            optional = "numpy"
        else:
            optional = None
        obj = getattr(q, name)
        kind = _symbol_kind(obj)
        mod_name, attr_name = _canonical_module_and_attr(name, obj, optional)
        stability = _classify_stability(name, kind, mod_name, optional)
        entries[name] = {
            "name": name,
            "module": mod_name,
            "attribute": attr_name,
            "kind": kind,
            "stability": stability,
            "optional": optional,
            "signature": _safe_signature(obj),
        }

    stability_counts: Dict[str, int] = {}
    for item in entries.values():
        key = item["stability"]
        stability_counts[key] = stability_counts.get(key, 0) + 1

    # 记录 scene_assets 与 assets.* 兼容门面映射
    scene_assets_exports = sorted(scene_assets_mod.__all__)
    assets_exports = sorted(assets_pkg.__all__)
    shared_asset_symbols = sorted(set(scene_assets_exports) & set(assets_exports))

    return {
        "schemaVersion": MANIFEST_SCHEMA_VERSION,
        "packageVersion": q.__version__,
        "summary": {
            "topLevelAllCount": len(q.__all__),
            "baseExportsCount": len(q._BASE_EXPORTS),
            "vispyExportsCount": len(q._VISPY_EXPORTS),
            "componentsAllCount": len(components.__all__),
            "vispyPackageAllCount": len(vispy_pkg.__all__),
            "stabilityCounts": stability_counts,
        },
        "topLevel": entries,
        "vispyAssets": {
            "legacyModule": "qfluentwidgets.components.vispy.scene_assets",
            "newPackage": "qfluentwidgets.components.vispy.assets",
            "legacyAll": scene_assets_exports,
            "newAll": assets_exports,
            "identityRequired": shared_asset_symbols,
        },
        "knownExportFindings": [
            {
                "symbol": "image_utils",
                "issue": "conditional_module_leak",
                "owner": "M11.2 / 顶层导出整合",
                "detail": (
                    "acrylic_label.py 导入 common.image_utils 会在 qfluentwidgets.common 绑定子模块属性，"
                    "随后 qfluentwidgets/__init__.py 执行 from .common import * 时将其泄露到顶层 __all__。"
                    "精简环境（无 numpy/PIL）不含该符号，完整环境包含该符号。"
                ),
            },
        ],
    }


def _check_minimal_env_subprocess(manifest: Dict[str, Any]) -> List[str]:
    """在独立子进程模拟精简环境（屏蔽 numpy/vispy/open3d/PIL）验证导入契约"""
    repo_str = str(REPO_ROOT)
    base_names = sorted(
        k for k, v in manifest["topLevel"].items() if v["optional"] is None
    )
    vispy_names = sorted(
        k for k, v in manifest["topLevel"].items() if v["optional"] == "numpy"
    )
    conditional_leak_names = sorted(
        k for k, v in manifest["topLevel"].items() if v["optional"] == "numpy+PIL"
    )
    code = (
        "import importlib.abc, json, os, sys\n"
        "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
        "BLOCKED = {'numpy', 'vispy', 'open3d', 'PIL'}\n"
        "class Blocker(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, name, path, target=None):\n"
        "        if name.split('.')[0] in BLOCKED:\n"
        "            raise ModuleNotFoundError(f'blocked optional dep: {name}')\n"
        "        return None\n"
        "sys.meta_path.insert(0, Blocker())\n"
        f"sys.path.insert(0, {repo_str!r})\n"
        "ns = {}\n"
        "exec('from qfluentwidgets import *', ns)\n"
        "import qfluentwidgets as q\n"
        "errors = []\n"
        f"base_names = {base_names!r}\n"
        f"vispy_names = {vispy_names!r}\n"
        f"conditional_leak_names = {conditional_leak_names!r}\n"
        "for name in base_names:\n"
        "    if name not in q.__all__:\n"
        "        errors.append(f'minimal missing from __all__: {name}')\n"
        "    if name not in ns:\n"
        "        errors.append(f'minimal wildcard missing: {name}')\n"
        "for name in vispy_names:\n"
        "    if name in q.__all__:\n"
        "        errors.append(f'minimal unexpectedly exposes optional symbol in __all__: {name}')\n"
        "    if name not in dir(q):\n"
        "        errors.append(f'minimal dir() missing lazy symbol: {name}')\n"
        "for name in conditional_leak_names:\n"
        "    if name in q.__all__:\n"
        "        errors.append(f'minimal unexpectedly exposes conditional leak symbol: {name}')\n"
        "    if name in dir(q):\n"
        "        errors.append(f'minimal dir() unexpectedly exposes conditional symbol: {name}')\n"
        "for dep in ('vispy', 'open3d'):\n"
        "    if dep in sys.modules:\n"
        "        errors.append(f'minimal eagerly loaded {dep}')\n"
        "try:\n"
        "    _ = getattr(q, 'VispySceneView')\n"
        "    errors.append('minimal accessing VispySceneView did not fail')\n"
        "except (ImportError, ModuleNotFoundError) as exc:\n"
        "    if 'numpy' not in str(exc).lower():\n"
        "        errors.append(f'minimal missing numpy hint in error: {exc}')\n"
        "print(json.dumps({'ok': not errors, 'errors': errors, 'allCount': len(q.__all__)}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        return [f"精简环境子进程失败: {proc.stderr.strip() or proc.stdout.strip()}"]
    try:
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return [f"精简环境子进程输出无法解析: {proc.stdout!r}"]
    return list(payload.get("errors", []))


def _check_dependency_direction() -> List[str]:
    """用 AST 静态校验 assets/ 包的严格向下依赖方向"""
    assets_dir = REPO_ROOT / "qfluentwidgets" / "components" / "vispy" / "assets"
    errors: List[str] = []
    forbidden_reader_refs = (
        "scene_view",
        "layer_panel",
        "scene_property_panel",
        "scene_overlays",
        "measure_tool",
        "scene_assets",
        "registry",
        "vispy",
    )
    for py_file in sorted(assets_dir.rglob("*.py")):
        rel = py_file.relative_to(assets_dir).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        is_reader = rel.startswith("readers/") and rel != "readers/__init__.py"
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if is_reader:
                    if mod == "registry" or mod.endswith(".registry"):
                        errors.append(f"{rel}: reader 禁止导入 registry ({mod})")
                    for bad in forbidden_reader_refs:
                        if mod == bad or f".{bad}" in mod:
                            errors.append(f"{rel}: reader 禁止反向依赖 {mod}")
                    if mod.startswith("PySide6.QtWidgets"):
                        errors.append(f"{rel}: reader 禁止导入 QtWidgets ({mod})")
                elif rel != "__init__.py" and "scene_assets" in mod:
                    errors.append(f"{rel}: assets 包内部禁止导入旧入口 {mod}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if is_reader and (
                        alias.name == "vispy"
                        or alias.name.startswith("vispy.")
                        or "scene_view" in alias.name
                        or "scene_assets" in alias.name
                    ):
                        errors.append(f"{rel}: reader 禁止导入 {alias.name}")
                    elif "scene_assets" in alias.name:
                        errors.append(f"{rel}: assets 包内部禁止导入旧入口 {alias.name}")
    return errors


def verify_manifest(manifest: Dict[str, Any], *, check_minimal: bool = True) -> Dict[str, Any]:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    errors: List[str] = []
    warnings: List[str] = []

    import qfluentwidgets as q
    import qfluentwidgets.components.vispy.assets as assets_pkg
    import qfluentwidgets.components.vispy.scene_assets as scene_assets_mod

    top_dir = set(dir(q))
    top_all = set(q.__all__)

    # 1. 核对顶层清单（完整环境）
    expected_top = manifest.get("topLevel", {})
    for name, meta in expected_top.items():
        if name not in top_all:
            errors.append(f"顶层 __all__ 缺少符号: {name}")
        if name not in top_dir:
            errors.append(f"顶层 dir() 缺少符号: {name}")
        if not hasattr(q, name):
            errors.append(f"顶层无法解析符号: {name}")
            continue
        obj = getattr(q, name)
        actual_kind = _symbol_kind(obj)
        if actual_kind != meta["kind"]:
            errors.append(f"符号 {name} 类型变化: 期望 {meta['kind']}，实际 {actual_kind}")

    extra_all = sorted(top_all - set(expected_top.keys()))
    if extra_all:
        warnings.append(f"顶层新增符号（尚未收录清单）: {', '.join(extra_all)}")

    # 2. 核对通配导入
    wildcard_ns: Dict[str, Any] = {}
    exec("from qfluentwidgets import *", wildcard_ns)
    missing_wildcard = sorted(top_all - set(wildcard_ns.keys()))
    if missing_wildcard:
        errors.append(f"通配导入缺少 __all__ 符号: {', '.join(missing_wildcard)}")

    # 3. 核对 scene_assets 与 assets.* 对象身份一致
    identity_required = manifest.get("vispyAssets", {}).get("identityRequired", [])
    for sym in identity_required:
        if not hasattr(scene_assets_mod, sym):
            errors.append(f"scene_assets 缺少兼容符号: {sym}")
            continue
        if not hasattr(assets_pkg, sym):
            errors.append(f"assets 包缺少符号: {sym}")
            continue
        if getattr(scene_assets_mod, sym) is not getattr(assets_pkg, sym):
            # read_asset 是 compat wrapper，允许包裹，其余必须严格同一对象
            if sym != "read_asset":
                errors.append(f"scene_assets.{sym} 与 assets.{sym} 不是同一对象")

    # 4. 核对 assets 包依赖方向
    errors.extend(_check_dependency_direction())

    # 5. 精简环境子进程核对
    if check_minimal:
        errors.extend(_check_minimal_env_subprocess(manifest))

    # 6. 记录普通导入时图像/三维栈预热情况（供 M11 对照，不越界改动 __init__.py）
    probe_code = (
        "import json, os, sys\n"
        "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
        f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
        "from qfluentwidgets import PushButton\n"
        "loaded = {m: (m in sys.modules) for m in ('numpy', 'vispy', 'open3d', 'PIL')}\n"
        "print(json.dumps(loaded))\n"
    )
    probe = subprocess.run(
        [sys.executable, "-B", "-c", probe_code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    eager_loaded: Dict[str, bool] = {}
    if probe.returncode == 0 and probe.stdout.strip():
        eager_loaded = json.loads(probe.stdout.strip().splitlines()[-1])
        for mod in ("vispy", "open3d"):
            if eager_loaded.get(mod):
                errors.append(f"基础控件导入意外预热了 {mod}")
    else:
        warnings.append("未能采集基础控件导入依赖快照")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checkedTopLevel": len(expected_top),
        "checkedIdentity": len(identity_required),
        "eagerLoadedOnBaseImport": eager_loaded,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="M12.1 公共兼容清单生成与校验工具")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", type=Path, help="生成清单 JSON 文件")
    group.add_argument("--verify", type=Path, help="依据清单 JSON 文件执行校验")
    parser.add_argument("--skip-minimal", action="store_true", help="跳过精简环境子进程校验")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
    args = parser.parse_args(argv)

    if args.write is not None:
        manifest = build_manifest()
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        if args.json:
            print(json.dumps({"written": str(args.write), "summary": manifest["summary"]}, ensure_ascii=False))
        else:
            s = manifest["summary"]
            print(
                f"已写入 {args.write}：顶层 {s['topLevelAllCount']} 项 "
                f"(base={s['baseExportsCount']}, vispy={s['vispyExportsCount']}, "
                f"stability={s['stabilityCounts']})"
            )
        return 0

    manifest = json.loads(args.verify.read_text(encoding="utf-8"))
    report = verify_manifest(manifest, check_minimal=not args.skip_minimal)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "通过" if report["ok"] else "失败"
        print(
            f"兼容清单校验{status}：核对顶层 {report['checkedTopLevel']} 项，"
            f"身份一致 {report['checkedIdentity']} 项，"
            f"基础导入预热={report['eagerLoadedOnBaseImport']}"
        )
        for w in report["warnings"]:
            print(f"[警告] {w}")
        for e in report["errors"]:
            print(f"[错误] {e}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
