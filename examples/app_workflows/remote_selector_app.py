# coding:utf-8
"""M28.1 Standalone Workflow App: 100k Remote Searchable Single/Multi Selector.

Demonstrates:
- Both ``RemoteSingleSelector`` and ``RemoteMultiSelector`` backed by
  ``Deterministic100kRemoteOptionSource`` (100,000 simulated records with
  duplicate display labels and distinct business IDs on page 1).
- Adaptive fault-injection toolbar (``FlowLayout``) with zero overlap at 900x640:
  Slow / Out-of-Order, Flush Pending, Inject Query Error, Simulate Empty,
  Invalidate First Selected ID, Revalidate Selection, Language Toggle.
- Live business-ID inspector showing selected IDs, valid vs invalid IDs,
  cache stats (``residentPages``, ``activeScopes``), and ``ignoredStaleCount``.

Run standalone:
    python examples/app_workflows/remote_selector_app.py
"""

from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from qfluentwidgets.common.design_tokens import (
    SemanticColor,
    colorToQss,
    semanticColor,
)
from qfluentwidgets.common.material_surface import (
    control_state_spec,
    is_high_contrast,
    subscribe_material_surface,
    unsubscribe_material_surface,
)
from qfluentwidgets.components.data_workspace.remote_selector import (
    Deterministic100kRemoteOptionSource,
    RemoteMultiSelector,
    RemoteSingleSelector,
)
from qfluentwidgets.components.layout.flow_layout import FlowLayout
from qfluentwidgets.components.widgets.button import PushButton, TogglePushButton
from qfluentwidgets.components.widgets.label import (
    BodyLabel,
    CaptionLabel,
    StrongBodyLabel,
    SubtitleLabel,
)


_DEMO_I18N = {
    "zh_CN": {
        "window_title": "远程搜索选择器（10 万条虚拟数据）",
        "title": "远程搜索单选 / 多选选择器",
        "subtitle": "100,000 条确定性虚拟数据 · 首页含同名异 ID 选项 · 严格按业务 ID 选中",
        "slow_btn": "慢速乱序",
        "slow_tip": "开启后挂起首个查询，让后续新查询先返回，用于验证旧响应被丢弃",
        "flush_btn": "释放挂起 ({n})",
        "flush_tip": "手动释放所有挂起的异步查询响应",
        "error_btn": "注入查询错误",
        "error_tip": "让后续远程查询返回错误以测试错误态与重试按钮",
        "empty_btn": "模拟空结果",
        "empty_tip": "让后续远程查询返回 0 条结果以测试空状态",
        "invalidate_btn": "失效首个已选 ID",
        "invalidate_tip": "在服务端将当前多选或单选中的首个业务 ID 标记为失效",
        "revalidate_btn": "重新校验已选项",
        "revalidate_tip": "调用 resolveByIds 重新校验当前所有已选业务 ID",
        "lang_btn": "English",
        "lang_tip": "切换界面语言为英文",
        "single_title": "单选模式（RemoteSingleSelector）",
        "multi_title": "多选模式（RemoteMultiSelector）",
        "inspector_title": "实时业务 ID 检查器",
        "inspector_single": "单选 ID：{ids}  |  有效：{valid}  |  失效：{invalid}",
        "inspector_multi": "多选 ID：{ids}  |  有效：{valid}  |  失效：{invalid}",
        "inspector_stats": (
            "多选缓存 residentPages={m_pages} activeScopes={m_scopes} ignoredStaleCount={m_stale}"
            "  ·  单选缓存 residentPages={s_pages} activeScopes={s_scopes} ignoredStaleCount={s_stale}"
            "  ·  挂起响应={pending}"
        ),
        "none_val": "（无）",
        "invalidate_reason": "服务端已下线或无权访问",
    },
    "en_US": {
        "window_title": "Remote Search Selector (100k Virtual Dataset)",
        "title": "Remote Searchable Single / Multi Selector",
        "subtitle": "100,000 deterministic records · Duplicate labels with distinct IDs on page 1",
        "slow_btn": "Slow / Out-of-Order",
        "slow_tip": "Hold the first query so a newer query resolves first and proves stale rejection",
        "flush_btn": "Flush Pending ({n})",
        "flush_tip": "Deliver all held async query responses",
        "error_btn": "Inject Query Error",
        "error_tip": "Force remote queries to fail to test error state and Retry recovery",
        "empty_btn": "Simulate Empty",
        "empty_tip": "Force remote queries to return 0 records to test empty state",
        "invalidate_btn": "Invalidate First ID",
        "invalidate_tip": "Mark the first selected business ID as invalid on the simulated server",
        "revalidate_btn": "Revalidate Selection",
        "revalidate_tip": "Call resolveByIds to revalidate all selected business IDs",
        "lang_btn": "中文",
        "lang_tip": "Switch interface language to Chinese",
        "single_title": "Single Select (RemoteSingleSelector)",
        "multi_title": "Multi Select (RemoteMultiSelector)",
        "inspector_title": "Live Business-ID Inspector",
        "inspector_single": "Single IDs: {ids}  |  Valid: {valid}  |  Invalid: {invalid}",
        "inspector_multi": "Multi IDs: {ids}  |  Valid: {valid}  |  Invalid: {invalid}",
        "inspector_stats": (
            "Multi residentPages={m_pages} activeScopes={m_scopes} ignoredStaleCount={m_stale}"
            "  ·  Single residentPages={s_pages} activeScopes={s_scopes} ignoredStaleCount={s_stale}"
            "  ·  Pending={pending}"
        ),
        "none_val": "(none)",
        "invalidate_reason": "Decommissioned or access revoked on server",
    },
}


class RemoteSelectorDemoPage(QWidget):
    """Adaptive demo page hosting single & multi 100k remote selectors."""

    def __init__(
        self,
        source: Optional[Deterministic100kRemoteOptionSource] = None,
        *,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent=parent)
        self.setObjectName("m28RemoteSelectorDemoPage")
        self._language = "en_US" if str(language).lower().startswith("en") else "zh_CN"
        self._source = source if source is not None else Deterministic100kRemoteOptionSource(100_000)
        self._disposed = False

        self._build_ui(autoFetch=autoFetch)
        self._wire_signals()
        self._apply_texts()
        self._apply_styles()
        self._update_inspector()
        subscribe_material_surface(self, self._apply_styles)

    def source(self) -> Deterministic100kRemoteOptionSource:
        return self._source

    def language(self) -> str:
        return self._language

    def _tr(self, key: str, **kwargs) -> str:
        tpl = _DEMO_I18N[self._language].get(key, key)
        return tpl.format(**kwargs) if kwargs else tpl

    def _build_ui(self, *, autoFetch: bool) -> None:
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(16, 12, 16, 12)
        root_lay.setSpacing(10)

        # Header
        header_col = QVBoxLayout()
        header_col.setSpacing(2)
        self.titleLabel = SubtitleLabel(self)
        self.titleLabel.setObjectName("m28TitleLabel")
        self.subtitleLabel = CaptionLabel(self)
        self.subtitleLabel.setObjectName("m28SubtitleLabel")
        header_col.addWidget(self.titleLabel)
        header_col.addWidget(self.subtitleLabel)
        root_lay.addLayout(header_col)

        # Adaptive fault-injection toolbar
        self.toolbarFrame = QFrame(self)
        self.toolbarFrame.setObjectName("m28FaultToolbar")
        self.toolbarLayout = FlowLayout(self.toolbarFrame, needAni=False)
        self.toolbarLayout.setContentsMargins(8, 6, 8, 6)
        self.toolbarLayout.setHorizontalSpacing(8)
        self.toolbarLayout.setVerticalSpacing(6)

        self.slowToggleBtn = TogglePushButton(self.toolbarFrame)
        self.slowToggleBtn.setObjectName("m28SlowToggleBtn")

        self.flushPendingBtn = PushButton(self.toolbarFrame)
        self.flushPendingBtn.setObjectName("m28FlushPendingBtn")

        self.errorToggleBtn = TogglePushButton(self.toolbarFrame)
        self.errorToggleBtn.setObjectName("m28ErrorToggleBtn")

        self.emptyToggleBtn = TogglePushButton(self.toolbarFrame)
        self.emptyToggleBtn.setObjectName("m28EmptyToggleBtn")

        self.invalidateBtn = PushButton(self.toolbarFrame)
        self.invalidateBtn.setObjectName("m28InvalidateBtn")

        self.revalidateBtn = PushButton(self.toolbarFrame)
        self.revalidateBtn.setObjectName("m28RevalidateBtn")

        self.langToggleBtn = PushButton(self.toolbarFrame)
        self.langToggleBtn.setObjectName("m28LangToggleBtn")

        for btn in (
            self.slowToggleBtn,
            self.flushPendingBtn,
            self.errorToggleBtn,
            self.emptyToggleBtn,
            self.invalidateBtn,
            self.revalidateBtn,
            self.langToggleBtn,
        ):
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            self.toolbarLayout.addWidget(btn)

        root_lay.addWidget(self.toolbarFrame)

        # Side-by-side Single and Multi selectors
        selectors_row = QHBoxLayout()
        selectors_row.setSpacing(12)

        self.singleCard = QFrame(self)
        self.singleCard.setObjectName("m28SingleCard")
        single_lay = QVBoxLayout(self.singleCard)
        single_lay.setContentsMargins(10, 8, 10, 8)
        single_lay.setSpacing(6)
        self.singleTitleLabel = StrongBodyLabel(self.singleCard)
        self.singleTitleLabel.setObjectName("m28SingleTitleLabel")
        self.singleSelector = RemoteSingleSelector(
            source=self._source,
            pageSize=50,
            maxCachedPages=3,
            language=self._language,
            autoFetch=autoFetch,
            parent=self.singleCard,
        )
        single_lay.addWidget(self.singleTitleLabel)
        single_lay.addWidget(self.singleSelector, 1)

        self.multiCard = QFrame(self)
        self.multiCard.setObjectName("m28MultiCard")
        multi_lay = QVBoxLayout(self.multiCard)
        multi_lay.setContentsMargins(10, 8, 10, 8)
        multi_lay.setSpacing(6)
        self.multiTitleLabel = StrongBodyLabel(self.multiCard)
        self.multiTitleLabel.setObjectName("m28MultiTitleLabel")
        self.multiSelector = RemoteMultiSelector(
            source=self._source,
            pageSize=50,
            maxCachedPages=3,
            language=self._language,
            autoFetch=autoFetch,
            parent=self.multiCard,
        )
        multi_lay.addWidget(self.multiTitleLabel)
        multi_lay.addWidget(self.multiSelector, 1)

        selectors_row.addWidget(self.singleCard, 1)
        selectors_row.addWidget(self.multiCard, 1)
        root_lay.addLayout(selectors_row, 1)

        # Live Business-ID Inspector
        self.inspectorCard = QFrame(self)
        self.inspectorCard.setObjectName("m28InspectorCard")
        insp_lay = QVBoxLayout(self.inspectorCard)
        insp_lay.setContentsMargins(10, 8, 10, 8)
        insp_lay.setSpacing(3)

        self.inspectorTitleLabel = StrongBodyLabel(self.inspectorCard)
        self.inspectorTitleLabel.setObjectName("m28InspectorTitleLabel")
        self.inspectorSingleLabel = BodyLabel(self.inspectorCard)
        self.inspectorSingleLabel.setObjectName("m28InspectorSingleLabel")
        self.inspectorSingleLabel.setWordWrap(True)
        self.inspectorMultiLabel = BodyLabel(self.inspectorCard)
        self.inspectorMultiLabel.setObjectName("m28InspectorMultiLabel")
        self.inspectorMultiLabel.setWordWrap(True)
        self.inspectorStatsLabel = CaptionLabel(self.inspectorCard)
        self.inspectorStatsLabel.setObjectName("m28InspectorStatsLabel")
        self.inspectorStatsLabel.setWordWrap(True)

        insp_lay.addWidget(self.inspectorTitleLabel)
        insp_lay.addWidget(self.inspectorSingleLabel)
        insp_lay.addWidget(self.inspectorMultiLabel)
        insp_lay.addWidget(self.inspectorStatsLabel)
        root_lay.addWidget(self.inspectorCard)

    def _wire_signals(self) -> None:
        self.slowToggleBtn.toggled.connect(self._onSlowToggled)
        self.flushPendingBtn.clicked.connect(self._onFlushPending)
        self.errorToggleBtn.toggled.connect(self._onErrorToggled)
        self.emptyToggleBtn.toggled.connect(self._onEmptyToggled)
        self.invalidateBtn.clicked.connect(self._onInvalidateFirst)
        self.revalidateBtn.clicked.connect(self._onRevalidateAll)
        self.langToggleBtn.clicked.connect(self._onToggleLanguage)

        for sel in (self.singleSelector, self.multiSelector):
            sel.selectionChanged.connect(self._update_inspector)
            sel.invalidSelectionChanged.connect(self._update_inspector)
            sel.queryStateChanged.connect(self._update_inspector)

    def setLanguage(self, lang: str) -> None:
        norm = "en_US" if str(lang).lower().startswith("en") else "zh_CN"
        self._language = norm
        self.singleSelector.setLanguage(norm)
        self.multiSelector.setLanguage(norm)
        self._apply_texts()
        self._update_inspector()

    def _apply_texts(self) -> None:
        self.titleLabel.setText(self._tr("title"))
        self.subtitleLabel.setText(self._tr("subtitle"))

        self.slowToggleBtn.setText(self._tr("slow_btn"))
        self.slowToggleBtn.setAccessibleName(self._tr("slow_btn"))
        self.slowToggleBtn.setToolTip(self._tr("slow_tip"))

        self.flushPendingBtn.setText(self._tr("flush_btn", n=self._source.pendingCount()))
        self.flushPendingBtn.setAccessibleName(self._tr("flush_btn", n=self._source.pendingCount()))
        self.flushPendingBtn.setToolTip(self._tr("flush_tip"))

        self.errorToggleBtn.setText(self._tr("error_btn"))
        self.errorToggleBtn.setAccessibleName(self._tr("error_btn"))
        self.errorToggleBtn.setToolTip(self._tr("error_tip"))

        self.emptyToggleBtn.setText(self._tr("empty_btn"))
        self.emptyToggleBtn.setAccessibleName(self._tr("empty_btn"))
        self.emptyToggleBtn.setToolTip(self._tr("empty_tip"))

        self.invalidateBtn.setText(self._tr("invalidate_btn"))
        self.invalidateBtn.setAccessibleName(self._tr("invalidate_btn"))
        self.invalidateBtn.setToolTip(self._tr("invalidate_tip"))

        self.revalidateBtn.setText(self._tr("revalidate_btn"))
        self.revalidateBtn.setAccessibleName(self._tr("revalidate_btn"))
        self.revalidateBtn.setToolTip(self._tr("revalidate_tip"))

        self.langToggleBtn.setText(self._tr("lang_btn"))
        self.langToggleBtn.setAccessibleName(self._tr("lang_btn"))
        self.langToggleBtn.setToolTip(self._tr("lang_tip"))

        self.singleTitleLabel.setText(self._tr("single_title"))
        self.multiTitleLabel.setText(self._tr("multi_title"))
        self.inspectorTitleLabel.setText(self._tr("inspector_title"))

    def _apply_styles(self) -> None:
        if self._disposed:
            return
        card_spec = control_state_spec(self, "card")
        base_bg = semanticColor(SemanticColor.BG_BASE, widget=self)
        text_primary = semanticColor(SemanticColor.TEXT_PRIMARY, widget=self)
        text_secondary = semanticColor(SemanticColor.TEXT_SECONDARY, widget=self)
        bw = 2 if is_high_contrast(self) else 1

        self.setStyleSheet(
            f"QWidget#{self.objectName()} {{ background-color: {colorToQss(base_bg)}; }}"
        )
        card_qss = (
            f"QFrame {{ background-color: {colorToQss(card_spec.background)};"
            f"  border: {bw}px solid {colorToQss(card_spec.border)};"
            f"  border-radius: 8px; }}"
        )
        for card in (self.toolbarFrame, self.singleCard, self.multiCard, self.inspectorCard):
            card.setStyleSheet(card_qss)
        for lbl in (
            self.titleLabel,
            self.singleTitleLabel,
            self.multiTitleLabel,
            self.inspectorTitleLabel,
            self.inspectorSingleLabel,
            self.inspectorMultiLabel,
        ):
            lbl.setStyleSheet(f"color: {colorToQss(text_primary)}; background: transparent; border: none;")
        for cap in (self.subtitleLabel, self.inspectorStatsLabel):
            cap.setStyleSheet(f"color: {colorToQss(text_secondary)}; background: transparent; border: none;")

    # ------------------------------------------------------------------
    # Fault-injection & Actions
    # ------------------------------------------------------------------

    def _onSlowToggled(self, checked: bool) -> None:
        self._source.setSlowOutOfOrder(checked)
        self._update_inspector()

    def _onFlushPending(self) -> None:
        self._source.flushPending()
        self._update_inspector()

    def _onErrorToggled(self, checked: bool) -> None:
        self._source.setInjectQueryError(checked)
        self._update_inspector()

    def _onEmptyToggled(self, checked: bool) -> None:
        self._source.setSimulateEmpty(checked)
        self._update_inspector()

    def _onInvalidateFirst(self) -> None:
        target_ids = self.multiSelector.validSelectedIds() or self.singleSelector.validSelectedIds()
        if not target_ids:
            return
        self._source.invalidateOption(target_ids[0], self._tr("invalidate_reason"))
        self.singleSelector.revalidateSelection()
        self.multiSelector.revalidateSelection()
        self._update_inspector()

    def _onRevalidateAll(self) -> None:
        self.singleSelector.revalidateSelection()
        self.multiSelector.revalidateSelection()
        self._update_inspector()

    def _onToggleLanguage(self) -> None:
        self.setLanguage("en_US" if self._language == "zh_CN" else "zh_CN")

    def _update_inspector(self, *_args) -> None:
        if self._disposed:
            return
        none_val = self._tr("none_val")

        def _fmt(ids) -> str:
            return ", ".join(ids) if ids else none_val

        self.inspectorSingleLabel.setText(
            self._tr(
                "inspector_single",
                ids=_fmt(self.singleSelector.selectedIds()),
                valid=_fmt(self.singleSelector.validSelectedIds()),
                invalid=_fmt(self.singleSelector.invalidSelectedIds()),
            )
        )
        self.inspectorMultiLabel.setText(
            self._tr(
                "inspector_multi",
                ids=_fmt(self.multiSelector.selectedIds()),
                valid=_fmt(self.multiSelector.validSelectedIds()),
                invalid=_fmt(self.multiSelector.invalidSelectedIds()),
            )
        )
        m_stats = self.multiSelector.cacheStats()
        s_stats = self.singleSelector.cacheStats()
        pending = self._source.pendingCount()
        self.inspectorStatsLabel.setText(
            self._tr(
                "inspector_stats",
                m_pages=m_stats["residentPages"],
                m_scopes=m_stats["activeScopes"],
                m_stale=m_stats["ignoredStaleCount"],
                s_pages=s_stats["residentPages"],
                s_scopes=s_stats["activeScopes"],
                s_stale=s_stats["ignoredStaleCount"],
                pending=pending,
            )
        )
        self.flushPendingBtn.setText(self._tr("flush_btn", n=pending))
        self.flushPendingBtn.setAccessibleName(self._tr("flush_btn", n=pending))
        self.flushPendingBtn.setEnabled(pending > 0)

    def dispose(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        try:
            unsubscribe_material_surface(self)
        except Exception:
            pass
        self.singleSelector.dispose()
        self.multiSelector.dispose()

    def shutdown(self) -> None:
        self.dispose()


class RemoteSelectorDemoWindow(QMainWindow):
    """Standalone window wrapper for ``RemoteSelectorDemoPage``."""

    def __init__(
        self,
        source: Optional[Deterministic100kRemoteOptionSource] = None,
        *,
        language: str = "zh_CN",
        autoFetch: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent=parent)
        self.page = RemoteSelectorDemoPage(
            source=source,
            language=language,
            autoFetch=autoFetch,
            parent=self,
        )
        self.setCentralWidget(self.page)
        self.setWindowTitle(_DEMO_I18N[self.page.language()]["window_title"])
        self.resize(960, 680)

    def dispose(self) -> None:
        self.page.dispose()

    def shutdown(self) -> None:
        self.page.shutdown()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.shutdown()
        super().closeEvent(event)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    win = RemoteSelectorDemoWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
