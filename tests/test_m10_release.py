# coding: utf-8
"""M10 资源一致性、版本/构建溯源、受控清理与 CI 工作流回归测试。"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import zipfile

from PySide6.QtCore import QFile
from PySide6.QtWidgets import QApplication

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_and_verify_wheel as wheel_tool  # noqa: E402
import check_resources as res_tool  # noqa: E402
import qfluentwidgets  # noqa: E402
from qfluentwidgets.common.config import Theme  # noqa: E402
from qfluentwidgets.common.icon import FluentIcon  # noqa: E402


class _QtTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls._app = QApplication.instance() or QApplication([])


class TestM10Resources(_QtTestCase):
    """M10.1 资源路径、Hybrid 自注册、主 QRC 与 Chat Web 资源测试。"""

    def test_stop_watch_icon_light_and_dark(self):
        self.assertEqual(FluentIcon.STOP_WATCH.name, "STOP_WATCH")
        self.assertEqual(FluentIcon.STOP_WATCH.value, "StopWatch")
        self.assertEqual(len(FluentIcon), 174)

        expected = {
            Theme.LIGHT: ":/icon/images/icons/Stopwatch_black.svg",
            Theme.DARK: ":/icon/images/icons/Stopwatch_white.svg",
        }
        for theme, uri in expected.items():
            actual_uri = FluentIcon.STOP_WATCH.path(theme)
            self.assertEqual(actual_uri, uri, f"theme={theme.name}")
            self.assertTrue(QFile.exists(actual_uri), f"missing URI: {actual_uri}")
            pixmap = FluentIcon.STOP_WATCH.icon(theme).pixmap(24, 24)
            self.assertFalse(pixmap.isNull(), f"null pixmap for STOP_WATCH {theme.name}")
            self.assertEqual((pixmap.width(), pixmap.height()), (24, 24))

    def test_all_icon_enums_light_and_dark(self):
        result = res_tool.check_icons(size=24)
        self.assertEqual(result["summary"]["FluentIcon"]["count"], 174)
        self.assertEqual(result["summary"]["DrawIcon"]["count"], 9)
        self.assertEqual(result["summary"]["AntDesignIcon"]["count"], 600)
        self.assertTrue(
            result["ok"],
            f"图标检查失败 ({len(result['failures'])} 项): {result['failures'][:5]}",
        )

    def test_main_qrc_integrity_and_baseline(self):
        result = res_tool.check_qrc_against_qt(
            res_tool.MAIN_QRC,
            baseline_counts=res_tool.MAIN_BASELINE_COUNTS,
            count_mode="prefix",
            strict_baseline=True,
        )
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False, indent=2))
        self.assertEqual(result["total"], 1775)
        self.assertEqual(result["counts"], {"qss": 84, "qm": 8, "icon": 1680, "html": 3})

    def test_fluent_stylesheets_light_and_dark(self):
        result = res_tool.check_stylesheets()
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False))
        self.assertEqual(result["enum_count"], 42)
        self.assertEqual(result["checked"], 84)

    def test_hybrid_self_registration_isolated_subprocesses(self):
        result = res_tool.check_hybrid_isolated(REPO_ROOT)
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False, indent=2))
        for scenario in ("window_only", "splash_only", "explicit_resource"):
            self.assertTrue(result["scenarios"][scenario]["ok"], scenario)
            self.assertTrue(result["scenarios"][scenario]["resource_qml_loaded"], scenario)
            self.assertEqual(result["scenarios"][scenario]["checked"], 6, scenario)

    def test_hybrid_standalone_instantiation_no_qml_errors(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = str(REPO_ROOT)

        win_script = (
            "import json\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from PySide6.QtQuickWidgets import QQuickWidget\n"
            "from qfluentwidgets.hybrid import FluentHybridWindow\n"
            "app = QApplication([])\n"
            "w = FluentHybridWindow()\n"
            "te = [e.toString() for e in w.titleBarContainer.errors()]\n"
            "se = [e.toString() for e in w.sidebarContainer.errors()]\n"
            "ok = (not te and not se "
            "and w.titleBarContainer.status() == QQuickWidget.Status.Ready "
            "and w.sidebarContainer.status() == QQuickWidget.Status.Ready)\n"
            "w.close()\n"
            "print(json.dumps({'ok': ok, 'title_errors': te, 'side_errors': se}))\n"
        )
        win_proc = subprocess.run(
            [sys.executable, "-B", "-c", win_script],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(win_proc.returncode, 0, win_proc.stderr)
        win_payload = json.loads(win_proc.stdout.strip().splitlines()[-1])
        self.assertTrue(win_payload["ok"], win_payload)

        splash_script = (
            "import json\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from PySide6.QtQuickWidgets import QQuickWidget\n"
            "from qfluentwidgets.hybrid import HybridSplashScreen\n"
            "app = QApplication([])\n"
            "s = HybridSplashScreen()\n"
            "errs = [e.toString() for e in s._container.errors()]\n"
            "ok = (not errs and s._container.status() == QQuickWidget.Status.Ready)\n"
            "s.close()\n"
            "print(json.dumps({'ok': ok, 'errors': errs}))\n"
        )
        splash_proc = subprocess.run(
            [sys.executable, "-B", "-c", splash_script],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(splash_proc.returncode, 0, splash_proc.stderr)
        splash_payload = json.loads(splash_proc.stdout.strip().splitlines()[-1])
        self.assertTrue(splash_payload["ok"], splash_payload)

    def test_hybrid_both_creation_orders_and_cleanup_same_process(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = str(REPO_ROOT)

        for order in ("window_first", "splash_first"):
            script = (
                "import gc, json\n"
                "from PySide6.QtCore import QCoreApplication, QEvent\n"
                "from PySide6.QtQuickWidgets import QQuickWidget\n"
                "from PySide6.QtWidgets import QApplication\n"
                "from qfluentwidgets.common.config import Theme\n"
                "from qfluentwidgets.common.style_sheet import setTheme\n"
                "from qfluentwidgets.hybrid import FluentHybridWindow, HybridSplashScreen\n"
                "from qfluentwidgets.hybrid.qml_manager import ensure_hybrid_qml_types_registered\n"
                "app = QApplication([])\n"
                "def check_w(w):\n"
                "    te = [e.toString() for e in w.titleBarContainer.errors()]\n"
                "    se = [e.toString() for e in w.sidebarContainer.errors()]\n"
                "    return (not te and not se "
                "and w.titleBarContainer.status() == QQuickWidget.Status.Ready "
                "and w.sidebarContainer.status() == QQuickWidget.Status.Ready), te + se\n"
                "def check_s(s):\n"
                "    errs = [e.toString() for e in s._container.errors()]\n"
                "    return (not errs and s._container.status() == QQuickWidget.Status.Ready), errs\n"
                "seq = ['w', 's', 'w', 's'] if " + repr(order) + " == 'window_first' else ['s', 'w', 's', 'w']\n"
                "wins, splashes, errors = [], [], []\n"
                "for kind in seq:\n"
                "    ensure_hybrid_qml_types_registered()\n"
                "    if kind == 'w':\n"
                "        w = FluentHybridWindow()\n"
                "        ok, err = check_w(w)\n"
                "        if not ok: errors.append({'kind': 'w', 'errors': err})\n"
                "        wins.append(w)\n"
                "    else:\n"
                "        s = HybridSplashScreen()\n"
                "        ok, err = check_s(s)\n"
                "        if not ok: errors.append({'kind': 's', 'errors': err})\n"
                "        splashes.append(s)\n"
                "bridge_isolated = (\n"
                "    len(wins) == 2\n"
                "    and wins[0].bridge is not wins[1].bridge\n"
                "    and wins[0].bridge.parent() is wins[0]\n"
                "    and wins[1].bridge.parent() is wins[1]\n"
                "    and wins[0].titleBarContainer.rootContext().contextProperty('bridge') is wins[0].bridge\n"
                "    and wins[1].titleBarContainer.rootContext().contextProperty('bridge') is wins[1].bridge\n"
                ")\n"
                "for obj in wins + splashes:\n"
                "    obj.close()\n"
                "    obj.deleteLater()\n"
                "wins.clear(); splashes.clear()\n"
                "gc.collect()\n"
                "QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)\n"
                "QCoreApplication.processEvents()\n"
                "setTheme(Theme.DARK, save=False)\n"
                "setTheme(Theme.LIGHT, save=False)\n"
                "QCoreApplication.processEvents()\n"
                "s_final = HybridSplashScreen()\n"
                "w_final = FluentHybridWindow()\n"
                "ok_sf, err_sf = check_s(s_final)\n"
                "ok_wf, err_wf = check_w(w_final)\n"
                "if not ok_sf: errors.append({'kind': 's_final', 'errors': err_sf})\n"
                "if not ok_wf: errors.append({'kind': 'w_final', 'errors': err_wf})\n"
                "s_final.close(); w_final.close()\n"
                "s_final.deleteLater(); w_final.deleteLater()\n"
                "QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)\n"
                "print(json.dumps({'ok': (not errors and bridge_isolated), 'bridge_isolated': bridge_isolated, 'errors': errors}))\n"
            )
            proc = subprocess.run(
                [sys.executable, "-B", "-c", script],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=45,
            )
            self.assertEqual(proc.returncode, 0, f"{order}: {proc.stderr}")
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertTrue(payload["ok"], f"{order}: {payload}")

    def test_chat_web_resources_and_relative_refs(self):
        result = res_tool.check_chat_web(strict_baseline=True)
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False, indent=2))
        self.assertEqual(result["declared_count"], 31)
        self.assertEqual(result["undeclared_files"], [])
        self.assertEqual(result["broken_refs"], [])


class TestM10VersionAndBuild(unittest.TestCase):
    """M10.3 静态版本源、变更记录与干净 wheel 构建检查。"""

    def test_static_version_source_without_importing_qt(self):
        script = (
            "import ast, json, pathlib, sys\n"
            f"sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n"
            "import build_and_verify_wheel as tool\n"
            "v = tool.read_static_version()\n"
            "qt_loaded = any(m.startswith('PySide6') for m in sys.modules)\n"
            "setup_src = pathlib.Path('setup.py').read_text(encoding='utf-8')\n"
            "tree = ast.parse(setup_src)\n"
            "has_reader = any(isinstance(n, ast.FunctionDef) and n.name == '_read_version' for n in tree.body)\n"
            "print(json.dumps({'version': v, 'qt_loaded': qt_loaded, 'has_reader': has_reader}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-B", "-c", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertFalse(payload["qt_loaded"], "读取版本源不应导入 PySide6")
        self.assertTrue(payload["has_reader"], "setup.py 应使用静态 _read_version()")
        self.assertEqual(payload["version"], qfluentwidgets.__version__)
        self.assertNotIn("__version__", qfluentwidgets.__all__)

    def test_changelog_aligned_with_version(self):
        version = wheel_tool.read_static_version()
        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        # Dev branches keep an Unreleased section; released branches use the version heading.
        self.assertTrue(
            "## Unreleased" in changelog or wheel_tool.check_changelog_version(version),
            "CHANGELOG.md 应包含 Unreleased 或当前版本条目",
        )
        self.assertTrue(
            wheel_tool.check_changelog_version(version),
            f"CHANGELOG.md 缺少版本 {version} 条目",
        )

    def test_clean_git_archive_wheel_and_resource_audit(self):
        if importlib.util.find_spec("build") is None:
            self.skipTest("当前环境未安装 python build 包，跳过本地 wheel 构建用例")

        with tempfile.TemporaryDirectory(prefix="qfw_test_wheel_") as tmp:
            out_dir = Path(tmp)
            wheel_path, provenance = wheel_tool.build_wheel(
                out_dir=out_dir,
                from_git=True,
                git_ref="HEAD",
                no_isolation=True,
                check_changelog=True,
            )
            self.assertTrue(wheel_path.is_file())
            insp = provenance["inspection"]
            self.assertTrue(insp["ok"], json.dumps(insp, ensure_ascii=False, indent=2))
            self.assertEqual(insp["metadata_version"], qfluentwidgets.__version__)
            self.assertTrue(insp["python_files_set_checked"])
            self.assertTrue(insp["python_files_set_matches"])
            self.assertEqual(insp["missing_python_files"], [])
            self.assertEqual(insp["extra_python_files"], [])
            self.assertGreaterEqual(insp["python_files_count"], 190)
            self.assertEqual(insp["chat_web_files_count"], 31)
            self.assertEqual(insp["forbidden_legacy_files_present"], [])
            self.assertTrue(insp["has_version_module"])
            self.assertTrue(insp["has_main_qrc"])
            self.assertTrue(insp["has_hybrid_qrc"])
            self.assertEqual(len(insp["wheel_sha256"]), 64)
            self.assertRegex(provenance["git"]["commit"], r"^[0-9a-f]{40}$")
            self.assertEqual(provenance["git_ref"], provenance["git"]["commit"])

            # 拒绝同版本但缺失某个 Python 模块的 wheel（精确集合比对）
            expected_with_extra = set(insp["python_files"]) | {"qfluentwidgets/missing_module_probe.py"}
            bad_insp = wheel_tool.inspect_wheel(
                wheel_path,
                expected_version=qfluentwidgets.__version__,
                expected_python_files=expected_with_extra,
            )
            self.assertFalse(bad_insp["ok"])
            self.assertFalse(bad_insp["python_files_set_matches"])
            self.assertEqual(bad_insp["missing_python_files"], ["qfluentwidgets/missing_module_probe.py"])

            # 拒绝 SHA-256 不匹配的 wheel
            bad_sha = wheel_tool.inspect_wheel(
                wheel_path,
                expected_version=qfluentwidgets.__version__,
                expected_sha256="0" * 64,
            )
            self.assertFalse(bad_sha["ok"])
            self.assertFalse(bad_sha["sha256_matches"])

            # 验证 --verify-wheel + --provenance + --expected-git-ref 联合校验
            verify_rc = wheel_tool.main([
                "--verify-wheel", str(wheel_path),
                "--provenance", str(out_dir / "wheel_provenance.json"),
                "--expected-git-ref", provenance["git"]["commit"],
            ])
            self.assertEqual(verify_rc, 0)

            chat_web = res_tool.check_chat_web()
            wheel_res = res_tool.check_wheel_resources(wheel_path, chat_web["files"])
            self.assertTrue(wheel_res["ok"], json.dumps(wheel_res, ensure_ascii=False))

    def test_from_git_ref_uses_exported_source_not_working_tree(self):
        # 构造临时 git 仓库（仅含无 _version.py 的提交），兼容浅克隆 CI 且不依赖历史提交 SHA
        with tempfile.TemporaryDirectory(prefix="qfw_old_ref_") as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / "repo"
            fake_repo.mkdir()
            out_dir = tmp_path / "out"
            (fake_repo / "setup.py").write_text("print('stub')\n", encoding="utf-8")
            (fake_repo / "qfluentwidgets").mkdir()
            (fake_repo / "qfluentwidgets" / "__init__.py").write_text("", encoding="utf-8")

            subprocess.run(["git", "init", "-q"], cwd=str(fake_repo), check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(fake_repo), check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=str(fake_repo), check=True)
            subprocess.run(["git", "add", "."], cwd=str(fake_repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init without _version.py"], cwd=str(fake_repo), check=True)
            old_sha = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=str(fake_repo), text=True
            ).strip()

            with mock.patch.object(wheel_tool, "REPO_ROOT", fake_repo):
                with self.assertRaises(FileNotFoundError):
                    wheel_tool.build_wheel(
                        out_dir=out_dir,
                        from_git=True,
                        git_ref=old_sha,
                        no_isolation=True,
                    )

    def test_version_and_metadata_checks_handle_crlf_and_lf(self):
        expected_version = wheel_tool.read_static_version()
        with tempfile.TemporaryDirectory(prefix="qfw_eol_") as tmp:
            tmp_path = Path(tmp)
            for label, eol in (("lf", "\n"), ("crlf", "\r\n")):
                ver_file = tmp_path / f"_version_{label}.py"
                ver_file.write_bytes(
                    f'# coding:utf-8{eol}__version__ = "{expected_version}"{eol}'.encode("utf-8")
                )
                self.assertEqual(wheel_tool.read_static_version(ver_file), expected_version)

                cl_file = tmp_path / f"CHANGELOG_{label}.md"
                cl_file.write_bytes(
                    f"# 更新日志{eol}{eol}## v{expected_version}{eol}{eol}* item{eol}".encode("utf-8")
                )
                self.assertTrue(wheel_tool.check_changelog_version(expected_version, cl_file))

                whl_file = tmp_path / f"sample_{label}.whl"
                with zipfile.ZipFile(whl_file, "w") as zf:
                    zf.writestr(
                        "demo-0.0.0.dist-info/METADATA",
                        f"Metadata-Version: 2.1{eol}Name: demo{eol}Version: {expected_version}{eol}",
                    )
                    zf.writestr("qfluentwidgets/_version.py", f'__version__ = "{expected_version}"{eol}')
                    zf.writestr("qfluentwidgets/_rc/resource.py", "")
                    zf.writestr("qfluentwidgets/hybrid/resource_qml.py", "")
                    zf.writestr("qfluentwidgets/py.typed", "")
                    for idx in range(31):
                        zf.writestr(f"qfluentwidgets/components/chat_web/web/f{idx}.js", "")

                insp = wheel_tool.inspect_wheel(
                    whl_file,
                    expected_version=expected_version,
                    expected_python_files={
                        "qfluentwidgets/_version.py",
                        "qfluentwidgets/_rc/resource.py",
                        "qfluentwidgets/hybrid/resource_qml.py",
                    },
                )
                self.assertTrue(insp["ok"], f"{label}: {insp}")
                self.assertEqual(insp["metadata_version"], expected_version)


class TestM10CleanupAndWorkflows(unittest.TestCase):
    """M10.4 受控清理边界与 CI 工作流范围检查。"""

    def test_six_legacy_files_deleted_and_other_candidates_preserved(self):
        for rel in wheel_tool.REMOVED_LEGACY_FILES:
            self.assertFalse((REPO_ROOT / rel).exists(), f"应已删除: {rel}")

        # 其他候选项必须保留，不得误删
        preserved = (
            "qfluentwidgets/_rc/images/table_view/zipfile.svg",
            "docs/vispy-vispy-8a5edab282632443.txt",
            "docs/zhiyiyo-pyqt-fluent-widgets-8a5edab282632443.txt",
            "docs/zhuzichu520-fluentui2-8a5edab282632443.txt",
            "docs/image/动态效果的qml启动窗口.gif",
            "scripts/check_resource_duplicates.py",
            "scripts/clean_table_view_duplicates.py",
        )
        for rel in preserved:
            self.assertTrue((REPO_ROOT / rel).exists(), f"未批准删除的候选项应保留: {rel}")

    def test_gitignore_backup_rules(self):
        gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        lines = {line.strip() for line in gitignore.splitlines()}
        for rule in ("*.bak", "*.backup", "*.backup[0-9]*", "*.orig", "*.rej"):
            self.assertIn(rule, lines, f".gitignore 缺少规则: {rule}")
        self.assertFalse(gitignore.endswith("\n\n"), ".gitignore 末尾不应有多余空行")

    def test_ci_workflows_scope_and_isolation(self):
        wf_dir = REPO_ROOT / ".github" / "workflows"
        m10_workflows = ("tests.yml", "resources.yml", "build-wheel.yml")
        for name in m10_workflows:
            self.assertTrue((wf_dir / name).is_file(), f"缺少 M10 工作流: {name}")

        # 仅检查 M10 自身三个工作流不含发布/部署/写权限副作用，不限制后续 M11/M17 新增其他工作流
        forbidden_tokens = (
            "twine",
            "pypi",
            "gh release",
            "action-gh-release",
            "deploy-pages",
            "upload-pages-artifact",
            "git push",
            "pages: write",
            "contents: write",
            "id-token: write",
        )
        for name in m10_workflows:
            content = (wf_dir / name).read_text(encoding="utf-8")
            lower = content.lower()
            self.assertIn("contents: read", lower, f"{name} 应声明只读 contents 权限")
            self.assertNotIn("cache: pip", lower, f"{name} 不应依赖易失败的 setup-python cache: pip")
            for token in forbidden_tokens:
                self.assertNotIn(token, lower, f"M10 工作流 {name} 不应包含副作用操作: {token}")

        tests_yml = (wf_dir / "tests.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/run_test_suites.py --tier full", tests_yml)
        self.assertIn("scripts/run_test_suites.py --tier slim", tests_yml)
        self.assertIn("windows-slim", tests_yml)
        self.assertIn('find_spec("numpy")', tests_yml)
        self.assertIn("QT_QPA_PLATFORM: offscreen", tests_yml)
        runner_src = (REPO_ROOT / "scripts" / "run_test_suites.py").read_text(encoding="utf-8")
        self.assertIn("subprocess.run", runner_src)

        resources_yml = (wf_dir / "resources.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/check_resources.py", resources_yml)

        build_yml = (wf_dir / "build-wheel.yml").read_text(encoding="utf-8")
        self.assertIn("--from-git", build_yml)
        self.assertIn("--git-ref", build_yml)
        self.assertIn("--check-clean", build_yml)
        self.assertIn("--check-changelog", build_yml)
        self.assertIn("--provenance", build_yml)
        self.assertIn("--expected-git-ref", build_yml)
        self.assertIn("slim,full", build_yml)


if __name__ == "__main__":
    unittest.main(verbosity=2)
