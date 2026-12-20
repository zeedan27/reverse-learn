"""Seam and unit tests for rl_tool.py verify-cite (REQ-03, T-01, T-02)."""

from __future__ import annotations

import builtins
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


def _write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return path


def _snapshot_tree(root: Path) -> dict[str, tuple[int, bytes]]:
    snap: dict[str, tuple[int, bytes]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        for dname in dirnames:
            rel = (Path(dirpath) / dname).relative_to(root).as_posix() + "/"
            snap[rel] = (-1, b"")
        for fname in filenames:
            p = Path(dirpath) / fname
            rel = p.relative_to(root).as_posix()
            st = p.stat()
            snap[rel] = (st.st_mtime_ns, p.read_bytes())
    return snap


class VerifyCiteCLITests(unittest.TestCase):
    def test_valid_citations_inline_links_file_uri_and_ignored_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "valid-repo"
            _write_text(repo / "src" / "a.py", "line1\nline2\nline3\nline4\n")
            file_uri = (repo / "src" / "a.py").resolve().as_uri()
            doc = _write_text(
                repo / "docs" / "notes.md",
                "\n".join(
                    [
                        "# Notes",
                        "Single `src/a.py:L1` and range `src/a.py:L1-L3` on one line.",
                        "Duplicate check `src/a.py:L2`.",
                        "Relative link [a](src/a.py#L1-L3).",
                        "Nested bracket link [Auth [C]](src/a.py#L1-L2).",
                        f"Local URI [local]({file_uri}#L1-L3).",
                        "External ignored [gh](https://github.com/org/repo/blob/main/a.py#L999).",
                        "```md",
                        "Ignored code fence `fake/missing.py:L999`",
                        "```",
                        "~~~text",
                        "Ignored tilde fence [bad](nope/file.py#L1)",
                        "~~~",
                    ]
                )
                + "\n",
            )

            proc = _run_cli_subprocess("verify-cite", "--repo", str(repo), "--target", str(doc))
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            env = json.loads(proc.stdout)
            self.assertTrue(env["ok"])
            self.assertEqual(env["command"], "verify-cite")
            self.assertEqual(env["data"]["files_scanned"], 1)
            self.assertEqual(env["data"]["checked_count"], 6)
            self.assertEqual(env["data"]["broken_count"], 0)

    def test_directory_scan_md_json_require_citations_and_sandbox_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "dir-repo"
            _write_text(repo / "src" / "a.py", "def f():\n    return 1\n# end\n")
            _write_text(
                repo / ".reverse-learn" / "GOLDEN_PATHS.md",
                "## Overview\nEntry at `src/a.py:L1-L3` [C].\n",
            )
            _write_text(
                repo / ".reverse-learn" / "dojo" / "question-bank.json",
                json.dumps(
                    {
                        "schema_version": 1,
                        "questions": [
                            {
                                "id": "Q-01",
                                "citations": ["src/a.py:L1-L3"],
                                "question": "Walk through f()",
                            }
                        ],
                    },
                    indent=2,
                )
                + "\n",
            )
            # recon.json with ISO timestamps must not false-trigger.
            _write_text(
                repo / ".reverse-learn" / "recon.json",
                json.dumps(
                    {
                        "schema_version": 1,
                        "scanned_at": "2026-12-20T12:00:55Z",
                        "notes": "See time 12:00:55 and L1 reference",
                    },
                    indent=2,
                )
                + "\n",
            )
            # Sandbox artifact with broken citation MUST be skipped.
            _write_text(
                repo / ".reverse-learn" / "sandbox" / "README.md",
                "Broken sandbox ref `does/not/exist.py:L99`.\n",
            )

            proc = _run_cli(
                "verify-cite",
                "--repo",
                str(repo),
                "--target",
                ".reverse-learn",
                "--require-citations",
                "--check-tags",
            )
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            env = json.loads(proc.stdout)
            self.assertTrue(env["ok"])
            self.assertEqual(env["data"]["files_scanned"], 3)
            self.assertEqual(env["data"]["checked_count"], 2)
            self.assertEqual(env["data"]["broken_count"], 0)

            # Uncited artifact: fails with --require-citations, passes without it.
            uncited = _write_text(repo / "notes" / "empty.md", "# Plain notes\nNo code citations here.\n")
            proc_req = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", str(uncited), "--require-citations"
            )
            self.assertEqual(proc_req.returncode, 1, msg=proc_req.stdout)
            env_req = json.loads(proc_req.stdout)
            self.assertFalse(env_req["ok"])
            self.assertEqual(env_req["error"]["code"], "ERR_BROKEN_CITATIONS")
            self.assertEqual(env_req["error"]["details"]["broken"][0]["reason"], "NO_CITATIONS_FOUND")

            proc_opt = _run_cli("verify-cite", "--repo", str(repo), "--target", str(uncited))
            self.assertEqual(proc_opt.returncode, 0, msg=proc_opt.stdout)
            self.assertEqual(json.loads(proc_opt.stdout)["data"]["checked_count"], 0)

            # Broken citations inside question-bank.json "citations" (missing :L and out-of-range).
            bad_qb = _write_text(
                repo / ".reverse-learn" / "dojo" / "bad-bank.json",
                json.dumps(
                    {
                        "schema_version": 1,
                        "questions": [
                            {
                                "id": "Q-02",
                                "citations": [
                                    "src/a.py",
                                    "src/a.py:L1-L50",
                                ],
                            }
                        ],
                    },
                    indent=2,
                )
                + "\n",
            )
            proc_qb = _run_cli("verify-cite", "--repo", str(repo), "--target", str(bad_qb))
            self.assertEqual(proc_qb.returncode, 1, msg=proc_qb.stdout)
            broken = json.loads(proc_qb.stdout)["error"]["details"]["broken"]
            self.assertEqual(len(broken), 2)
            self.assertEqual(broken[0]["artifact"], ".reverse-learn/dojo/bad-bank.json")
            self.assertEqual(broken[0]["reason"], "INVALID_LINE_RANGE")
            self.assertEqual(broken[0]["artifact_line"], 7)
            self.assertEqual(broken[1]["reason"], "LINE_OUT_OF_RANGE")
            self.assertEqual(broken[1]["artifact_line"], 8)

    def test_check_tags_enforces_line_and_block_scoping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "tag-repo"
            _write_text(repo / "src" / "a.py", "a = 1\nb = 2\nc = 3\n")

            good_md = _write_text(
                repo / "good.md",
                "\n".join(
                    [
                        "Inline tag `src/a.py:L1` [C].",
                        "",
                        "| Step | Ref |",
                        "|---|---|",
                        "| Login | `src/a.py:L1-L2` [V] |",
                        "",
                        "First line of paragraph mentions `src/a.py:L2`",
                        "and second line carries the tag [I].",
                    ]
                )
                + "\n",
            )
            proc_good = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", str(good_md), "--check-tags"
            )
            self.assertEqual(proc_good.returncode, 0, msg=proc_good.stdout)
            self.assertEqual(json.loads(proc_good.stdout)["data"]["checked_count"], 3)

            bad_md = _write_text(
                repo / "bad.md",
                "\n".join(
                    [
                        "- Tagged bullet `src/a.py:L1` [C]",
                        "- Untagged sibling bullet `src/a.py:L2`",
                        "",
                        "| Step | Ref |",
                        "|---|---|",
                        "| Tagged row | `src/a.py:L1` [V] |",
                        "| Untagged row | `src/a.py:L2` |",
                        "",
                        "Untagged standalone paragraph `src/a.py:L3`.",
                    ]
                )
                + "\n",
            )
            proc_bad = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", str(bad_md), "--check-tags"
            )
            self.assertEqual(proc_bad.returncode, 1, msg=proc_bad.stdout)
            broken = json.loads(proc_bad.stdout)["error"]["details"]["broken"]
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in broken],
                [
                    (2, "MISSING_EVIDENCE_TAG"),
                    (7, "MISSING_EVIDENCE_TAG"),
                    (9, "MISSING_EVIDENCE_TAG"),
                ],
            )

    def test_hostile_citations_req03_t01_t02(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            sibling = base / "repo-other"
            repo.mkdir()
            sibling.mkdir()
            _write_text(repo / "src" / "a.py", "one\ntwo\nthree\n")
            _write_text(repo / "src" / "empty.py", "")
            _write_text(repo / ".env", "API_KEY=CANARY_VERIFY_CITE_SECRET_999\n")
            _write_text(sibling / "a.py", "outside\n")
            sibling_uri = (sibling / "a.py").resolve().as_uri()

            has_symlink = False
            escape_link = repo / "escape_link.py"
            try:
                os.symlink(sibling / "a.py", escape_link)
                has_symlink = True
            except OSError:
                pass

            lines = [
                "`../../.ssh/id_rsa:L1`",  # 1 PATH_OUTSIDE_REPO
                "`../repo-other/a.py:L1`",  # 2 PATH_OUTSIDE_REPO
                "`/etc/passwd:L1`",  # 3 PATH_OUTSIDE_REPO
                "[ext](file:///etc/passwd#L1)",  # 4 PATH_OUTSIDE_REPO
                f"[sib]({sibling_uri}#L1)",  # 5 PATH_OUTSIDE_REPO
                "[unc](file://evil.example/share/a.py#L1)",  # 6 PATH_OUTSIDE_REPO
                "`CON:L1`",  # 7 UNSAFE_PATH
                "`nul.txt:L1`",  # 8 UNSAFE_PATH
                "`COM1:L1`",  # 9 UNSAFE_PATH
                "`src/a.py:secret:$DATA:L1`",  # 10 UNSAFE_PATH
                "`.env:L1`",  # 11 UNSAFE_PATH (never opened!)
                "`src/missing.py:L1`",  # 12 FILE_NOT_FOUND
                "`src:L1`",  # 13 FILE_NOT_FOUND (directory)
                "`src/a.py:L0`",  # 14 INVALID_LINE_RANGE
                "`src/a.py:L5-L2`",  # 15 INVALID_LINE_RANGE
                "`src/a.py:L1-L999`",  # 16 LINE_OUT_OF_RANGE
                "`src/empty.py:L1`",  # 17 LINE_OUT_OF_RANGE
            ]
            expected = [
                (1, "PATH_OUTSIDE_REPO"),
                (2, "PATH_OUTSIDE_REPO"),
                (3, "PATH_OUTSIDE_REPO"),
                (4, "PATH_OUTSIDE_REPO"),
                (5, "PATH_OUTSIDE_REPO"),
                (6, "PATH_OUTSIDE_REPO"),
                (7, "UNSAFE_PATH"),
                (8, "UNSAFE_PATH"),
                (9, "UNSAFE_PATH"),
                (10, "UNSAFE_PATH"),
                (11, "UNSAFE_PATH"),
                (12, "FILE_NOT_FOUND"),
                (13, "FILE_NOT_FOUND"),
                (14, "INVALID_LINE_RANGE"),
                (15, "INVALID_LINE_RANGE"),
                (16, "LINE_OUT_OF_RANGE"),
                (17, "LINE_OUT_OF_RANGE"),
            ]
            if has_symlink:
                lines.append("`escape_link.py:L1`")
                expected.append((18, "PATH_OUTSIDE_REPO"))

            doc = _write_text(repo / "audit.md", "\n".join(lines) + "\n")
            proc = _run_cli("verify-cite", "--repo", str(repo), "--target", str(doc))
            self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            self.assertNotIn("CANARY_VERIFY_CITE_SECRET_999", proc.stdout)
            env = json.loads(proc.stdout)
            self.assertEqual(env["error"]["code"], "ERR_BROKEN_CITATIONS")
            broken = env["error"]["details"]["broken"]
            self.assertEqual([(b["artifact_line"], b["reason"]) for b in broken], expected)

            # In-process check: .env MUST never be opened when cited.
            rl_tool = _load_rl_tool()
            env_resolved = (repo / ".env").resolve()
            opened_paths: list[Path] = []
            real_open = builtins.open

            def _tracking_open(file, *args, **kwargs):
                try:
                    opened_paths.append(Path(os.fspath(file)).resolve())
                except (TypeError, ValueError):
                    pass
                return real_open(file, *args, **kwargs)

            with (
                mock.patch("builtins.open", side_effect=_tracking_open),
                mock.patch("io.open", side_effect=_tracking_open),
            ):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_verify_cite(repo, doc)
                self.assertEqual(ctx.exception.exit_code, 1)
                self.assertEqual(ctx.exception.code, "ERR_BROKEN_CITATIONS")

            self.assertNotIn(env_resolved, opened_paths)

    def test_hostile_targets_errors_and_pure_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            sibling = base / "repo-other"
            repo.mkdir()
            sibling.mkdir()
            _write_text(repo / "src" / "a.py", "ok = 1\n")
            _write_text(repo / ".env", "SECRET=CANARY_TARGET_ENV\n")
            _write_text(repo / "docs" / "good.md", "See `src/a.py:L1`.\n")
            _write_text(repo / "docs" / "bad.md", "See `src/missing.py:L1`.\n")
            _write_text(repo / "docs" / "corrupt.json", "{not json")
            _write_text(sibling / "a.md", "See `src/a.py:L1`.\n")

            hostile_targets = [
                ("../../outside.md", "ERR_PATH_OUTSIDE_REPO"),
                ("../repo-other/a.md", "ERR_PATH_OUTSIDE_REPO"),
                ("CON", "ERR_UNSAFE_PATH"),
                ("src/a.md:ads:$DATA", "ERR_UNSAFE_PATH"),
                ("//server/share/a.md", "ERR_PATH_OUTSIDE_REPO"),
                (".env", "ERR_UNSAFE_PATH"),
            ]
            for raw_target, expected_code in hostile_targets:
                with self.subTest(target=raw_target):
                    proc = _run_cli("verify-cite", "--repo", str(repo), "--target", raw_target)
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertNotIn("CANARY_TARGET_ENV", proc.stdout)
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], expected_code)

            # Symlink target escaping repo exits 2.
            esc_md = repo / "esc.md"
            try:
                os.symlink(sibling / "a.md", esc_md)
            except OSError:
                pass
            else:
                proc_sym = _run_cli("verify-cite", "--repo", str(repo), "--target", "esc.md")
                self.assertEqual(proc_sym.returncode, 2, msg=proc_sym.stdout)
                self.assertEqual(json.loads(proc_sym.stdout)["error"]["code"], "ERR_PATH_OUTSIDE_REPO")

            # Missing --repo exits 3.
            proc_missing_repo = _run_cli(
                "verify-cite", "--repo", str(base / "no-such-repo"), "--target", "docs/good.md"
            )
            self.assertEqual(proc_missing_repo.returncode, 3, msg=proc_missing_repo.stdout)
            self.assertEqual(json.loads(proc_missing_repo.stdout)["error"]["code"], "ERR_REPO_NOT_FOUND")

            # Missing --target inside repo exits 2.
            proc_missing_tgt = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", "docs/nope.md"
            )
            self.assertEqual(proc_missing_tgt.returncode, 2, msg=proc_missing_tgt.stdout)
            self.assertEqual(json.loads(proc_missing_tgt.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            # Unsupported single-file extension exits 2.
            proc_ext = _run_cli("verify-cite", "--repo", str(repo), "--target", "src/a.py")
            self.assertEqual(proc_ext.returncode, 2, msg=proc_ext.stdout)
            self.assertEqual(json.loads(proc_ext.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            # Malformed JSON target exits 2 (ERR_CORRUPT_STATE).
            proc_corrupt = _run_cli("verify-cite", "--repo", str(repo), "--target", "docs/corrupt.json")
            self.assertEqual(proc_corrupt.returncode, 2, msg=proc_corrupt.stdout)
            self.assertEqual(json.loads(proc_corrupt.stdout)["error"]["code"], "ERR_CORRUPT_STATE")

            # Pure read-only guarantee: zero files or directories created on pass or fail.
            before = _snapshot_tree(repo)
            proc_pass = _run_cli("verify-cite", "--repo", str(repo), "--target", "docs/good.md")
            self.assertEqual(proc_pass.returncode, 0, msg=proc_pass.stdout)
            proc_fail = _run_cli("verify-cite", "--repo", str(repo), "--target", "docs/bad.md")
            self.assertEqual(proc_fail.returncode, 1, msg=proc_fail.stdout)
            after = _snapshot_tree(repo)
            self.assertEqual(after, before)
            self.assertFalse((repo / ".reverse-learn").exists())

    def test_review_regressions_fences_parens_masking_and_digits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "edge-repo"
            _write_text(repo / "src" / "a.py", "one\ntwo\nthree\n")
            _write_text(repo / "src" / "app" / "(auth)" / "login" / "page.tsx", "export default 1;\n")
            _write_text(repo / "src" / "my file.py", "x = 1\n")

            # Valid cases: angle-bracketed & parenthesized route groups, link title,
            # percent-encoded relative path, FILE://localhost uppercase URI,
            # inline triple-backtick span (must NOT open a fence), 4-space indented fence,
            # masked inline code link, double-backtick example, backslash-escaped link,
            # and Arabic-Indic digits (must NOT parse as ASCII line numbers).
            localhost_uri = (repo / "src" / "a.py").resolve().as_uri().replace("file:///", "FILE://localhost/", 1)
            good_doc = _write_text(
                repo / "good_edges.md",
                "\n".join(
                    [
                        "```inline``` text right before valid `src/a.py:L1` [C].",
                        'Next.js [login](src/app/(auth)/login/page.tsx#L1 "Login page") [C].',
                        "Angle [angle](<src/app/(auth)/login/page.tsx#L1>) [C].",
                        "Encoded [sp](src/my%20file.py#L1) [C].",
                        f"Localhost [{('uri')}]({localhost_uri}#L1-L2) [C].",
                        "Masked code `[bad](src/missing.py#L1)` and double `` `src/missing.py:L1` `` [C].",
                        r"Escaped \[bad](src/missing.py#L1) and literal `src/a.py:L١٢` [C].",
                        "````md",
                        "```",
                        "Still inside 4-tick fence `src/missing.py:L99`",
                        "````",
                    ]
                )
                + "\n",
            )
            proc_good = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", str(good_doc), "--check-tags"
            )
            self.assertEqual(proc_good.returncode, 0, msg=proc_good.stdout)
            self.assertEqual(json.loads(proc_good.stdout)["data"]["checked_count"], 5)

            # Oversized >4300-digit line number, query/extra fragment on file:// URI,
            # form-feed line numbering, and broken citation after inline triple-backtick span.
            huge_digits = "9" * 5000
            file_uri = (repo / "src" / "a.py").resolve().as_uri()
            bad_doc = _write_text(
                repo / "bad_edges.md",
                "```foo``` inline\n"
                f"`src/a.py:L{huge_digits}`\n"
                f"[q]({file_uri}?x=1#L1)\n"
                f"[frag]({file_uri}#../../.env#L1)\n"
                "intro\x0cstill line 5 `src/missing.py:L1`\n"
                "    ```py\n"
                "`src/missing.py:L2`\n",
            )
            proc_bad = _run_cli("verify-cite", "--repo", str(repo), "--target", str(bad_doc))
            self.assertEqual(proc_bad.returncode, 1, msg=f"stdout={proc_bad.stdout}\nstderr={proc_bad.stderr}")
            env_bad = json.loads(proc_bad.stdout)
            self.assertEqual(env_bad["error"]["code"], "ERR_BROKEN_CITATIONS")
            broken = env_bad["error"]["details"]["broken"]
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in broken],
                [
                    (2, "INVALID_LINE_RANGE"),
                    (3, "UNSAFE_PATH"),
                    (4, "UNSAFE_PATH"),
                    (5, "FILE_NOT_FOUND"),
                    (7, "FILE_NOT_FOUND"),
                ],
            )

    def test_review_regressions_tag_scoping_json_strict_and_line_counter(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "json-edge"
            _write_text(repo / "src" / "a.py", "a\nb\nc\n")
            _write_text(repo / "src" / "café.py", "c1\nc2\n")

            # List-item continuation inherits parent tag AND parent inherits continuation tag.
            tag_ok = _write_text(
                repo / "tag_ok.md",
                "\n".join(
                    [
                        "- Claim citing `src/a.py:L1`",
                        "  More detail [V].",
                        "- [C] Parent claim about auth",
                        "  Detail cites `src/a.py:L2`.",
                    ]
                )
                + "\n",
            )
            proc_ok = _run_cli("verify-cite", "--repo", str(repo), "--target", str(tag_ok), "--check-tags")
            self.assertEqual(proc_ok.returncode, 0, msg=proc_ok.stdout)
            self.assertEqual(json.loads(proc_ok.stdout)["data"]["checked_count"], 2)

            # Heading must NOT inherit tag from paragraph below; backticked `[C]` is NOT a tag.
            tag_bad = _write_text(
                repo / "tag_bad.md",
                "\n".join(
                    [
                        "## Auth `src/a.py:L1`",
                        "Body paragraph with [C].",
                        "",
                        "Literal tag mention `src/a.py:L2` and `[C]` syntax.",
                    ]
                )
                + "\n",
            )
            proc_bad = _run_cli("verify-cite", "--repo", str(repo), "--target", str(tag_bad), "--check-tags")
            self.assertEqual(proc_bad.returncode, 1, msg=proc_bad.stdout)
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in json.loads(proc_bad.stdout)["error"]["details"]["broken"]],
                [(1, "MISSING_EVIDENCE_TAG"), (4, "MISSING_EVIDENCE_TAG")],
            )

            # Duplicate JSON keys rejected with ERR_CORRUPT_STATE (exit 2).
            dup_json = _write_text(
                repo / "dup.json",
                '{"citation": "src/missing.py:L1", "citation": "src/a.py:L1"}\n',
            )
            proc_dup = _run_cli("verify-cite", "--repo", str(repo), "--target", str(dup_json))
            self.assertEqual(proc_dup.returncode, 2, msg=proc_dup.stdout)
            self.assertEqual(json.loads(proc_dup.stdout)["error"]["code"], "ERR_CORRUPT_STATE")

            # Wrong-typed citation/citations + ensure_ascii=True + escaped slash + duplicate values + fence in JSON string.
            weird_json = _write_text(
                repo / "weird.json",
                '{\n'
                '  "src/a.py:L99": "key-collision",\n'
                '  "citations": ["src/a.py:L99", "src/a.py:L99"],\n'
                '  "bad_list": {"citations": [123, null]},\n'
                '  "bad_type": {"citations": "src/missing.py:L1"},\n'
                '  "bad_sing": {"citation": 456},\n'
                '  "escaped": {"citation": "src\\/missing.py:L1"},\n'
                '  "unicode": {"citation": "src/caf\\u00e9.py:L99"},\n'
                '  "fenced_note": "Example:\\n```md\\n`fake/missing.py:L99`\\n```"\n'
                '}\n',
            )
            proc_w = _run_cli("verify-cite", "--repo", str(repo), "--target", str(weird_json))
            self.assertEqual(proc_w.returncode, 1, msg=proc_w.stdout)
            broken_w = json.loads(proc_w.stdout)["error"]["details"]["broken"]
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in broken_w],
                [
                    (3, "LINE_OUT_OF_RANGE"),
                    (3, "LINE_OUT_OF_RANGE"),
                    (4, "INVALID_LINE_RANGE"),
                    (4, "INVALID_LINE_RANGE"),
                    (5, "INVALID_LINE_RANGE"),
                    (6, "INVALID_LINE_RANGE"),
                    (7, "FILE_NOT_FOUND"),
                    (8, "LINE_OUT_OF_RANGE"),
                ],
            )

            # Streaming line counter handles LF, CRLF, lone CR, and chunk boundary split across \r\n.
            for name, payload, expected_lines in [
                ("empty.txt", b"", 0),
                ("cr.txt", b"a\rb\rc\rd", 4),
                ("cr_end.txt", b"a\rb\r", 2),
                ("crlf_boundary.txt", (b"x" * 65_535) + b"\r\nsecond\nthird", 3),
            ]:
                p = repo / name
                p.write_bytes(payload)
                self.assertEqual(rl_tool._count_file_lines(p, {}), expected_lines, msg=name)

            # Unreadable subdirectory raises ERR_IO_FAILED instead of silent skip.
            sub = repo / "sub_locked"
            sub.mkdir()
            with mock.patch("os.scandir", side_effect=PermissionError("denied")):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool._collect_verify_targets(repo.resolve(), repo.resolve())
                self.assertEqual(ctx.exception.exit_code, 3)
                self.assertEqual(ctx.exception.code, "ERR_IO_FAILED")

            # Oversized artifact > 4 MB rejected with ERR_INVALID_ARGS (exit 2).
            big_md = repo / "big.md"
            big_md.write_bytes(b"a" * (rl_tool.MAX_CITE_ARTIFACT_BYTES + 1))
            proc_big = _run_cli("verify-cite", "--repo", str(repo), "--target", str(big_md))
            self.assertEqual(proc_big.returncode, 2, msg=proc_big.stdout)
            self.assertEqual(json.loads(proc_big.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            # Percent-encoded traversal & secret filename blocked.
            enc_doc = _write_text(
                repo / "enc.md",
                "[trav](%2e%2e/outside.py#L1)\n[sec](%2eenv#L1)\n",
            )
            proc_enc = _run_cli("verify-cite", "--repo", str(repo), "--target", str(enc_doc))
            self.assertEqual(proc_enc.returncode, 1, msg=proc_enc.stdout)
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in json.loads(proc_enc.stdout)["error"]["details"]["broken"]],
                [(1, "PATH_OUTSIDE_REPO"), (2, "UNSAFE_PATH")],
            )

            # Deeply nested JSON (1,200 levels) must not crash with RecursionError.
            deep_json = _write_text(repo / "deep.json", ("[" * 1200) + ("]" * 1200))
            proc_deep = _run_cli("verify-cite", "--repo", str(repo), "--target", str(deep_json))
            self.assertEqual(proc_deep.returncode, 0, msg=f"stdout={proc_deep.stdout}\nstderr={proc_deep.stderr}")
            self.assertTrue(json.loads(proc_deep.stdout)["ok"])

            # Unmatched backtick runs (k_max=400) stay fast (O(n)) & repeated '[a](<' stays linear.
            import time

            tick_line = " ".join("`" * k for k in range(1, 401))
            t0 = time.monotonic()
            rl_tool._scan_inline_code_spans(tick_line)
            self.assertLess(time.monotonic() - t0, 0.25)

            angle_line = "[a](<" * 4000 + "z"
            t1 = time.monotonic()
            rl_tool._extract_citations_from_line(angle_line, 1)
            self.assertLess(time.monotonic() - t1, 0.25)

            # Angle-bracketed destination with spaces AND title, trailing empty ? / # on file URI,
            # and backslash-escaped \[C] tag must not count as a real evidence tag.
            _write_text(repo / "src" / "my file.py", "ok = 1\n")
            file_uri = (repo / "src" / "a.py").resolve().as_uri()
            r2_doc = _write_text(
                repo / "r2.md",
                "\n".join(
                    [
                        '[spaced](<src/my file.py#L1> "Title") [C].',
                        f"[q]({file_uri}?#L1) [C].",
                        f"[h]({file_uri}##L1) [C].",
                        "",
                        r"Escaped tag \[C] on `src/a.py:L1`.",
                    ]
                )
                + "\n",
            )
            proc_r2 = _run_cli(
                "verify-cite", "--repo", str(repo), "--target", str(r2_doc), "--check-tags"
            )
            self.assertEqual(proc_r2.returncode, 1, msg=proc_r2.stdout)
            self.assertEqual(
                [(b["artifact_line"], b["reason"]) for b in json.loads(proc_r2.stdout)["error"]["details"]["broken"]],
                [
                    (2, "UNSAFE_PATH"),
                    (3, "UNSAFE_PATH"),
                    (5, "MISSING_EVIDENCE_TAG"),
                ],
            )

            # Direct _extract_json_citations rejects trailing garbage, empty input, bad keys,
            # excessively nested values, and truncates huge repr(val).
            with self.assertRaises(rl_tool.RLToolError) as ctx_trail:
                rl_tool._extract_json_citations('{"citation": "src/a.py:L1"} garbage')
            self.assertEqual(ctx_trail.exception.code, "ERR_CORRUPT_STATE")

            with self.assertRaises(rl_tool.RLToolError) as ctx_empty:
                rl_tool._extract_json_citations("   \n  ")
            self.assertEqual(ctx_empty.exception.code, "ERR_CORRUPT_STATE")

            with self.assertRaises(rl_tool.RLToolError) as ctx_key:
                rl_tool._extract_json_citations('{"\\u123": 1}')
            self.assertEqual(ctx_key.exception.code, "ERR_CORRUPT_STATE")

            with self.assertRaises(rl_tool.RLToolError) as ctx_dup:
                rl_tool._extract_json_citations('{"a": 1, "a": 2}')
            self.assertEqual(ctx_dup.exception.code, "ERR_CORRUPT_STATE")

            with self.assertRaises(rl_tool.RLToolError) as ctx_depth:
                rl_tool._extract_json_citations(
                    ("[" * (rl_tool.MAX_JSON_NESTING_DEPTH + 1))
                    + ("]" * (rl_tool.MAX_JSON_NESTING_DEPTH + 1))
                )
            self.assertEqual(ctx_depth.exception.code, "ERR_CORRUPT_STATE")

            huge_entries = rl_tool._extract_json_citations('{"citations": "' + ("x" * 500) + '"}')
            self.assertEqual(len(huge_entries), 1)
            self.assertEqual(len(huge_entries[0]["raw_citation"]), 259)
            self.assertTrue(huge_entries[0]["raw_citation"].endswith("..."))

            huge_nested = _write_text(repo / "huge_nested.json", ("[" * 100_000) + ("]" * 100_000))
            proc_hn = _run_cli("verify-cite", "--repo", str(repo), "--target", str(huge_nested))
            self.assertEqual(proc_hn.returncode, 2, msg=f"stdout={proc_hn.stdout}\nstderr={proc_hn.stderr}")
            self.assertEqual(json.loads(proc_hn.stdout)["error"]["code"], "ERR_CORRUPT_STATE")


if __name__ == "__main__":
    unittest.main()
