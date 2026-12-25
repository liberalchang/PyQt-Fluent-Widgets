# coding:utf-8
"""QAction binding and watcher cleanup helpers for CommandBar (M12.3)."""
from typing import Dict, List, Optional, Tuple
import weakref

from PySide6.QtGui import QAction

from .._m3_utils import isQtValid


def normalizeActionMeta(
    priority: Optional[int] = None,
    pinned: Optional[bool] = None,
    group: Optional[str] = None,
) -> Dict[str, object]:
    """Return a normalized action metadata dictionary."""
    return {
        "priority": 0 if priority is None else int(priority),
        "pinned": False if pinned is None else bool(pinned),
        "group": "" if group is None else str(group),
    }


def bindButtonToAction(button, action: QAction) -> List[Tuple[object, str, object]]:
    """Bind a CommandButton to a shared QAction using weakrefs and return tracked connections."""
    btn_ref = weakref.ref(button)
    act_ref = weakref.ref(action)

    def _on_clicked():
        act = act_ref()
        btn = btn_ref()
        if act is None or not isQtValid(act):
            return
        act.trigger()
        # Ensure exclusive QActionGroup clicks leave button synced with action state.
        if btn is not None and isQtValid(btn) and isQtValid(act):
            btn.setChecked(act.isChecked())

    def _on_toggled(checked: bool):
        btn = btn_ref()
        if btn is not None and isQtValid(btn):
            btn.setChecked(checked)

    def _on_changed():
        btn = btn_ref()
        if btn is not None and isQtValid(btn):
            btn._onActionChanged()

    def _on_destroyed(_obj=None):
        btn = btn_ref()
        if btn is not None and isQtValid(btn):
            btn._action = None
            btn._actionConnections.clear()

    button.clicked.connect(_on_clicked)
    action.toggled.connect(_on_toggled)
    action.changed.connect(_on_changed)
    action.destroyed.connect(_on_destroyed)
    return [
        (button, "clicked", _on_clicked),
        (action, "toggled", _on_toggled),
        (action, "changed", _on_changed),
        (action, "destroyed", _on_destroyed),
    ]


def unbindActionConnections(conns: List[Tuple[object, str, object]]) -> None:
    """Safely disconnect tracked Qt signal connections and clear the list in place."""
    if not conns:
        return
    snapshot = list(conns)
    conns.clear()
    for obj, sig_name, slot in snapshot:
        if not isQtValid(obj):
            continue
        sig = getattr(obj, sig_name, None)
        if sig is None:
            continue
        try:
            sig.disconnect(slot)
        except (RuntimeError, TypeError):
            pass


def disconnectBarActionWatchers(slots: Dict[int, Tuple[weakref.ref, object]]) -> None:
    """Disconnect all destroyed-signal watchers owned by a CommandBar."""
    for _aid, (act_ref, slot) in list(slots.items()):
        act = act_ref()
        if act is not None and isQtValid(act):
            try:
                act.destroyed.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
    slots.clear()
