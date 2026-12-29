"""Regression tests for M19 package-level PEP 562 lazy exports."""

from __future__ import annotations

import ast
import importlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"
HEAVY_DEPS = (
    "numpy",
    "PIL",
    "scipy",
    "colorthief",
    "vispy",
    "PySide6.QtWebEngineWidgets",
)


def _run_fresh_python(code: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONPATH"] = str(REPO_ROOT)
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


class TestM19LazyImports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_plain_import_defers_heavy_deps_and_registers_resources(self):
        code = (
            "import json, sys\n"
            "import qfluentwidgets\n"
            "assert 'qfluentwidgets.components.widgets.button' not in sys.modules\n"
            "assert 'qfluentwidgets.components.widgets.inputs_combos' not in sys.modules\n"
            "from PySide6.QtCore import QDir\n"
            f"heavy = {{m: (m in sys.modules) for m in {HEAVY_DEPS!r}}}\n"
            "roots = QDir(':/').entryList()\n"
            "print(json.dumps({\n"
            "    'heavy': heavy,\n"
            "    'has_qss': 'qss' in roots,\n"
            "    'has_icon': 'icon' in roots,\n"
            "    'all_count': len(qfluentwidgets.__all__),\n"
            "    'base_count': len(qfluentwidgets._BASE_EXPORTS),\n"
            "    'vispy_count': len(qfluentwidgets._VISPY_EXPORTS),\n"
            "    'module_count': len(sys.modules),\n"
            "}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        for dep, loaded in data["heavy"].items():
            self.assertFalse(loaded, f"Plain import unexpectedly loaded {dep}")
        self.assertTrue(data["has_qss"], "Qt QSS resources were not registered on import")
        self.assertTrue(data["has_icon"], "Qt icon resources were not registered on import")
        summary = self.manifest["summary"]
        self.assertEqual(data["all_count"], summary["topLevelAllCount"])
        self.assertEqual(data["base_count"], summary["baseExportsCount"])
        self.assertEqual(data["vispy_count"], summary["vispyExportsCount"])

    def test_single_widget_import_defers_heavy_deps(self):
        code = (
            "import json, sys\n"
            "from qfluentwidgets import PushButton\n"
            "assert PushButton is not None\n"
            f"heavy = {{m: (m in sys.modules) for m in {HEAVY_DEPS!r}}}\n"
            "print(json.dumps({'heavy': heavy, 'modules': len(sys.modules)}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        for dep, loaded in data["heavy"].items():
            self.assertFalse(loaded, f"PushButton import unexpectedly loaded {dep}")

    def test_wildcard_dir_and_subpackage_parity(self):
        code = (
            "import json\n"
            "import qfluentwidgets as q\n"
            "import qfluentwidgets.common as cm\n"
            "import qfluentwidgets.window as win\n"
            "import qfluentwidgets.components as comp\n"
            "import qfluentwidgets.components.widgets as wg\n"
            "import qfluentwidgets.components.dialog_box as db\n"
            "import qfluentwidgets.components.layout as ly\n"
            "import qfluentwidgets.components.settings as st\n"
            "import qfluentwidgets.components.navigation as nv\n"
            "import qfluentwidgets.components.date_time as dt\n"
            "import qfluentwidgets.components.material as mt\n"
            "layers = [q, cm, win, comp, wg, db, ly, st, nv, dt, mt]\n"
            "errors = []\n"
            "for mod in layers:\n"
            "    d = set(dir(mod))\n"
            "    all_set = set(mod.__all__)\n"
            "    if len(mod.__all__) != len(all_set):\n"
            "        errors.append(f'{mod.__name__} has duplicate __all__ entries')\n"
            "    missing_dir = sorted(all_set - d)\n"
            "    if missing_dir:\n"
            "        errors.append(f'{mod.__name__} dir() missing: {missing_dir}')\n"
            "    ns = {}\n"
            "    exec(f'from {mod.__name__} import *', ns)\n"
            "    missing_wc = sorted(all_set - set(ns))\n"
            "    if missing_wc:\n"
            "        errors.append(f'{mod.__name__} wildcard missing: {missing_wc}')\n"
            "for name in ('deprecation', 'theme_qss_adapter', 'material_policy', 'material_surface'):\n"
            "    if name not in cm.__all__ or name not in dir(cm):\n"
            "        errors.append(f'common missing {name}')\n"
            "    if name in q.__all__:\n"
            "        errors.append(f'top leaked common.{name}')\n"
            "for name in ('platform', 'material_controller'):\n"
            "    if name not in win.__all__ or name not in dir(win):\n"
            "        errors.append(f'window missing {name}')\n"
            "    if name in q.__all__:\n"
            "        errors.append(f'top leaked window.{name}')\n"
            "comp_mods = tuple(k[1:] for k in wg._COMPOSITE_EXPORTS)\n"
            "if len(comp_mods) != 25:\n"
            "    errors.append(f'expected 25 composite modules, got {len(comp_mods)}')\n"
            "for name in ('frameless_window',) + comp_mods:\n"
            "    if name not in wg.__all__ or name not in dir(wg):\n"
            "        errors.append(f'widgets missing {name}')\n"
            "    if name in comp.__all__ or name in q.__all__:\n"
            "        errors.append(f'leaked widgets.{name} to parent')\n"
            "print(json.dumps({\n"
            "    'errors': errors,\n"
            "    'top_count': len(q.__all__),\n"
            "    'comp_count': len(comp.__all__),\n"
            "    'widgets_count': len(wg.__all__),\n"
            "}))\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(data["errors"], [], msg="\n".join(data["errors"]))
        self.assertEqual(data["top_count"], self.manifest["summary"]["topLevelAllCount"])
        self.assertEqual(data["comp_count"], self.manifest["summary"]["componentsAllCount"])

    def test_identity_shadowing_and_aliases(self):
        code = (
            "import qfluentwidgets as q\n"
            "import qfluentwidgets.components as comp\n"
            "import qfluentwidgets.components.widgets as wg\n"
            "import qfluentwidgets.components.widgets.button as btn\n"
            "import qfluentwidgets.components.widgets.chat as chat\n"
            "import qfluentwidgets.window as win\n"
            "import qfluentwidgets.window.stacked_widget as win_sw\n"
            "import qfluentwidgets.components.widgets.stacked_widget as wg_sw\n"
            "assert q.PushButton is comp.PushButton is wg.PushButton is btn.PushButton\n"
            "assert q.TogglePushButton is comp.TogglePushButton is wg.TogglePushButton is btn.TogglePushButton\n"
            "assert q.CodeBlock is comp.CodeBlock is wg.CodeBlock is chat.CodeBlock\n"
            "assert q.stacked_widget is win.stacked_widget is win_sw\n"
            "assert comp.stacked_widget is wg.stacked_widget is wg_sw\n"
            "assert q.stacked_widget is not comp.stacked_widget\n"
            "for mod in (q, comp, wg, win, q.common):\n"
            "    try:\n"
            "        getattr(mod, '_definitely_missing_m19_symbol_')\n"
            "    except AttributeError:\n"
            "        pass\n"
            "    else:\n"
            "        raise AssertionError(f'{mod.__name__} did not raise AttributeError')\n"
            "print('OK')\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip().splitlines()[-1], "OK")

    def test_fresh_process_import_orders(self):
        snippets = [
            "import qfluentwidgets; from qfluentwidgets.common import FluentIcon",
            "from qfluentwidgets.common import FluentIcon; import qfluentwidgets",
            "from qfluentwidgets.components.widgets.button import PushButton; import qfluentwidgets",
            "from qfluentwidgets.components.dialog_box import MessageBox; import qfluentwidgets",
            "from qfluentwidgets.components.material import AcrylicMenu; import qfluentwidgets",
            "from qfluentwidgets.window import FluentWindow; import qfluentwidgets",
            "import qfluentwidgets.common.style_sheet; from qfluentwidgets import PushButton",
            "from qfluentwidgets.components.vispy import VispySceneView; import qfluentwidgets",
        ]
        for snippet in snippets:
            with self.subTest(snippet=snippet):
                proc = _run_fresh_python(snippet + "; print('OK')")
                self.assertEqual(proc.returncode, 0, f"{snippet}\n{proc.stdout}{proc.stderr}")
                self.assertEqual(proc.stdout.strip().splitlines()[-1], "OK")

    def test_minimal_env_defers_optional_exports_without_caching_failure(self):
        code = (
            "import importlib.abc, json, sys\n"
            "BLOCKED = {'numpy', 'PIL', 'scipy', 'colorthief', 'vispy', 'open3d'}\n"
            "class Blocker(importlib.abc.MetaPathFinder):\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if name.split('.')[0] in BLOCKED:\n"
            "            raise ModuleNotFoundError(f'blocked {name}')\n"
            "        return None\n"
            "sys.meta_path.insert(0, Blocker())\n"
            "import qfluentwidgets as q\n"
            "assert 'image_utils' not in q.__all__ and 'image_utils' not in dir(q)\n"
            "assert 'VispySceneView' not in q.__all__ and 'VispySceneView' in dir(q)\n"
            "for name in ('image_utils', 'VispySceneView'):\n"
            "    try:\n"
            "        getattr(q, name)\n"
            "    except (ImportError, ModuleNotFoundError):\n"
            "        assert name not in q.__dict__, f'cached failure for {name}'\n"
            "    else:\n"
            "        raise AssertionError(f'{name} unexpectedly resolved')\n"
            "print('OK')\n"
        )
        proc = _run_fresh_python(code)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip().splitlines()[-1], "OK")

    def test_typed_exports_match_runtime_targets(self):
        init_files = [
            REPO_ROOT / "qfluentwidgets" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "common" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "window" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "widgets" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "dialog_box" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "layout" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "settings" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "navigation" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "date_time" / "__init__.py",
            REPO_ROOT / "qfluentwidgets" / "components" / "material" / "__init__.py",
        ]
        for path in init_files:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                typed = next(
                    node for node in tree.body
                    if isinstance(node, ast.If)
                    and isinstance(node.test, ast.Name)
                    and node.test.id in ("TYPE_CHECKING", "_TYPE_CHECKING")
                )
                package = ".".join(path.parent.relative_to(REPO_ROOT).parts)
                mod = importlib.import_module(package)
                declared = {}
                for node in typed.body:
                    if isinstance(node, ast.ImportFrom):
                        source = importlib.util.resolve_name("." * node.level + node.module, package)
                        for alias in node.names:
                            if alias.name != "*":
                                declared[alias.asname or alias.name] = (source, alias.name)
                # Config uses a star import, and parent packages also re-export
                # their children. Check all explicitly grouped symbols both ways.
                expected = {}
                groups = getattr(mod, "_EXPORTS", {})
                if mod.__name__ == "qfluentwidgets.components":
                    groups = {".widgets" + key: names for key, names in mod.widgets._COMPOSITE_EXPORTS.items()}
                for source, names in groups.items():
                    if source == ".config":
                        continue
                    for name in names:
                        expected[name] = (importlib.util.resolve_name(source, package), name)
                if groups:
                    self.assertEqual(expected, declared)


if __name__ == "__main__":
    unittest.main()
