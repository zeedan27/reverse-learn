"""Seam and safety tests for tools/install.py cross-host installer.

All tests operate strictly inside isolated TemporaryDirectory fixtures and never
mutate real ~/.gemini/ or ~/.claude/ directories.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALL_TOOL_PATH = REPO_ROOT / "tools" / "install.py"
SOURCE_SKILL_DIR = REPO_ROOT / "skills" / "reverse-learn"
SOURCE_SKILL_MD = SOURCE_SKILL_DIR / "SKILL.md"
SKILL_CREATOR_DIR = REPO_ROOT / ".agents" / "skills" / "skill-creator"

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
    "# Reverse-Learn\n"
)

EXPECTED_RUNTIME_ZIP_ENTRIES = frozenset(
    {
        "reverse-learn/SKILL.md",
        "reverse-learn/scripts/rl_tool.py",
        "reverse-learn/references/phases/00-calibrate-and-recon.md",
        "reverse-learn/references/phases/01-golden-paths.md",
        "reverse-learn/references/phases/02-language-bridge.md",
        "reverse-learn/references/phases/03-workflows-and-audit.md",
        "reverse-learn/references/phases/04-syllabus-and-cram.md",
        "reverse-learn/references/phases/05-teach-and-lab.md",
        "reverse-learn/references/phases/06-interview-dojo.md",
        "reverse-learn/references/bridges/cs-to-js-ts-react.md",
        "reverse-learn/references/bridges/cs-to-python-web.md",
        "reverse-learn/references/bridges/cs-to-rust-tauri.md",
        "reverse-learn/references/workflows/pillars-security-cs-pivots.md",
        "reverse-learn/references/resources/canonical-registry.md",
        "reverse-learn/templates/SYLLABUS.template.md",
        "reverse-learn/templates/DECISION_CARD.template.md",
        "reverse-learn/templates/DEFENSE_SHEET.template.md",
    }
)


def _load_install_tool():
    mod_name = "_reverse_learn_install_tool_test"
    prev = sys.modules.get(mod_name)
    spec = importlib.util.spec_from_file_location(mod_name, INSTALL_TOOL_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Unable to load tools/install.py at {INSTALL_TOOL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
        return mod
    finally:
        if prev is None:
            sys.modules.pop(mod_name, None)
        else:
            sys.modules[mod_name] = prev


def _build_fixture_repo(root: Path, *, skill_md: str = VALID_SKILL_MD, rl_tool_src: str = "print('ok')\n") -> Path:
    skill_dir = root / "skills" / "reverse-learn"
    (skill_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    (skill_dir / "scripts" / "rl_tool.py").write_text(rl_tool_src, encoding="utf-8")
    return root


def _is_link_or_reparse(path: Path) -> bool:
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_flag and (file_attrs & reparse_flag))


def _make_dir_link_for_test(target: Path, link_path: Path) -> None:
    try:
        os.symlink(target, link_path, target_is_directory=True)
    except OSError:
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/d", "/c", "mklink", "/J", str(link_path), str(target)],
                check=True,
                capture_output=True,
                shell=False,
            )
        else:
            raise


_INSTALL_TOOL_CLI = _load_install_tool()


def _run_cli_subprocess(*args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(INSTALL_TOOL_PATH), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=30,
        shell=False,
    )


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
        try:
            rc = _INSTALL_TOOL_CLI.main(list(args), repo_root=REPO_ROOT)
        except SystemExit as exc:
            rc = 0 if exc.code is None else (exc.code if isinstance(exc.code, int) else 1)
    return subprocess.CompletedProcess(
        [sys.executable, str(INSTALL_TOOL_PATH), *args],
        rc,
        stdout_buf.getvalue(),
        stderr_buf.getvalue(),
    )


def _run_rl_tool_help(installed_dir: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(installed_dir / "scripts" / "rl_tool.py"), "--help"],
        cwd=str(installed_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=15,
        shell=False,
    )


class InstallToolTests(unittest.TestCase):
    def test_link_install_verify_and_uninstall_preserves_source(self) -> None:
        self.assertTrue(SOURCE_SKILL_MD.is_file())
        source_bytes = SOURCE_SKILL_MD.read_bytes()

        with tempfile.TemporaryDirectory() as tmp:
            dest_root = Path(tmp) / "skills-dest"
            dest = dest_root / "reverse-learn"

            proc = _run_cli_subprocess("--mode", "link", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            env = json.loads(proc.stdout)
            self.assertTrue(env["ok"])
            self.assertEqual(env["command"], "install")
            data = env["data"]
            self.assertEqual(data["action"], "install")
            self.assertEqual(data["mode"], "link")
            self.assertTrue(data["verified"])
            self.assertEqual(len(data["results"]), 1)
            self.assertIn(data["results"][0]["link_type"], {"symlink", "junction"})

            self.assertTrue(_is_link_or_reparse(dest))
            self.assertTrue((dest / "SKILL.md").is_file())
            self.assertEqual(_run_rl_tool_help(dest).returncode, 0)

            rm1 = _run_cli_subprocess("--uninstall", "--dest-root", str(dest_root))
            self.assertEqual(rm1.returncode, 0, msg=f"stdout={rm1.stdout}\nstderr={rm1.stderr}")
            rm1_env = json.loads(rm1.stdout)
            self.assertTrue(rm1_env["ok"])
            self.assertEqual(rm1_env["data"]["action"], "uninstall")
            self.assertTrue(rm1_env["data"]["results"][0]["removed"])
            self.assertFalse(rm1_env["data"]["results"][0]["already_absent"])
            self.assertFalse(dest.exists() or os.path.lexists(dest))
            self.assertEqual(SOURCE_SKILL_MD.read_bytes(), source_bytes)

            rm2 = _run_cli_subprocess("--uninstall", "--dest-root", str(dest_root))
            self.assertEqual(rm2.returncode, 0, msg=f"stdout={rm2.stdout}\nstderr={rm2.stderr}")
            rm2_env = json.loads(rm2.stdout)
            self.assertTrue(rm2_env["ok"])
            self.assertFalse(rm2_env["data"]["results"][0]["removed"])
            self.assertTrue(rm2_env["data"]["results"][0]["already_absent"])

        if os.name == "nt":
            install_tool = _load_install_tool()
            with tempfile.TemporaryDirectory() as tmp:
                spaced_root = Path(tmp) / "dest with spaces"
                dest = spaced_root / "reverse-learn"
                with mock.patch("os.symlink", side_effect=OSError(1314, "A required privilege is not held")):
                    rc, payload = install_tool.run_install(
                        REPO_ROOT,
                        mode="link",
                        dest_root=spaced_root,
                        verify=True,
                    )
                self.assertEqual(rc, 0, msg=payload)
                self.assertTrue(payload["ok"])
                self.assertTrue(payload["data"]["verified"])
                self.assertEqual(payload["data"]["results"][0]["link_type"], "junction")
                self.assertTrue(_is_link_or_reparse(dest))
                self.assertEqual(_run_rl_tool_help(dest).returncode, 0)

                rc_rm, payload_rm = install_tool.run_install(
                    REPO_ROOT,
                    dest_root=spaced_root,
                    uninstall=True,
                )
                self.assertEqual(rc_rm, 0, msg=payload_rm)
                self.assertTrue(payload_rm["data"]["results"][0]["removed"])
                self.assertFalse(os.path.lexists(dest))
                self.assertEqual(SOURCE_SKILL_MD.read_bytes(), source_bytes)

    def test_copy_install_excludes_evals_and_pycache_verify_and_uninstall(self) -> None:
        source_bytes = SOURCE_SKILL_MD.read_bytes()
        install_tool = _load_install_tool()

        # Real package copy + verify + uninstall
        with tempfile.TemporaryDirectory() as tmp:
            dest_root = Path(tmp) / "copy-dest"
            dest = dest_root / "reverse-learn"

            proc = _run_cli_subprocess("--mode", "copy", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            env = json.loads(proc.stdout)
            self.assertTrue(env["ok"])
            self.assertEqual(env["command"], "install")
            self.assertEqual(env["data"]["action"], "install")
            self.assertEqual(env["data"]["mode"], "copy")
            self.assertTrue(env["data"]["verified"])

            self.assertTrue(dest.is_dir())
            self.assertFalse(_is_link_or_reparse(dest))
            self.assertTrue((dest / "SKILL.md").is_file())
            self.assertTrue((dest / "scripts" / "rl_tool.py").is_file())
            self.assertFalse((dest / "evals").exists())
            self.assertEqual(list(dest.rglob("__pycache__")), [])
            self.assertEqual(_run_rl_tool_help(dest).returncode, 0)

            rm = _run_cli_subprocess("--uninstall", "--dest-root", str(dest_root))
            self.assertEqual(rm.returncode, 0, msg=f"stdout={rm.stdout}\nstderr={rm.stderr}")
            rm_env = json.loads(rm.stdout)
            self.assertTrue(rm_env["ok"])
            self.assertTrue(rm_env["data"]["results"][0]["removed"])
            self.assertFalse(dest.exists())
            self.assertEqual(SOURCE_SKILL_MD.read_bytes(), source_bytes)

        # Synthetic fixture explicitly seeding EVERY excluded artifact (and nested non-excluded dir)
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = _build_fixture_repo(Path(tmp) / "repo")
            src = fake_repo / "skills" / "reverse-learn"
            (src / "evals").mkdir()
            (src / "evals" / "evals.json").write_text("{}", encoding="utf-8")
            (src / "scripts" / "__pycache__").mkdir()
            (src / "scripts" / "__pycache__" / "rl_tool.cpython-314.pyc").write_bytes(b"pyc")
            (src / "node_modules" / "pkg").mkdir(parents=True)
            (src / "node_modules" / "pkg" / "index.js").write_text("module.exports = {};\n", encoding="utf-8")
            (src / "scripts" / "stray.pyc").write_bytes(b"pyc")
            (src / ".DS_Store").write_bytes(b"ds")
            (src / "scripts" / "keep.pyc.dir").mkdir()
            (src / "scripts" / "keep.pyc.dir" / "data.txt").write_text("keep", encoding="utf-8")
            (src / "references" / "evals").mkdir(parents=True)
            (src / "references" / "evals" / "nested.md").write_text("# Keep\n", encoding="utf-8")

            # Use distinct name only on Windows-insensitive FS: test uppercase variant in separate repo
            dest_root = Path(tmp) / "fixture-dest"
            rc, payload = install_tool.run_install(fake_repo, mode="copy", dest_root=dest_root, verify=True)
            self.assertEqual(rc, 0, msg=payload)
            installed = dest_root / "reverse-learn"
            self.assertFalse((installed / "evals").exists())
            self.assertFalse((installed / "scripts" / "__pycache__").exists())
            self.assertFalse((installed / "node_modules").exists())
            self.assertFalse((installed / "scripts" / "stray.pyc").exists())
            self.assertFalse((installed / ".DS_Store").exists())
            self.assertTrue((installed / "scripts" / "keep.pyc.dir" / "data.txt").is_file())
            self.assertTrue((installed / "references" / "evals" / "nested.md").is_file())

    def test_idempotent_reinstall_and_mode_switching(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest_root = Path(tmp) / "switch-dest"
            dest = dest_root / "reverse-learn"

            # link -> link (strictly unchanged)
            p1 = _run_cli("--mode", "link", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(p1.returncode, 0, msg=p1.stdout)
            p2 = _run_cli("--mode", "link", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(p2.returncode, 0, msg=p2.stdout)
            self.assertTrue(_is_link_or_reparse(dest))
            self.assertEqual(json.loads(p2.stdout)["data"]["results"][0]["status"], "unchanged")

            # link -> copy
            p3 = _run_cli("--mode", "copy", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(p3.returncode, 0, msg=p3.stdout)
            self.assertFalse(_is_link_or_reparse(dest))
            self.assertFalse((dest / "evals").exists())

            # copy -> copy
            p4 = _run_cli("--mode", "copy", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(p4.returncode, 0, msg=p4.stdout)
            self.assertFalse(_is_link_or_reparse(dest))
            self.assertEqual(json.loads(p4.stdout)["data"]["results"][0]["status"], "reinstalled")

            # copy -> link
            p5 = _run_cli("--mode", "link", "--dest-root", str(dest_root), "--verify")
            self.assertEqual(p5.returncode, 0, msg=p5.stdout)
            self.assertTrue(_is_link_or_reparse(dest))

            # Clean up installed link
            self.assertEqual(_run_cli("--uninstall", "--dest-root", str(dest_root)).returncode, 0)

            # Dangling link cleanup on --uninstall, --mode copy, and --mode link
            dead_target = Path(tmp) / "vanished-skill"
            for action in ("uninstall", "copy", "link"):
                dead_target.mkdir(exist_ok=True)
                _make_dir_link_for_test(dead_target, dest)
                dead_target.rmdir()
                self.assertTrue(os.path.lexists(dest))
                if action == "uninstall":
                    res = _run_cli("--uninstall", "--dest-root", str(dest_root))
                    self.assertEqual(res.returncode, 0, msg=res.stdout)
                    self.assertTrue(json.loads(res.stdout)["data"]["results"][0]["removed"])
                    self.assertFalse(os.path.lexists(dest))
                else:
                    res = _run_cli("--mode", action, "--dest-root", str(dest_root), "--verify")
                    self.assertEqual(res.returncode, 0, msg=res.stdout)
                    self.assertEqual(json.loads(res.stdout)["data"]["results"][0]["status"], "reinstalled")
                    if action == "copy":
                        self.assertFalse(_is_link_or_reparse(dest))
                    else:
                        self.assertTrue(_is_link_or_reparse(dest))
                    self.assertEqual(_run_cli("--uninstall", "--dest-root", str(dest_root)).returncode, 0)

    def test_safety_guards_and_invalid_args(self) -> None:
        source_bytes = SOURCE_SKILL_MD.read_bytes()
        install_tool = _load_install_tool()

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Uninstall & reinstall refuse unrelated dir lacking SKILL.md
            dest_root = Path(tmp) / "no-skill-md"
            unrelated = dest_root / "reverse-learn"
            unrelated.mkdir(parents=True)
            sentinel = unrelated / "keep-me.txt"
            sentinel.write_text("important", encoding="utf-8")

            for extra in (("--uninstall",), ("--mode", "copy"), ("--mode", "link")):
                with self.subTest(unrelated_action=extra):
                    proc = _run_cli(*extra, "--dest-root", str(dest_root))
                    self.assertEqual(proc.returncode, 2, msg=proc.stdout)
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_UNSAFE_PATH")
                    self.assertEqual(sentinel.read_text(encoding="utf-8"), "important")

            # 2. Uninstall & reinstall refuse regular dir with foreign SKILL.md
            foreign_root = Path(tmp) / "foreign-skill"
            foreign = foreign_root / "reverse-learn"
            foreign.mkdir(parents=True)
            (foreign / "SKILL.md").write_text(
                "---\nname: other-skill\n"
                'description: "Some completely unrelated skill description with enough length."\n'
                "---\n# Other\n",
                encoding="utf-8",
            )
            p_foreign = _run_cli("--uninstall", "--dest-root", str(foreign_root))
            self.assertEqual(p_foreign.returncode, 2, msg=p_foreign.stdout)
            self.assertEqual(json.loads(p_foreign.stdout)["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertTrue((foreign / "SKILL.md").is_file())

            # 3. Uninstall refuses regular file
            file_root = Path(tmp) / "reg-file"
            file_root.mkdir(parents=True)
            reg_file = file_root / "reverse-learn"
            reg_file.write_text("not a dir", encoding="utf-8")
            p_file = _run_cli("--uninstall", "--dest-root", str(file_root))
            self.assertEqual(p_file.returncode, 2, msg=p_file.stdout)
            self.assertEqual(json.loads(p_file.stdout)["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertEqual(reg_file.read_text(encoding="utf-8"), "not a dir")

            # 4. --dest-root overlap: exact match, inside source, and uninstall exact match
            p_overlap = _run_cli("--mode", "copy", "--dest-root", str(REPO_ROOT / "skills"))
            self.assertEqual(p_overlap.returncode, 2, msg=p_overlap.stdout)
            self.assertEqual(json.loads(p_overlap.stdout)["error"]["code"], "ERR_UNSAFE_PATH")

            p_inside = _run_cli("--mode", "copy", "--dest-root", str(SOURCE_SKILL_DIR / "sub"))
            self.assertEqual(p_inside.returncode, 2, msg=p_inside.stdout)
            self.assertEqual(json.loads(p_inside.stdout)["error"]["code"], "ERR_UNSAFE_PATH")

            p_uninst_overlap = _run_cli("--uninstall", "--dest-root", str(REPO_ROOT / "skills"))
            self.assertEqual(p_uninst_overlap.returncode, 2, msg=p_uninst_overlap.stdout)
            self.assertEqual(json.loads(p_uninst_overlap.stdout)["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertEqual(SOURCE_SKILL_MD.read_bytes(), source_bytes)

            # 5. --dest-root empty, file, file/child, NUL, drive-rel, ADS, reserved names
            p_empty = _run_cli("--mode", "copy", "--dest-root", "")
            self.assertEqual(p_empty.returncode, 2, msg=p_empty.stdout)
            self.assertEqual(json.loads(p_empty.stdout)["error"]["code"], "ERR_UNSAFE_PATH")

            blocking_file = Path(tmp) / "blocking-file"
            blocking_file.write_text("file", encoding="utf-8")
            bad_dest_roots: list[str] = [
                "   ",
                str(blocking_file),
                str(blocking_file / "child"),
                "bad\x00path",
                "C:relative",
                str(Path(tmp) / "ads:stream"),
                str(Path(tmp) / "CON"),
                str(Path(tmp) / "CON "),
                str(Path(tmp) / "NUL .txt"),
            ]
            for bad_root in bad_dest_roots:
                with self.subTest(bad_root=bad_root):
                    rc, payload = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=bad_root)
                    self.assertEqual(rc, 2, msg=f"bad_root={bad_root!r} payload={payload}")
                    self.assertEqual(payload["error"]["code"], "ERR_UNSAFE_PATH")

            # 6. Invalid CLI arguments
            bad_invocations = [
                ("--target", "foo"),
                ("--mode", "bar"),
                ("--dest-root", str(dest_root), "--target", "all"),
                ("--uninstall", "--verify", "--dest-root", str(dest_root)),
            ]
            for args in bad_invocations:
                with self.subTest(args=args):
                    proc = _run_cli(*args)
                    self.assertEqual(proc.returncode, 2, msg=f"args={args} stdout={proc.stdout}")
                    self.assertEqual(json.loads(proc.stdout)["error"]["code"], "ERR_INVALID_ARGS")

            # 7. Multi-target --target all pre-validation (both uninstall and install)
            fake_home = Path(tmp) / "fake-home"
            ag_root = fake_home / ".gemini" / "config" / "skills"
            cl_dir = fake_home / ".claude" / "skills" / "reverse-learn"
            cl_dir.mkdir(parents=True)
            cl_sentinel = cl_dir / "keep.txt"
            cl_sentinel.write_text("user-data", encoding="utf-8")

            with mock.patch("pathlib.Path.home", return_value=fake_home):
                rc_inst_all, payload_inst_all = install_tool.run_install(REPO_ROOT, target="all", mode="copy")
            self.assertEqual(rc_inst_all, 2, msg=payload_inst_all)
            self.assertEqual(payload_inst_all["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertFalse(os.path.lexists(ag_root / "reverse-learn"))

            rc_ag, payload_ag = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=ag_root, verify=True)
            self.assertEqual(rc_ag, 0, msg=payload_ag)
            with mock.patch("pathlib.Path.home", return_value=fake_home):
                rc_all, payload_all = install_tool.run_install(REPO_ROOT, target="all", uninstall=True)
            self.assertEqual(rc_all, 2, msg=payload_all)
            self.assertEqual(payload_all["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertTrue((ag_root / "reverse-learn" / "SKILL.md").is_file())
            self.assertEqual(cl_sentinel.read_text(encoding="utf-8"), "user-data")

            # 8. Windows cmd.exe metacharacters and delimiters rejected on junction fallback
            if os.name == "nt":
                for bad_name in ("a&b", "a,b", "a=b"):
                    with self.subTest(cmd_bad=bad_name):
                        meta_root = Path(tmp) / bad_name
                        with mock.patch("os.symlink", side_effect=OSError(1314, "A required privilege is not held")):
                            rc_meta, payload_meta = install_tool.run_install(REPO_ROOT, mode="link", dest_root=meta_root)
                        self.assertEqual(rc_meta, 2, msg=payload_meta)
                        self.assertEqual(payload_meta["error"]["code"], "ERR_UNSAFE_PATH")

    def test_error_recovery_source_validation_and_uninstall_on_broken_source(self) -> None:
        install_tool = _load_install_tool()

        with tempfile.TemporaryDirectory() as tmp:
            # 1. --uninstall works even when source SKILL.md is invalid/broken
            broken_repo = _build_fixture_repo(Path(tmp) / "broken-repo", skill_md="not valid frontmatter\n")
            dest_root = Path(tmp) / "installed-dest"
            rc_seed, payload_seed = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=dest_root)
            self.assertEqual(rc_seed, 0, msg=payload_seed)
            rc_rm, payload_rm = install_tool.run_install(broken_repo, dest_root=dest_root, uninstall=True)
            self.assertEqual(rc_rm, 0, msg=payload_rm)
            self.assertTrue(payload_rm["data"]["results"][0]["removed"])

            # 2. Symlink named node_modules inside source package is rejected on install
            sym_repo = _build_fixture_repo(Path(tmp) / "sym-repo")
            outside = Path(tmp) / "outside-dir"
            outside.mkdir()
            _make_dir_link_for_test(outside, sym_repo / "skills" / "reverse-learn" / "node_modules")
            rc_sym, payload_sym = install_tool.run_install(sym_repo, mode="link", dest_root=Path(tmp) / "sym-dest")
            self.assertEqual(rc_sym, 2, msg=payload_sym)
            self.assertEqual(payload_sym["error"]["code"], "ERR_UNSAFE_PATH")

            # 3. YAML frontmatter escape/control/unknown-escape rejections
            bad_mds = [
                ("unicode_escape_bidi", VALID_SKILL_MD.replace(VALID_DESCRIPTION, VALID_DESCRIPTION + r" \u200b")),
                ("unknown_escape", VALID_SKILL_MD.replace(VALID_DESCRIPTION, VALID_DESCRIPTION + r" \q")),
                ("control_char", VALID_SKILL_MD + "\x0cformfeed\n"),
                ("angle_bracket", VALID_SKILL_MD.replace(VALID_DESCRIPTION, VALID_DESCRIPTION + " <x>")),
                ("over_100_lines", VALID_SKILL_MD + ("line\n" * 100)),
            ]
            for label, md in bad_mds:
                with self.subTest(bad_md=label):
                    bad_repo = _build_fixture_repo(Path(tmp) / f"bad-{label}", skill_md=md)
                    rc_bad, payload_bad = install_tool.run_install(
                        bad_repo, mode="copy", dest_root=Path(tmp) / f"out-{label}"
                    )
                    self.assertEqual(rc_bad, 2, msg=f"{label}: {payload_bad}")
                    self.assertEqual(payload_bad["error"]["code"], "ERR_SCHEMA_INVALID")

            # 4. --verify fails loudly when rl_tool.py --help exits non-zero
            fail_help_repo = _build_fixture_repo(
                Path(tmp) / "fail-help-repo",
                rl_tool_src="import sys\nsys.stderr.write('password=\"supersecret123\\n')\nsys.exit(2)\n",
            )
            rc_vh, payload_vh = install_tool.run_install(
                fail_help_repo, mode="copy", dest_root=Path(tmp) / "fail-help-dest", verify=True
            )
            self.assertEqual(rc_vh, 3, msg=payload_vh)
            self.assertEqual(payload_vh["error"]["code"], "ERR_IO_FAILED")
            self.assertNotIn("supersecret123", payload_vh["error"]["message"])
            self.assertIn("[REDACTED]", payload_vh["error"]["message"])

            # 5. Rollback on copy swap failure preserves original target and leaves no stage dir
            rb_root = Path(tmp) / "rollback-dest"
            rc_ok, _ = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=rb_root)
            self.assertEqual(rc_ok, 0)
            dest = rb_root / "reverse-learn"
            marker = dest / "keep-marker.txt"
            marker.write_text("original", encoding="utf-8")

            real_rename = os.rename
            calls = {"n": 0}

            def _fail_second_rename(src_p, dst_p):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("simulated swap failure")
                return real_rename(src_p, dst_p)

            with mock.patch("os.rename", side_effect=_fail_second_rename):
                rc_rb, payload_rb = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=rb_root)
            self.assertEqual(rc_rb, 3, msg=payload_rb)
            self.assertEqual(payload_rb["error"]["code"], "ERR_IO_FAILED")
            self.assertEqual(marker.read_text(encoding="utf-8"), "original")
            leftovers = [p for p in rb_root.iterdir() if p.name.startswith(".reverse-learn.")]
            self.assertEqual(leftovers, [])

            # 6. Backup cleanup failure surfaces installed_path + orphaned_backup_path
            with mock.patch.object(install_tool, "_remove_entry_safely", side_effect=OSError("locked")):
                rc_bk, payload_bk = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=rb_root)
            self.assertEqual(rc_bk, 3, msg=payload_bk)
            self.assertEqual(payload_bk["error"]["details"]["installed_path"], str(dest))
            orphan = Path(payload_bk["error"]["details"]["orphaned_backup_path"])
            self.assertTrue(orphan.exists())

            # 7. Forced link failure returns exit 3 ERR_IO_FAILED without silent copy fallback
            no_link_root = Path(tmp) / "no-link-dest"
            with mock.patch("os.symlink", side_effect=OSError("denied")), mock.patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([], 1, "", "junction denied")
            ):
                rc_nl, payload_nl = install_tool.run_install(REPO_ROOT, mode="link", dest_root=no_link_root)
            self.assertEqual(rc_nl, 3, msg=payload_nl)
            self.assertEqual(payload_nl["error"]["code"], "ERR_IO_FAILED")
            self.assertIn("--mode copy", payload_nl["error"]["message"])
            self.assertFalse(os.path.lexists(no_link_root / "reverse-learn"))

            # 8. Partial --target all failure surfaces completed_results
            part_home = Path(tmp) / "partial-home"
            real_install_copy = install_tool._install_copy
            seen = {"n": 0}

            def _fail_second_target(src_p, dst_p, kind):
                seen["n"] += 1
                if seen["n"] == 2:
                    raise install_tool._InstallError(3, "ERR_IO_FAILED", "disk full on second target")
                return real_install_copy(src_p, dst_p, kind)

            with mock.patch("pathlib.Path.home", return_value=part_home), mock.patch.object(
                install_tool, "_install_copy", side_effect=_fail_second_target
            ):
                rc_pt, payload_pt = install_tool.run_install(REPO_ROOT, target="all", mode="copy")
            self.assertEqual(rc_pt, 3, msg=payload_pt)
            self.assertEqual(len(payload_pt["error"]["details"]["completed_results"]), 1)
            self.assertEqual(payload_pt["error"]["details"]["completed_results"][0]["target"], "antigravity")

            # 9. Uninstall on safe_copy_dir containing nested symlink/junction never deletes target contents
            nested_root = Path(tmp) / "nested-link-dest"
            external_target = Path(tmp) / "external-keep"
            external_target.mkdir()
            external_file = external_target / "precious.txt"
            external_file.write_text("do-not-delete", encoding="utf-8")

            rc_n, payload_n = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=nested_root)
            self.assertEqual(rc_n, 0, msg=payload_n)
            nested_link = nested_root / "reverse-learn" / "nested-junction"
            _make_dir_link_for_test(external_target, nested_link)
            rc_nrm, payload_nrm = install_tool.run_install(REPO_ROOT, dest_root=nested_root, uninstall=True)
            self.assertEqual(rc_nrm, 0, msg=payload_nrm)
            self.assertFalse(os.path.lexists(nested_root / "reverse-learn"))
            self.assertEqual(external_file.read_text(encoding="utf-8"), "do-not-delete")

    def test_packaging_skill_zip_includes_runtime_excludes_evals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist_dir = Path(tmp) / "dist"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(SKILL_CREATOR_DIR)
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            proc = subprocess.run(
                [sys.executable, "-m", "scripts.package_skill", str(SOURCE_SKILL_DIR), str(dist_dir)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=15,
                shell=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")

            archive = dist_dir / "reverse-learn.skill"
            self.assertTrue(archive.is_file())
            with zipfile.ZipFile(archive, "r") as zf:
                names = set(zf.namelist())
            self.assertEqual(names, EXPECTED_RUNTIME_ZIP_ENTRIES)
            self.assertFalse(any("evals/" in n or "__pycache__/" in n or n.endswith(".pyc") for n in names))

    def test_blind_review_hardening_regressions(self) -> None:
        install_tool = _load_install_tool()

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Quoted YAML scalars with whitespace-preceded inline comments are accepted (#2)
            self.assertEqual(install_tool._parse_yaml_quoted_double('"reverse-learn" # ok'), "reverse-learn")
            self.assertEqual(install_tool._parse_yaml_quoted_single("'reverse-learn' # ok"), "reverse-learn")
            with self.assertRaises(ValueError):
                install_tool._parse_yaml_quoted_double('"reverse-learn"#no-space')
            with self.assertRaises(ValueError):
                install_tool._parse_yaml_quoted_single("'reverse-learn'#no-space")
            with self.assertRaises(ValueError):
                install_tool._parse_yaml_quoted_double('"reverse-learn" trailing')

            # 2. POSIX directory symlink classification returns "dir_link" (#1)
            link_root = Path(tmp) / "posix-class-dest"
            rc_lk, payload_lk = install_tool.run_install(REPO_ROOT, mode="link", dest_root=link_root, verify=True)
            self.assertEqual(rc_lk, 0, msg=payload_lk)
            link_dest = link_root / "reverse-learn"
            # Simulate POSIX lstat where S_IFLNK is set (S_ISDIR False, no st_file_attributes)
            fake_posix_st = mock.MagicMock(st_mode=stat.S_IFLNK | 0o777)
            del fake_posix_st.st_file_attributes
            orig_lstat = install_tool._lstat_or_none

            def _posix_lstat(p: Path):
                return fake_posix_st if p == link_dest else orig_lstat(p)

            with mock.patch.object(install_tool, "_lstat_or_none", side_effect=_posix_lstat), mock.patch.object(
                install_tool.os, "name", "posix"
            ):
                self.assertEqual(install_tool._classify_existing_target(link_dest), "dir_link")

            # 3. Live symlink/junction to a foreign directory is refused on install & uninstall (#3)
            foreign_dir = Path(tmp) / "foreign-dir"
            foreign_dir.mkdir()
            (foreign_dir / "notes.txt").write_text("user-data", encoding="utf-8")
            foreign_link_root = Path(tmp) / "foreign-link-root"
            foreign_link_root.mkdir()
            foreign_link = foreign_link_root / "reverse-learn"
            _make_dir_link_for_test(foreign_dir, foreign_link)

            rc_fu, payload_fu = install_tool.run_install(REPO_ROOT, dest_root=foreign_link_root, uninstall=True)
            self.assertEqual(rc_fu, 2, msg=payload_fu)
            self.assertEqual(payload_fu["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertTrue(os.path.lexists(foreign_link))
            self.assertEqual((foreign_dir / "notes.txt").read_text(encoding="utf-8"), "user-data")

            rc_fi, payload_fi = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=foreign_link_root)
            self.assertEqual(rc_fi, 2, msg=payload_fi)
            self.assertEqual(payload_fi["error"]["code"], "ERR_UNSAFE_PATH")
            self.assertTrue(os.path.lexists(foreign_link))

            # Clean up foreign link before TemporaryDirectory exits
            if os.name == "nt":
                os.rmdir(foreign_link)
            else:
                os.unlink(foreign_link)

            # 4. --verify failure restores previous backup on reinstall and removes broken fresh install (#4)
            rb_root = Path(tmp) / "verify-rollback"
            rc_init, payload_init = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=rb_root, verify=True)
            self.assertEqual(rc_init, 0, msg=payload_init)
            marker = rb_root / "reverse-learn" / "SENTINEL_PRIOR.txt"
            marker.write_text("prior-working-install", encoding="utf-8")

            with mock.patch.object(
                install_tool,
                "_verify_installed",
                side_effect=install_tool._InstallError(3, "ERR_IO_FAILED", "simulated verify failure"),
            ):
                rc_rb, payload_rb = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=rb_root, verify=True)
            self.assertEqual(rc_rb, 3, msg=payload_rb)
            self.assertEqual(payload_rb["error"]["code"], "ERR_IO_FAILED")
            self.assertTrue(marker.is_file(), msg="Prior working install should be restored on --verify failure")
            self.assertEqual(marker.read_text(encoding="utf-8"), "prior-working-install")
            leftover_baks = list(rb_root.glob(".reverse-learn.bak-*"))
            self.assertEqual(leftover_baks, [])

            # Fresh install --verify failure leaves destination absent
            fresh_root = Path(tmp) / "verify-fresh-fail"
            with mock.patch.object(
                install_tool,
                "_verify_installed",
                side_effect=install_tool._InstallError(3, "ERR_IO_FAILED", "simulated fresh verify failure"),
            ):
                rc_ff, payload_ff = install_tool.run_install(REPO_ROOT, mode="copy", dest_root=fresh_root, verify=True)
            self.assertEqual(rc_ff, 3, msg=payload_ff)
            self.assertFalse(os.path.lexists(fresh_root / "reverse-learn"))


if __name__ == "__main__":
    unittest.main()
