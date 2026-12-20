#!/usr/bin/env python3
"""Headless 5-state completeness, error actionability, and redaction regression tests.

Python >= 3.10 standard library unittest only. All tests isolate filesystem state
inside TemporaryDirectory() and never touch real ~/.reverse-learn, ~/.gemini, or ~/.claude.
"""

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
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
RL_TOOL_PATH = REPO_ROOT / "skills" / "reverse-learn" / "scripts" / "rl_tool.py"
CHECK_TOOL_PATH = REPO_ROOT / "tools" / "check.py"
INSTALL_TOOL_PATH = REPO_ROOT / "tools" / "install.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rl_tool = _load_module("rl_tool_5states", RL_TOOL_PATH)
check_tool = _load_module("check_tool_5states", CHECK_TOOL_PATH)
install_tool = _load_module("install_tool_5states", INSTALL_TOOL_PATH)


def _run_cli_subprocess(script: Path, *args: str, env_override: dict[str, str] | None = None) -> tuple[int, dict, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if env_override:
        env.update(env_override)
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=15,
        shell=False,
    )
    stdout = proc.stdout.strip()
    payload = json.loads(stdout)
    return proc.returncode, payload, proc.stdout


def _run_cli(script: Path, *args: str, env_override: dict[str, str] | None = None) -> tuple[int, dict, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    env_ctx = mock.patch.dict(os.environ, env_override) if env_override else contextlib.nullcontext()
    with env_ctx, contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
        try:
            if script == RL_TOOL_PATH:
                rc = rl_tool.main(list(args))
            elif script == CHECK_TOOL_PATH:
                rc = check_tool.main(list(args), repo_root=REPO_ROOT)
            elif script == INSTALL_TOOL_PATH:
                rc = install_tool.main(list(args), repo_root=REPO_ROOT)
            else:
                raise AssertionError(f"Unsupported CLI script: {script}")
        except SystemExit as exc:
            rc = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
    raw = stdout_buf.getvalue()
    payload = json.loads(raw.strip())
    return rc, payload, raw


def _run_help(script: Path, *args: str) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, str(script), *args, "--help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=15,
        shell=False,
    )
    return proc.returncode, proc.stdout


class CLI5StateCompletenessTests(unittest.TestCase):
    def test_state1_empty_and_uninitialized_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            empty_repo = base / "empty-repo"
            empty_repo.mkdir()
            home_dir = base / "home"
            home_dir.mkdir()

            rc_show, show_payload, _ = _run_cli_subprocess(
                RL_TOOL_PATH, "state", "show", "--repo", str(empty_repo), "--home-dir", str(home_dir)
            )
            self.assertEqual(rc_show, 0, msg=show_payload)
            self.assertIs(show_payload["ok"], True)
            self.assertIs(show_payload["data"]["initialized"], False)
            self.assertIsNone(show_payload["data"]["state"])
            self.assertIsNone(show_payload["data"]["profile"])
            self.assertEqual(show_payload["data"]["due_reviews"], [])
            self.assertEqual(show_payload["data"]["prior_mastered_concepts"], [])
            self.assertEqual(list(empty_repo.iterdir()), [])
            self.assertEqual(list(home_dir.iterdir()), [])

            rc_recon, recon_payload, _ = _run_cli(RL_TOOL_PATH, "recon", "--repo", str(empty_repo))
            self.assertEqual(rc_recon, 0, msg=recon_payload)
            self.assertEqual(recon_payload["data"]["files_scanned"], 0)
            self.assertEqual(recon_payload["data"]["total_loc"], 0)
            self.assertIs(recon_payload["data"]["is_git_repo"], False)
            self.assertEqual(recon_payload["data"]["recon_path"], ".reverse-learn/recon.json")

            rc_sb_nongit, sb_nongit, _ = _run_cli(RL_TOOL_PATH, "sandbox", "create", "--repo", str(empty_repo))
            self.assertEqual(rc_sb_nongit, 3, msg=sb_nongit)
            self.assertEqual(sb_nongit["error"]["code"], "ERR_NOT_GIT_REPO")
            self.assertIn("git init", sb_nongit["error"]["message"])
            self.assertIn("static", sb_nongit["error"]["message"].lower())
            self.assertFalse((empty_repo / ".reverse-learn" / "sandbox").exists())

            unborn = base / "unborn-git"
            unborn.mkdir()
            subprocess.run(["git", "init"], cwd=str(unborn), check=True, capture_output=True, shell=False)
            rc_unborn, unborn_payload, _ = _run_cli(RL_TOOL_PATH, "sandbox", "create", "--repo", str(unborn))
            self.assertEqual(rc_unborn, 3, msg=unborn_payload)
            self.assertEqual(unborn_payload["error"]["code"], "ERR_UNBORN_HEAD")
            self.assertIn("initial commit", unborn_payload["error"]["message"].lower())
            self.assertFalse((unborn / ".reverse-learn").exists())

            rc_cite, cite_payload, _ = _run_cli(
                RL_TOOL_PATH, "verify-cite", "--repo", str(empty_repo), "--target", ".", "--require-citations"
            )
            self.assertEqual(rc_cite, 1, msg=cite_payload)
            self.assertEqual(cite_payload["error"]["code"], "ERR_BROKEN_CITATIONS")
            self.assertEqual(cite_payload["error"]["details"]["broken"][0]["reason"], "NO_CITATIONS_FOUND")
            self.assertIn("error.details.broken", cite_payload["error"]["message"])
            self.assertIn("verify-cite", cite_payload["error"]["message"])

    def test_state2_and_3_resume_and_help_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home_dir = base / "home"
            repo_a = base / "repo-a"
            repo_b = base / "repo-b"
            repo_a.mkdir()
            repo_b.mkdir()

            rc_init_a, init_a, _ = _run_cli(
                RL_TOOL_PATH, "state", "init", "--repo", str(repo_a), "--home-dir", str(home_dir)
            )
            self.assertEqual(rc_init_a, 0, msg=init_a)
            rc_m, m_payload, _ = _run_cli(
                RL_TOOL_PATH,
                "state",
                "mastery",
                "--repo",
                str(repo_a),
                "--concept",
                "auth.jwt-cookies",
                "--level",
                "2",
                "--home-dir",
                str(home_dir),
            )
            self.assertEqual(rc_m, 0, msg=m_payload)

            rc_init_b, init_b, _ = _run_cli(
                RL_TOOL_PATH, "state", "init", "--repo", str(repo_b), "--home-dir", str(home_dir)
            )
            self.assertEqual(rc_init_b, 0, msg=init_b)
            rc_upd, upd_payload, _ = _run_cli(
                RL_TOOL_PATH,
                "state",
                "update",
                "--repo",
                str(repo_b),
                "--home-dir",
                str(home_dir),
                "--phase",
                "5",
                "--register-module",
                "M01:0:Auth",
                "--unlock-module",
                "M01",
                "--active-module",
                "M01",
            )
            self.assertEqual(rc_upd, 0, msg=upd_payload)

            show_data = rl_tool.run_state_show(repo_b, home_dir=home_dir, today=date(2099, 1, 1))
            self.assertIs(show_data["initialized"], True)
            self.assertEqual(show_data["state"]["active_module"], "M01")
            self.assertIn("auth.jwt-cookies", show_data["prior_mastered_concepts"])
            self.assertEqual(len(show_data["due_reviews"]), 1)
            self.assertEqual(show_data["due_reviews"][0]["concept"], "auth.jwt-cookies")

        for script, sub_args in (
            (RL_TOOL_PATH, ()),
            (RL_TOOL_PATH, ("recon",)),
            (RL_TOOL_PATH, ("verify-cite",)),
            (RL_TOOL_PATH, ("sandbox",)),
            (RL_TOOL_PATH, ("state",)),
            (CHECK_TOOL_PATH, ()),
            (INSTALL_TOOL_PATH, ()),
        ):
            with self.subTest(script=script.name, args=sub_args):
                rc, help_out = _run_help(script, *sub_args)
                self.assertEqual(rc, 0, msg=help_out)
                if not sub_args:
                    self.assertIn("Exit codes", help_out)

    def test_state4_partial_error_and_truncation_guidance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            (repo / "src").mkdir()
            (repo / "src" / "a.py").write_text("line1\nline2\n", encoding="utf-8")
            (repo / "notes.md").write_text(
                "Valid `src/a.py:L1` and broken `src/a.py:L99`.\n",
                encoding="utf-8",
            )

            with mock.patch.object(
                rl_tool.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(cmd=["git", "status"], timeout=15),
            ):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_git(repo, ["status"])
                self.assertEqual(ctx.exception.code, "ERR_GIT_TIMEOUT")
                self.assertEqual(ctx.exception.exit_code, 3)
                self.assertIn("sandbox status", ctx.exception.message)

            rc_cite, cite_payload, _ = _run_cli(
                RL_TOOL_PATH, "verify-cite", "--repo", str(repo), "--target", "notes.md"
            )
            self.assertEqual(rc_cite, 1, msg=cite_payload)
            self.assertEqual(cite_payload["error"]["code"], "ERR_BROKEN_CITATIONS")
            details = cite_payload["error"]["details"]
            self.assertEqual(details["checked_count"], 2)
            self.assertEqual(details["broken_count"], 1)
            self.assertEqual(details["broken"][0]["artifact"], "notes.md")
            self.assertIn("error.details.broken", cite_payload["error"]["message"])
            self.assertIn("verify-cite", cite_payload["error"]["message"])

            dest1 = Path(tmp) / "dest1" / "reverse-learn"
            dest2 = Path(tmp) / "dest2" / "reverse-learn"
            orig_copy = install_tool._install_copy
            calls = {"n": 0}

            def _fail_second(source_resolved, dest_path, existing_kind):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise install_tool._InstallError(3, "ERR_IO_FAILED", "simulated disk full")
                return orig_copy(source_resolved, dest_path, existing_kind)

            with (
                mock.patch.object(
                    install_tool,
                    "_resolve_targets",
                    return_value=[("antigravity", dest1), ("claude", dest2)],
                ),
                mock.patch.object(install_tool, "_install_copy", side_effect=_fail_second),
            ):
                rc_inst, inst_payload = install_tool.run_install(REPO_ROOT, target="all", mode="copy")

            self.assertEqual(rc_inst, 3, msg=inst_payload)
            self.assertEqual(inst_payload["error"]["code"], "ERR_IO_FAILED")
            self.assertEqual(len(inst_payload["error"]["details"]["completed_results"]), 1)
            self.assertIn("completed_results", inst_payload["error"]["message"])
            self.assertIn("--uninstall", inst_payload["error"]["message"])

            # Partial-operation hint must survive > 4000-char OSError messages too.
            dest3 = Path(tmp) / "dest3" / "reverse-learn"
            dest4 = Path(tmp) / "dest4" / "reverse-learn"
            os_calls = {"n": 0}

            def _fail_second_long_os(source_resolved, dest_path, existing_kind):
                os_calls["n"] += 1
                if os_calls["n"] == 2:
                    raise OSError("disk full " + ("x" * 5000))
                return orig_copy(source_resolved, dest_path, existing_kind)

            with (
                mock.patch.object(
                    install_tool,
                    "_resolve_targets",
                    return_value=[("antigravity", dest3), ("claude", dest4)],
                ),
                mock.patch.object(install_tool, "_install_copy", side_effect=_fail_second_long_os),
            ):
                rc_inst_os, inst_os_payload = install_tool.run_install(REPO_ROOT, target="all", mode="copy")

            self.assertEqual(rc_inst_os, 3, msg=inst_os_payload)
            self.assertEqual(len(inst_os_payload["error"]["details"]["completed_results"]), 1)
            self.assertIn("completed_results", inst_os_payload["error"]["message"])
            self.assertIn("--uninstall", inst_os_payload["error"]["message"])
            self.assertLessEqual(len(inst_os_payload["error"]["message"]), install_tool.MAX_ERROR_SNIPPET_CHARS)

    def test_state5_fatal_security_redaction_and_zero_traceback(self) -> None:
        secret = "sk-secretvalue1234567890"
        bearer_secret = "superbearertoken987654"
        gh_pat = "github_pat_1234567890ABCDEFGHIJKLMN"

        # 1. rl_tool invalid flag with secret -> exit 2, redacted JSON, --help hint
        rc_rl_arg, rl_arg_payload, rl_arg_raw = _run_cli(RL_TOOL_PATH, "recon", "--repo", ".", f"--unknown={secret}")
        self.assertEqual(rc_rl_arg, 2, msg=rl_arg_payload)
        self.assertEqual(rl_arg_payload["error"]["code"], "ERR_INVALID_ARGS")
        self.assertNotIn(secret, rl_arg_raw)
        self.assertIn("[REDACTED]", rl_arg_payload["error"]["message"])
        self.assertIn("--help", rl_arg_payload["error"]["message"])

        # 1b. rl_tool main() empty --repo must carry remediation (not shadowed by bare string)
        buf_empty = io.StringIO()
        with redirect_stdout(buf_empty):
            rc_empty = rl_tool.main(["recon", "--repo", "   "])
        empty_payload = json.loads(buf_empty.getvalue())
        self.assertEqual(rc_empty, 2, msg=empty_payload)
        self.assertEqual(empty_payload["error"]["code"], "ERR_INVALID_ARGS")
        self.assertIn("--repo", empty_payload["error"]["message"])

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()

            # 2. rl_tool state show when Path.home() raises RuntimeError -> exit 3 ERR_IO_FAILED
            buf = io.StringIO()
            env_clean = {k: v for k, v in os.environ.items() if k != "REVERSE_LEARN_HOME"}
            with (
                mock.patch.dict(os.environ, env_clean, clear=True),
                mock.patch.object(rl_tool.Path, "home", side_effect=RuntimeError("no home")),
                redirect_stdout(buf),
            ):
                rc_home = rl_tool.main(["state", "show", "--repo", str(repo)])
            home_payload = json.loads(buf.getvalue())
            self.assertEqual(rc_home, 3, msg=home_payload)
            self.assertEqual(home_payload["error"]["code"], "ERR_IO_FAILED")
            self.assertIn("--home-dir", home_payload["error"]["message"])
            self.assertIn("REVERSE_LEARN_HOME", home_payload["error"]["message"])

            # 3. rl_tool corrupt state.json -> exit 2 ERR_CORRUPT_STATE warns --overwrite resets all 3 files
            home_dir = Path(tmp) / "home"
            rl_tool.run_state_init(repo, home_dir=home_dir)
            prof_path = home_dir / "profile.json"
            prof_data = json.loads(prof_path.read_text(encoding="utf-8"))
            prof_data["known_languages"]["Rust"] = "beginner"
            prof_path.write_text(json.dumps(prof_data), encoding="utf-8")
            rl_tool.run_state_mastery(repo, concept="auth.jwt-cookies", level=2, home_dir=home_dir)
            state_path = repo / ".reverse-learn" / "state.json"
            state_path.write_text("{corrupt json", encoding="utf-8")
            rc_corrupt, corrupt_payload, _ = _run_cli(
                RL_TOOL_PATH, "state", "show", "--repo", str(repo), "--home-dir", str(home_dir)
            )
            self.assertEqual(rc_corrupt, 2, msg=corrupt_payload)
            self.assertEqual(corrupt_payload["error"]["code"], "ERR_CORRUPT_STATE")
            self.assertIn("state init", corrupt_payload["error"]["message"])
            self.assertIn("resets all three", corrupt_payload["error"]["message"])
            # Following the non-destructive recovery (move corrupt file, re-init without --overwrite) preserves profile & mastery.
            state_path.rename(state_path.with_suffix(".json.bak"))
            rc_recover, recover_payload, _ = _run_cli(
                RL_TOOL_PATH, "state", "init", "--repo", str(repo), "--home-dir", str(home_dir)
            )
            self.assertEqual(rc_recover, 0, msg=recover_payload)
            prof_after = json.loads(prof_path.read_text(encoding="utf-8"))
            self.assertEqual(prof_after["known_languages"]["Rust"], "beginner")
            mastery_after = json.loads((home_dir / "mastery.json").read_text(encoding="utf-8"))
            self.assertIn("auth.jwt-cookies", mastery_after["concepts"])

            # 4. rl_tool main() catches unexpected OSError -> exit 3 redacted ERR_IO_FAILED (no traceback)
            buf_os = io.StringIO()
            with (
                mock.patch.object(rl_tool, "run_recon", side_effect=OSError(f"boom token={secret}")),
                redirect_stdout(buf_os),
            ):
                rc_os = rl_tool.main(["recon", "--repo", str(repo)])
            os_raw = buf_os.getvalue()
            os_payload = json.loads(os_raw)
            self.assertEqual(rc_os, 3, msg=os_payload)
            self.assertEqual(os_payload["error"]["code"], "ERR_IO_FAILED")
            self.assertNotIn(secret, os_raw)
            self.assertIn("[REDACTED]", os_payload["error"]["message"])
            self.assertNotIn("Traceback", os_raw)

            # 5. tools/check.py invalid flag with secret -> exit 2, redacted JSON, --help hint
            rc_ck_arg, ck_arg_payload, ck_arg_raw = _run_cli(CHECK_TOOL_PATH, f"--bad={secret}")
            self.assertEqual(rc_ck_arg, 2, msg=ck_arg_payload)
            self.assertEqual(ck_arg_payload["error"]["code"], "ERR_INVALID_ARGS")
            self.assertNotIn(secret, ck_arg_raw)
            self.assertIn("[REDACTED", ck_arg_payload["error"]["message"])
            self.assertIn("--help", ck_arg_payload["error"]["message"])

            # 6. tools/check.py handles resolve() OSError & main() RuntimeError -> exit 3 ERR_IO_FAILED
            bad_root = mock.Mock(spec=Path)
            bad_root.resolve.side_effect = OSError("cannot resolve root")
            rc_ck_io, ck_io_payload = check_tool.run_checks(bad_root, lint_only=True)
            self.assertEqual(rc_ck_io, 3, msg=ck_io_payload)
            self.assertEqual(ck_io_payload["error"]["code"], "ERR_IO_FAILED")

            buf_ck_rt = io.StringIO()
            with (
                mock.patch.object(check_tool, "run_checks", side_effect=RuntimeError("boom")),
                redirect_stdout(buf_ck_rt),
            ):
                rc_ck_rt = check_tool.main(["--lint-only"], repo_root=repo)
            ck_rt_payload = json.loads(buf_ck_rt.getvalue())
            self.assertEqual(rc_ck_rt, 3, msg=ck_rt_payload)
            self.assertEqual(ck_rt_payload["error"]["code"], "ERR_IO_FAILED")

            # 6b. tools/check.py _check_layout_and_budgets handles extra.is_file() OSError gracefully
            scan_root = Path(tmp) / "scan-err"
            skill_sub = scan_root / "skills" / "reverse-learn"
            skill_sub.mkdir(parents=True)
            extra_md = skill_sub / "extra.md"
            extra_md.write_text("# hi\n", encoding="utf-8")
            orig_is_file = Path.is_file

            def _is_file_boom(self_p: Path) -> bool:
                if self_p == extra_md:
                    raise OSError("perm denied")
                return orig_is_file(self_p)

            scan_issues: list[dict[str, str]] = []
            with mock.patch.object(Path, "is_file", _is_file_boom):
                check_tool._check_layout_and_budgets(skill_sub, skill_sub.resolve(), scan_issues)
            self.assertTrue(any("Unable to inspect path" in i["message"] for i in scan_issues), msg=scan_issues)

            # 6c. Harmonized redaction across all 3 tools (quoted Bearer, escaped quote, gho_, short sk-) & check._add_issue
            samples = [
                ('Bearer "mysecret999"', "mysecret999"),
                ('Bearer "foo\\"bar"', "bar"),
                ("Bearer 'foo\\'bar'", "bar"),
                ('MY_TOKEN="foo\\"bar"', "bar"),
                ('{"api_key": "supersecretvalue"}', "supersecretvalue"),
                ('{"MY_TOKEN": "supersecretvalue"}', "supersecretvalue"),
                ("{'secret': 'supersecretvalue'}", "supersecretvalue"),
                ("gho_1234567890abcdef1234", "gho_1234567890abcdef1234"),
                ("sk-123456789012", "sk-123456789012"),
            ]
            for raw_text, needle in samples:
                for label, fn in (
                    ("rl_tool", rl_tool.redact_secrets),
                    ("check", check_tool._redact_secrets),
                    ("install", install_tool._redact_secrets),
                ):
                    with self.subTest(tool=label, sample=raw_text):
                        self.assertNotIn(needle, fn(raw_text))

            issue_sink: list[dict[str, str]] = []
            check_tool._add_issue(issue_sink, "frontmatter", "SKILL.md", f"Invalid YAML: token={secret}")
            self.assertNotIn(secret, issue_sink[0]["message"])

            # 7. tools/check.py ERR_CHECK_FAILED message points to error.details.issues and tools/check.py
            empty_check_root = Path(tmp) / "empty-check"
            empty_check_root.mkdir()
            rc_ck_fail, ck_fail_payload = check_tool.run_checks(empty_check_root, lint_only=True)
            self.assertEqual(rc_ck_fail, 1, msg=ck_fail_payload)
            self.assertEqual(ck_fail_payload["error"]["code"], "ERR_CHECK_FAILED")
            self.assertIn("error.details.issues", ck_fail_payload["error"]["message"])
            self.assertIn("tools/check.py", ck_fail_payload["error"]["message"])

            # 8. tools/install.py invalid flag with secret -> exit 2, redacted JSON, --help hint
            rc_in_arg, in_arg_payload, in_arg_raw = _run_cli_subprocess(INSTALL_TOOL_PATH, f"--bad={secret}")
            self.assertEqual(rc_in_arg, 2, msg=in_arg_payload)
            self.assertEqual(in_arg_payload["error"]["code"], "ERR_INVALID_ARGS")
            self.assertNotIn(secret, in_arg_raw)
            self.assertIn("[REDACTED", in_arg_payload["error"]["message"])
            self.assertIn("--help", in_arg_payload["error"]["message"])

            # 9. tools/install.py _error_envelope redacts secrets recursively inside details
            env_err = install_tool._error_envelope(
                "ERR_IO_FAILED",
                "install failed",
                details={
                    "token_leak": gh_pat,
                    "nested": [{"auth": f"Bearer {bearer_secret}"}],
                },
            )
            serialized = json.dumps(env_err)
            self.assertNotIn(gh_pat, serialized)
            self.assertNotIn(bearer_secret, serialized)
            self.assertIn("[REDACTED", serialized)

            # 10. tools/install.py refusing unrelated directory without SKILL.md -> --dest-root hint
            unrelated_root = Path(tmp) / "unrelated"
            unrelated_skill = unrelated_root / "reverse-learn"
            unrelated_skill.mkdir(parents=True)
            (unrelated_skill / "README.txt").write_text("user data", encoding="utf-8")
            rc_unrel, unrel_payload, _ = _run_cli(
                INSTALL_TOOL_PATH, "--dest-root", str(unrelated_root), "--uninstall"
            )
            self.assertEqual(rc_unrel, 2, msg=unrel_payload)
            self.assertEqual(unrel_payload["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertIn("--dest-root", unrel_payload["error"]["message"])


if __name__ == "__main__":
    unittest.main()
