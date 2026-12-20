"""TDD integration and unit tests for rl_tool.py state init and update."""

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

REPO_ROOT = Path(__file__).resolve().parent.parent
RL_TOOL_PATH = REPO_ROOT / "skills" / "reverse-learn" / "scripts" / "rl_tool.py"


def _load_rl_tool():
    spec = importlib.util.spec_from_file_location("rl_tool_state_test", RL_TOOL_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_RL_TOOL_CLI = _load_rl_tool()


def _run_cli_subprocess(
    *args: str, env_override: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if env_override:
        env.update(env_override)
    return subprocess.run(
        [sys.executable, str(RL_TOOL_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=30,
    )


def _run_cli(*args: str, env_override: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    env_ctx = mock.patch.dict(os.environ, env_override) if env_override else contextlib.nullcontext()
    with env_ctx, contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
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
        check=True,
        timeout=15,
    )


def _make_committed_repo(repo: Path) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "initial commit")
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


class TestRLState(unittest.TestCase):
    def test_state_init_creates_defaults_and_preserves_existing_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo = root / "alpha-app"
            _make_committed_repo(repo)

            # First init creates profile.json, mastery.json, state.json, and git exclude entry.
            proc = _run_cli_subprocess("state", "init", "--repo", str(repo), "--home-dir", str(home))
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)
            env = json.loads(proc.stdout)
            self.assertTrue(env["ok"])
            self.assertEqual(env["command"], "state")
            self.assertEqual(env["data"]["action"], "init")

            profile_path = home / "profile.json"
            mastery_path = home / "mastery.json"
            state_path = repo / ".reverse-learn" / "state.json"
            self.assertTrue(profile_path.is_file())
            self.assertTrue(mastery_path.is_file())
            self.assertTrue(state_path.is_file())

            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            self.assertEqual(profile["schema_version"], 1)
            self.assertEqual(
                profile["known_languages"],
                {
                    "Java": "university-intermediate",
                    "C": "university-intermediate",
                    "C++": "university-intermediate",
                    "Python": "university-intermediate",
                },
            )
            self.assertEqual(profile["default_mode"], "standard")

            mastery = json.loads(mastery_path.read_text(encoding="utf-8"))
            self.assertEqual(mastery["schema_version"], 1)
            self.assertEqual(mastery["concepts"], {})

            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(state["schema_version"], 1)
            self.assertEqual(state["repo_name"], "alpha-app")
            self.assertEqual(state["mode"], "standard")
            self.assertEqual(state["current_phase"], 0)
            self.assertIsNone(state["active_module"])
            self.assertEqual(state["readiness_score"], 0.0)
            self.assertEqual(state["golden_paths"], [])
            self.assertEqual(state["modules"], [])
            self.assertEqual(state["prior_mastered_concepts"], [])
            self.assertFalse(state["sandbox"]["active"])

            exclude_text = (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertIn(".reverse-learn/", exclude_text.splitlines())

            # Mutate profile/mastery/state, then re-run init WITHOUT --overwrite: must preserve!
            profile["default_mode"] = "cram"
            profile["custom_note"] = "keep-me"
            profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")

            mastery["concepts"]["http.stateless"] = {
                "level": 2,
                "leitner_box": 2,
                "next_review": "2026-12-23",
                "seen_in_repos": ["other-repo"],
                "recent_misses": [],
                "updated_at": "2026-12-20T00:00:00Z",
            }
            mastery_path.write_text(json.dumps(mastery, indent=2) + "\n", encoding="utf-8")

            state["current_phase"] = 4
            state["golden_paths"] = ["auth-flow"]
            state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

            proc_preserve = _run_cli("state", "init", "--repo", str(repo), "--home-dir", str(home))
            self.assertEqual(proc_preserve.returncode, 0, msg=proc_preserve.stdout)
            profile_after = json.loads(profile_path.read_text(encoding="utf-8"))
            self.assertEqual(profile_after["default_mode"], "cram")
            self.assertEqual(profile_after["custom_note"], "keep-me")
            mastery_after = json.loads(mastery_path.read_text(encoding="utf-8"))
            self.assertIn("http.stateless", mastery_after["concepts"])
            state_after = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(state_after["current_phase"], 4)
            self.assertEqual(state_after["golden_paths"], ["auth-flow"])
            self.assertEqual(state_after["prior_mastered_concepts"], ["http.stateless"])

            # Re-run init WITH --overwrite resets profile/mastery/state cleanly.
            proc_ow = _run_cli(
                "state",
                "init",
                "--repo",
                str(repo),
                "--home-dir",
                str(home),
                "--mode",
                "cram",
                "--deadline",
                "2027-01-15",
                "--overwrite",
            )
            self.assertEqual(proc_ow.returncode, 0, msg=proc_ow.stdout)
            self.assertNotIn("custom_note", json.loads(profile_path.read_text(encoding="utf-8")))
            self.assertEqual(json.loads(mastery_path.read_text(encoding="utf-8"))["concepts"], {})
            state_ow = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(state_ow["current_phase"], 0)
            self.assertEqual(state_ow["mode"], "cram")
            self.assertEqual(state_ow["deadline"], "2027-01-15")
            self.assertEqual(state_ow["golden_paths"], [])

            # Non-git repo + REVERSE_LEARN_HOME env var override.
            env_home = root / "env-home"
            non_git = root / "plain-dir"
            non_git.mkdir()
            proc_env = _run_cli(
                "state",
                "init",
                "--repo",
                str(non_git),
                env_override={"REVERSE_LEARN_HOME": str(env_home)},
            )
            self.assertEqual(proc_env.returncode, 0, msg=proc_env.stdout)
            self.assertTrue((env_home / "profile.json").is_file())
            self.assertTrue((non_git / ".reverse-learn" / "state.json").is_file())

    def test_state_update_validates_all_flags_and_preserves_state_on_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo = root / "beta-app"
            repo.mkdir()

            # Update before init fails exit 2.
            p_uninit = _run_cli(
                "state", "update", "--repo", str(repo), "--home-dir", str(home), "--phase", "1"
            )
            self.assertEqual(p_uninit.returncode, 2, msg=p_uninit.stdout)
            self.assertEqual(json.loads(p_uninit.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            self.assertEqual(
                _run_cli("state", "init", "--repo", str(repo), "--home-dir", str(home)).returncode, 0
            )
            state_path = repo / ".reverse-learn" / "state.json"

            # Valid update across all flags (including secret redaction in --run-cmd and dedup).
            secret_tok = "sk-1234567890abcdef1234"
            p_ok = _run_cli(
                "state",
                "update",
                "--repo",
                str(repo),
                "--home-dir",
                str(home),
                "--phase",
                "3",
                "--mode",
                "cram",
                "--deadline",
                "2027-01-15",
                "--readiness",
                "0.8",
                "--demo-runnable",
                "true",
                "--run-cmd",
                f"npm run dev --token={secret_tok}",
                "--add-golden-path",
                "auth-login",
                "--add-golden-path",
                "auth-login",
                "--register-module",
                "M01:0:Auth: JWT & Cookies",
                "--unlock-module",
                "M01",
                "--active-module",
                "M01",
                "--complete-module",
                "M01:0.9",
            )
            self.assertEqual(p_ok.returncode, 0, msg=p_ok.stdout)
            self.assertNotIn(secret_tok, p_ok.stdout)

            updated = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(updated["current_phase"], 3)
            self.assertEqual(updated["mode"], "cram")
            self.assertEqual(updated["deadline"], "2027-01-15")
            self.assertEqual(updated["readiness_score"], 0.8)
            self.assertIs(updated["demo_runnable"], True)
            self.assertNotIn(secret_tok, updated["run_command"])
            self.assertIn("[REDACTED]", updated["run_command"])
            self.assertEqual(updated["golden_paths"], ["auth-login"])
            self.assertEqual(updated["active_module"], "M01")
            self.assertEqual(
                updated["modules"],
                [
                    {
                        "id": "M01",
                        "title": "Auth: JWT & Cookies",
                        "tier": 0,
                        "status": "completed",
                        "score": 0.9,
                    }
                ],
            )

            # Re-unlocking completed module must not regress status; upsert preserves status/score.
            p_upsert = _run_cli(
                "state",
                "update",
                "--repo",
                str(repo),
                "--home-dir",
                str(home),
                "--register-module",
                "M01:1:Auth: JWT & Refresh",
                "--unlock-module",
                "M01",
            )
            self.assertEqual(p_upsert.returncode, 0, msg=p_upsert.stdout)
            upserted = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(
                upserted["modules"],
                [
                    {
                        "id": "M01",
                        "title": "Auth: JWT & Refresh",
                        "tier": 1,
                        "status": "completed",
                        "score": 0.9,
                    }
                ],
            )

            # Python API rejects bool values (bool is a subclass of int).
            rl_tool = _load_rl_tool()
            for kwargs in ({"phase": True}, {"readiness": False}):
                with self.assertRaises(rl_tool.RLToolError) as ctx_b:
                    rl_tool.run_state_update(repo, home_dir=home, **kwargs)
                self.assertEqual(ctx_b.exception.code, "ERR_SCHEMA_INVALID")
                self.assertEqual(ctx_b.exception.exit_code, 2)
            with self.assertRaises(rl_tool.RLToolError) as ctx_lvl:
                rl_tool.run_state_mastery(repo, concept="auth.jwt-cookies", level=True, home_dir=home)
            self.assertEqual(ctx_lvl.exception.code, "ERR_SCHEMA_INVALID")
            self.assertEqual(ctx_lvl.exception.exit_code, 2)

            before_bytes = state_path.read_bytes()

            invalid_cases = [
                (["--phase", "-1"], "ERR_SCHEMA_INVALID"),
                (["--phase", "7"], "ERR_SCHEMA_INVALID"),
                (["--phase", "1.5"], "ERR_SCHEMA_INVALID"),
                (["--mode", "turbo"], "ERR_SCHEMA_INVALID"),
                (["--deadline", "2026-02-30"], "ERR_SCHEMA_INVALID"),
                (["--deadline", "2026/01/01"], "ERR_SCHEMA_INVALID"),
                (["--readiness", "-0.1"], "ERR_SCHEMA_INVALID"),
                (["--readiness", "1.01"], "ERR_SCHEMA_INVALID"),
                (["--readiness", "nan"], "ERR_SCHEMA_INVALID"),
                (["--readiness", "inf"], "ERR_SCHEMA_INVALID"),
                (["--demo-runnable", "maybe"], "ERR_SCHEMA_INVALID"),
                (["--register-module", "M02:3:BadTier"], "ERR_SCHEMA_INVALID"),
                (["--register-module", "bad/id:0:X"], "ERR_SCHEMA_INVALID"),
                (["--unlock-module", "M99"], "ERR_SCHEMA_INVALID"),
                (["--complete-module", "M01:1.5"], "ERR_SCHEMA_INVALID"),
                (["--complete-module", "M99:0.5"], "ERR_SCHEMA_INVALID"),
                ([], "ERR_INVALID_ARGS"),
            ]
            for extra_args, expected_code in invalid_cases:
                with self.subTest(extra_args=extra_args):
                    proc = _run_cli(
                        "state", "update", "--repo", str(repo), "--home-dir", str(home), *extra_args
                    )
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], expected_code)
                    self.assertEqual(state_path.read_bytes(), before_bytes)


if __name__ == "__main__":
    unittest.main()
