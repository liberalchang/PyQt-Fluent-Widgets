# coding:utf-8
"""Deterministic regression tests for M29.2 clean-checkout Markdown link gate."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "check_clean_checkout_links.py"
WORKFLOW_FILE = REPO_ROOT / ".github" / "workflows" / "tests.yml"

for _p in (str(REPO_ROOT), str(REPO_ROOT / "scripts"), str(REPO_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import check_clean_checkout_links as link_gate  # noqa: E402
from test_m21_ci_runner import _load_yaml  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _init_temp_git_repo(root: Path) -> None:
    _git(root, "init")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test User")


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )


class TestM29RealRepoLinkGate(unittest.TestCase):
    """Verify the real repository passes the clean-checkout Markdown link gate."""

    def test_real_repo_passes_with_zero_issues(self):
        # Verify the committed HEAD tree (clean checkout) so unrelated local
        # uncommitted working-tree notes do not create false test failures.
        report = link_gate.check_clean_checkout_links(git_ref="HEAD")
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=2))
        self.assertEqual(report["issueCount"], 0)
        self.assertEqual(report["issues"], [])
        self.assertGreaterEqual(report["checkedFiles"], 90)
        self.assertGreater(report["checkedLinks"], 0)

    def test_workflow_invokes_link_gate_in_api_and_devtools(self):
        self.assertTrue(WORKFLOW_FILE.is_file())
        data = _load_yaml(WORKFLOW_FILE)
        api_job = data["jobs"]["api-and-devtools"]
        run_cmds = [str(step.get("run", "")) for step in api_job.get("steps", [])]
        self.assertTrue(
            any("scripts/check_clean_checkout_links.py" in cmd for cmd in run_cmds),
            f"api-and-devtools missing clean-checkout link gate step: {run_cmds}",
        )


class TestM29SyntheticGitRepo(unittest.TestCase):
    """Verify link classification rules in isolated synthetic Git repositories."""

    def test_tracked_link_passes(self):
        with tempfile.TemporaryDirectory(prefix="m29-link-ok-") as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "docs").mkdir()
            (repo / "docs" / "target.md").write_text("# Target\n", encoding="utf-8")
            (repo / "docs" / "index.md").write_text(
                "# Index\n\n"
                "See [target](target.md), [anchor](#sec), [ext](https://example.com), "
                "[mail](mailto:a@example.com), and [dir](.).\n\n"
                "```markdown\n[ignored](missing_in_fence.md)\n```\n\n"
                "Inline code `[ignored](missing_in_code.md)` must be skipped.\n",
                encoding="utf-8",
            )
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "initial")

            report = link_gate.check_clean_checkout_links(repo)
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["issueCount"], 0)
            self.assertEqual(report["checkedFiles"], 2)

            ref_report = link_gate.check_clean_checkout_links(repo, git_ref="HEAD")
            self.assertTrue(ref_report["ok"], ref_report)
            self.assertEqual(ref_report["issueCount"], 0)
            self.assertEqual(ref_report["mode"], "git-ref:HEAD")

    def test_untracked_on_disk_fails(self):
        with tempfile.TemporaryDirectory(prefix="m29-link-untracked-") as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "README.md").write_text(
                "See [draft](draft.md) and [ok](tracked.md).\n",
                encoding="utf-8",
            )
            (repo / "tracked.md").write_text("# Tracked\n", encoding="utf-8")
            _git(repo, "add", "README.md", "tracked.md")
            _git(repo, "commit", "-m", "initial")

            # Exists on disk, NOT tracked in Git.
            (repo / "draft.md").write_text("# Untracked Draft\n", encoding="utf-8")

            report = link_gate.check_clean_checkout_links(repo)
            self.assertFalse(report["ok"])
            self.assertEqual(report["issueCount"], 1)
            self.assertEqual(report["issues"][0]["reason"], "untracked_on_disk")
            self.assertEqual(report["issues"][0]["target"], "draft.md")

            # --include-untracked-new allows pre-commit validation of new local docs.
            with_new = link_gate.check_clean_checkout_links(
                repo, include_untracked_new=["draft.md"]
            )
            self.assertTrue(with_new["ok"], with_new)
            self.assertEqual(with_new["issueCount"], 0)

            # --git-ref HEAD ignores working-tree untracked files and reports missing.
            ref_report = link_gate.check_clean_checkout_links(repo, git_ref="HEAD")
            self.assertFalse(ref_report["ok"])
            self.assertEqual(ref_report["issueCount"], 1)
            self.assertEqual(ref_report["issues"][0]["reason"], "missing")

    def test_missing_link_fails(self):
        with tempfile.TemporaryDirectory(prefix="m29-link-missing-") as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "README.md").write_text("Broken [doc](nope.md).\n", encoding="utf-8")
            _git(repo, "add", "README.md")
            _git(repo, "commit", "-m", "initial")

            out_json = repo / "report.json"
            proc = _run_cli(["--repo-root", str(repo), "--output", str(out_json)])
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            report = json.loads(proc.stdout)
            self.assertFalse(report["ok"])
            self.assertEqual(report["issueCount"], 1)
            self.assertEqual(report["issues"][0]["reason"], "missing")
            self.assertTrue(out_json.is_file())

    def test_local_absolute_and_outside_repo_links_fail(self):
        with tempfile.TemporaryDirectory(prefix="m29-link-abs-") as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "README.md").write_text(
                "Local [f](file:///path/to/local.py) "
                "CCI [c](cci:1://sample) "
                "Win [w](C:/some/file.py) "
                "Posix [p](/Users/demo/file.py) "
                "Out [o](../outside.md).\n",
                encoding="utf-8",
            )
            _git(repo, "add", "README.md")
            _git(repo, "commit", "-m", "initial")

            report = link_gate.check_clean_checkout_links(repo)
            self.assertFalse(report["ok"])
            self.assertEqual(report["issueCount"], 5)
            reasons = [item["reason"] for item in report["issues"]]
            self.assertEqual(
                reasons,
                [
                    "local_absolute_link",
                    "local_absolute_link",
                    "local_absolute_link",
                    "local_absolute_link",
                    "outside_repo",
                ],
            )

    def test_git_ref_head_ignores_working_tree_untracked_and_edits(self):
        with tempfile.TemporaryDirectory(prefix="m29-link-ref-") as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            (repo / "good.md").write_text("# Good\n", encoding="utf-8")
            (repo / "README.md").write_text("See [good](good.md).\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "clean baseline")

            # Introduce broken working-tree edit and untracked file without committing.
            (repo / "README.md").write_text("Broken [bad](untracked.md).\n", encoding="utf-8")
            (repo / "untracked.md").write_text("# Untracked\n", encoding="utf-8")

            wt_report = link_gate.check_clean_checkout_links(repo)
            self.assertFalse(wt_report["ok"])
            self.assertEqual(wt_report["issues"][0]["reason"], "untracked_on_disk")

            head_report = link_gate.check_clean_checkout_links(repo, git_ref="HEAD")
            self.assertTrue(head_report["ok"], head_report)
            self.assertEqual(head_report["issueCount"], 0)
            self.assertEqual(head_report["checkedLinks"], 1)


if __name__ == "__main__":
    unittest.main()
