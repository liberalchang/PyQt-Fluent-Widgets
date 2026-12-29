# coding:utf-8
"""Independent M14 data workspace subpackage.

Import explicitly from `qfluentwidgets.components.data_workspace`.
Reuses FluentDataGrid.setSourceModel, PropertyGrid, and FluentForm without
modifying global package exports or core widget modules.
"""

from typing import TYPE_CHECKING

from qfluentwidgets import _lazy_exports as _lazy

if TYPE_CHECKING:
    from .async_wizard import (
        AsyncFormWizard,
        WizardDraftSnapshot,
        WizardStepSpec,
        WizardValidationResult,
    )
    from .contracts import (
        AsyncValidationRequest,
        AsyncValidationResult,
        DataEditEntry,
        DataEditHistory,
        DataSourceQuery,
        DataSourceResponse,
        DirtyCloseChoice,
        HiddenFieldPolicy,
        MutationRequest,
        MutationResult,
        PagedDataSource,
        SelectionSnapshot,
        SortDirection,
    )
    from .filter_builder import (
        FilterBuilder,
        FilterCondition,
        FilterFieldSpec,
        FilterFieldType,
        FilterGroup,
        FilterOperator,
        evaluate_filter,
        filter_from_dict,
        filter_from_json,
        filter_to_dict,
        filter_to_json,
        validate_filter,
    )
    from .form_linker import DataFormBinder
    from .frozen_grouping import FrozenColumnTableView, GroupedDataModel
    from .mock_source import MockPagedDataSource, default_file_filter_schema
    from .paged_adapter import PagedDataGridModel, PagedDataSourceController
    from .property_inspector import MIXED_PLACEHOLDER, PropertyInspector
    from .remote_selector import (
        Deterministic100kRemoteOptionSource,
        RemoteMultiSelector,
        RemoteOption,
        RemoteOptionPage,
        RemoteOptionSource,
        RemoteSearchSelector,
        RemoteSingleSelector,
    )
    from .tree_grid import FluentTreeGrid, LazyTreeGridModel, TreeGridNode
    from .virtual_list import VirtualListModel, VirtualListView
    from .workflow_guard import (
        AsyncPagedWindowCache,
        RequestEpochGuard,
        RequestToken,
        SubmissionLock,
    )

_LAZY_EXPORTS = _lazy.build_lazy_map(
    {
        ".async_wizard": (
            "AsyncFormWizard",
            "WizardDraftSnapshot",
            "WizardStepSpec",
            "WizardValidationResult",
        ),
        ".contracts": (
            "AsyncValidationRequest",
            "AsyncValidationResult",
            "DataEditEntry",
            "DataEditHistory",
            "DataSourceQuery",
            "DataSourceResponse",
            "DirtyCloseChoice",
            "HiddenFieldPolicy",
            "MutationRequest",
            "MutationResult",
            "PagedDataSource",
            "SelectionSnapshot",
            "SortDirection",
        ),
        ".filter_builder": (
            "FilterBuilder",
            "FilterCondition",
            "FilterFieldSpec",
            "FilterFieldType",
            "FilterGroup",
            "FilterOperator",
            "evaluate_filter",
            "filter_from_dict",
            "filter_from_json",
            "filter_to_dict",
            "filter_to_json",
            "validate_filter",
        ),
        ".form_linker": ("DataFormBinder",),
        ".frozen_grouping": ("FrozenColumnTableView", "GroupedDataModel"),
        ".mock_source": ("MockPagedDataSource", "default_file_filter_schema"),
        ".paged_adapter": ("PagedDataGridModel", "PagedDataSourceController"),
        ".property_inspector": ("MIXED_PLACEHOLDER", "PropertyInspector"),
        ".remote_selector": (
            "Deterministic100kRemoteOptionSource",
            "RemoteMultiSelector",
            "RemoteOption",
            "RemoteOptionPage",
            "RemoteOptionSource",
            "RemoteSearchSelector",
            "RemoteSingleSelector",
        ),
        ".tree_grid": ("FluentTreeGrid", "LazyTreeGridModel", "TreeGridNode"),
        ".virtual_list": ("VirtualListModel", "VirtualListView"),
        ".workflow_guard": (
            "AsyncPagedWindowCache",
            "RequestEpochGuard",
            "RequestToken",
            "SubmissionLock",
        ),
    }
)

__all__ = sorted(_LAZY_EXPORTS)


def __getattr__(name: str):
    return _lazy.resolve_lazy(__name__, globals(), _LAZY_EXPORTS, name)


def __dir__() -> list:
    return _lazy.lazy_dir(globals(), _LAZY_EXPORTS)
