"""Seam and unit tests for rl_tool.py sandbox lifecycle, dirty snapshots, env/state sync, and timeout."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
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


class SandboxCLITests(unittest.TestCase):
    def test_clean_repo_full_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "clean-repo"
            head_sha = _make_committed_repo(repo)
            sandbox_dir = repo / ".reverse-learn" / "sandbox"

            # Create with lab-id
            p_create = _run_cli_subprocess("sandbox", "create", "--repo", str(repo), "--lab-id", "M01-auth")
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
            p_rm = _run_cli_subprocess("sandbox", "remove", "--repo", str(repo))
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


if __name__ == "__main__":
    unittest.main()
