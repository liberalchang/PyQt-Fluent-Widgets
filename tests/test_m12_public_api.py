# coding:utf-8
"""
M12.1 公共兼容清单与 M12.4 重复创建销毁回归测试（离屏，stdlib unittest）

Run:
    $env:QT_QPA_PLATFORM='offscreen'
    D:/libercode/PyQt-Fluent-Widgets/.venv/Scripts/python.exe -B -m unittest tests/test_m12_public_api.py -v
"""

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from PySide6.QtCore import QCoreApplication, QEvent, SIGNAL
from PySide6.QtWidgets import QApplication

import qfluentwidgets as q
from qfluentwidgets.common.design_tokens import designTokens, resetDesignTokens
from qfluentwidgets.components import vispy as vispy_pkg
from qfluentwidgets.components.vispy import assets as assets_pkg
from qfluentwidgets.components.vispy import scene_assets as scene_assets_mod
from scripts import check_public_api

MANIFEST_PATH = REPO_ROOT / "tests" / "fixtures" / "m12_public_api_manifest.json"


def _get_app():
    return QApplication.instance() or QApplication([])


def _flush_events():
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    _get_app().processEvents()


class TestM12PublicAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _get_app()
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def setUp(self):
        resetDesignTokens()
        _flush_events()

    def tearDown(self):
        resetDesignTokens()
        _flush_events()

    def test_01_manifest_schema_and_classification(self):
        self.assertEqual(self.manifest["schemaVersion"], 1)
        top_level = self.manifest["topLevel"]
        self.assertGreaterEqual(len(top_level), 616)

        allowed_stability = {"public", "compat_alias", "legacy_review"}
        for name, item in top_level.items():
            self.assertEqual(item["name"], name)
            self.assertIn("module", item)
            self.assertIn("attribute", item)
            self.assertIn("kind", item)
            self.assertIn(item["stability"], allowed_stability)
            self.assertIn("optional", item)

        findings = self.manifest.get("knownExportFindings", [])
        self.assertTrue(any(f["symbol"] == "image_utils" for f in findings))

    def test_02_verify_manifest_full_and_minimal(self):
        report = check_public_api.verify_manifest(self.manifest, check_minimal=True)
        self.assertTrue(
            report["ok"],
            msg=f"兼容清单校验失败: errors={report['errors']}, warnings={report['warnings']}",
        )
        self.assertEqual(report["checkedTopLevel"], len(self.manifest["topLevel"]))
        self.assertGreater(report["checkedIdentity"], 0)
        # 确保基础导入不预热 vispy / open3d
        self.assertFalse(report["eagerLoadedOnBaseImport"].get("vispy", False))
        self.assertFalse(report["eagerLoadedOnBaseImport"].get("open3d", False))

    def test_03_explicit_module_and_wildcard_imports(self):
        from qfluentwidgets import PushButton
        from qfluentwidgets.components.layout import AdaptiveLayout
        from qfluentwidgets.components.vispy import VispySceneView
        from qfluentwidgets.components.vispy.assets import read_asset

        self.assertIsNotNone(PushButton)
        self.assertIsNotNone(AdaptiveLayout)
        self.assertIsNotNone(VispySceneView)
        self.assertTrue(callable(read_asset))

        wildcard_ns = {}
        exec("from qfluentwidgets import *", wildcard_ns)
        for name in q.__all__:
            self.assertIn(name, wildcard_ns, f"通配导入缺少 {name}")

    def test_04_scene_assets_and_assets_package_identity(self):
        identity_names = [
            "AssetFormat",
            "AxisUp",
            "ColorMode",
            "ReadOptions",
            "SceneError",
            "LayerTransform",
            "PointCloudData",
            "SubMeshData",
            "MeshData",
            "ImagePlaneData",
            "SceneAsset",
            "AssetChunk",
            "YUP_TO_ZUP_MATRIX",
            "ZUP_TO_YUP_MATRIX",
            "build_image_plane_corners",
            "transform_points",
            "transform_aabb",
            "detect_asset_format",
            "AssetFormatRegistration",
            "AssetRegistry",
            "create_default_registry",
            "default_registry",
            "get_reader_registry",
            "register_reader",
            "unregister_reader",
            "supports_chunked_read",
        ]
        for sym in identity_names:
            self.assertIs(
                getattr(scene_assets_mod, sym),
                getattr(assets_pkg, sym),
                f"scene_assets.{sym} 与 assets.{sym} 不是同一对象",
            )

        # 验证异常捕获与枚举身份一致
        with self.assertRaises(scene_assets_mod.SceneError):
            raise assets_pkg.SceneError("boom", code="TEST")
        self.assertIs(scene_assets_mod.AssetFormat.PCD, assets_pkg.AssetFormat.PCD)
        self.assertIs(vispy_pkg.SceneError, assets_pkg.SceneError)
        self.assertIs(vispy_pkg.AssetFormat, assets_pkg.AssetFormat)
        self.assertIs(vispy_pkg.SceneAsset, assets_pkg.SceneAsset)
        self.assertIs(vispy_pkg.ReadOptions, assets_pkg.ReadOptions)

    def test_05_base_import_does_not_load_vispy_stack(self):
        code = (
            "import json, os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            "from qfluentwidgets import PushButton\n"
            "assert PushButton is not None\n"
            "print(json.dumps({\n"
            "    'vispy': 'vispy' in sys.modules,\n"
            "    'open3d': 'open3d' in sys.modules,\n"
            "    'vispy_pkg': 'qfluentwidgets.components.vispy' in sys.modules,\n"
            "    'assets_pkg': 'qfluentwidgets.components.vispy.assets' in sys.modules,\n"
            "}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(data["vispy"])
        self.assertFalse(data["open3d"])
        self.assertFalse(data["vispy_pkg"])
        self.assertFalse(data["assets_pkg"])

    def test_06_import_no_third_party_scanner_in_assets(self):
        """单独导入 assets 包本身不能扫描或导入 open3d / vispy"""
        assets_init = REPO_ROOT / "qfluentwidgets" / "components" / "vispy" / "assets" / "__init__.py"
        code = (
            "import importlib.util, json, os, sys, types\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            # 仅占位父包路径，避免触发 vispy/__init__.py -> vispy_canvas -> vispy
            "for name, path in (\n"
            f"    ('qfluentwidgets', {str(REPO_ROOT / 'qfluentwidgets')!r}),\n"
            f"    ('qfluentwidgets.components', {str(REPO_ROOT / 'qfluentwidgets' / 'components')!r}),\n"
            f"    ('qfluentwidgets.components.vispy', {str(REPO_ROOT / 'qfluentwidgets' / 'components' / 'vispy')!r}),\n"
            "):\n"
            "    pkg = types.ModuleType(name)\n"
            "    pkg.__path__ = [path]\n"
            "    sys.modules[name] = pkg\n"
            "import qfluentwidgets.components.vispy.assets as assets\n"
            "print(json.dumps({\n"
            "    'open3d': 'open3d' in sys.modules,\n"
            "    'vispy': 'vispy' in sys.modules,\n"
            "    'formats': [f.value for f in assets.default_registry.formats()],\n"
            "}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(data["open3d"])
        self.assertFalse(data["vispy"])
        self.assertEqual(data["formats"], ["stl", "image", "ply", "pcd", "glb"])

    def test_07_repeated_create_destroy_30x_no_subscription_leak(self):
        """M12.4：重复创建和销毁 30 次，检查设计令牌订阅计数无持续增长且回调无异常"""
        from qfluentwidgets.components.vispy import (
            AxisIndicator,
            LayerPanel,
            MeasureTool,
            ScaleBar,
            ViewCube,
            VispySceneView,
        )

        # 强制使用降级模式，避免 offscreen 下反复创建 GL 上下文干扰计数
        with mock.patch("qfluentwidgets.components.vispy.scene_view.VISPY_AVAILABLE", False):
            # 预热一次消除首次初始化影响
            w0 = VispySceneView()
            p0 = LayerPanel(w0)
            p0.unbind_scene()
            p0.deleteLater()
            w0.shutdown()
            w0.deleteLater()
            _flush_events()

            baseline_receivers = designTokens.receivers(SIGNAL("tokensChanged()"))
            for _ in range(30):
                view = VispySceneView()
                panel = LayerPanel(view)
                axis = AxisIndicator(view)
                cube = ViewCube(view)
                scale = ScaleBar(view, unit="m")
                measure = MeasureTool(view, unit="m")

                measure.add_point((0, 0, 0))
                measure.add_point((1, 0, 0))

                panel.unbind_scene()
                measure.destroy()
                for widget in (scale, cube, axis, panel):
                    widget.close()
                    widget.deleteLater()
                view.shutdown()
                view.deleteLater()
                _flush_events()

            # 触发全局 tokensChanged 确认已销毁对象不会引发 RuntimeError
            designTokens.tokensChanged.emit()
            _flush_events()
            after_receivers = designTokens.receivers(SIGNAL("tokensChanged()"))
            self.assertLessEqual(
                after_receivers,
                baseline_receivers,
                f"设计令牌订阅未释放：baseline={baseline_receivers}, after={after_receivers}",
            )

    def test_08_image_utils_lazy_export_m11_compat(self):
        """联合 M11：模拟启动不预载 image_utils 时，完整环境仍保留 __all__/dir()/通配/显式导入，最小环境不暴露"""
        # 1. 完整环境模拟 M11（仅在导入 qfluentwidgets 期间阻止 acrylic_label 提前拉入 common.image_utils）
        code_m11_full = (
            "import importlib, importlib.abc, json, os, sys\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "class BlockOnce(importlib.abc.MetaPathFinder):\n"
            "    active = True\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if self.active and name == 'qfluentwidgets.common.image_utils':\n"
            "            raise ModuleNotFoundError('simulated M11 lazy acrylic')\n"
            "        return None\n"
            "blocker = BlockOnce()\n"
            "sys.meta_path.insert(0, blocker)\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            "from qfluentwidgets import PushButton\n"
            "import qfluentwidgets as q\n"
            "assert PushButton is not None\n"
            "eager = {m: (m in sys.modules) for m in ('numpy', 'PIL', 'scipy', 'colorthief', 'vispy', 'open3d')}\n"
            "in_all = 'image_utils' in q.__all__\n"
            "all_count = len(q.__all__)\n"
            "dup_count = q.__all__.count('image_utils')\n"
            "in_dir = 'image_utils' in dir(q)\n"
            "in_globals_before = 'image_utils' in q.__dict__\n"
            "not_cached_on_fail = False\n"
            "try:\n"
            "    _ = q.image_utils\n"
            "except ModuleNotFoundError:\n"
            "    not_cached_on_fail = 'image_utils' not in q.__dict__\n"
            "# 解除阻断后：显式导入与通配导入均应延迟解析为同一模块对象并缓存\n"
            "blocker.active = False\n"
            "importlib.invalidate_caches()\n"
            "from qfluentwidgets import image_utils as top_iu\n"
            "from qfluentwidgets.common import image_utils as common_iu\n"
            "ns = {}\n"
            "exec('from qfluentwidgets import *', ns)\n"
            "print(json.dumps({\n"
            "    'eager': eager,\n"
            "    'in_all': in_all,\n"
            "    'all_count': all_count,\n"
            "    'dup_count': dup_count,\n"
            "    'in_dir': in_dir,\n"
            "    'in_globals_before': in_globals_before,\n"
            "    'not_cached_on_fail': not_cached_on_fail,\n"
            "    'same_obj': top_iu is common_iu,\n"
            "    'in_wildcard': ('image_utils' in ns and ns['image_utils'] is common_iu),\n"
            "    'cached_after': 'image_utils' in q.__dict__,\n"
            "    'no_private_leak': ('_importlib_util' not in ns and '_sys' not in ns and 'sys' not in ns and 'importlib' not in ns),\n"
            "}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", code_m11_full],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(any(data["eager"].values()), msg=f"不应预载重依赖: {data['eager']}")
        self.assertTrue(data["in_all"])
        self.assertEqual(data["all_count"], len(self.manifest["topLevel"]))
        self.assertEqual(data["dup_count"], 1)
        self.assertTrue(data["in_dir"])
        self.assertFalse(data["in_globals_before"])
        self.assertTrue(data["not_cached_on_fail"])
        self.assertTrue(data["same_obj"])
        self.assertTrue(data["in_wildcard"])
        self.assertTrue(data["cached_after"])
        self.assertTrue(data["no_private_leak"])

        # 2. 缺失任一依赖（以 PIL 或 colorthief 为例）时均不暴露且显式访问报出缺失依赖
        for blocked_dep in ("PIL", "colorthief", "scipy", "numpy"):
            code_missing = (
                "import importlib.abc, json, os, sys\n"
                "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
                f"BLOCKED = {{{blocked_dep!r}}}\n"
                "class Blocker(importlib.abc.MetaPathFinder):\n"
                "    def find_spec(self, name, path, target=None):\n"
                "        if name.split('.')[0] in BLOCKED:\n"
                "            raise ModuleNotFoundError(f'No module named {name!r}')\n"
                "        return None\n"
                "sys.meta_path.insert(0, Blocker())\n"
                f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
                "import qfluentwidgets as q\n"
                "ns = {}\n"
                "exec('from qfluentwidgets import *', ns)\n"
                "err = ''\n"
                "try:\n"
                "    _ = q.image_utils\n"
                "except ModuleNotFoundError as exc:\n"
                "    err = str(exc)\n"
                "print(json.dumps({\n"
                "    'in_all': 'image_utils' in q.__all__,\n"
                "    'in_dir': 'image_utils' in dir(q),\n"
                "    'in_wildcard': 'image_utils' in ns,\n"
                "    'cached': 'image_utils' in q.__dict__,\n"
                "    'err': err,\n"
                "}))\n"
            )
            p2 = subprocess.run(
                [sys.executable, "-B", "-c", code_missing],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(p2.returncode, 0, msg=f"blocked={blocked_dep}: {p2.stdout}{p2.stderr}")
            d2 = json.loads(p2.stdout.strip().splitlines()[-1])
            self.assertFalse(d2["in_all"], f"blocked={blocked_dep}")
            self.assertFalse(d2["in_dir"], f"blocked={blocked_dep}")
            self.assertFalse(d2["in_wildcard"], f"blocked={blocked_dep}")
            self.assertFalse(d2["cached"], f"blocked={blocked_dep}")
            self.assertIn(blocked_dep.lower(), d2["err"].lower(), f"blocked={blocked_dep}: {d2['err']}")

        # 3. 模拟 M11 惰性模块本身可在无依赖时导入：__getattr__ 仍须提前拦截缺依赖并抛出 ModuleNotFoundError，且不缓存失败
        code_m11_lazy_mod = (
            "import importlib, importlib.abc, json, os, sys, types\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "class Blocker(importlib.abc.MetaPathFinder):\n"
            "    active = True\n"
            "    def find_spec(self, name, path, target=None):\n"
            "        if self.active and name.split('.')[0] == 'PIL':\n"
            "            raise ModuleNotFoundError(\"No module named 'PIL'\")\n"
            "        return None\n"
            "blocker = Blocker()\n"
            "sys.meta_path.insert(0, blocker)\n"
            f"sys.path.insert(0, {str(REPO_ROOT)!r})\n"
            # 预先放入可无依赖导入的占位 common.image_utils，模拟 M11 函数内部惰性加载
            "fake_iu = types.ModuleType('qfluentwidgets.common.image_utils')\n"
            "sys.modules['qfluentwidgets.common.image_utils'] = fake_iu\n"
            "import qfluentwidgets as q\n"
            "in_all = 'image_utils' in q.__all__\n"
            "in_dir = 'image_utils' in dir(q)\n"
            "err = ''\n"
            "err_name = ''\n"
            "try:\n"
            "    _ = q.image_utils\n"
            "except ModuleNotFoundError as exc:\n"
            "    err = str(exc)\n"
            "    err_name = exc.name or ''\n"
            "cached_after_fail = 'image_utils' in q.__dict__\n"
            "blocker.active = False\n"
            "importlib.invalidate_caches()\n"
            "resolved = q.image_utils\n"
            "print(json.dumps({\n"
            "    'in_all': in_all,\n"
            "    'in_dir': in_dir,\n"
            "    'err': err,\n"
            "    'err_name': err_name,\n"
            "    'cached_after_fail': cached_after_fail,\n"
            "    'recovered': resolved is fake_iu,\n"
            "    'cached_after_ok': 'image_utils' in q.__dict__,\n"
            "}))\n"
        )
        p3 = subprocess.run(
            [sys.executable, "-B", "-c", code_m11_lazy_mod],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(p3.returncode, 0, msg=p3.stdout + p3.stderr)
        d3 = json.loads(p3.stdout.strip().splitlines()[-1])
        self.assertFalse(d3["in_all"])
        self.assertFalse(d3["in_dir"])
        self.assertEqual(d3["err_name"], "PIL")
        self.assertIn("pil", d3["err"].lower())
        self.assertFalse(d3["cached_after_fail"])
        self.assertTrue(d3["recovered"])
        self.assertTrue(d3["cached_after_ok"])


if __name__ == "__main__":
    unittest.main()
