# coding: utf-8
"""M23 packaging metadata, wheel uninstall verification, and CI compatibility matrix tests."""

from __future__ import annotations

import ast
import importlib.util
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from typing import Any, Dict, List, Set, Tuple
from unittest import mock
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
SETUP_PY = REPO_ROOT / "setup.py"
TESTS_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "tests.yml"
BUILD_WHEEL_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "build-wheel.yml"

for _p in (str(REPO_ROOT), str(SCRIPTS_DIR), str(REPO_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_and_verify_wheel as wheel_tool  # noqa: E402
from test_m21_ci_runner import _load_yaml  # noqa: E402


def _extract_setup_kwargs(setup_path: Path) -> Dict[str, Any]:
    tree = ast.parse(setup_path.read_text(encoding="utf-8"), filename=str(setup_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            is_setup = (
                (isinstance(func, ast.Attribute) and func.attr == "setup")
                or (isinstance(func, ast.Name) and func.id == "setup")
            )
            if is_setup:
                result: Dict[str, Any] = {}
                for kw in node.keywords:
                    if kw.arg is None:
                        continue
                    try:
                        result[kw.arg] = ast.literal_eval(kw.value)
                    except Exception:
                        result[kw.arg] = kw.value
                return result
    raise AssertionError(f"Could not locate setup() call in {setup_path}")


def _expand_matrix(job: Dict[str, Any]) -> List[Dict[str, str]]:
    strategy = job.get("strategy")
    if not isinstance(strategy, dict):
        return [{}]
    matrix = strategy.get("matrix")
    if not isinstance(matrix, dict) or not matrix:
        return [{}]
    keys = [k for k in matrix.keys() if k not in ("include", "exclude")]
    if not keys:
        return [{}]
    values_lists = [[str(v) for v in matrix[k]] for k in keys]
    return [dict(zip(keys, combo)) for combo in itertools.product(*values_lists)]


def _render_matrix_expr(text: str, cell: Dict[str, str]) -> str:
    rendered = text
    for key, val in cell.items():
        rendered = rendered.replace(f"${{{{ matrix.{key} }}}}", val)
    return rendered


class TestM23SetupMetadata(unittest.TestCase):
    """Static AST validation of setup.py compatibility metadata."""

    def test_setup_metadata_and_static_version_reader(self):
        source = SETUP_PY.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(SETUP_PY))

        # No Qt or qfluentwidgets imports at module level or inside _read_version().
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(
                        alias.name.startswith(("qfluentwidgets", "PySide6", "PyQt")),
                        f"setup.py must not import {alias.name}",
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertFalse(
                    node.module.startswith(("qfluentwidgets", "PySide6", "PyQt")),
                    f"setup.py must not import from {node.module}",
                )

        reader_defs = [
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_read_version"
        ]
        self.assertEqual(len(reader_defs), 1, "setup.py must define static _read_version()")

        kwargs = _extract_setup_kwargs(SETUP_PY)
        self.assertEqual(kwargs.get("name"), "PySide6-Fluent-Widgets-Liber")
        self.assertEqual(kwargs.get("python_requires"), ">=3.9")

        install_requires = kwargs.get("install_requires")
        self.assertIsInstance(install_requires, list)
        for dep in (
            "PySide6>=6.5.0",
            "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
            "darkdetect",
        ):
            self.assertIn(dep, install_requires)

        classifiers = kwargs.get("classifiers")
        self.assertIsInstance(classifiers, list)
        for clf in (
            "Programming Language :: Python :: 3",
            "Programming Language :: Python :: 3.9",
            "Programming Language :: Python :: 3.10",
            "Programming Language :: Python :: 3.11",
            "Programming Language :: Python :: 3.12",
        ):
            self.assertIn(clf, classifiers)

        package_data = kwargs.get("package_data")
        self.assertIsInstance(package_data, dict)
        self.assertIn("py.typed", package_data.get("qfluentwidgets", []))
        self.assertIn("qfluentwidgets.components.chat_web", package_data)
        self.assertGreaterEqual(len(package_data["qfluentwidgets.components.chat_web"]), 7)

        extras_require = kwargs.get("extras_require")
        self.assertIsInstance(extras_require, dict)
        self.assertIn("full", extras_require)
        self.assertEqual(kwargs.get("license"), "GPLv3")
        self.assertIn("url", kwargs)
        project_urls = kwargs.get("project_urls")
        self.assertIsInstance(project_urls, dict)
        self.assertEqual(
            project_urls.get("Documentation"),
            "https://liberalchang.github.io/PyQt-Fluent-Widgets/",
        )
        self.assertEqual(
            project_urls.get("Source Code"),
            "https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6",
        )
        self.assertEqual(
            project_urls.get("Bug Tracker"),
            "https://github.com/liberalchang/PyQt-Fluent-Widgets/issues",
        )


class TestPyPILongDescriptionAndLinks(unittest.TestCase):
    """Verify setup.py Documentation URL and PyPI long_description link rewriting."""

    def _load_setup_module(self) -> Tuple[Any, Dict[str, Any]]:
        captured: Dict[str, Any] = {}

        def fake_setup(**kwargs: Any) -> None:
            captured.update(kwargs)

        spec = importlib.util.spec_from_file_location("qfw_setup_under_test", SETUP_PY)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        with mock.patch("setuptools.setup", side_effect=fake_setup):
            spec.loader.exec_module(module)
        return module, captured

    def test_simulated_setup_metadata_and_readme_untouched(self):
        readme_path = REPO_ROOT / "README.md"
        readme_before = readme_path.read_bytes()
        expected_version = wheel_tool.read_static_version()
        tag = f"v{expected_version}"
        base = "https://github.com/liberalchang/PyQt-Fluent-Widgets"

        _, captured = self._load_setup_module()

        self.assertEqual(captured["name"], "PySide6-Fluent-Widgets-Liber")
        self.assertEqual(captured["version"], expected_version)
        self.assertEqual(
            captured["project_urls"]["Documentation"],
            "https://liberalchang.github.io/PyQt-Fluent-Widgets/",
        )
        self.assertEqual(captured["long_description_content_type"], "text/markdown")

        # README.md on disk must never be mutated.
        self.assertEqual(readme_path.read_bytes(), readme_before)

        long_desc = captured["long_description"]
        self.assertIn(f"{base}/blob/{tag}/README.md", long_desc)
        self.assertIn(f"{base}/blob/{tag}/README.en.md", long_desc)
        self.assertIn(f"{base}/blob/{tag}/CHANGELOG.md", long_desc)
        self.assertIn(f"{base}/blob/{tag}/docs/build_whl.md", long_desc)
        self.assertIn(f"{base}/blob/{tag}/LICENSE", long_desc)
        self.assertIn(f"{base}/tree/{tag}/docs/site", long_desc)
        self.assertIn(f"{base}/tree/{tag}/packaging", long_desc)
        # Chinese characters and existing %20 must be encoded once (never %2520).
        self.assertIn(
            f"{base}/blob/{tag}/docs/%E8%AE%BE%E8%AE%A1%E6%96%87%E6%A1%A3/Liber%20Gallery%20%E4%BD%BF%E7%94%A8%E6%8C%87%E5%8D%97.md",
            long_desc,
        )
        self.assertNotIn("%2520", long_desc)
        self.assertNotIn("](README.md)", long_desc)
        self.assertNotIn("](CHANGELOG.md)", long_desc)
        self.assertNotIn("](docs/site/)", long_desc)
        self.assertNotIn("](packaging/)", long_desc)
        self.assertNotIn("](docs/设计文档/", long_desc)

        # Ensure every non-code Markdown link in long_description is absolute.
        import re

        cleaned = re.sub(r"```.*?```", "", long_desc, flags=re.DOTALL)
        cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
        targets = [m.group(1).strip() for m in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", cleaned)]
        self.assertGreaterEqual(len(targets), 40)
        relative_left = [
            t for t in targets
            if not t.startswith(("http://", "https://", "mailto:", "#", "data:"))
        ]
        self.assertEqual(relative_left, [], f"Unrewritten relative links left: {relative_left}")

    def test_synthetic_rewrite_rules_edge_cases(self):
        module, _ = self._load_setup_module()
        version = "1.11.3.post6"
        base = f"https://github.com/liberalchang/PyQt-Fluent-Widgets"
        tag = f"v{version}"

        with tempfile.TemporaryDirectory(prefix="qfw_setup_links_") as tmp:
            root = Path(tmp)
            (root / "docs" / "中文 目录").mkdir(parents=True)
            (root / "docs" / "sub").mkdir(parents=True)
            (root / "docs" / "中文 目录" / "说明 图.png").write_bytes(b"")
            (root / "docs" / "sub" / "guide.md").write_text("# Guide\n", encoding="utf-8")
            (root / "docs" / "a(1).md").write_text("# A\n", encoding="utf-8")
            (root / "README.md").write_text(
                "\n".join([
                    "[dir trailing](docs/sub/)",
                    "[dir no slash](docs/sub)",
                    "[file](docs/sub/guide.md#节标题)",
                    "[query](docs/sub/guide.md?tab=1#top)",
                    "[pct](docs/%E4%B8%AD%E6%96%87%20%E7%9B%AE%E5%BD%95/%E8%AF%B4%E6%98%8E%20%E5%9B%BE.png)",
                    "[angle](<docs/中文 目录/说明 图.png> \"标题\")",
                    "[paren](docs/a(1).md)",
                    "![img](docs/中文 目录/说明 图.png)",
                    "[![nested](docs/中文 目录/说明 图.png)](docs/sub/guide.md#img)",
                    "[abs](https://example.com/a/b.md)",
                    "[http](http://example.com/x)",
                    "[mail](mailto:dev@example.com)",
                    "[anchor](#local-anchor)",
                    "[root](.)",
                    "[outside](../outside.md)",
                    "Inline `[keep](docs/sub/guide.md)` and ``[keep2](docs/sub/)`` stay verbatim.",
                    "```markdown",
                    "[in fence](docs/sub/guide.md)",
                    "![img fence](docs/中文 目录/说明 图.png)",
                    "```",
                    "~~~markdown",
                    "[in tilde](docs/sub/guide.md)",
                    "~~~",
                    "[after](docs/sub/guide.md)",
                ]) + "\n",
                encoding="utf-8",
            )
            before = (root / "README.md").read_bytes()
            rendered = module._build_long_description(version, repo_root=root)
            self.assertEqual((root / "README.md").read_bytes(), before)

            expected_lines = [
                f"[dir trailing]({base}/tree/{tag}/docs/sub)",
                f"[dir no slash]({base}/tree/{tag}/docs/sub)",
                f"[file]({base}/blob/{tag}/docs/sub/guide.md#%E8%8A%82%E6%A0%87%E9%A2%98)",
                f"[query]({base}/blob/{tag}/docs/sub/guide.md?tab=1#top)",
                f"[pct]({base}/blob/{tag}/docs/%E4%B8%AD%E6%96%87%20%E7%9B%AE%E5%BD%95/%E8%AF%B4%E6%98%8E%20%E5%9B%BE.png)",
                f"[angle]({base}/blob/{tag}/docs/%E4%B8%AD%E6%96%87%20%E7%9B%AE%E5%BD%95/%E8%AF%B4%E6%98%8E%20%E5%9B%BE.png \"标题\")",
                f"[paren]({base}/blob/{tag}/docs/a%281%29.md)",
                f"![img]({base}/raw/{tag}/docs/%E4%B8%AD%E6%96%87%20%E7%9B%AE%E5%BD%95/%E8%AF%B4%E6%98%8E%20%E5%9B%BE.png)",
                f"[![nested]({base}/raw/{tag}/docs/%E4%B8%AD%E6%96%87%20%E7%9B%AE%E5%BD%95/%E8%AF%B4%E6%98%8E%20%E5%9B%BE.png)]({base}/blob/{tag}/docs/sub/guide.md#img)",
                "[abs](https://example.com/a/b.md)",
                "[http](http://example.com/x)",
                "[mail](mailto:dev@example.com)",
                "[anchor](#local-anchor)",
                f"[root]({base}/tree/{tag})",
                "[outside](../outside.md)",
                "Inline `[keep](docs/sub/guide.md)` and ``[keep2](docs/sub/)`` stay verbatim.",
                "```markdown",
                "[in fence](docs/sub/guide.md)",
                "![img fence](docs/中文 目录/说明 图.png)",
                "```",
                "~~~markdown",
                "[in tilde](docs/sub/guide.md)",
                "~~~",
                f"[after]({base}/blob/{tag}/docs/sub/guide.md)",
            ]
            self.assertEqual(rendered.splitlines(), expected_lines)
            self.assertNotIn("%25", rendered)


class TestM23WorkflowMatrices(unittest.TestCase):
    """Validate tests.yml and build-wheel.yml matrices, coverage, and artifact uniqueness."""

    def _collect_upload_artifacts(self, workflow: Dict[str, Any]) -> Tuple[List[str], Set[str]]:
        all_names: List[str] = []
        raw_templates: Set[str] = set()
        for job in workflow["jobs"].values():
            cells = _expand_matrix(job)
            for step in job.get("steps", []):
                uses = str(step.get("uses", ""))
                if uses.startswith("actions/upload-artifact"):
                    with_cfg = step.get("with", {})
                    name_tpl = str(with_cfg.get("name", ""))
                    raw_templates.add(name_tpl)
                    for cell in cells:
                        all_names.append(_render_matrix_expr(name_tpl, cell))
        return all_names, raw_templates

    def test_tests_workflow_matrix_and_unique_artifacts(self):
        data = _load_yaml(TESTS_WORKFLOW)
        raw_text = TESTS_WORKFLOW.read_text(encoding="utf-8")
        self.assertEqual(data["permissions"]["contents"], "read")
        self.assertNotIn("cache: pip", raw_text.lower())

        jobs = data["jobs"]
        for required_job in ("api-and-devtools", "fast-checks", "milestone-full", "windows-slim", "linux-slim"):
            self.assertIn(required_job, jobs)

        for matrix_job in ("fast-checks", "milestone-full"):
            cfg = jobs[matrix_job]
            self.assertFalse(cfg["strategy"]["fail-fast"])
            self.assertEqual(set(cfg["strategy"]["matrix"]["os"]), {"windows-latest", "ubuntu-latest"})
            self.assertEqual(set(cfg["strategy"]["matrix"]["python-version"]), {"3.11", "3.12"})

        for slim_job, expected_os in (("windows-slim", "windows-latest"), ("linux-slim", "ubuntu-latest")):
            cfg = jobs[slim_job]
            self.assertEqual(cfg["runs-on"], expected_os)
            self.assertFalse(cfg["strategy"]["fail-fast"])
            self.assertEqual(set(cfg["strategy"]["matrix"]["python-version"]), {"3.11", "3.12"})

        self.assertIn("scripts/run_test_suites.py --tier slim", raw_text)
        self.assertIn("scripts/run_test_suites.py --tier full", raw_text)
        self.assertIn("scripts/run_test_suites.py --tier fast", raw_text)

        names, _ = self._collect_upload_artifacts(data)
        self.assertEqual(len(names), 12, f"Expected 12 unique matrix artifact names, got: {names}")
        self.assertEqual(len(names), len(set(names)), f"Duplicate artifact names found: {names}")
        for expected_tag in ("py3.11", "py3.12"):
            self.assertTrue(any(expected_tag in n for n in names), f"Missing {expected_tag} in {names}")

    def test_build_wheel_workflow_matrix_and_unique_artifacts(self):
        data = _load_yaml(BUILD_WHEEL_WORKFLOW)
        raw_text = BUILD_WHEEL_WORKFLOW.read_text(encoding="utf-8")
        self.assertEqual(data["permissions"]["contents"], "read")
        self.assertNotIn("cache: pip", raw_text.lower())

        jobs = data["jobs"]
        for job_name, expected_os in (("verify-windows", "windows-latest"), ("verify-linux", "ubuntu-latest")):
            cfg = jobs[job_name]
            self.assertEqual(cfg["runs-on"], expected_os)
            self.assertEqual(cfg["needs"], "build")
            self.assertFalse(cfg["strategy"]["fail-fast"])
            self.assertEqual(set(cfg["strategy"]["matrix"]["python-version"]), {"3.11", "3.12"})
            upload_steps = [
                s for s in cfg["steps"] if str(s.get("uses", "")).startswith("actions/upload-artifact")
            ]
            self.assertEqual(len(upload_steps), 1)
            report_path_tpl = str(upload_steps[0]["with"]["path"])
            self.assertIn("py${{ matrix.python-version }}", report_path_tpl)

        names, _ = self._collect_upload_artifacts(data)
        # 1 from build + 2 from verify-windows + 2 from verify-linux = 5
        self.assertEqual(len(names), 5, f"Expected 5 unique artifact names, got: {names}")
        self.assertEqual(len(names), len(set(names)), f"Duplicate artifact names found: {names}")
        self.assertIn("wheel-dist", names)
        self.assertIn("wheel-verify-windows-py3.11", names)
        self.assertIn("wheel-verify-windows-py3.12", names)
        self.assertIn("wheel-verify-linux-py3.11", names)
        self.assertIn("wheel-verify-linux-py3.12", names)
        self.assertIn("slim,full", raw_text)


class TestM23WheelInspectionAndUninstall(unittest.TestCase):
    """Verify wheel metadata inspection and clean-venv uninstall verification."""

    def test_inspect_wheel_parses_requires_headers_and_ignores_body(self):
        version = wheel_tool.read_static_version()
        with tempfile.TemporaryDirectory(prefix="qfw_m23_syn_whl_") as tmp:
            tmp_path = Path(tmp)
            for label, eol in (("lf", "\n"), ("crlf", "\r\n")):
                whl = tmp_path / f"syn_{label}.whl"
                metadata = eol.join([
                    "Metadata-Version: 2.1",
                    "Name: PySide6-Fluent-Widgets-Liber",
                    f"Version: {version}",
                    "Requires-Python: >=3.9",
                    "Requires-Dist: PySide6>=6.5.0",
                    "Requires-Dist: PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
                    "Requires-Dist: darkdetect",
                    "",
                    "Long description body",
                    "Requires-Dist: should-be-ignored-in-body",
                ]) + eol
                with zipfile.ZipFile(whl, "w") as zf:
                    zf.writestr("pkg-1.0.0.dist-info/METADATA", metadata)
                    zf.writestr("qfluentwidgets/_version.py", f'__version__ = "{version}"{eol}')
                    zf.writestr("qfluentwidgets/_rc/resource.py", "")
                    zf.writestr("qfluentwidgets/hybrid/resource_qml.py", "")
                    zf.writestr("qfluentwidgets/py.typed", "")
                    for idx in range(31):
                        zf.writestr(f"qfluentwidgets/components/chat_web/web/f{idx}.js", "")

                insp = wheel_tool.inspect_wheel(
                    whl,
                    expected_version=version,
                    expected_requires_python=">=3.9",
                )
                self.assertTrue(insp["ok"], f"{label}: {insp}")
                self.assertTrue(insp["has_py_typed"])
                self.assertEqual(insp["requires_python"], ">=3.9")
                self.assertTrue(insp["requires_python_matches"])
                self.assertEqual(
                    insp["requires_dist"],
                    [
                        "PySide6>=6.5.0",
                        "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
                        "darkdetect",
                    ],
                )

                bad = wheel_tool.inspect_wheel(
                    whl,
                    expected_version=version,
                    expected_requires_python=">=3.10",
                )
                self.assertFalse(bad["ok"])
                self.assertFalse(bad["requires_python_matches"])

    def test_inspect_wheel_on_built_working_tree_wheel(self):
        if importlib.util.find_spec("build") is None:
            self.skipTest("build package not installed; skipping real working-tree wheel build")

        expected_version = wheel_tool.read_static_version()
        with tempfile.TemporaryDirectory(prefix="qfw_m23_real_whl_") as tmp:
            wheel_path, provenance = wheel_tool.build_wheel(
                out_dir=Path(tmp),
                from_git=False,
                no_isolation=True,
            )
            self.assertTrue(wheel_path.is_file())
            insp = wheel_tool.inspect_wheel(
                wheel_path,
                expected_version=expected_version,
                expected_requires_python=">=3.9",
            )
            self.assertTrue(insp["ok"], json.dumps(insp, ensure_ascii=False, indent=2))
            self.assertTrue(insp["has_py_typed"])
            self.assertEqual(insp["metadata_version"], expected_version)
            self.assertEqual(insp["requires_python"], ">=3.9")
            normalized_dists = {d.replace(" ", "") for d in insp["requires_dist"]}
            self.assertIn("PySide6>=6.5.0", normalized_dists)
            frameless_entry = next(
                (d for d in normalized_dists if d.startswith("PySide6-Frameless-Window-Liber")),
                "",
            )
            self.assertTrue(frameless_entry, f"Missing frameless dependency in {insp['requires_dist']}")
            self.assertIn(
                frameless_entry,
                {
                    "PySide6-Frameless-Window-Liber>=0.8.2.post1,<0.9.0",
                    "PySide6-Frameless-Window-Liber<0.9.0,>=0.8.2.post1",
                },
            )
            self.assertIn("darkdetect", normalized_dists)
            self.assertEqual(provenance["inspection"]["requires_python"], ">=3.9")

    def test_check_scripts_syntax_and_required_fields(self):
        ast.parse(wheel_tool._SLIM_CHECK_SCRIPT)
        ast.parse(wheel_tool._FULL_CHECK_SCRIPT)
        for token in (
            "FluentWindow",
            "PushButton",
            "MultiSelectionComboBox",
            "RangeSlider",
            "ProCalendarPicker",
            "FluentDataGrid",
            "RequestEpochGuard",
            "python_version",
            "pyside6_version",
            "frameless_version",
            "darkdetect_version",
        ):
            self.assertIn(token, wheel_tool._SLIM_CHECK_SCRIPT)
        for token in ("python_version", "pyside6_version", "frameless_version", "darkdetect_version"):
            self.assertIn(token, wheel_tool._FULL_CHECK_SCRIPT)

    def _run_mocked_verify(
        self,
        *,
        uninstall_rc: int = 0,
        absent_rc: int = 0,
        post_pip_rc: int = 0,
        keep_venvs: bool = False,
        verify_uninstall: bool = True,
    ) -> Tuple[Dict[str, Any], List[List[str]]]:
        calls: List[List[str]] = []
        runtime_payload = {
            "profile": "slim",
            "ok": True,
            "python_version": "3.11.9",
            "pyside6_version": "6.12.1",
            "frameless_version": "0.8.2.post1",
            "darkdetect_version": "0.8.0",
            "core_smoke_ok": True,
        }

        def fake_run(cmd, **kwargs):
            calls.append(list(cmd))
            if "install" in cmd:
                return subprocess.CompletedProcess(cmd, 0, "", "")
            if cmd[-2:] == ["pip", "check"]:
                pip_calls = sum(1 for c in calls if c[-2:] == ["pip", "check"])
                rc = 0 if pip_calls == 1 else post_pip_rc
                return subprocess.CompletedProcess(cmd, rc, "ok" if rc == 0 else "broken", "")
            if "uninstall" in cmd:
                return subprocess.CompletedProcess(cmd, uninstall_rc, "", "uninstall err" if uninstall_rc else "")
            if any("find_spec('qfluentwidgets')" in part for part in cmd):
                return subprocess.CompletedProcess(cmd, absent_rc, "", "")
            return subprocess.CompletedProcess(cmd, 0, json.dumps(runtime_payload), "")

        with tempfile.TemporaryDirectory(prefix="qfw_m23_mock_") as tmp:
            fake_wheel = Path(tmp) / "fake.whl"
            fake_wheel.write_bytes(b"")
            with mock.patch.object(wheel_tool.venv, "EnvBuilder") as mock_builder, \
                 mock.patch.object(wheel_tool.subprocess, "run", side_effect=fake_run), \
                 mock.patch.object(wheel_tool.shutil, "rmtree"):
                mock_builder.return_value.create.return_value = None
                res = wheel_tool.verify_wheel_in_venv(
                    wheel_path=fake_wheel,
                    profile="slim",
                    expected_version=wheel_tool.read_static_version(),
                    no_index=True,
                    keep_venvs=keep_venvs,
                    verify_uninstall=verify_uninstall,
                )
        return res, calls

    def test_verify_wheel_uninstall_success_and_failure_modes(self):
        # Success path
        res, calls = self._run_mocked_verify()
        self.assertTrue(res["ok"])
        self.assertTrue(res["uninstall_checked"])
        self.assertTrue(res["uninstall_ok"])
        self.assertTrue(res["post_uninstall_import_absent"])
        self.assertTrue(res["post_uninstall_pip_check_ok"])
        self.assertEqual(res["pyside6_version"], "6.12.1")
        self.assertEqual(res["frameless_version"], "0.8.2.post1")
        self.assertEqual(res["darkdetect_version"], "0.8.0")
        self.assertEqual(res["python_version"], "3.11.9")
        self.assertTrue(any("uninstall" in c and wheel_tool.PACKAGE_NAME in c for c in calls))

        # Package still importable after uninstall
        res_leftover, _ = self._run_mocked_verify(absent_rc=1)
        self.assertFalse(res_leftover["ok"])
        self.assertFalse(res_leftover["uninstall_ok"])
        self.assertFalse(res_leftover["post_uninstall_import_absent"])

        # Post-uninstall pip check fails
        res_broken_pip, _ = self._run_mocked_verify(post_pip_rc=1)
        self.assertFalse(res_broken_pip["ok"])
        self.assertFalse(res_broken_pip["uninstall_ok"])
        self.assertFalse(res_broken_pip["post_uninstall_pip_check_ok"])

        # pip uninstall itself fails
        res_uninst_err, _ = self._run_mocked_verify(uninstall_rc=1)
        self.assertFalse(res_uninst_err["ok"])
        self.assertFalse(res_uninst_err["uninstall_ok"])

        # Skipped when keep_venvs=True
        res_keep, keep_calls = self._run_mocked_verify(keep_venvs=True)
        self.assertTrue(res_keep["ok"])
        self.assertFalse(res_keep["uninstall_checked"])
        self.assertIsNone(res_keep["uninstall_ok"])
        self.assertFalse(any("uninstall" in c for c in keep_calls))

        # Skipped when verify_uninstall=False
        res_optout, optout_calls = self._run_mocked_verify(verify_uninstall=False)
        self.assertTrue(res_optout["ok"])
        self.assertFalse(res_optout["uninstall_checked"])
        self.assertIsNone(res_optout["uninstall_ok"])
        self.assertFalse(any("uninstall" in c for c in optout_calls))

    def test_cli_no_verify_uninstall_flag_forwarded(self):
        with tempfile.TemporaryDirectory(prefix="qfw_m23_cli_") as tmp:
            fake_wheel = Path(tmp) / "fake.whl"
            fake_wheel.write_bytes(b"")
            fake_insp = {"ok": True, "metadata_version": wheel_tool.read_static_version()}
            fake_ver = {"ok": True, "uninstall_checked": False}
            with mock.patch.object(wheel_tool, "inspect_wheel", return_value=fake_insp), \
                 mock.patch.object(wheel_tool, "verify_wheel_in_venv", return_value=fake_ver) as mock_verify:
                rc = wheel_tool.main([
                    "--verify-wheel", str(fake_wheel),
                    "--verify-envs", "slim",
                    "--no-verify-uninstall",
                ])
            self.assertEqual(rc, 0)
            self.assertFalse(mock_verify.call_args.kwargs["verify_uninstall"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
