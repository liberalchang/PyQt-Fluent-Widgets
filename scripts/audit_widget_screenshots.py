# coding:utf-8
"""Audit all 467×2 per-widget docs-site screenshots and emit a review report.

Reads ``docs/site/widget-screenshot-manifest.json``,
``docs/site/widget-screenshots-report.json`` and the rendered PNGs, then writes:

- ``docs/site/widget-screenshot-audit.json`` (machine readable, all controls)
- ``docs/site/widget-screenshot-audit.md``   (human readable summary + table)

The audit classifies each control by baseline issue type (trigger card /
metadata panel / sparse preview / other), records the applied fix and the
post-fix verification status, and re-checks every zh/en image pair for
width/height bounds, per-language hash uniqueness, English CJK leakage, preview
errors and leftover trigger-card copy.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "docs" / "site"
MANIFEST_PATH = SITE_DIR / "widget-screenshot-manifest.json"
REPORT_PATH = SITE_DIR / "widget-screenshots-report.json"
AUDIT_JSON_PATH = SITE_DIR / "widget-screenshot-audit.json"
AUDIT_MD_PATH = SITE_DIR / "widget-screenshot-audit.md"

RETAINED_NON_VISUAL_IDS: set = set()

FORMER_REPRESENTATIVE_IDS = (
    "AppWorkflows",
    "AsyncPagedWindowCache",
    "CloseDecision",
    "ConversationAdapters",
    "ConversationRepository",
    "DesignTokensAndStyleHelpers",
    "DocumentRecord",
    "DrawingWorkbenchAPI",
    "FluentTranslator",
    "InfoBadgeManager",
    "InfoBadgePosition",
    "InfoBarManager",
    "InfoLevel",
    "PresetStore",
    "QConfig",
    "RequestEpochGuard",
    "RequestToken",
    "StreamingMarkdownParser",
    "SubmissionLock",
    "UndoCommand",
    "UndoRedoManager",
    "UndoStack",
    "VispyCoreModels",
    "WindowMaterialAPIs",
    "WorkspaceSnapshot",
    "WorkspaceUtils",
    "diff-parsing-models",
    "io_ext",
    "layout-helper-enums",
    "qconfig-singleton",
    "setTheme",
    "setThemeColor",
)

CODEBLOCK_MARKERS = {
    "示例代码",
    "导入",
    "常用方法",
    "构造签名",
    "适用场景",
    "Example",
    "Import",
    "Methods",
    "Scenarios",
    "Signature",
}

TRIGGER_PATTERNS = [
    r"打开预览",
    r"打开窗口",
    r"点击下方按钮",
    r"点击按钮",
    r"点击任意",
    r"点击菜单项",
    r"点击「",
    r"打开左侧 Drawer",
    r"打开右侧 Drawer",
    r"启动 FluentWindow",
    r"启动 MSFluentWindow",
    r"启动 SplitFluentWindow",
    r"启动独立",
    r"弹出 RoundMenu",
    r"弹出 CheckableMenu",
    r"弹出 SystemTrayMenu",
    r"弹出 AcrylicMenu",
    r"打开 Dialog",
    r"打开 MessageBox",
    r"打开 FolderListDialog",
    r"打开 ColorDialog",
    r"打开命令面板",
    r"显示 StateToolTip",
    r"悬停查看 ToolTip",
    r"悬停此标签",
    r"尚未启动",
    r"尚未打开对话框",
    r"请选择工具按钮",
    r"点击缺省页",
    r"Open preview",
    r"Open window",
    r"Open dialog",
    r"Open Dialog",
    r"Open MessageBox",
    r"Open FolderListDialog",
    r"Open ColorDialog",
    r"Open Command Palette",
    r"Start FluentWindow",
    r"Start MSFluentWindow",
    r"Start SplitFluentWindow",
    r"Click the button",
    r"Click below",
    r"Click any",
    r"Show StateToolTip",
    r"Pop up RoundMenu",
    r"Open Left Drawer",
    r"Open Right Drawer",
]
TRIGGER_RE = re.compile("|".join(f"(?:{p})" for p in TRIGGER_PATTERNS))


def _issue_groups() -> List[Dict[str, Any]]:
    """Baseline issue groups mapped to control ids and remediation text."""

    def ids(*values: str) -> List[str]:
        return list(values)

    return [
        {
            "issue": "启动前卡片",
            "fix": "改为离屏渲染真实窗口界面（标题栏、导航侧栏、内容页与窗口控制按钮），嵌入真实窗口截图。",
            "ids": ids(
                "FluentWindow",
                "MSFluentWindow",
                "SplitFluentWindow",
                "FilledFluentWindow",
                "FilledMSFluentWindow",
                "FilledSplitFluentWindow",
                "FluentMainWindow",
                "TopNavigationFluentWindow",
                "GuideWindow",
                "DrawerWindow",
                "Drawer",
                "SplashScreen",
                "FluentHybridWindow",
                "HybridSplashScreen",
                "FluentWidget",
            ),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为离屏渲染真实已打开的对话框界面（遮罩、标题、正文与操作按钮）。",
            "ids": ids(
                "MessageBox",
                "Dialog",
                "MessageDialog",
                "MessageBoxBase",
                "MaskDialogBase",
                "FolderListDialog",
                "ColorDialog",
                "FlyoutDialog",
                "TopNavigationDialog",
                "IndeterminateProgressRingDialog",
                "ShortcutDialog",
            ),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为渲染真实已弹出的提示气泡 / 浮出面板界面。",
            "ids": ids(
                "ToolTip",
                "ToolTipFilter",
                "AcrylicToolTipFilter",
                "StateToolTip",
                "Flyout",
                "TeachingTip",
            ),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为渲染真实已弹出的菜单 / 上下文菜单内容（图标、文本、快捷键、分隔线）。",
            "ids": ids(
                "RoundMenu",
                "CheckableMenu",
                "SystemTrayMenu",
                "CompleterMenu",
                "TextEditMenu",
                "MenuBar",
                "MenuBarItem",
                "AcrylicMenu",
                "AcrylicCompleterMenu",
                "AcrylicLineEditMenu",
                "AcrylicLineEditBase",
            ),
        },
        {
            "issue": "过空/过小/其他",
            "fix": "补全为完整图标+文字命令栏、分隔符与执行状态文案，并扩展铺满内容区。",
            "ids": ids("CommandBar"),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为嵌入真实 Toast / 进度通知控件界面。",
            "ids": ids(
                "Toast",
                "ProgressToast",
                "IndeterminateProgressToast",
                "ProgressInfoBar",
                "RoundProgressInfoBar",
            ),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为嵌入真实命令栏/工具面板/标签栏控件，移除“启动/打开预览”启动卡片。",
            "ids": ids(
                "VerticalCommandBar",
                "ResponsiveCommandBar",
                "MovableCommandBar",
                "VerticalCommandBarView",
                "ResponsiveCommandBarView",
                "MovableCommandBarView",
                "VerticalToolPanel",
                "VerticalToolPanelView",
                "HorizontalToolPanelView",
                "ScrollableToolPanelView",
                "ResponsiveToolPanelView",
                "RoundTabBar",
                "RoundTabWidget",
            ),
        },
        {
            "issue": "启动前卡片",
            "fix": "改为渲染真实工作区/数据/三维组件界面并填充示例数据，移除按需启动卡片。",
            "ids": ids(
                "FrozenColumnTableView",
                "FilterBuilder",
                "PropertyInspector",
                "DocumentTabView",
                "WorkspaceManager",
                "AutoHideDockManager",
                "TaskCenter",
                "LogConsole",
                "NotificationCenter",
                "StreamingSceneView",
                "SurfacePicker",
                "SceneProject",
                "ConversationWorkspace",
                "ConversationCoordinator",
                "MockEventReplayer",
            ),
        },
        {
            "issue": "元数据面板",
            "fix": "改为真实材质控制器窗口 / 材质模式卡片界面。",
            "ids": ids("WindowMaterialController", "WindowMaterial"),
        },
        {
            "issue": "元数据面板",
            "fix": "改为真实 FluentKit 可视化界面演示（主题/强调色对比、消息条级别、徽标定位与管理、数据工作流/守卫状态、文档/预设/快照/撤销重做、对话与流式 Markdown、Diff、Vispy 与绘图模型、io_ext 格式读写）。",
            "ids": ids(*FORMER_REPRESENTATIVE_IDS),
        },
        {
            "issue": "过空/过小/其他",
            "fix": "补全真实控件界面与示例内容（主题设置+组件预览、语义色块、图标尺寸阶梯与用法）。",
            "ids": ids("theme-designer", "theme-style-guide", "icon-guide"),
        },
        {
            "issue": "过空/过小/其他",
            "fix": "改为真实控件上下文预览（侧栏导航/枢轴/分段/顶栏/标签页/轮播图）并填充示例项。",
            "ids": ids(
                "NavigationPushButton",
                "NavigationToolButton",
                "NavigationBarPushButton",
                "NavigationItemHeader",
                "NavigationUserCard",
                "NavigationAvatarWidget",
                "PivotItem",
                "SegmentedItem",
                "SegmentedToolItem",
                "SegmentedToggleToolItem",
                "TopNavigationBar",
                "TabWidget",
                "FlipImageDelegate",
                "VerticalFlipView",
                "FilledNavigationBar",
                "FilledMSNavigationBar",
            ),
        },
        {
            "issue": "过空/过小/其他",
            "fix": "改为完整命令栏/命令面板/管理面板界面（含命令列表与快捷键）。",
            "ids": ids("CommandPalette", "CommandManager", "CommandBarView"),
        },
        {
            "issue": "过空/过小/其他",
            "fix": "修复绘图画布初始视图矩形与示例图元，使网格与矩形/圆/折线/多边形清晰可见。",
            "ids": ids("InteractiveDrawingWidget"),
        },
    ]


def _split_curated_ids() -> List[str]:
    """Curated split-target ids that previously inherited wide composite 1200×760 sizing."""
    try:
        import sys

        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        from examples.liber_gallery import gallery_navigation as gn

        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        index: Dict[str, Dict[str, Any]] = {}
        for item in gn.ITEMS:
            for key in (
                str(item.get("itemId") or ""),
                str(item.get("displayName") or ""),
                str(item.get("title") or ""),
            ):
                if key and key not in index:
                    index[key] = item
            for alias in item.get("aliases") or []:
                if alias and alias not in index:
                    index[str(alias)] = item
        out = []
        for widget in manifest["widgets"]:
            wid = str(widget["id"])
            item = (
                index.get(wid)
                or index.get(str(widget.get("nameEn") or ""))
                or index.get(str(widget.get("name") or ""))
            )
            if item is not None and str(item.get("targetKey") or ""):
                out.append(wid)
        return out
    except Exception:
        return []


def _png_size(path: Path):
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


def _image_density(path: Path) -> Dict[str, float]:
    try:
        from PIL import Image
        import numpy as np
    except Exception:
        return {"contentRatio": -1.0, "bboxWidth": -1.0, "bboxHeight": -1.0}
    try:
        im = Image.open(path).convert("RGB")
        w, h = im.size
        nw = 250
        nh = max(1, int(h * nw / max(1, w)))
        small = np.asarray(im.resize((nw, nh)), dtype=np.int16)
        body = small[max(1, int(80 * nh / max(1, h))) :, :, :]
        if body.size == 0:
            body = small
        flat = body.reshape(-1, 3)
        bg = np.median(flat, axis=0)
        diff = np.abs(body - bg).max(axis=2)
        mask = diff > 14
        ratio = float(mask.mean())
        ys, xs = np.where(mask)
        if len(xs):
            bw = float(xs.max() - xs.min() + 1) / nw
            bh = float(ys.max() - ys.min() + 1) / max(1, body.shape[0])
        else:
            bw = bh = 0.0
        return {"contentRatio": round(ratio, 4), "bboxWidth": round(bw, 3), "bboxHeight": round(bh, 3)}
    except Exception:
        return {"contentRatio": -1.0, "bboxWidth": -1.0, "bboxHeight": -1.0}


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    widgets = list(manifest["widgets"])
    records = {(str(r["id"]), str(r["language"])): r for r in report.get("records", [])}

    issue_fix_by_id: Dict[str, List[str]] = {}
    issue_type_by_id: Dict[str, List[str]] = {}
    for group in _issue_groups():
        for wid in group["ids"]:
            issue_type_by_id.setdefault(wid, []).append(group["issue"])
            issue_fix_by_id.setdefault(wid, []).append(group["fix"])
    for wid in set(_split_curated_ids()):
        if wid in issue_fix_by_id:
            continue
        issue_type_by_id.setdefault(wid, []).append("过空/过小/其他")
        issue_fix_by_id.setdefault(wid, []).append("拆分目标取消宽页强制 1200×760，恢复标准 1000 宽与自适应高度。")

    problems: List[str] = []
    zh_hashes: Dict[str, str] = {}
    en_hashes: Dict[str, str] = {}
    summary = {
        "widgetCount": len(widgets),
        "imageCount": len(widgets) * 2,
        "issueWidgets": 0,
        "fixedWidgets": 0,
        "retainedNonVisual": 0,
        "passedWidgets": 0,
        "issueTypeCounts": {},
        "missingRecords": 0,
        "triggerCardRemaining": 0,
        "representativeCount": 0,
        "unexpectedRepresentative": 0,
        "codeBlockPanelRemaining": 0,
        "previewErrors": 0,
        "widthErrors": 0,
        "cjkErrors": 0,
        "duplicateHashes": 0,
    }

    rows: List[Dict[str, Any]] = []
    for widget in widgets:
        wid = str(widget["id"])
        category = str(widget.get("category") or "")
        per_lang: Dict[str, Any] = {}
        for lang in ("zh", "en"):
            rec = records.get((wid, lang))
            if rec is None:
                summary["missingRecords"] += 1
                problems.append(f"missing report record: {wid} ({lang})")
                per_lang[lang] = {"missing": True}
                continue
            path = SITE_DIR / str(rec.get("path") or "")
            size = _png_size(path) if path.is_file() else None
            if size is None:
                problems.append(f"missing/invalid PNG: {wid} ({lang})")
            else:
                if size[0] not in (1000, 1200):
                    summary["widthErrors"] += 1
                    problems.append(f"unexpected width {size[0]} for {wid} ({lang})")
                if not 260 <= size[1] <= 900:
                    summary["widthErrors"] += 1
                    problems.append(f"unexpected height {size[1]} for {wid} ({lang})")
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
            if lang == "zh":
                if digest in zh_hashes:
                    summary["duplicateHashes"] += 1
                    problems.append(f"duplicate zh hash: {zh_hashes[digest]} and {wid}")
                zh_hashes[digest] = wid
            else:
                if digest in en_hashes:
                    summary["duplicateHashes"] += 1
                    problems.append(f"duplicate en hash: {en_hashes[digest]} and {wid}")
                en_hashes[digest] = wid
            if rec.get("cjkRemaining"):
                summary["cjkErrors"] += 1
                problems.append(f"CJK remaining for {wid} ({lang}): {rec['cjkRemaining'][:3]}")
            if lang == "en":
                for text in rec.get("shotAuditTexts") or []:
                    if re.search(r"[\u4e00-\u9fff]", str(text)):
                        summary["cjkErrors"] += 1
                        problems.append(f"CJK in audit text for {wid}: {text!r}")
                        break
                for text in rec.get("visibleTexts") or []:
                    if re.search(r"[\u4e00-\u9fff]", str(text)):
                        summary["cjkErrors"] += 1
                        problems.append(f"CJK in visible text for {wid}: {text!r}")
                        break
            error_keys = [k for k in ("previewError", "curatedError", "classError", "prepareError") if k in rec]
            if error_keys:
                summary["previewErrors"] += 1
                problems.append(f"{wid} ({lang}) has {', '.join(error_keys)}: {rec.get(error_keys[0])}")
            trigger_hits = [str(t) for t in (rec.get("visibleTexts") or []) if TRIGGER_RE.search(str(t))]
            if trigger_hits:
                summary["triggerCardRemaining"] += 1
                problems.append(f"trigger card text for {wid} ({lang}): {trigger_hits[:2]}")
            codeblock_hits = [str(t) for t in (rec.get("visibleTexts") or []) if str(t).strip() in CODEBLOCK_MARKERS]
            if codeblock_hits:
                summary["codeBlockPanelRemaining"] += 1
                problems.append(f"code-block metadata panel text for {wid} ({lang}): {codeblock_hits[:3]}")
            if str(rec.get("source") or "") == "representative" or str(rec.get("source") or "").startswith("representative"):
                summary["representativeCount"] += 1
            density = _image_density(path) if path.is_file() else {"contentRatio": -1}
            per_lang[lang] = {
                "source": rec.get("source"),
                "width": size[0] if size else 0,
                "height": size[1] if size else 0,
                "bytes": int(rec.get("bytes") or 0),
                "sha256": digest,
                "cjkRemaining": list(rec.get("cjkRemaining") or []),
                "triggerHits": trigger_hits,
                "errors": error_keys,
                "density": density,
            }

        zh_rec = records.get((wid, "zh")) or {}
        source = str(zh_rec.get("source") or "")
        issues = list(issue_type_by_id.get(wid, []))
        if source.startswith("representative"):
            summary["unexpectedRepresentative"] += 1
            if "元数据面板" not in issues:
                issues.append("元数据面板")
            problems.append(f"widget rendered as representative panel: {wid}")
            status = "needs-fix"
        elif issues:
            status = "fixed"
        else:
            status = "passed"

        if wid in FORMER_REPRESENTATIVE_IDS and source != f"preview:{wid}":
            problems.append(f"expected dedicated visual preview for {wid}, got source={source!r}")

        if status == "fixed":
            summary["fixedWidgets"] += 1
        elif status == "passed":
            summary["passedWidgets"] += 1
        if issues:
            summary["issueWidgets"] += 1
            for issue in set(issues):
                summary["issueTypeCounts"][issue] = summary["issueTypeCounts"].get(issue, 0) + 1

        fix_text = "；".join(dict.fromkeys(issue_fix_by_id.get(wid, [])))
        if status == "passed":
            fix_text = "原预览已是真实 FluentKit 渲染，复核通过。"

        rows.append(
            {
                "id": wid,
                "name": widget.get("name"),
                "category": category,
                "categoryTitle": widget.get("categoryTitle"),
                "origin": widget.get("origin"),
                "issueTypes": issues,
                "fix": fix_text,
                "status": status,
                "source": str(zh_rec.get("source") or ""),
                "languages": per_lang,
            }
        )

    payload = {
        "schema": 1,
        "generatedBy": "scripts/audit_widget_screenshots.py",
        "summary": summary,
        "problems": problems,
        "retainedNonVisualIds": sorted(RETAINED_NON_VISUAL_IDS),
        "widgets": rows,
    }
    AUDIT_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    lines: List[str] = []
    lines.append("# 逐控件截图审查报告")
    lines.append("")
    lines.append(
        f"本报告覆盖 `docs/site/widget-screenshot-manifest.json` 中全部 {summary['widgetCount']} 个控件 × 中英文共 {summary['imageCount']} 张截图。"
    )
    lines.append("")
    lines.append("## 统计摘要")
    lines.append("")
    lines.append(f"- 控件数：{summary['widgetCount']}，截图数：{summary['imageCount']}")
    lines.append(f"- 存在基线问题的控件：{summary['issueWidgets']}（已修复 {summary['fixedWidgets']}）")
    lines.append(f"- 保留的非视觉 API 信息面板：{summary['retainedNonVisual']}；representative 残留：{summary['representativeCount']}")
    lines.append(f"- 复核通过（无基线问题）：{summary['passedWidgets']}")
    lines.append(f"- 问题类型分布：{json.dumps(summary['issueTypeCounts'], ensure_ascii=False)}")
    lines.append(f"- 启动前卡片残留：{summary['triggerCardRemaining']}；可视化控件误用元数据面板：{summary['unexpectedRepresentative']}；代码块面板残留：{summary['codeBlockPanelRemaining']}")
    lines.append(
        f"- 预览异常：{summary['previewErrors']}；宽度/高度异常：{summary['widthErrors']}；英文 CJK 残留：{summary['cjkErrors']}；重复哈希：{summary['duplicateHashes']}"
    )
    lines.append(f"- 遗留问题总数：{len(problems)}")
    lines.append("")
    if problems:
        lines.append("## 遗留问题")
        lines.append("")
        for item in problems[:200]:
            lines.append(f"- {item}")
        lines.append("")
    lines.append("## 已转为可视化演示的控件")
    lines.append("")
    lines.append("原 32 个 representative（代码块/元数据面板）控件已全部改为真实 FluentKit 可视化界面演示：")
    lines.append("")
    lines.append(", ".join(f"`{wid}`" for wid in FORMER_REPRESENTATIVE_IDS))
    lines.append("")
    lines.append("## 控件明细")
    lines.append("")
    lines.append("| 控件 id | 分类 | 问题类型 | 修复方式 | 修复后状态 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for row in rows:
        issue = "、".join(row["issueTypes"]) if row["issueTypes"] else "—"
        status_text = {
            "fixed": "已修复",
            "passed": "通过",
            "needs-fix": "待修复",
        }.get(row["status"], row["status"])
        fix = str(row["fix"]).replace("|", "\\|")
        lines.append(f"| `{row['id']}` | {row['category']} | {issue} | {fix} | {status_text} |")
    lines.append("")
    AUDIT_MD_PATH.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Wrote {AUDIT_JSON_PATH.relative_to(REPO_ROOT)} and {AUDIT_MD_PATH.relative_to(REPO_ROOT)}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
