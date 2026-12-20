"""TDD integration and unit tests for rl_tool.py state mastery, REQ-06 transfer, and INV-02 safety."""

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
from datetime import date
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
RL_TOOL_PATH = REPO_ROOT / "skills" / "reverse-learn" / "scripts" / "rl_tool.py"


def _load_rl_tool():
    spec = importlib.util.spec_from_file_location("rl_tool_state_mastery_test", RL_TOOL_PATH)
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


class TestRLStateMastery(unittest.TestCase):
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
            p_show_pre = _run_cli_subprocess("state", "show", "--repo", str(repo_b), "--home-dir", str(home))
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
