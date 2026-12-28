# coding:utf-8
"""Reusable inline editors, dialogs, and inspection panels for M13 Theme Designer."""

from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..widgets.combo_box import ComboBox
from ..widgets.scroll_bar import SmoothScrollDelegate

from ...common.config import Theme, isDarkThemeMode
from ...common.design_tokens import DENSITY_METRICS, DensityMode, MaterialMode, SemanticColor
from ...common.theme_a11y import (
    ContrastCheckResult,
    DpiMetricsSnapshot,
    MaterialCapabilities,
    composite_color,
    contrast_pair_tokens,
)
from ...common.theme_draft import (
    DraftConflict,
    DraftDiffItem,
    ThemeDraft,
    ValidationIssue,
    merge_drafts,
)
from .catalog import (
    ACCENT_PRESETS,
    DENSITY_LABELS,
    FONT_PRESETS,
    MATERIAL_LABELS,
    entry_save_scope_label,
    human_diff_label,
    material_mode_label,
)
from .material_bridge import (
    MaterialDiagnosticSnapshot,
    format_readback,
)


def _format_diff_row_value(val: str) -> str:
    return val if val else "(跟随默认)"


def chrome_palette(dark: Optional[bool] = None) -> Dict[str, str]:
    """Compute WCAG AA+ host-theme chrome palette using library SemanticColor tokens."""
    is_dark = isDarkThemeMode() if dark is None else bool(dark)
    theme_enum = Theme.DARK if is_dark else Theme.LIGHT
    bg_hex = "#202020" if is_dark else "#F5F5F5"
    panel_hex = "#272727" if is_dark else "#FFFFFF"
    panel_q = QColor(panel_hex)

    def _on_panel(tok: SemanticColor) -> str:
        return composite_color(tok.color(theme_enum), panel_q).name().upper()

    warn_bg_hex = _on_panel(SemanticColor.WARNING_BG)
    warn_fg_hex = composite_color(SemanticColor.WARNING.color(theme_enum), QColor(warn_bg_hex)).name().upper()
    return {
        "dark": "1" if is_dark else "0",
        "bg": bg_hex,
        "panelBg": panel_hex,
        "fg": "#F2F2F2" if is_dark else "#1F1F1F",
        "muted": _on_panel(SemanticColor.TEXT_SECONDARY),
        "border": "#3F3F3F" if is_dark else "#E0E0E0",
        "btnBg": "#323232" if is_dark else "#FFFFFF",
        "btnHover": "#3D3D3D" if is_dark else "#F0F0F0",
        "selBg": "#1D4F7A" if is_dark else "#E5F1FA",
        "selFg": "#FFFFFF" if is_dark else "#004E8C",
        "selBorder": "#4CA0E0" if is_dark else "#0078D4",
        "link": _on_panel(SemanticColor.INFO),
        "accent": _on_panel(SemanticColor.ACCENT),
        "success": _on_panel(SemanticColor.SUCCESS),
        "warning": _on_panel(SemanticColor.WARNING),
        "warningBg": warn_bg_hex,
        "warningFgOnBg": warn_fg_hex,
        "warningBorder": "#B89500" if is_dark else "#D4A72C",
        "error": _on_panel(SemanticColor.ERROR),
        "checkboxBorder": "#9A9A9A" if is_dark else "#767676",
        "checkboxBg": "#1F1F1F" if is_dark else "#FFFFFF",
    }


# ------------------------------------------------------------------
# Piecewise 0–5000 ms motion slider (0–500 fine, 500–5000 coarse)
# ------------------------------------------------------------------
class NonLinearMotionSlider(QWidget):
    """Slider spanning 0–5000 ms with fine resolution in 0–500 ms and full reach above."""

    valueChangedMs = Signal(int)
    sliderReleased = Signal()

    FINE_MAX_MS = 500
    MAX_MS = 5000
    SLIDER_MID = 500
    SLIDER_MAX = 1000

    @classmethod
    def msToSlider(cls, ms: int) -> int:
        v = max(0, min(cls.MAX_MS, int(ms)))
        if v <= cls.FINE_MAX_MS:
            return v
        frac = (v - cls.FINE_MAX_MS) / float(cls.MAX_MS - cls.FINE_MAX_MS)
        return cls.SLIDER_MID + int(round(frac * (cls.SLIDER_MAX - cls.SLIDER_MID)))

    @classmethod
    def sliderToMs(cls, pos: int) -> int:
        p = max(0, min(cls.SLIDER_MAX, int(pos)))
        if p <= cls.SLIDER_MID:
            return p
        frac = (p - cls.SLIDER_MID) / float(cls.SLIDER_MAX - cls.SLIDER_MID)
        # Round to nearest 10 ms in coarse segment for clean UX
        raw = cls.FINE_MAX_MS + frac * (cls.MAX_MS - cls.FINE_MAX_MS)
        return max(cls.FINE_MAX_MS, min(cls.MAX_MS, int(round(raw / 10.0) * 10)))

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._syncing = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setRange(0, self.SLIDER_MAX)
        self.slider.setSingleStep(10)
        self.slider.setPageStep(50)
        self.slider.setTickPosition(QSlider.TicksBelow)
        self.slider.setTickInterval(250)
        self.slider.setAccessibleName("调整动效时长滑块（前段 0 到 500 毫秒细调，后段 500 到 5000 毫秒）")
        self.slider.valueChanged.connect(self._on_pos_changed)
        self.slider.sliderReleased.connect(self.sliderReleased.emit)
        layout.addWidget(self.slider)

        ticks = QHBoxLayout()
        ticks.setContentsMargins(0, 0, 0, 0)
        self._tick_labels: List[QLabel] = []
        pal = chrome_palette()
        for text, align in (
            ("0", Qt.AlignLeft),
            ("250", Qt.AlignCenter),
            ("500 ms", Qt.AlignCenter),
            ("2000", Qt.AlignCenter),
            ("5000 ms", Qt.AlignRight),
        ):
            lbl = QLabel(text, self)
            lbl.setAlignment(align | Qt.AlignVCenter)
            lbl.setStyleSheet(f"font-size: 11px; color: {pal['muted']};")
            ticks.addWidget(lbl, 1)
            self._tick_labels.append(lbl)
        layout.addLayout(ticks)

    def applyTheme(self, pal: Dict[str, str]) -> None:
        style = f"font-size: 11px; color: {pal['muted']};"
        for lbl in self._tick_labels:
            lbl.setStyleSheet(style)

    def _on_pos_changed(self, pos: int) -> None:
        if self._syncing:
            return
        self.valueChangedMs.emit(self.sliderToMs(pos))

    def setValueMs(self, ms: int) -> None:
        self._syncing = True
        try:
            self.slider.setValue(self.msToSlider(ms))
        finally:
            self._syncing = False

    def valueMs(self) -> int:
        return self.sliderToMs(self.slider.value())


# ------------------------------------------------------------------
# Accent swatch picker (5 named presets + custom "＋" button)
# ------------------------------------------------------------------
class AccentSwatchPicker(QWidget):
    """Named accent preset swatches with checkmarks + custom color picker button."""

    colorSelected = Signal(str)  # uppercase #RRGGBB

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._current = "#009FAA"
        self._dark_chrome = False
        self._buttons: List[Tuple[str, str, QPushButton]] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        for hex_val, name in ACCENT_PRESETS:
            short = name.replace("默认", "").replace("Fluent ", "").replace("活力", "").replace("森林", "").replace("优雅", "")
            btn = QPushButton(short, self)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(34)
            btn.setToolTip(f"{name} ({hex_val})")
            btn.setAccessibleName(f"主题色预设：{name} {hex_val}")
            btn.clicked.connect(lambda _c=False, hx=hex_val: self._emit_preset(hx))
            layout.addWidget(btn, 1)
            self._buttons.append((hex_val.upper(), short, btn))

        self.customBtn = QPushButton("＋", self)
        self.customBtn.setCursor(Qt.PointingHandCursor)
        self.customBtn.setFixedSize(36, 34)
        self.customBtn.setToolTip("自定义取色…")
        self.customBtn.setAccessibleName("打开取色器自定义主题色")
        self.customBtn.clicked.connect(self._open_picker)
        layout.addWidget(self.customBtn)

        self.setCurrentColor(self._current)

    def _emit_preset(self, hex_val: str) -> None:
        self.setCurrentColor(hex_val)
        self.colorSelected.emit(hex_val.upper())

    def _open_picker(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._current), self, "选择主题色")
        if chosen.isValid():
            hx = chosen.name().upper()
            self.setCurrentColor(hx)
            self.colorSelected.emit(hx)

    def setDarkChrome(self, dark: bool) -> None:
        self._dark_chrome = bool(dark)
        self.setCurrentColor(self._current)

    def setCurrentColor(self, hex_val: str) -> None:
        norm = (hex_val or "").strip().upper()
        self._current = norm
        sel_ring = "#FFFFFF" if self._dark_chrome else "#111111"
        matched = False
        for hx, short, btn in self._buttons:
            is_sel = hx == norm
            if is_sel:
                matched = True
            btn.setChecked(is_sel)
            btn.setText(f"{short} ✓" if is_sel else short)
            # Pick high-contrast text color on swatch background
            c = QColor(hx)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            fg = "#000000" if lum > 155 else "#FFFFFF"
            border = f"2px solid {sel_ring}" if is_sel else "1px solid rgba(128,128,128,0.45)"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; color: {fg}; border: {border}; "
                f"border-radius: 5px; font-weight: {'700' if is_sel else '500'}; padding: 2px 4px; }}"
                f"QPushButton:focus {{ border: 2px solid #0078D4; }}"
            )
        if not matched and QColor(norm).isValid():
            c = QColor(norm)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            fg = "#000000" if lum > 155 else "#FFFFFF"
            self.customBtn.setText("✓")
            self.customBtn.setToolTip(f"自定义主题色 ({norm})")
            self.customBtn.setStyleSheet(
                f"QPushButton {{ background-color: {norm}; color: {fg}; border: 2px solid {sel_ring}; "
                f"border-radius: 5px; font-weight: 700; }}"
                f"QPushButton:focus {{ border: 2px solid #0078D4; }}"
            )
        else:
            self.customBtn.setText("＋")
            self.customBtn.setToolTip("自定义取色…")
            self.customBtn.setStyleSheet("")


# ------------------------------------------------------------------
# 3-row mini density list preview
# ------------------------------------------------------------------
class DensityMiniPreview(QFrame):
    """Compact 3-row visual schematic showing row height & spacing for active density."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("M13DensityMiniPreview")
        self.setAccessibleName("界面密度三行示意")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(8, 6, 8, 6)
        self._layout.setSpacing(4)
        self._rows: List[QLabel] = []
        for text in ("工程方案 A · 已同步", "工程方案 B · 待确认", "工程方案 C · 审核中"):
            lbl = QLabel(text, self)
            lbl.setStyleSheet("border-radius: 3px; padding: 0 8px; font-size: 12px;")
            self._layout.addWidget(lbl)
            self._rows.append(lbl)
        self.setDensityMode(DensityMode.STANDARD, dark=False)

    def setDensityMode(self, mode: DensityMode, *, dark: bool = False) -> None:
        m = DENSITY_METRICS[mode]
        row_h = max(20, min(38, int(m["tableRowHeight"] * 0.72)))
        gap = max(2, min(10, int(m["spacing"] * 0.6)))
        self._layout.setSpacing(gap)
        bg = "#2C2C2C" if dark else "#FFFFFF"
        alt = "#353535" if dark else "#F4F6F8"
        fg = "#F0F0F0" if dark else "#222222"
        border = "#444444" if dark else "#E0E0E0"
        self.setStyleSheet(f"QFrame#M13DensityMiniPreview {{ background: {alt}; border: 1px solid {border}; border-radius: 6px; }}")
        for idx, lbl in enumerate(self._rows):
            lbl.setFixedHeight(row_h)
            rbg = bg if idx % 2 == 0 else alt
            lbl.setStyleSheet(f"background: {rbg}; color: {fg}; border-radius: 3px; padding: 0 8px; font-size: 12px;")


# ------------------------------------------------------------------
# Font stack editor (Chinese sample + preferred + expandable fallback list)
# ------------------------------------------------------------------
def check_font_availability(families: List[str]) -> Tuple[bool, Optional[str], str]:
    """Check whether preferred font is installed; avoid claiming exact fallback when uncertain."""
    try:
        installed = {f.lower() for f in QFontDatabase.families()}
    except Exception:
        return True, None, "无法检测系统字体库"
    if not families:
        return False, None, "字体列表不能为空"
    # Generic CSS families are always acceptable fallbacks
    generics = {"sans-serif", "serif", "monospace", "system-ui"}
    preferred = families[0].strip()
    if preferred.lower() in generics or preferred.lower() in installed:
        return True, preferred, f"首选字体「{preferred}」可用"
    # Find first listed fallback that exists in installed font families
    for fb in families[1:]:
        f = fb.strip()
        if f.lower() in generics or f.lower() in installed:
            return False, f, f"首选字体「{preferred}」不可用，将回退到「{f}」"
    return False, None, f"首选字体「{preferred}」不可用，当前系统将使用默认回退字体"


class FontStackEditor(QWidget):
    """Inline font editor with Chinese sample, presets, and expandable fallback order editor."""

    fontsChanged = Signal(list)
    validationError = Signal(str)  # empty string means valid

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._families: List[str] = ["Segoe UI", "Microsoft YaHei", "PingFang SC"]
        self._syncing = False
        self._fallback_expanded = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Sample card
        self.sampleLabel = QLabel("中文 English 123 · -42.50 mm\n项目管理 · 工程方案 A（已同步）", self)
        self.sampleLabel.setWordWrap(True)
        self.sampleLabel.setStyleSheet("padding: 10px; border: 1px solid rgba(128,128,128,0.35); border-radius: 6px;")
        self.sampleLabel.setAccessibleName("字体效果预览样例")
        layout.addWidget(self.sampleLabel)

        self.preferredLabel = QLabel("", self)
        self.preferredLabel.setWordWrap(True)
        layout.addWidget(self.preferredLabel)

        self.availabilityLabel = QLabel("", self)
        self.availabilityLabel.setWordWrap(True)
        self.availabilityLabel.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.availabilityLabel)

        # Quick presets
        preset_title = QLabel("快速选择：", self)
        preset_title.setStyleSheet("font-weight: 600;")
        layout.addWidget(preset_title)
        for label, fams in FONT_PRESETS:
            btn = QPushButton(label, self)
            btn.setAccessibleName(f"使用字体预设：{label}")
            btn.clicked.connect(lambda _c=False, fs=fams: self._emit_families(list(fs)))
            layout.addWidget(btn)

        # Expandable fallback order editor
        self.toggleFallbackBtn = QPushButton("备用字体 ›", self)
        self.toggleFallbackBtn.setAccessibleName("展开或收起备用字体顺序编辑")
        self.toggleFallbackBtn.clicked.connect(self._toggle_fallback)
        layout.addWidget(self.toggleFallbackBtn)

        self.fallbackContainer = QWidget(self)
        fb_l = QVBoxLayout(self.fallbackContainer)
        fb_l.setContentsMargins(0, 4, 0, 0)
        fb_l.setSpacing(6)

        self.fallbackList = QListWidget(self.fallbackContainer)
        self.fallbackList.setAccessibleName("字体优先顺序列表")
        self.fallbackList.setMaximumHeight(130)
        self._fallback_scroll_delegate = SmoothScrollDelegate(self.fallbackList)
        fb_l.addWidget(self.fallbackList)

        order_row = QHBoxLayout()
        self.upBtn = QPushButton("上移", self.fallbackContainer)
        self.upBtn.setAccessibleName("将选中字体上移")
        self.upBtn.clicked.connect(lambda: self._move_selected(-1))
        self.downBtn = QPushButton("下移", self.fallbackContainer)
        self.downBtn.setAccessibleName("将选中字体下移")
        self.downBtn.clicked.connect(lambda: self._move_selected(1))
        self.removeBtn = QPushButton("移除", self.fallbackContainer)
        self.removeBtn.setAccessibleName("移除选中字体")
        self.removeBtn.clicked.connect(self._remove_selected)
        order_row.addWidget(self.upBtn)
        order_row.addWidget(self.downBtn)
        order_row.addWidget(self.removeBtn)
        fb_l.addLayout(order_row)

        add_row = QHBoxLayout()
        self.addEdit = QLineEdit(self.fallbackContainer)
        self.addEdit.setPlaceholderText("输入字体名，如 Consolas")
        self.addEdit.setAccessibleName("新增字体名称")
        self.addEdit.returnPressed.connect(self._add_font)
        self.addBtn = QPushButton("添加", self.fallbackContainer)
        self.addBtn.setAccessibleName("添加字体到回退列表")
        self.addBtn.clicked.connect(self._add_font)
        add_row.addWidget(self.addEdit, 1)
        add_row.addWidget(self.addBtn)
        fb_l.addLayout(add_row)

        self.errorLabel = QLabel("", self.fallbackContainer)
        self._chrome_pal: Dict[str, str] = chrome_palette()
        self._avail_state: str = "ok"  # "ok" | "warn" | "error"
        self.errorLabel.setStyleSheet(f"color: {self._chrome_pal['error']}; font-size: 12px;")
        self.errorLabel.setWordWrap(True)
        self.errorLabel.hide()
        fb_l.addWidget(self.errorLabel)

        self.fallbackContainer.hide()
        layout.addWidget(self.fallbackContainer)

        self.setFamilies(self._families)

    def applyTheme(self, pal: Dict[str, str]) -> None:
        self._chrome_pal = dict(pal)
        self.errorLabel.setStyleSheet(f"color: {pal['error']}; font-size: 12px;")
        if self._avail_state == "ok":
            color = pal["success"]
        elif self._avail_state == "warn":
            color = pal["warning"]
        else:
            color = pal["error"]
        self.availabilityLabel.setStyleSheet(f"font-size: 12px; color: {color};")

    def _toggle_fallback(self) -> None:
        self._fallback_expanded = not self._fallback_expanded
        self.fallbackContainer.setVisible(self._fallback_expanded)
        self.toggleFallbackBtn.setText("备用字体 ▾" if self._fallback_expanded else "备用字体 ›")

    def setFamilies(self, families: List[str]) -> None:
        self._syncing = True
        try:
            self._families = [f.strip() for f in (families or []) if f and f.strip()]
            self.fallbackList.clear()
            for idx, fam in enumerate(self._families):
                role = "首选" if idx == 0 else f"备用 {idx}"
                it = QListWidgetItem(f"{role} · {fam}")
                it.setData(Qt.UserRole, fam)
                self.fallbackList.addItem(it)
            if self._families:
                f = QFont()
                f.setFamilies(self._families)
                f.setPointSize(11)
                self.sampleLabel.setFont(f)
                self.preferredLabel.setText(f"首选字体：{self._families[0]}")
                ok, _fb, msg = check_font_availability(self._families)
                self._avail_state = "ok" if ok else "warn"
                self.availabilityLabel.setText(msg)
                color = self._chrome_pal["success"] if ok else self._chrome_pal["warning"]
                self.availabilityLabel.setStyleSheet(f"font-size: 12px; color: {color};")
                self.errorLabel.hide()
            else:
                self._avail_state = "error"
                self.preferredLabel.setText("首选字体：（未设置）")
                self.availabilityLabel.setText("字体列表为空，请至少添加一种字体")
                self.availabilityLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['error']};")
        finally:
            self._syncing = False

    def _emit_families(self, fams: List[str]) -> None:
        if not fams:
            self.errorLabel.setText("字体列表不能为空，请至少保留一种字体")
            self.errorLabel.show()
            self.validationError.emit("字体列表不能为空")
            return
        self.errorLabel.hide()
        self.validationError.emit("")
        self.setFamilies(fams)
        self.fontsChanged.emit(list(fams))

    def _move_selected(self, delta: int) -> None:
        row = self.fallbackList.currentRow()
        if row < 0:
            return
        new_row = row + delta
        if not (0 <= new_row < len(self._families)):
            return
        fams = list(self._families)
        fams[row], fams[new_row] = fams[new_row], fams[row]
        self._emit_families(fams)
        self.fallbackList.setCurrentRow(new_row)

    def _remove_selected(self) -> None:
        row = self.fallbackList.currentRow()
        if row < 0:
            return
        if len(self._families) <= 1:
            self.errorLabel.setText("请至少保留一种字体，无法移除最后一项")
            self.errorLabel.show()
            self.validationError.emit("字体列表不能为空")
            return
        fams = list(self._families)
        fams.pop(row)
        self._emit_families(fams)
        if fams:
            self.fallbackList.setCurrentRow(min(row, len(fams) - 1))

    def _add_font(self) -> None:
        name = self.addEdit.text().strip()
        if not name:
            return
        if any(ch in name for ch in (";", "{", "}", "<", ">", "url(")):
            self.errorLabel.setText("字体名称包含不允许的样式或脚本字符")
            self.errorLabel.show()
            self.validationError.emit("字体名称包含非法字符")
            return
        self.addEdit.clear()
        fams = list(self._families)
        if name not in fams:
            fams.append(name)
        self._emit_families(fams)


# ------------------------------------------------------------------
# Change list panel (expands in place above bottom bar)
# ------------------------------------------------------------------
class ChangeListPanel(QFrame):
    """Expandable list of pending draft changes with jump & per-item revert."""

    jumpRequested = Signal(str)     # diff path
    revertRequested = Signal(str)   # diff path
    revertAllRequested = Signal()
    closeRequested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("M13ChangeListPanel")
        self.setMaximumHeight(240)
        self.setStyleSheet(
            "QFrame#M13ChangeListPanel { border-top: 1px solid rgba(128,128,128,0.35); "
            "background: rgba(128,128,128,0.06); }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        self.titleLabel = QLabel("修改清单", self)
        f = self.titleLabel.font()
        f.setBold(True)
        self.titleLabel.setFont(f)
        hdr.addWidget(self.titleLabel)
        hdr.addStretch(1)

        self.revertAllBtn = QPushButton("放弃全部修改", self)
        self.revertAllBtn.setAccessibleName("放弃全部未应用的修改（可撤销）")
        self.revertAllBtn.clicked.connect(self.revertAllRequested.emit)
        hdr.addWidget(self.revertAllBtn)

        self.closeBtn = QPushButton("收起", self)
        self.closeBtn.setAccessibleName("收起修改清单")
        self.closeBtn.clicked.connect(self.closeRequested.emit)
        hdr.addWidget(self.closeBtn)
        layout.addLayout(hdr)

        self.table = QTableWidget(0, 5, self)
        self._table_scroll_delegate = SmoothScrollDelegate(self.table)
        self.table.setHorizontalHeaderLabels(["设置", "打开时", "修改后", "保存范围", "操作"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 130)
        self.table.setColumnWidth(3, 126)
        self.table.setColumnWidth(4, 132)
        self.table.setMinimumHeight(110)
        layout.addWidget(self.table, 1)

    def setDiffs(self, diffs: List[DraftDiffItem]) -> None:
        self.titleLabel.setText(f"修改清单（{len(diffs)} 项待应用）")
        self.revertAllBtn.setEnabled(bool(diffs))
        self.table.setRowCount(len(diffs))
        for r, item in enumerate(diffs):
            self.table.setItem(r, 0, QTableWidgetItem(human_diff_label(item.path)))
            self.table.setItem(r, 1, QTableWidgetItem(_format_diff_row_value(item.before)))
            self.table.setItem(r, 2, QTableWidgetItem(_format_diff_row_value(item.after)))
            self.table.setItem(r, 3, QTableWidgetItem(entry_save_scope_label(item.path)))

            ops = QWidget(self.table)
            ol = QHBoxLayout(ops)
            ol.setContentsMargins(4, 2, 4, 2)
            ol.setSpacing(4)
            jbtn = QPushButton("定位", ops)
            jbtn.setAccessibleName(f"定位到 {human_diff_label(item.path)}")
            jbtn.clicked.connect(lambda _c=False, p=item.path: self.jumpRequested.emit(p))
            rbtn = QPushButton("撤回", ops)
            rbtn.setAccessibleName(f"撤回 {human_diff_label(item.path)} 的修改")
            rbtn.clicked.connect(lambda _c=False, p=item.path: self.revertRequested.emit(p))
            ol.addWidget(jbtn)
            ol.addWidget(rbtn)
            self.table.setCellWidget(r, 4, ops)
            self.table.setRowHeight(r, 34)


# ------------------------------------------------------------------
# Import diff dialog (merge vs replace for partial JSON files)
# ------------------------------------------------------------------
class ImportDiffDialog(QDialog):
    """Preview Chinese diff, warnings, and merge/replace options before importing JSON."""

    def __init__(
        self,
        current: ThemeDraft,
        incoming: ThemeDraft,
        warnings: List[ValidationIssue],
        diffs_replace: List[DraftDiffItem],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("导入主题草稿 · 差异预览")
        self.resize(680, 480)
        self._current = current
        self._incoming = incoming
        self._merged = merge_drafts(current, incoming)
        self._mode = "merge"  # "merge" | "replace"

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Compute fields that would be removed under full replace
        self._removed_on_replace = self._find_removed_items(current, incoming)

        self.summaryLabel = QLabel("", self)
        self.summaryLabel.setWordWrap(True)
        layout.addWidget(self.summaryLabel)

        # Merge vs replace radio choices
        mode_row = QHBoxLayout()
        self.mergeRadio = QRadioButton("合并到当前草稿（仅更新文件中出现的字段）", self)
        self.replaceRadio = QRadioButton("替换全部草稿", self)
        self.mergeRadio.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.mergeRadio)
        grp.addButton(self.replaceRadio)
        self.mergeRadio.toggled.connect(self._on_mode_changed)
        mode_row.addWidget(self.mergeRadio)
        mode_row.addWidget(self.replaceRadio)
        mode_row.addStretch(1)
        layout.addLayout(mode_row)

        pal = chrome_palette()
        self.removedWarnLabel = QLabel("", self)
        self.removedWarnLabel.setWordWrap(True)
        self.removedWarnLabel.setStyleSheet(
            f"color: {pal['warningFgOnBg']}; background: {pal['warningBg']}; "
            f"border: 1px solid {pal['warningBorder']}; padding: 6px; border-radius: 4px;"
        )
        self.removedWarnLabel.hide()
        layout.addWidget(self.removedWarnLabel)

        if warnings:
            warn_box = QLabel(
                "\n".join(w.format() for w in warnings[:6])
                + (f"\n…其余 {len(warnings) - 6} 条" if len(warnings) > 6 else ""),
                self,
            )
            warn_box.setWordWrap(True)
            warn_box.setStyleSheet(
                f"color: {pal['warningFgOnBg']}; background: {pal['warningBg']}; "
                f"border: 1px solid {pal['warningBorder']}; padding: 6px; border-radius: 4px;"
            )
            layout.addWidget(warn_box)

        self.table = QTableWidget(0, 3, self)
        self._table_scroll_delegate = SmoothScrollDelegate(self.table)
        self.table.setHorizontalHeaderLabels(["设置项", "当前草稿", "导入后"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.okBtn = btns.button(QDialogButtonBox.Ok)
        self.okBtn.setText("确认合并到草稿")
        btns.button(QDialogButtonBox.Cancel).setText("取消")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        self._refresh_table()

    def _find_removed_items(self, current: ThemeDraft, incoming: ThemeDraft) -> List[str]:
        removed: List[str] = []
        for k, pair in sorted(current.colors.items()):
            inc_pair = incoming.colors.get(k, {})
            for slot in ("light", "dark"):
                if pair.get(slot) and not inc_pair.get(slot):
                    removed.append(human_diff_label(f"colors.{k}.{slot}"))
        for k in sorted(current.metrics.keys()):
            if k not in incoming.metrics:
                removed.append(human_diff_label(f"metrics.{k}"))
        for k in sorted(current.motionMs.keys()):
            if k not in incoming.motionMs:
                removed.append(human_diff_label(f"motionMs.{k}"))
        return removed

    def _on_mode_changed(self, merge_checked: bool) -> None:
        self._mode = "merge" if merge_checked else "replace"
        self.okBtn.setText("确认合并到草稿" if merge_checked else "确认替换全部草稿")
        self._refresh_table()

    def _refresh_table(self) -> None:
        from ...common.theme_draft import diff_drafts

        target = self._merged if self._mode == "merge" else self._incoming
        diffs = diff_drafts(self._current, target)
        mode_text = "合并" if self._mode == "merge" else "替换"
        self.summaryLabel.setText(f"以「{mode_text}」方式导入后，共 {len(diffs)} 项变化。")
        if self._mode == "replace" and self._removed_on_replace:
            names = "、".join(self._removed_on_replace[:8])
            if len(self._removed_on_replace) > 8:
                names += f" 等 {len(self._removed_on_replace)} 项"
            self.removedWarnLabel.setText(f"替换模式将移除以下当前自定义项：{names}")
            self.removedWarnLabel.show()
        else:
            self.removedWarnLabel.hide()

        self.table.setRowCount(len(diffs))
        for r, item in enumerate(diffs):
            self.table.setItem(r, 0, QTableWidgetItem(human_diff_label(item.path)))
            self.table.setItem(r, 1, QTableWidgetItem(_format_diff_row_value(item.before)))
            self.table.setItem(r, 2, QTableWidgetItem(_format_diff_row_value(item.after)))

    def selectedMode(self) -> str:
        return self._mode

    def resultDraft(self) -> ThemeDraft:
        return self._merged.copy() if self._mode == "merge" else self._incoming.copy()


# ------------------------------------------------------------------
# Conflict resolution dialog (external window modified global theme)
# ------------------------------------------------------------------
class ConflictResolveDialog(QDialog):
    """Resolve conflicts when another window modified global theme while designer was open."""

    def __init__(self, conflicts: List[DraftConflict], preserved_count: int, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("检测到外部主题修改 · 冲突确认")
        self.resize(680, 380)
        self._choices: Dict[str, str] = {c.path: "draft" for c in conflicts}
        self._combos: List[Tuple[str, ComboBox]] = []

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        intro = QLabel(
            f"外部窗口已修改主题。{preserved_count} 项互不冲突的外部修改将自动保留；"
            f"以下 {len(conflicts)} 项同时被修改，请选择保留哪一方：",
            self,
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        table = QTableWidget(len(conflicts), 4, self)
        self._table_scroll_delegate = SmoothScrollDelegate(table)
        table.setHorizontalHeaderLabels(["设置项", "外部最新值", "我的修改", "选择"])
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        for r, c in enumerate(conflicts):
            table.setItem(r, 0, QTableWidgetItem(human_diff_label(c.path)))
            table.setItem(r, 1, QTableWidgetItem(c.externalValue))
            table.setItem(r, 2, QTableWidgetItem(c.draftValue))
            combo = ComboBox(table)
            combo.addItem("使用我的修改", userData="draft")
            combo.addItem("保留外部修改", userData="external")
            combo.setMinimumWidth(144)
            combo.setAccessibleName(f"{human_diff_label(c.path)} 冲突选择")
            table.setCellWidget(r, 3, combo)
            table.setRowHeight(r, 40)
            self._combos.append((c.path, combo))
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        table.setColumnWidth(3, 156)
        layout.addWidget(table, 1)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        btns.button(QDialogButtonBox.Ok).setText("按所选应用")
        btns.button(QDialogButtonBox.Cancel).setText("取消提交")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def choices(self) -> Dict[str, str]:
        return {path: str(cb.currentData()) for path, cb in self._combos}


# ------------------------------------------------------------------
# Read-only Inspection Drawer (contrast pairs, DPI, material, keys)
# ------------------------------------------------------------------
class InspectionDrawer(QFrame):
    """Read-only technical details drawer in the preview pane."""

    jumpToColorToken = Signal(str)  # SemanticColor.name
    closeRequested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("M13InspectionDrawer")
        self.setStyleSheet(
            "QFrame#M13InspectionDrawer { border: 1px solid rgba(128,128,128,0.35); border-radius: 8px; "
            "background: rgba(128,128,128,0.06); }"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)

        hdr = QHBoxLayout()
        title = QLabel("检查详情（只读）", self)
        f = title.font()
        f.setBold(True)
        title.setFont(f)
        hdr.addWidget(title)
        hdr.addStretch(1)
        close_btn = QPushButton("收起", self)
        close_btn.setAccessibleName("收起检查详情")
        close_btn.clicked.connect(self.closeRequested.emit)
        hdr.addWidget(close_btn)
        root.addLayout(hdr)

        self.summaryLabel = QLabel("", self)
        self.summaryLabel.setWordWrap(True)
        root.addWidget(self.summaryLabel)

        self._chrome_pal: Dict[str, str] = chrome_palette()
        self.techLabel = QLabel("", self)
        self.techLabel.setWordWrap(True)
        self.techLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        root.addWidget(self.techLabel)

        self.contrastTable = QTableWidget(0, 4, self)
        self._contrast_scroll_delegate = SmoothScrollDelegate(self.contrastTable)
        self.contrastTable.setHorizontalHeaderLabels(["配色组合", "对比度", "结果", "定位"])
        self.contrastTable.setEditTriggers(QTableWidget.NoEditTriggers)
        self.contrastTable.setSelectionMode(QTableWidget.NoSelection)
        self.contrastTable.setWordWrap(False)
        self.contrastTable.verticalHeader().setVisible(False)
        self.contrastTable.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.contrastTable.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.contrastTable.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.contrastTable.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.contrastTable.setColumnWidth(1, 74)
        self.contrastTable.setColumnWidth(2, 118)
        self.contrastTable.setColumnWidth(3, 68)
        self.contrastTable.setMinimumHeight(165)
        self.contrastTable.setMaximumHeight(240)
        root.addWidget(self.contrastTable)

    def applyTheme(self, pal: Dict[str, str]) -> None:
        self._chrome_pal = dict(pal)
        self.techLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        for r in range(self.contrastTable.rowCount()):
            res_item = self.contrastTable.item(r, 2)
            if res_item is not None and "提醒" in res_item.text():
                res_item.setForeground(QColor(pal["error"]))

    def updateInfo(
        self,
        *,
        theme_label: str,
        checks: List[ContrastCheckResult],
        dpi: DpiMetricsSnapshot,
        requested_material: Any,
        effective_material: Any,
        material_note: str,
        caps: MaterialCapabilities,
        active_key_info: str = "",
        material_snapshot: Optional[MaterialDiagnosticSnapshot] = None,
        window_reports: Optional[List[MaterialDiagnosticSnapshot]] = None,
        local_blur_info: Optional[Dict[str, Any]] = None,
        restrictions: Optional[List[str]] = None,
    ) -> None:
        failed = [c for c in checks if not c.passed]
        min_pair = min(checks, key=lambda c: c.ratio) if checks else None
        min_text = f"最低 {min_pair.label} = {min_pair.ratio}:1 ({min_pair.grade})" if min_pair else ""
        self.summaryLabel.setText(
            f"当前视角：{theme_label} · 对比度 {len(checks) - len(failed)}/{len(checks)} 通过"
            + (f"（{len(failed)} 项提醒）" if failed else "")
            + (f" · {min_text}" if min_text else "")
        )
        req_zh = material_mode_label(requested_material)[0]
        eff_zh = material_mode_label(effective_material)[0]
        tech_lines = [
            f"材质：已选 {req_zh}，当前使用 {eff_zh} · {material_note}",
        ]
        if material_snapshot is not None:
            acc_txt = (
                "是" if material_snapshot.apiAccepted is True
                else ("否" if material_snapshot.apiAccepted is False else "未返回")
            )
            tech_lines.append(
                f"后端：{material_snapshot.backend} · 状态：{material_snapshot.statusLabel}"
                f" · 接口接受：{acc_txt} · 回读：{format_readback(material_snapshot.readback)}"
            )
            if material_snapshot.fallbackReason:
                tech_lines.append(f"说明/降级原因：{material_snapshot.fallbackReason}")
        if local_blur_info is not None:
            tech_lines.append(f"局部模糊：{local_blur_info.get('note', '')}")
        if restrictions:
            tech_lines.append("系统限制：" + "；".join(restrictions[:3]))
        if window_reports:
            win_parts = []
            for rep in window_reports:
                reason = f"（{rep.fallbackReason}）" if rep.fallbackReason else ""
                win_parts.append(f"{rep.windowTitle}[{rep.windowClass}]={rep.effective}/{rep.statusLabel}{reason}")
            tech_lines.append("各窗口应用结果：" + " | ".join(win_parts))
        tech_lines.extend([
            f"平台：{caps.platform} · Build {caps.windowsBuild or 'N/A'} · DPR={dpi.dpr} · DPI={dpi.logicalDpiX:.0f}×{dpi.logicalDpiY:.0f}",
            f"字体度量：{dpi.sampleFontPx}px 行高 {dpi.lineHeightPx}px · 省略示例：{dpi.elidedSample}",
        ])
        if active_key_info:
            tech_lines.append(f"当前键名：{active_key_info}")
        self.techLabel.setText("\n".join(tech_lines))

        # Sort failed pairs first for visibility
        ordered = sorted(checks, key=lambda c: (c.passed, c.ratio))
        self.contrastTable.setRowCount(len(ordered))
        for r, item in enumerate(ordered):
            pair_txt = f"{item.label} ({item.fgHex} / {item.bgHex})"
            self.contrastTable.setItem(r, 0, QTableWidgetItem(pair_txt))
            self.contrastTable.setItem(r, 1, QTableWidgetItem(f"{item.ratio:.2f}:1"))
            res_text = f"✓ {item.grade}" if item.passed else f"⚠ 提醒 (<{item.minRequired}:1)"
            res_item = QTableWidgetItem(res_text)
            if not item.passed:
                res_item.setForeground(QColor(self._chrome_pal["error"]))
            self.contrastTable.setItem(r, 2, res_item)
            pair_tokens = contrast_pair_tokens(item.pairId)
            if pair_tokens is not None:
                fg_tok = pair_tokens[0]
                btn = QPushButton("调整", self.contrastTable)
                btn.setAccessibleName(f"跳转到 {fg_tok.name} 颜色设置")
                btn.clicked.connect(lambda _c=False, tn=fg_tok.name: self.jumpToColorToken.emit(tn))
                self.contrastTable.setCellWidget(r, 3, btn)
            self.contrastTable.setRowHeight(r, 30)
