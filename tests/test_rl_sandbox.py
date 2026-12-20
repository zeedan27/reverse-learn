"""Seam and unit tests for rl_tool.py sandbox subcommand (Slice 3.3)."""

from __future__ import annotations

import importlib.util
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


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RL_TOOL_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        shell=False,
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


class SandboxCLITests(unittest.TestCase):
    def test_clean_repo_full_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "clean-repo"
            head_sha = _make_committed_repo(repo)
            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # Create with lab-id
            p_create = _run_cli("sandbox", "create", "--repo", str(repo), "--lab-id", "M01-auth")
            self.assertEqual(p_create.returncode, 0, msg=f"stdout={p_create.stdout}\nstderr={p_create.stderr}")
            env_create = json.loads(p_create.stdout)
            self.assertTrue(env_create["ok"])
            self.assertEqual(env_create["command"], "sandbox")
            self.assertEqual(env_create["data"]["action"], "create")
            self.assertEqual(env_create["data"]["lab_id"], "M01-auth")
            self.assertEqual(env_create["data"]["base_commit"], head_sha)
            self.assertFalse(env_create["data"]["dirty_snapshot"])
            self.assertEqual(env_create["data"]["copied_env_count"], 0)
            self.assertEqual(env_create["data"]["path"], ".reverse-learn/sandbox")
            self.assertTrue((sandbox_dir / ".git").is_file())
            self.assertEqual(_git(repo, "status", "--porcelain").stdout, "")

            # Status clean
            p_status = _run_cli("sandbox", "status", "--repo", str(repo))
            self.assertEqual(p_status.returncode, 0, msg=p_status.stdout)
            d_status = json.loads(p_status.stdout)["data"]
            self.assertTrue(d_status["active"])
            self.assertFalse(d_status["has_changes"])
            self.assertFalse(d_status["dirty_snapshot"])
            self.assertEqual(d_status["lab_id"], "M01-auth")
            self.assertEqual(d_status["base_commit"], head_sha)
            self.assertEqual(d_status["sandbox_head"], head_sha)
            self.assertEqual(d_status["modified_files"], [])
            self.assertEqual(d_status["untracked_files"], [])

            # Mutate tracked file, create untracked file, and make a commit inside sandbox
            _write_text(sandbox_dir / "src" / "app.py", "def main():\n    return 'broken-lab'\n")
            _write_text(sandbox_dir / "scratch.txt", "temp note\n")
            _git(sandbox_dir, "add", "src/app.py")
            _git(sandbox_dir, "commit", "-m", "sandbox mutation")
            _write_text(sandbox_dir / "src" / "app.py", "def main():\n    return 'broken-again'\n")

            p_dirty = _run_cli("sandbox", "status", "--repo", str(repo))
            self.assertEqual(p_dirty.returncode, 0, msg=p_dirty.stdout)
            d_dirty = json.loads(p_dirty.stdout)["data"]
            self.assertTrue(d_dirty["has_changes"])
            self.assertIn("src/app.py", d_dirty["modified_files"])
            self.assertIn("scratch.txt", d_dirty["untracked_files"])
            self.assertNotEqual(d_dirty["sandbox_head"], head_sha)

            # Reset restores original tracked file, removes untracked, resets HEAD back to base_commit
            p_reset = _run_cli("sandbox", "reset", "--repo", str(repo))
            self.assertEqual(p_reset.returncode, 0, msg=p_reset.stdout)
            d_reset = json.loads(p_reset.stdout)["data"]
            self.assertEqual(d_reset["action"], "reset")
            self.assertEqual(d_reset["base_commit"], head_sha)
            self.assertEqual(
                (sandbox_dir / "src" / "app.py").read_text(encoding="utf-8"),
                "def main():\n    return 'v1'\n",
            )
            self.assertFalse((sandbox_dir / "scratch.txt").exists())

            p_after_reset = _run_cli("sandbox", "status", "--repo", str(repo))
            self.assertEqual(p_after_reset.returncode, 0, msg=p_after_reset.stdout)
            d_after_reset = json.loads(p_after_reset.stdout)["data"]
            self.assertFalse(d_after_reset["has_changes"])
            self.assertEqual(d_after_reset["sandbox_head"], head_sha)

            # Remove sandbox
            p_rm = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm.returncode, 0, msg=p_rm.stdout)
            d_rm = json.loads(p_rm.stdout)["data"]
            self.assertEqual(d_rm["action"], "remove")
            self.assertTrue(d_rm["removed"])
            self.assertFalse(d_rm["already_absent"])
            self.assertFalse(sandbox_dir.exists())

            # Second remove is idempotent
            p_rm2 = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm2.returncode, 0, msg=p_rm2.stdout)
            d_rm2 = json.loads(p_rm2.stdout)["data"]
            self.assertFalse(d_rm2["removed"])
            self.assertTrue(d_rm2["already_absent"])

            # Status when absent
            p_absent = _run_cli("sandbox", "status", "--repo", str(repo))
            self.assertEqual(p_absent.returncode, 0, msg=p_absent.stdout)
            d_absent = json.loads(p_absent.stdout)["data"]
            self.assertFalse(d_absent["active"])
            self.assertFalse(d_absent["has_changes"])
            self.assertIsNone(d_absent["lab_id"])
            self.assertIsNone(d_absent["base_commit"])

            # Parent working tree stayed completely clean and exclude has single entry
            self.assertEqual(_git(repo, "status", "--porcelain").stdout, "")
            exclude_file = repo / ".git" / "info" / "exclude"
            lines = [ln.strip() for ln in exclude_file.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(lines.count(".reverse-learn/"), 1)

    def test_req04_dirty_working_tree_snapshot_preserves_parent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "dirty-repo"
            head_sha = _make_committed_repo(repo)
            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # Unstaged tracked edit + staged new file + untracked file
            _write_text(repo / "src" / "app.py", "def main():\n    return 'dirty-unstaged'\n")
            _write_text(repo / "src" / "staged.py", "VALUE = 42\n")
            _git(repo, "add", "src/staged.py")
            _write_text(repo / "untracked.log", "keep me in parent\n")

            before_status = _git(repo, "status", "--porcelain").stdout
            before_app = (repo / "src" / "app.py").read_bytes()
            before_staged = (repo / "src" / "staged.py").read_bytes()
            before_untracked = (repo / "untracked.log").read_bytes()

            p_create = _run_cli("sandbox", "create", "--repo", str(repo))
            self.assertEqual(p_create.returncode, 0, msg=p_create.stdout)
            d_create = json.loads(p_create.stdout)["data"]
            self.assertTrue(d_create["dirty_snapshot"])
            self.assertNotEqual(d_create["base_commit"], head_sha)

            # Sandbox contains both dirty tracked modification and staged file (normalize CRLF for Windows autocrlf)
            self.assertEqual((sandbox_dir / "src" / "app.py").read_bytes().replace(b"\r\n", b"\n"), before_app)
            self.assertEqual((sandbox_dir / "src" / "staged.py").read_bytes().replace(b"\r\n", b"\n"), before_staged)
            # Parent unchanged
            self.assertEqual(_git(repo, "status", "--porcelain").stdout, before_status)

            # Edit inside sandbox, reset restores the DIRTY SNAPSHOT (not old HEAD)
            _write_text(sandbox_dir / "src" / "app.py", "def main():\n    return 'sandbox-overwrite'\n")
            _write_text(sandbox_dir / "lab_extra.txt", "remove on reset\n")
            p_reset = _run_cli("sandbox", "reset", "--repo", str(repo))
            self.assertEqual(p_reset.returncode, 0, msg=p_reset.stdout)
            self.assertEqual((sandbox_dir / "src" / "app.py").read_bytes().replace(b"\r\n", b"\n"), before_app)
            self.assertEqual((sandbox_dir / "src" / "staged.py").read_bytes().replace(b"\r\n", b"\n"), before_staged)
            self.assertFalse((sandbox_dir / "lab_extra.txt").exists())

            # Remove preserves parent byte-for-byte
            p_rm = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm.returncode, 0, msg=p_rm.stdout)
            self.assertEqual(_git(repo, "status", "--porcelain").stdout, before_status)
            self.assertEqual((repo / "src" / "app.py").read_bytes(), before_app)
            self.assertEqual((repo / "src" / "staged.py").read_bytes(), before_staged)
            self.assertEqual((repo / "untracked.log").read_bytes(), before_untracked)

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

            p_nongit = _run_cli("sandbox", "create", "--repo", str(nested))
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

    def test_t02_copy_env_and_t04_lab_id_and_state_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "env-repo"
            _make_committed_repo(repo)
            env_content = "SECRET_TOKEN=CANARY_SANDBOX_999\n"
            local_content = "DB_PASS=CANARY_LOCAL_888\n"
            _write_text(repo / ".env", env_content)
            _write_text(repo / ".env.local", local_content)
            _write_text(repo / ".env.example", "SECRET_TOKEN=\nDB_PASS=\n")
            _git(repo, "add", ".env.example")
            _git(repo, "commit", "-m", "add env example")
            head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # Unsafe --lab-id values rejected with zero mutations
            for bad_id in ("", "-bad", "../escape", "a/b", "foo;rm", "a" * 65, "lab:ads"):
                proc = _run_cli("sandbox", "create", "--repo", str(repo), "--lab-id", bad_id)
                self.assertEqual(proc.returncode, 2, msg=f"bad_id={bad_id!r}: {proc.stdout}")
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_INVALID_ARGS")
                self.assertFalse((repo / ".reverse-learn").exists())

            # Default create does NOT copy .env files
            p_no_env = _run_cli("sandbox", "create", "--repo", str(repo))
            self.assertEqual(p_no_env.returncode, 0, msg=p_no_env.stdout)
            self.assertEqual(json.loads(p_no_env.stdout)["data"]["copied_env_count"], 0)
            self.assertFalse((sandbox_dir / ".env").exists())
            self.assertFalse((sandbox_dir / ".env.local").exists())
            self.assertEqual(_run_cli("sandbox", "remove", "--repo", str(repo)).returncode, 0)

            # Corrupt state.json prevents worktree creation
            state_path = repo / ".reverse-learn" / "state.json"
            _write_text(state_path, "{not valid json")
            p_corrupt = _run_cli("sandbox", "create", "--repo", str(repo))
            self.assertEqual(p_corrupt.returncode, 2, msg=p_corrupt.stdout)
            self.assertEqual(json.loads(p_corrupt.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            self.assertFalse(sandbox_dir.exists())

            # Valid state.json syncs across create -> remove
            valid_state = {
                "schema_version": 1,
                "repo_name": "env-repo",
                "mode": "standard",
                "current_phase": 5,
                "active_module": "M01",
                "deadline": None,
                "demo_runnable": True,
                "run_command": None,
                "sandbox": {
                    "active": False,
                    "lab_id": None,
                    "base_commit": None,
                    "dirty_snapshot": False,
                    "path": ".reverse-learn/sandbox",
                },
                "golden_paths": [],
                "modules": [],
                "readiness_score": 0.0,
                "prior_mastered_concepts": [],
                "updated_at": "2026-12-20T00:00:00Z",
            }
            _write_text(state_path, json.dumps(valid_state, indent=2) + "\n")

            p_copy = _run_cli(
                "sandbox", "create", "--repo", str(repo), "--lab-id", "M02_env", "--copy-env"
            )
            self.assertEqual(p_copy.returncode, 0, msg=p_copy.stdout)
            d_copy = json.loads(p_copy.stdout)["data"]
            self.assertEqual(d_copy["copied_env_count"], 2)
            self.assertTrue((sandbox_dir / ".env").exists())
            self.assertTrue((sandbox_dir / ".env.local").exists())
            self.assertEqual((sandbox_dir / ".env").read_text(encoding="utf-8"), env_content)
            self.assertEqual((sandbox_dir / ".env.local").read_text(encoding="utf-8"), local_content)

            meta_text = (repo / ".reverse-learn" / ".sandbox.meta").read_text(encoding="utf-8")
            state_text = state_path.read_text(encoding="utf-8")
            for canary in ("CANARY_SANDBOX_999", "CANARY_LOCAL_888"):
                self.assertNotIn(canary, p_copy.stdout)
                self.assertNotIn(canary, p_copy.stderr)
                self.assertNotIn(canary, meta_text)
                self.assertNotIn(canary, state_text)

            state_after_create = json.loads(state_text)
            self.assertEqual(
                state_after_create["sandbox"],
                {
                    "active": True,
                    "lab_id": "M02_env",
                    "base_commit": head_sha,
                    "dirty_snapshot": False,
                    "path": ".reverse-learn/sandbox",
                },
            )

            # Status reports clean despite copied .env files
            p_status = _run_cli("sandbox", "status", "--repo", str(repo))
            self.assertEqual(p_status.returncode, 0, msg=p_status.stdout)
            self.assertFalse(json.loads(p_status.stdout)["data"]["has_changes"])

            # Reset keeps copied .env files while removing lab untracked files
            _write_text(sandbox_dir / "lab_junk.txt", "clean me\n")
            self.assertEqual(_run_cli("sandbox", "reset", "--repo", str(repo)).returncode, 0)
            self.assertFalse((sandbox_dir / "lab_junk.txt").exists())
            self.assertTrue((sandbox_dir / ".env").exists())
            self.assertTrue((sandbox_dir / ".env.local").exists())

            # Remove deletes sandbox .env files, resets state.json.sandbox, leaves parent intact
            p_rm = _run_cli("sandbox", "remove", "--repo", str(repo))
            self.assertEqual(p_rm.returncode, 0, msg=p_rm.stdout)
            self.assertFalse(sandbox_dir.exists())
            self.assertEqual((repo / ".env").read_text(encoding="utf-8"), env_content)
            self.assertEqual((repo / ".env.local").read_text(encoding="utf-8"), local_content)
            state_after_rm = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(
                state_after_rm["sandbox"],
                {
                    "active": False,
                    "lab_id": None,
                    "base_commit": None,
                    "dirty_snapshot": False,
                    "path": ".reverse-learn/sandbox",
                },
            )

    def test_inv03_run_git_timeout_and_shell_false(self) -> None:
        rl_tool = _load_rl_tool()
        self.assertLessEqual(rl_tool.DEFAULT_GIT_TIMEOUT, 15)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            timeout_err = subprocess.TimeoutExpired(cmd=["git", "status"], timeout=15)
            with mock.patch("subprocess.run", side_effect=timeout_err) as run_mock:
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_git(repo, ["status"])
                self.assertEqual(ctx.exception.code, "ERR_GIT_TIMEOUT")
                self.assertEqual(ctx.exception.exit_code, 3)
                _, kwargs = run_mock.call_args
                self.assertFalse(kwargs["shell"])
                self.assertEqual(kwargs["cwd"], str(repo))
                self.assertLessEqual(kwargs["timeout"], 15)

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
