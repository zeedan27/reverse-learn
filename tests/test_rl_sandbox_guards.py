"""Seam and unit tests for rl_tool.py sandbox preconditions, T-03 guards, and regressions."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
RL_TOOL_PATH = REPO_ROOT / "skills" / "reverse-learn" / "scripts" / "rl_tool.py"


def _load_rl_tool():
    spec = importlib.util.spec_from_file_location("rl_tool", RL_TOOL_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Unable to load rl_tool.py at {RL_TOOL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rl_tool"] = mod
    spec.loader.exec_module(mod)
    return mod


_RL_TOOL_CLI = _load_rl_tool()


def _run_cli_subprocess(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RL_TOOL_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        shell=False,
    )


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
        try:
            rc = _RL_TOOL_CLI.main(list(args))
        except SystemExit as exc:
            rc = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
    return subprocess.CompletedProcess(
        [sys.executable, str(RL_TOOL_PATH), *args],
        rc,
        stdout_buf.getvalue(),
        stderr_buf.getvalue(),
    )


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        shell=False,
        check=True,
    )


def _init_git_repo(path: Path) -> None:
    _git(path, "init")
    _git(path, "config", "user.name", "Test User")
    _git(path, "config", "user.email", "test@example.com")


def _write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return path


def _make_committed_repo(path: Path) -> str:
    path.mkdir(parents=True, exist_ok=True)
    _init_git_repo(path)
    _write_text(path / "src" / "app.py", "def main():\n    return 'v1'\n")
    _write_text(path / "README.md", "# Demo Repo\n")
    _git(path, "add", "src/app.py", "README.md")
    _git(path, "commit", "-m", "initial commit")
    return _git(path, "rev-parse", "HEAD").stdout.strip()


def _create_dir_link(link_path: Path, target_path: Path) -> bool:
    try:
        os.symlink(str(target_path), str(link_path), target_is_directory=True)
        return True
    except OSError:
        if os.name == "nt":
            proc = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
                capture_output=True,
                text=True,
                shell=False,
            )
            return proc.returncode == 0
        return False


class SandboxGuardsCLITests(unittest.TestCase):
    def test_req05_non_git_and_unborn_head_zero_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Non-git directory nested inside an enclosing git repo (no upward walk-up!)
            enclosing = root / "enclosing"
            _make_committed_repo(enclosing)
            nested = enclosing / "nested-nongit"
            nested.mkdir()
            _write_text(nested / "hello.txt", "hi\n")
            before_listing = sorted(p.name for p in nested.iterdir())

            p_nongit = _run_cli_subprocess("sandbox", "create", "--repo", str(nested))
            self.assertEqual(p_nongit.returncode, 3, msg=p_nongit.stdout)
            env_nongit = json.loads(p_nongit.stdout)
            self.assertFalse(env_nongit["ok"])
            self.assertEqual(env_nongit["error"]["code"], "ERR_NOT_GIT_REPO")
            self.assertFalse((nested / ".reverse-learn").exists())
            self.assertEqual(sorted(p.name for p in nested.iterdir()), before_listing)

            # Unborn HEAD (0 commits)
            unborn = root / "unborn-repo"
            unborn.mkdir()
            _init_git_repo(unborn)
            exclude_file = unborn / ".git" / "info" / "exclude"
            before_exclude = exclude_file.read_bytes() if exclude_file.exists() else None

            p_unborn = _run_cli("sandbox", "create", "--repo", str(unborn))
            self.assertEqual(p_unborn.returncode, 3, msg=p_unborn.stdout)
            env_unborn = json.loads(p_unborn.stdout)
            self.assertFalse(env_unborn["ok"])
            self.assertEqual(env_unborn["error"]["code"], "ERR_UNBORN_HEAD")
            self.assertFalse((unborn / ".reverse-learn").exists())
            after_exclude = exclude_file.read_bytes() if exclude_file.exists() else None
            self.assertEqual(after_exclude, before_exclude)

            # Missing repo directory
            p_missing = _run_cli("sandbox", "create", "--repo", str(root / "does-not-exist"))
            self.assertEqual(p_missing.returncode, 3, msg=p_missing.stdout)
            self.assertEqual(json.loads(p_missing.stdout)["error"]["code"], "ERR_REPO_NOT_FOUND")

    def test_t03_worktree_pointer_guards_and_duplicate_create(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "guarded-repo"
            _make_committed_repo(repo)
            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # Duplicate create rejected
            self.assertEqual(_run_cli("sandbox", "create", "--repo", str(repo)).returncode, 0)
            p_dup = _run_cli("sandbox", "create", "--repo", str(repo))
            self.assertEqual(p_dup.returncode, 3, msg=p_dup.stdout)
            self.assertEqual(json.loads(p_dup.stdout)["error"]["code"], "ERR_SANDBOX_EXISTS")
            self.assertEqual(_run_cli("sandbox", "remove", "--repo", str(repo)).returncode, 0)

            # 1. Spoofed .git/ DIRECTORY
            (sandbox_dir / ".git").mkdir(parents=True)
            precious = _write_text(sandbox_dir / "precious.txt", "do not delete\n")
            for action in ("reset", "remove", "status"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                self.assertTrue(precious.exists())
                self.assertEqual(precious.read_text(encoding="utf-8"), "do not delete\n")

            # 2. Missing .git pointer file
            (sandbox_dir / ".git").rmdir()
            for action in ("reset", "remove", "status"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                self.assertTrue(precious.exists())

            # 3. Forged .git pointer pointing at parent .git
            _write_text(sandbox_dir / ".git", "gitdir: ../../.git\n")
            for action in ("reset", "remove", "status"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                self.assertTrue(precious.exists())

            # 4. Forged .git pointer pointing at foreign repo's .git/worktrees/fake
            foreign = root / "foreign-repo"
            _make_committed_repo(foreign)
            foreign_wt = foreign / ".git" / "worktrees" / "fake"
            foreign_wt.mkdir(parents=True)
            _write_text(sandbox_dir / ".git", f"gitdir: {foreign_wt.as_posix()}\n")
            for action in ("reset", "remove", "status"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                self.assertTrue(precious.exists())

            # 5. Symlink/junction at .reverse-learn/sandbox refused
            outside_target = root / "outside-dir"
            outside_target.mkdir()
            outside_sentinel = _write_text(outside_target / "keep.txt", "safe\n")
            (sandbox_dir / ".git").unlink()
            precious.unlink()
            sandbox_dir.rmdir()
            if _create_dir_link(sandbox_dir, outside_target):
                p_create_link = _run_cli("sandbox", "create", "--repo", str(repo))
                self.assertEqual(p_create_link.returncode, 3, msg=p_create_link.stdout)
                self.assertEqual(json.loads(p_create_link.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                for action in ("reset", "remove", "status"):
                    proc = _run_cli("sandbox", action, "--repo", str(repo))
                    self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
                    self.assertTrue(outside_sentinel.exists())
            else:
                self.fail("Expected symlink or NTFS junction creation to succeed on this host")

            # 6. Symlink/junction at .reverse-learn refused
            rl_repo = root / "symlink-rl-repo"
            _make_committed_repo(rl_repo)
            if _create_dir_link(rl_repo / ".reverse-learn", outside_target):
                p_rl = _run_cli("sandbox", "create", "--repo", str(rl_repo))
                self.assertEqual(p_rl.returncode, 2, msg=p_rl.stdout)
                self.assertEqual(json.loads(p_rl.stdout)["error"]["code"], "ERR_PATH_OUTSIDE_REPO")
            else:
                self.fail("Expected symlink or NTFS junction creation to succeed on this host")

    def test_review_regressions_sibling_swap_meta_corrupt_stash_fail_and_porcelain_z(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "reg-repo"
            head_sha = _make_committed_repo(repo)
            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # 1. git stash create non-zero failure fails loudly (never drops dirty edits)
            def _fake_stash_fail(r, args, *, timeout=15, check=True):
                if args[:2] == ["stash", "create"]:
                    return 1, "", "fatal: unmerged index"
                if args[:3] == ["rev-parse", "--verify", "HEAD"]:
                    return 0, head_sha + "\n", ""
                if args[:2] == ["rev-parse", "--show-toplevel"]:
                    return 0, str(repo.resolve()) + "\n", ""
                return 0, "", ""

            with mock.patch.object(rl_tool, "run_git", side_effect=_fake_stash_fail):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_sandbox_create(repo)
                self.assertEqual(ctx.exception.code, "ERR_GIT_FAILED")
                self.assertEqual(ctx.exception.exit_code, 3)
            self.assertFalse(sandbox_dir.exists())

            # Create real sandbox + sibling linked worktree
            self.assertEqual(_run_cli("sandbox", "create", "--repo", str(repo)).returncode, 0)
            other_wt = root / "other-wt"
            _git(repo, "worktree", "add", "--detach", str(other_wt), head_sha)
            other_gitdir = _git(other_wt, "rev-parse", "--git-dir").stdout.strip()
            saved_ptr = (sandbox_dir / ".git").read_text(encoding="utf-8")

            # 2. Sibling linked-worktree gitdir pointer swap rejected by mutual back-pointer check
            dot_git_file = sandbox_dir / ".git"
            os.chmod(dot_git_file, 0o600)
            dot_git_file.unlink()
            _write_text(dot_git_file, f"gitdir: {other_gitdir}\n")
            for action in ("status", "reset", "remove"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 3, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")

            # Restore valid pointer
            dot_git_file.unlink()
            _write_text(dot_git_file, saved_ptr)
            _git(repo, "worktree", "remove", "--force", str(other_wt))

            # 3. _parse_porcelain_z preserves " -> ", quotes, and handles R/C rename pairs verbatim
            mod_z, untracked_z = rl_tool._parse_porcelain_z(
                '?? foo -> bar.txt\x00?? a"b.txt\x00R  new.txt\x00old.txt\x00 M src/app.py\x00?? .env\x00',
                {".env"},
            )
            self.assertEqual(untracked_z, ['a"b.txt', "foo -> bar.txt"])
            self.assertEqual(mod_z, ["new.txt", "src/app.py"])

            # 4. Corrupt .sandbox.meta fails loudly on status and reset (never silent fallback)
            meta_path = repo / ".reverse-learn" / ".sandbox.meta"
            valid_meta = meta_path.read_text(encoding="utf-8")
            _write_text(meta_path, "{corrupt json")
            for action in ("status", "reset"):
                proc = _run_cli("sandbox", action, "--repo", str(repo))
                self.assertEqual(proc.returncode, 2, msg=f"{action}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_CORRUPT_STATE")

            # 5. Missing .sandbox.meta (and no state.json) fails reset without moving to sandbox HEAD
            meta_path.unlink()
            _write_text(sandbox_dir / "src" / "app.py", "def main():\n    return 'moved'\n")
            _git(sandbox_dir, "add", "src/app.py")
            _git(sandbox_dir, "commit", "-m", "moved commit")
            moved_sha = _git(sandbox_dir, "rev-parse", "HEAD").stdout.strip()
            p_no_meta = _run_cli("sandbox", "reset", "--repo", str(repo))
            self.assertEqual(p_no_meta.returncode, 3, msg=p_no_meta.stdout)
            self.assertEqual(json.loads(p_no_meta.stdout)["error"]["code"], "ERR_SANDBOX_INVALID")
            self.assertEqual(_git(sandbox_dir, "rev-parse", "HEAD").stdout.strip(), moved_sha)

            # Restore meta for remove precondition test
            _write_text(meta_path, valid_meta)

            # 6. Corrupt state.json aborts remove BEFORE deleting sandbox or .sandbox.meta
            state_path = repo / ".reverse-learn" / "state.json"
            _write_text(state_path, "{bad json")
            p_rm_corrupt = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm_corrupt.returncode, 2, msg=p_rm_corrupt.stdout)
            self.assertEqual(json.loads(p_rm_corrupt.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            self.assertTrue(sandbox_dir.exists())
            self.assertTrue(meta_path.exists())

            # Clean up cleanly once state.json is removed
            state_path.unlink()
            p_rm_ok = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm_ok.returncode, 0, msg=p_rm_ok.stdout)

            # 7. Corrupt state.json on absent-sandbox remove preserves .sandbox.meta
            _write_text(meta_path, valid_meta)
            _write_text(state_path, "{bad json")
            p_rm_absent_corrupt = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm_absent_corrupt.returncode, 2, msg=p_rm_absent_corrupt.stdout)
            self.assertEqual(json.loads(p_rm_absent_corrupt.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            self.assertTrue(meta_path.exists())
            state_path.unlink()
            meta_path.unlink()

            # 8. Mid-copy os.write failure cleans up the partially created .env file
            _write_text(repo / ".env", "A=1\n")
            fake_sb = root / "fake-sb"
            fake_sb.mkdir()
            with mock.patch("os.write", side_effect=OSError("disk full")):
                with self.assertRaises(rl_tool.RLToolError) as ctx_cp:
                    rl_tool._copy_repo_env_files(repo, fake_sb)
                self.assertEqual(ctx_cp.exception.code, "ERR_IO_FAILED")
            self.assertFalse((fake_sb / ".env").exists())


if __name__ == "__main__":
    unittest.main()
