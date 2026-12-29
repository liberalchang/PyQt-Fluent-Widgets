"""M18 regression tests for zero-arg destroyed[()] lifecycle cleanup safety on PySide6 6.12.1.

PySide6 dispatches QObject.destroyed(QObject*) whenever a connected callable accepts
at least one positional parameter (including default args like ``_obj=None``), even on
``destroyed[()]``. Recreating a Python wrapper for a half-destroyed QObject during
``~QObject()`` / ``deleteChildren()`` can trigger Windows native heap corruption (0xc0000374).
"""

from __future__ import annotations

import ast
import gc
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from shiboken6 import isValid

from examples.liber_gallery.gallery_sidebar import GallerySidebar
from examples.liber_gallery.gallery_window import LiberGalleryWindow
from qfluentwidgets import RoundMenu, StatusBar, Theme, designTokens, setTheme
from qfluentwidgets.common import material_surface
from qfluentwidgets.common.style_sheet import StyleSheetManager


def _flush() -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


_AUDITED_FILES = (
    "qfluentwidgets/common/style_sheet.py",
    "qfluentwidgets/common/material_surface.py",
    "qfluentwidgets/common/design_tokens.py",
    "qfluentwidgets/components/widgets/menu.py",
    "qfluentwidgets/components/widgets/inputs_combos.py",
    "qfluentwidgets/components/widgets/status_bar.py",
    "examples/liber_gallery/gallery_sidebar.py",
    "examples/liber_gallery/pages/window_material_page.py",
)


class TestM18DestroyedSignalSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def tearDown(self) -> None:
        setTheme(Theme.LIGHT)
        material_surface.clear_surface_cache()
        _flush()

    def test_audited_destroyed_callbacks_take_zero_positional_args(self) -> None:
        """All audited destroyed connections must use destroyed[()] with 0-positional-arg closures."""
        violations = []
        for rel in _AUDITED_FILES:
            path = REPO_ROOT / rel
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            funcs = {
                node.name: node
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            for node in ast.walk(tree):
                if not (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "connect"
                ):
                    continue
                target = node.func.value
                is_zero_arg_subscript = (
                    isinstance(target, ast.Subscript)
                    and isinstance(target.value, ast.Attribute)
                    and target.value.attr == "destroyed"
                    and isinstance(target.slice, ast.Tuple)
                    and len(target.slice.elts) == 0
                )
                is_plain_destroyed = (
                    isinstance(target, ast.Attribute) and target.attr == "destroyed"
                )
                if not (is_zero_arg_subscript or is_plain_destroyed):
                    continue
                if not is_zero_arg_subscript:
                    violations.append(f"{rel}:{node.lineno}: use destroyed[()].connect(...)")
                    continue
                arg = node.args[0] if node.args else None
                if isinstance(arg, ast.Lambda):
                    n_pos = len(arg.args.posonlyargs) + len(arg.args.args)
                    if n_pos != 0 or arg.args.vararg is not None:
                        violations.append(f"{rel}:{node.lineno}: lambda accepts positional args")
                elif isinstance(arg, ast.Name) and arg.id in funcs:
                    fn = funcs[arg.id]
                    n_pos = len(fn.args.posonlyargs) + len(fn.args.args)
                    if n_pos != 0 or fn.args.vararg is not None:
                        violations.append(f"{rel}:{node.lineno}: {arg.id} accepts positional args")
                else:
                    violations.append(f"{rel}:{node.lineno}: unexpected destroyed callback {ast.unparse(arg)!r}")

        self.assertEqual(violations, [], "\n".join(violations))

    def test_stylesheet_manager_deregisters_on_destroy(self) -> None:
        mgr = StyleSheetManager()
        w = QWidget()
        mgr.register("", w)
        self.assertIn(w, mgr.widgets)
        w.deleteLater()
        _flush()
        gc.collect()
        self.assertEqual(len(mgr.widgets), 0)

    def test_design_tokens_and_material_surface_cleanup_on_destroy(self) -> None:
        host = QWidget()
        child = QWidget(host)
        hits = []
        designTokens.subscribe(child, lambda: hits.append("dt"))
        material_surface.subscribe_material_surface(child, lambda: hits.append("ms"))
        self.assertIn(child, designTokens._subscribers)
        self.assertIn(host, material_surface._window_hubs)
        hub = material_surface._window_hubs[host]
        self.assertIn(child, hub._subscribers)

        host.setProperty("fluentMaterial", "acrylic")
        _flush()
        self.assertTrue(len(hits) >= 1)

        # Destroying host tears down child first (removing its subscriptions) and
        # destroys hub (disconnecting qconfig.themeChangedFinished).
        child_count_before = len(designTokens._subscribers)
        host.deleteLater()
        _flush()
        gc.collect()
        self.assertFalse(hub._theme_connected)
        self.assertFalse(isValid(hub))
        self.assertLess(len(designTokens._subscribers), child_count_before)

    def test_round_menu_and_action_destroy_cleanup(self) -> None:
        menu = RoundMenu("Test")
        act = QAction("Item")
        menu.addAction(act)
        self.assertEqual(len(menu._actionConnections), 1)
        act.deleteLater()
        _flush()
        self.assertEqual(len(menu._actionConnections), 0)

        shared = QAction("Shared")
        conns_ref = menu._actionConnections
        menu.addAction(shared)
        self.assertEqual(len(conns_ref), 1)
        menu.deleteLater()
        _flush()
        self.assertEqual(len(conns_ref), 0)
        # Mutating surviving action must not touch destroyed menu.
        shared.setText("Updated")
        shared.setEnabled(False)
        shared.deleteLater()
        _flush()

    def test_status_bar_and_sidebar_material_teardown_cycles(self) -> None:
        for _ in range(15):
            host = QWidget()
            host.resize(360, 720)
            lay = QVBoxLayout(host)
            lay.setContentsMargins(0, 0, 0, 0)
            sidebar = GallerySidebar([{"id": "input", "label": "输入"}], total_items=10, parent=host)
            sb = StatusBar(host)
            sb.showMessage("busy", 5000)
            lay.addWidget(sidebar)
            lay.addWidget(sb)
            host.show()
            for mode in ("solid", "mica", "acrylic", "high_contrast"):
                host.setProperty("fluentMaterial", mode)
                host.setProperty("fluentEffectsAllowed", mode in ("mica", "acrylic"))
                material_surface.clear_surface_cache()
                self.app.processEvents()
            host.close()
            del sidebar, sb, host
            _flush()
        gc.collect()

    def test_gallery_window_followed_by_sidebar_teardown(self) -> None:
        """Reproduces the test_gallery_material_chrome cross-test teardown sequence."""
        for _ in range(3):
            win = LiberGalleryWindow(initialEntryId="drawer-window/window-material", cacheMode="none")
            win.resize(1280, 820)
            win.show()
            for mode in ("solid", "acrylic", "high_contrast"):
                win.setProperty("fluentMaterial", mode)
                win.setProperty("fluentEffectsAllowed", mode == "acrylic")
                self.app.processEvents()
            win.close()
            del win
            _flush()

            host = QWidget()
            host.resize(360, 720)
            lay = QVBoxLayout(host)
            lay.setContentsMargins(0, 0, 0, 0)
            sidebar = GallerySidebar([{"id": "input", "label": "输入"}], total_items=10, parent=host)
            lay.addWidget(sidebar)
            host.show()
            for theme in (Theme.LIGHT, Theme.DARK):
                setTheme(theme)
                for mode in ("solid", "mica", "mica_alt", "acrylic", "high_contrast"):
                    host.setProperty("fluentMaterial", mode)
                    host.setProperty("fluentEffectsAllowed", mode in ("mica", "mica_alt", "acrylic"))
                    material_surface.clear_surface_cache()
                    self.app.processEvents()
            host.close()
            del sidebar, host
            _flush()
        gc.collect()


if __name__ == "__main__":
    unittest.main()
