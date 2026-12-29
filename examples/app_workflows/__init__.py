# coding:utf-8
"""M22 / M28 Application-Level Composite Workflows package.

Provides complete, keyboard-accessible desktop workflows built on top of
PySide6-Fluent-Widgets-Liber controls and ``qfluentwidgets.components.data_workspace``:

1. ``FilterBatchEditPage`` / ``FilterBatchEditWindow`` — filter, pagination,
   cross-page selection, batch edit, optimistic-concurrency conflict recovery,
   and 100,000-row bounded-cache simulation (M22).
2. ``DropImportPipelinePage`` / ``DropImportPipelineWindow`` — drag-drop / browse,
   preflight validation, progress tracking, mid-flight cancellation, partial
   failure retry-failed-only, and traceable per-file audit results (M22).
3. ``RemoteSelectorDemoPage`` / ``RemoteSelectorDemoWindow`` — 100,000-row
   searchable remote single/multi selector keyed by business ID with
   out-of-order epoch gating and invalid-selection recovery (M28).
4. ``AsyncFormWizardDemoPage`` / ``AsyncFormWizardDemoWindow`` — multi-step
   async form wizard with sync+async validation, cancellation re-entry, draft
   snapshot restore, and idempotent submission (M28).
"""

from .async_form_wizard_app import (
    AsyncFormWizardDemoPage,
    AsyncFormWizardDemoWindow,
)
from .drop_import_pipeline_app import (
    DropImportPipelinePage,
    DropImportPipelineWindow,
)
from .filter_batch_edit_app import (
    Deterministic100kPagedDataSource,
    FilterBatchEditPage,
    FilterBatchEditWindow,
    measure_100k_performance,
)
from .remote_selector_app import (
    RemoteSelectorDemoPage,
    RemoteSelectorDemoWindow,
)

__all__ = [
    "AsyncFormWizardDemoPage",
    "AsyncFormWizardDemoWindow",
    "Deterministic100kPagedDataSource",
    "DropImportPipelinePage",
    "DropImportPipelineWindow",
    "FilterBatchEditPage",
    "FilterBatchEditWindow",
    "RemoteSelectorDemoPage",
    "RemoteSelectorDemoWindow",
    "measure_100k_performance",
]
