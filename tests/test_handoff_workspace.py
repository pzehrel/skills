import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/t3-handoff-session/scripts/resolve-workspace.py"


def git(path, *args):
    return subprocess.check_output(["git", "-C", path, *args], text=True).strip()


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "root"
        self.root.mkdir()
        self.link = base / "交接 wt"
        git(self.root, "init", "-q", "-b", "release/stable")
        git(self.root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "initial", "--allow-empty", "--no-gpg-sign")
        git(self.root, "worktree", "add", "-q", "-b", "topic/a", self.link)
        git(self.root, "remote", "add", "upstream", str(self.root))
        git(self.root, "update-ref", "refs/remotes/upstream/release/stable", "HEAD")
        git(self.root, "symbolic-ref", "refs/remotes/upstream/HEAD",
            "refs/remotes/upstream/release/stable")

    def resolve(self, cwd, *args, error=False):
        result = subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd,
                                capture_output=True, text=True)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_strategy_matrix(self):
        for path, branch, dirty in itertools.product(
                (self.root, self.link), ("release/stable", "topic/a", "main", None), (False, True)):
            with self.subTest(path=path, branch=branch, dirty=dirty):
                for wt in (self.root, self.link):
                    git(wt, "switch", "-q", "--detach")
                if branch:
                    git(path, "switch", "-q", "-C", branch)
                nested = path / "nested"
                nested.mkdir(exist_ok=True)
                edit = nested / "edit"
                if dirty:
                    edit.write_text("local")
                expected = dict(type="worktree", baseRef="upstream/release/stable",
                                startFromOrigin=True)
                if path == self.link and branch and branch != "release/stable":
                    expected = dict(type="existing_worktree", worktreePath=str(path))
                before = git(path, "worktree", "list", "--porcelain")
                self.assertEqual(self.resolve(nested), expected)
                self.assertEqual(git(path, "worktree", "list", "--porcelain"), before)
                if dirty:
                    self.assertEqual(edit.read_text(), "local")
                    edit.unlink()

    def test_missing_and_ambiguous_defaults(self):
        git(self.root, "remote", "add", "second", str(self.root))
        self.resolve(self.link, error=True)
        self.assertEqual(self.resolve(self.link, "--remote", "upstream")["type"], "existing_worktree")
        git(self.root, "remote", "remove", "second")
        git(self.root, "symbolic-ref", "-d", "refs/remotes/upstream/HEAD")
        self.resolve(self.link, error=True)
        git(self.root, "remote", "remove", "upstream")
        self.resolve(self.link, error=True)
        self.assertEqual(self.resolve(self.root, "--default-branch", "release/stable"),
                         dict(type="worktree", baseRef="release/stable", startFromOrigin=False))
        self.assertEqual(self.resolve(self.link, "--default-branch", "topic/a")["type"], "worktree")
        self.resolve(self.link, "--default-branch", "missing", error=True)

    def test_cross_project_matrix(self):
        source = self.root.parent / "source"
        source.mkdir()
        git(source, "init", "-q", "-b", "topic/a")
        git(self.root, "branch", "unused")
        (self.link / "edit").write_text("pending")
        before = git(self.root, "worktree", "list", "--porcelain")
        target = ["--project-root", self.root]
        for path, branch in itertools.product(
                (None, self.root, self.link, source), (None, "topic/a", "release/stable", "unused")):
            with self.subTest(path=path, branch=branch):
                args = target.copy()
                if path:
                    args.extend(["--worktree", path])
                if branch:
                    args.extend(["--branch", branch])
                matches = [p for p, b in [(self.root, "release/stable"), (self.link, "topic/a")]
                           if path in (None, p) and branch in (None, b)]
                if not path and not branch:
                    expected = dict(type="worktree", baseRef="upstream/release/stable",
                                    startFromOrigin=True)
                elif not matches:
                    self.resolve(source, *args, error=True)
                    continue
                elif matches == [self.root]:
                    expected = dict(type="root")
                else:
                    expected = dict(type="existing_worktree", worktreePath=str(self.link))
                self.assertEqual(self.resolve(source, *args), expected)
        self.assertEqual(git(self.root, "worktree", "list", "--porcelain"), before)
        self.assertEqual((self.link / "edit").read_text(), "pending")

    def test_explicit_selection(self):
        self.assertEqual(self.resolve(self.link, "--new")["type"], "worktree")
        self.resolve(self.link, "--new", "--branch", "topic/a", error=True)
        self.resolve(self.link, "--project-root", self.root / ".git", error=True)
        self.resolve(self.link, "--branch", "missing", error=True)
        git(self.root, "remote", "remove", "upstream")
        self.assertEqual(self.resolve(self.root, "--branch", "topic/a")["worktreePath"], str(self.link))
        other = self.root.parent / "duplicate"
        git(self.root, "worktree", "add", "-q", "--force", other, "topic/a")
        self.resolve(self.root, "--branch", "topic/a", error=True)
        self.assertEqual(self.resolve(self.root, "--branch", "topic/a", "--worktree", other),
                         dict(type="existing_worktree", worktreePath=str(other)))
        git(other, "switch", "-q", "--detach")
        self.resolve(self.root, "--worktree", other, "--branch", "topic/a", error=True)
        self.assertEqual(self.resolve(self.root, "--worktree", other)["worktreePath"], str(other))
        other.rename(self.root.parent / "moved")
        self.resolve(self.root, "--worktree", other, error=True)
