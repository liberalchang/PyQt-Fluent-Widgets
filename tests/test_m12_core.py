# coding:utf-8
"""
M12-CORE（P1-8）回归测试：PEP 561 py.typed 与类型覆盖检查、废弃提示机制、组件模板脚手架。

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PySide6-Fluent-Kit/.venv/Scripts/python.exe -B -m unittest tests/test_m12_core.py -v
"""

import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
import warnings
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

import fluentkit as q
from fluentkit.common import deprecation
from scripts import build_and_verify_wheel as wheel_tool
from scripts import check_public_api
from scripts import scaffold_component

MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class TestM12TypingAndPyTyped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_py_typed_exists_and_setup_packages_it(self):
        info, errors = check_public_api._check_py_typed_and_packaging()
        self.assertEqual(errors, [])
        self.assertTrue(info["exists"])
        self.assertTrue(info["validMarker"])
        self.assertTrue(info["packagedInSetupPy"])
        self.assertTrue((REPO_ROOT / "fluentkit" / "py.typed").is_file())

    def test_typing_coverage_report_matches_manifest(self):
        report = check_public_api.check_typing_coverage(
            self.manifest, include_details=True
        )
        self.assertTrue(report["ok"], msg=f"errors={report['errors']}")
        self.assertEqual(len(report["details"]), len(self.manifest["topLevel"]))
        self.assertEqual(sum(report["counts"].values()), len(report["details"]))
        self.assertGreater(report["inspectableCount"], 0)
        self.assertIn("legacyUnannotatedNote", report["exemptions"])
        self.assertIn("pyTyped", report["rules"])
        self.assertIn("annotated_full", report["rules"])
        self.assertGreaterEqual(report["anyAnnotatedRatio"], 0.0)
        self.assertLessEqual(report["anyAnnotatedRatio"], 1.0)

    def test_typing_classifier_categories(self):
        def fn_full(x: int, y: str = "a") -> bool:
            return bool(x and y)

        def fn_partial(x: int, y):
            return x, y

        def fn_none(x, y):
            return x, y

        class ClsFull:
            def __init__(self, value: int) -> None:
                self.value = value

        class ClsPartial:
            def __init__(self, value: int, label):
                self.value = value

        class ClsNoCustomInit:
            pass

        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "fn_full", fn_full, {"kind": "function", "module": "m"}, {}
            )[0],
            "annotated_full",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "fn_partial", fn_partial, {"kind": "function", "module": "m"}, {}
            )[0],
            "annotated_partial",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "fn_none", fn_none, {"kind": "function", "module": "m"}, {}
            )[0],
            "unannotated",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "ClsFull", ClsFull, {"kind": "class", "module": "m"}, {}
            )[0],
            "annotated_full",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "ClsPartial", ClsPartial, {"kind": "class", "module": "m"}, {}
            )[0],
            "annotated_partial",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "ClsNoCustomInit", ClsNoCustomInit, {"kind": "class", "module": "m"}, {}
            )[0],
            "exempt_no_custom_init",
        )
        self.assertEqual(
            check_public_api._classify_symbol_typing(
                "fn_stub", fn_none, {"kind": "function", "module": "m"}, {"m": {"fn_stub"}}
            )[0],
            "stubbed",
        )

    def test_deprecation_module_is_fully_annotated(self):
        for sym in deprecation.__all__:
            obj = getattr(deprecation, sym)
            if inspect.isfunction(obj):
                status, reason = check_public_api._classify_symbol_typing(
                    sym, obj, {"kind": "function", "module": deprecation.__name__}, {}
                )
                self.assertEqual(
                    status,
                    "annotated_full",
                    f"deprecation.{sym} 应具备完整类型注解，当前: {status} ({reason})",
                )

    def test_inspect_wheel_checks_py_typed(self):
        with tempfile.TemporaryDirectory(prefix="qfw_pytyped_whl_") as tmp:
            whl = Path(tmp) / "dummy-0.0.1-py3-none-any.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr(
                    "pyside6_fluent_kit-0.0.1.dist-info/METADATA",
                    "Metadata-Version: 2.1\nName: PySide6-Fluent-Kit\nVersion: 0.0.1\n",
                )
                zf.writestr("fluentkit/_version.py", "__version__ = '0.0.1'\n")
                zf.writestr("fluentkit/_rc/resource.py", "")
                zf.writestr("fluentkit/hybrid/resource_qml.py", "")
                for i in range(31):
                    zf.writestr(f"fluentkit/components/chat_web/web/f{i}.js", "")
            without = wheel_tool.inspect_wheel(whl, expected_version="0.0.1")
            self.assertFalse(without["has_py_typed"])
            self.assertFalse(without["ok"])

            with zipfile.ZipFile(whl, "a") as zf:
                zf.writestr("fluentkit/py.typed", "")
            with_marker = wheel_tool.inspect_wheel(whl, expected_version="0.0.1")
            self.assertTrue(with_marker["has_py_typed"])
            self.assertTrue(with_marker["ok"])


class TestM12Deprecation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()

    def setUp(self):
        deprecation.reset_deprecation_warnings()

    def tearDown(self):
        deprecation.reset_deprecation_warnings()
        _flush_events()

    def test_warn_deprecated_points_at_caller_and_dedupes(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            expected_line = inspect.currentframe().f_lineno + 1
            first = deprecation.warn_deprecated(
                "old_api",
                "new_api",
                since="1.12",
                remove_in="2.0",
                details="迁移说明。",
            )
            second = deprecation.warn_deprecated("old_api", "new_api")
            third = deprecation.warn_deprecated("old_api", "new_api", once=False)

        self.assertTrue(first)
        self.assertFalse(second)
        self.assertTrue(third)
        self.assertEqual(len(caught), 2)
        w0 = caught[0]
        self.assertTrue(issubclass(w0.category, DeprecationWarning))
        self.assertEqual(Path(w0.filename).resolve(), Path(__file__).resolve())
        self.assertEqual(w0.lineno, expected_line)
        msg = str(w0.message)
        self.assertIn("old_api", msg)
        self.assertIn("new_api", msg)
        self.assertIn("1.12", msg)
        self.assertIn("2.0", msg)
        self.assertIn("迁移说明", msg)

    def test_warn_deprecated_under_w_error_raises_consistently(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            with self.assertRaises(DeprecationWarning):
                deprecation.warn_deprecated("err_old", "err_new", once=True)
            # 第一次抛出异常不应写入去重集合，确保后续断言同样生效
            with self.assertRaises(DeprecationWarning):
                deprecation.warn_deprecated("err_old", "err_new", once=True)

    def test_deprecated_decorator_and_alias_stacklevel(self):
        @deprecation.deprecated("modern_add", since="1.12")
        def legacy_add(a, b):
            """Legacy adder."""
            return a + b

        def modern_mul(a, b):
            return a * b

        legacy_mul = deprecation.deprecated_alias("legacy_mul", modern_mul)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            add_line = inspect.currentframe().f_lineno + 1
            self.assertEqual(legacy_add(2, 3), 5)
            mul_line = inspect.currentframe().f_lineno + 1
            self.assertEqual(legacy_mul(2, 4), 8)

        self.assertEqual(legacy_add.__name__, "legacy_add")
        self.assertEqual(legacy_add.__doc__, "Legacy adder.")
        self.assertEqual(len(caught), 2)
        self.assertEqual(Path(caught[0].filename).resolve(), Path(__file__).resolve())
        self.assertEqual(caught[0].lineno, add_line)
        self.assertEqual(Path(caught[1].filename).resolve(), Path(__file__).resolve())
        self.assertEqual(caught[1].lineno, mul_line)

    def test_warn_deprecated_attr_in_getattr(self):
        fake_mod = types.ModuleType("fake_legacy_mod")

        def __getattr__(name):
            if name == "OLD_FLAG":
                deprecation.warn_deprecated_attr(fake_mod.__name__, name, "NEW_FLAG")
                return 42
            raise AttributeError(name)

        fake_mod.__getattr__ = __getattr__
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            access_line = inspect.currentframe().f_lineno + 1
            val = fake_mod.OLD_FLAG

        self.assertEqual(val, 42)
        self.assertEqual(len(caught), 1)
        self.assertEqual(Path(caught[0].filename).resolve(), Path(__file__).resolve())
        self.assertEqual(caught[0].lineno, access_line)
        self.assertIn("fake_legacy_mod.OLD_FLAG", str(caught[0].message))
        self.assertIn("NEW_FLAG", str(caught[0].message))

    def test_command_bar_setspaing_warns_caller_and_preserves_behavior(self):
        bar = q.CommandBar()
        view = q.CommandBarView()
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", DeprecationWarning)
                bar_line = inspect.currentframe().f_lineno + 1
                bar.setSpaing(9)
                bar.setSpaing(12)
                view_line = inspect.currentframe().f_lineno + 1
                view.setSpaing(11)
                view.setSpaing(13)

            self.assertEqual(bar.spacing(), 12)
            self.assertEqual(view.spacing(), 13)
            self.assertEqual(len(caught), 2)
            self.assertEqual(Path(caught[0].filename).resolve(), Path(__file__).resolve())
            self.assertEqual(caught[0].lineno, bar_line)
            self.assertIn("CommandBar.setSpaing", str(caught[0].message))
            self.assertIn("CommandBar.setSpacing", str(caught[0].message))
            self.assertEqual(Path(caught[1].filename).resolve(), Path(__file__).resolve())
            self.assertEqual(caught[1].lineno, view_line)
            self.assertIn("CommandBarView.setSpaing", str(caught[1].message))
            self.assertIn("CommandBarView.setSpacing", str(caught[1].message))
        finally:
            bar.deleteLater()
            view.deleteLater()


class TestM12ComponentScaffold(unittest.TestCase):
    def test_scaffold_generates_valid_layout_and_runs_example_and_tests(self):
        with tempfile.TemporaryDirectory(prefix="qfw_scaffold_") as tmp:
            out_dir = Path(tmp)
            files = scaffold_component.generate_component(
                "sample_banner",
                "SampleBanner",
                out_dir,
                optional_dep="numpy",
            )
            self.assertEqual(len(files), 7)
            self.assertEqual(
                scaffold_component.validate_component_layout(out_dir, "sample_banner"),
                [],
            )

            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            env["PYTHONPATH"] = os.pathsep.join([str(out_dir), str(REPO_ROOT)])

            # 1. 验证基础导入不引入重依赖（numpy/vispy/open3d/WebEngine）
            probe = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    (
                        "import json, sys; import sample_banner; "
                        "print(json.dumps({m: (m in sys.modules) for m in "
                        "('numpy', 'vispy', 'open3d', 'PySide6.QtWebEngineWidgets')}))"
                    ),
                ],
                cwd=str(out_dir),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(probe.returncode, 0, msg=probe.stdout + probe.stderr)
            loaded = json.loads(probe.stdout.strip().splitlines()[-1])
            self.assertFalse(any(loaded.values()), msg=f"模板导入预热了重依赖: {loaded}")

            # 2. 运行最小示例
            ex = subprocess.run(
                [sys.executable, "-B", "example_sample_banner.py", "--once"],
                cwd=str(out_dir),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(ex.returncode, 0, msg=ex.stdout + ex.stderr)

            # 3. 运行生成的单元测试（含 30 次创建销毁无订阅泄漏断言）
            ut = subprocess.run(
                [sys.executable, "-B", "-m", "unittest", "discover", "-s", ".", "-p", "test_sample_banner.py", "-v"],
                cwd=str(out_dir),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(ut.returncode, 0, msg=ut.stdout + ut.stderr)

    def test_scaffold_rejects_invalid_names_and_existing_files(self):
        with tempfile.TemporaryDirectory(prefix="qfw_scaffold_err_") as tmp:
            out_dir = Path(tmp)
            with self.assertRaises(ValueError):
                scaffold_component.generate_component("BadName", "BadName", out_dir)
            with self.assertRaises(ValueError):
                scaffold_component.generate_component("class", "MyClass", out_dir)
            with self.assertRaises(ValueError):
                scaffold_component.generate_component("good_name", "bad_class", out_dir)

            scaffold_component.generate_component("good_name", "GoodName", out_dir)
            with self.assertRaises(FileExistsError):
                scaffold_component.generate_component("good_name", "GoodName", out_dir)
            # --force 允许覆盖
            scaffold_component.generate_component("good_name", "GoodName", out_dir, force=True)

    def test_validator_catches_wildcard_and_heavy_imports(self):
        with tempfile.TemporaryDirectory(prefix="qfw_scaffold_bad_") as tmp:
            out_dir = Path(tmp)
            scaffold_component.generate_component("bad_mod", "BadMod", out_dir)
            (out_dir / "bad_mod" / "__init__.py").write_text(
                "from .models import *\n", encoding="utf-8"
            )
            (out_dir / "bad_mod" / "models.py").write_text(
                "import numpy\nfrom PySide6.QtWidgets import QWidget\n", encoding="utf-8"
            )
            errs = scaffold_component.validate_component_layout(out_dir, "bad_mod")
            joined = "\n".join(errs)
            self.assertIn("禁止通配导入", joined)
            self.assertIn("缺少显式 __all__", joined)
            self.assertIn("numpy", joined)
            self.assertIn("PySide6.QtWidgets", joined)

    def test_top_level_exports_unchanged(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertNotIn("deprecation", q.__all__)
        self.assertNotIn("warn_deprecated", q.__all__)
        self.assertEqual(len(q.__all__), len(manifest["topLevel"]))


if __name__ == "__main__":
    unittest.main()
