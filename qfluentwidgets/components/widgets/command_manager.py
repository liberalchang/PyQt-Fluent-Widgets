# coding:utf-8
"""Unified command manager backed by real QAction / Action instances."""
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union
import weakref

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import QMenu, QWidget

from ...common.icon import Action, FluentIconBase
from ._m3_utils import isQtValid


_UNSET = object()


def _normalizeText(text: str) -> str:
    return (text or "").strip()


def _cleanActionText(text: str) -> str:
    """Remove Qt mnemonic '&' markers while preserving literal '&&'."""
    if not text:
        return ""
    return text.replace("&&", "\0").replace("&", "").replace("\0", "&").strip()


def _normalizeKeywords(keywords: Optional[Iterable[str]]) -> Tuple[str, ...]:
    if not keywords:
        return ()
    if isinstance(keywords, str):
        return tuple(k.strip() for k in keywords.split(",") if k.strip())
    result: List[str] = []
    seen: Set[str] = set()
    for kw in keywords:
        val = str(kw).strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            result.append(val)
    return tuple(result)


def _normalizeShortcutList(action: QAction) -> Tuple[str, ...]:
    if not isQtValid(action):
        return ()
    seqs: List[str] = []
    seen: Set[str] = set()
    for seq in action.shortcuts():
        if seq.isEmpty():
            continue
        key = seq.toString(QKeySequence.PortableText)
        if key and key not in seen:
            seen.add(key)
            seqs.append(key)
    primary = action.shortcut()
    if not primary.isEmpty():
        key = primary.toString(QKeySequence.PortableText)
        if key and key not in seen:
            seqs.insert(0, key)
    return tuple(seqs)


def formatShortcutText(action: QAction) -> str:
    """Return user-facing shortcut text for an action."""
    if not isQtValid(action):
        return ""
    seq = action.shortcut()
    if seq.isEmpty():
        return ""
    return seq.toString(QKeySequence.NativeText)


def formatActionToolTip(action: QAction) -> str:
    """Format tooltip including live native shortcut text when present."""
    if not isQtValid(action):
        return ""
    base = action.toolTip() or _cleanActionText(action.text())
    shortcut_text = formatShortcutText(action)
    if not shortcut_text:
        return base
    if not base:
        return shortcut_text
    if f"({shortcut_text})" in base or f"（{shortcut_text}）" in base or base.endswith(shortcut_text):
        return base
    return f"{base} ({shortcut_text})"


@dataclass
class CommandRegistration:
    """Metadata attached to a real QAction registered in CommandManager."""

    id: str
    keywords: Tuple[str, ...] = ()
    group: str = ""
    priority: int = 0
    pinned: bool = False
    description: str = ""
    order: int = 0
    ownsAction: bool = False
    _actionRef: Optional[weakref.ref] = field(default=None, repr=False, compare=False)
    _actionStrong: Optional[QAction] = field(default=None, repr=False, compare=False)
    _actionObjId: int = field(default=0, repr=False, compare=False)

    def action(self) -> Optional[QAction]:
        act = self._actionStrong
        if act is not None:
            return act if isQtValid(act) else None
        if self._actionRef is not None:
            act = self._actionRef()
            return act if isQtValid(act) else None
        return None

    def text(self) -> str:
        act = self.action()
        return _cleanActionText(act.text()) if act is not None else ""

    def rawText(self) -> str:
        act = self.action()
        return act.text() if act is not None else ""

    def shortcutText(self) -> str:
        act = self.action()
        return formatShortcutText(act) if act is not None else ""

    def isEnabled(self) -> bool:
        act = self.action()
        return bool(act.isEnabled()) if act is not None else False

    def isVisible(self) -> bool:
        act = self.action()
        return bool(act.isVisible()) if act is not None else False

    def isCheckable(self) -> bool:
        act = self.action()
        return bool(act.isCheckable()) if act is not None else False

    def isChecked(self) -> bool:
        act = self.action()
        return bool(act.isChecked()) if act is not None else False


class _ActionBindingEntry:
    """Tracks signal connections and host bindings for one registered command."""

    def __init__(self, registration: CommandRegistration):
        self.registration = registration
        self.actionConnections: List[Tuple[str, object]] = []
        self.handler: Optional[Callable] = None
        self.handlerConnection: Optional[object] = None
        self.boundHosts: List[Tuple[str, weakref.ref, int]] = []  # (kind, host_ref, host_obj_id)


def _disconnectSignal(obj: QObject, sig_name: str, slot):
    if obj is None or slot is None or not isQtValid(obj):
        return
    sig = getattr(obj, sig_name, None)
    if sig is None:
        return
    try:
        sig.disconnect(slot)
    except (RuntimeError, TypeError):
        pass


def _isCommandBarLike(obj) -> bool:
    return (
        hasattr(obj, "addAction")
        and hasattr(obj, "removeAction")
        and hasattr(obj, "commandButtons")
    )


def _isCommandBarViewLike(obj) -> bool:
    bar = getattr(obj, "bar", None)
    return bar is not None and _isCommandBarLike(bar)


def _widgetWindow(widget: QWidget) -> Optional[QWidget]:
    if not isQtValid(widget) or not isinstance(widget, QWidget):
        return None
    try:
        return widget.window()
    except RuntimeError:
        return None


def _isSameOrAncestorWidget(ancestor: QWidget, child: QWidget) -> bool:
    if not (isQtValid(ancestor) and isQtValid(child)):
        return False
    if ancestor is child:
        return True
    try:
        return ancestor.isAncestorOf(child)
    except RuntimeError:
        return False


def _cleanupManagerConnections(
    entries: Dict[str, _ActionBindingEntry],
    host_records: Dict[int, tuple],
    host_added: Dict[int, Set[str]],
    host_commands: Dict[int, Set[str]],
    host_hidden: Dict[int, Set[str]],
):
    for cid, entry in list(entries.items()):
        act = entry.registration.action()
        if act is not None and isQtValid(act):
            for kind, host_ref, host_id in list(entry.boundHosts):
                if cid not in host_added.get(host_id, set()):
                    continue
                host = host_ref()
                if host is None or not isQtValid(host):
                    continue
                try:
                    if kind == "bar":
                        bar = host.bar if _isCommandBarViewLike(host) else host
                        if bar is not None and isQtValid(bar):
                            if hasattr(bar, "removeHiddenAction"):
                                bar.removeHiddenAction(act)
                            bar.removeAction(act)
                    else:
                        host.removeAction(act)
                except RuntimeError:
                    pass
            for sig_name, slot in entry.actionConnections:
                _disconnectSignal(act, sig_name, slot)
            if entry.handlerConnection is not None:
                _disconnectSignal(act, "triggered", entry.handlerConnection)
        entry.actionConnections.clear()
        entry.handlerConnection = None
        entry.handler = None
        entry.boundHosts.clear()
    entries.clear()

    for _host_id, (host_ref, _kind, destroyed_slot) in list(host_records.items()):
        host = host_ref()
        if host is not None and isQtValid(host):
            _disconnectSignal(host, "destroyed", destroyed_slot)
    host_records.clear()
    host_added.clear()
    host_commands.clear()
    host_hidden.clear()


class CommandManager(QObject):
    """Central registry coordinating shared real QAction instances across UI surfaces.

    A single QAction (or qfluentwidgets.Action) registered under a stable string id
    can be bound simultaneously to menus, CommandBars, CommandPalette, and host widgets
    for native shortcuts without duplicating actions or double-executing handlers.
    """

    commandRegistered = Signal(str)
    commandUnregistered = Signal(str)
    commandUpdated = Signal(str)
    commandExecuted = Signal(str)
    shortcutConflict = Signal(str, str, str)  # (commandId, existingCommandId, shortcutText)
    recentChanged = Signal(list)
    commandsChanged = Signal()

    def __init__(
        self,
        parent: Optional[QObject] = None,
        *,
        maxRecent: int = 10,
        strictShortcutConflicts: bool = False,
    ):
        super().__init__(parent)
        self._entries: Dict[str, _ActionBindingEntry] = {}
        self._actionToId: Dict[int, str] = {}
        self._recent: List[str] = []
        self._maxRecent = max(0, int(maxRecent))
        self._strictShortcutConflicts = bool(strictShortcutConflicts)
        self._orderCounter = 0
        self._hostRecords: Dict[int, Tuple[weakref.ref, str, object]] = {}
        self._hostCommands: Dict[int, Set[str]] = {}
        self._hostAddedCommands: Dict[int, Set[str]] = {}
        self._hostHiddenCommands: Dict[int, Set[str]] = {}

        entries = self._entries
        host_records = self._hostRecords
        host_added = self._hostAddedCommands
        host_commands = self._hostCommands
        host_hidden = self._hostHiddenCommands
        self.destroyed.connect(
            lambda _obj=None, e=entries, h=host_records, ha=host_added, hc=host_commands, hh=host_hidden: (
                _cleanupManagerConnections(e, h, ha, hc, hh)
            )
        )

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    def maxRecent(self) -> int:
        return self._maxRecent

    def setMaxRecent(self, maxRecent: int):
        new_max = max(0, int(maxRecent))
        if new_max == self._maxRecent:
            return
        self._maxRecent = new_max
        if len(self._recent) > new_max:
            self._recent = self._recent[:new_max]
            self.recentChanged.emit(list(self._recent))

    def strictShortcutConflicts(self) -> bool:
        return self._strictShortcutConflicts

    def setStrictShortcutConflicts(self, strict: bool):
        self._strictShortcutConflicts = bool(strict)

    # ------------------------------------------------------------------
    # Registration & lifecycle
    # ------------------------------------------------------------------
    def register(
        self,
        commandId: str,
        action: Optional[QAction] = None,
        *,
        text: Optional[str] = None,
        icon: Optional[Union[QIcon, FluentIconBase, str]] = None,
        shortcut: Optional[Union[QKeySequence, str, Sequence[Union[QKeySequence, str]]]] = None,
        shortcutContext: Optional[Qt.ShortcutContext] = None,
        toolTip: Optional[str] = None,
        description: str = "",
        keywords: Optional[Iterable[str]] = None,
        group: str = "",
        priority: int = 0,
        pinned: bool = False,
        checkable: Optional[bool] = None,
        checked: Optional[bool] = None,
        enabled: Optional[bool] = None,
        visible: Optional[bool] = None,
        handler: Optional[Callable] = None,
        parent: Optional[QObject] = None,
        replace: bool = False,
    ) -> QAction:
        """Register a real QAction (or create one) under a stable command id."""
        cid = _normalizeText(commandId)
        if not cid:
            raise ValueError("commandId must be a non-empty string.")

        is_replacing = cid in self._entries
        if is_replacing and not replace:
            raise ValueError(f"Command id {cid!r} is already registered.")

        # Validate caller-supplied action BEFORE mutating existing entry or creating any child QAction.
        if action is not None:
            if not isinstance(action, QAction) or not isQtValid(action):
                raise TypeError(f"Expected a valid QAction, got {type(action).__name__}.")
            existing_id = self._actionToId.get(id(action))
            if existing_id is not None and existing_id != cid:
                raise ValueError(
                    f"QAction is already registered under command id {existing_id!r}."
                )
            owns_action = False
            act = action
            candidate_seqs = self._computeCandidateShortcuts(act, shortcut)
            candidate_ctx = shortcutContext if shortcutContext is not None else act.shortcutContext()
        else:
            owns_action = parent is None
            act = None
            candidate_seqs = self._computeCandidateShortcuts(None, shortcut)
            candidate_ctx = shortcutContext if shortcutContext is not None else Qt.WindowShortcut

        # Snapshot host placements of the command being replaced so conflict detection checks the real targets.
        preserved_hosts = self._snapshotHostPlacements(cid) if is_replacing else []
        preserved_host_ids = tuple(hid for hid, _kind, _host_ref, _hidden, _added in preserved_hosts)

        # Pre-check strict shortcut conflicts BEFORE unregistering old entry or mutating any action.
        conflicts = self._detectConflictsForSpec(
            cid,
            candidate_seqs,
            candidate_ctx,
            extra_host_ids=preserved_host_ids,
            ignore_command_id=cid if is_replacing else None,
        )
        if conflicts and self._strictShortcutConflicts:
            _other_id, seq_text = conflicts[0]
            raise ValueError(
                f"Shortcut {seq_text!r} for command {cid!r} conflicts with {_other_id!r}."
            )

        # All validation passed; now commit replacement/registration atomically.
        reusing_same_action = False
        if is_replacing:
            old_entry = self._entries[cid]
            reusing_same_action = (act is not None and act is old_entry.registration.action())
            if reusing_same_action:
                # Preserve existing ownership so a manager-owned QAction is never deleteLater'd on self-replace.
                owns_action = old_entry.registration.ownsAction
            self.unregister(cid, _deleteOwned=not reusing_same_action)

        if act is None:
            act_parent = parent if parent is not None else self
            act = Action(act_parent)

        # Respect existing action properties unless caller explicitly supplied overrides.
        if text is not None:
            act.setText(text)
        if icon is not None:
            if isinstance(icon, FluentIconBase):
                if isinstance(act, Action):
                    act.setIcon(icon)
                else:
                    act.setIcon(icon.icon())
            elif isinstance(icon, str):
                act.setIcon(QIcon(icon))
            else:
                act.setIcon(icon)
        if shortcut is not None:
            if isinstance(shortcut, (list, tuple)):
                act.setShortcuts([QKeySequence(s) for s in shortcut])
            else:
                act.setShortcut(QKeySequence(shortcut))
        if shortcutContext is not None:
            act.setShortcutContext(shortcutContext)
        if toolTip is not None:
            act.setToolTip(toolTip)
        if checkable is not None:
            act.setCheckable(bool(checkable))
        if checked is not None:
            act.setChecked(bool(checked))
        if enabled is not None:
            act.setEnabled(bool(enabled))
        if visible is not None:
            act.setVisible(bool(visible))

        self._orderCounter += 1
        act_obj_id = id(act)
        reg = CommandRegistration(
            id=cid,
            keywords=_normalizeKeywords(keywords),
            group=str(group or ""),
            priority=int(priority),
            pinned=bool(pinned),
            description=str(description or ""),
            order=self._orderCounter,
            ownsAction=owns_action,
            _actionRef=weakref.ref(act) if not owns_action else None,
            _actionStrong=act if owns_action else None,
            _actionObjId=act_obj_id,
        )

        entry = _ActionBindingEntry(reg)
        self._connectActionSignals(entry, act, handler)

        self._entries[cid] = entry
        self._actionToId[act_obj_id] = cid

        # Re-apply host bindings when replace=True (works even when this command was the sole binding on a host).
        for _host_id, kind, host_ref, is_hidden, was_added in preserved_hosts:
            host = host_ref()
            if host is None or not isQtValid(host):
                continue
            if kind == "menu":
                self._attachToMenu(host, cid, force_owned=was_added)
            elif kind == "bar":
                self._attachToCommandBar(host, cid, hidden=is_hidden, force_owned=was_added)
            elif kind == "widget":
                self._attachToWidget(host, cid, force_owned=was_added)

        for other_id, seq_text in conflicts:
            self.shortcutConflict.emit(cid, other_id, seq_text)

        self.commandRegistered.emit(cid)
        self.commandsChanged.emit()
        return act

    def registerAction(self, commandId: str, action: QAction, **kwargs) -> QAction:
        """Convenience alias for registering an existing QAction / Action."""
        return self.register(commandId, action, **kwargs)

    def _connectActionSignals(
        self,
        entry: _ActionBindingEntry,
        action: QAction,
        handler: Optional[Callable],
    ):
        cid = entry.registration.id
        mgr_ref = weakref.ref(self)

        def _on_triggered(checked: bool = False):
            mgr = mgr_ref()
            if mgr is None or not isQtValid(mgr):
                return
            if entry.handler is not None:
                entry.handler() if not _acceptsArgument(entry.handler) else entry.handler(checked)
            mgr._recordExecution(cid)

        def _on_changed():
            mgr = mgr_ref()
            if mgr is None or not isQtValid(mgr):
                return
            mgr._onActionChanged(cid)

        def _on_toggled(_checked: bool = False):
            mgr = mgr_ref()
            if mgr is None or not isQtValid(mgr):
                return
            mgr.commandUpdated.emit(cid)

        def _on_destroyed(_obj=None):
            mgr = mgr_ref()
            if mgr is None or not isQtValid(mgr):
                return
            mgr._onActionDestroyed(cid, entry.registration._actionObjId)

        entry.handler = handler
        entry.handlerConnection = _on_triggered
        action.triggered.connect(_on_triggered)
        action.changed.connect(_on_changed)
        action.toggled.connect(_on_toggled)
        action.destroyed.connect(_on_destroyed)
        entry.actionConnections = [
            ("changed", _on_changed),
            ("toggled", _on_toggled),
            ("destroyed", _on_destroyed),
        ]

    def _onActionChanged(self, commandId: str):
        entry = self._entries.get(commandId)
        if entry is None:
            return
        act = entry.registration.action()
        if act is not None:
            for other_id, seq_text in self._detectConflictsForAction(commandId, act):
                self.shortcutConflict.emit(commandId, other_id, seq_text)
        self.commandUpdated.emit(commandId)

    def _computeCandidateShortcuts(self, action: Optional[QAction], shortcut_override) -> Tuple[str, ...]:
        if shortcut_override is not None:
            raw = shortcut_override if isinstance(shortcut_override, (list, tuple)) else (shortcut_override,)
            seqs: List[str] = []
            seen: Set[str] = set()
            for s in raw:
                qseq = QKeySequence(s)
                if qseq.isEmpty():
                    continue
                key = qseq.toString(QKeySequence.PortableText)
                if key and key not in seen:
                    seen.add(key)
                    seqs.append(key)
            return tuple(seqs)
        if action is not None:
            return _normalizeShortcutList(action)
        return ()

    def _onActionDestroyed(self, commandId: str, actionObjId: int):
        entry = self._entries.pop(commandId, None)
        if entry is None:
            return
        if self._actionToId.get(actionObjId) == commandId:
            self._actionToId.pop(actionObjId, None)
        for _kind, _host_ref, host_id in list(entry.boundHosts):
            self._removeHostBindingRecord(host_id, commandId)
        entry.boundHosts.clear()
        entry.actionConnections.clear()
        entry.handlerConnection = None
        entry.handler = None
        if commandId in self._recent:
            self._recent = [cid for cid in self._recent if cid != commandId]
            self.recentChanged.emit(list(self._recent))
        self.commandUnregistered.emit(commandId)
        self.commandsChanged.emit()

    def _snapshotHostPlacements(self, commandId: str) -> List[Tuple[int, str, weakref.ref, bool, bool]]:
        entry = self._entries.get(commandId)
        if entry is None:
            return []
        result: List[Tuple[int, str, weakref.ref, bool, bool]] = []
        for kind, host_ref, host_id in entry.boundHosts:
            host = host_ref()
            if host is None or not isQtValid(host):
                continue
            hidden = commandId in self._hostHiddenCommands.get(host_id, set())
            was_added = commandId in self._hostAddedCommands.get(host_id, set())
            result.append((host_id, kind, host_ref, hidden, was_added))
        return result

    def unregister(self, commandId: str, *, _deleteOwned: bool = True) -> bool:
        """Unregister a command, disconnect manager slots, and detach only manager-added host bindings."""
        entry = self._entries.pop(commandId, None)
        if entry is None:
            return False

        reg = entry.registration
        act = reg.action()
        if self._actionToId.get(reg._actionObjId) == commandId:
            self._actionToId.pop(reg._actionObjId, None)

        # Detach from all hosts where this manager actually added the action.
        for kind, host_ref, host_id in list(entry.boundHosts):
            host = host_ref()
            was_added = commandId in self._hostAddedCommands.get(host_id, set())
            self._removeHostBindingRecord(host_id, commandId)
            if not was_added:
                continue
            if host is None or not isQtValid(host) or act is None or not isQtValid(act):
                continue
            self._removeActionFromHost(host, kind, act)
        entry.boundHosts.clear()

        if act is not None and isQtValid(act):
            for sig_name, slot in entry.actionConnections:
                _disconnectSignal(act, sig_name, slot)
            if entry.handlerConnection is not None:
                _disconnectSignal(act, "triggered", entry.handlerConnection)
        entry.actionConnections.clear()
        entry.handlerConnection = None
        entry.handler = None

        if commandId in self._recent:
            self._recent = [cid for cid in self._recent if cid != commandId]
            self.recentChanged.emit(list(self._recent))

        if _deleteOwned and reg.ownsAction and act is not None and isQtValid(act):
            act.deleteLater()
        reg._actionStrong = None

        self.commandUnregistered.emit(commandId)
        self.commandsChanged.emit()
        return True

    def clear(self):
        """Unregister all commands safely."""
        for cid in list(self._entries.keys()):
            self.unregister(cid)

    def updateCommand(
        self,
        commandId: str,
        *,
        keywords=_UNSET,
        group=_UNSET,
        priority=_UNSET,
        pinned=_UNSET,
        description=_UNSET,
    ) -> bool:
        """Update command metadata and sync bound CommandBars."""
        entry = self._entries.get(commandId)
        if entry is None:
            return False
        reg = entry.registration
        changed = False
        if keywords is not _UNSET:
            val = _normalizeKeywords(keywords)
            if val != reg.keywords:
                reg.keywords = val
                changed = True
        if group is not _UNSET:
            val = str(group or "")
            if val != reg.group:
                reg.group = val
                changed = True
        if priority is not _UNSET:
            val = int(priority)
            if val != reg.priority:
                reg.priority = val
                changed = True
        if pinned is not _UNSET:
            val = bool(pinned)
            if val != reg.pinned:
                reg.pinned = val
                changed = True
        if description is not _UNSET:
            val = str(description or "")
            if val != reg.description:
                reg.description = val
                changed = True

        if changed:
            act = reg.action()
            if act is not None:
                for kind, host_ref, _host_id in list(entry.boundHosts):
                    if kind != "bar":
                        continue
                    host = host_ref()
                    bar = host.bar if _isCommandBarViewLike(host) else host
                    if bar is not None and isQtValid(bar) and hasattr(bar, "setActionMetadata"):
                        bar.setActionMetadata(
                            act,
                            priority=reg.priority,
                            pinned=reg.pinned,
                            group=reg.group,
                        )
            self.commandUpdated.emit(commandId)
            self.commandsChanged.emit()
        return changed

    # ------------------------------------------------------------------
    # Query & execution
    # ------------------------------------------------------------------
    def hasCommand(self, commandId: str) -> bool:
        entry = self._entries.get(commandId)
        return entry is not None and entry.registration.action() is not None

    def action(self, commandId: str) -> Optional[QAction]:
        entry = self._entries.get(commandId)
        return entry.registration.action() if entry is not None else None

    def registration(self, commandId: str) -> Optional[CommandRegistration]:
        entry = self._entries.get(commandId)
        if entry is None or entry.registration.action() is None:
            return None
        return entry.registration

    def commandIdForAction(self, action: QAction) -> Optional[str]:
        if action is None:
            return None
        cid = self._actionToId.get(id(action))
        if cid is not None and cid in self._entries:
            return cid
        return None

    def commands(
        self,
        *,
        includeHidden: bool = True,
        includeDisabled: bool = True,
        group: Optional[str] = None,
    ) -> List[CommandRegistration]:
        result: List[CommandRegistration] = []
        for entry in self._entries.values():
            reg = entry.registration
            act = reg.action()
            if act is None:
                continue
            if group is not None and reg.group != group:
                continue
            if not includeHidden and not act.isVisible():
                continue
            if not includeDisabled and not act.isEnabled():
                continue
            result.append(reg)
        result.sort(key=lambda r: r.order)
        return result

    def actions(
        self,
        *,
        includeHidden: bool = True,
        includeDisabled: bool = True,
    ) -> List[QAction]:
        out: List[QAction] = []
        for reg in self.commands(includeHidden=includeHidden, includeDisabled=includeDisabled):
            act = reg.action()
            if act is not None:
                out.append(act)
        return out

    def recentCommandIds(self) -> List[str]:
        return [cid for cid in self._recent if self.hasCommand(cid)]

    def recentCommands(
        self,
        limit: Optional[int] = None,
        *,
        includeHidden: bool = False,
        includeDisabled: bool = True,
    ) -> List[CommandRegistration]:
        out: List[CommandRegistration] = []
        for cid in self._recent:
            reg = self.registration(cid)
            if reg is None:
                continue
            if not includeHidden and not reg.isVisible():
                continue
            if not includeDisabled and not reg.isEnabled():
                continue
            out.append(reg)
            if limit is not None and len(out) >= limit:
                break
        return out

    def clearRecent(self):
        if not self._recent:
            return
        self._recent.clear()
        self.recentChanged.emit([])

    def execute(self, commandId: str) -> bool:
        """Execute a registered command by triggering its real QAction once."""
        act = self.action(commandId)
        if act is None or not act.isEnabled() or not act.isVisible():
            return False
        act.trigger()
        return True

    def _recordExecution(self, commandId: str):
        if commandId not in self._entries:
            return
        if self._maxRecent > 0:
            new_recent = [commandId] + [cid for cid in self._recent if cid != commandId]
            new_recent = new_recent[: self._maxRecent]
            if new_recent != self._recent:
                self._recent = new_recent
                self.recentChanged.emit(list(self._recent))
        self.commandExecuted.emit(commandId)

    # ------------------------------------------------------------------
    # Shortcut conflict detection (respects QAction shortcut scopes)
    # ------------------------------------------------------------------
    def _effectiveHostsFor(self, commandId: str, extra_host_ids: Sequence[int] = ()) -> List[QWidget]:
        hosts: List[QWidget] = []
        seen: Set[int] = set()
        entry = self._entries.get(commandId)
        if entry is not None:
            for kind, host_ref, host_id in entry.boundHosts:
                if kind == "menu":
                    continue
                host = host_ref()
                if host is not None and isQtValid(host) and isinstance(host, QWidget) and host_id not in seen:
                    seen.add(host_id)
                    hosts.append(host)
        for hid in extra_host_ids:
            record = self._hostRecords.get(hid)
            if record is not None and record[1] != "menu":
                host = record[0]()
                if host is not None and isQtValid(host) and isinstance(host, QWidget) and hid not in seen:
                    seen.add(hid)
                    hosts.append(host)
        return hosts

    def _scopesMayConflict(
        self,
        ctxA: Qt.ShortcutContext,
        hostsA: List[QWidget],
        ctxB: Qt.ShortcutContext,
        hostsB: List[QWidget],
    ) -> bool:
        if ctxA == Qt.ApplicationShortcut or ctxB == Qt.ApplicationShortcut:
            return True

        # If either command is not yet bound to specific widgets, assume potential conflict.
        if not hostsA or not hostsB:
            return True

        if ctxA == Qt.WindowShortcut or ctxB == Qt.WindowShortcut:
            winsA = {id(_widgetWindow(w)) for w in hostsA if _widgetWindow(w) is not None}
            winsB = {id(_widgetWindow(w)) for w in hostsB if _widgetWindow(w) is not None}
            if not winsA or not winsB:
                return True
            return bool(winsA & winsB)

        # WidgetShortcut / WidgetWithChildrenShortcut: check overlapping widgets/subtrees.
        for wa in hostsA:
            for wb in hostsB:
                if wa is wb:
                    return True
                if ctxA == Qt.WidgetWithChildrenShortcut and _isSameOrAncestorWidget(wa, wb):
                    return True
                if ctxB == Qt.WidgetWithChildrenShortcut and _isSameOrAncestorWidget(wb, wa):
                    return True
        return False

    def _detectConflictsForSpec(
        self,
        commandId: str,
        seqs: Tuple[str, ...],
        shortcutContext: Qt.ShortcutContext,
        extra_host_ids: Sequence[int] = (),
        ignore_command_id: Optional[str] = None,
    ) -> List[Tuple[str, str]]:
        if not seqs:
            return []
        seq_set = set(seqs)
        hosts_self = self._effectiveHostsFor(commandId, extra_host_ids)
        conflicts: List[Tuple[str, str]] = []
        for other_id, other_entry in self._entries.items():
            if other_id == commandId or (ignore_command_id is not None and other_id == ignore_command_id):
                continue
            other_act = other_entry.registration.action()
            if other_act is None:
                continue
            overlap = seq_set & set(_normalizeShortcutList(other_act))
            if not overlap:
                continue
            hosts_other = self._effectiveHostsFor(other_id)
            if self._scopesMayConflict(shortcutContext, hosts_self, other_act.shortcutContext(), hosts_other):
                for key in sorted(overlap):
                    conflicts.append((other_id, QKeySequence(key).toString(QKeySequence.NativeText)))
        return conflicts

    def _detectConflictsForAction(
        self,
        commandId: str,
        action: QAction,
        extra_host_ids: Sequence[int] = (),
    ) -> List[Tuple[str, str]]:
        return self._detectConflictsForSpec(
            commandId,
            _normalizeShortcutList(action),
            action.shortcutContext(),
            extra_host_ids=extra_host_ids,
        )

    def shortcutConflicts(self, commandId: Optional[str] = None) -> List[Tuple[str, str, str]]:
        """Return list of (commandIdA, commandIdB, shortcutText) conflicts."""
        out: List[Tuple[str, str, str]] = []
        seen: Set[Tuple[str, str, str]] = set()
        ids = [commandId] if commandId is not None else list(self._entries.keys())
        for cid in ids:
            entry = self._entries.get(cid)
            if entry is None:
                continue
            act = entry.registration.action()
            if act is None:
                continue
            for other_id, seq_text in self._detectConflictsForAction(cid, act):
                pair = tuple(sorted((cid, other_id))) + (seq_text,)
                if pair not in seen:
                    seen.add(pair)
                    out.append((cid, other_id, seq_text))
        return out

    # ------------------------------------------------------------------
    # Host bindings (idempotent, leak-free)
    # ------------------------------------------------------------------
    def _ensureHostRecord(self, host: QObject, kind: str) -> int:
        host_id = id(host)
        if host_id in self._hostRecords:
            return host_id
        mgr_ref = weakref.ref(self)

        def _on_host_destroyed(_obj=None):
            mgr = mgr_ref()
            if mgr is not None and isQtValid(mgr):
                mgr._onHostDestroyed(host_id)

        host.destroyed.connect(_on_host_destroyed)
        self._hostRecords[host_id] = (weakref.ref(host), kind, _on_host_destroyed)
        self._hostCommands[host_id] = set()
        self._hostAddedCommands[host_id] = set()
        self._hostHiddenCommands[host_id] = set()
        return host_id

    def _onHostDestroyed(self, host_id: int):
        self._hostRecords.pop(host_id, None)
        cids = self._hostCommands.pop(host_id, set())
        self._hostAddedCommands.pop(host_id, set())
        self._hostHiddenCommands.pop(host_id, set())
        for cid in cids:
            entry = self._entries.get(cid)
            if entry is not None:
                entry.boundHosts = [b for b in entry.boundHosts if b[2] != host_id]

    def _pruneHostIfEmpty(self, host_id: int):
        cmds = self._hostCommands.get(host_id)
        if cmds is not None and not cmds:
            self._hostCommands.pop(host_id, None)
            self._hostAddedCommands.pop(host_id, None)
            self._hostHiddenCommands.pop(host_id, None)
            record = self._hostRecords.pop(host_id, None)
            if record is not None:
                host_ref, _kind, destroyed_slot = record
                host = host_ref()
                if host is not None and isQtValid(host):
                    _disconnectSignal(host, "destroyed", destroyed_slot)

    def _recordHostBinding(
        self,
        host: QObject,
        kind: str,
        commandId: str,
        hidden: bool = False,
        addedByManager: bool = False,
    ):
        host_id = self._ensureHostRecord(host, kind)
        self._hostCommands[host_id].add(commandId)
        if addedByManager:
            self._hostAddedCommands[host_id].add(commandId)
        if hidden:
            self._hostHiddenCommands[host_id].add(commandId)
        else:
            self._hostHiddenCommands[host_id].discard(commandId)
        entry = self._entries.get(commandId)
        if entry is not None:
            if not any(b[2] == host_id for b in entry.boundHosts):
                entry.boundHosts.append((kind, weakref.ref(host), host_id))

    def _removeHostBindingRecord(self, host_id: int, commandId: str):
        cmds = self._hostCommands.get(host_id)
        if cmds is not None:
            cmds.discard(commandId)
        added = self._hostAddedCommands.get(host_id)
        if added is not None:
            added.discard(commandId)
        hidden = self._hostHiddenCommands.get(host_id)
        if hidden is not None:
            hidden.discard(commandId)
        entry = self._entries.get(commandId)
        if entry is not None:
            entry.boundHosts = [b for b in entry.boundHosts if b[2] != host_id]
        self._pruneHostIfEmpty(host_id)

    def _removeActionFromHost(self, host: QObject, kind: str, action: QAction):
        if kind == "bar":
            bar = host.bar if _isCommandBarViewLike(host) else host
            if bar is None or not isQtValid(bar):
                return
            if hasattr(bar, "removeHiddenAction"):
                bar.removeHiddenAction(action)
            bar.removeAction(action)
        else:
            host.removeAction(action)

    def _resolveCommandIds(self, commandIds: Optional[Iterable[str]]) -> List[str]:
        if commandIds is None:
            return [r.id for r in self.commands()]
        return [cid for cid in commandIds if self.hasCommand(cid)]

    def _attachToMenu(self, menu, commandId: str, force_owned: bool = False) -> bool:
        act = self.action(commandId)
        if act is None or not isQtValid(menu):
            return False
        existing = menu.menuActions() if hasattr(menu, "menuActions") else menu.actions()
        added = False
        if act not in existing:
            menu.addAction(act)
            added = True
        self._recordHostBinding(menu, "menu", commandId, addedByManager=(added or force_owned))
        return True

    def bindMenu(self, menu: QMenu, commandIds: Optional[Iterable[str]] = None) -> List[str]:
        """Idempotently bind registered command QActions to a QMenu / RoundMenu."""
        if not isQtValid(menu):
            return []
        bound: List[str] = []
        for cid in self._resolveCommandIds(commandIds):
            if self._attachToMenu(menu, cid):
                bound.append(cid)
        return bound

    def unbindMenu(self, menu: QMenu, commandIds: Optional[Iterable[str]] = None):
        """Detach only manager-added actions from a menu."""
        if menu is None:
            return
        host_id = id(menu)
        if host_id not in self._hostCommands:
            return
        targets = (
            list(commandIds)
            if commandIds is not None
            else list(self._hostCommands.get(host_id, set()))
        )
        for cid in targets:
            if cid not in self._hostCommands.get(host_id, set()):
                continue
            was_added = cid in self._hostAddedCommands.get(host_id, set())
            act = self.action(cid)
            if was_added and isQtValid(menu) and act is not None:
                menu.removeAction(act)
            self._removeHostBindingRecord(host_id, cid)

    def _attachToCommandBar(self, bar, commandId: str, hidden: bool = False, force_owned: bool = False) -> bool:
        entry = self._entries.get(commandId)
        if entry is None or not isQtValid(bar):
            return False
        reg = entry.registration
        act = reg.action()
        if act is None:
            return False
        target_bar = bar.bar if _isCommandBarViewLike(bar) else bar
        added = False
        if hidden:
            if act not in target_bar.actions():
                target_bar.addHiddenAction(act)
                added = True
        else:
            if act not in target_bar.actions():
                try:
                    target_bar.addAction(
                        act,
                        priority=reg.priority,
                        pinned=reg.pinned,
                        group=reg.group,
                    )
                except TypeError:
                    target_bar.addAction(act)
                added = True
            if hasattr(target_bar, "setActionMetadata"):
                target_bar.setActionMetadata(
                    act,
                    priority=reg.priority,
                    pinned=reg.pinned,
                    group=reg.group,
                )
        self._recordHostBinding(bar, "bar", commandId, hidden=hidden, addedByManager=(added or force_owned))
        return True

    def bindCommandBar(
        self,
        bar,
        commandIds: Optional[Iterable[str]] = None,
        *,
        hiddenCommandIds: Optional[Iterable[str]] = None,
    ) -> List[str]:
        """Idempotently bind registered commands (with priority/pinned metadata) to a CommandBar."""
        if not isQtValid(bar):
            return []
        hidden_list = list(hiddenCommandIds) if hiddenCommandIds is not None else []
        hidden_set = set(hidden_list)
        cmd_list = self._resolveCommandIds(commandIds)
        bound: List[str] = []
        for cid in cmd_list:
            if cid in hidden_set:
                continue
            if self._attachToCommandBar(bar, cid, hidden=False):
                bound.append(cid)
        for cid in hidden_list:
            if self.hasCommand(cid) and self._attachToCommandBar(bar, cid, hidden=True):
                bound.append(cid)
        return bound

    def unbindCommandBar(self, bar, commandIds: Optional[Iterable[str]] = None):
        """Detach only manager-added commands from a CommandBar or CommandBarView."""
        if bar is None:
            return
        host_id = id(bar)
        if host_id not in self._hostCommands:
            return
        targets = (
            list(commandIds)
            if commandIds is not None
            else list(self._hostCommands.get(host_id, set()))
        )
        for cid in targets:
            if cid not in self._hostCommands.get(host_id, set()):
                continue
            was_added = cid in self._hostAddedCommands.get(host_id, set())
            act = self.action(cid)
            if was_added and isQtValid(bar) and act is not None:
                self._removeActionFromHost(bar, "bar", act)
            self._removeHostBindingRecord(host_id, cid)

    def _attachToWidget(self, widget: QWidget, commandId: str, force_owned: bool = False) -> bool:
        act = self.action(commandId)
        if act is None or not isQtValid(widget):
            return False
        added = False
        if act not in widget.actions():
            widget.addAction(act)
            added = True
        self._recordHostBinding(widget, "widget", commandId, addedByManager=(added or force_owned))
        return True

    def bindWidget(self, widget: QWidget, commandIds: Optional[Iterable[str]] = None) -> List[str]:
        """Idempotently attach registered QActions to a host QWidget to activate native shortcuts."""
        if not isQtValid(widget):
            return []
        bound: List[str] = []
        for cid in self._resolveCommandIds(commandIds):
            if self._attachToWidget(widget, cid):
                bound.append(cid)
        return bound

    def unbindWidget(self, widget: QWidget, commandIds: Optional[Iterable[str]] = None):
        """Detach only manager-added QActions from a host QWidget."""
        if widget is None:
            return
        host_id = id(widget)
        if host_id not in self._hostCommands:
            return
        targets = (
            list(commandIds)
            if commandIds is not None
            else list(self._hostCommands.get(host_id, set()))
        )
        for cid in targets:
            if cid not in self._hostCommands.get(host_id, set()):
                continue
            was_added = cid in self._hostAddedCommands.get(host_id, set())
            act = self.action(cid)
            if was_added and isQtValid(widget) and act is not None:
                widget.removeAction(act)
            self._removeHostBindingRecord(host_id, cid)


def _acceptsArgument(fn: Callable) -> bool:
    import inspect

    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    for param in sig.parameters.values():
        if param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.VAR_POSITIONAL,
        ):
            return True
    return False
