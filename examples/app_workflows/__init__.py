# coding:utf-8
"""M22 Application-Level Composite Workflows package.

Provides two complete, keyboard-accessible desktop workflows built on top of
PySide6-Fluent-Widgets-Liber controls and ``qfluentwidgets.components.data_workspace``:

1. ``FilterBatchEditPage`` / ``FilterBatchEditWindow`` — filter, pagination,
   cross-page selection, batch edit, optimistic-concurrency conflict recovery,
   and 100,000-row bounded-cache simulation.
2. ``DropImportPipelinePage`` / ``DropImportPipelineWindow`` — drag-drop / browse,
   preflight validation, progress tracking, mid-flight cancellation, partial
   failure retry-failed-only, and traceable per-file audit results.
"""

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

__all__ = [
    "Deterministic100kPagedDataSource",
    "DropImportPipelinePage",
    "DropImportPipelineWindow",
    "FilterBatchEditPage",
    "FilterBatchEditWindow",
    "measure_100k_performance",
]
