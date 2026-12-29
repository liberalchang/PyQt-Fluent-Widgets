# coding:utf-8
"""M28.3 integration tests: lazy package exports, app_workflows exports,
Gallery launcher integration, and documentation/validation gates.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

import examples.app_workflows as app_workflows
from examples.liber_gallery._custom_m14_m16_targets import (
    _build_m14_paged_data_workspace,
    build_m28_async_wizard_launcher,
    build_m28_remote_selector_launcher,
)
from examples.liber_gallery.dev_metadata import (
    build_runtime_catalog_map,
    build_versioned_metadata,
)
from scripts.m17_devtools import run_docs_check, run_validate

GUIDE_PATH = REPO_ROOT / "docs" / "设计文档" / "M28常用业务组合使用与键盘操作指南.md"

M28_DATA_WORKSPACE_SYMBOLS = (
    "AsyncFormWizard",
    "Deterministic100kRemoteOptionSource",
    "RemoteMultiSelector",
    "RemoteOption",
    "RemoteOptionPage",
    "RemoteOptionSource",
    "RemoteSearchSelector",
    "RemoteSingleSelector",
    "WizardDraftSnapshot",
    "WizardStepSpec",
    "WizardValidationResult",
)

M28_APP_WORKFLOW_SYMBOLS = (
    "AsyncFormWizardDemoPage",
    "AsyncFormWizardDemoWindow",
    "RemoteSelectorDemoPage",
    "RemoteSelectorDemoWindow",
)


def _flush(rounds: int = 3) -> None:
    app = QApplication.instance()
    if app is None:
        return
    for _ in range(rounds):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _run_python(code: str) -> dict:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(REPO_ROOT) if not existing_pp else f"{REPO_ROOT}{os.pathsep}{existing_pp}"
    )
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"Subprocess failed (rc={proc.returncode}):\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return json.loads(proc.stdout.strip().splitlines()[-1])


class TestM28LazyExports(unittest.TestCase):
    """Verify M28 symbols are lazily exported without breaking M27 invariants."""

    def test_package_workflow_guard_import_remains_lightweight(self) -> None:
        data = _run_python(
            "import json, sys; "
            "from qfluentwidgets.components.data_workspace import "
            "RequestToken, RequestEpochGuard, SubmissionLock, AsyncPagedWindowCache; "
            "qfw = sorted(m for m in sys.modules if m.startswith('qfluentwidgets')); "
            "print(json.dumps({"
            "'qfw_count': len(qfw), "
            "'qt_widgets': 'PySide6.QtWidgets' in sys.modules, "
            "'qt_gui': 'PySide6.QtGui' in sys.modules, "
            "'heavy': [m for m in ('numpy', 'vispy', 'open3d', 'PIL') if m in sys.modules], "
            "'m28_loaded': [m for m in qfw if 'remote_selector' in m or 'async_wizard' in m]"
            "}))"
        )
        self.assertFalse(data["qt_widgets"], data)
        self.assertFalse(data["qt_gui"], data)
        self.assertEqual(data["heavy"], [], data)
        self.assertEqual(data["m28_loaded"], [], data)
        self.assertLessEqual(data["qfw_count"], 20, data)

    def test_all_54_symbols_and_m28_identity(self) -> None:
        script = "\n".join(
            [
                "import importlib, json",
                "import qfluentwidgets.components.data_workspace as dw",
                f"m28_names = {list(M28_DATA_WORKSPACE_SYMBOLS)!r}",
                "mismatches = []",
                "for name, (mod_path, attr_name) in dw._LAZY_EXPORTS.items():",
                "    sub = importlib.import_module(mod_path, dw.__name__)",
                "    if getattr(dw, name) is not getattr(sub, attr_name):",
                "        mismatches.append(name)",
                "missing = [n for n in m28_names if n not in dw.__all__]",
                "print(json.dumps({'count': len(dw.__all__), 'mismatches': mismatches, 'missing': missing}))",
            ]
        )
        data = _run_python(script)
        self.assertEqual(data["count"], 54, data)
        self.assertEqual(data["missing"], [], data)
        self.assertEqual(data["mismatches"], [], data)


class TestM28AppWorkflowExports(unittest.TestCase):
    """Verify examples.app_workflows exports all M22 and M28 demo classes."""

    def test_app_workflows_exports_m28_and_m22_symbols(self) -> None:
        expected_m22 = (
            "Deterministic100kPagedDataSource",
            "DropImportPipelinePage",
            "DropImportPipelineWindow",
            "FilterBatchEditPage",
            "FilterBatchEditWindow",
            "measure_100k_performance",
        )
        for name in expected_m22 + M28_APP_WORKFLOW_SYMBOLS:
            self.assertIn(name, app_workflows.__all__, f"Missing from __all__: {name}")
            self.assertTrue(hasattr(app_workflows, name), f"Missing attribute: {name}")

        from examples.app_workflows.async_form_wizard_app import (
            AsyncFormWizardDemoPage,
            AsyncFormWizardDemoWindow,
        )
        from examples.app_workflows.remote_selector_app import (
            RemoteSelectorDemoPage,
            RemoteSelectorDemoWindow,
        )

        self.assertIs(app_workflows.RemoteSelectorDemoPage, RemoteSelectorDemoPage)
        self.assertIs(app_workflows.RemoteSelectorDemoWindow, RemoteSelectorDemoWindow)
        self.assertIs(app_workflows.AsyncFormWizardDemoPage, AsyncFormWizardDemoPage)
        self.assertIs(app_workflows.AsyncFormWizardDemoWindow, AsyncFormWizardDemoWindow)


class TestM28GalleryIntegration(unittest.TestCase):
    """Verify lazy Gallery launchers inside the existing M14 workspace target."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_gallery_target_imports_are_lazy(self) -> None:
        data = _run_python(
            "import json, sys; "
            "from examples.liber_gallery import _custom_m14_m16_targets as targets; "
            "eager = [m for m in sys.modules if m.startswith(("
            "'examples.app_workflows',"
            "'qfluentwidgets.components.data_workspace'"
            "))]; "
            "print(json.dumps({'eager': eager, 'has_helpers': "
            "hasattr(targets, 'build_m28_remote_selector_launcher') and "
            "hasattr(targets, 'build_m28_async_wizard_launcher')}))"
        )
        self.assertEqual(data["eager"], [], data)
        self.assertTrue(data["has_helpers"], data)

    def test_gallery_navigation_counts_unchanged(self) -> None:
        meta = build_versioned_metadata(repo_root=REPO_ROOT)
        runtime_map = build_runtime_catalog_map(repo_root=REPO_ROOT)
        self.assertEqual(meta["entryCount"], 53)
        self.assertEqual(meta["navItemCount"], 69)
        self.assertEqual(runtime_map["totalItems"], 294)

    def test_m14_target_launches_and_cleans_m14_and_both_m28_windows(self) -> None:
        before_wins = {w for w in QApplication.topLevelWidgets() if w.isVisible()}
        container = _build_m14_paged_data_workspace()
        _flush()
        try:
            # Verify no window spawned eagerly
            new_wins = {w for w in QApplication.topLevelWidgets() if w.isVisible()} - before_wins
            self.assertEqual(new_wins, set())

            # Existing M14 attributes preserved
            for attr in (
                "_launch_button",
                "_close_button",
                "_status_label",
                "_missing_deps",
                "_launch_demo",
                "_close_demo",
                "_m28_remote_selector_button",
                "_m28_remote_selector_launch",
                "_m28_remote_selector_close",
                "_m28_async_wizard_button",
                "_m28_async_wizard_launch",
                "_m28_async_wizard_close",
            ):
                self.assertTrue(hasattr(container, attr), f"Missing attribute: {attr}")

            self.assertEqual(
                container._m28_remote_selector_button.text(),
                "启动远程搜索选择器示例 (M28)",
            )
            self.assertEqual(
                container._m28_async_wizard_button.text(),
                "启动异步表单步骤向导示例 (M28)",
            )

            # Launch both M28 demos and confirm reuse on repeated call
            remote_win = container._m28_remote_selector_launch()
            wizard_win = container._m28_async_wizard_launch()
            _flush()
            self.assertIsNotNone(remote_win)
            self.assertIsNotNone(wizard_win)
            self.assertTrue(remote_win.isVisible())
            self.assertTrue(wizard_win.isVisible())
            self.assertIs(container._m28_remote_selector_launch(), remote_win)
            self.assertIs(container._m28_async_wizard_launch(), wizard_win)

            # Combined cleanup tears down both M28 sub-cards cleanly
            container.cleanup()
            _flush()
            self.assertEqual(container._spawned_windows, [])
            self.assertEqual(container._m28_remote_selector_card._spawned_windows, [])
            self.assertEqual(container._m28_async_wizard_card._spawned_windows, [])

            # Calling cleanup twice is idempotent
            container.cleanup()
        finally:
            container.cleanup()
            container.close()
            container.deleteLater()
            _flush()

    def test_standalone_m28_launcher_builders(self) -> None:
        for builder in (build_m28_remote_selector_launcher, build_m28_async_wizard_launcher):
            card = builder()
            _flush()
            try:
                self.assertEqual(card._missing_deps, [])
                win = card._launch_demo()
                _flush()
                self.assertIsNotNone(win)
                self.assertTrue(win.isVisible())
                card._close_demo()
                _flush()
                self.assertEqual(card._spawned_windows, [])
            finally:
                card.cleanup()
                card.close()
                card.deleteLater()
                _flush()


class TestM28GuideAndDevtoolsGates(unittest.TestCase):
    """Verify M28 guide completeness, link integrity, and m17_devtools gates."""

    def test_guide_sections_links_and_hygiene(self) -> None:
        self.assertTrue(GUIDE_PATH.is_file(), f"Guide not found: {GUIDE_PATH}")
        text = GUIDE_PATH.read_text(encoding="utf-8")

        required_tokens = (
            "RemoteOption",
            "RemoteOptionPage",
            "RemoteOptionSource",
            "Deterministic100kRemoteOptionSource",
            "RemoteSearchSelector",
            "RemoteSingleSelector",
            "RemoteMultiSelector",
            "WizardStepSpec",
            "WizardValidationResult",
            "WizardDraftSnapshot",
            "AsyncFormWizard",
            "RequestEpochGuard",
            "AsyncPagedWindowCache",
            "SubmissionLock",
            "PageUp",
            "PageDown",
            "Alt+Right",
            "Ctrl+Enter",
            "Alt+Left",
            "Esc",
            "Backspace",
            "remote_selector_app.py",
            "async_form_wizard_app.py",
            "accessibleName",
            "启动远程搜索选择器示例 (M28)",
            "启动异步表单步骤向导示例 (M28)",
        )
        for token in required_tokens:
            self.assertIn(token, text, f"Missing required content in guide: {token}")

        # No trailing whitespace and no local user home/drive paths
        trailing = [i + 1 for i, line in enumerate(text.splitlines()) if line.rstrip(" \t") != line]
        self.assertEqual(trailing, [], f"Trailing whitespace on lines: {trailing}")
        self.assertIsNone(
            re.search(r"[A-Za-z]:[/\\](?:Users|home)[/\\]", text),
            "Guide must not contain local user directory paths",
        )

        # Every relative markdown link resolves to an existing file
        link_re = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")
        broken = []
        for target in link_re.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (GUIDE_PATH.parent / target).resolve()
            if not resolved.exists():
                broken.append(target)
        self.assertEqual(broken, [], f"Broken relative links in guide: {broken}")

    def test_m17_validate_and_docs_check_pass(self) -> None:
        val = run_validate(repo_root=REPO_ROOT)
        self.assertTrue(val.get("ok"), val)
        self.assertEqual(val.get("errors", []), [], val)

        docs = run_docs_check()
        self.assertTrue(docs.get("ok"), docs)
        self.assertEqual(docs.get("brokenLinkCount", 0), 0, docs)
        self.assertEqual(docs.get("errors", []), [], docs)


if __name__ == "__main__":
    unittest.main()
