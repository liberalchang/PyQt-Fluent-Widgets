# coding:utf-8
"""FluentTreeGrid: multi-column tree grid with lazy on-demand child loading."""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QVBoxLayout, QWidget

from ..widgets.button import PushButton
from ..widgets.line_edit import SearchLineEdit
from ..widgets.tree_view import TreeView
from ...common.icon import FluentIcon as FIF


NodeLoaderFn = Callable[[Any, Callable[[Sequence["TreeGridNode"]], None]], None]


@dataclass
class TreeGridNode:
    """Node descriptor for LazyTreeGridModel."""

    nodeId: Any
    data: Dict[str, Any] = field(default_factory=dict)
    hasChildren: bool = False
    children: List["TreeGridNode"] = field(default_factory=list)
    _loaded: bool = False
    _loading: bool = False
    _parent: Optional["TreeGridNode"] = field(default=None, repr=False, compare=False)
    _rowInParent: int = field(default=0, repr=False, compare=False)

    def __post_init__(self):
        if self.children:
            self._loaded = True
            self.hasChildren = True
            for i, ch in enumerate(self.children):
                ch._parent = self
                ch._rowInParent = i


class LazyTreeGridModel(QAbstractItemModel):
    """QAbstractItemModel supporting on-demand async/sync child expansion."""

    childrenLoaded = Signal(object, int)  # nodeId, child_count
    loadRequested = Signal(object)  # nodeId

    def __init__(
        self,
        columns: Sequence[Tuple[str, str]],
        roots: Optional[Sequence[TreeGridNode]] = None,
        *,
        loader: Optional[NodeLoaderFn] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._columns: List[Tuple[str, str]] = [(str(k), str(t)) for k, t in columns]
        self._loader = loader
        self._root = TreeGridNode(nodeId="__root__", hasChildren=True)
        self._root._loaded = True
        self._nodesById: Dict[Any, TreeGridNode] = {}
        self._disposed = False
        self.loadCount = 0

        if roots:
            self.setRoots(roots)

    def setLoader(self, loader: Optional[NodeLoaderFn]):
        self._loader = loader

    def setRoots(self, roots: Sequence[TreeGridNode]):
        self.beginResetModel()
        self._root.children = []
        self._nodesById.clear()
        for i, node in enumerate(roots):
            node._parent = self._root
            node._rowInParent = i
            self._root.children.append(node)
            self._index_subtree(node)
        self._root.hasChildren = bool(self._root.children)
        self._root._loaded = True
        self.endResetModel()

    def _index_subtree(self, node: TreeGridNode):
        self._nodesById[node.nodeId] = node
        for i, ch in enumerate(node.children):
            ch._parent = node
            ch._rowInParent = i
            self._index_subtree(ch)

    def nodeById(self, nodeId: Any) -> Optional[TreeGridNode]:
        return self._nodesById.get(nodeId)

    def nodeFromIndex(self, index: QModelIndex) -> TreeGridNode:
        if index.isValid():
            ptr = index.internalPointer()
            if isinstance(ptr, TreeGridNode):
                return ptr
        return self._root

    def indexForNodeId(self, nodeId: Any, column: int = 0) -> QModelIndex:
        node = self._nodesById.get(nodeId)
        if node is None or node._parent is None:
            return QModelIndex()
        return self.createIndex(node._rowInParent, column, node)

    def index(self, row: int, column: int, parent: QModelIndex = QModelIndex()) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        parent_node = self.nodeFromIndex(parent)
        if 0 <= row < len(parent_node.children):
            return self.createIndex(row, column, parent_node.children[row])
        return QModelIndex()

    def parent(self, index: QModelIndex) -> QModelIndex:
        if not index.isValid():
            return QModelIndex()
        node = self.nodeFromIndex(index)
        p = node._parent
        if p is None or p is self._root:
            return QModelIndex()
        return self.createIndex(p._rowInParent, 0, p)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.column() > 0:
            return 0
        node = self.nodeFromIndex(parent)
        return len(node.children)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._columns)

    def hasChildren(self, parent: QModelIndex = QModelIndex()) -> bool:
        if parent.column() > 0:
            return False
        node = self.nodeFromIndex(parent)
        if node is self._root:
            return bool(node.children)
        if node.children:
            return True
        return bool(node.hasChildren and not node._loaded)

    def canFetchMore(self, parent: QModelIndex) -> bool:
        if not parent.isValid():
            return False
        node = self.nodeFromIndex(parent)
        return bool(
            self._loader is not None
            and node.hasChildren
            and not node._loaded
            and not node._loading
        )

    def fetchMore(self, parent: QModelIndex):
        if not self.canFetchMore(parent):
            return
        node = self.nodeFromIndex(parent)
        node._loading = True
        self.loadCount += 1
        self.loadRequested.emit(node.nodeId)
        target_id = node.nodeId

        def _on_loaded(children: Sequence[TreeGridNode]):
            if self._disposed:
                return
            current = self._nodesById.get(target_id)
            if current is None:
                return
            current._loading = False
            current._loaded = True
            items = list(children)
            if not items:
                current.hasChildren = False
                idx0 = self.indexForNodeId(target_id, 0)
                if idx0.isValid():
                    self.dataChanged.emit(idx0, idx0)
                self.childrenLoaded.emit(target_id, 0)
                return
            p_idx = self.indexForNodeId(target_id, 0)
            start = len(current.children)
            end = start + len(items) - 1
            self.beginInsertRows(p_idx, start, end)
            for offset, ch in enumerate(items):
                ch._parent = current
                ch._rowInParent = start + offset
                current.children.append(ch)
                self._index_subtree(ch)
            current.hasChildren = True
            self.endInsertRows()
            self.childrenLoaded.emit(target_id, len(items))

        self._loader(target_id, _on_loaded)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        node = self.nodeFromIndex(index)
        if not (0 <= index.column() < len(self._columns)):
            return None
        key, _title = self._columns[index.column()]
        if role == Qt.DisplayRole:
            val = node.data.get(key)
            if index.column() == 0 and node._loading:
                return f"{val or ''}（加载中…）"
            return "" if val is None else str(val)
        if role == Qt.UserRole:
            return node.nodeId
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            if 0 <= section < len(self._columns):
                return self._columns[section][1]
        return None

    def dispose(self):
        self._disposed = True


class FluentTreeGrid(QWidget):
    """Multi-column tree grid widget with on-demand expansion and stable node IDs."""

    nodeExpanded = Signal(object)
    nodeCollapsed = Signal(object)
    nodeDoubleClicked = Signal(object)
    selectionChanged = Signal(object)  # nodeId or None

    def __init__(
        self,
        columns: Sequence[Tuple[str, str]],
        roots: Optional[Sequence[TreeGridNode]] = None,
        *,
        loader: Optional[NodeLoaderFn] = None,
        showToolbar: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._model = LazyTreeGridModel(columns, roots=roots, loader=loader, parent=self)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self._toolbar = QWidget(self)
        tb = QHBoxLayout(self._toolbar)
        tb.setContentsMargins(0, 0, 0, 0)
        tb.setSpacing(6)
        self._searchEdit = SearchLineEdit(self._toolbar)
        self._searchEdit.setPlaceholderText("定位节点…")
        self._searchEdit.returnPressed.connect(self._onSearchSubmitted)
        tb.addWidget(self._searchEdit, 1)

        self._expandBtn = PushButton("全部展开", self._toolbar, FIF.DOWN)
        self._expandBtn.clicked.connect(lambda: self._tree.expandAll())
        tb.addWidget(self._expandBtn)

        self._collapseBtn = PushButton("全部折叠", self._toolbar, FIF.UP)
        self._collapseBtn.clicked.connect(lambda: self._tree.collapseAll())
        tb.addWidget(self._collapseBtn)
        self._toolbar.setVisible(bool(showToolbar))
        root.addWidget(self._toolbar)

        self._tree = TreeView(self)
        self._tree.setModel(self._model)
        self._tree.setUniformRowHeights(True)
        self._tree.header().setStretchLastSection(True)
        self._tree.header().setSectionResizeMode(QHeaderView.Interactive)
        self._tree.expanded.connect(self._onExpanded)
        self._tree.collapsed.connect(self._onCollapsed)
        self._tree.doubleClicked.connect(self._onDoubleClicked)
        sel = self._tree.selectionModel()
        if sel is not None:
            sel.currentChanged.connect(self._onCurrentChanged)
        root.addWidget(self._tree, 1)

    def view(self) -> TreeView:
        return self._tree

    def model(self) -> LazyTreeGridModel:
        return self._model

    def expandNodeById(self, nodeId: Any) -> bool:
        idx = self._model.indexForNodeId(nodeId, 0)
        if not idx.isValid():
            return False
        if self._model.canFetchMore(idx):
            self._model.fetchMore(idx)
        self._tree.expand(idx)
        return True

    def collapseNodeById(self, nodeId: Any) -> bool:
        idx = self._model.indexForNodeId(nodeId, 0)
        if not idx.isValid():
            return False
        self._tree.collapse(idx)
        return True

    def selectNodeById(self, nodeId: Any) -> bool:
        idx = self._model.indexForNodeId(nodeId, 0)
        if not idx.isValid():
            return False
        self._tree.setCurrentIndex(idx)
        self._tree.scrollTo(idx)
        return True

    def currentNodeId(self) -> Any:
        idx = self._tree.currentIndex()
        return self._model.data(idx, Qt.UserRole) if idx.isValid() else None

    def _onSearchSubmitted(self):
        needle = self._searchEdit.text().strip().lower()
        if not needle:
            return
        for nid, node in self._model._nodesById.items():
            hay = " ".join(str(v) for v in node.data.values()).lower()
            if needle in hay:
                self.selectNodeById(nid)
                return

    def _onExpanded(self, index: QModelIndex):
        if self._model.canFetchMore(index):
            self._model.fetchMore(index)
        self.nodeExpanded.emit(self._model.data(index, Qt.UserRole))

    def _onCollapsed(self, index: QModelIndex):
        self.nodeCollapsed.emit(self._model.data(index, Qt.UserRole))

    def _onDoubleClicked(self, index: QModelIndex):
        self.nodeDoubleClicked.emit(self._model.data(index, Qt.UserRole))

    def _onCurrentChanged(self, current: QModelIndex, _prev: QModelIndex):
        nid = self._model.data(current, Qt.UserRole) if current.isValid() else None
        self.selectionChanged.emit(nid)

    def dispose(self):
        self._model.dispose()
