# coding:utf-8
"""Accessibility, WCAG contrast, material fallback, DPI font metrics, and token audit helpers."""

from dataclasses import dataclass
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontMetricsF
from PySide6.QtWidgets import QApplication, QWidget

from .config import Theme
from .design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    MaterialMode,
    SemanticColor,
    designTokens,
    semanticColor,
)
from .font import getFont


# ------------------------------------------------------------------
# WCAG 2.1 contrast helpers
# ------------------------------------------------------------------
def _channel_luminance(channel_0_255: int) -> float:
    srgb = channel_0_255 / 255.0
    if srgb <= 0.03928:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def relative_luminance(color: QColor) -> float:
    """Compute WCAG 2.1 relative luminance for an opaque QColor."""
    r = _channel_luminance(color.red())
    g = _channel_luminance(color.green())
    b = _channel_luminance(color.blue())
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def composite_color(foreground: QColor, background: QColor) -> QColor:
    """Alpha-composite foreground over background (opaque fallback)."""
    a = foreground.alphaF()
    if a >= 0.999:
        return QColor(foreground.red(), foreground.green(), foreground.blue(), 255)
    br, bg, bb = background.red(), background.green(), background.blue()
    r = int(round(foreground.red() * a + br * (1.0 - a)))
    g = int(round(foreground.green() * a + bg * (1.0 - a)))
    b = int(round(foreground.blue() * a + bb * (1.0 - a)))
    return QColor(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), 255)


def contrast_ratio(foreground: QColor, background: QColor) -> float:
    """Compute WCAG 2.1 contrast ratio in [1.0, 21.0], alpha-compositing foreground."""
    bg = background if background.alpha() == 255 else composite_color(background, QColor("#ffffff"))
    fg = composite_color(foreground, bg)
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def wcag_grade(ratio: float, *, largeText: bool = False) -> str:
    """Return 'AAA', 'AA', or 'FAIL' for a contrast ratio."""
    if largeText:
        if ratio >= 4.5:
            return "AAA"
        if ratio >= 3.0:
            return "AA"
        return "FAIL"
    if ratio >= 7.0:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    return "FAIL"


@dataclass(frozen=True)
class ContrastCheckResult:
    pairId: str
    label: str
    theme: str
    ratio: float
    minRequired: float
    grade: str
    passed: bool
    fgHex: str
    bgHex: str


CORE_CONTRAST_PAIRS: Tuple[Tuple[str, str, SemanticColor, SemanticColor, float], ...] = (
    ("text_primary_on_base", "主文本 / 页面背景", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_BASE, 4.5),
    ("text_primary_on_surface", "主文本 / 卡片表面", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_SURFACE, 4.5),
    ("text_primary_on_elevated", "主文本 / 浮层表面", SemanticColor.TEXT_PRIMARY, SemanticColor.BG_ELEVATED, 4.5),
    ("text_secondary_on_surface", "次文本 / 卡片表面", SemanticColor.TEXT_SECONDARY, SemanticColor.BG_SURFACE, 4.5),
    ("text_on_accent", "强调色文本 / 强调背景", SemanticColor.TEXT_ON_ACCENT, SemanticColor.ACCENT, 3.0),
    ("focus_on_surface", "焦点环 / 卡片表面", SemanticColor.FOCUS_RING, SemanticColor.BG_SURFACE, 3.0),
    ("error_on_bg", "错误文本 / 错误底色", SemanticColor.ERROR, SemanticColor.ERROR_BG, 4.5),
    ("warning_on_bg", "警告文本 / 警告底色", SemanticColor.WARNING, SemanticColor.WARNING_BG, 4.5),
    ("success_on_bg", "成功文本 / 成功底色", SemanticColor.SUCCESS, SemanticColor.SUCCESS_BG, 4.5),
    ("info_on_bg", "信息文本 / 信息底色", SemanticColor.INFO, SemanticColor.INFO_BG, 4.5),
)


def contrast_pair_tokens(pair_id: str) -> Optional[Tuple[SemanticColor, SemanticColor]]:
    """Return (foreground_token, background_token) for a CORE_CONTRAST_PAIRS entry."""
    for pid, _label, fg_tok, bg_tok, _min_r in CORE_CONTRAST_PAIRS:
        if pid == pair_id:
            return (fg_tok, bg_tok)
    return None


def audit_theme_contrast(
    theme: Theme = Theme.LIGHT,
    widget: Optional[QWidget] = None,
) -> List[ContrastCheckResult]:
    """Audit core semantic foreground/background contrast pairs for the given theme."""
    results: List[ContrastCheckResult] = []
    theme_name = "dark" if theme == Theme.DARK else "light"
    for pair_id, label, fg_tok, bg_tok, min_ratio in CORE_CONTRAST_PAIRS:
        fg = semanticColor(fg_tok, theme, widget)
        bg = semanticColor(bg_tok, theme, widget)
        # Resolve translucent BG over BG_BASE for honest contrast estimation
        base = semanticColor(SemanticColor.BG_BASE, theme, widget)
        if bg.alpha() < 255:
            bg = composite_color(bg, base)
        ratio = contrast_ratio(fg, bg)
        grade = wcag_grade(ratio, largeText=(min_ratio <= 3.0))
        results.append(
            ContrastCheckResult(
                pairId=pair_id,
                label=label,
                theme=theme_name,
                ratio=round(ratio, 2),
                minRequired=min_ratio,
                grade=grade,
                passed=ratio >= min_ratio,
                fgHex=fg.name().upper(),
                bgHex=bg.name().upper(),
            )
        )
    return results


# ------------------------------------------------------------------
# Material capability probing & safe fallback
# ------------------------------------------------------------------
@dataclass(frozen=True)
class MaterialCapabilities:
    platform: str
    isOffscreen: bool
    windowsBuild: int
    supportsMica: bool
    supportsAcrylic: bool
    highContrastActive: bool
    note: str


def detect_material_support() -> MaterialCapabilities:
    """Honest runtime probe for Mica/Acrylic/high-contrast support without crashing."""
    app = QApplication.instance()
    platform_name = app.platformName().lower() if app is not None else os.environ.get("QT_QPA_PLATFORM", "").lower()
    is_offscreen = platform_name in ("offscreen", "minimal", "vnc")
    build = 0
    if sys.platform == "win32":
        try:
            build = sys.getwindowsversion().build
        except Exception:
            build = 0
    supports_mica = sys.platform == "win32" and not is_offscreen and build >= 22000
    supports_acrylic = sys.platform == "win32" and not is_offscreen and build >= 17134
    note = "当前为离屏或非 Windows 环境，Mica/Acrylic 自动降级为实色表面" if not (supports_mica or supports_acrylic) else (
        f"Windows Build {build}：Mica={'支持' if supports_mica else '不支持'}，Acrylic={'支持' if supports_acrylic else '不支持'}"
    )
    return MaterialCapabilities(
        platform=platform_name or sys.platform,
        isOffscreen=is_offscreen,
        windowsBuild=build,
        supportsMica=supports_mica,
        supportsAcrylic=supports_acrylic,
        highContrastActive=(designTokens.materialMode() == MaterialMode.HIGH_CONTRAST),
        note=note,
    )


def resolve_effective_material(
    requested: Optional[MaterialMode] = None,
    widget: Optional[QWidget] = None,
    caps: Optional[MaterialCapabilities] = None,
) -> Tuple[MaterialMode, str]:
    """Resolve effective material mode with safe solid fallback and explanation."""
    mode = requested if requested is not None else designTokens.resolveMaterialMode(widget)
    info = caps or detect_material_support()
    if mode == MaterialMode.HIGH_CONTRAST:
        return MaterialMode.HIGH_CONTRAST, "高对比度实色模式已启用（保留清晰边框与焦点环）"
    if mode == MaterialMode.MICA:
        if info.supportsMica:
            return MaterialMode.MICA, "使用原生 Mica 云母背景材质"
        return MaterialMode.SOLID, "当前环境不支持 Mica，已安全降级为实色 BG_BASE"
    if mode == MaterialMode.ACRYLIC:
        if info.supportsAcrylic:
            return MaterialMode.ACRYLIC, "使用原生 Acrylic 亚克力模糊材质"
        return MaterialMode.SOLID, "当前环境不支持 Acrylic，已安全降级为实色 BG_SURFACE"
    return MaterialMode.SOLID, "使用标准实色分层背景"


# ------------------------------------------------------------------
# DPI & logical font metrics (avoid double-scaling QSS px sizes)
# ------------------------------------------------------------------
@dataclass(frozen=True)
class DpiMetricsSnapshot:
    dpr: float
    logicalDpiX: float
    logicalDpiY: float
    sampleFontPx: int
    lineHeightPx: float
    elidedSample: str


def dpi_scale_snapshot(widget: Optional[QWidget] = None, fontSizePx: int = 13) -> DpiMetricsSnapshot:
    """Capture logical DPI/font metrics for cross-monitor verification."""
    dpr = 1.0
    ldx = 96.0
    ldy = 96.0
    if widget is not None:
        try:
            dpr = float(widget.devicePixelRatioF()) or 1.0
            ldx = float(widget.logicalDpiX()) or 96.0
            ldy = float(widget.logicalDpiY()) or 96.0
        except Exception:
            pass
    font = getFont(fontSizePx)
    fm = QFontMetricsF(font)
    sample = "中文English混排 -123.45 mm"
    return DpiMetricsSnapshot(
        dpr=round(dpr, 2),
        logicalDpiX=round(ldx, 1),
        logicalDpiY=round(ldy, 1),
        sampleFontPx=int(fontSizePx),
        lineHeightPx=round(float(fm.height()), 2),
        elidedSample=fm.elidedText(sample, Qt.ElideRight, 140.0),
    )


# ------------------------------------------------------------------
# Lightweight keyboard & ARIA audit
# ------------------------------------------------------------------
@dataclass(frozen=True)
class A11yIssue:
    widgetName: str
    widgetClass: str
    severity: str
    message: str


def audit_widget_accessibility(root: QWidget) -> List[A11yIssue]:
    """Scan interactive descendants for missing accessible names or bad focus policy."""
    issues: List[A11yIssue] = []
    if root is None:
        return issues
    interactive_classes = (
        "QPushButton",
        "QToolButton",
        "QLineEdit",
        "QComboBox",
        "QCheckBox",
        "QRadioButton",
        "QSlider",
        "QSpinBox",
        "QDoubleSpinBox",
        "QAbstractButton",
    )
    for w in root.findChildren(QWidget):
        cls = w.metaObject().className()
        is_interactive = any(w.inherits(c) for c in interactive_classes)
        if not is_interactive or not w.isVisibleTo(root):
            continue
        name = w.objectName() or cls
        acc_name = w.accessibleName().strip()
        has_text = bool(getattr(w, "text", lambda: "")()) if hasattr(w, "text") else False
        tooltip = w.toolTip().strip()
        if not (acc_name or has_text or tooltip):
            issues.append(A11yIssue(name, cls, "warning", "交互控件缺少 accessibleName / 文本 / toolTip"))
        if w.isEnabled() and w.focusPolicy() == Qt.NoFocus:
            # Skip internal sub-buttons inside combo boxes/line edits
            parent_cls = w.parentWidget().metaObject().className() if w.parentWidget() else ""
            if "SpinBox" not in parent_cls and "LineEdit" not in parent_cls and "ComboBox" not in parent_cls:
                issues.append(A11yIssue(name, cls, "info", "已启用控件的 focusPolicy 为 NoFocus，键盘无法 Tab 到达"))
    return issues


# ------------------------------------------------------------------
# Structured M13.1 token & hardcoded baseline audit table
# ------------------------------------------------------------------
@dataclass(frozen=True)
class TokenAuditRow:
    control: str
    state: str
    token: str
    hardcodedBaseline: str
    sourceFile: str
    status: str


def build_token_audit_rows() -> List[TokenAuditRow]:
    """Return the M13.1 control/state/token audit snapshot verified against this repo."""
    return [
        TokenAuditRow("TopNavigationBar / PageTab", "普通 / 悬停 / 选中 / 焦点", "BG_HOVER / BG_SELECTED / FOCUS_RING / navItemHeight", "lightSelectedColor / darkSelectedColor 初始为空 QColor()", "qfluentwidgets/components/navigation/top_navigation_bar.py", "已接入令牌，待细化焦点环对比度"),
        TokenAuditRow("CommandBar / CommandButton", "普通 / 按下 / 禁用 / 溢出", "commandBarHeight / commandSpacing / BG_HOVER / BG_PRESSED", "menu.setShadowEffect(..., QColor(0,0,0,0)) 1 处", "qfluentwidgets/components/widgets/command_bar.py", "已订阅 designTokens，本轮通过适配器验证"),
        TokenAuditRow("RoundMenu / CheckableMenu", "边框 / 文字 / 阴影", "BORDER_SUBTLE / TEXT_PRIMARY / BG_ELEVATED", "3 处 QColor 字面量（边框 alpha=25、文字 alpha=200/153、阴影 alpha=30）", "qfluentwidgets/components/widgets/menu.py", "解耦，待 M12/菜单负责人迁移"),
        TokenAuditRow("PushButton / PrimaryPushButton", "普通 / 悬停 / 按下 / 禁用", "TEXT_PRIMARY / BG_SURFACE / ACCENT / BG_DISABLED", "button.qss（浅色）含 28 处 hex/rgba 硬编码", "qfluentwidgets/_rc/qss/light/button.qss", "已提供 legacy compat 桥接"),
        TokenAuditRow("LineEdit / SpinBox / ComboBox", "普通 / 焦点 / 错误 / 禁用", "BORDER_DEFAULT / FOCUS_RING / ERROR / ERROR_BG", "line_edit.qss(13) / spin_box.qss(13) / combo_box.qss(12)", "qfluentwidgets/_rc/qss/light/*.qss", "已提供 input_form 适配器"),
        TokenAuditRow("FluentDataGrid", "表头 / 交替行 / 选中 / 状态列", "gridHeaderHeight / tableRowHeight / BG_SELECTED / STATUS_*", "已接入 designTokens（0 处 hex 硬编码）", "qfluentwidgets/components/widgets/data_grid.py", "已订阅 designTokens，本轮经适配器补齐样式样例"),
        TokenAuditRow("FluentForm", "标签 / 帮助 / 报错 / 聚焦", "formFieldSpacing / formLabelFontSize / ERROR / ERROR_BG", "已接入 designTokens（0 处 hex 硬编码）", "qfluentwidgets/components/widgets/fluent_form.py", "已订阅 designTokens，错误态需联结字段读屏描述"),
        TokenAuditRow("AdaptiveLayout", "断点边距 / 折叠栏", "adaptiveGutter / adaptiveCompactMargin / adaptivePanelCollapsedWidth", "0 处硬编码色值", "qfluentwidgets/components/layout/adaptive_layout.py", "解耦，保持原 API"),
        TokenAuditRow("LiberGalleryWindow", "顶栏 / 侧栏 / 标签页", "BG_BASE / BG_ALT / BG_SURFACE / BORDER_SUBTLE / ACCENT", "ACCENT_PRESETS 5 组预设 hex（#009faa 等）", "examples/liber_gallery/gallery_window.py", "顶栏新增主题设计器入口按钮"),
    ]


def token_catalog_summary() -> Dict[str, Any]:
    """Return counts of currently defined semantic color, metric, motion, and material tokens."""
    metric_keys = sorted({k for d in DENSITY_METRICS.values() for k in d.keys()})
    return {
        "semanticColors": len(SemanticColor),
        "metrics": len(metric_keys),
        "metricNames": metric_keys,
        "motionTokens": len(MOTION_DURATIONS),
        "materialModes": len(MaterialMode),
    }
