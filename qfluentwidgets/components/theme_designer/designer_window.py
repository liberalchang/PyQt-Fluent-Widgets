# coding:utf-8
"""Interactive Theme Designer panel & dialog (M13.2).

Edits are previewed inside an isolated container using widget-level overrides
without polluting global qconfig until the user explicitly clicks Apply.
Cancel/Close restores the pre-open state cleanly.
"""

from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...common.config import Theme, isDarkThemeMode
from ...common.design_tokens import (
    DENSITY_METRICS,
    MOTION_DURATIONS,
    DensityMode,
    MaterialMode,
    MotionToken,
    SemanticColor,
    designTokens,
    semanticColor,
)
from ...common.theme_a11y import (
    contrast_ratio,
    detect_material_support,
    resolve_effective_material,
    wcag_grade,
)
from ...common.theme_draft import (
    DEFAULT_METRIC_RANGE,
    METRIC_BOUNDS,
    MOTION_DURATION_RANGE,
    DraftDiffItem,
    DraftHistory,
    DraftValidationError,
    ThemeDraft,
    ValidationIssue,
    apply_draft_global,
    apply_draft_to_widget,
    diff_drafts,
    draft_from_current,
    format_qcolor,
    load_draft_json,
    parse_color_string,
    save_draft_json,
    validate_draft,
)
from .specimens import StateSpecimenPanel


_ACCENT_PRESETS: List[Tuple[str, str]] = [
    ("#009FAA", "默认青绿"),
    ("#0078D4", "Fluent 蓝"),
    ("#D83B01", "活力橙"),
    ("#107C10", "森林绿"),
    ("#744DA9", "优雅紫"),
]

_FONT_PRESETS: List[Tuple[str, List[str]]] = [
    ("系统默认（Segoe UI / 微软雅黑）", ["Segoe UI", "Microsoft YaHei", "PingFang SC"]),
    ("中文优先（微软雅黑 / Segoe UI）", ["Microsoft YaHei", "Segoe UI", "PingFang SC"]),
    ("等宽混合（Consolas / 微软雅黑）", ["Consolas", "Microsoft YaHei", "monospace"]),
]

_CATEGORY_ITEMS: List[Tuple[str, str]] = [
    ("colors", "颜色"),
    ("fonts", "字体"),
    ("metrics", "尺寸"),
    ("motion", "动效"),
    ("material", "材质"),
]

_COLOR_DESCRIPTIONS: Dict[SemanticColor, str] = {
    SemanticColor.TEXT_PRIMARY: "主文本前景（标题、正文、输入框）",
    SemanticColor.TEXT_SECONDARY: "次要说明文字、表头、帮助提示",
    SemanticColor.TEXT_DISABLED: "禁用态前景文本",
    SemanticColor.TEXT_ON_ACCENT: "强调色背景上的反白/深色文字",
    SemanticColor.BG_BASE: "窗口基础页面背景",
    SemanticColor.BG_ALT: "侧栏、顶栏等次级分层背景",
    SemanticColor.BG_SURFACE: "卡片、输入框、表格默认背景",
    SemanticColor.BG_ELEVATED: "弹窗、浮层、下拉菜单背景",
    SemanticColor.BG_DISABLED: "禁用态控件背景",
    SemanticColor.BG_HOVER: "指针悬停高亮背景",
    SemanticColor.BG_PRESSED: "指针按下反馈背景",
    SemanticColor.BG_SELECTED: "选中态背景（须与焦点环区分）",
    SemanticColor.BG_MASK: "抽屉与模态框遮罩",
    SemanticColor.BORDER_DEFAULT: "默认容器与输入边框",
    SemanticColor.BORDER_SUBTLE: "弱分隔线与网格线",
    SemanticColor.BORDER_STRONG: "强调底边/输入聚焦前边框",
    SemanticColor.BORDER_DISABLED: "禁用态边框",
    SemanticColor.FOCUS_RING: "键盘 Tab 焦点环（不可用选中态替代）",
    SemanticColor.ACCENT: "主强调色",
    SemanticColor.ACCENT_HOVER: "强调色悬停态",
    SemanticColor.ACCENT_PRESSED: "强调色按下态",
    SemanticColor.SUCCESS: "成功状态前景",
    SemanticColor.SUCCESS_BG: "成功状态底色",
    SemanticColor.WARNING: "警告状态前景",
    SemanticColor.WARNING_BG: "警告状态底色",
    SemanticColor.ERROR: "错误状态前景",
    SemanticColor.ERROR_BG: "错误状态底色",
    SemanticColor.INFO: "信息状态前景",
    SemanticColor.INFO_BG: "信息状态底色",
}

_METRIC_DESCRIPTIONS: Dict[str, str] = {
    "controlHeight": "通用按钮与输入框高度 (px)",
    "tableRowHeight": "数据网格行高 (px)",
    "iconSize": "通用图标尺寸 (px)",
    "spacing": "通用控件间距 (px)",
    "pageMargin": "页面外边距 (px)",
    "controlRadius": "基础控件圆角 (px)",
    "overlayRadius": "弹窗/浮层圆角 (px)",
    "containerRadius": "卡片/容器圆角 (px)",
    "focusRingWidth": "键盘焦点环线宽 (px)",
    "navBarHeight": "顶部导航栏高度 (px)",
    "navItemHeight": "导航项高度 (px)",
    "navItemRadius": "导航项圆角 (px)",
    "navIndicatorHeight": "导航选中指示条厚度 (px)",
    "commandBarHeight": "命令栏高度 (px)",
    "commandSpacing": "命令按钮间距 (px)",
    "drawerCloseButtonSize": "抽屉关闭按钮尺寸 (px)",
    "gridHeaderHeight": "数据网格表头高度 (px)",
    "inputPaddingX": "输入框水平内边距 (px)",
    "formFieldSpacing": "表单项垂直间距 (px)",
    "errorFontSize": "表单错误提示字号 (px)",
}

_PRIORITY_METRICS: List[str] = list(_METRIC_DESCRIPTIONS.keys())


class _ImportDiffDialog(QDialog):
    """Preview structured differences and warnings before importing a JSON draft."""

    def __init__(
        self,
        diffs: List[DraftDiffItem],
        warnings: List[ValidationIssue],
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("导入主题草稿 · 差异预览")
        self.resize(620, 420)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        summary = QLabel(f"共检测到 {len(diffs)} 项变更，{len(warnings)} 条提示。", self)
        layout.addWidget(summary)

        if warnings:
            warn_box = QLabel(
                "\n".join(w.format() for w in warnings[:6])
                + (f"\n…其余 {len(warnings) - 6} 条" if len(warnings) > 6 else ""),
                self,
            )
            warn_box.setWordWrap(True)
            warn_box.setStyleSheet("color: #9a6700; background: #fff8c5; padding: 6px; border-radius: 4px;")
            layout.addWidget(warn_box)

        table = QTableWidget(len(diffs), 3, self)
        table.setHorizontalHeaderLabels(["令牌 / 字段", "当前草稿", "导入值"])
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        for r, item in enumerate(diffs):
            table.setItem(r, 0, QTableWidgetItem(item.label))
            table.setItem(r, 1, QTableWidgetItem(item.before))
            table.setItem(r, 2, QTableWidgetItem(item.after))
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(table, 1)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        btns.button(QDialogButtonBox.Ok).setText("确认导入到草稿")
        btns.button(QDialogButtonBox.Cancel).setText("取消")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)


class ThemeDesignerWidget(QWidget):
    """M13.2 interactive Theme Designer panel.

    Features:
    - Isolated preview container (widget-level overrides; zero global pollution while editing)
    - Categories: Colors / Fonts / Metrics / Motion / Material
    - Undo/Redo with coalesced slider drags
    - JSON draft import (with diff preview & warning/future-version guard) and export
    - Single-token reset, Cancel (zero side effects), atomic batch Apply
    - Narrow-window collapsible category drawer
    """

    applied = Signal(object)  # emits ThemeDraft
    cancelled = Signal()

    NARROW_BREAKPOINT = 860

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        customPreview: Optional[QWidget] = None,
        saveConfigOnApply: bool = False,
        onApplied: Optional[Callable[[ThemeDraft], None]] = None,
    ):
        super().__init__(parent)
        self.setObjectName("M13ThemeDesignerWidget")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(1160, 720)

        self._on_applied = onApplied
        self._initial_global_snapshot = designTokens.snapshotGlobal()
        initial_draft = draft_from_current(name="当前主题草稿", includeGlobals=True)
        self._base_draft = initial_draft.copy()
        self._history = DraftHistory(initial_draft)
        self._active_category = "colors"
        self._active_token_key: str = SemanticColor.FOCUS_RING.name
        self._syncing_controls = False
        self._drawer_open = False
        self._cleaned = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # ---- Top toolbar (2 compact rows so narrow drawer mode <860px fits cleanly) ----
        top_bar = QFrame(self)
        top_bar.setObjectName("M13DesignerTopBar")
        top_vbox = QVBoxLayout(top_bar)
        top_vbox.setContentsMargins(8, 6, 8, 6)
        top_vbox.setSpacing(6)

        tb = QHBoxLayout()
        tb.setContentsMargins(0, 0, 0, 0)
        tb.setSpacing(6)

        self.drawerToggleBtn = QPushButton("☰ 分类", top_bar)
        self.drawerToggleBtn.setAccessibleName("展开或收起令牌分类面板")
        self.drawerToggleBtn.clicked.connect(self._toggle_narrow_drawer)
        self.drawerToggleBtn.hide()
        tb.addWidget(self.drawerToggleBtn)

        tb.addWidget(QLabel("基准：", top_bar))
        self.baseThemeCombo = QComboBox(top_bar)
        self.baseThemeCombo.setAccessibleName("选择基准主题")
        self.baseThemeCombo.addItem("浅色", "light")
        self.baseThemeCombo.addItem("深色", "dark")
        self.baseThemeCombo.addItem("跟随系统", "auto")
        self.baseThemeCombo.currentIndexChanged.connect(self._on_base_theme_changed)
        tb.addWidget(self.baseThemeCombo)

        tb.addWidget(QLabel("密度：", top_bar))
        self.densityCombo = QComboBox(top_bar)
        self.densityCombo.setAccessibleName("选择密度档位")
        for label, val in (("紧凑", "compact"), ("标准", "standard"), ("宽松", "comfortable")):
            self.densityCombo.addItem(label, val)
        self.densityCombo.currentIndexChanged.connect(self._on_density_changed)
        tb.addWidget(self.densityCombo)

        tb.addWidget(QLabel("材质：", top_bar))
        self.materialCombo = QComboBox(top_bar)
        self.materialCombo.setAccessibleName("选择材质模式")
        for label, val in (
            ("实色", MaterialMode.SOLID.value),
            ("Mica", MaterialMode.MICA.value),
            ("Acrylic", MaterialMode.ACRYLIC.value),
            ("高对比度", MaterialMode.HIGH_CONTRAST.value),
        ):
            self.materialCombo.addItem(label, val)
        self.materialCombo.currentIndexChanged.connect(self._on_material_changed)
        tb.addWidget(self.materialCombo)

        self.reducedMotionCheck = QCheckBox("减少动效", top_bar)
        self.reducedMotionCheck.setAccessibleName("启用减少动效")
        self.reducedMotionCheck.toggled.connect(self._on_reduced_motion_changed)
        tb.addWidget(self.reducedMotionCheck)
        tb.addStretch(1)
        top_vbox.addLayout(tb)

        tb2 = QHBoxLayout()
        tb2.setContentsMargins(0, 0, 0, 0)
        tb2.setSpacing(6)
        tb2.addStretch(1)

        self.undoBtn = QPushButton("撤销", top_bar)
        self.undoBtn.setAccessibleName("撤销上一步草稿修改")
        self.undoBtn.clicked.connect(self.undo)
        tb2.addWidget(self.undoBtn)

        self.redoBtn = QPushButton("重做", top_bar)
        self.redoBtn.setAccessibleName("重做草稿修改")
        self.redoBtn.clicked.connect(self.redo)
        tb2.addWidget(self.redoBtn)

        self.importBtn = QPushButton("导入 JSON", top_bar)
        self.importBtn.setAccessibleName("从 JSON 文件导入主题草稿")
        self.importBtn.clicked.connect(self._on_import_clicked)
        tb2.addWidget(self.importBtn)

        self.exportBtn = QPushButton("导出 JSON", top_bar)
        self.exportBtn.setAccessibleName("导出主题草稿为 JSON 文件")
        self.exportBtn.clicked.connect(self._on_export_clicked)
        tb2.addWidget(self.exportBtn)
        top_vbox.addLayout(tb2)

        root.addWidget(top_bar)

        # ---- Main 3-pane splitter ----
        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setChildrenCollapsible(False)

        # Left pane: categories + token list
        self.leftPane = QWidget(self.splitter)
        self.leftPane.setMinimumWidth(200)
        self.leftPane.setMaximumWidth(280)
        ll = QVBoxLayout(self.leftPane)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)

        self.categoryList = QListWidget(self.leftPane)
        self.categoryList.setAccessibleName("令牌分类")
        self.categoryList.setMaximumHeight(150)
        for cid, label in _CATEGORY_ITEMS:
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, cid)
            self.categoryList.addItem(it)
        self.categoryList.setCurrentRow(0)
        self.categoryList.currentItemChanged.connect(self._on_category_changed)
        ll.addWidget(self.categoryList)

        self.tokenSearch = QLineEdit(self.leftPane)
        self.tokenSearch.setPlaceholderText("筛选令牌…")
        self.tokenSearch.setClearButtonEnabled(True)
        self.tokenSearch.setAccessibleName("筛选令牌名称")
        self.tokenSearch.textChanged.connect(lambda _t: self._populate_token_list())
        ll.addWidget(self.tokenSearch)

        self.tokenList = QListWidget(self.leftPane)
        self.tokenList.setAccessibleName("令牌列表")
        self.tokenList.currentItemChanged.connect(self._on_token_selected)
        ll.addWidget(self.tokenList, 1)

        # Center pane: isolated preview host
        self.previewContainer = QWidget(self.splitter)
        self.previewContainer.setObjectName("M13DesignerPreviewHost")
        pc_l = QVBoxLayout(self.previewContainer)
        pc_l.setContentsMargins(0, 0, 0, 0)
        pc_l.setSpacing(6)

        preview_banner = QLabel("隔离预览区（修改仅作用于此处，点击“应用”后提交）", self.previewContainer)
        preview_banner.setAlignment(Qt.AlignCenter)
        preview_banner.setStyleSheet("padding: 4px; opacity: 0.85;")
        pc_l.addWidget(preview_banner)

        self.specimenPanel = StateSpecimenPanel(self.previewContainer, themeOverride=self._effective_preview_theme())
        pc_l.addWidget(self.specimenPanel, 1)
        if customPreview is not None:
            pc_l.addWidget(customPreview)

        # Right pane: inspector
        self.rightPane = QFrame(self.splitter)
        self.rightPane.setMinimumWidth(260)
        self.rightPane.setMaximumWidth(360)
        rl = QVBoxLayout(self.rightPane)
        rl.setContentsMargins(10, 10, 10, 10)
        rl.setSpacing(8)

        self.inspectorTitle = QLabel("令牌详情", self.rightPane)
        f = self.inspectorTitle.font()
        f.setBold(True)
        f.setPointSize(11)
        self.inspectorTitle.setFont(f)
        rl.addWidget(self.inspectorTitle)

        self.inspectorDesc = QLabel("", self.rightPane)
        self.inspectorDesc.setWordWrap(True)
        rl.addWidget(self.inspectorDesc)

        self.inspectorSourceLabel = QLabel("", self.rightPane)
        rl.addWidget(self.inspectorSourceLabel)

        self.inspectorInheritedLabel = QLabel("", self.rightPane)
        self.inspectorInheritedLabel.setWordWrap(True)
        rl.addWidget(self.inspectorInheritedLabel)

        self.inspectorOverrideLabel = QLabel("", self.rightPane)
        self.inspectorOverrideLabel.setWordWrap(True)
        rl.addWidget(self.inspectorOverrideLabel)

        # Dynamic editor panels
        # (a) Color editor
        self.colorEditorGroup = QWidget(self.rightPane)
        cl = QVBoxLayout(self.colorEditorGroup)
        cl.setContentsMargins(0, 4, 0, 0)
        cl.setSpacing(6)

        cl.addWidget(QLabel("浅色覆盖值：", self.colorEditorGroup))
        l_row = QHBoxLayout()
        self.lightColorEdit = QLineEdit(self.colorEditorGroup)
        self.lightColorEdit.setPlaceholderText("#RRGGBB 或 rgba(...)")
        self.lightColorEdit.setAccessibleName("浅色主题覆盖值")
        self.lightColorEdit.editingFinished.connect(lambda: self._on_color_edit("light"))
        self.lightPickBtn = QPushButton("取色", self.colorEditorGroup)
        self.lightPickBtn.setAccessibleName("选择浅色主题颜色")
        self.lightPickBtn.clicked.connect(lambda: self._pick_color("light"))
        l_row.addWidget(self.lightColorEdit, 1)
        l_row.addWidget(self.lightPickBtn)
        cl.addLayout(l_row)

        cl.addWidget(QLabel("深色覆盖值：", self.colorEditorGroup))
        d_row = QHBoxLayout()
        self.darkColorEdit = QLineEdit(self.colorEditorGroup)
        self.darkColorEdit.setPlaceholderText("#RRGGBB 或 rgba(...)")
        self.darkColorEdit.setAccessibleName("深色主题覆盖值")
        self.darkColorEdit.editingFinished.connect(lambda: self._on_color_edit("dark"))
        self.darkPickBtn = QPushButton("取色", self.colorEditorGroup)
        self.darkPickBtn.setAccessibleName("选择深色主题颜色")
        self.darkPickBtn.clicked.connect(lambda: self._pick_color("dark"))
        d_row.addWidget(self.darkColorEdit, 1)
        d_row.addWidget(self.darkPickBtn)
        cl.addLayout(d_row)

        self.contrastBadge = QLabel("", self.colorEditorGroup)
        self.contrastBadge.setWordWrap(True)
        cl.addWidget(self.contrastBadge)
        rl.addWidget(self.colorEditorGroup)

        # (b) Numeric editor (metrics & motion)
        self.numberEditorGroup = QWidget(self.rightPane)
        nl = QVBoxLayout(self.numberEditorGroup)
        nl.setContentsMargins(0, 4, 0, 0)
        nl.setSpacing(6)
        self.numberRangeLabel = QLabel("", self.numberEditorGroup)
        nl.addWidget(self.numberRangeLabel)
        num_row = QHBoxLayout()
        self.numberSlider = QSlider(Qt.Horizontal, self.numberEditorGroup)
        self.numberSlider.setAccessibleName("调整令牌数值")
        self.numberSlider.valueChanged.connect(self._on_number_slider_changed)
        self.numberSlider.sliderReleased.connect(self._history.commitBreak)
        self.numberSpin = QSpinBox(self.numberEditorGroup)
        self.numberSpin.setAccessibleName("输入令牌数值")
        self.numberSpin.valueChanged.connect(self._on_number_spin_changed)
        num_row.addWidget(self.numberSlider, 1)
        num_row.addWidget(self.numberSpin)
        nl.addLayout(num_row)
        rl.addWidget(self.numberEditorGroup)

        # (c) Font editor
        self.fontEditorGroup = QWidget(self.rightPane)
        fl = QVBoxLayout(self.fontEditorGroup)
        fl.setContentsMargins(0, 4, 0, 0)
        fl.setSpacing(6)
        fl.addWidget(QLabel("字体栈（逗号分隔，按优先级回退）：", self.fontEditorGroup))
        self.fontEdit = QLineEdit(self.fontEditorGroup)
        self.fontEdit.setAccessibleName("字体家族列表")
        self.fontEdit.editingFinished.connect(self._on_font_edit)
        fl.addWidget(self.fontEdit)
        for label, fams in _FONT_PRESETS:
            pbtn = QPushButton(label, self.fontEditorGroup)
            pbtn.clicked.connect(lambda _c=False, fs=fams: self._apply_font_preset(fs))
            fl.addWidget(pbtn)
        rl.addWidget(self.fontEditorGroup)

        # (d) Material editor
        self.materialEditorGroup = QWidget(self.rightPane)
        ml = QVBoxLayout(self.materialEditorGroup)
        ml.setContentsMargins(0, 4, 0, 0)
        ml.setSpacing(6)
        self.materialInfoLabel = QLabel("", self.materialEditorGroup)
        self.materialInfoLabel.setWordWrap(True)
        ml.addWidget(self.materialInfoLabel)
        self.accentPresetLabel = QLabel("快捷强调色：", self.materialEditorGroup)
        ml.addWidget(self.accentPresetLabel)
        for hex_val, name in _ACCENT_PRESETS:
            abtn = QPushButton(f"{name} ({hex_val})", self.materialEditorGroup)
            abtn.clicked.connect(lambda _c=False, hx=hex_val: self._set_accent_color(hx))
            ml.addWidget(abtn)
        rl.addWidget(self.materialEditorGroup)

        rl.addStretch(1)

        self.resetItemBtn = QPushButton("恢复这一项", self.rightPane)
        self.resetItemBtn.setAccessibleName("恢复当前令牌到继承或默认值")
        self.resetItemBtn.clicked.connect(self.resetCurrentToken)
        rl.addWidget(self.resetItemBtn)

        self.splitter.addWidget(self.leftPane)
        self.splitter.addWidget(self.previewContainer)
        self.splitter.addWidget(self.rightPane)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([220, 620, 290])
        root.addWidget(self.splitter, 1)

        # ---- Bottom action bar ----
        bottom = QFrame(self)
        bottom.setObjectName("M13DesignerBottomBar")
        bb = QHBoxLayout(bottom)
        bb.setContentsMargins(8, 6, 8, 6)
        bb.setSpacing(10)

        self.pendingLabel = QLabel("", bottom)
        bb.addWidget(self.pendingLabel)

        self.validationLabel = QLabel("校验通过", bottom)
        self.validationLabel.setWordWrap(True)
        bb.addWidget(self.validationLabel, 1)

        self.saveConfigCheck = QCheckBox("同时保存到配置", bottom)
        self.saveConfigCheck.setChecked(bool(saveConfigOnApply))
        self.saveConfigCheck.setAccessibleName("应用时同时写入配置文件")
        bb.addWidget(self.saveConfigCheck)

        self.cancelBtn = QPushButton("取消", bottom)
        self.cancelBtn.setAccessibleName("取消修改并恢复进入前状态")
        self.cancelBtn.clicked.connect(self.cancel)
        bb.addWidget(self.cancelBtn)

        self.applyBtn = QPushButton("应用", bottom)
        self.applyBtn.setAccessibleName("校验并应用当前主题草稿")
        self.applyBtn.clicked.connect(self.apply)
        bb.addWidget(self.applyBtn)

        root.addWidget(bottom)

        # Undo/redo shortcuts
        QShortcut(QKeySequence.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.Redo, self, activated=self.redo)

        self._sync_toolbar_from_draft()
        self._populate_token_list()
        self._apply_preview()
        self._update_responsive_layout()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def draft(self) -> ThemeDraft:
        return self._history.current

    def history(self) -> DraftHistory:
        return self._history

    def initialSnapshot(self) -> dict:
        return self._initial_global_snapshot

    def isNarrowMode(self) -> bool:
        return self.width() < self.NARROW_BREAKPOINT

    def setDraft(self, draft: ThemeDraft, *, coalesceKey: Optional[str] = None) -> None:
        self._history.push(draft, coalesceKey=coalesceKey)
        self._sync_toolbar_from_draft()
        self._populate_token_list()
        self._refresh_inspector()
        self._apply_preview()

    def undo(self) -> bool:
        prev = self._history.undo()
        if prev is None:
            return False
        self._sync_toolbar_from_draft()
        self._populate_token_list()
        self._refresh_inspector()
        self._apply_preview()
        return True

    def redo(self) -> bool:
        nxt = self._history.redo()
        if nxt is None:
            return False
        self._sync_toolbar_from_draft()
        self._populate_token_list()
        self._refresh_inspector()
        self._apply_preview()
        return True

    def resetCurrentToken(self) -> bool:
        d = self._history.current
        cat = self._active_category
        key = self._active_token_key
        changed = False
        if cat == "colors" and key in d.colors:
            del d.colors[key]
            changed = True
        elif cat == "metrics" and key in d.metrics:
            del d.metrics[key]
            changed = True
        elif cat == "motion" and key in d.motionMs:
            del d.motionMs[key]
            changed = True
        elif cat == "fonts" and d.fontFamilies is not None:
            d.fontFamilies = self._base_draft.fontFamilies
            changed = True
        elif cat == "material":
            if d.materialMode != self._base_draft.materialMode:
                d.materialMode = self._base_draft.materialMode
                changed = True
        if changed:
            self.setDraft(d)
        return changed

    def importDraftObject(self, incoming: ThemeDraft, warnings: Optional[List[ValidationIssue]] = None, *, confirm: bool = False) -> bool:
        """Import a validated draft into the editor; optionally prompt with diff dialog."""
        diffs = diff_drafts(self._history.current, incoming)
        if confirm:
            dlg = _ImportDiffDialog(diffs, warnings or [], self)
            if dlg.exec() != QDialog.Accepted:
                return False
        merged = incoming.copy()
        self.setDraft(merged)
        return True

    def apply(self) -> Tuple[bool, List[ValidationIssue]]:
        """Validate entire draft and commit globally in a single atomic batch."""
        d = self._history.current
        issues = validate_draft(d)
        errors = [i for i in issues if i.severity == "error"]
        if errors:
            self._update_status_bar(issues)
            return False, issues
        try:
            apply_draft_global(d, saveConfig=self.saveConfigCheck.isChecked())
        except DraftValidationError as exc:
            self._update_status_bar(exc.issues)
            return False, exc.issues
        self._base_draft = d.copy()
        self._initial_global_snapshot = designTokens.snapshotGlobal()
        self._update_status_bar(issues)
        self.applied.emit(d.copy())
        if self._on_applied is not None:
            self._on_applied(d.copy())
        return True, issues

    def cancel(self) -> None:
        """Discard uncommitted draft changes and guarantee pre-open state is untouched."""
        designTokens.clearWidgetOverrides(self.previewContainer)
        designTokens.restoreGlobal(self._initial_global_snapshot, restoreTheme=True)
        self.cancelled.emit()

    # ------------------------------------------------------------------
    # Preview & state syncing
    # ------------------------------------------------------------------
    def _effective_preview_theme(self) -> Theme:
        bt = (self._history.current.baseTheme or "auto").lower()
        if bt == "dark":
            return Theme.DARK
        if bt == "light":
            return Theme.LIGHT
        return Theme.DARK if isDarkThemeMode() else Theme.LIGHT

    def _apply_preview(self) -> None:
        d = self._history.current
        issues = validate_draft(d)
        self._update_status_bar(issues)
        if not any(i.severity == "error" for i in issues):
            apply_draft_to_widget(self.previewContainer, d, replace=True)
            self.specimenPanel.setThemeOverride(self._effective_preview_theme())

    def _update_status_bar(self, issues: List[ValidationIssue]) -> None:
        diffs = diff_drafts(self._base_draft, self._history.current)
        self.pendingLabel.setText(f"待应用变更：{len(diffs)} 项")
        errors = [i for i in issues if i.severity == "error"]
        warns = [i for i in issues if i.severity == "warning"]
        if errors:
            self.validationLabel.setText(f"校验失败 ({len(errors)} 处错误)：{errors[0].format()}")
            self.validationLabel.setStyleSheet("color: #c42b1c;")
            self.applyBtn.setEnabled(False)
        elif warns:
            self.validationLabel.setText(f"校验通过（{len(warns)} 条提示）：{warns[0].format()}")
            self.validationLabel.setStyleSheet("color: #9a6700;")
            self.applyBtn.setEnabled(True)
        else:
            self.validationLabel.setText("校验通过 · 无错误")
            self.validationLabel.setStyleSheet("color: #107c10;")
            self.applyBtn.setEnabled(True)
        self.undoBtn.setEnabled(self._history.canUndo())
        self.redoBtn.setEnabled(self._history.canRedo())

    def _sync_toolbar_from_draft(self) -> None:
        d = self._history.current
        self._syncing_controls = True
        try:
            idx = self.baseThemeCombo.findData(d.baseTheme or "auto")
            if idx >= 0:
                self.baseThemeCombo.setCurrentIndex(idx)
            idx = self.densityCombo.findData(d.density or "standard")
            if idx >= 0:
                self.densityCombo.setCurrentIndex(idx)
            idx = self.materialCombo.findData(d.materialMode or MaterialMode.SOLID.value)
            if idx >= 0:
                self.materialCombo.setCurrentIndex(idx)
            self.reducedMotionCheck.setChecked(bool(d.reducedMotion))
        finally:
            self._syncing_controls = False

    def _on_base_theme_changed(self, idx: int) -> None:
        if self._syncing_controls:
            return
        d = self._history.current
        d.baseTheme = str(self.baseThemeCombo.itemData(idx))
        self.setDraft(d)

    def _on_density_changed(self, idx: int) -> None:
        if self._syncing_controls:
            return
        d = self._history.current
        d.density = str(self.densityCombo.itemData(idx))
        self.setDraft(d)

    def _on_material_changed(self, idx: int) -> None:
        if self._syncing_controls:
            return
        d = self._history.current
        d.materialMode = str(self.materialCombo.itemData(idx))
        self.setDraft(d)

    def _on_reduced_motion_changed(self, checked: bool) -> None:
        if self._syncing_controls:
            return
        d = self._history.current
        d.reducedMotion = bool(checked)
        self.setDraft(d)

    def _set_accent_color(self, hex_val: str) -> None:
        d = self._history.current
        d.accentColor = hex_val.upper()
        self.setDraft(d)

    # ------------------------------------------------------------------
    # Token browser & inspector
    # ------------------------------------------------------------------
    def _on_category_changed(self, current, _prev) -> None:
        if current is None:
            return
        self._active_category = str(current.data(Qt.UserRole))
        self._populate_token_list()

    def _populate_token_list(self) -> None:
        needle = self.tokenSearch.text().strip().lower()
        d = self._history.current
        self.tokenList.blockSignals(True)
        self.tokenList.clear()

        entries: List[Tuple[str, str, bool]] = []
        if self._active_category == "colors":
            for tok in SemanticColor:
                entries.append((tok.name, tok.name, tok.name in d.colors))
        elif self._active_category == "metrics":
            all_names = sorted({k for m in DENSITY_METRICS.values() for k in m.keys()})
            ordered = [k for k in _PRIORITY_METRICS if k in all_names] + [k for k in all_names if k not in _PRIORITY_METRICS]
            for name in ordered:
                entries.append((name, name, name in d.metrics))
        elif self._active_category == "motion":
            for tok in MotionToken:
                entries.append((tok.name, f"{tok.name} ({MOTION_DURATIONS[tok]} ms)", tok.name in d.motionMs))
        elif self._active_category == "fonts":
            entries.append(("fontFamilies", "字体栈 fontFamilies", d.fontFamilies != self._base_draft.fontFamilies))
        elif self._active_category == "material":
            entries.append(("materialMode", "材质模式 materialMode", d.materialMode != self._base_draft.materialMode))
            entries.append(("accentColor", "主题强调色 accentColor", d.accentColor != self._base_draft.accentColor))

        select_row = 0
        row_idx = 0
        for key, label, overridden in entries:
            if needle and needle not in key.lower() and needle not in label.lower():
                continue
            prefix = "● " if overridden else "  "
            it = QListWidgetItem(f"{prefix}{label}")
            it.setData(Qt.UserRole, key)
            self.tokenList.addItem(it)
            if key == self._active_token_key:
                select_row = row_idx
            row_idx += 1

        if self.tokenList.count() > 0:
            self.tokenList.setCurrentRow(select_row)
            self._active_token_key = str(self.tokenList.item(select_row).data(Qt.UserRole))
        self.tokenList.blockSignals(False)
        self._refresh_inspector()

    def _on_token_selected(self, current, _prev) -> None:
        if current is None:
            return
        self._active_token_key = str(current.data(Qt.UserRole))
        self._refresh_inspector()

    def _refresh_inspector(self) -> None:
        cat = self._active_category
        key = self._active_token_key
        d = self._history.current

        self.colorEditorGroup.setVisible(cat == "colors")
        self.numberEditorGroup.setVisible(cat in ("metrics", "motion"))
        self.fontEditorGroup.setVisible(cat == "fonts")
        self.materialEditorGroup.setVisible(cat == "material")

        self._syncing_controls = True
        try:
            if cat == "colors" and key in SemanticColor.__members__:
                tok = SemanticColor[key]
                self.inspectorTitle.setText(tok.name)
                self.inspectorDesc.setText(_COLOR_DESCRIPTIONS.get(tok, "语义颜色令牌"))
                def_l = format_qcolor(tok.color(Theme.LIGHT))
                def_d = format_qcolor(tok.color(Theme.DARK))
                ov_pair = d.colors.get(tok.name, {})
                self.inspectorSourceLabel.setText(f"来源：{'草稿覆盖' if ov_pair else '主题默认'}")
                self.inspectorInheritedLabel.setText(f"继承/默认：浅 {def_l} / 深 {def_d}")
                self.inspectorOverrideLabel.setText(
                    f"覆盖值：浅 {ov_pair.get('light', '(未覆盖)')} / 深 {ov_pair.get('dark', '(未覆盖)')}"
                )
                self.lightColorEdit.setText(ov_pair.get("light", ""))
                self.darkColorEdit.setText(ov_pair.get("dark", ""))
                self._update_contrast_badge(tok, ov_pair)
                self.resetItemBtn.setEnabled(bool(ov_pair))

            elif cat == "metrics" and key:
                dmode = DensityMode(d.density or "standard")
                default_val = DENSITY_METRICS[dmode].get(key, 0)
                cur_val = d.metrics.get(key, default_val)
                lo, hi = METRIC_BOUNDS.get(key, DEFAULT_METRIC_RANGE)
                self.inspectorTitle.setText(key)
                self.inspectorDesc.setText(_METRIC_DESCRIPTIONS.get(key, "逻辑像素尺寸令牌"))
                self.inspectorSourceLabel.setText(f"来源：{'草稿覆盖' if key in d.metrics else '密度默认'}")
                self.inspectorInheritedLabel.setText(f"继承/默认 ({dmode.value})：{default_val} px")
                self.inspectorOverrideLabel.setText(f"覆盖值：{d.metrics.get(key, '(未覆盖)')}")
                self.numberRangeLabel.setText(f"允许范围：[{lo}, {hi}] px")
                self.numberSlider.setRange(lo, min(hi, 120))
                self.numberSpin.setRange(lo, hi)
                self.numberSpin.setValue(int(cur_val))
                self.numberSlider.setValue(min(max(int(cur_val), lo), min(hi, 120)))
                self.resetItemBtn.setEnabled(key in d.metrics)

            elif cat == "motion" and key in MotionToken.__members__:
                tok = MotionToken[key]
                default_val = MOTION_DURATIONS[tok]
                cur_val = d.motionMs.get(tok.name, default_val)
                lo, hi = MOTION_DURATION_RANGE
                self.inspectorTitle.setText(f"MotionToken.{tok.name}")
                self.inspectorDesc.setText("统一动效时长（减少动效开启时运行时返回 0 ms）")
                self.inspectorSourceLabel.setText(f"来源：{'草稿覆盖' if tok.name in d.motionMs else '默认'}")
                self.inspectorInheritedLabel.setText(f"默认值：{default_val} ms")
                self.inspectorOverrideLabel.setText(f"覆盖值：{d.motionMs.get(tok.name, '(未覆盖)')}")
                self.numberRangeLabel.setText(f"允许范围：[{lo}, {hi}] ms")
                self.numberSlider.setRange(lo, 1000)
                self.numberSpin.setRange(lo, hi)
                self.numberSpin.setValue(int(cur_val))
                self.numberSlider.setValue(min(max(int(cur_val), lo), 1000))
                self.resetItemBtn.setEnabled(tok.name in d.motionMs)

            elif cat == "fonts":
                self.inspectorTitle.setText("字体栈 (fontFamilies)")
                self.inspectorDesc.setText("应用于全库 getFont() 与 --FontFamilies QSS 渲染")
                self.inspectorSourceLabel.setText(f"来源：{'已修改' if d.fontFamilies != self._base_draft.fontFamilies else '当前配置'}")
                self.inspectorInheritedLabel.setText(f"进入前：{', '.join(self._base_draft.fontFamilies or [])}")
                self.inspectorOverrideLabel.setText(f"当前值：{', '.join(d.fontFamilies or [])}")
                self.fontEdit.setText(", ".join(d.fontFamilies or []))
                self.resetItemBtn.setEnabled(d.fontFamilies != self._base_draft.fontFamilies)

            elif cat == "material":
                caps = detect_material_support()
                eff, note = resolve_effective_material(MaterialMode(d.materialMode or "solid"), caps=caps)
                self.inspectorTitle.setText("材质与强调色")
                self.inspectorDesc.setText(caps.note)
                self.inspectorSourceLabel.setText(f"生效材质：{eff.value}")
                self.inspectorInheritedLabel.setText(f"请求模式：{d.materialMode or 'solid'} · 强调色：{d.accentColor or '-'}")
                self.inspectorOverrideLabel.setText(note)
                self.materialInfoLabel.setText(f"说明：{note}\n平台：{caps.platform} · Build：{caps.windowsBuild or 'N/A'}")
                self.resetItemBtn.setEnabled(d.materialMode != self._base_draft.materialMode)
        finally:
            self._syncing_controls = False

    def _update_contrast_badge(self, tok: SemanticColor, ov_pair: Dict[str, str]) -> None:
        lines = []
        for slot, theme_enum, label in (("light", Theme.LIGHT, "浅色"), ("dark", Theme.DARK, "深色")):
            if ov_pair.get(slot):
                try:
                    fg = parse_color_string(ov_pair[slot])
                except ValueError:
                    lines.append(f"{label}：颜色格式无效")
                    continue
            else:
                fg = tok.color(theme_enum)
            bg = semanticColor(SemanticColor.BG_SURFACE, theme_enum, self.previewContainer)
            ratio = contrast_ratio(fg, bg)
            grade = wcag_grade(ratio)
            lines.append(f"{label} vs BG_SURFACE = {ratio:.2f}:1 ({grade})")
        self.contrastBadge.setText("\n".join(lines))

    def _on_color_edit(self, slot: str) -> None:
        if self._syncing_controls or self._active_category != "colors":
            return
        edit = self.lightColorEdit if slot == "light" else self.darkColorEdit
        raw = edit.text().strip()
        d = self._history.current
        key = self._active_token_key
        if not raw:
            if key in d.colors and slot in d.colors[key]:
                del d.colors[key][slot]
                if not d.colors[key]:
                    del d.colors[key]
                self.setDraft(d)
            return
        try:
            c = parse_color_string(raw)
        except ValueError as exc:
            self.validationLabel.setText(f"颜色无效：{exc}")
            self.validationLabel.setStyleSheet("color: #c42b1c;")
            return
        d.colors.setdefault(key, {})[slot] = format_qcolor(c)
        self.setDraft(d)

    def _pick_color(self, slot: str) -> None:
        if self._active_category != "colors":
            return
        tok = SemanticColor[self._active_token_key]
        theme_enum = Theme.LIGHT if slot == "light" else Theme.DARK
        cur = semanticColor(tok, theme_enum, self.previewContainer)
        chosen = QColorDialog.getColor(cur, self, f"选择 {tok.name} ({slot})", QColorDialog.ShowAlphaChannel)
        if not chosen.isValid():
            return
        d = self._history.current
        d.colors.setdefault(tok.name, {})[slot] = format_qcolor(chosen)
        self.setDraft(d)

    def _on_number_slider_changed(self, value: int) -> None:
        if self._syncing_controls:
            return
        self.numberSpin.blockSignals(True)
        self.numberSpin.setValue(value)
        self.numberSpin.blockSignals(False)
        self._apply_number_value(value, coalesce=True)

    def _on_number_spin_changed(self, value: int) -> None:
        if self._syncing_controls:
            return
        self.numberSlider.blockSignals(True)
        self.numberSlider.setValue(min(max(value, self.numberSlider.minimum()), self.numberSlider.maximum()))
        self.numberSlider.blockSignals(False)
        self._apply_number_value(value, coalesce=False)

    def _apply_number_value(self, value: int, *, coalesce: bool) -> None:
        d = self._history.current
        key = self._active_token_key
        ckey = f"{self._active_category}.{key}" if coalesce else None
        if self._active_category == "metrics":
            d.metrics[key] = int(value)
        elif self._active_category == "motion":
            d.motionMs[key] = int(value)
        self.setDraft(d, coalesceKey=ckey)

    def _on_font_edit(self) -> None:
        if self._syncing_controls:
            return
        raw = self.fontEdit.text().strip()
        fams = [part.strip() for part in raw.split(",") if part.strip()]
        if not fams:
            return
        d = self._history.current
        d.fontFamilies = fams
        self.setDraft(d)

    def _apply_font_preset(self, families: List[str]) -> None:
        d = self._history.current
        d.fontFamilies = list(families)
        self.setDraft(d)

    # ------------------------------------------------------------------
    # Import / Export JSON
    # ------------------------------------------------------------------
    def _on_import_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "导入主题草稿 JSON", "", "JSON 文件 (*.json)")
        if not path:
            return
        draft, issues = load_draft_json(path)
        errors = [i for i in issues if i.severity == "error"]
        warns = [i for i in issues if i.severity == "warning"]
        if draft is None or errors:
            msg = "\n".join(i.format() for i in errors) or "无法解析主题草稿文件"
            QMessageBox.warning(self, "导入被拒绝", msg)
            return
        self.importDraftObject(draft, warnings=warns, confirm=True)

    def _on_export_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出主题草稿 JSON", "theme-draft.json", "JSON 文件 (*.json)")
        if not path:
            return
        try:
            save_draft_json(self._history.current, path)
        except (DraftValidationError, OSError) as exc:
            QMessageBox.warning(self, "导出失败", str(exc))

    # ------------------------------------------------------------------
    # Responsive narrow-window drawer
    # ------------------------------------------------------------------
    def _toggle_narrow_drawer(self) -> None:
        self._drawer_open = not self._drawer_open
        self.leftPane.setVisible(self._drawer_open)

    def _update_responsive_layout(self) -> None:
        narrow = self.isNarrowMode()
        self.drawerToggleBtn.setVisible(narrow)
        if narrow:
            self.leftPane.setVisible(self._drawer_open)
        else:
            self.leftPane.setVisible(True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_responsive_layout()

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self.specimenPanel.cleanup()
        designTokens.clearWidgetOverrides(self.previewContainer)

    def closeEvent(self, event) -> None:
        self.cleanup()
        super().closeEvent(event)


class ThemeDesignerDialog(QDialog):
    """Standalone dialog wrapper for opening Theme Designer from Liber Gallery or apps."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        customPreview: Optional[QWidget] = None,
        saveConfigOnApply: bool = False,
    ):
        super().__init__(parent)
        self.setObjectName("M13ThemeDesignerDialog")
        self.setWindowTitle("主题设计器 · Theme Designer (M13)")
        self.resize(1180, 740)
        self._applied_once = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.designer = ThemeDesignerWidget(
            self,
            customPreview=customPreview,
            saveConfigOnApply=saveConfigOnApply,
        )
        self.designer.applied.connect(self._on_applied)
        self.designer.cancelled.connect(self.reject)
        layout.addWidget(self.designer)

    def _on_applied(self, _draft) -> None:
        self._applied_once = True
        self.accept()

    def reject(self) -> None:
        if not self._applied_once:
            designTokens.restoreGlobal(self.designer.initialSnapshot(), restoreTheme=True)
        self.designer.cleanup()
        super().reject()

    def closeEvent(self, event) -> None:
        if not self._applied_once:
            designTokens.restoreGlobal(self.designer.initialSnapshot(), restoreTheme=True)
        self.designer.cleanup()
        super().closeEvent(event)
