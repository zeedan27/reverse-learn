"""TDD integration and unit tests for `rl_tool.py state` (Slice 3.4)."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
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


def _run_cli(*args: str, env_override: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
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


def _create_dir_link(link_path: Path, target_dir: Path) -> bool:
    try:
        os.symlink(str(target_dir), str(link_path), target_is_directory=True)
        return True
    except OSError:
        if os.name == "nt":
            proc = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link_path), str(target_dir)],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return proc.returncode == 0
        return False


class TestRLState(unittest.TestCase):
    def test_state_init_creates_defaults_and_preserves_existing_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo = root / "alpha-app"
            _make_committed_repo(repo)

            # First init creates profile.json, mastery.json, state.json, and git exclude entry.
            proc = _run_cli("state", "init", "--repo", str(repo), "--home-dir", str(home))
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

    def test_state_mastery_leitner_transitions_caps_and_redaction(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo = root / "gamma-app"
            repo.mkdir()

            # Invalid concept keys, levels, and blank --miss rejected with exit 2.
            for bad_concept in ("Auth.JWT", "nosub", "a..b", "a." + "b" * 80):
                with self.subTest(bad_concept=bad_concept):
                    proc = _run_cli(
                        "state",
                        "mastery",
                        "--repo",
                        str(repo),
                        "--home-dir",
                        str(home),
                        "--concept",
                        bad_concept,
                        "--level",
                        "2",
                    )
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SCHEMA_INVALID")

            for bad_level in ("-1", "4", "1.5"):
                with self.subTest(bad_level=bad_level):
                    proc = _run_cli(
                        "state",
                        "mastery",
                        "--repo",
                        str(repo),
                        "--home-dir",
                        str(home),
                        "--concept",
                        "auth.jwt-cookies",
                        "--level",
                        bad_level,
                    )
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_SCHEMA_INVALID")

            p_blank_miss = _run_cli(
                "state",
                "mastery",
                "--repo",
                str(repo),
                "--home-dir",
                str(home),
                "--concept",
                "auth.jwt-cookies",
                "--level",
                "1",
                "--miss",
                "   ",
            )
            self.assertEqual(p_blank_miss.returncode, 2, msg=p_blank_miss.stdout)
            self.assertEqual(json.loads(p_blank_miss.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            # Exact Leitner transitions with injected today=date(2026, 12, 20).
            fixed_today = date(2026, 12, 20)
            steps = [
                (2, 1, "2026-12-21"),
                (2, 2, "2026-12-23"),
                (3, 3, "2026-12-27"),
                (2, 4, "2027-01-03"),
                (3, 5, "2027-01-19"),
                (3, 5, "2027-01-19"),
                (1, 1, "2026-12-21"),
            ]
            for lvl, expected_box, expected_next in steps:
                res = rl_tool.run_state_mastery(
                    repo,
                    concept="auth.jwt-cookies",
                    level=lvl,
                    home_dir=home,
                    today=fixed_today,
                )
                self.assertEqual(res["entry"]["leitner_box"], expected_box)
                self.assertEqual(res["entry"]["next_review"], expected_next)

            # seen_in_repos deduplicated and capped at 50 entries.
            for idx in range(52):
                rdir = root / f"repo-{idx:02d}"
                rdir.mkdir(exist_ok=True)
                rl_tool.run_state_mastery(
                    rdir,
                    concept="db.indexing",
                    level=2,
                    home_dir=home,
                    today=fixed_today,
                )
            # Re-record duplicate latest repo.
            rl_tool.run_state_mastery(
                root / "repo-51",
                concept="db.indexing",
                level=3,
                home_dir=home,
                today=fixed_today,
            )

            mastery = json.loads((home / "mastery.json").read_text(encoding="utf-8"))
            seen = mastery["concepts"]["db.indexing"]["seen_in_repos"]
            self.assertEqual(len(seen), 50)
            self.assertEqual(len(set(seen)), 50)
            self.assertIn("repo-51", seen)
            self.assertNotIn("repo-00", seen)

            # recent_misses capped at 5, each <= 200 chars, secrets redacted before truncation.
            secret_a = "secret_tok_999999"
            secret_b = "sk-1234567890abcdef1234"
            for i in range(6):
                note = f"Miss #{i} Bearer {secret_a} key={secret_b} " + ("x" * 240)
                proc = _run_cli(
                    "state",
                    "mastery",
                    "--repo",
                    str(repo),
                    "--home-dir",
                    str(home),
                    "--concept",
                    "sec.redaction",
                    "--level",
                    "1",
                    "--miss",
                    note,
                )
                self.assertEqual(proc.returncode, 0, msg=proc.stdout)
                self.assertNotIn(secret_a, proc.stdout)
                self.assertNotIn(secret_b, proc.stdout)

            mastery_sec = json.loads((home / "mastery.json").read_text(encoding="utf-8"))
            misses = mastery_sec["concepts"]["sec.redaction"]["recent_misses"]
            self.assertEqual(len(misses), 5)
            for item in misses:
                self.assertLessEqual(len(item), 200)
                self.assertNotIn(secret_a, item)
                self.assertNotIn(secret_b, item)
                self.assertIn("[REDACTED]", item)
            self.assertTrue(misses[-1].startswith("Miss #5 "))

    def test_req06_cross_repo_mastery_transfer_and_due_reviews(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo_a = root / "repo-a"
            repo_b = root / "repo-b"
            repo_a.mkdir()
            repo_b.mkdir()

            # Repo A: master auth.jwt-cookies (due 2026-12-21), db.acid-isolation (due 2026-12-19), react.effects (level 1).
            rl_tool.run_state_mastery(
                repo_a, concept="auth.jwt-cookies", level=2, home_dir=home, today=date(2026, 12, 20)
            )
            rl_tool.run_state_mastery(
                repo_a, concept="db.acid-isolation", level=3, home_dir=home, today=date(2026, 12, 18)
            )
            rl_tool.run_state_mastery(
                repo_a, concept="react.effects", level=1, home_dir=home, today=date(2026, 12, 20)
            )

            # Repo B: record Repo-B-only concept nextjs.rsc (due 2026-12-25).
            rl_tool.run_state_mastery(
                repo_b, concept="nextjs.rsc", level=3, home_dir=home, today=date(2026, 12, 24)
            )

            # `state show` BEFORE `state init` is strictly read-only.
            p_show_pre = _run_cli("state", "show", "--repo", str(repo_b), "--home-dir", str(home))
            self.assertEqual(p_show_pre.returncode, 0, msg=p_show_pre.stdout)
            self.assertFalse((repo_b / ".reverse-learn").exists())
            d_pre = json.loads(p_show_pre.stdout)["data"]
            self.assertFalse(d_pre["initialized"])
            self.assertIsNone(d_pre["state"])
            self.assertEqual(d_pre["prior_mastered_concepts"], ["auth.jwt-cookies", "db.acid-isolation"])

            # `state init` on Repo B surfaces prior_mastered_concepts in state.json.
            p_init_b = _run_cli("state", "init", "--repo", str(repo_b), "--home-dir", str(home))
            self.assertEqual(p_init_b.returncode, 0, msg=p_init_b.stdout)
            state_b = json.loads((repo_b / ".reverse-learn" / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state_b["prior_mastered_concepts"], ["auth.jwt-cookies", "db.acid-isolation"])

            # `run_state_show` on 2026-12-21 lists due_reviews sorted by (next_review, concept).
            shown = rl_tool.run_state_show(repo_b, home_dir=home, today=date(2026, 12, 21))
            self.assertTrue(shown["initialized"])
            self.assertEqual(shown["prior_mastered_concepts"], ["auth.jwt-cookies", "db.acid-isolation"])
            due_pairs = [(d["concept"], d["next_review"]) for d in shown["due_reviews"]]
            self.assertEqual(
                due_pairs,
                [
                    ("db.acid-isolation", "2026-12-19"),
                    ("auth.jwt-cookies", "2026-12-21"),
                    ("react.effects", "2026-12-21"),
                ],
            )
            self.assertNotIn("nextjs.rsc", [d["concept"] for d in shown["due_reviews"]])

    def test_inv02_corrupt_state_forward_compat_and_atomic_write_failure(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "rl-home"
            repo = root / "delta-app"
            repo.mkdir()

            self.assertEqual(
                _run_cli("state", "init", "--repo", str(repo), "--home-dir", str(home)).returncode, 0
            )
            profile_path = home / "profile.json"
            mastery_path = home / "mastery.json"
            state_path = repo / ".reverse-learn" / "state.json"

            # Forward-compatibility: unknown additive top-level fields tolerated and preserved.
            for p in (profile_path, mastery_path, state_path):
                data = json.loads(p.read_text(encoding="utf-8"))
                data["future_flag"] = True
                p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

            self.assertEqual(
                _run_cli("state", "show", "--repo", str(repo), "--home-dir", str(home)).returncode, 0
            )
            self.assertEqual(
                _run_cli(
                    "state", "update", "--repo", str(repo), "--home-dir", str(home), "--phase", "2"
                ).returncode,
                0,
            )
            self.assertIs(json.loads(state_path.read_text(encoding="utf-8"))["future_flag"], True)

            # Corrupt / bad-version / NaN / wrong-type files exit 2 with ERR_CORRUPT_STATE.
            saved_state = state_path.read_text(encoding="utf-8")
            saved_profile = profile_path.read_text(encoding="utf-8")
            saved_mastery = mastery_path.read_text(encoding="utf-8")

            bad_payloads = [
                "{not json",
                json.dumps({"schema_version": 99}),
                json.dumps({"schema_version": True}),
                '{"schema_version": 1, "readiness_score": NaN}',
                '{"schema_version": 2, "schema_version": 1}',
            ]
            for bad in bad_payloads:
                state_path.write_text(bad, encoding="utf-8")
                proc = _run_cli("state", "show", "--repo", str(repo), "--home-dir", str(home))
                self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            state_path.write_text(saved_state, encoding="utf-8")

            profile_path.write_text('{"schema_version": 1, "known_languages": {}}', encoding="utf-8")
            p_bad_prof = _run_cli("state", "show", "--repo", str(repo), "--home-dir", str(home))
            self.assertEqual(p_bad_prof.returncode, 2, msg=p_bad_prof.stdout)
            self.assertEqual(json.loads(p_bad_prof.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            profile_path.write_text(saved_profile, encoding="utf-8")

            mastery_path.write_text('{"schema_version": 1, "concepts": []}', encoding="utf-8")
            p_bad_mast = _run_cli("state", "show", "--repo", str(repo), "--home-dir", str(home))
            self.assertEqual(p_bad_mast.returncode, 2, msg=p_bad_mast.stdout)
            self.assertEqual(json.loads(p_bad_mast.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            mastery_path.write_text(saved_mastery, encoding="utf-8")

            # Symlink/junction at home_dir or state.json rejected with exit 2.
            outside = root / "outside-dir"
            outside.mkdir()
            link_home = root / "link-home"
            if _create_dir_link(link_home, outside):
                p_lh = _run_cli("state", "show", "--repo", str(repo), "--home-dir", str(link_home))
                self.assertEqual(p_lh.returncode, 2, msg=p_lh.stdout)
                self.assertEqual(json.loads(p_lh.stdout)["error"]["code"], "ERR_UNSAFE_PATH")
            else:
                self.fail("Expected symlink or NTFS junction creation to succeed on this host")

            # Symlinked state.json / profile.json rejected with exit 2 (direct lstat/symlink mock if OS restricts file symlinks).
            with mock.patch.object(
                rl_tool,
                "_is_reparse_or_symlink",
                side_effect=lambda p: Path(p).name == "state.json",
            ):
                with self.assertRaises(rl_tool.RLToolError) as ctx_sl:
                    rl_tool.run_state_show(repo, home_dir=home)
                self.assertEqual(ctx_sl.exception.code, "ERR_PATH_OUTSIDE_REPO")
                self.assertEqual(ctx_sl.exception.exit_code, 2)

            # Corrupt .sandbox.meta on fresh init aborts BEFORE creating global profile.json / mastery.json.
            fresh_home = root / "fresh-home"
            fresh_repo = root / "fresh-meta-repo"
            (fresh_repo / ".reverse-learn").mkdir(parents=True)
            (fresh_repo / ".reverse-learn" / ".sandbox.meta").write_text("{corrupt", encoding="utf-8")
            p_meta_fail = _run_cli("state", "init", "--repo", str(fresh_repo), "--home-dir", str(fresh_home))
            self.assertEqual(p_meta_fail.returncode, 2, msg=p_meta_fail.stdout)
            self.assertEqual(json.loads(p_meta_fail.stdout)["error"]["code"], "ERR_CORRUPT_STATE")
            self.assertFalse((fresh_home / "profile.json").exists())
            self.assertFalse((fresh_home / "mastery.json").exists())

            # Symlinked/junctioned sandbox directory with valid .sandbox.meta must not set sandbox.active=True.
            link_sb_repo = root / "link-sb-repo"
            (link_sb_repo / ".reverse-learn").mkdir(parents=True)
            (link_sb_repo / ".reverse-learn" / ".sandbox.meta").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "lab_id": "M01",
                        "base_commit": "a" * 40,
                        "dirty_snapshot": False,
                        "copied_env_files": [],
                    }
                ),
                encoding="utf-8",
            )
            if _create_dir_link(link_sb_repo / ".reverse-learn" / "sandbox", outside):
                p_sb_link = _run_cli("state", "init", "--repo", str(link_sb_repo), "--home-dir", str(fresh_home))
                self.assertEqual(p_sb_link.returncode, 0, msg=p_sb_link.stdout)
                self.assertFalse(json.loads(p_sb_link.stdout)["data"]["state"]["sandbox"]["active"])
            else:
                self.fail("Expected symlink or NTFS junction creation to succeed on this host")

            # Overwrite when profile.json is a directory fails ERR_CORRUPT_STATE (exit 2).
            dir_home = root / "dir-home"
            (dir_home / "profile.json").mkdir(parents=True)
            p_dir_prof = _run_cli(
                "state", "init", "--repo", str(repo), "--home-dir", str(dir_home), "--overwrite"
            )
            self.assertEqual(p_dir_prof.returncode, 2, msg=p_dir_prof.stdout)
            self.assertEqual(json.loads(p_dir_prof.stdout)["error"]["code"], "ERR_CORRUPT_STATE")

            # Renamed repo directory keeps prior_mastered_concepts consistent with state["repo_name"].
            rl_tool.run_state_mastery(
                repo, concept="net.http-cookies", level=3, home_dir=home, today=date(2026, 12, 20)
            )
            renamed_dir = root / "renamed-delta"
            repo.rename(renamed_dir)
            upd_renamed = rl_tool.run_state_update(renamed_dir, home_dir=home, phase=1)
            shown_renamed = rl_tool.run_state_show(renamed_dir, home_dir=home, today=date(2026, 12, 20))
            self.assertEqual(
                upd_renamed["state"]["prior_mastered_concepts"],
                shown_renamed["prior_mastered_concepts"],
            )
            self.assertNotIn("net.http-cookies", upd_renamed["state"]["prior_mastered_concepts"])
            renamed_dir.rename(repo)

            # Simulated atomic write failure leaves prior valid files intact with zero leftover .tmp-* files.
            before_state_bytes = state_path.read_bytes()
            before_mastery_bytes = mastery_path.read_bytes()

            with mock.patch("os.replace", side_effect=OSError("boom")):
                with self.assertRaises(rl_tool.RLToolError) as ctx_s:
                    rl_tool.run_state_update(repo, home_dir=home, phase=5)
                self.assertEqual(ctx_s.exception.code, "ERR_IO_FAILED")
                self.assertEqual(ctx_s.exception.exit_code, 3)
            self.assertEqual(state_path.read_bytes(), before_state_bytes)
            self.assertEqual([p.name for p in state_path.parent.glob(".tmp-*")], [])

            with mock.patch("os.write", side_effect=OSError("disk full")):
                with self.assertRaises(rl_tool.RLToolError) as ctx_m:
                    rl_tool.run_state_mastery(
                        repo, concept="os.threads", level=2, home_dir=home, today=date(2026, 12, 20)
                    )
                self.assertEqual(ctx_m.exception.code, "ERR_IO_FAILED")
                self.assertEqual(ctx_m.exception.exit_code, 3)
            self.assertEqual(mastery_path.read_bytes(), before_mastery_bytes)
            self.assertEqual([p.name for p in home.glob(".tmp-*")], [])


if __name__ == "__main__":
    unittest.main()
