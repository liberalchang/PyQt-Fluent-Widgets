# coding:utf-8
"""Declarative theme draft schema, validation, diffing, JSON I/O, and undo/redo history.

Strictly declarative: never executes scripts, Python expressions, or arbitrary QSS.
"""

from copy import deepcopy
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Dict, List, Optional, Tuple, Union

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget

from .config import Theme, qconfig
from .style_sheet import setTheme, setThemeColor
from .design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    DensityMode,
    MaterialMode,
    MotionToken,
    SemanticColor,
    _defaultSemanticColor,
    designTokens,
)
from .font import setFontFamilies

SCHEMA_VERSION = 1

# Exact fields persisted by qconfig's save path (saveConfig=True).
BASIC_CONFIG_FIELDS = frozenset({"baseTheme", "accentColor", "fontFamilies", "materialMode"})

_KNOWN_TOP_FIELDS = frozenset(
    {
        "schemaVersion",
        "name",
        "baseTheme",
        "accentColor",
        "density",
        "reducedMotion",
        "materialMode",
        "fontFamilies",
        "colors",
        "metrics",
        "motionMs",
    }
)

_FORBIDDEN_SNIPPETS = ("<script", "</script", "javascript:", "@import", "url(", ";", "{", "}", "/*")

# Bounds for numeric metrics (logical px)
METRIC_BOUNDS: Dict[str, Tuple[int, int]] = {
    "controlHeight": (20, 64),
    "tableRowHeight": (20, 72),
    "iconSize": (10, 40),
    "spacing": (0, 32),
    "pageMargin": (0, 64),
    "controlRadius": (0, 24),
    "overlayRadius": (0, 32),
    "containerRadius": (0, 32),
    "focusRingWidth": (1, 6),
    "navBarHeight": (32, 96),
    "navItemHeight": (24, 80),
    "navIconSize": (12, 36),
    "navItemRadius": (0, 24),
    "navFontSize": (10, 24),
    "navIndicatorHeight": (1, 8),
    "commandBarHeight": (24, 72),
    "commandButtonHeight": (22, 68),
    "commandIconSize": (10, 36),
    "commandSpacing": (0, 24),
    "commandItemHeight": (20, 60),
    "commandFontSize": (10, 24),
    "drawerTitleFontSize": (11, 32),
    "drawerCloseButtonSize": (20, 56),
    "drawerBorderRadius": (0, 24),
    "inputFontSize": (10, 24),
    "inputPaddingX": (2, 28),
    "gridHeaderHeight": (24, 64),
    "gridFontSize": (10, 24),
    "formFieldSpacing": (4, 36),
    "formLabelFontSize": (10, 24),
    "formHelpFontSize": (9, 20),
    "paletteWidth": (320, 960),
    "paletteMaxHeight": (200, 800),
    "paletteItemHeight": (24, 72),
    "paletteSearchHeight": (28, 64),
}

DEFAULT_METRIC_RANGE = (0, 1200)
MOTION_DURATION_RANGE = (0, 5000)

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGBA_COLOR_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*(\d+(?:\.\d+)?))?\s*\)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation finding (error or warning)."""

    severity: str  # "error" | "warning"
    path: str
    message: str

    def format(self) -> str:
        prefix = "错误" if self.severity == "error" else "提示"
        return f"[{prefix}] {self.path}: {self.message}"


class DraftValidationError(ValueError):
    """Raised when validating or committing a draft containing errors."""

    def __init__(self, issues: List[ValidationIssue]):
        self.issues = list(issues)
        summary = "; ".join(i.format() for i in self.issues if i.severity == "error")
        super().__init__(summary or "主题草稿校验失败")


@dataclass(frozen=True)
class DraftDiffItem:
    """Structured difference between two ThemeDraft states."""

    path: str
    label: str
    before: str
    after: str


@dataclass(frozen=True)
class DraftPatch:
    """Explicit additions/updates and explicit removals between a baseline and target draft."""

    removedColorSlots: Tuple[Tuple[str, str], ...] = ()  # ((TOKEN_NAME, 'light'|'dark'), ...)
    removedMetrics: Tuple[str, ...] = ()
    removedMotion: Tuple[str, ...] = ()

    @property
    def hasRemovals(self) -> bool:
        return bool(self.removedColorSlots or self.removedMetrics or self.removedMotion)


@dataclass(frozen=True)
class DraftConflict:
    """Three-way conflict when both external state and user draft modified the same setting."""

    path: str
    label: str
    openedValue: str
    externalValue: str
    draftValue: str


@dataclass(frozen=True)
class ApplyResult:
    """Detailed outcome of applying a draft globally."""

    applied: bool
    issues: List[ValidationIssue]
    configSaved: bool = False
    configError: Optional[str] = None


@dataclass
class ThemeDraft:
    """Declarative sparse representation of theme overrides."""

    schemaVersion: int = SCHEMA_VERSION
    name: str = ""
    baseTheme: Optional[str] = None  # "light" | "dark" | "auto" | None (keep current)
    accentColor: Optional[str] = None
    density: Optional[str] = None  # "compact" | "standard" | "comfortable" | None
    reducedMotion: Optional[bool] = None
    materialMode: Optional[str] = None  # "solid" | "mica" | "acrylic" | "high_contrast" | None
    fontFamilies: Optional[List[str]] = None
    colors: Dict[str, Dict[str, str]] = field(default_factory=dict)
    metrics: Dict[str, int] = field(default_factory=dict)
    motionMs: Dict[str, int] = field(default_factory=dict)

    def copy(self) -> "ThemeDraft":
        return deepcopy(self)

    def changeCount(self) -> int:
        count = 0
        for attr in ("baseTheme", "accentColor", "density", "reducedMotion", "materialMode", "fontFamilies"):
            if getattr(self, attr) is not None:
                count += 1
        for pair in self.colors.values():
            if isinstance(pair, dict):
                count += sum(1 for v in pair.values() if v is not None and v != "")
        count += len(self.metrics)
        count += len(self.motionMs)
        return count

    def toDict(self, *, sparse: bool = True) -> Dict[str, Any]:
        """Serialize draft to a clean declarative JSON-compatible dictionary."""
        data: Dict[str, Any] = {"schemaVersion": int(self.schemaVersion)}
        if self.name or not sparse:
            data["name"] = self.name
        if self.baseTheme is not None or not sparse:
            data["baseTheme"] = self.baseTheme
        if self.accentColor is not None or not sparse:
            data["accentColor"] = self.accentColor
        if self.density is not None or not sparse:
            data["density"] = self.density
        if self.reducedMotion is not None or not sparse:
            data["reducedMotion"] = bool(self.reducedMotion)
        if self.materialMode is not None or not sparse:
            data["materialMode"] = self.materialMode
        if self.fontFamilies is not None or not sparse:
            data["fontFamilies"] = list(self.fontFamilies)
        if self.colors or not sparse:
            colors_out: Dict[str, Dict[str, str]] = {}
            for key, pair in sorted(self.colors.items()):
                if not isinstance(pair, dict):
                    continue
                cleaned = {
                    slot: str(val)
                    for slot, val in pair.items()
                    if slot in ("light", "dark") and val is not None and str(val).strip() != ""
                }
                if cleaned:
                    colors_out[key] = cleaned
            if colors_out or not sparse:
                data["colors"] = colors_out
        if self.metrics or not sparse:
            data["metrics"] = {k: int(v) for k, v in sorted(self.metrics.items())}
        if self.motionMs or not sparse:
            data["motionMs"] = {k: int(v) for k, v in sorted(self.motionMs.items())}
        return data

    def toJson(self, *, indent: int = 2) -> str:
        return json.dumps(self.toDict(sparse=True), ensure_ascii=False, indent=indent)


def _contains_forbidden_syntax(text: str) -> bool:
    low = text.lower()
    return any(tok in low for tok in _FORBIDDEN_SNIPPETS)


def parse_color_string(value: Any) -> QColor:
    """Parse a declarative color string (#RRGGBB, #AARRGGBB, rgb/rgba) into a valid QColor."""
    if not isinstance(value, str):
        raise ValueError(f"颜色必须是字符串，当前类型：{type(value).__name__}")
    raw = value.strip()
    if not raw:
        raise ValueError("颜色字符串不能为空")
    if _contains_forbidden_syntax(raw):
        raise ValueError(f"颜色值包含不允许的样式或脚本字符：{raw!r}")

    if _HEX_COLOR_RE.match(raw):
        c = QColor(raw)
        if c.isValid():
            return c
        raise ValueError(f"无效的十六进制颜色：{raw!r}")

    m = _RGBA_COLOR_RE.match(raw)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
            raise ValueError(f"RGB 分量超出 0..255：{raw!r}")
        a_str = m.group(4)
        if a_str is None:
            return QColor(r, g, b, 255)
        a_val = float(a_str)
        if a_val <= 1.0:
            a_int = int(round(a_val * 255))
        elif a_val <= 255.0:
            a_int = int(round(a_val))
        else:
            raise ValueError(f"Alpha 分量超出范围：{raw!r}")
        return QColor(r, g, b, max(0, min(255, a_int)))

    raise ValueError(f"不支持的颜色格式（请使用 #RRGGBB、#AARRGGBB 或 rgba(...)）：{raw!r}")


def format_qcolor(color: QColor) -> str:
    """Format QColor declaratively as #RRGGBB (opaque) or rgba(r, g, b, a)."""
    if not color.isValid():
        return ""
    if color.alpha() == 255:
        return color.name().upper()
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha() / 255.0:.3f})"


def _semantic_token_map() -> Dict[str, SemanticColor]:
    return {t.name: t for t in SemanticColor}


def _motion_token_map() -> Dict[str, MotionToken]:
    return {t.name: t for t in MotionToken}


def _known_metric_names() -> frozenset:
    names = set()
    for d in DENSITY_METRICS.values():
        names.update(d.keys())
    return frozenset(names)


def validate_draft_dict(data: Any) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    """Validate raw JSON dictionary strictly without mutating global state.

    Returns (draft_or_None, issues). Unknown top-level or token fields generate warnings;
    future schemaVersion, bad types, forbidden script/QSS tokens, and out-of-range values
    generate errors.
    """
    issues: List[ValidationIssue] = []
    if not isinstance(data, dict):
        issues.append(ValidationIssue("error", "$", "草稿根节点必须是 JSON 对象"))
        return None, issues

    # Schema version check
    version = data.get("schemaVersion")
    if version is None:
        issues.append(ValidationIssue("warning", "schemaVersion", f"缺少版本号，按版本 {SCHEMA_VERSION} 解析"))
        version = SCHEMA_VERSION
    elif not isinstance(version, int) or isinstance(version, bool):
        issues.append(ValidationIssue("error", "schemaVersion", "版本号必须是整数"))
        return None, issues
    elif version > SCHEMA_VERSION:
        issues.append(
            ValidationIssue(
                "error",
                "schemaVersion",
                f"不支持未来版本 {version}（当前最高支持 {SCHEMA_VERSION}），已拒绝覆盖",
            )
        )
        return None, issues
    elif version < 1:
        issues.append(ValidationIssue("error", "schemaVersion", f"非法版本号：{version}"))
        return None, issues

    # Warn on unknown top-level keys
    for key in sorted(data.keys()):
        if key not in _KNOWN_TOP_FIELDS:
            issues.append(ValidationIssue("warning", key, "未知字段，导入时将被忽略"))

    name = data.get("name", "")
    if not isinstance(name, str):
        issues.append(ValidationIssue("error", "name", "名称必须是字符串"))
        name = ""
    elif _contains_forbidden_syntax(name):
        issues.append(ValidationIssue("warning", "name", "名称包含特殊样式字符，建议仅用纯文本"))

    # Base theme
    base_theme = data.get("baseTheme")
    if base_theme is not None:
        if not isinstance(base_theme, str) or base_theme.lower() not in ("light", "dark", "auto"):
            issues.append(ValidationIssue("error", "baseTheme", f"无效的基础主题：{base_theme!r}（仅支持 light/dark/auto）"))
            base_theme = None
        else:
            base_theme = base_theme.lower()

    # Accent color
    accent_color = data.get("accentColor")
    if accent_color is not None:
        try:
            c = parse_color_string(accent_color)
            accent_color = c.name().upper()
        except ValueError as exc:
            issues.append(ValidationIssue("error", "accentColor", str(exc)))
            accent_color = None

    # Density
    density_val = data.get("density")
    valid_densities = {m.value for m in DensityMode}
    if density_val is not None:
        if not isinstance(density_val, str) or density_val.lower() not in valid_densities:
            issues.append(
                ValidationIssue("error", "density", f"无效密度：{density_val!r}（可选：{', '.join(sorted(valid_densities))}）")
            )
            density_val = None
        else:
            density_val = density_val.lower()

    # Reduced motion
    reduced_motion = data.get("reducedMotion")
    if reduced_motion is not None and not isinstance(reduced_motion, bool):
        issues.append(ValidationIssue("error", "reducedMotion", "必须为布尔值 true/false"))
        reduced_motion = None

    # Material mode
    material_val = data.get("materialMode")
    valid_materials = {m.value for m in MaterialMode}
    if material_val is not None:
        if not isinstance(material_val, str) or material_val.lower() not in valid_materials:
            issues.append(
                ValidationIssue(
                    "error",
                    "materialMode",
                    f"无效材质模式：{material_val!r}（可选：{', '.join(sorted(valid_materials))}）",
                )
            )
            material_val = None
        else:
            material_val = material_val.lower()

    # Font families
    font_families = data.get("fontFamilies")
    parsed_fonts: Optional[List[str]] = None
    if font_families is not None:
        if not isinstance(font_families, list) or not font_families:
            issues.append(ValidationIssue("error", "fontFamilies", "字体列表必须为非空字符串数组"))
        else:
            parsed_fonts = []
            for idx, fam in enumerate(font_families):
                if not isinstance(fam, str) or not fam.strip():
                    issues.append(ValidationIssue("error", f"fontFamilies[{idx}]", "字体名称必须是非空字符串"))
                elif _contains_forbidden_syntax(fam):
                    issues.append(ValidationIssue("error", f"fontFamilies[{idx}]", f"字体名包含不允许的字符：{fam!r}"))
                else:
                    parsed_fonts.append(fam.strip())

    # Semantic color overrides
    colors_raw = data.get("colors")
    parsed_colors: Dict[str, Dict[str, str]] = {}
    sem_map = _semantic_token_map()
    if colors_raw is not None:
        if not isinstance(colors_raw, dict):
            issues.append(ValidationIssue("error", "colors", "colors 必须是对象"))
        else:
            for tok_name, pair in colors_raw.items():
                if tok_name not in sem_map:
                    issues.append(ValidationIssue("warning", f"colors.{tok_name}", "未知颜色令牌，已忽略"))
                    continue
                if not isinstance(pair, dict):
                    issues.append(ValidationIssue("error", f"colors.{tok_name}", "令牌颜色映射必须是包含 light/dark 的对象"))
                    continue
                entry: Dict[str, str] = {}
                for slot, val in pair.items():
                    if slot not in ("light", "dark"):
                        issues.append(ValidationIssue("warning", f"colors.{tok_name}.{slot}", "未知主题槽位，已忽略"))
                        continue
                    if val is None or val == "":
                        continue
                    try:
                        c = parse_color_string(val)
                        entry[slot] = format_qcolor(c)
                    except ValueError as exc:
                        issues.append(ValidationIssue("error", f"colors.{tok_name}.{slot}", str(exc)))
                if entry:
                    parsed_colors[tok_name] = entry

    # Metrics
    metrics_raw = data.get("metrics")
    parsed_metrics: Dict[str, int] = {}
    known_metrics = _known_metric_names()
    if metrics_raw is not None:
        if not isinstance(metrics_raw, dict):
            issues.append(ValidationIssue("error", "metrics", "metrics 必须是对象"))
        else:
            for m_name, m_val in metrics_raw.items():
                if m_name not in known_metrics:
                    issues.append(ValidationIssue("warning", f"metrics.{m_name}", "未知尺寸令牌，已忽略"))
                    continue
                if not isinstance(m_val, (int, float)) or isinstance(m_val, bool):
                    issues.append(ValidationIssue("error", f"metrics.{m_name}", "尺寸必须是数值"))
                    continue
                iv = int(round(m_val))
                lo, hi = METRIC_BOUNDS.get(m_name, DEFAULT_METRIC_RANGE)
                if not (lo <= iv <= hi):
                    issues.append(ValidationIssue("error", f"metrics.{m_name}", f"数值 {iv} 超出允许范围 [{lo}, {hi}]"))
                    continue
                parsed_metrics[m_name] = iv

    # Motion durations
    motion_raw = data.get("motionMs")
    parsed_motion: Dict[str, int] = {}
    motion_map = _motion_token_map()
    if motion_raw is not None:
        if not isinstance(motion_raw, dict):
            issues.append(ValidationIssue("error", "motionMs", "motionMs 必须是对象"))
        else:
            for tok_name, dur in motion_raw.items():
                if tok_name not in motion_map:
                    issues.append(ValidationIssue("warning", f"motionMs.{tok_name}", "未知动效令牌，已忽略"))
                    continue
                if not isinstance(dur, (int, float)) or isinstance(dur, bool):
                    issues.append(ValidationIssue("error", f"motionMs.{tok_name}", "时长必须是数值（毫秒）"))
                    continue
                iv = int(round(dur))
                lo, hi = MOTION_DURATION_RANGE
                if not (lo <= iv <= hi):
                    issues.append(ValidationIssue("error", f"motionMs.{tok_name}", f"时长 {iv}ms 超出范围 [{lo}, {hi}]"))
                    continue
                parsed_motion[tok_name] = iv

    draft = ThemeDraft(
        schemaVersion=version,
        name=name,
        baseTheme=base_theme,
        accentColor=accent_color,
        density=density_val,
        reducedMotion=reduced_motion,
        materialMode=material_val,
        fontFamilies=parsed_fonts,
        colors=parsed_colors,
        metrics=parsed_metrics,
        motionMs=parsed_motion,
    )
    return draft, issues


def validate_draft(draft: ThemeDraft) -> List[ValidationIssue]:
    """Validate an in-memory ThemeDraft instance."""
    _, issues = validate_draft_dict(draft.toDict(sparse=True))
    return issues


def parse_draft_json(text: str) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    """Parse JSON text into a validated ThemeDraft plus issues list."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [ValidationIssue("error", "$", f"JSON 解析失败：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）")]
    return validate_draft_dict(raw)


def load_draft_json(path: Union[str, Path]) -> Tuple[Optional[ThemeDraft], List[ValidationIssue]]:
    """Load and validate a theme draft JSON file from disk."""
    p = Path(path)
    if not p.exists():
        return None, [ValidationIssue("error", str(p), "文件不存在")]
    try:
        content = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [ValidationIssue("error", str(p), f"读取文件失败：{exc}")]
    return parse_draft_json(content)


def save_draft_json(draft: ThemeDraft, path: Union[str, Path], *, validate: bool = True) -> Path:
    """Write a declarative theme draft JSON atomically to disk."""
    if validate:
        issues = validate_draft(draft)
        if any(i.severity == "error" for i in issues):
            raise DraftValidationError(issues)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = draft.toJson(indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".theme_draft_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def draft_from_current(*, name: str = "", includeGlobals: bool = True) -> ThemeDraft:
    """Build a ThemeDraft reflecting currently active global overrides."""
    ov = designTokens.globalOverrides()
    colors: Dict[str, Dict[str, str]] = {}
    for token, (lc, dc) in ov["colors"].items():
        entry: Dict[str, str] = {}
        if lc is not None:
            entry["light"] = format_qcolor(lc)
        if dc is not None:
            entry["dark"] = format_qcolor(dc)
        if entry:
            colors[token.name] = entry
    theme_mode = qconfig.get(qconfig.themeMode)
    has_explicit_mat = designTokens.hasExplicitMaterialMode()
    draft = ThemeDraft(
        schemaVersion=SCHEMA_VERSION,
        name=name,
        baseTheme=theme_mode.value.lower() if includeGlobals else None,
        accentColor=qconfig.get(qconfig.themeColor).name().upper() if includeGlobals else None,
        density=ov["density"].value if includeGlobals or ov["density"] != DensityMode.STANDARD else None,
        reducedMotion=ov["reducedMotion"] if includeGlobals or ov["reducedMotion"] else None,
        materialMode=ov["materialMode"].value if includeGlobals or has_explicit_mat else None,
        fontFamilies=list(qconfig.get(qconfig.fontFamilies)) if includeGlobals else None,
        colors=colors,
        metrics=dict(ov["metrics"]),
        motionMs={k.name: int(v) for k, v in ov["durations"].items()},
    )
    return draft


def draft_from_widget(widget: QWidget, *, name: str = "") -> ThemeDraft:
    """Build a sparse ThemeDraft reflecting overrides attached directly to widget."""
    snap = designTokens.snapshotWidget(widget)
    if not snap:
        return ThemeDraft(schemaVersion=SCHEMA_VERSION, name=name)
    colors: Dict[str, Dict[str, str]] = {}
    for token, (lc, dc) in snap["colors"].items():
        entry: Dict[str, str] = {}
        if lc is not None:
            entry["light"] = format_qcolor(lc)
        if dc is not None:
            entry["dark"] = format_qcolor(dc)
        if entry:
            colors[token.name] = entry
    return ThemeDraft(
        schemaVersion=SCHEMA_VERSION,
        name=name,
        density=snap["density"].value if snap["density"] is not None else None,
        reducedMotion=snap["reducedMotion"],
        materialMode=snap["materialMode"].value if snap["materialMode"] is not None else None,
        colors=colors,
        metrics=dict(snap["metrics"]),
        motionMs={k.name: int(v) for k, v in snap["durations"].items()},
    )


def diff_drafts(before: ThemeDraft, after: ThemeDraft) -> List[DraftDiffItem]:
    """Compute a human-readable structured diff between two drafts."""
    diffs: List[DraftDiffItem] = []

    def _fmt(v):
        if v is None:
            return "(跟随默认)"
        if isinstance(v, bool):
            return "开启" if v else "关闭"
        if isinstance(v, list):
            return ", ".join(str(x) for x in v)
        return str(v)

    scalar_fields = [
        ("baseTheme", "基础主题"),
        ("accentColor", "强调色"),
        ("density", "界面密度"),
        ("reducedMotion", "减少动效"),
        ("materialMode", "材质模式"),
        ("fontFamilies", "字体栈"),
    ]
    for attr, label in scalar_fields:
        bv, av = getattr(before, attr), getattr(after, attr)
        if bv != av:
            diffs.append(DraftDiffItem(attr, label, _fmt(bv), _fmt(av)))

    all_color_keys = sorted(set(before.colors.keys()) | set(after.colors.keys()))
    for key in all_color_keys:
        b_pair = before.colors.get(key, {})
        a_pair = after.colors.get(key, {})
        for slot, slot_label in (("light", "浅色"), ("dark", "深色")):
            bv, av = b_pair.get(slot), a_pair.get(slot)
            if bv != av:
                diffs.append(DraftDiffItem(f"colors.{key}.{slot}", f"颜色 {key} ({slot_label})", _fmt(bv), _fmt(av)))

    all_metrics = sorted(set(before.metrics.keys()) | set(after.metrics.keys()))
    for key in all_metrics:
        bv, av = before.metrics.get(key), after.metrics.get(key)
        if bv != av:
            diffs.append(DraftDiffItem(f"metrics.{key}", f"尺寸 {key}", _fmt(bv), _fmt(av)))

    all_motion = sorted(set(before.motionMs.keys()) | set(after.motionMs.keys()))
    for key in all_motion:
        bv, av = before.motionMs.get(key), after.motionMs.get(key)
        if bv != av:
            diffs.append(DraftDiffItem(f"motionMs.{key}", f"动效 {key} (ms)", _fmt(bv), _fmt(av)))

    return diffs


def build_draft_patch(before: ThemeDraft, after: ThemeDraft) -> DraftPatch:
    """Compute explicit slot-level removals required to transform `before` into `after`."""
    removed_color_slots: List[Tuple[str, str]] = []
    for key, b_pair in sorted(before.colors.items()):
        if not isinstance(b_pair, dict):
            continue
        a_pair = after.colors.get(key, {}) if isinstance(after.colors.get(key), dict) else {}
        for slot in ("light", "dark"):
            b_val = b_pair.get(slot)
            a_val = a_pair.get(slot)
            if b_val and not a_val:
                removed_color_slots.append((key, slot))
    removed_metrics = tuple(sorted(k for k in before.metrics.keys() if k not in after.metrics))
    removed_motion = tuple(sorted(k for k in before.motionMs.keys() if k not in after.motionMs))
    return DraftPatch(
        removedColorSlots=tuple(removed_color_slots),
        removedMetrics=removed_metrics,
        removedMotion=removed_motion,
    )


def merge_drafts(base: ThemeDraft, incoming: ThemeDraft) -> ThemeDraft:
    """Merge only fields and color slots explicitly present in `incoming` into `base`.

    Absent (None) scalar fields and missing color/metric/motion keys in `incoming`
    are preserved from `base` and are NOT treated as deletions.
    """
    merged = base.copy()
    if incoming.name:
        merged.name = incoming.name
    for attr in ("baseTheme", "accentColor", "density", "reducedMotion", "materialMode", "fontFamilies"):
        val = getattr(incoming, attr)
        if val is not None:
            setattr(merged, attr, deepcopy(val))
    for tok_name, pair in incoming.colors.items():
        if not isinstance(pair, dict):
            continue
        dest = merged.colors.setdefault(tok_name, {})
        for slot in ("light", "dark"):
            if slot in pair and pair[slot] is not None and str(pair[slot]).strip() != "":
                dest[slot] = str(pair[slot])
        if not dest:
            merged.colors.pop(tok_name, None)
    for k, v in incoming.metrics.items():
        merged.metrics[k] = int(v)
    for k, v in incoming.motionMs.items():
        merged.motionMs[k] = int(v)
    return merged


def _fmt_diff_value(v: Any) -> str:
    if v is None:
        return "(跟随默认)"
    if isinstance(v, bool):
        return "开启" if v else "关闭"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return str(v)


def _iter_draft_paths(d: ThemeDraft) -> Dict[str, Tuple[str, Any]]:
    """Flatten a draft into comparable path -> (human label, raw value)."""
    out: Dict[str, Tuple[str, Any]] = {
        "baseTheme": ("外观模式", d.baseTheme),
        "accentColor": ("主题色", d.accentColor),
        "density": ("界面密度", d.density),
        "reducedMotion": ("减少动效", d.reducedMotion),
        "materialMode": ("窗口材质", d.materialMode),
        "fontFamilies": ("字体栈", list(d.fontFamilies) if d.fontFamilies is not None else None),
    }
    for tok in SemanticColor:
        pair = d.colors.get(tok.name, {})
        for slot, slot_label in (("light", "浅色"), ("dark", "深色")):
            out[f"colors.{tok.name}.{slot}"] = (f"颜色 {tok.name} ({slot_label})", pair.get(slot))
    all_metrics = set(d.metrics.keys())
    for k in sorted(all_metrics):
        out[f"metrics.{k}"] = (f"尺寸 {k}", d.metrics.get(k))
    all_motion = set(d.motionMs.keys())
    for k in sorted(all_motion):
        out[f"motionMs.{k}"] = (f"动效 {k} (ms)", d.motionMs.get(k))
    return out


def _get_draft_value(d: ThemeDraft, path: str) -> Any:
    if path in ("baseTheme", "accentColor", "density", "reducedMotion", "materialMode"):
        return getattr(d, path)
    if path == "fontFamilies":
        return list(d.fontFamilies) if d.fontFamilies is not None else None
    if path.startswith("colors."):
        _, tok_name, slot = path.split(".", 2)
        return d.colors.get(tok_name, {}).get(slot)
    if path.startswith("metrics."):
        return d.metrics.get(path.split(".", 1)[1])
    if path.startswith("motionMs."):
        return d.motionMs.get(path.split(".", 1)[1])
    return None


def _set_draft_value(d: ThemeDraft, path: str, value: Any) -> None:
    if path in ("baseTheme", "accentColor", "density", "reducedMotion", "materialMode"):
        setattr(d, path, value)
        return
    if path == "fontFamilies":
        d.fontFamilies = list(value) if value is not None else None
        return
    if path.startswith("colors."):
        _, tok_name, slot = path.split(".", 2)
        if value is None or value == "":
            if tok_name in d.colors:
                d.colors[tok_name].pop(slot, None)
                if not d.colors[tok_name]:
                    d.colors.pop(tok_name, None)
        else:
            d.colors.setdefault(tok_name, {})[slot] = str(value)
        return
    if path.startswith("metrics."):
        k = path.split(".", 1)[1]
        if value is None:
            d.metrics.pop(k, None)
        else:
            d.metrics[k] = int(value)
        return
    if path.startswith("motionMs."):
        k = path.split(".", 1)[1]
        if value is None:
            d.motionMs.pop(k, None)
        else:
            d.motionMs[k] = int(value)


def detect_draft_conflicts(
    opened: ThemeDraft,
    current_global: ThemeDraft,
    user_draft: ThemeDraft,
) -> List[DraftConflict]:
    """Find paths changed in BOTH external global state and user draft relative to `opened`."""
    conflicts: List[DraftConflict] = []
    all_paths: Dict[str, str] = {}
    for d in (opened, current_global, user_draft):
        for p, (lbl, _v) in _iter_draft_paths(d).items():
            all_paths.setdefault(p, lbl)
    for path in sorted(all_paths.keys()):
        ov = _get_draft_value(opened, path)
        ev = _get_draft_value(current_global, path)
        uv = _get_draft_value(user_draft, path)
        if ev != ov and uv != ov and ev != uv:
            conflicts.append(
                DraftConflict(
                    path=path,
                    label=all_paths[path],
                    openedValue=_fmt_diff_value(ov),
                    externalValue=_fmt_diff_value(ev),
                    draftValue=_fmt_diff_value(uv),
                )
            )
    return conflicts


def resolve_three_way_draft(
    opened: ThemeDraft,
    current_global: ThemeDraft,
    user_draft: ThemeDraft,
    choices: Optional[Dict[str, str]] = None,
) -> ThemeDraft:
    """Build merged draft from opened/external/user.

    - Independent external changes are preserved.
    - Independent user changes are applied.
    - Conflicting paths follow `choices[path]` in {'external', 'draft'} (default: 'draft').
    """
    merged = current_global.copy()
    choice_map = choices or {}
    all_paths = set()
    for d in (opened, current_global, user_draft):
        all_paths.update(_iter_draft_paths(d).keys())
    for path in sorted(all_paths):
        ov = _get_draft_value(opened, path)
        ev = _get_draft_value(current_global, path)
        uv = _get_draft_value(user_draft, path)
        if uv == ov:
            # User didn't touch -> keep external value
            continue
        if ev == ov or ev == uv:
            # External didn't touch (or same change) -> apply user value
            _set_draft_value(merged, path, uv)
        else:
            pick = choice_map.get(path, "draft")
            if pick == "draft":
                _set_draft_value(merged, path, uv)
            # else keep external already in merged
    return merged


def evaluate_draft_color(
    draft: ThemeDraft,
    token: SemanticColor,
    theme: Theme,
) -> QColor:
    """Pure read-only evaluation of a semantic color from `draft` without touching global state."""
    dark = theme == Theme.DARK
    slot = "dark" if dark else "light"
    pair = draft.colors.get(token.name, {})
    raw = pair.get(slot)
    if raw:
        try:
            return parse_color_string(raw)
        except ValueError:
            pass
    hc = (draft.materialMode or MaterialMode.SOLID.value) == MaterialMode.HIGH_CONTRAST.value
    accent_base: Optional[QColor] = None
    if draft.accentColor:
        try:
            accent_base = parse_color_string(draft.accentColor)
        except ValueError:
            accent_base = None
    return _defaultSemanticColor(token, Theme.DARK if dark else Theme.LIGHT, highContrast=hc, accentBase=accent_base)


def evaluate_draft_metric(draft: ThemeDraft, name: str, default: Optional[int] = None) -> Optional[int]:
    """Pure read-only evaluation of a metric token from `draft`."""
    if name in draft.metrics:
        return int(draft.metrics[name])
    dmode = DensityMode(draft.density or DensityMode.STANDARD.value)
    return DENSITY_METRICS[dmode].get(name, default)


def evaluate_draft_duration(draft: ThemeDraft, token: MotionToken) -> int:
    """Pure read-only evaluation of effective motion duration (0 ms when reducedMotion=True)."""
    if draft.reducedMotion:
        return 0
    if token.name in draft.motionMs:
        return int(draft.motionMs[token.name])
    return MOTION_DURATIONS[token]


def evaluate_draft_font_families(draft: ThemeDraft) -> List[str]:
    """Pure read-only evaluation of effective font family stack from `draft`."""
    if draft.fontFamilies:
        return list(draft.fontFamilies)
    return list(qconfig.get(qconfig.fontFamilies))


def apply_draft_to_widget(
    widget: QWidget,
    draft: ThemeDraft,
    *,
    replace: bool = True,
    baseDraft: Optional[ThemeDraft] = None,
) -> List[ValidationIssue]:
    """Validate and apply a draft strictly as local subtree overrides on widget.

    Uses a single batchUpdate() so subscribers refresh once. Raises DraftValidationError
    without modifying widget state if any error exists. When `baseDraft` is supplied,
    items explicitly removed relative to `baseDraft` are masked locally so the preview
    simulates true default fallback without altering global state.
    """
    issues = validate_draft(draft)
    if any(i.severity == "error" for i in issues):
        raise DraftValidationError(issues)

    sem_map = _semantic_token_map()
    motion_map = _motion_token_map()
    patch = build_draft_patch(baseDraft, draft) if baseDraft is not None else DraftPatch()
    with designTokens.batchUpdate():
        if replace:
            designTokens.clearWidgetOverrides(widget)
        if draft.density is not None:
            designTokens.setWidgetDensity(widget, DensityMode(draft.density))
        if draft.reducedMotion is not None:
            designTokens.setWidgetReducedMotion(widget, bool(draft.reducedMotion))
        if draft.materialMode is not None:
            designTokens.setWidgetMaterialMode(widget, MaterialMode(draft.materialMode))
        if draft.accentColor is not None:
            designTokens.setWidgetAccentColor(widget, parse_color_string(draft.accentColor))
        if draft.fontFamilies is not None:
            designTokens.setWidgetFontFamilies(widget, list(draft.fontFamilies))
        # Apply explicit masks first for removed items so preview never leaks stale global overrides
        for tok_name, slot in patch.removedColorSlots:
            tok = sem_map.get(tok_name)
            if tok is not None:
                designTokens.maskWidgetSemanticColor(widget, tok, slot, True)
        for m_name in patch.removedMetrics:
            designTokens.maskWidgetMetric(widget, m_name, True)
        for tok_name in patch.removedMotion:
            tok = motion_map.get(tok_name)
            if tok is not None:
                designTokens.maskWidgetMotionDuration(widget, tok, True)
        for tok_name, pair in draft.colors.items():
            tok = sem_map.get(tok_name)
            if tok is None:
                continue
            lc = parse_color_string(pair["light"]) if pair.get("light") else None
            dc = parse_color_string(pair["dark"]) if pair.get("dark") else None
            if lc is not None or dc is not None:
                designTokens.setWidgetSemanticColor(widget, tok, light=lc, dark=dc)
        for m_name, m_val in draft.metrics.items():
            designTokens.setWidgetMetric(widget, m_name, int(m_val))
        for tok_name, dur in draft.motionMs.items():
            tok = motion_map.get(tok_name)
            if tok is not None:
                designTokens.setWidgetMotionDuration(widget, tok, int(dur))
    return issues


def _commit_draft_runtime_and_config(
    draft: ThemeDraft,
    *,
    saveConfig: bool = False,
    baseDraft: Optional[ThemeDraft] = None,
    removals: Optional[DraftPatch] = None,
) -> ApplyResult:
    issues = validate_draft(draft)
    if any(i.severity == "error" for i in issues):
        raise DraftValidationError(issues)

    sem_map = _semantic_token_map()
    motion_map = _motion_token_map()
    patch = removals if removals is not None else (
        build_draft_patch(baseDraft, draft) if baseDraft is not None else DraftPatch()
    )

    # First commit runtime values in one atomic batch (never write config inside batch)
    with designTokens.batchUpdate():
        if draft.baseTheme is not None:
            theme_enum = {
                "light": Theme.LIGHT,
                "dark": Theme.DARK,
                "auto": Theme.AUTO,
            }[draft.baseTheme]
            setTheme(theme_enum, save=False)
        if draft.accentColor is not None:
            setThemeColor(draft.accentColor, save=False)
        if draft.fontFamilies is not None:
            setFontFamilies(list(draft.fontFamilies), save=False)
        if draft.density is not None:
            designTokens.setDensity(DensityMode(draft.density))
        if draft.reducedMotion is not None:
            designTokens.setReducedMotion(bool(draft.reducedMotion))
        if draft.materialMode is not None:
            designTokens.setMaterialMode(MaterialMode(draft.materialMode))

        # Explicit slot/key removals
        for tok_name, slot in patch.removedColorSlots:
            tok = sem_map.get(tok_name)
            if tok is not None:
                designTokens.clearSemanticColorSlot(tok, slot)
        for m_name in patch.removedMetrics:
            designTokens.clearMetricOverride(m_name)
        for tok_name in patch.removedMotion:
            tok = motion_map.get(tok_name)
            if tok is not None:
                designTokens.clearMotionDurationOverride(tok)

        # Explicit additions / updates (preserve untouched slot when only one slot present)
        current_colors = designTokens.globalOverrides()["colors"]
        for tok_name, pair in draft.colors.items():
            tok = sem_map.get(tok_name)
            if tok is None:
                continue
            has_l = bool(pair.get("light"))
            has_d = bool(pair.get("dark"))
            if not (has_l or has_d):
                continue
            # If baseDraft was provided (designer full commit), slots absent in draft were cleared above.
            # If baseDraft is None (sparse API), preserve existing untouched slot from global state.
            existing_l, existing_d = current_colors.get(tok, (None, None))
            lc = parse_color_string(pair["light"]) if has_l else (None if baseDraft is not None else existing_l)
            dc = parse_color_string(pair["dark"]) if has_d else (None if baseDraft is not None else existing_d)
            if lc is not None or dc is not None:
                designTokens.setSemanticColorOverride(tok, light=lc, dark=dc)
        for m_name, m_val in draft.metrics.items():
            designTokens.setMetricOverride(m_name, int(m_val))
        for tok_name, dur in draft.motionMs.items():
            tok = motion_map.get(tok_name)
            if tok is not None:
                designTokens.setMotionDurationOverride(tok, int(dur))

    if not saveConfig:
        # Session-only commit: do NOT mutate qconfig.windowMaterial / windowEffect here
        # so a later save of another setting cannot accidentally persist session material.
        return ApplyResult(applied=True, issues=issues, configSaved=False, configError=None)

    # Explicit save: write material request into both the new WindowMaterial field
    # and the mirrored legacy WindowEffect field before persisting config.json.
    if draft.materialMode is not None:
        qconfig.set(qconfig._cfg.windowMaterial, draft.materialMode, save=False)

    try:
        qconfig.save()
        return ApplyResult(applied=True, issues=issues, configSaved=True, configError=None)
    except Exception as exc:
        return ApplyResult(applied=True, issues=issues, configSaved=False, configError=str(exc))


def apply_draft_global(
    draft: ThemeDraft,
    *,
    saveConfig: bool = False,
    baseDraft: Optional[ThemeDraft] = None,
    removals: Optional[DraftPatch] = None,
) -> List[ValidationIssue]:
    """Validate and commit a draft globally in one atomic batch update.

    Preserves untouched fields unless specified. When `baseDraft` or `removals` is given,
    explicitly removed color slots, metrics, and motion overrides are cleared atomically.
    Caller explicitly chooses saveConfig.
    """
    res = _commit_draft_runtime_and_config(draft, saveConfig=saveConfig, baseDraft=baseDraft, removals=removals)
    return res.issues


def apply_draft_global_detailed(
    draft: ThemeDraft,
    *,
    saveConfig: bool = False,
    baseDraft: Optional[ThemeDraft] = None,
    removals: Optional[DraftPatch] = None,
) -> ApplyResult:
    """Same as apply_draft_global(), but reports config save failures distinctly from runtime commit."""
    return _commit_draft_runtime_and_config(draft, saveConfig=saveConfig, baseDraft=baseDraft, removals=removals)


class DraftHistory:
    """Undo/redo stack for ThemeDraft with key-based coalescing for slider drags."""

    def __init__(self, initial: ThemeDraft, *, maxDepth: int = 80):
        self._stack: List[ThemeDraft] = [initial.copy()]
        self._index: int = 0
        self._lastKey: Optional[str] = None
        self._maxDepth = max(4, int(maxDepth))

    @property
    def current(self) -> ThemeDraft:
        return self._stack[self._index].copy()

    def canUndo(self) -> bool:
        return self._index > 0

    def canRedo(self) -> bool:
        return self._index < len(self._stack) - 1

    def depth(self) -> int:
        return len(self._stack)

    def push(self, draft: ThemeDraft, *, coalesceKey: Optional[str] = None) -> None:
        if draft.toDict(sparse=True) == self._stack[self._index].toDict(sparse=True):
            return
        # Truncate redo branch
        if self._index < len(self._stack) - 1:
            self._stack = self._stack[: self._index + 1]
        if coalesceKey and coalesceKey == self._lastKey and self._index > 0:
            self._stack[self._index] = draft.copy()
        else:
            self._stack.append(draft.copy())
            self._index += 1
            if len(self._stack) > self._maxDepth:
                overflow = len(self._stack) - self._maxDepth
                self._stack = self._stack[overflow:]
                self._index = max(0, self._index - overflow)
        self._lastKey = coalesceKey

    def commitBreak(self) -> None:
        """Stop coalescing subsequent pushes with the previous drag gesture."""
        self._lastKey = None

    def undo(self) -> Optional[ThemeDraft]:
        if not self.canUndo():
            return None
        self._index -= 1
        self._lastKey = None
        return self.current

    def redo(self) -> Optional[ThemeDraft]:
        if not self.canRedo():
            return None
        self._index += 1
        self._lastKey = None
        return self.current
