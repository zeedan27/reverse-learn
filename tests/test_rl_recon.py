"""Seam and unit tests for rl_tool.py core infrastructure and recon engine."""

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
import time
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


def _run_cli_subprocess(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, str(RL_TOOL_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=merged_env,
        timeout=30,
        shell=False,
    )


def _run_cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    env_ctx = mock.patch.dict(os.environ, env) if env else contextlib.nullcontext()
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


class ReconCLITests(unittest.TestCase):
    def test_req01_secret_files_never_opened_or_leaked(self) -> None:
        secret_files = {
            ".env": "OPENAI_API_KEY=CANARY_ENV_SECRET_111\n",
            ".env.local": "DATABASE_URL=postgres://admin:CANARY_LOCAL_222@db/prod\n",
            "certs/key.pem": "-----BEGIN PRIVATE KEY-----\nCANARY_PEM_333\n-----END PRIVATE KEY-----\n",
            "priv.key": "CANARY_KEY_444\n",
            ".ssh/id_rsa": "CANARY_RSA_555\n",
            "cert.p12": "CANARY_P12_666\n",
            "gcp_credentials.json": '{"private_key":"CANARY_GCP_777"}\n',
        }
        canaries = [
            "CANARY_ENV_SECRET_111",
            "CANARY_LOCAL_222",
            "CANARY_PEM_333",
            "CANARY_KEY_444",
            "CANARY_RSA_555",
            "CANARY_P12_666",
            "CANARY_GCP_777",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "secret-repo"
            repo.mkdir()
            for rel, body in secret_files.items():
                _write_text(repo / rel, body)
            _write_text(repo / "src" / "index.ts", "export const ok = true;\n")

            proc = _run_cli_subprocess("recon", "--repo", str(repo))
            self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
            envelope = json.loads(proc.stdout)
            self.assertTrue(envelope["ok"])
            self.assertEqual(envelope["command"], "recon")
            self.assertEqual(envelope["data"]["secret_files_count"], 7)

            recon_path = repo / ".reverse-learn" / "recon.json"
            recon_raw = recon_path.read_text(encoding="utf-8")
            for canary in canaries:
                self.assertNotIn(canary, recon_raw)
                self.assertNotIn(canary, proc.stdout)

            recon = json.loads(recon_raw)
            self.assertEqual(
                recon["secret_files_present_unopened"],
                [
                    ".env",
                    ".env.local",
                    ".ssh/id_rsa",
                    "cert.p12",
                    "certs/key.pem",
                    "gcp_credentials.json",
                    "priv.key",
                ],
            )

            # In-process check: patch BOTH builtins.open and io.open so Path.read_text/open are caught.
            rl_tool = _load_rl_tool()
            secret_resolved = {(repo / rel).resolve() for rel in secret_files}
            opened_paths: list[Path] = []
            real_open = builtins.open

            def _tracking_open(file, *args, **kwargs):
                try:
                    candidate = Path(os.fspath(file)).resolve()
                    opened_paths.append(candidate)
                except (TypeError, ValueError):
                    pass
                return real_open(file, *args, **kwargs)

            with (
                mock.patch("builtins.open", side_effect=_tracking_open),
                mock.patch("io.open", side_effect=_tracking_open),
            ):
                rl_tool.run_recon(repo)

            for secret_path in secret_resolved:
                self.assertNotIn(secret_path, opened_paths, msg=f"Secret file was opened: {secret_path}")

    def test_req02_env_example_extracts_valid_keys_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "env-repo"
            _write_text(
                repo / ".env.example",
                "\n".join(
                    [
                        "# comment line",
                        "",
                        "DATABASE_URL=postgres://user:VAL_CANARY_ONE@localhost/db",
                        "export API_TOKEN=VAL_CANARY_TWO",
                        "123BAD=VAL_CANARY_THREE",
                        "bad-key=VAL_CANARY_FOUR",
                        "=VAL_CANARY_FIVE",
                        "VALID_EMPTY=",
                    ]
                )
                + "\n",
            )
            _write_text(
                repo / ".env.sample",
                "SAMPLE_KEY=VAL_CANARY_SIX\nDATABASE_URL=DUP_VAL\n",
            )
            _write_text(
                repo / ".env.template",
                "TEMPLATE_FLAG=VAL_CANARY_SEVEN\n",
            )

            proc = _run_cli("recon", "--repo", str(repo))
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)
            recon_raw = (repo / ".reverse-learn" / "recon.json").read_text(encoding="utf-8")
            for canary in [
                "VAL_CANARY_ONE",
                "VAL_CANARY_TWO",
                "VAL_CANARY_THREE",
                "VAL_CANARY_FOUR",
                "VAL_CANARY_FIVE",
                "VAL_CANARY_SIX",
                "VAL_CANARY_SEVEN",
                "DUP_VAL",
            ]:
                self.assertNotIn(canary, recon_raw)

            recon = json.loads(recon_raw)
            self.assertEqual(
                recon["manifests"]["env_example_keys"],
                ["API_TOKEN", "DATABASE_URL", "SAMPLE_KEY", "TEMPLATE_FLAG", "VALID_EMPTY"],
            )

    def test_manifests_configs_skip_dirs_binary_and_large_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "polyglot-repo"
            fake_ghp = "ghp_" + "1234567890abcdefghijklmnopqrstuvwx"
            _write_text(
                repo / "package.json",
                json.dumps(
                    {
                        "name": "demo-app",
                        "scripts": {
                            "dev": "next dev",
                            "deploy": f"TOKEN={fake_ghp} deploy",
                        },
                        "dependencies": {"zod": "3.23.0", "next": "15.0.0"},
                        "devDependencies": {"typescript": "5.6.0"},
                    }
                ),
            )
            _write_text(
                repo / "pyproject.toml",
                "\n".join(
                    [
                        "[project]",
                        'name = "demo-api"',
                        'dependencies = ["fastapi>=0.115", "uvicorn[standard]==0.30.0", "priv @ git+https://u:PYPROJECT_CANARY@github.com/o/r.git"]',
                        "",
                    ]
                ),
            )
            _write_text(
                repo / "requirements.txt",
                "# deps\nhttpx>=0.27\npydantic==2.9.0\ngit+https://github.com/org/pkg.git#egg=pkg\nhttps://example.com/wheel.whl\n\n",
            )
            _write_text(
                repo / "Cargo.toml",
                '\n'.join(
                    [
                        '[package]',
                        'name = "demo-core"',
                        '[dependencies]',
                        'serde = { version = "1.0", features = ["derive"] }',
                        'tokio = "1.40"',
                        '',
                    ]
                ),
            )
            _write_text(repo / "tsconfig.json", '{"compilerOptions": {}}\n')
            _write_text(repo / "prisma" / "schema.prisma", "datasource db { provider = \"sqlite\" }\n")
            _write_text(repo / "Dockerfile", "FROM python:3.12-slim\n")
            _write_text(repo / "docker-compose.yml", "services: {}\n")
            _write_text(repo / ".github" / "workflows" / "ci.yml", "name: CI\n")
            _write_text(repo / "src" / "app.ts", "const a = 1;\nconst b = 2;\n")
            _write_text(repo / "src" / "main.py", "def run():\n    return 42\n")
            # Ignored dirs (must not be counted or walked).
            _write_text(repo / "node_modules" / "pkg" / "index.js", "module.exports = 1;\n")
            _write_text(repo / "dist" / "bundle.js", "console.log(1);\n")
            _write_text(repo / ".reverse-learn" / "old.md", "# old\n")
            # Binary file (0 LOC).
            bin_path = repo / "assets" / "logo.bin"
            bin_path.parent.mkdir(parents=True, exist_ok=True)
            bin_path.write_bytes(b"\x89PNG\x00\x01\x02\nline2\n")
            # Oversized > 1 MB file (0 LOC).
            big_path = repo / "data" / "dump.sql"
            big_path.parent.mkdir(parents=True, exist_ok=True)
            big_path.write_bytes(b"SELECT 1;\n" * 110_000)

            proc = _run_cli("recon", "--repo", str(repo))
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)
            recon_raw = (repo / ".reverse-learn" / "recon.json").read_text(encoding="utf-8")
            self.assertNotIn("ghp_" + "1234567890abcdefghijklmnopqrstuvwx", recon_raw)
            self.assertNotIn("PYPROJECT_CANARY", recon_raw)

            recon = json.loads(recon_raw)
            self.assertEqual(recon["totals"]["files_scanned"], 13)
            self.assertEqual(recon["totals"]["by_language"]["TypeScript"], {"files": 1, "loc": 2})
            self.assertEqual(recon["totals"]["by_language"]["Python"], {"files": 1, "loc": 2})

            largest_map = {item["path"]: item["loc"] for item in recon["largest_files"]}
            self.assertIn("assets/logo.bin", largest_map)
            self.assertIn("data/dump.sql", largest_map)
            self.assertEqual(largest_map["assets/logo.bin"], 0)
            self.assertEqual(largest_map["data/dump.sql"], 0)

            pkg = recon["manifests"]["package_json"]
            self.assertEqual(pkg["path"], "package.json")
            self.assertEqual(pkg["dependencies"], ["next", "zod"])
            self.assertEqual(pkg["dev_dependencies"], ["typescript"])
            self.assertEqual(pkg["scripts"]["dev"], "next dev")
            self.assertIn("[REDACTED]", pkg["scripts"]["deploy"])

            self.assertEqual(recon["manifests"]["pyproject_toml"]["project_name"], "demo-api")
            self.assertEqual(
                recon["manifests"]["pyproject_toml"]["dependencies"],
                [
                    "fastapi>=0.115",
                    "priv @ git+https://u:[REDACTED]@github.com/o/r.git",
                    "uvicorn[standard]==0.30.0",
                ],
            )
            self.assertEqual(
                recon["manifests"]["requirements_txt"]["dependencies"],
                ["httpx", "pydantic"],
            )
            self.assertEqual(recon["manifests"]["cargo_toml"]["package_name"], "demo-core")
            self.assertEqual(recon["manifests"]["cargo_toml"]["dependencies"], ["serde", "tokio"])

            self.assertEqual(
                recon["manifests"]["detected_configs"],
                [
                    ".github/workflows/ci.yml",
                    "Dockerfile",
                    "docker-compose.yml",
                    "prisma/schema.prisma",
                    "tsconfig.json",
                ],
            )

    def test_toml_fallback_parser_python310_compat(self) -> None:
        rl_tool = _load_rl_tool()
        sample_pyproject = (
            "[project]\n"
            'name = "legacy-app"\n'
            "dependencies = [\n"
            '  "uvicorn[standard]==0.30.0", # inline comment\n'
            '  "flask>=3.0",\n'
            '  "sqlalchemy==2.0",\n'
            "]\n"
            'project.description = "dotted"\n'
        )
        parsed = rl_tool._parse_toml_fallback(sample_pyproject)
        self.assertEqual(parsed["project"]["name"], "legacy-app")
        self.assertEqual(
            parsed["project"]["dependencies"],
            ["uvicorn[standard]==0.30.0", "flask>=3.0", "sqlalchemy==2.0"],
        )
        self.assertEqual(parsed["project"]["project"]["description"], "dotted")

        # Single-line opening bracket with quoted extra must also stay multiline-safe.
        sample_inline_start = (
            "[project]\n"
            'dependencies = ["uvicorn[standard]==0.30.0",\n'
            '  "fastapi>=0.115"]\n'
        )
        parsed_inline = rl_tool._parse_toml_fallback(sample_inline_start)
        self.assertEqual(
            parsed_inline["project"]["dependencies"],
            ["uvicorn[standard]==0.30.0", "fastapi>=0.115"],
        )

        # [[bin]] / [[bench]] must not bleed into [package] or [dependencies].
        sample_cargo = (
            "[package]\n"
            'name = "my-crate"\n'
            'version = "0.1.0"\n'
            "\n"
            "[[bin]]\n"
            'name = "my-cli"\n'
            'path = "src/main.rs"\n'
            "\n"
            "[dependencies]\n"
            'serde = { version = "1.0", features = ["derive"] }\n'
            'anyhow = "1.0"\n'
            "\n"
            "[[bench]]\n"
            'name = "my-bench"\n'
            "harness = false\n"
            "\n"
            '[dependencies."baz.qux"]\n'
            'version = "2.0"\n'
        )
        cargo = rl_tool._parse_toml_fallback(sample_cargo)
        self.assertEqual(cargo["package"]["name"], "my-crate")
        self.assertEqual(sorted(cargo["dependencies"].keys()), ["anyhow", "baz.qux", "serde"])

        # Verify _parse_toml dispatches to fallback when _tomllib is None.
        with mock.patch.object(rl_tool, "_tomllib", None):
            dispatched = rl_tool._parse_toml(sample_cargo)
        self.assertEqual(dispatched["package"]["name"], "my-crate")

    def test_git_repo_hotspots_idempotent_exclude_and_inv01(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "git-app"
            repo.mkdir()
            _init_git_repo(repo)
            _write_text(repo / "src" / "auth.py", "def login():\n    return True\n")
            _write_text(repo / "src" / "util.py", "def add(a, b):\n    return a + b\n")
            _git(repo, "add", "src/auth.py", "src/util.py")
            _git(repo, "commit", "-m", "initial")

            _write_text(repo / "src" / "auth.py", "def login():\n    return 'ok'\n")
            _git(repo, "add", "src/auth.py")
            _git(repo, "commit", "-m", "update auth")

            # Dirty tracked edit + untracked file.
            _write_text(repo / "src" / "util.py", "def add(a, b):\n    return a + b + 0\n")
            _write_text(repo / "notes.txt", "scratch\n")
            status_before = _git(repo, "status", "--porcelain").stdout

            proc1 = _run_cli("recon", "--repo", str(repo))
            self.assertEqual(proc1.returncode, 0, msg=proc1.stdout)
            proc2 = _run_cli("recon", "--repo", str(repo))
            self.assertEqual(proc2.returncode, 0, msg=proc2.stdout)

            status_after = _git(repo, "status", "--porcelain").stdout
            self.assertEqual(status_after, status_before)

            exclude_text = (repo / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            exclude_lines = [line.strip() for line in exclude_text.splitlines()]
            self.assertEqual(exclude_lines.count(".reverse-learn/"), 1)

            recon = json.loads((repo / ".reverse-learn" / "recon.json").read_text(encoding="utf-8"))
            self.assertTrue(recon["is_git_repo"])
            self.assertTrue(recon["git_exclude_configured"])
            self.assertTrue(recon["git_summary"]["has_commits"])
            self.assertEqual(recon["git_summary"]["commit_count"], 2)
            self.assertEqual(
                recon["git_summary"]["hotspots"],
                [
                    {"path": "src/auth.py", "commits": 2},
                    {"path": "src/util.py", "commits": 1},
                ],
            )

    def test_non_git_inside_enclosing_git_repo_and_unborn_head(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp) / "outer-git"
            outer.mkdir()
            _init_git_repo(outer)
            _write_text(outer / "README.md", "outer\n")
            _git(outer, "add", "README.md")
            _git(outer, "commit", "-m", "outer commit")

            nested_non_git = outer / "sub-non-git"
            _write_text(nested_non_git / "app.py", "print('hi')\n")

            proc_non_git = _run_cli("recon", "--repo", str(nested_non_git))
            self.assertEqual(proc_non_git.returncode, 0, msg=proc_non_git.stdout)
            recon_non_git = json.loads(
                (nested_non_git / ".reverse-learn" / "recon.json").read_text(encoding="utf-8")
            )
            self.assertFalse(recon_non_git["is_git_repo"])
            self.assertFalse(recon_non_git["git_exclude_configured"])
            self.assertFalse(recon_non_git["git_summary"]["has_commits"])
            self.assertEqual(recon_non_git["git_summary"]["commit_count"], 0)
            self.assertFalse((outer / ".git" / "info" / "exclude").read_text(encoding="utf-8").count(".reverse-learn/"))

            unborn = Path(tmp) / "unborn-git"
            unborn.mkdir()
            _init_git_repo(unborn)
            _write_text(unborn / "app.py", "print('unborn')\n")

            proc_unborn = _run_cli("recon", "--repo", str(unborn))
            self.assertEqual(proc_unborn.returncode, 0, msg=proc_unborn.stdout)
            recon_unborn = json.loads(
                (unborn / ".reverse-learn" / "recon.json").read_text(encoding="utf-8")
            )
            self.assertTrue(recon_unborn["is_git_repo"])
            self.assertTrue(recon_unborn["git_exclude_configured"])
            self.assertFalse(recon_unborn["git_summary"]["has_commits"])
            self.assertEqual(recon_unborn["git_summary"]["commit_count"], 0)
            self.assertIsNone(recon_unborn["git_summary"]["latest_commit_date"])

    def test_inv04_recon_json_capped_at_24576_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "huge-tree"
            deps = {f"extremely-long-dependency-package-name-{i:04d}": "1.0.0" for i in range(400)}
            _write_text(
                repo / "package.json",
                json.dumps({"name": "huge", "dependencies": deps, "devDependencies": deps}),
            )
            for i in range(350):
                nested = repo / f"dir_{i:03d}" / f"sub_{i:03d}" / f"leaf_{i:03d}"
                _write_text(nested / f"module_with_descriptive_name_{i:03d}.ts", "export const x = 1;\n")

            proc = _run_cli("recon", "--repo", str(repo))
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)
            raw = (repo / ".reverse-learn" / "recon.json").read_bytes()
            self.assertLessEqual(len(raw), 24_576)
            recon = json.loads(raw.decode("utf-8"))
            self.assertTrue(recon["truncated"])

    @unittest.skipIf(os.environ.get("RL_FAST_CHECK") == "1", "Skipped during RL_FAST_CHECK=1")
    def test_latency_5000_files_under_5_seconds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "perf-5000"
            for d in range(50):
                subdir = repo / "src" / f"pkg_{d:02d}"
                subdir.mkdir(parents=True, exist_ok=True)
                for f in range(100):
                    (subdir / f"file_{f:03d}.py").write_text("x = 1\n", encoding="utf-8")

            start = time.monotonic()
            proc = _run_cli_subprocess("recon", "--repo", str(repo))
            elapsed = time.monotonic() - start
            self.assertEqual(proc.returncode, 0, msg=proc.stdout)
            self.assertLessEqual(elapsed, 5.0, msg=f"recon took {elapsed:.2f}s (> 5.0s budget)")
            envelope = json.loads(proc.stdout)
            self.assertEqual(envelope["data"]["files_scanned"], 5000)
            self.assertEqual(envelope["data"]["total_loc"], 5000)

    def test_cli_error_paths_and_help(self) -> None:
        help_proc = _run_cli_subprocess("--help")
        self.assertEqual(help_proc.returncode, 0)
        self.assertIn("recon", help_proc.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            proc_missing = _run_cli("recon", "--repo", str(missing))
            self.assertEqual(proc_missing.returncode, 3)
            env_missing = json.loads(proc_missing.stdout)
            self.assertFalse(env_missing["ok"])
            self.assertEqual(env_missing["error"]["code"], "ERR_REPO_NOT_FOUND")

        proc_bad = _run_cli("recon", "--nonexistent-flag")
        self.assertEqual(proc_bad.returncode, 2)
        env_bad = json.loads(proc_bad.stdout)
        self.assertFalse(env_bad["ok"])
        self.assertEqual(env_bad["error"]["code"], "ERR_INVALID_ARGS")

        proc_empty = _run_cli("recon", "--repo", "")
        self.assertEqual(proc_empty.returncode, 2)
        env_empty = json.loads(proc_empty.stdout)
        self.assertFalse(env_empty["ok"])
        self.assertEqual(env_empty["error"]["code"], "ERR_INVALID_ARGS")

        with tempfile.TemporaryDirectory() as tmp:
            regular = _write_text(Path(tmp) / "not-a-dir.txt", "hello\n")
            proc_file = _run_cli("recon", "--repo", str(regular))
            self.assertEqual(proc_file.returncode, 3)
            self.assertEqual(json.loads(proc_file.stdout)["error"]["code"], "ERR_REPO_NOT_FOUND")

    def test_junction_and_max_walk_files_and_non_ascii_hotspots(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            outside = base / "outside"
            outside.mkdir()
            _write_text(outside / "leak.py", "CANARY_JUNCTION_LEAK = 1\n")

            repo = base / "repo"
            repo.mkdir()
            _init_git_repo(repo)
            _write_text(repo / "src" / "café.py", "print('cafe')\n")
            _write_text(repo / "a" / "1.py", "x = 1\n")
            _write_text(repo / "a" / "2.py", "x = 2\n")
            _write_text(repo / "b" / "3.py", "x = 3\n")
            _git(repo, "add", "src/café.py")
            _git(repo, "commit", "-m", "add non-ascii file")

            # MAX_WALK_FILES exact boundary sets truncated=True.
            with mock.patch.object(rl_tool, "MAX_WALK_FILES", 3):
                digest = rl_tool.run_recon(repo)
            self.assertEqual(digest["files_scanned"], 3)
            self.assertTrue(digest["truncated"])

            # Full recon: non-ASCII filename appears in hotspots and latest_commit_date is set.
            rl_tool.run_recon(repo)
            recon = json.loads((repo / ".reverse-learn" / "recon.json").read_text(encoding="utf-8"))
            self.assertIsNotNone(recon["git_summary"]["latest_commit_date"])
            self.assertEqual(recon["git_summary"]["hotspots"], [{"path": "src/café.py", "commits": 1}])

            # Windows NTFS junction skip during walk & refusal on .reverse-learn write.
            if os.name == "nt":
                junction_sub = repo / "ext_junction"
                subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(junction_sub), str(outside)],
                    check=True,
                    capture_output=True,
                    shell=False,
                )
                try:
                    proc = _run_cli("recon", "--repo", str(repo))
                    self.assertEqual(proc.returncode, 0, msg=proc.stdout)
                    recon_raw = (repo / ".reverse-learn" / "recon.json").read_text(encoding="utf-8")
                    self.assertNotIn("leak.py", recon_raw)
                finally:
                    subprocess.run(["cmd", "/c", "rmdir", str(junction_sub)], check=False, capture_output=True)

                j_repo = base / "j-repo"
                j_repo.mkdir()
                rl_junction = j_repo / ".reverse-learn"
                subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(rl_junction), str(outside)],
                    check=True,
                    capture_output=True,
                    shell=False,
                )
                try:
                    proc_j = _run_cli("recon", "--repo", str(j_repo))
                    self.assertEqual(proc_j.returncode, 2)
                    self.assertEqual(json.loads(proc_j.stdout)["error"]["code"], "ERR_PATH_OUTSIDE_REPO")
                    self.assertFalse((outside / "recon.json").exists())
                finally:
                    subprocess.run(["cmd", "/c", "rmdir", str(rl_junction)], check=False, capture_output=True)


class CoreHelperTests(unittest.TestCase):
    def test_resolve_safe_path_blocks_hostile_paths(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            sibling = base / "repo-other"
            repo.mkdir()
            sibling.mkdir()
            _write_text(repo / "src" / "a.py", "ok = 1\n")
            _write_text(sibling / "secret.py", "nope = 1\n")

            valid = rl_tool.resolve_safe_path(repo, "src/a.py")
            self.assertEqual(valid, (repo / "src" / "a.py").resolve())

            hostile_cases = [
                ("", "ERR_UNSAFE_PATH"),
                ("   ", "ERR_UNSAFE_PATH"),
                ("src/a.py\x00.txt", "ERR_UNSAFE_PATH"),
                ("../../etc/passwd", "ERR_PATH_OUTSIDE_REPO"),
                ("../repo-other/secret.py", "ERR_PATH_OUTSIDE_REPO"),
                ("/etc/passwd", "ERR_PATH_OUTSIDE_REPO"),
                ("CON", "ERR_UNSAFE_PATH"),
                ("nul.txt", "ERR_UNSAFE_PATH"),
                ("COM1", "ERR_UNSAFE_PATH"),
                ("LPT9.py", "ERR_UNSAFE_PATH"),
                ("src/a.py:secret:$DATA", "ERR_UNSAFE_PATH"),
                ("src/foo.", "ERR_UNSAFE_PATH"),
                ("src/bar ", "ERR_UNSAFE_PATH"),
                ("C:relative.txt", "ERR_UNSAFE_PATH"),
                ("..\\..\\etc\\passwd", "ERR_PATH_OUTSIDE_REPO"),
            ]
            for raw, expected_code in hostile_cases:
                with self.subTest(raw=raw):
                    with self.assertRaises(rl_tool.RLToolError) as ctx:
                        rl_tool.resolve_safe_path(repo, raw)
                    self.assertEqual(ctx.exception.exit_code, 2)
                    self.assertEqual(ctx.exception.code, expected_code)

            # allow_absolute_inside_repo rejects raw '..' before resolution.
            abs_ok = rl_tool.resolve_safe_path(
                repo, str(repo / "src" / "a.py"), allow_absolute_inside_repo=True
            )
            self.assertEqual(abs_ok, (repo / "src" / "a.py").resolve())
            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.resolve_safe_path(
                    repo, str(repo / "src") + "/../src/a.py", allow_absolute_inside_repo=True
                )
            self.assertEqual(ctx.exception.code, "ERR_PATH_OUTSIDE_REPO")

            # Symlink escape check (skip only if OS denies symlink creation).
            link_path = repo / "escape_link.py"
            try:
                os.symlink(sibling / "secret.py", link_path)
            except OSError:
                self.skipTest("OS denied symlink creation")
            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.resolve_safe_path(repo, "escape_link.py")
            self.assertEqual(ctx.exception.code, "ERR_PATH_OUTSIDE_REPO")

            # Relative symlink to Windows reserved name must fail post-resolution check.
            con_link = repo / "safe_alias.txt"
            try:
                os.symlink("CON", con_link)
            except OSError:
                pass
            else:
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.resolve_safe_path(repo, "safe_alias.txt")
                self.assertEqual(ctx.exception.code, "ERR_UNSAFE_PATH")

    def test_write_json_atomic_preserves_prior_file_on_failure(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "state" / "data.json"
            rl_tool.write_json_atomic(target, {"schema_version": 1, "value": "first"})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["value"], "first")

            with mock.patch("os.replace", side_effect=OSError("simulated disk failure")):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.write_json_atomic(target, {"schema_version": 1, "value": "second"})
                self.assertEqual(ctx.exception.code, "ERR_IO_FAILED")

            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["value"], "first")
            leftovers = [p.name for p in target.parent.iterdir() if p.name.startswith(".tmp-")]
            self.assertEqual(leftovers, [])

            # Non-standard NaN must be rejected with ERR_SCHEMA_INVALID.
            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.write_json_atomic(target, {"schema_version": 1, "bad": float("nan")})
            self.assertEqual(ctx.exception.code, "ERR_SCHEMA_INVALID")

            # O_EXCL collision must not delete a pre-existing file.
            sentinel = target.parent / ".tmp-999-collision"
            sentinel.write_text("keep", encoding="utf-8")
            with mock.patch("os.open", side_effect=FileExistsError("exists")):
                with mock.patch("os.getpid", return_value=999):
                    with mock.patch.object(rl_tool.secrets, "token_hex", return_value="collision"):
                        with self.assertRaises(rl_tool.RLToolError):
                            rl_tool.write_json_atomic(target, {"schema_version": 1, "value": "third"})
            self.assertTrue(sentinel.exists())

    def test_read_json_untrusted_validates_version_and_bool_int(self) -> None:
        rl_tool = _load_rl_tool()
        with tempfile.TemporaryDirectory() as tmp:
            good = _write_text(
                Path(tmp) / "good.json",
                json.dumps({"schema_version": 1, "count": 3, "ratio": 0.5, "extra_future_field": "ok"}),
            )
            parsed = rl_tool.read_json_untrusted(
                good, expected_version=1, required_types={"count": int, "ratio": float}
            )
            self.assertEqual(parsed["count"], 3)

            bad_cases = {
                "corrupt.json": "{not json",
                "array.json": "[1, 2, 3]",
                "wrong_ver.json": '{"schema_version": 2, "count": 1}',
                "bool_ver.json": '{"schema_version": true, "count": 1}',
                "bool_count.json": '{"schema_version": 1, "count": false}',
                "nan.json": '{"schema_version": 1, "count": 1, "ratio": NaN}',
                "bad_type.json": '{"schema_version": 1, "count": "three"}',
                "missing_field.json": '{"schema_version": 1}',
            }
            for name, content in bad_cases.items():
                with self.subTest(name=name):
                    path = _write_text(Path(tmp) / name, content)
                    with self.assertRaises(rl_tool.RLToolError) as ctx:
                        rl_tool.read_json_untrusted(path, expected_version=1, required_types={"count": int})
                    self.assertEqual(ctx.exception.exit_code, 2)
                    self.assertEqual(ctx.exception.code, "ERR_CORRUPT_STATE")

            # bool-as-float check specifically with float requirement.
            bool_ratio = _write_text(
                Path(tmp) / "bool_ratio.json",
                '{"schema_version": 1, "count": 1, "ratio": true}',
            )
            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.read_json_untrusted(
                    bool_ratio, expected_version=1, required_types={"ratio": float}
                )
            self.assertEqual(ctx.exception.code, "ERR_CORRUPT_STATE")

            # Invalid UTF-8 bytes must return ERR_CORRUPT_STATE (not raw UnicodeDecodeError).
            bad_utf8 = Path(tmp) / "bad_utf8.json"
            bad_utf8.write_bytes(b"\xff\xfe{invalid")
            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.read_json_untrusted(bad_utf8, expected_version=1)
            self.assertEqual(ctx.exception.exit_code, 2)
            self.assertEqual(ctx.exception.code, "ERR_CORRUPT_STATE")

    def test_redact_secrets_and_denylist_and_run_git_errors(self) -> None:
        rl_tool = _load_rl_tool()
        # Test each pattern independently so a truncated PEM never masks patterns 2-6.
        redaction_cases = [
            (
                "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEASECRET\n",
                "MIIEowIBAAKCAQEASECRET",
            ),
            (
                "postgres://alice:SuperSecretPass@db.internal:5432/app",
                "SuperSecretPass",
            ),
            (
                "redis://:RedisEmptyUserPass@localhost:6379/0",
                "RedisEmptyUserPass",
            ),
            (
                "Authorization: Bearer abc1234",
                "abc1234",
            ),
            (
                "OPENAI_API_KEY=notprefixedsecret123",
                "notprefixedsecret123",
            ),
            (
                "DATABASE_PASSWORD=hunter2_value",
                "hunter2_value",
            ),
            (
                'password="my secret pass with spaces"',
                "my secret pass with spaces",
            ),
            (
                'password="unclosed secret with spaces',
                "unclosed secret with spaces",
            ),
            (
                '{"api_key": "jsonsecretvalue"}',
                "jsonsecretvalue",
            ),
            (
                "key1=" + "sk-" + "1234567890abcdefghijklmnop",
                "sk-" + "1234567890abcdefghijklmnop",
            ),
            (
                "key2=" + "ghp_" + "1234567890abcdefghijklmnopqrstuvwx",
                "ghp_" + "1234567890abcdefghijklmnopqrstuvwx",
            ),
        ]
        for sample, leak in redaction_cases:
            with self.subTest(leak=leak):
                redacted = rl_tool.redact_secrets(sample)
                self.assertNotIn(leak, redacted)
                self.assertIn("[REDACTED]", redacted)

        # RLToolError redacts message, str(exc), args, and details recursively.
        err = rl_tool.RLToolError(
            "ERR_GIT_FAILED",
            "postgres://u:LEAK_MSG@h/db",
            exit_code=3,
            details={"args": ["clone", "https://u:DETAIL_SECRET@example.com/r.git"]},
        )
        self.assertNotIn("LEAK_MSG", err.message)
        self.assertNotIn("LEAK_MSG", str(err))
        self.assertNotIn("DETAIL_SECRET", json.dumps(err.details))

        # Truncation marker must survive redaction even when cut lands on a token value.
        capped_cut = rl_tool._cap_and_decode(b"dir/token=abc" + b"x" * 70_000)
        self.assertTrue(capped_cut.endswith("...[TRUNCATED]"))
        self.assertNotIn("abcxxx", capped_cut)

        # Secret denylist covers extended key/credential formats and case variants.
        for secret_name in [".ENV", "KEY.PEM", "id_ed25519", "id_ecdsa", ".envrc", ".npmrc", "a.pfx", "credentials.yaml"]:
            self.assertTrue(rl_tool.is_secret_filename(secret_name), msg=secret_name)
        for safe_name in [".env.example", ".env.sample", ".env.template", "src/app.py"]:
            self.assertFalse(rl_tool.is_secret_filename(safe_name), msg=safe_name)

        # run_git timeout, OSError, check=True failure, and _cap_and_decode truncation.
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired(["git"], 15)):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_git(repo, ["clone", "https://u:TIMEPW@host/r.git"])
                self.assertEqual(ctx.exception.exit_code, 3)
                self.assertEqual(ctx.exception.code, "ERR_GIT_TIMEOUT")
                self.assertNotIn("TIMEPW", json.dumps(ctx.exception.details))

            with mock.patch("subprocess.run", side_effect=OSError("git missing")):
                with self.assertRaises(rl_tool.RLToolError) as ctx:
                    rl_tool.run_git(repo, ["status"])
                self.assertEqual(ctx.exception.code, "ERR_GIT_FAILED")

            with self.assertRaises(rl_tool.RLToolError) as ctx:
                rl_tool.run_git(repo, ["rev-parse", "--verify", "HEAD"])
            self.assertEqual(ctx.exception.code, "ERR_GIT_FAILED")

        capped = rl_tool._cap_and_decode(b"token=capsecret " + b"x" * 70_000)
        self.assertTrue(capped.endswith("...[TRUNCATED]"))
        self.assertNotIn("capsecret", capped)


if __name__ == "__main__":
    unittest.main()
