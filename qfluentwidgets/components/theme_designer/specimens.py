# coding:utf-8
"""Standard M13 visual state specimens for Theme Designer & automated verification."""

from typing import Callable, Optional

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme
from ...common.design_tokens import (
    MotionToken,
    SemanticColor,
    designMetric,
    designTokens,
    motionDuration,
)
from ...common.font import getFont
from ...common.theme_a11y import (
    audit_theme_contrast,
    dpi_scale_snapshot,
    resolve_effective_material,
)
from ...common.theme_qss_adapter import ThemeQssAdapter, build_design_system_qss


class StateSpecimenPanel(QScrollArea):
    """Interactive specimen showcasing M13 visual states across decoupled widgets.

    Covers surfaces, navigation (hover/selected/focus/disabled), command bar,
    input/form inline errors, data grid numeric alignment, status badges,
    material fallback indicator, contrast summary, and reduced-motion probe.
    """

    motionCompleted = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None, *, themeOverride: Theme = Theme.AUTO):
        super().__init__(parent)
        self.setObjectName("M13StateSpecimenPanel")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        self._theme_override = themeOverride
        self._motion_runs = 0
        self._motion_callback: Optional[Callable[[], None]] = None
        self._motion_anim: Optional[QPropertyAnimation] = None
        self._motion_target_right = True
        self._cleaned = False

        self.canvas = QWidget(self)
        self.canvas.setObjectName("M13SpecimenCanvas")
        self.canvas.setProperty("m13Role", "base")
        self.canvas.setAttribute(Qt.WA_StyledBackground, True)
        self.setWidget(self.canvas)

        root = QVBoxLayout(self.canvas)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        # 1. Header / material fallback & contrast summary
        self.surfaceCard = QFrame(self.canvas)
        self.surfaceCard.setProperty("m13Role", "surface")
        self.surfaceCard.setAttribute(Qt.WA_StyledBackground, True)
        sc_layout = QVBoxLayout(self.surfaceCard)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(6)

        hdr_row = QHBoxLayout()
        self.titleLabel = QLabel("标准状态样例 · M13 视觉契约", self.surfaceCard)
        hdr_row.addWidget(self.titleLabel)
        hdr_row.addStretch(1)
        self.materialLabel = QLabel("", self.surfaceCard)
        self.materialLabel.setProperty("m13Status", "info")
        self.materialLabel.setAccessibleName("当前材质模式")
        hdr_row.addWidget(self.materialLabel)
        sc_layout.addLayout(hdr_row)

        self.contrastSummaryLabel = QLabel("", self.surfaceCard)
        self.contrastSummaryLabel.setProperty("m13Role", "secondary")
        self.contrastSummaryLabel.setWordWrap(True)
        sc_layout.addWidget(self.contrastSummaryLabel)

        self.dpiSummaryLabel = QLabel("", self.surfaceCard)
        self.dpiSummaryLabel.setProperty("m13Role", "secondary")
        sc_layout.addWidget(self.dpiSummaryLabel)

        # Layer swatches
        layer_row = QHBoxLayout()
        layer_row.setSpacing(8)
        for role, text in (("base", "BG_BASE 页面"), ("alt", "BG_ALT 侧栏"), ("surface", "BG_SURFACE 卡片"), ("elevated", "BG_ELEVATED 浮层")):
            box = QFrame(self.surfaceCard)
            box.setProperty("m13Role", role)
            box.setAttribute(Qt.WA_StyledBackground, True)
            bl = QVBoxLayout(box)
            bl.setContentsMargins(8, 6, 8, 6)
            lbl = QLabel(text, box)
            lbl.setAlignment(Qt.AlignCenter)
            bl.addWidget(lbl)
            layer_row.addWidget(box, 1)
        sc_layout.addLayout(layer_row)
        root.addWidget(self.surfaceCard)

        # 2. Navigation & CommandBar specimens
        nav_cmd_row = QHBoxLayout()
        nav_cmd_row.setSpacing(12)

        self.navCard = QFrame(self.canvas)
        self.navCard.setProperty("m13Role", "elevated")
        nav_l = QVBoxLayout(self.navCard)
        nav_l.setContentsMargins(10, 10, 10, 10)
        nav_l.setSpacing(6)
        nav_l.addWidget(QLabel("导航状态（Tab 聚焦与选中分离）", self.navCard))

        self.navButtons = []
        for idx, (label, checked, enabled) in enumerate(
            [
                ("总览（普通）", False, True),
                ("设备配置（选中）", True, True),
                ("审计日志（普通）", False, True),
                ("受限模块（禁用）", False, False),
            ]
        ):
            btn = QPushButton(label, self.navCard)
            btn.setCheckable(True)
            btn.setChecked(checked)
            btn.setEnabled(enabled)
            btn.setProperty("m13NavItem", True)
            btn.setAccessibleName(label)
            if enabled:
                btn.clicked.connect(lambda _c=False, b=btn: self._select_nav_button(b))
            nav_l.addWidget(btn)
            self.navButtons.append(btn)
        nav_cmd_row.addWidget(self.navCard, 1)

        self.cmdCard = QFrame(self.canvas)
        self.cmdCard.setProperty("m13Role", "elevated")
        cmd_l = QVBoxLayout(self.cmdCard)
        cmd_l.setContentsMargins(10, 10, 10, 10)
        cmd_l.setSpacing(8)
        cmd_l.addWidget(QLabel("命令栏与状态反馈", self.cmdCard))

        self.commandBarFrame = QFrame(self.cmdCard)
        self.commandBarFrame.setProperty("m13Role", "commandBar")
        cbf_l = QHBoxLayout(self.commandBarFrame)
        cbf_l.setContentsMargins(6, 4, 6, 4)
        cbf_l.setSpacing(4)
        self.cmdButtons = []
        for label, checkable, enabled in (
            ("新建", False, True),
            ("保存", False, True),
            ("锁定", True, True),
            ("删除", False, False),
        ):
            tb = QToolButton(self.commandBarFrame)
            tb.setText(label)
            tb.setCheckable(checkable)
            tb.setEnabled(enabled)
            tb.setProperty("m13CmdBtn", True)
            tb.setAccessibleName(f"命令：{label}")
            cbf_l.addWidget(tb)
            self.cmdButtons.append(tb)
        cbf_l.addStretch(1)
        cmd_l.addWidget(self.commandBarFrame)

        # Semantic status badges (color + text/icon prefix)
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        for role, label in (
            ("success", "✓ 已就绪"),
            ("warning", "⚠ 需确认"),
            ("error", "✕ 校验失败"),
            ("info", "ℹ 已同步"),
        ):
            chip = QLabel(label, self.cmdCard)
            chip.setProperty("m13Status", role)
            chip.setAccessibleName(label)
            status_row.addWidget(chip)
        status_row.addStretch(1)
        cmd_l.addLayout(status_row)

        # Motion probe
        motion_row = QHBoxLayout()
        self.motionBtn = QPushButton("测试动效 / 减少动效终态", self.cmdCard)
        self.motionBtn.setAccessibleName("触发动效测试")
        self.motionBtn.clicked.connect(lambda: self.triggerMotionProbe())
        motion_row.addWidget(self.motionBtn)
        self.motionStatusLabel = QLabel("未触发", self.cmdCard)
        self.motionStatusLabel.setProperty("m13Role", "secondary")
        motion_row.addWidget(self.motionStatusLabel, 1)
        cmd_l.addLayout(motion_row)

        self.motionTrack = QProgressBar(self.cmdCard)
        self.motionTrack.setRange(0, 100)
        self.motionTrack.setValue(0)
        self.motionTrack.setTextVisible(False)
        self.motionTrack.setFixedHeight(8)
        self.motionTrack.setAccessibleName("动效进度指示")
        cmd_l.addWidget(self.motionTrack)

        nav_cmd_row.addWidget(self.cmdCard, 1)
        root.addLayout(nav_cmd_row)

        # 3. Form validation & focus ring specimen
        self.formCard = QFrame(self.canvas)
        self.formCard.setProperty("m13Role", "surface")
        fl = QGridLayout(self.formCard)
        fl.setContentsMargins(12, 10, 12, 10)
        fl.setHorizontalSpacing(12)
        fl.setVerticalSpacing(6)
        fl.addWidget(QLabel("表单校验与焦点态（修复后即时清除错误）", self.formCard), 0, 0, 1, 2)

        self.normalField = QLineEdit("工程方案 A-01", self.formCard)
        self.normalField.setProperty("m13Field", True)
        self.normalField.setAccessibleName("方案名称")
        fl.addWidget(QLabel("方案名称（普通/焦点）：", self.formCard), 1, 0)
        fl.addWidget(self.normalField, 1, 1)

        self.errorField = QLineEdit("", self.formCard)
        self.errorField.setPlaceholderText("必填：输入设备编号以清除错误")
        self.errorField.setProperty("m13Field", True)
        self.errorField.setProperty("m13Error", True)
        self.errorField.setAccessibleName("设备编号（必填）")
        self.errorField.textChanged.connect(self._on_error_field_changed)
        fl.addWidget(QLabel("设备编号 *（错误态）：", self.formCard), 2, 0)
        fl.addWidget(self.errorField, 2, 1)

        self.errorHintLabel = QLabel("错误：设备编号不能为空", self.formCard)
        self.errorHintLabel.setProperty("m13Role", "errorText")
        self.errorField.setAccessibleDescription(self.errorHintLabel.text())
        fl.addWidget(self.errorHintLabel, 3, 1)

        self.disabledField = QLineEdit("只读/禁用值 -42.0 mm", self.formCard)
        self.disabledField.setEnabled(False)
        self.disabledField.setProperty("m13Field", True)
        self.disabledField.setAccessibleName("禁用字段示例")
        fl.addWidget(QLabel("锁定参数（禁用态）：", self.formCard), 4, 0)
        fl.addWidget(self.disabledField, 4, 1)
        root.addWidget(self.formCard)

        # 4. Data grid specimen (numeric alignment, mixed CJK/EN/negative/units)
        self.gridCard = QFrame(self.canvas)
        self.gridCard.setProperty("m13Role", "surface")
        gl = QVBoxLayout(self.gridCard)
        gl.setContentsMargins(12, 10, 12, 10)
        gl.setSpacing(6)
        gl.addWidget(QLabel("数据网格样例（三档密度行高 · 数字右对齐 · 完整表头提示）", self.gridCard))

        self.dataGrid = QTableWidget(4, 4, self.gridCard)
        self.dataGrid.setObjectName("M13SpecimenDataGrid")
        self.dataGrid.setProperty("m13Grid", True)
        self.dataGrid.setAlternatingRowColors(True)
        self.dataGrid.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.dataGrid.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dataGrid.setAccessibleName("主题预览数据表")
        headers = [
            ("通道 / Channel", "传感器通道标识与中文说明"),
            ("测量值", "右对齐数值列（含负数与单位）"),
            ("偏差", "相对基准偏移量"),
            ("状态", "语义状态文本"),
        ]
        for col, (text, tip) in enumerate(headers):
            item = QTableWidgetItem(text)
            item.setToolTip(tip)
            self.dataGrid.setHorizontalHeaderItem(col, item)

        rows = [
            ("CH-01 主轴温度 Spindle", "42.35 °C", "-0.15 °C", "✓ 正常"),
            ("CH-02 Z 轴位移 Offset", "-12.50 mm", "+0.04 mm", "⚠ 关注"),
            ("CH-03 负载扭矩 Torque", "1,280.00 N·m", "+18.20 N·m", "✕ 超限"),
            ("CH-04 冷却压力 Pressure", "0.00 kPa", "0.00 kPa", "ℹ 待机"),
        ]
        for r, row_vals in enumerate(rows):
            for c, val in enumerate(row_vals):
                it = QTableWidgetItem(val)
                if c in (1, 2):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    it.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.dataGrid.setItem(r, c, it)
        self.dataGrid.selectRow(1)
        self.dataGrid.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            self.dataGrid.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.dataGrid.verticalHeader().setVisible(False)
        self.dataGrid.setMinimumHeight(180)
        gl.addWidget(self.dataGrid)
        root.addWidget(self.gridCard)

        root.addStretch(1)

        # Attach decoupled QSS adapter
        self._adapter = ThemeQssAdapter(
            self.canvas,
            scope="#M13SpecimenCanvas",
            builder=self._build_qss,
            theme=self._theme_override,
        )
        designTokens.subscribe(self, self._refresh_metrics)
        self._refresh_metrics()

    def setThemeOverride(self, theme: Theme) -> None:
        self._theme_override = theme
        self._adapter._theme = theme
        self._adapter.refresh()
        self._refresh_metrics()

    def themeOverride(self) -> Theme:
        return self._theme_override

    def _build_qss(self, widget: QWidget) -> str:
        return build_design_system_qss(widget, theme=self._theme_override, scope="#M13SpecimenCanvas")

    def _select_nav_button(self, target: QPushButton) -> None:
        for btn in self.navButtons:
            if btn.isEnabled():
                btn.setChecked(btn is target)

    def _on_error_field_changed(self, text: str) -> None:
        has_err = not text.strip()
        self.errorField.setProperty("m13Error", has_err)
        if has_err:
            msg = "错误：设备编号不能为空"
            self.errorHintLabel.setText(msg)
            self.errorHintLabel.show()
            self.errorField.setAccessibleDescription(msg)
        else:
            self.errorHintLabel.clear()
            self.errorHintLabel.hide()
            self.errorField.setAccessibleDescription("")
        self.errorField.style().unpolish(self.errorField)
        self.errorField.style().polish(self.errorField)

    def _refresh_metrics(self) -> None:
        if self._cleaned:
            return
        # Title & font metrics
        tf = getFont(int(designMetric("stateTitleFontSize", self, 15)))
        tf.setBold(True)
        self.titleLabel.setFont(tf)

        # Grid row/header heights
        row_h = int(designMetric("tableRowHeight", self, 36))
        hdr_h = int(designMetric("gridHeaderHeight", self, 36))
        self.dataGrid.verticalHeader().setDefaultSectionSize(row_h)
        for r in range(self.dataGrid.rowCount()):
            self.dataGrid.setRowHeight(r, row_h)
        self.dataGrid.horizontalHeader().setFixedHeight(hdr_h)
        self.dataGrid.setMinimumHeight(hdr_h + row_h * self.dataGrid.rowCount() + 6)

        # Material fallback status
        eff, note = resolve_effective_material(widget=self)
        self.materialLabel.setText(f"材质：{eff.value}")
        self.materialLabel.setToolTip(note)

        # Contrast audit summary
        eff_theme = Theme.DARK if self._theme_override == Theme.DARK else Theme.LIGHT
        checks = audit_theme_contrast(eff_theme, widget=self)
        passed = sum(1 for c in checks if c.passed)
        total = len(checks)
        min_pair = min(checks, key=lambda c: c.ratio)
        self.contrastSummaryLabel.setText(
            f"对比度检查（{eff_theme.value}）：{passed}/{total} 通过 · 最低 {min_pair.label} = {min_pair.ratio}:1 ({min_pair.grade})"
        )

        # DPI metrics
        snap = dpi_scale_snapshot(self)
        self.dpiSummaryLabel.setText(
            f"DPR={snap.dpr} · DPI={snap.logicalDpiX:.0f}×{snap.logicalDpiY:.0f} · {snap.sampleFontPx}px 行高={snap.lineHeightPx}px · 省略示例：{snap.elidedSample}"
        )

    def triggerMotionProbe(self, on_finished: Optional[Callable[[], None]] = None) -> int:
        """Run motion probe respecting reducedMotion; callback fires exactly once."""
        if self._motion_anim is not None:
            self._motion_anim.stop()
            self._motion_anim.deleteLater()
            self._motion_anim = None

        self._motion_callback = on_finished
        target = 100 if self._motion_target_right else 0
        self._motion_target_right = not self._motion_target_right
        dur = motionDuration(MotionToken.PAGE, self)

        if dur <= 0:
            self.motionTrack.setValue(target)
            self._complete_motion_probe(dur)
            return 0

        anim = QPropertyAnimation(self.motionTrack, b"value", self)
        anim.setDuration(dur)
        anim.setStartValue(self.motionTrack.value())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda d=dur: self._complete_motion_probe(d))
        self._motion_anim = anim
        self.motionStatusLabel.setText(f"动画中 ({dur} ms)…")
        anim.start()
        return dur

    def _complete_motion_probe(self, dur: int) -> None:
        self._motion_runs += 1
        self.motionStatusLabel.setText(
            f"已达终态（{self.motionTrack.value()}%，耗时 {dur} ms，回调 #{self._motion_runs}）"
        )
        cb = self._motion_callback
        self._motion_callback = None
        self.motionCompleted.emit(self._motion_runs)
        if cb is not None:
            cb()

    def refreshCount(self) -> int:
        return self._adapter.refreshCount

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        if self._motion_anim is not None:
            self._motion_anim.stop()
            self._motion_anim.deleteLater()
            self._motion_anim = None
        self._adapter.detach()
        designTokens.unsubscribe(self, self._refresh_metrics)

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)
