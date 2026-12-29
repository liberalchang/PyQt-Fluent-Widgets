# coding:utf-8
"""Internal inline setting row widget and category page builders for ThemeDesignerWidget."""

from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ...common.design_tokens import DensityMode
from ...common.theme_draft import DEFAULT_METRIC_RANGE, MOTION_DURATION_RANGE
from ..widgets.scroll_area import ScrollArea
from ..widgets.spin_box import SpinBox
from .catalog import (
    COLOR_GROUP_ORDER,
    DENSITY_LABELS,
    MATERIAL_MODE_LABELS,
    METRIC_GROUP_ORDER,
    SettingEntry,
)
from .editors import (
    AccentSwatchPicker,
    DensityMiniPreview,
    FontStackEditor,
    NonLinearMotionSlider,
    chrome_palette,
)
from .material_bridge import ALL_MATERIAL_MODE_VALUES


class _InlineSettingRow(QFrame):
    """Expandable row with Chinese header, status badge, inline editor, and More Params."""

    expandToggled = Signal(str)  # entry.path

    def __init__(self, entry: SettingEntry, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.entry = entry
        self._expanded = False
        self._more_expanded = False
        self._chrome_pal: Dict[str, str] = chrome_palette()
        self._badge_role: str = "accent"
        self.setObjectName(f"M13Row_{entry.key}")

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        # Header button (click whole row to expand/collapse)
        self.headerBtn = QPushButton(self)
        self.headerBtn.setObjectName("M13RowHeader")
        self.headerBtn.setCursor(Qt.PointingHandCursor)
        self.headerBtn.setMinimumHeight(40)
        self.headerBtn.setStyleSheet(
            f"QPushButton#M13RowHeader {{ text-align: left; padding: 6px 10px; border: none; "
            f"border-bottom: 1px solid rgba(128,128,128,0.18); background: transparent; }}"
            f"QPushButton#M13RowHeader:hover {{ background: rgba(128,128,128,0.08); }}"
            f"QPushButton#M13RowHeader:focus {{ border: 2px solid {self._chrome_pal['selBorder']}; }}"
        )
        hdr_l = QHBoxLayout(self.headerBtn)
        hdr_l.setContentsMargins(10, 6, 10, 6)
        hdr_l.setSpacing(8)

        self.arrowLabel = QLabel("›", self.headerBtn)
        self.arrowLabel.setFixedWidth(12)
        hdr_l.addWidget(self.arrowLabel)

        self.swatchLabel = QLabel("", self.headerBtn)
        self.swatchLabel.setFixedSize(16, 16)
        self.swatchLabel.setVisible(entry.kind == "color")
        hdr_l.addWidget(self.swatchLabel)

        self.nameLabel = QLabel(entry.zhName, self.headerBtn)
        hdr_l.addWidget(self.nameLabel, 1)

        self.badgeLabel = QLabel("", self.headerBtn)
        self.badgeLabel.setStyleSheet(
            f"font-size: 11px; color: {self._chrome_pal['link']}; font-weight: 600;"
        )
        self.badgeLabel.hide()
        hdr_l.addWidget(self.badgeLabel)

        self.valueLabel = QLabel("", self.headerBtn)
        self.valueLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        hdr_l.addWidget(self.valueLabel)

        for _lbl in (self.arrowLabel, self.swatchLabel, self.nameLabel, self.badgeLabel, self.valueLabel):
            _lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.headerBtn.clicked.connect(lambda _c=False: self.expandToggled.emit(self.entry.path))
        self._root.addWidget(self.headerBtn)

        # Inline body (hidden when collapsed)
        self.bodyFrame = QFrame(self)
        self.bodyFrame.setObjectName("M13RowBody")
        self.bodyFrame.setStyleSheet(
            "QFrame#M13RowBody { background: rgba(128,128,128,0.06); "
            "border-bottom: 1px solid rgba(128,128,128,0.22); }"
        )
        self.bodyLayout = QVBoxLayout(self.bodyFrame)
        self.bodyLayout.setContentsMargins(20, 8, 12, 10)
        self.bodyLayout.setSpacing(6)

        self.descLabel = QLabel(entry.description, self.bodyFrame)
        self.descLabel.setWordWrap(True)
        self.descLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        self.bodyLayout.addWidget(self.descLabel)

        self.editorSlot = QVBoxLayout()
        self.editorSlot.setContentsMargins(0, 2, 0, 2)
        self.editorSlot.setSpacing(6)
        self.bodyLayout.addLayout(self.editorSlot)

        # Meta footer: original value + Restore Original + More Params
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.origLabel = QLabel("", self.bodyFrame)
        self.origLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        meta_row.addWidget(self.origLabel, 1)

        self.restoreOrigBtn = QPushButton("恢复原值", self.bodyFrame)
        self.restoreOrigBtn.setAccessibleName(f"恢复 {entry.zhName} 到打开时原值")
        self.restoreOrigBtn.setFlat(True)
        self.restoreOrigBtn.setStyleSheet(
            f"color: {self._chrome_pal['link']}; padding: 2px 6px; border: none; background: transparent;"
        )
        meta_row.addWidget(self.restoreOrigBtn)
        self.bodyLayout.addLayout(meta_row)

        self.moreToggleBtn = QPushButton("更多参数 ›", self.bodyFrame)
        self.moreToggleBtn.setFlat(True)
        self.moreToggleBtn.setAccessibleName(f"展开或收起 {entry.zhName} 的更多技术参数")
        self.moreToggleBtn.setStyleSheet(
            f"text-align: left; color: {self._chrome_pal['muted']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.moreToggleBtn.clicked.connect(self._toggle_more)
        self.bodyLayout.addWidget(self.moreToggleBtn, 0, Qt.AlignLeft)

        self.moreFrame = QFrame(self.bodyFrame)
        more_l = QVBoxLayout(self.moreFrame)
        more_l.setContentsMargins(0, 2, 0, 2)
        more_l.setSpacing(4)
        self.techInfoLabel = QLabel("", self.moreFrame)
        self.techInfoLabel.setWordWrap(True)
        self.techInfoLabel.setStyleSheet(f"font-size: 11px; color: {self._chrome_pal['muted']};")
        more_l.addWidget(self.techInfoLabel)
        self.useDefaultBtn = QPushButton("使用默认值", self.moreFrame)
        self.useDefaultBtn.setAccessibleName(f"清除 {entry.zhName} 自定义值，恢复默认跟随")
        more_l.addWidget(self.useDefaultBtn, 0, Qt.AlignLeft)
        self.moreFrame.hide()
        self.bodyLayout.addWidget(self.moreFrame)

        self.bodyFrame.hide()
        self._root.addWidget(self.bodyFrame)

    def _toggle_more(self) -> None:
        self._more_expanded = not self._more_expanded
        self.moreFrame.setVisible(self._more_expanded)
        self.moreToggleBtn.setText("更多参数 ▾" if self._more_expanded else "更多参数 ›")

    def setExpanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.bodyFrame.setVisible(self._expanded)
        self.arrowLabel.setText("▾" if self._expanded else "›")
        font = self.nameLabel.font()
        font.setBold(self._expanded)
        self.nameLabel.setFont(font)

    def isExpanded(self) -> bool:
        return self._expanded

    def _badge_color_for_role(self, role: str) -> str:
        if role == "warning":
            return self._chrome_pal["warning"]
        if role == "error":
            return self._chrome_pal["error"]
        return self._chrome_pal["link"]

    def applyTheme(self, pal: Dict[str, str]) -> None:
        self._chrome_pal = dict(pal)
        self.headerBtn.setStyleSheet(
            f"QPushButton#M13RowHeader {{ text-align: left; padding: 6px 10px; border: none; "
            f"border-bottom: 1px solid {pal['border']}; background: transparent; color: {pal['fg']}; border-radius: 0; }}"
            f"QPushButton#M13RowHeader:hover {{ background: {pal['btnHover']}; }}"
            f"QPushButton#M13RowHeader:focus {{ border: 2px solid {pal['selBorder']}; }}"
        )
        self.valueLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.descLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.origLabel.setStyleSheet(f"font-size: 12px; color: {pal['muted']};")
        self.restoreOrigBtn.setStyleSheet(
            f"color: {pal['link']}; padding: 2px 6px; border: none; background: transparent;"
        )
        self.moreToggleBtn.setStyleSheet(
            f"text-align: left; color: {pal['muted']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.techInfoLabel.setStyleSheet(f"font-size: 11px; color: {pal['muted']};")
        self.badgeLabel.setStyleSheet(
            f"font-size: 11px; color: {self._badge_color_for_role(self._badge_role)}; font-weight: 600;"
        )

    def updateSummary(
        self,
        *,
        valueText: str,
        modified: bool = False,
        badgeText: str = "",
        swatchColor: Optional[QColor] = None,
        badgeColor: Optional[str] = None,
        badgeRole: str = "accent",
    ) -> None:
        self.valueLabel.setText(valueText)
        self._badge_role = badgeRole
        resolved_color = badgeColor if badgeColor is not None else self._badge_color_for_role(badgeRole)
        if badgeText:
            self.badgeLabel.setText(badgeText)
            self.badgeLabel.setStyleSheet(f"font-size: 11px; color: {resolved_color}; font-weight: 600;")
            self.badgeLabel.show()
        elif modified:
            self.badgeLabel.setText("● 已修改")
            self.badgeLabel.setStyleSheet(f"font-size: 11px; color: {self._chrome_pal['link']}; font-weight: 600;")
            self.badgeLabel.show()
        else:
            self.badgeLabel.hide()

        if swatchColor is not None and swatchColor.isValid():
            self.swatchLabel.setStyleSheet(
                f"background: {swatchColor.name()}; border: 1px solid rgba(128,128,128,0.6); border-radius: 3px;"
            )
        state_txt = badgeText or ("已修改" if modified else "未修改")
        self.headerBtn.setAccessibleName(f"{self.entry.zhName}，当前 {valueText}，{state_txt}")


class _DesignerPagesMixin:
    """Plain Python mixin building the left-pane category pages for ThemeDesignerWidget.

    Declares NO PySide6 Signal attributes (all Signals live on ThemeDesignerWidget).
    """

    def _wrap_scroll(self) -> Tuple[ScrollArea, QVBoxLayout, QWidget]:
        scroll = ScrollArea(self.leftStack)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QWidget(scroll)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(2, 4, 14, 14)
        layout.setSpacing(8)
        scroll.setWidget(host)
        return scroll, layout, host

    def _build_common_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        # 外观模式
        layout.addWidget(self._section_label("外观模式", host))
        bm_row = QHBoxLayout()
        bm_row.setSpacing(4)
        self._base_theme_btns: Dict[str, QPushButton] = {}
        bm_grp = QButtonGroup(host)
        for val, lbl in (("light", "浅色"), ("dark", "深色"), ("auto", "跟随系统")):
            b = QPushButton(lbl, host)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setAccessibleName(f"外观模式：{lbl}")
            b.clicked.connect(lambda _c=False, v=val: self._set_base_theme(v))
            bm_grp.addButton(b)
            bm_row.addWidget(b, 1)
            self._base_theme_btns[val] = b
        layout.addLayout(bm_row)

        # 主题色
        ac_hdr = QHBoxLayout()
        ac_hdr.addWidget(self._section_label("主题色", host))
        ac_hdr.addStretch(1)
        self.accentHexLabel = QLabel("#009FAA", host)
        self.accentHexLabel.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        ac_hdr.addWidget(self.accentHexLabel)
        layout.addLayout(ac_hdr)

        self.accentPicker = AccentSwatchPicker(host)
        self.accentPicker.colorSelected.connect(self._set_accent_color)
        layout.addWidget(self.accentPicker)

        self._ac_hint_label = QLabel("用于主按钮、选中标记和焦点边框", host)
        self._ac_hint_label.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        layout.addWidget(self._ac_hint_label)

        # Light/dark ACCENT override warning banner (hidden unless ACCENT slot overridden)
        self.commonAccentOverrideNote = QFrame(host)
        self.commonAccentOverrideNote.setStyleSheet(
            "background: rgba(154,103,0,0.12); border: 1px solid rgba(154,103,0,0.4); border-radius: 5px;"
        )
        ca_l = QHBoxLayout(self.commonAccentOverrideNote)
        ca_l.setContentsMargins(8, 5, 8, 5)
        self.commonAccentOverrideLabel = QLabel("", self.commonAccentOverrideNote)
        self.commonAccentOverrideLabel.setWordWrap(True)
        self.commonAccentOverrideLabel.setStyleSheet("border: none; background: transparent; font-size: 12px;")
        ca_l.addWidget(self.commonAccentOverrideLabel, 1)
        self.commonFollowAccentBtn = QPushButton("跟随主题色", self.commonAccentOverrideNote)
        self.commonFollowAccentBtn.clicked.connect(self._clear_active_accent_slot_override)
        ca_l.addWidget(self.commonFollowAccentBtn)
        self.commonAccentOverrideNote.hide()
        layout.addWidget(self.commonAccentOverrideNote)

        # 界面密度
        layout.addWidget(self._section_label("界面密度", host))
        dn_row = QHBoxLayout()
        dn_row.setSpacing(4)
        self._density_btns: Dict[str, QPushButton] = {}
        dn_grp = QButtonGroup(host)
        for mode in (DensityMode.COMPACT, DensityMode.STANDARD, DensityMode.COMFORTABLE):
            lbl, tip = DENSITY_LABELS[mode]
            b = QPushButton(lbl, host)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setToolTip(tip)
            b.setAccessibleName(f"界面密度：{lbl}")
            b.clicked.connect(lambda _c=False, v=mode.value: self._set_density(v))
            dn_grp.addButton(b)
            dn_row.addWidget(b, 1)
            self._density_btns[mode.value] = b
        layout.addLayout(dn_row)

        self.densityMiniPreview = DensityMiniPreview(host)
        layout.addWidget(self.densityMiniPreview)

        self.viewCustomMetricsBtn = QPushButton("查看单独设置的尺寸 ›", host)
        self.viewCustomMetricsBtn.setFlat(True)
        self.viewCustomMetricsBtn.setStyleSheet(
            f"text-align: left; color: {self._chrome_pal['link']}; font-size: 12px; padding: 2px 0; border: none; background: transparent;"
        )
        self.viewCustomMetricsBtn.clicked.connect(self._jump_to_custom_metrics)
        self.viewCustomMetricsBtn.hide()
        layout.addWidget(self.viewCustomMetricsBtn, 0, Qt.AlignLeft)

        # 字体跳转行 (left label + right value & chevron)
        self.commonFontBtn = QPushButton("", host)
        self.commonFontBtn.setMinimumHeight(38)
        self.commonFontBtn.setCursor(Qt.PointingHandCursor)
        self.commonFontBtn.setAccessibleName("进入字体设置")
        self.commonFontBtn.setStyleSheet(
            "QPushButton { text-align: left; padding: 6px 10px; border: none; "
            "border-bottom: 1px solid rgba(128,128,128,0.2); background: transparent; }"
            "QPushButton:hover { background: rgba(128,128,128,0.08); }"
        )
        cf_l = QHBoxLayout(self.commonFontBtn)
        cf_l.setContentsMargins(10, 4, 10, 4)
        cf_title = QLabel("字体", self.commonFontBtn)
        cf_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonFontValueLabel = QLabel("系统默认  ›", self.commonFontBtn)
        self.commonFontValueLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonFontValueLabel.setStyleSheet(f"color: {self._chrome_pal['muted']};")
        cf_l.addWidget(cf_title)
        cf_l.addStretch(1)
        cf_l.addWidget(self.commonFontValueLabel)
        self.commonFontBtn.clicked.connect(lambda: self.selectCategory("fonts"))
        layout.addWidget(self.commonFontBtn)

        # 窗口材质（行内展开）
        self.commonMaterialBtn = QPushButton("", host)
        self.commonMaterialBtn.setMinimumHeight(38)
        self.commonMaterialBtn.setCursor(Qt.PointingHandCursor)
        self.commonMaterialBtn.setAccessibleName("展开或收起窗口材质设置")
        self.commonMaterialBtn.setStyleSheet(
            "QPushButton { text-align: left; padding: 6px 10px; border: none; "
            "border-bottom: 1px solid rgba(128,128,128,0.2); background: transparent; }"
            "QPushButton:hover { background: rgba(128,128,128,0.08); }"
        )
        cm_l = QHBoxLayout(self.commonMaterialBtn)
        cm_l.setContentsMargins(10, 4, 10, 4)
        cm_title = QLabel("窗口材质", self.commonMaterialBtn)
        cm_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonMaterialValueLabel = QLabel("实色  ›", self.commonMaterialBtn)
        self.commonMaterialValueLabel.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.commonMaterialValueLabel.setStyleSheet(f"color: {self._chrome_pal['muted']};")
        cm_l.addWidget(cm_title)
        cm_l.addStretch(1)
        cm_l.addWidget(self.commonMaterialValueLabel)
        self.commonMaterialBtn.clicked.connect(self._toggle_material_inline)
        layout.addWidget(self.commonMaterialBtn)

        self.materialInlineFrame = QFrame(host)
        self.materialInlineFrame.setStyleSheet(
            "background: rgba(128,128,128,0.06); border-radius: 6px;"
        )
        mi_l = QVBoxLayout(self.materialInlineFrame)
        mi_l.setContentsMargins(8, 8, 8, 8)
        mi_l.setSpacing(6)
        self._material_btns: Dict[str, QPushButton] = {}
        mat_grp = QButtonGroup(self.materialInlineFrame)
        for mode_val in ("inherit",) + ALL_MATERIAL_MODE_VALUES:
            lbl, desc = MATERIAL_MODE_LABELS[mode_val]
            b = QPushButton("", self.materialInlineFrame)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setAccessibleName(f"窗口材质：{lbl}")
            b.setMinimumHeight(44)
            bl = QVBoxLayout(b)
            bl.setContentsMargins(10, 4, 10, 4)
            bl.setSpacing(1)
            t_lbl = QLabel(lbl, b)
            tf = t_lbl.font()
            tf.setBold(True)
            t_lbl.setFont(tf)
            t_lbl.setStyleSheet("border: none; background: transparent;")
            t_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            d_lbl = QLabel(desc, b)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(
                f"font-size: 11px; color: {self._chrome_pal['muted']}; border: none; background: transparent;"
            )
            d_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            bl.addWidget(t_lbl)
            bl.addWidget(d_lbl)
            b.setProperty("_m13DescLabel", d_lbl)
            b.setProperty("_m13TitleLabel", t_lbl)
            target_val = None if mode_val == "inherit" else mode_val
            b.clicked.connect(lambda _c=False, v=target_val: self._set_material(v))
            mat_grp.addButton(b)
            mi_l.addWidget(b)
            self._material_btns[mode_val] = b

        # Acrylic tint opacity control (disabled with explanation when native DWM / non-acrylic)
        op_row = QHBoxLayout()
        op_row.setContentsMargins(2, 4, 2, 0)
        op_row.setSpacing(6)
        self.acrylicOpacityLabel = QLabel("亚克力着色不透明度", self.materialInlineFrame)
        op_row.addWidget(self.acrylicOpacityLabel)
        self.acrylicOpacitySlider = QSlider(Qt.Horizontal, self.materialInlineFrame)
        self.acrylicOpacitySlider.setRange(15, 95)
        self.acrylicOpacitySlider.setValue(int(round(self._acrylic_opacity * 100)))
        self.acrylicOpacitySlider.setEnabled(False)
        self.acrylicOpacitySlider.setAccessibleName("亚克力着色不透明度")
        self.acrylicOpacitySlider.valueChanged.connect(self._on_acrylic_opacity_changed)
        op_row.addWidget(self.acrylicOpacitySlider, 1)
        self.acrylicOpacityValueLabel = QLabel(f"{int(round(self._acrylic_opacity * 100))}%", self.materialInlineFrame)
        op_row.addWidget(self.acrylicOpacityValueLabel)
        mi_l.addLayout(op_row)

        self.acrylicOpacityHintLabel = QLabel("", self.materialInlineFrame)
        self.acrylicOpacityHintLabel.setWordWrap(True)
        self.acrylicOpacityHintLabel.setStyleSheet(
            f"font-size: 11px; color: {self._chrome_pal['muted']}; background: transparent;"
        )
        mi_l.addWidget(self.acrylicOpacityHintLabel)

        self.materialStatusLabel = QLabel("", self.materialInlineFrame)
        self.materialStatusLabel.setWordWrap(True)
        self.materialStatusLabel.setStyleSheet(
            f"font-size: 12px; color: {self._chrome_pal['muted']}; background: transparent;"
        )
        mi_l.addWidget(self.materialStatusLabel)
        self.materialInlineFrame.hide()
        layout.addWidget(self.materialInlineFrame)

        # 减少动效
        rm_row = QHBoxLayout()
        rm_lbl = self._section_label("减少动效", host)
        rm_row.addWidget(rm_lbl, 1)
        self.reducedMotionCheck = QCheckBox("开启（0 ms）", host)
        self.reducedMotionCheck.setAccessibleName("开启或关闭减少动效")
        self.reducedMotionCheck.toggled.connect(self._on_reduced_motion_toggled)
        rm_row.addWidget(self.reducedMotionCheck)
        layout.addLayout(rm_row)

        self._rm_hint_label = QLabel("开启后保留设定时长，运行时动画立即完成", host)
        self._rm_hint_label.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        layout.addWidget(self._rm_hint_label)

        layout.addStretch(1)
        return scroll

    def _build_colors_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        # Shared accent entry inside Colors tab too
        acc_lbl = self._section_label("主题色（快捷入口）", host)
        layout.addWidget(acc_lbl)
        self.colorsAccentPicker = AccentSwatchPicker(host)
        self.colorsAccentPicker.colorSelected.connect(self._set_accent_color)
        layout.addWidget(self.colorsAccentPicker)

        by_group: Dict[str, List[SettingEntry]] = {}
        for e in self._catalog:
            if e.category == "colors":
                by_group.setdefault(e.group, []).append(e)

        for grp in COLOR_GROUP_ORDER:
            items = by_group.get(grp, [])
            if not items:
                continue
            g_lbl = self._section_label(grp, host)
            layout.addWidget(g_lbl)
            for entry in items:
                row = _InlineSettingRow(entry, host)
                row.expandToggled.connect(lambda p: self._toggle_row("colors", p))
                ctx = self._populate_color_editor(row, entry)
                self._color_rows[entry.path] = (row, ctx)
                row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
                row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
                layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_color_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        slot_row = QHBoxLayout()
        light_btn = QPushButton("浅色槽位", body)
        light_btn.setCheckable(True)
        light_btn.setChecked(True)
        dark_btn = QPushButton("深色槽位", body)
        dark_btn.setCheckable(True)
        s_grp = QButtonGroup(body)
        s_grp.addButton(light_btn)
        s_grp.addButton(dark_btn)
        slot_row.addWidget(light_btn)
        slot_row.addWidget(dark_btn)
        slot_row.addStretch(1)
        row.editorSlot.addLayout(slot_row)

        edit_row = QHBoxLayout()
        swatch = QLabel("", body)
        swatch.setFixedSize(26, 26)
        edit = QLineEdit(body)
        edit.setPlaceholderText("#RRGGBB 或 rgba(r,g,b,a)")
        edit.setAccessibleName(f"{entry.zhName} 颜色值")
        pick_btn = QPushButton("取色", body)
        pick_btn.setAccessibleName(f"选择 {entry.zhName} 颜色")
        edit_row.addWidget(swatch)
        edit_row.addWidget(edit, 1)
        edit_row.addWidget(pick_btn)
        row.editorSlot.addLayout(edit_row)

        override_banner = QLabel("", body)
        override_banner.setWordWrap(True)
        override_banner.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['warning']};")
        override_banner.hide()
        row.editorSlot.addWidget(override_banner)

        follow_btn = QPushButton("跟随主题色", body)
        follow_btn.setAccessibleName(f"清除当前模式 {entry.zhName} 的单独配色，重新跟随主题色")
        follow_btn.hide()
        row.editorSlot.addWidget(follow_btn, 0, Qt.AlignLeft)

        err_lbl = QLabel("", body)
        err_lbl.setWordWrap(True)
        err_lbl.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['error']};")
        err_lbl.hide()
        row.editorSlot.addWidget(err_lbl)

        ctx = {
            "slot": "light",
            "lightBtn": light_btn,
            "darkBtn": dark_btn,
            "swatch": swatch,
            "edit": edit,
            "pickBtn": pick_btn,
            "overrideBanner": override_banner,
            "followBtn": follow_btn,
            "errLabel": err_lbl,
        }

        def _set_slot(sl: str):
            ctx["slot"] = sl
            self._editing_color_slot = sl
            self._refresh_single_color_row(entry.path)

        light_btn.clicked.connect(lambda: _set_slot("light"))
        dark_btn.clicked.connect(lambda: _set_slot("dark"))
        edit.editingFinished.connect(lambda p=entry.path: self._on_color_edit_finished(p))
        edit.returnPressed.connect(lambda p=entry.path: self._on_color_edit_finished(p))
        pick_btn.clicked.connect(lambda _c=False, p=entry.path: self._on_color_pick(p))
        follow_btn.clicked.connect(lambda _c=False, p=entry.path: self._clear_color_slot_for_path(p, ctx["slot"]))
        return ctx

    def _build_fonts_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()
        layout.addWidget(self._section_label("字体与回退顺序", host))
        self.fontStackEditor = FontStackEditor(host)
        self.fontStackEditor.fontsChanged.connect(self._on_fonts_changed)
        self.fontStackEditor.validationError.connect(self._on_font_validation_error)
        layout.addWidget(self.fontStackEditor)
        reset_font_btn = QPushButton("恢复打开时字体", host)
        reset_font_btn.clicked.connect(lambda: self._restore_original_for_path("fontFamilies"))
        layout.addWidget(reset_font_btn, 0, Qt.AlignLeft)
        layout.addStretch(1)
        return scroll

    def _build_metrics_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()
        by_group: Dict[str, List[SettingEntry]] = {}
        for e in self._catalog:
            if e.category == "metrics":
                by_group.setdefault(e.group, []).append(e)

        for grp in METRIC_GROUP_ORDER:
            items = by_group.get(grp, [])
            if not items:
                continue
            layout.addWidget(self._section_label(grp, host))
            for entry in items:
                row = _InlineSettingRow(entry, host)
                row.expandToggled.connect(lambda p: self._toggle_row("metrics", p))
                ctx = self._populate_metric_editor(row, entry)
                self._metric_rows[entry.path] = (row, ctx)
                row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
                row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
                layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_metric_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        lo, hi = entry.bounds or DEFAULT_METRIC_RANGE
        slider_hi = min(hi, 120) if hi > 120 else hi

        ctrl_row = QHBoxLayout()
        slider = QSlider(Qt.Horizontal, body)
        slider.setRange(lo, slider_hi)
        slider.setAccessibleName(f"{entry.zhName} 滑块")
        spin = SpinBox(body)
        spin.setRange(lo, hi)
        spin.setSuffix(" px")
        spin.setMinimumWidth(148)
        spin.setAccessibleName(f"{entry.zhName} 数值输入")
        ctrl_row.addWidget(slider, 1)
        ctrl_row.addWidget(spin)
        row.editorSlot.addLayout(ctrl_row)

        ctx = {"slider": slider, "spin": spin, "sliderHi": slider_hi}

        def _on_slider(val: int):
            if self._syncing:
                return
            spin.blockSignals(True)
            spin.setValue(val)
            spin.blockSignals(False)
            self._on_metric_changed(entry.key, val, coalesce=True)

        def _on_spin(val: int):
            if self._syncing:
                return
            slider.blockSignals(True)
            slider.setValue(min(max(val, lo), slider_hi))
            slider.blockSignals(False)
            self._on_metric_changed(entry.key, val, coalesce=False)

        slider.valueChanged.connect(_on_slider)
        slider.sliderReleased.connect(self._history.commitBreak)
        spin.valueChanged.connect(_on_spin)
        return ctx

    def _build_motion_page(self) -> ScrollArea:
        scroll, layout, host = self._wrap_scroll()

        rm_row = QHBoxLayout()
        rm_row.addWidget(self._section_label("减少动效", host), 1)
        self.motionReducedCheck = QCheckBox("开启（所有动效 0 ms）", host)
        self.motionReducedCheck.setAccessibleName("动效页减少动效开关")
        self.motionReducedCheck.toggled.connect(self._on_reduced_motion_toggled)
        rm_row.addWidget(self.motionReducedCheck)
        layout.addLayout(rm_row)

        for entry in self._catalog:
            if entry.category != "motion":
                continue
            row = _InlineSettingRow(entry, host)
            row.expandToggled.connect(lambda p: self._toggle_row("motion", p))
            ctx = self._populate_motion_editor(row, entry)
            self._motion_rows[entry.path] = (row, ctx)
            row.restoreOrigBtn.clicked.connect(lambda _c=False, p=entry.path: self._restore_original_for_path(p))
            row.useDefaultBtn.clicked.connect(lambda _c=False, p=entry.path: self._use_default_for_path(p))
            layout.addWidget(row)

        layout.addStretch(1)
        return scroll

    def _populate_motion_editor(self, row: _InlineSettingRow, entry: SettingEntry) -> dict:
        body = row.bodyFrame
        lo, hi = MOTION_DURATION_RANGE
        slider = NonLinearMotionSlider(body)
        row.editorSlot.addWidget(slider)

        num_row = QHBoxLayout()
        num_row.addWidget(QLabel("精确时长：", body))
        spin = SpinBox(body)
        spin.setRange(lo, hi)
        spin.setSuffix(" ms")
        spin.setMinimumWidth(160)
        spin.setAccessibleName(f"{entry.zhName} 毫秒输入")
        num_row.addWidget(spin)
        note_lbl = QLabel("", body)
        note_lbl.setWordWrap(True)
        note_lbl.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['warning']};")
        num_row.addWidget(note_lbl, 1)
        row.editorSlot.addLayout(num_row)

        ctx = {"slider": slider, "spin": spin, "note": note_lbl}

        def _on_slider(ms: int):
            if self._syncing:
                return
            spin.blockSignals(True)
            spin.setValue(ms)
            spin.blockSignals(False)
            self._on_motion_changed(entry.key, ms, coalesce=True)

        def _on_spin(ms: int):
            if self._syncing:
                return
            slider.setValueMs(ms)
            self._on_motion_changed(entry.key, ms, coalesce=False)

        slider.valueChangedMs.connect(_on_slider)
        slider.sliderReleased.connect(self._history.commitBreak)
        spin.valueChanged.connect(_on_spin)
        return ctx

    def _build_search_page(self) -> QWidget:
        page = QWidget(self.leftStack)
        l = QVBoxLayout(page)
        l.setContentsMargins(2, 4, 2, 4)
        l.setSpacing(6)

        self.searchResultHeader = QLabel("", page)
        self.searchResultHeader.setStyleSheet(f"font-size: 12px; color: {self._chrome_pal['muted']};")
        l.addWidget(self.searchResultHeader)

        scroll = ScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self._search_results_host = QWidget(scroll)
        self._search_results_layout = QVBoxLayout(self._search_results_host)
        self._search_results_layout.setContentsMargins(0, 0, 4, 8)
        self._search_results_layout.setSpacing(4)
        scroll.setWidget(self._search_results_host)
        l.addWidget(scroll, 1)

        self.searchEmptyFrame = QFrame(page)
        ef_l = QVBoxLayout(self.searchEmptyFrame)
        ef_l.setAlignment(Qt.AlignCenter)
        ef_lbl = QLabel("没有找到相关设置", self.searchEmptyFrame)
        ef_lbl.setAlignment(Qt.AlignCenter)
        clear_btn = QPushButton("清空搜索", self.searchEmptyFrame)
        clear_btn.clicked.connect(lambda: self.tokenSearch.clear())
        ef_l.addWidget(ef_lbl)
        ef_l.addWidget(clear_btn, 0, Qt.AlignCenter)
        self.searchEmptyFrame.hide()
        l.addWidget(self.searchEmptyFrame)

        return page

    def _section_label(self, text: str, parent: QWidget) -> QLabel:
        lbl = QLabel(text, parent)
        f = lbl.font()
        f.setBold(True)
        lbl.setFont(f)
        lbl.setStyleSheet("padding-top: 6px;")
        return lbl
