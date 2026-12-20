"""Seam and fixture tests for tools/check.py canonical quality gate."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECK_TOOL_PATH = REPO_ROOT / "tools" / "check.py"
REAL_QUICK_VALIDATE = REPO_ROOT / ".agents" / "skills" / "skill-creator" / "scripts" / "quick_validate.py"

VALID_DESCRIPTION = (
    "Transforms a user-owned, AI-built software repository into an active "
    "CS-to-Production study course and interview defense lab."
)

VALID_SKILL_MD = (
    "---\n"
    "name: reverse-learn\n"
    f'description: "{VALID_DESCRIPTION}"\n'
    'compatibility: "Requires Python 3.10+ and Git 2.25+."\n'
    "---\n\n"
    "# Reverse-Learn\n\n"
    "See [Phase 0](references/phases/00-calibrate-and-recon.md) and [Tool](scripts/rl_tool.py).\n"
)

REQUIRED_RELATIVE_FILES = (
    "SKILL.md",
    "scripts/rl_tool.py",
    "references/phases/00-calibrate-and-recon.md",
    "references/phases/01-golden-paths.md",
    "references/phases/02-language-bridge.md",
    "references/phases/03-workflows-and-audit.md",
    "references/phases/04-syllabus-and-cram.md",
    "references/phases/05-teach-and-lab.md",
    "references/phases/06-interview-dojo.md",
    "references/bridges/cs-to-js-ts-react.md",
    "references/bridges/cs-to-python-web.md",
    "references/bridges/cs-to-rust-tauri.md",
    "references/workflows/pillars-security-cs-pivots.md",
    "references/resources/canonical-registry.md",
    "templates/SYLLABUS.template.md",
    "templates/DECISION_CARD.template.md",
    "templates/DEFENSE_SHEET.template.md",
    "evals/evals.json",
)


def _load_check_tool():
    spec = importlib.util.spec_from_file_location("check_tool", CHECK_TOOL_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Unable to load tools/check.py at {CHECK_TOOL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_tool"] = mod
    spec.loader.exec_module(mod)
    return mod


def _write_bytes(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _write_text(path: Path, text: str) -> Path:
    return _write_bytes(path, text.encode("utf-8"))


def _build_valid_repo_fixture(
    root: Path,
    *,
    include_quick_validate: bool = True,
    include_tests: bool = True,
) -> Path:
    skill_dir = root / "skills" / "reverse-learn"
    for rel in REQUIRED_RELATIVE_FILES:
        if rel == "SKILL.md":
            _write_text(skill_dir / rel, VALID_SKILL_MD)
        elif rel == "scripts/rl_tool.py":
            _write_text(skill_dir / rel, '"""Minimal rl_tool fixture."""\nVALUE = 1\n')
        elif rel == "evals/evals.json":
            payload = {
                "skill_name": "reverse-learn",
                "evals": [
                    {
                        "id": 1,
                        "prompt": "Help me study this repo.",
                        "expected_output": "Runs state show first.",
                        "files": ["SKILL.md"],
                        "expectations": ["Runs rl_tool.py state show --repo ."],
                    }
                ],
            }
            _write_text(skill_dir / rel, json.dumps(payload, indent=2) + "\n")
        else:
            _write_text(skill_dir / rel, f"# Fixture {Path(rel).stem}\n\nBody line.\n")

    if include_quick_validate and REAL_QUICK_VALIDATE.is_file():
        dst = root / ".agents" / "skills" / "skill-creator" / "scripts" / "quick_validate.py"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REAL_QUICK_VALIDATE, dst)

    if include_tests:
        marker_code = (
            "import os, pathlib, unittest\n\n"
            "class SampleTests(unittest.TestCase):\n"
            "    def test_marker(self):\n"
            "        val = os.environ.get('RL_FAST_CHECK', 'UNSET')\n"
            "        p = pathlib.Path(__file__).with_name('fast_marker.txt')\n"
            "        p.write_text(val, encoding='utf-8')\n"
            "        self.assertEqual(1 + 1, 2)\n"
        )
        _write_text(root / "tests" / "test_sample.py", marker_code)

    return root


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECK_TOOL_PATH), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        shell=False,
    )


class CheckToolTests(unittest.TestCase):
    def test_real_skill_package_passes_lint_only_cli(self) -> None:
        proc = _run_cli("--lint-only")
        self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        envelope = json.loads(proc.stdout)
        self.assertTrue(envelope["ok"])
        self.assertEqual(envelope["command"], "check")
        data = envelope["data"]
        self.assertEqual(data["mode"], "lint-only")
        self.assertTrue(data["checks"]["frontmatter"]["passed"])
        self.assertEqual(data["checks"]["frontmatter"]["quick_validate"], "passed")
        self.assertEqual(data["checks"]["package_layout_and_budgets"]["files_checked"], 18)
        self.assertEqual(data["checks"]["evals_schema"]["eval_count"], 6)
        self.assertTrue(data["checks"]["unittest"]["skipped"])

    def test_invalid_cli_args_returns_exit_2_json(self) -> None:
        proc = _run_cli("--unknown-flag")
        self.assertEqual(proc.returncode, 2, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        envelope = json.loads(proc.stdout)
        self.assertFalse(envelope["ok"])
        self.assertEqual(envelope["command"], "check")
        self.assertEqual(envelope["error"]["code"], "ERR_INVALID_ARGS")

    def test_req07_and_frontmatter_rejections(self) -> None:
        check_tool = _load_check_tool()
        cases = [
            (
                "angle_bracket_lt",
                VALID_SKILL_MD.replace(VALID_DESCRIPTION, VALID_DESCRIPTION + " <tag>"),
            ),
            (
                "angle_bracket_gt",
                VALID_SKILL_MD.replace(VALID_DESCRIPTION, VALID_DESCRIPTION + " a > b"),
            ),
            (
                "description_too_long",
                VALID_SKILL_MD.replace(VALID_DESCRIPTION, "a" * 1025),
            ),
            (
                "description_too_short",
                VALID_SKILL_MD.replace(VALID_DESCRIPTION, "Too short description."),
            ),
            (
                "skill_md_over_100_lines",
                VALID_SKILL_MD + ("Extra line.\n" * 100),
            ),
            (
                "non_ascii_em_dash",
                VALID_SKILL_MD + "Non-ASCII \u2014 dash.\n",
            ),
            (
                "unexpected_key",
                VALID_SKILL_MD.replace("name: reverse-learn\n", "name: reverse-learn\nauthor: test\n"),
            ),
            (
                "duplicate_top_level_key",
                VALID_SKILL_MD.replace("name: reverse-learn\n", "name: reverse-learn\nname: reverse-learn\n"),
            ),
            (
                "wrong_name",
                VALID_SKILL_MD.replace("name: reverse-learn\n", "name: other-skill\n"),
            ),
            (
                "compatibility_too_long",
                VALID_SKILL_MD.replace(
                    'compatibility: "Requires Python 3.10+ and Git 2.25+."',
                    f'compatibility: "{"x" * 501}"',
                ),
            ),
        ]

        for label, content in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    root = _build_valid_repo_fixture(Path(tmp))
                    _write_text(root / "skills" / "reverse-learn" / "SKILL.md", content)
                    rc, payload = check_tool.run_checks(root, lint_only=True)
                    self.assertEqual(rc, 1, msg=f"{label}: {payload}")
                    self.assertFalse(payload["ok"])
                    self.assertEqual(payload["error"]["code"], "ERR_CHECK_FAILED")

        with self.subTest(case="utf8_bom"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                _write_bytes(
                    root / "skills" / "reverse-learn" / "SKILL.md",
                    b"\xef\xbb\xbf" + VALID_SKILL_MD.encode("utf-8"),
                )
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)
                self.assertEqual(payload["error"]["code"], "ERR_CHECK_FAILED")

        with self.subTest(case="yaml_unicode_escape_angle_bracket_without_quick_validate"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                escaped = VALID_SKILL_MD.replace(
                    VALID_DESCRIPTION,
                    VALID_DESCRIPTION + r" \u003ctag\u003e",
                )
                _write_text(root / "skills" / "reverse-learn" / "SKILL.md", escaped)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)
                self.assertTrue(
                    any("REQ-07" in i["message"] for i in payload["error"]["details"]["issues"]),
                    msg=payload,
                )

        with self.subTest(case="yaml_block_scalar_with_comment_and_indented_dashes_passes"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                content = (
                    "---\n"
                    "name: reverse-learn\n"
                    "description: >- # folded description\n"
                    "  Transforms a user-owned, AI-built software repository into an active\n"
                    "  ---\n"
                    "  CS-to-Production study course and interview defense lab.\n"
                    "---\n\n"
                    "# Reverse-Learn\n"
                )
                _write_text(root / "skills" / "reverse-learn" / "SKILL.md", content)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 0, msg=payload)

        with self.subTest(case="yaml_malformed_nested_mapping_line_fails"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                content = VALID_SKILL_MD.replace(
                    "---\n\n",
                    "metadata:\n  - invalid-list-item\n---\n\n",
                )
                _write_text(root / "skills" / "reverse-learn" / "SKILL.md", content)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        with self.subTest(case="trojan_bidi_in_phase_md"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                phase_path = root / "skills" / "reverse-learn" / "references" / "phases" / "00-calibrate-and-recon.md"
                _write_text(phase_path, "# Phase 0\n\nHidden \u202e bidi char.\n")
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)
                self.assertEqual(payload["error"]["code"], "ERR_CHECK_FAILED")

    def test_layout_budgets_toc_links_and_evals_rejections(self) -> None:
        check_tool = _load_check_tool()

        # Phase file > 140 lines
        with self.subTest(case="phase_over_140_lines"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                phase = root / "skills" / "reverse-learn" / "references" / "phases" / "01-golden-paths.md"
                _write_text(phase, "# Phase 1\n" + ("line\n" * 140))
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        # Bridge file 160 lines without TOC -> fail; with valid TOC -> pass; 251 lines -> fail
        with self.subTest(case="bridge_160_without_toc_fails"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                bridge = root / "skills" / "reverse-learn" / "references" / "bridges" / "cs-to-python-web.md"
                _write_text(bridge, "# Bridge\n" + ("line\n" * 159))
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        with self.subTest(case="bridge_160_with_valid_toc_passes"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                bridge = root / "skills" / "reverse-learn" / "references" / "bridges" / "cs-to-python-web.md"
                body = "# Bridge\n\n## Contents\n- [Section One](#section-one)\n\n## Section One\n" + ("line\n" * 154)
                _write_text(bridge, body)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 0, msg=payload)

        with self.subTest(case="bridge_251_with_toc_fails"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                bridge = root / "skills" / "reverse-learn" / "references" / "bridges" / "cs-to-python-web.md"
                body = "# Bridge\n\n## Contents\n- [Section One](#section-one)\n\n## Section One\n" + ("line\n" * 245)
                _write_text(bridge, body)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        # Template budget & missing file
        with self.subTest(case="decision_card_over_80_lines"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                tpl = root / "skills" / "reverse-learn" / "templates" / "DECISION_CARD.template.md"
                _write_text(tpl, "# Card\n" + ("line\n" * 80))
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        with self.subTest(case="missing_required_file"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                (root / "skills" / "reverse-learn" / "templates" / "SYLLABUS.template.md").unlink()
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        # Link checks (broken, escaping, file://, broken anchor, UNC/drive/ADS/reserved/backslash)
        bad_links = [
            ("broken_relative", "[x](../does-not-exist.md)", "does not exist"),
            ("escaping_skill_root", "[x](../../../README.md)", "escapes skill directory"),
            ("file_uri", "[x](file:///C:/foo.md)", "disallowed"),
            ("broken_anchor", "[x](#missing-heading)", "Broken intra-file anchor"),
            ("unc_path", "[x](//server/share/a.md)", "disallowed"),
            ("drive_path", "[x](C:/Windows/win.ini)", "disallowed"),
            ("ads_colon", "[x](a.md:stream:$DATA)", "disallowed"),
            ("windows_reserved", "[x](CON.md)", "disallowed"),
            ("backslash_path", r"[x](..\phases\00-calibrate-and-recon.md)", "disallowed"),
            ("cross_file_bad_anchor", "[x](./00-calibrate-and-recon.md#no-such-anchor)", "Broken anchor"),
        ]
        for label, link_text, expected_substr in bad_links:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                    phase = root / "skills" / "reverse-learn" / "references" / "phases" / "02-language-bridge.md"
                    _write_text(phase, f"# Phase 2\n\nBad link: {link_text}\n")
                    rc, payload = check_tool.run_checks(root, lint_only=True)
                    self.assertEqual(rc, 1, msg=f"{label}: {payload}")
                    self.assertTrue(
                        any(expected_substr in i["message"] for i in payload["error"]["details"]["issues"]),
                        msg=f"{label}: expected {expected_substr!r} in {payload['error']['details']['issues']}",
                    )

        with self.subTest(case="backslash_in_inline_code_does_not_mask_following_link"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                phase = root / "skills" / "reverse-learn" / "references" / "phases" / "02-language-bridge.md"
                _write_text(phase, "# Phase 2\n\nExample `foo\\` [bad](../escape.md) `bar`\n")
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        with self.subTest(case="fenced_toc_does_not_satisfy_over_150_rule"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                bridge = root / "skills" / "reverse-learn" / "references" / "bridges" / "cs-to-python-web.md"
                body = (
                    "# Bridge\n\n```markdown\n## Contents\n- [Fake](#fake)\n```\n\n## Real\n"
                    + ("line\n" * 155)
                )
                _write_text(bridge, body)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)

        with self.subTest(case="dangling_or_dir_symlink_in_package_fails"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                extra_dir = root / "skills" / "reverse-learn" / "extra-link"
                target_dir = root / "outside"
                target_dir.mkdir(parents=True, exist_ok=True)
                try:
                    os.symlink(target_dir, extra_dir, target_is_directory=True)
                except OSError:
                    if os.name == "nt":
                        subprocess.run(
                            ["cmd", "/c", "mklink", "/J", str(extra_dir), str(target_dir)],
                            check=True,
                            capture_output=True,
                            shell=False,
                        )
                    else:
                        raise
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)
                self.assertTrue(
                    any("symlink/reparse" in i["message"].lower() for i in payload["error"]["details"]["issues"]),
                    msg=payload,
                )

        # Code fences and inline backticks ignored
        with self.subTest(case="links_inside_code_ignored"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                phase = root / "skills" / "reverse-learn" / "references" / "phases" / "02-language-bridge.md"
                _write_text(
                    phase,
                    "# Phase 2\n\n"
                    "Inline example: `[x](../nope.md)` and `file:///C:/x.md`.\n\n"
                    "```markdown\n"
                    "[ignored](../../../escape.md)\n"
                    "[ignored2](#nonexistent)\n"
                    "```\n",
                )
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 0, msg=payload)

        # Invalid evals.json cases
        bad_evals = [
            ("malformed_json", "{not valid json"),
            ("wrong_skill_name", json.dumps({"skill_name": "wrong", "evals": [{"id": 1, "prompt": "p", "expected_output": "e", "expectations": ["x"]}]})),
            ("duplicate_id", json.dumps({"skill_name": "reverse-learn", "evals": [
                {"id": 1, "prompt": "p", "expected_output": "e", "expectations": ["x"]},
                {"id": 1, "prompt": "p2", "expected_output": "e2", "expectations": ["y"]},
            ]})),
            ("bool_id", json.dumps({"skill_name": "reverse-learn", "evals": [{"id": True, "prompt": "p", "expected_output": "e", "expectations": ["x"]}]})),
            ("empty_expectations", json.dumps({"skill_name": "reverse-learn", "evals": [{"id": 1, "prompt": "p", "expected_output": "e", "expectations": []}]})),
            ("missing_eval_file", json.dumps({"skill_name": "reverse-learn", "evals": [{"id": 1, "prompt": "p", "expected_output": "e", "files": ["evals/missing.txt"], "expectations": ["x"]}]})),
            ("duplicate_json_key", '{"skill_name": "reverse-learn", "skill_name": "reverse-learn", "evals": []}'),
            ("nan_json_constant", '{"skill_name": "reverse-learn", "evals": [{"id": NaN, "prompt": "p", "expected_output": "e", "expectations": ["x"]}]}'),
        ]
        for label, raw in bad_evals:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False, include_tests=False)
                    _write_text(root / "skills" / "reverse-learn" / "evals" / "evals.json", raw)
                    rc, payload = check_tool.run_checks(root, lint_only=True)
                    self.assertEqual(rc, 1, msg=f"{label}: {payload}")

    def test_compileall_quick_validate_and_unittest_fast_vs_full(self) -> None:
        check_tool = _load_check_tool()

        with self.subTest(case="compileall_syntax_error"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                _write_text(root / "skills" / "reverse-learn" / "scripts" / "rl_tool.py", "def broken(:\n")
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 1, msg=payload)
                self.assertFalse(payload["error"]["details"]["checks"]["compileall"]["passed"])

        with self.subTest(case="quick_validate_skipped_when_absent"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                rc, payload = check_tool.run_checks(root, lint_only=True)
                self.assertEqual(rc, 0, msg=payload)
                self.assertEqual(payload["data"]["checks"]["frontmatter"]["quick_validate"], "skipped")

        with self.subTest(case="lint_only_precedence_over_fast"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                rc, payload = check_tool.run_checks(root, fast=True, lint_only=True)
                self.assertEqual(rc, 0, msg=payload)
                self.assertEqual(payload["data"]["mode"], "lint-only")
                self.assertTrue(payload["data"]["checks"]["unittest"]["skipped"])

        with self.subTest(case="fast_mode_runs_multiple_modules_concurrently"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                _write_text(
                    root / "tests" / "test_second.py",
                    "import os, pathlib, unittest\n\n"
                    "class SecondTests(unittest.TestCase):\n"
                    "    def test_second(self):\n"
                    "        pathlib.Path(__file__).with_name('second_marker.txt').write_text(\n"
                    "            os.environ.get('RL_FAST_CHECK', 'UNSET'), encoding='utf-8'\n"
                    "        )\n"
                    "        self.assertEqual(2 + 2, 4)\n",
                )
                rc, payload = check_tool.run_checks(root, fast=True, lint_only=False)
                self.assertEqual(rc, 0, msg=payload)
                self.assertEqual(payload["data"]["checks"]["unittest"]["modules_run"], 2)
                self.assertEqual((root / "tests" / "fast_marker.txt").read_text(encoding="utf-8"), "1")
                self.assertEqual((root / "tests" / "second_marker.txt").read_text(encoding="utf-8"), "1")

        with self.subTest(case="fast_mode_sets_rl_fast_check_1"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                rc, payload = check_tool.run_checks(root, fast=True, lint_only=False)
                self.assertEqual(rc, 0, msg=payload)
                self.assertTrue(payload["data"]["checks"]["unittest"]["fast"])
                marker = (root / "tests" / "fast_marker.txt").read_text(encoding="utf-8")
                self.assertEqual(marker, "1")

        with self.subTest(case="full_mode_pops_rl_fast_check"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                with mock.patch.dict(os.environ, {"RL_FAST_CHECK": "1"}):
                    rc, payload = check_tool.run_checks(root, fast=False, lint_only=False)
                self.assertEqual(rc, 0, msg=payload)
                self.assertFalse(payload["data"]["checks"]["unittest"]["fast"])
                marker = (root / "tests" / "fast_marker.txt").read_text(encoding="utf-8")
                self.assertEqual(marker, "UNSET")

        with self.subTest(case="full_mode_splits_benchmark_module_after_concurrent_pool"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                _write_text(
                    root / "tests" / "test_sample.py",
                    "import os, pathlib, time, unittest\n\n"
                    "class SampleTests(unittest.TestCase):\n"
                    "    def test_order(self):\n"
                    "        base = pathlib.Path(__file__).parent\n"
                    "        (base / 'sample_env.txt').write_text(os.environ.get('RL_FAST_CHECK', 'UNSET'), encoding='utf-8')\n"
                    "        time.sleep(0.05)\n"
                    "        (base / 'sample_done.txt').write_text(str(time.monotonic_ns()), encoding='utf-8')\n"
                    "        self.assertTrue(True)\n",
                )
                _write_text(
                    root / "tests" / "test_rl_recon.py",
                    "import os, pathlib, time, unittest\n\n"
                    "class ReconStubTests(unittest.TestCase):\n"
                    "    def test_order(self):\n"
                    "        base = pathlib.Path(__file__).parent\n"
                    "        (base / 'recon_start.txt').write_text(str(time.monotonic_ns()), encoding='utf-8')\n"
                    "        (base / 'recon_env.txt').write_text(os.environ.get('RL_FAST_CHECK', 'UNSET'), encoding='utf-8')\n"
                    "        self.assertTrue(True)\n",
                )
                with mock.patch.dict(os.environ, {"RL_FAST_CHECK": "1"}):
                    rc, payload = check_tool.run_checks(root, fast=False, lint_only=False)
                self.assertEqual(rc, 0, msg=payload)
                self.assertFalse(payload["data"]["checks"]["unittest"]["fast"])
                self.assertEqual(payload["data"]["checks"]["unittest"]["modules_run"], 2)
                self.assertEqual((root / "tests" / "sample_env.txt").read_text(encoding="utf-8"), "UNSET")
                self.assertEqual((root / "tests" / "recon_env.txt").read_text(encoding="utf-8"), "UNSET")
                sample_done = int((root / "tests" / "sample_done.txt").read_text(encoding="utf-8"))
                recon_start = int((root / "tests" / "recon_start.txt").read_text(encoding="utf-8"))
                self.assertGreaterEqual(recon_start, sample_done)

        with self.subTest(case="failing_unittest_returns_exit_1"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp))
                _write_text(
                    root / "tests" / "test_sample.py",
                    "import unittest\n\nclass FailTests(unittest.TestCase):\n    def test_fail(self):\n        self.assertEqual(1, 2)\n",
                )
                rc, payload = check_tool.run_checks(root, fast=True, lint_only=False)
                self.assertEqual(rc, 1, msg=payload)
                self.assertEqual(payload["error"]["code"], "ERR_CHECK_FAILED")
                self.assertFalse(payload["error"]["details"]["checks"]["unittest"]["passed"])

        with self.subTest(case="empty_tests_dir_fails_with_zero_modules_run"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                (root / "tests" / "test_sample.py").unlink()
                rc, payload = check_tool.run_checks(root, fast=True, lint_only=False)
                self.assertEqual(rc, 1, msg=payload)
                self.assertFalse(payload["error"]["details"]["checks"]["unittest"]["passed"])
                self.assertEqual(payload["error"]["details"]["checks"]["unittest"]["modules_run"], 0)

        with self.subTest(case="zero_tests_ran_exit_0_still_fails_python310_parity"):
            with tempfile.TemporaryDirectory() as tmp:
                root = _build_valid_repo_fixture(Path(tmp), include_quick_validate=False)
                with mock.patch.object(
                    check_tool,
                    "_run_unittest_module",
                    return_value=("test_*.py", 0, "\n----------------------------------------------------------------------\nRan 0 tests in 0.000s\n\nOK\n"),
                ):
                    rc, payload = check_tool.run_checks(root, fast=True, lint_only=False)
                self.assertEqual(rc, 1, msg=payload)
                self.assertFalse(payload["error"]["details"]["checks"]["unittest"]["passed"])


if __name__ == "__main__":
    unittest.main()
