#!/usr/bin/env python3
# coding: utf-8
"""M10.1 资源一致性与公开入口检查脚本。

检查范围：
1. 主 QRC (`fluentkit/_rc/resource.qrc`)：XML 解析前缀/别名/相对路径、重复 URI、
   源文件存在性、Qt QFile 可读性、二进制逐字节比对、文本换行差异说明、基线数量对比。
2. 样式表枚举 (`FluentStyleSheet`)：浅/深两套样式可读性。
3. 图标枚举 (`FluentIcon` / `DrawIcon` / `AntDesignIcon`)：浅/深两主题路径存在性与 24×24 Pixmap 非空。
4. Hybrid 自注册 (`fluentkit/hybrid/resource_qml.qrc`)：独立新进程分别只导入窗口类、
   启动画面类以及显式导入 `resource_qml`，验证 4 个 QML 与 2 个 QSS 全部可读且内容一致。
5. Chat Web 资源：静态解析 `setup.py` 的 `package_data`，核对 31 个文件及 HTML/CSS 相对引用。
6. 可选 `--wheel <path>`：核对 wheel 归档内 Chat Web 资源、编译资源与静态版本模块完整无遗漏。
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

MAIN_QRC = REPO_ROOT / "fluentkit" / "_rc" / "resource.qrc"
HYBRID_QRC = REPO_ROOT / "fluentkit" / "hybrid" / "resource_qml.qrc"
SETUP_PY = REPO_ROOT / "setup.py"
CHAT_WEB_PKG_DIR = REPO_ROOT / "fluentkit" / "components" / "chat_web"

MAIN_BASELINE_COUNTS = {
    "icon": 1680,
    "qss": 84,
    "qm": 8,
    "html": 3,
}
HYBRID_BASELINE_COUNTS = {
    "qml": 4,
    "qss": 2,
}
CHAT_WEB_BASELINE_COUNT = 31

TEXT_EXTENSIONS = {
    ".qss",
    ".svg",
    ".html",
    ".js",
    ".css",
    ".qml",
    ".xml",
    ".json",
    ".txt",
}


@dataclass(frozen=True)
class QrcEntry:
    prefix: str
    rel_path: str
    alias: str | None
    uri: str
    source_path: Path


def parse_qrc(qrc_path: Path) -> tuple[list[QrcEntry], list[str]]:
    """使用 XML 解析 QRC 文件中的前缀、别名、相对路径与重复 URI。"""
    tree = ET.parse(qrc_path)
    root = tree.getroot()
    base_dir = qrc_path.parent
    entries: list[QrcEntry] = []
    seen: dict[str, Path] = {}
    duplicates: list[str] = []

    for qresource in root.findall("qresource"):
        raw_prefix = (qresource.get("prefix") or "/").strip()
        if not raw_prefix.startswith("/"):
            raw_prefix = "/" + raw_prefix
        norm_prefix = raw_prefix.rstrip("/")

        for file_el in qresource.findall("file"):
            rel_path = (file_el.text or "").strip().replace("\\", "/")
            alias = (file_el.get("alias") or "").strip().replace("\\", "/") or None
            resource_name = alias or rel_path
            uri = f":{norm_prefix}/{resource_name}" if norm_prefix else f":/{resource_name}"
            source_path = (base_dir / rel_path).resolve()

            if uri in seen:
                duplicates.append(uri)
            else:
                seen[uri] = source_path

            entries.append(
                QrcEntry(
                    prefix=norm_prefix.lstrip("/") or "/",
                    rel_path=rel_path,
                    alias=alias,
                    uri=uri,
                    source_path=source_path,
                )
            )

    return entries, duplicates


def _normalize_newlines(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def check_qrc_against_qt(
    qrc_path: Path,
    baseline_counts: dict[str, int] | None = None,
    count_mode: str = "prefix",
    strict_baseline: bool = False,
) -> dict[str, Any]:
    """核对 QRC 登记项与 Qt 运行时注册内容。"""
    from PySide6.QtCore import QFile

    entries, duplicates = parse_qrc(qrc_path)
    missing_sources: list[dict[str, str]] = []
    unreadable_uris: list[dict[str, str]] = []
    content_mismatches: list[dict[str, str]] = []
    newline_diffs: list[dict[str, str]] = []
    counts: dict[str, int] = {}

    for entry in entries:
        if count_mode == "ext":
            key = Path(entry.rel_path).suffix.lstrip(".").lower() or "other"
        else:
            key = entry.prefix
        counts[key] = counts.get(key, 0) + 1

        if not entry.source_path.is_file():
            missing_sources.append({"uri": entry.uri, "source": str(entry.source_path)})
            continue

        qfile = QFile(entry.uri)
        if not qfile.open(QFile.OpenModeFlag.ReadOnly):
            unreadable_uris.append({"uri": entry.uri, "source": str(entry.source_path)})
            continue
        try:
            qrc_bytes = bytes(qfile.readAll())
        finally:
            qfile.close()

        src_bytes = entry.source_path.read_bytes()
        if qrc_bytes != src_bytes:
            suffix = entry.source_path.suffix.lower()
            if suffix in TEXT_EXTENSIONS and _normalize_newlines(qrc_bytes) == _normalize_newlines(src_bytes):
                newline_diffs.append({
                    "uri": entry.uri,
                    "source": entry.rel_path,
                    "reason": "仅换行符差异（CRLF/LF），规范化后内容一致",
                })
            else:
                content_mismatches.append({
                    "uri": entry.uri,
                    "source": entry.rel_path,
                    "src_len": str(len(src_bytes)),
                    "qrc_len": str(len(qrc_bytes)),
                })

    baseline_diffs: dict[str, dict[str, int]] = {}
    if baseline_counts:
        for key in sorted(set(baseline_counts) | set(counts)):
            expected = baseline_counts.get(key, 0)
            actual = counts.get(key, 0)
            if expected != actual:
                baseline_diffs[key] = {"expected": expected, "actual": actual}

    ok = (
        not duplicates
        and not missing_sources
        and not unreadable_uris
        and not content_mismatches
        and (not strict_baseline or not baseline_diffs)
    )
    return {
        "ok": ok,
        "qrc": str(qrc_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "total": len(entries),
        "counts": counts,
        "baseline_diffs": baseline_diffs,
        "duplicates": duplicates,
        "missing_sources": missing_sources,
        "unreadable_uris": unreadable_uris,
        "content_mismatches": content_mismatches,
        "newline_diffs_count": len(newline_diffs),
        "newline_diffs": newline_diffs,
    }


def check_stylesheets() -> dict[str, Any]:
    """核对全部 FluentStyleSheet 在浅色与深色主题下均存在且可读。"""
    from PySide6.QtCore import QFile
    from fluentkit.common.config import Theme
    from fluentkit.common.style_sheet import FluentStyleSheet

    missing: list[dict[str, str]] = []
    checked = 0
    for sheet in FluentStyleSheet:
        for theme in (Theme.LIGHT, Theme.DARK):
            uri = sheet.path(theme)
            checked += 1
            if not QFile.exists(uri):
                missing.append({"sheet": sheet.name, "theme": theme.name, "uri": uri})

    return {
        "ok": not missing,
        "enum_count": len(FluentStyleSheet),
        "checked": checked,
        "missing": missing,
    }


def check_icons(size: int = 24) -> dict[str, Any]:
    """遍历 FluentIcon / DrawIcon / AntDesignIcon，验证深浅主题路径与 24×24 Pixmap。"""
    from PySide6.QtCore import QFile
    from fluentkit.common.config import Theme
    from fluentkit.common.icon import AntDesignIcon, DrawIcon, FluentIcon

    summary: dict[str, Any] = {}
    failures: list[dict[str, Any]] = []

    for enum_cls in (FluentIcon, DrawIcon, AntDesignIcon):
        cls_name = enum_cls.__name__
        cls_failures = 0
        for member in enum_cls:
            for theme in (Theme.LIGHT, Theme.DARK):
                uri = member.path(theme)
                exists = QFile.exists(uri)
                pixmap = member.icon(theme).pixmap(size, size)
                if not exists or pixmap.isNull():
                    cls_failures += 1
                    failures.append({
                        "enum": cls_name,
                        "member": member.name,
                        "value": member.value,
                        "theme": theme.name,
                        "uri": uri,
                        "exists": exists,
                        "pixmap_size": [pixmap.width(), pixmap.height()],
                        "is_null": pixmap.isNull(),
                    })
        summary[cls_name] = {
            "count": len(enum_cls),
            "checked": len(enum_cls) * 2,
            "failures": cls_failures,
        }

    return {
        "ok": not failures,
        "size": size,
        "summary": summary,
        "failures": failures,
    }


def check_hybrid_isolated(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """在独立子进程中分别验证 Hybrid 窗口、启动画面和显式资源导入。"""
    entries, duplicates = parse_qrc(HYBRID_QRC)
    uris = [e.uri for e in entries]
    scenarios = {
        "window_only": "from fluentkit.hybrid import FluentHybridWindow",
        "splash_only": "from fluentkit.hybrid import HybridSplashScreen",
        "explicit_resource": "from fluentkit.hybrid import FluentHybridWindow, resource_qml",
    }

    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    existing_py_path = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{repo_root}{os.pathsep}{existing_py_path}" if existing_py_path else str(repo_root)
    )

    results: dict[str, Any] = {}
    all_ok = not duplicates

    for name, import_stmt in scenarios.items():
        script = (
            "import json, sys\n"
            "from PySide6.QtCore import QFile\n"
            f"{import_stmt}\n"
            f"uris = {uris!r}\n"
            "status = {u: QFile.exists(u) for u in uris}\n"
            "loaded = 'fluentkit.hybrid.resource_qml' in sys.modules\n"
            "print(json.dumps({'resource_qml_loaded': loaded, 'uris': status}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            all_ok = False
            results[name] = {
                "ok": False,
                "returncode": proc.returncode,
                "stderr": proc.stderr.strip(),
            }
            continue

        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        missing = [u for u, ok in payload["uris"].items() if not ok]
        ok = payload["resource_qml_loaded"] and not missing
        if not ok:
            all_ok = False
        results[name] = {
            "ok": ok,
            "resource_qml_loaded": payload["resource_qml_loaded"],
            "missing": missing,
            "checked": len(payload["uris"]),
        }

    # 在当前进程显式导入后比对内容
    import fluentkit.hybrid.resource_qml  # noqa: F401
    content_check = check_qrc_against_qt(
        HYBRID_QRC,
        baseline_counts=HYBRID_BASELINE_COUNTS,
        count_mode="ext",
    )
    if not content_check["ok"]:
        all_ok = False

    return {
        "ok": all_ok,
        "duplicates": duplicates,
        "scenarios": results,
        "content_check": content_check,
    }


def extract_chat_web_patterns(setup_py: Path = SETUP_PY) -> list[str]:
    """静态解析 setup.py 中的 chat_web package_data 模式，不导入 Qt。"""
    source = setup_py.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(setup_py))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == "package_data":
                    data = ast.literal_eval(kw.value)
                    patterns = data.get("fluentkit.components.chat_web")
                    if isinstance(patterns, list):
                        return [str(p) for p in patterns]
    raise RuntimeError("未在 setup.py 中找到 fluentkit.components.chat_web 的 package_data 声明")


def _list_chat_web_files(patterns: list[str], pkg_dir: Path = CHAT_WEB_PKG_DIR) -> list[str]:
    files: set[str] = set()
    for pat in patterns:
        for matched in pkg_dir.glob(pat):
            if matched.is_file():
                files.add(matched.relative_to(pkg_dir).as_posix())
    return sorted(files)


def _check_relative_web_refs(pkg_dir: Path = CHAT_WEB_PKG_DIR) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """检查 chat.html、chat.css 与 katex.min.css 中的相对静态资源引用。

    对于 KaTeX 等 CSS 中同一字体的 `.woff` / `.ttf` 备用格式，若同目录存在 `.woff2` 主格式，
    则归入 `optional_fallbacks` 记录说明，不误报为缺失；否则仍计入 `broken`。
    """
    web_dir = pkg_dir / "web"
    broken: list[dict[str, str]] = []
    optional_fallbacks: list[dict[str, str]] = []

    html_path = web_dir / "chat.html"
    if not html_path.is_file():
        return ([{"source": "web/chat.html", "ref": "chat.html", "reason": "入口文件缺失"}], optional_fallbacks)

    html_text = html_path.read_text(encoding="utf-8")
    for ref in re.findall(r"""(?:href|src)=["']([^"']+)["']""", html_text):
        if ref.startswith(("http://", "https://", "data:", "#", "//")):
            continue
        clean = ref.split("?", 1)[0].split("#", 1)[0]
        if not (web_dir / clean).is_file():
            broken.append({"source": "web/chat.html", "ref": ref, "reason": "目标文件缺失"})

    for css_rel in ("chat.css", "vendor/katex/katex.min.css"):
        css_path = web_dir / css_rel
        if not css_path.is_file():
            broken.append({"source": f"web/{css_rel}", "ref": css_rel, "reason": "CSS 文件缺失"})
            continue
        css_text = css_path.read_text(encoding="utf-8")
        for raw in re.findall(r"""url\(([^)]+)\)""", css_text):
            ref = raw.strip().strip("'\"")
            if ref.startswith(("http://", "https://", "data:", "#")):
                continue
            clean = ref.split("?", 1)[0].split("#", 1)[0]
            target = css_path.parent / clean
            if target.is_file():
                continue
            if target.suffix.lower() in (".woff", ".ttf") and target.with_suffix(".woff2").is_file():
                optional_fallbacks.append({
                    "source": f"web/{css_rel}",
                    "ref": ref,
                    "fallback_for": target.with_suffix(".woff2").name,
                })
            else:
                broken.append({"source": f"web/{css_rel}", "ref": ref, "reason": "CSS 引用缺失"})

    return broken, optional_fallbacks


def check_chat_web(strict_baseline: bool = False) -> dict[str, Any]:
    patterns = extract_chat_web_patterns()
    declared_files = _list_chat_web_files(patterns)
    actual_files = sorted(
        p.relative_to(CHAT_WEB_PKG_DIR).as_posix()
        for p in (CHAT_WEB_PKG_DIR / "web").rglob("*")
        if p.is_file()
    )
    undeclared = sorted(set(actual_files) - set(declared_files))
    broken_refs, optional_fallbacks = _check_relative_web_refs()
    count_diff = len(declared_files) - CHAT_WEB_BASELINE_COUNT

    ok = (
        not undeclared
        and not broken_refs
        and (not strict_baseline or count_diff == 0)
    )
    return {
        "ok": ok,
        "patterns": patterns,
        "declared_count": len(declared_files),
        "actual_count": len(actual_files),
        "baseline_count": CHAT_WEB_BASELINE_COUNT,
        "count_diff": count_diff,
        "undeclared_files": undeclared,
        "broken_refs": broken_refs,
        "optional_font_fallbacks_count": len(optional_fallbacks),
        "optional_font_fallbacks": optional_fallbacks,
        "files": declared_files,
    }


def check_wheel_resources(wheel_path: Path, chat_web_files: list[str]) -> dict[str, Any]:
    """核对 wheel 归档内的关键资源、静态版本模块、顶层白名单与 dist-info 身份。"""
    import re

    with zipfile.ZipFile(wheel_path, "r") as zf:
        infos = list(zf.infolist())
        names = {zi.orig_filename for zi in infos}
        metadata_name = None
        metadata_version = None
        for zi in infos:
            raw = zi.orig_filename
            if not zi.is_dir() and raw.count("/") == 1 and raw.endswith(".dist-info/METADATA"):
                header = zf.read(zi).decode("utf-8", errors="replace").replace("\r\n", "\n").split("\n\n", 1)[0]
                mn = re.search(r"^Name:\s*(.+)$", header, re.MULTILINE)
                if mn:
                    metadata_name = mn.group(1).strip()
                mv = re.search(r"^Version:\s*(.+)$", header, re.MULTILINE)
                if mv:
                    metadata_version = mv.group(1).strip()
                break

    bad_paths: list[str] = []
    duplicate_members: list[str] = []
    seen_raw: set[str] = set()
    seen_trimmed: set[str] = set()
    top_level: set[str] = set()
    dist_info_dirs: set[str] = set()
    for zi in infos:
        raw = zi.orig_filename
        if raw in seen_raw:
            duplicate_members.append(raw)
        seen_raw.add(raw)
        if not raw or "\x00" in raw or "\\" in raw:
            bad_paths.append(raw)
            continue
        if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
            bad_paths.append(raw)
            continue
        is_dir = raw.endswith("/") or zi.is_dir()
        trimmed = raw[:-1] if raw.endswith("/") else raw
        if trimmed in seen_trimmed:
            duplicate_members.append(raw)
        seen_trimmed.add(trimmed)
        parts = trimmed.split("/")
        if any(seg in ("", ".", "..") for seg in parts):
            bad_paths.append(raw)
            continue
        if len(parts) == 1 and not is_dir:
            bad_paths.append(raw)
            top_level.add(parts[0])
            continue
        top = parts[0]
        top_level.add(top)
        if top.endswith(".dist-info"):
            dist_info_dirs.add(top)

    norm_expected = "pyside6_fluent_kit"
    matching_dist_info: set[str] = set()
    if metadata_version:
        for d in dist_info_dirs:
            stem = d[:-len(".dist-info")]
            parts = stem.split("-", 1)
            if len(parts) == 2:
                norm_dir_dist = re.sub(r"[-_.]+", "_", parts[0]).lower()
                if norm_dir_dist == norm_expected and parts[1] == metadata_version:
                    matching_dist_info.add(d)
    allowed_top = {"fluentkit"} | matching_dist_info
    unexpected_top = sorted(top_level - allowed_top)
    norm_actual_name = re.sub(r"[-_.]+", "_", metadata_name).lower() if metadata_name else None
    dist_info_ok = (
        len(dist_info_dirs) == 1
        and len(matching_dist_info) == 1
        and norm_actual_name == norm_expected
    )
    allowlist_ok = (
        not bad_paths
        and not duplicate_members
        and not unexpected_top
        and dist_info_ok
        and "fluentkit" in top_level
    )

    required = [
        "fluentkit/_version.py",
        "fluentkit/_rc/resource.py",
        "fluentkit/hybrid/resource_qml.py",
    ] + [f"fluentkit/components/chat_web/{rel}" for rel in chat_web_files]

    missing = [item for item in required if item not in names]
    py_count = sum(1 for n in names if n.startswith("fluentkit/") and n.endswith(".py"))
    return {
        "ok": (not missing) and allowlist_ok,
        "wheel": str(wheel_path),
        "total_entries": len(names),
        "python_files": py_count,
        "required_checked": len(required),
        "missing": missing,
        "metadata_name": metadata_name,
        "metadata_version": metadata_version,
        "top_level_entries": sorted(top_level),
        "unexpected_top_level": unexpected_top,
        "dist_info_dirs": sorted(dist_info_dirs),
        "bad_member_paths": sorted(set(bad_paths)),
        "duplicate_members": sorted(set(duplicate_members)),
        "dist_info_ok": dist_info_ok,
        "allowlist_ok": allowlist_ok,
    }


def run_all_checks(
    strict_baseline: bool = False,
    wheel_path: Path | None = None,
    skip_icons: bool = False,
) -> dict[str, Any]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    from PySide6.QtWidgets import QApplication
    import fluentkit  # noqa: F401 - 确保主资源注册

    _app = QApplication.instance() or QApplication([])

    report: dict[str, Any] = {
        "repo_root": str(REPO_ROOT),
        "main_qrc": check_qrc_against_qt(
            MAIN_QRC,
            baseline_counts=MAIN_BASELINE_COUNTS,
            count_mode="prefix",
            strict_baseline=strict_baseline,
        ),
        "stylesheets": check_stylesheets(),
        "hybrid": check_hybrid_isolated(REPO_ROOT),
        "chat_web": check_chat_web(strict_baseline=strict_baseline),
    }

    if not skip_icons:
        report["icons"] = check_icons(size=24)

    if wheel_path is not None:
        report["wheel"] = check_wheel_resources(wheel_path, report["chat_web"]["files"])

    report["ok"] = all(
        section["ok"]
        for key, section in report.items()
        if isinstance(section, dict) and "ok" in section
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M10.1 资源一致性与公开入口检查")
    parser.add_argument("--json", type=Path, help="输出 JSON 报告路径")
    parser.add_argument("--wheel", type=Path, help="同时核对指定 wheel 内的资源完整性")
    parser.add_argument("--strict-baseline", action="store_true", help="资源数量偏离基线时判定失败")
    parser.add_argument("--skip-icons", action="store_true", help="跳过全部图标 24×24 像素渲染遍历")
    args = parser.parse_args(argv)

    report = run_all_checks(
        strict_baseline=args.strict_baseline,
        wheel_path=args.wheel,
        skip_icons=args.skip_icons,
    )

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    main_qrc = report["main_qrc"]
    print(
        f"[main_qrc] ok={main_qrc['ok']} total={main_qrc['total']} "
        f"counts={main_qrc['counts']} diffs={main_qrc['baseline_diffs']} "
        f"newline_diffs={main_qrc['newline_diffs_count']}"
    )
    ss = report["stylesheets"]
    print(f"[stylesheets] ok={ss['ok']} enums={ss['enum_count']} missing={len(ss['missing'])}")
    if "icons" in report:
        ic = report["icons"]
        print(f"[icons] ok={ic['ok']} summary={ic['summary']} failures={len(ic['failures'])}")
    hy = report["hybrid"]
    print(
        f"[hybrid] ok={hy['ok']} scenarios="
        f"{ {k: v['ok'] for k, v in hy['scenarios'].items()} } "
        f"newline_diffs={hy['content_check']['newline_diffs_count']}"
    )
    cw = report["chat_web"]
    print(
        f"[chat_web] ok={cw['ok']} declared={cw['declared_count']} "
        f"actual={cw['actual_count']} undeclared={len(cw['undeclared_files'])} "
        f"broken_refs={len(cw['broken_refs'])} "
        f"optional_font_fallbacks={cw['optional_font_fallbacks_count']}"
    )
    if "wheel" in report:
        wh = report["wheel"]
        print(f"[wheel] ok={wh['ok']} python_files={wh['python_files']} missing={len(wh['missing'])}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
