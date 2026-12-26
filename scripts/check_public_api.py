# coding:utf-8
"""
M12.1 公共兼容清单生成与回归校验脚本

用法：
    # 生成清单快照
    python -B scripts/check_public_api.py --write tests/fixtures/m12_public_api_manifest.json

    # 校验当前代码（完整环境 + 子进程模拟精简环境 + PEP 561 类型声明检查）
    python -B scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json

    # 导出完整类型覆盖率报告
    python -B scripts/check_public_api.py --verify tests/fixtures/m12_public_api_manifest.json --typing-report typing.json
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


def _parse_setup_package_data(setup_path: Path) -> Dict[str, Any]:
    """静态解析 setup.py 中 package_data / exclude_package_data 配置，不执行 setup()。"""
    tree = ast.parse(setup_path.read_text(encoding="utf-8"), filename=str(setup_path))
    result: Dict[str, Any] = {
        "packageData": {},
        "excludePackageData": {},
        "hasIncludePackageData": None,
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_setup_call = (
            (isinstance(func, ast.Name) and func.id == "setup")
            or (isinstance(func, ast.Attribute) and func.attr == "setup")
        )
        if not is_setup_call:
            continue
        for kw in node.keywords:
            if kw.arg == "package_data":
                try:
                    result["packageData"] = ast.literal_eval(kw.value)
                except (ValueError, SyntaxError):
                    result["packageData"] = {}
            elif kw.arg == "exclude_package_data":
                try:
                    result["excludePackageData"] = ast.literal_eval(kw.value)
                except (ValueError, SyntaxError):
                    result["excludePackageData"] = {}
            elif kw.arg == "include_package_data":
                try:
                    result["hasIncludePackageData"] = ast.literal_eval(kw.value)
                except (ValueError, SyntaxError):
                    result["hasIncludePackageData"] = None
    return result


def _collect_pyi_stubs() -> Tuple[Dict[str, set], List[str], List[str]]:
    """扫描 qfluentwidgets/ 下所有 .pyi 存根文件，校验语法并提取顶层声明符号。"""
    pkg_root = REPO_ROOT / "qfluentwidgets"
    stubs_by_module: Dict[str, set] = {}
    stub_files: List[str] = []
    errors: List[str] = []

    for pyi_path in sorted(pkg_root.rglob("*.pyi")):
        rel_posix = pyi_path.relative_to(REPO_ROOT).as_posix()
        stub_files.append(rel_posix)
        try:
            tree = ast.parse(pyi_path.read_text(encoding="utf-8"), filename=str(pyi_path))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            errors.append(f"类型存根解析失败 {rel_posix}: {exc}")
            continue

        rel_no_suffix = pyi_path.relative_to(REPO_ROOT).with_suffix("")
        parts = list(rel_no_suffix.parts)
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        mod_name = ".".join(parts)

        declared = set()
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                declared.add(node.name)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        declared.add(target.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                declared.add(node.target.id)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    declared.add(alias.asname or alias.name)
        stubs_by_module[mod_name] = declared

    return stubs_by_module, stub_files, errors


def _check_py_typed_and_packaging() -> Tuple[Dict[str, Any], List[str]]:
    """检查 PEP 561 py.typed 标记存在且被 setup.py package_data 打包。"""
    errors: List[str] = []
    py_typed_path = REPO_ROOT / "qfluentwidgets" / "py.typed"
    exists = py_typed_path.is_file()
    valid_marker = False
    marker_text = ""

    if not exists:
        errors.append("缺少 PEP 561 标记文件: qfluentwidgets/py.typed")
    else:
        try:
            marker_text = py_typed_path.read_text(encoding="utf-8")
            stripped_lines = [
                line.strip()
                for line in marker_text.splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
            # PEP 561 允许空文件或仅含 "partial"
            if not stripped_lines or stripped_lines == ["partial"]:
                valid_marker = True
            else:
                errors.append(
                    f"qfluentwidgets/py.typed 内容不符合 PEP 561 约定: {stripped_lines!r}"
                )
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"无法读取 qfluentwidgets/py.typed: {exc}")

    setup_path = REPO_ROOT / "setup.py"
    pkg_info = _parse_setup_package_data(setup_path) if setup_path.is_file() else {}
    qfw_data = list(pkg_info.get("packageData", {}).get("qfluentwidgets", []))
    qfw_exclude = list(pkg_info.get("excludePackageData", {}).get("qfluentwidgets", []))
    all_exclude = list(pkg_info.get("excludePackageData", {}).get("", []))

    packaged = "py.typed" in qfw_data or any(p in qfw_data for p in ("*.typed", "*"))
    excluded = any(
        pat in ("py.typed", "*.typed", "*")
        for pat in (qfw_exclude + all_exclude)
    )
    if not packaged:
        errors.append("setup.py 的 package_data['qfluentwidgets'] 未声明 'py.typed'")
    if excluded:
        errors.append("setup.py 的 exclude_package_data 排除了 'py.typed'")

    return {
        "path": "qfluentwidgets/py.typed",
        "exists": exists,
        "validMarker": valid_marker,
        "isPartial": marker_text.strip() == "partial",
        "packagedInSetupPy": packaged and not excluded,
        "includePackageData": pkg_info.get("hasIncludePackageData"),
    }, errors


def _classify_symbol_typing(
    name: str,
    obj: Any,
    meta: Dict[str, Any],
    stubs_by_module: Dict[str, set],
) -> Tuple[str, str]:
    """返回 (status, detail_reason) 以统计公开 API 类型声明覆盖率。"""
    mod_name = meta.get("module", "")
    attr_name = meta.get("attribute", name)
    if name in stubs_by_module.get("qfluentwidgets", set()):
        return "stubbed", "top_level_pyi"
    if attr_name in stubs_by_module.get(mod_name, set()):
        return "stubbed", "module_pyi"

    kind = meta.get("kind", _symbol_kind(obj))
    if kind in ("enum", "module", "value"):
        return "exempt_non_callable", kind

    is_cls = kind == "class" and inspect.isclass(obj)
    if is_cls:
        if obj is object or obj.__init__ is object.__init__:
            return "exempt_no_custom_init", "object_init"
        target = obj.__init__
    else:
        target = obj

    try:
        sig = inspect.signature(target)
    except (TypeError, ValueError):
        return "exempt_uninspectable", "c_or_qt_signature_unavailable"

    params = [
        p for i, p in enumerate(sig.parameters.values())
        if not (i == 0 and p.name in ("self", "cls"))
    ]
    annotated_params = sum(
        1 for p in params if p.annotation is not inspect.Parameter.empty
    )
    has_return = sig.return_annotation is not inspect.Signature.empty

    if is_cls:
        if len(params) == 0:
            if has_return:
                return "annotated_full", "init_return_annotated"
            return "unannotated", "init_no_params_unannotated"
        if annotated_params == len(params):
            return "annotated_full", "init_all_params_annotated"
        if annotated_params > 0 or has_return:
            return "annotated_partial", f"init_{annotated_params}/{len(params)}_params"
        return "unannotated", f"init_0/{len(params)}_params"

    if annotated_params == len(params) and has_return:
        return "annotated_full", "func_full"
    if annotated_params > 0 or has_return:
        return "annotated_partial", f"func_{annotated_params}/{len(params)}_params_ret={int(has_return)}"
    return "unannotated", f"func_0/{len(params)}_params"


def check_typing_coverage(
    manifest: Optional[Dict[str, Any]] = None,
    *,
    include_details: bool = False,
) -> Dict[str, Any]:
    """执行 PEP 561 py.typed、打包配置、存根语法与公开 API 注解覆盖率检查。"""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    if manifest is None:
        manifest = build_manifest()

    import qfluentwidgets as q

    py_typed_info, errors = _check_py_typed_and_packaging()
    stubs_by_module, stub_files, stub_errors = _collect_pyi_stubs()
    errors.extend(stub_errors)

    counts: Dict[str, int] = {
        "stubbed": 0,
        "annotated_full": 0,
        "annotated_partial": 0,
        "unannotated": 0,
        "exempt_non_callable": 0,
        "exempt_no_custom_init": 0,
        "exempt_uninspectable": 0,
    }
    unannotated_by_module: Dict[str, int] = {}
    details: Dict[str, Dict[str, str]] = {}

    for name, meta in sorted(manifest.get("topLevel", {}).items()):
        if not hasattr(q, name):
            continue
        obj = getattr(q, name)
        status, reason = _classify_symbol_typing(name, obj, meta, stubs_by_module)
        counts[status] = counts.get(status, 0) + 1
        if status == "unannotated":
            mod = meta.get("module", "qfluentwidgets")
            unannotated_by_module[mod] = unannotated_by_module.get(mod, 0) + 1
        if include_details:
            details[name] = {
                "status": status,
                "reason": reason,
                "module": meta.get("module", ""),
                "kind": meta.get("kind", ""),
                "stability": meta.get("stability", ""),
            }

    inspectable_count = (
        counts["stubbed"]
        + counts["annotated_full"]
        + counts["annotated_partial"]
        + counts["unannotated"]
    )
    any_annotated_count = (
        counts["stubbed"] + counts["annotated_full"] + counts["annotated_partial"]
    )
    top_unannotated = [
        {"module": mod, "count": cnt}
        for mod, cnt in sorted(
            unannotated_by_module.items(), key=lambda kv: (-kv[1], kv[0])
        )[:10]
    ]

    report: Dict[str, Any] = {
        "ok": len(errors) == 0,
        "errors": errors,
        "pyTyped": py_typed_info,
        "stubFiles": stub_files,
        "counts": counts,
        "inspectableCount": inspectable_count,
        "anyAnnotatedCount": any_annotated_count,
        "anyAnnotatedRatio": round(any_annotated_count / inspectable_count, 4) if inspectable_count else 1.0,
        "fullAnnotatedRatio": round((counts["stubbed"] + counts["annotated_full"]) / inspectable_count, 4) if inspectable_count else 1.0,
        "exemptions": {
            "nonCallable": counts["exempt_non_callable"],
            "noCustomInit": counts["exempt_no_custom_init"],
            "uninspectable": counts["exempt_uninspectable"],
            "legacyUnannotatedNote": "历史迁移期未注解公开符号允许保留，后续按模块增量补齐注解或 .pyi 存根",
        },
        "topUnannotatedModules": top_unannotated,
        "rules": {
            "pyTyped": "qfluentwidgets/py.typed 存在、符合 PEP 561 且在 setup.py package_data['qfluentwidgets'] 中声明",
            "stubbed": "同名 .pyi 存根包含该符号的顶层声明且通过 AST 语法检查",
            "annotated_full": "函数需全部非 self/cls 参数与返回值均有注解；类 __init__ 有参时需全部非 self 参数有注解，无参时需 -> None",
            "annotated_partial": "至少存在一个参数或返回值注解但未达 annotated_full",
            "unannotated": "可检查签名但无任何类型注解（纳入历史豁免统计，不阻断既有兼容回归）",
            "exempt": "enum/module/value、继承 object.__init__ 的类、以及 C/Qt 扩展无法 inspect.signature 的符号",
        },
    }
    if include_details:
        report["details"] = details
    return report


def verify_manifest(
    manifest: Dict[str, Any],
    *,
    check_minimal: bool = True,
    check_typing: bool = True,
) -> Dict[str, Any]:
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

    # 7. PEP 561 py.typed 与公开 API 类型声明覆盖检查
    typing_report: Optional[Dict[str, Any]] = None
    if check_typing:
        typing_report = check_typing_coverage(manifest, include_details=False)
        errors.extend(typing_report["errors"])

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checkedTopLevel": len(expected_top),
        "checkedIdentity": len(identity_required),
        "eagerLoadedOnBaseImport": eager_loaded,
        "typing": typing_report,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="M12.1 公共兼容清单生成与校验工具")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", type=Path, help="生成清单 JSON 文件")
    group.add_argument("--verify", type=Path, help="依据清单 JSON 文件执行校验")
    parser.add_argument("--skip-minimal", action="store_true", help="跳过精简环境子进程校验")
    parser.add_argument("--skip-typing", action="store_true", help="跳过 py.typed 与类型覆盖率检查")
    parser.add_argument("--typing-report", type=Path, help="输出含逐项明细的类型覆盖率 JSON 报告")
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
    report = verify_manifest(
        manifest,
        check_minimal=not args.skip_minimal,
        check_typing=not args.skip_typing,
    )
    if args.typing_report is not None:
        detailed_typing = check_typing_coverage(manifest, include_details=True)
        args.typing_report.parent.mkdir(parents=True, exist_ok=True)
        args.typing_report.write_text(
            json.dumps(detailed_typing, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "通过" if report["ok"] else "失败"
        print(
            f"兼容清单校验{status}：核对顶层 {report['checkedTopLevel']} 项，"
            f"身份一致 {report['checkedIdentity']} 项，"
            f"基础导入预热={report['eagerLoadedOnBaseImport']}"
        )
        typing_info = report.get("typing")
        if typing_info is not None:
            c = typing_info["counts"]
            print(
                f"类型声明检查{'通过' if typing_info['ok'] else '失败'}："
                f"py.typed={typing_info['pyTyped']['exists']} "
                f"(packaged={typing_info['pyTyped']['packagedInSetupPy']})，"
                f"可检调用项={typing_info['inspectableCount']}，"
                f"完整={c['annotated_full']}，部分={c['annotated_partial']}，"
                f"存根={c['stubbed']}，未注解={c['unannotated']}，"
                f"豁免(非调用/无自定义init/不可检)="
                f"{c['exempt_non_callable']}/{c['exempt_no_custom_init']}/{c['exempt_uninspectable']}"
            )
        for w in report["warnings"]:
            print(f"[警告] {w}")
        for e in report["errors"]:
            print(f"[错误] {e}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
