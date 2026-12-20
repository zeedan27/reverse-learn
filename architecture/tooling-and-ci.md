# Tooling & CI SOP (`tools/check.py`, `tools/install.py`)

> **Status:** Active (Cycle 1 — Phase 5, Slice 5.3 Pre-Gate 2 Hardening).
> **Contract Authority:** [schemas.md](./schemas.md) §§1.1–1.2, 2.1–2.2, 2.5, and `REQ-07`.

## 1. Canonical Quality Gate (`tools/check.py`)

### 1.1 CLI Signature & Output Envelopes
- **CLI Signature:** `python tools/check.py [--fast] [--lint-only]`
  - Runtime: Python `>= 3.10` stdlib only (`0` third-party imports); reconfigures `stdout`/`stderr` to UTF-8 on startup.
  - Public Python seam: `run_checks(repo_root: Path, *, fast: bool = False, lint_only: bool = False) -> tuple[int, dict[str, Any]]` and `main(argv: list[str] | None = None, repo_root: Path | None = None) -> int`.
- **Stdout JSON Envelope (`schemas.md` §§2.1–2.2):**
  - Success (`exit 0`):
    ```json
    {"ok": true, "command": "check", "data": {"mode": "full|fast|lint-only", "checks": {}}}
    ```
  - Check failure (`exit 1`, message points to `error.details.issues` and `python tools/check.py`):
    ```json
    {
      "ok": false,
      "command": "check",
      "error": {
        "code": "ERR_CHECK_FAILED",
        "message": "...",
        "details": {"mode": "...", "checks": {}, "issues": [{"check": "...", "path": "...", "message": "..."}]}
      }
    }
    ```
  - Invalid CLI usage (`exit 2`, message redacted/truncated with `--help` hint):
    ```json
    {"ok": false, "command": "check", "error": {"code": "ERR_INVALID_ARGS", "message": "...", "details": {}}}
    ```
  - Unexpected filesystem/runtime error (`exit 3`, e.g. `repo_root.resolve()` raising `OSError`/`RuntimeError`): `ERR_IO_FAILED` JSON envelope with redacted message (zero raw tracebacks). Directory scan `OSError`s inside `skill_dir`/`tests/` are recorded as structured issues.
- **Mode Precedence:** `--lint-only` sets `mode = "lint-only"` (skips `unittest`, even if `--fast` is also supplied); `--fast` sets `mode = "fast"`; default sets `mode = "full"`.

### 1.2 Deterministic Checks `(1)`–`(5)`
1. **`frontmatter`** (`skills/reverse-learn/SKILL.md`):
   - File must exist as a regular non-symlink/non-reparse file resolving inside `skills/reverse-learn/`.
   - Encoding: reject UTF-8 BOM (`b"\xef\xbb\xbf"`), invalid UTF-8, non-ASCII bytes (`ord >= 128`), and Trojan-Source bidi/zero-width characters (`U+200B`–`U+200F`, `U+202A`–`U+202E`, `U+2060`–`U+2069`, `U+FEFF`).
   - Strict stdlib YAML frontmatter parser: requires opening/closing `---` lines, handles single/double-quoted strings with escapes, unquoted scalars, `|`/`|-`/`>`/`>-` block scalars, nested mappings (e.g. `metadata:`), inline comments outside quotes; rejects duplicate top-level keys and unclosed quotes.
   - Allowed top-level keys only: `{name, description, license, compatibility, metadata, allowed-tools}`.
   - `name`: required string, `"reverse-learn"`, regex `^[a-z0-9]+(-[a-z0-9]+)*$`, `1..64` chars.
   - `description`: required string, `50..1024` chars, **zero `<` or `>` characters** (`REQ-07`).
   - `compatibility`: optional string, `<= 500` chars.
   - External cross-check: when `.agents/skills/skill-creator/scripts/quick_validate.py` exists, invoke `[sys.executable, str(qv_path), str(skill_dir)]` with `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `shell=False`, `cwd=repo_root`, `timeout=7` (`--fast`) / `15` (otherwise). Reports `quick_validate: "passed" | "failed" | "skipped"`.
2. **`package_layout_and_budgets` + `evals_schema`**:
   - Verify all 18 required files from `schemas.md` §1.1 exist as regular files inside `skills/reverse-learn/` (rejecting symlinks/reparse points escaping the skill root).
   - Across all `skills/reverse-learn/**/*.md` and `*.json`: reject UTF-8 BOM, invalid UTF-8, and Trojan-Source bidi/zero-width characters.
   - Enforce line budgets (`len(text.splitlines())`):
     - `SKILL.md <= 100`
     - `references/phases/*.md <= 140`
     - `references/bridges/*.md <= 250`, `references/workflows/*.md <= 250`, `references/resources/*.md <= 250` (must include a `## Contents` or `## Table of Contents` section containing at least one `(#...)` anchor link whenever `> 150` lines)
     - `templates/SYLLABUS.template.md <= 120`
     - `templates/DECISION_CARD.template.md <= 80`
     - `templates/DEFENSE_SHEET.template.md <= 150`
   - Validate `skills/reverse-learn/evals/evals.json` strictly:
     - Valid UTF-8 no-BOM JSON; reject duplicate object keys and `NaN`/`Infinity`.
     - Top-level object with `skill_name == "reverse-learn"` and non-empty `evals` list.
     - Each eval item is an object with unique strict `int` `id` (`not isinstance(val, bool)`), non-empty string `prompt`, non-empty string `expected_output`, optional `files` list of safe relative paths that exist as regular files inside `skills/reverse-learn/`, and non-empty list of non-empty string `expectations`.
3. **`markdown_links`**:
   - Scan every `skills/reverse-learn/**/*.md` file using a linear-time parser that skips CommonMark fenced code blocks (`` ``` `` / `~~~`, up to 3 leading spaces) and inline backtick code spans.
   - Ignore external schemes (`http://`, `https://`, `mailto:`).
   - Reject `file://` URIs, absolute paths, UNC paths (`\\...` / `//...`), drive-qualified/drive-relative paths (`C:...`), NTFS ADS (`:` in any path segment), Windows reserved basenames (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, with or without extensions), paths escaping `skills/reverse-learn/` (component-aware `resolved.is_relative_to(skill_dir.resolve())` plus symlink/reparse check), and missing or non-file targets.
   - Verify `#anchor` fragments for intra-file and cross-`.md` non-line anchors against GFM heading slugs (including duplicate `-1`, `-2` suffixes).
4. **`compileall`**:
   - Run Python stdlib `compileall.compile_dir(str(repo_root / d), quiet=1, maxlevels=10)` in-process across existing directories among `("skills", "tools", "tests")`, capturing stdout/stderr diagnostics (stdlib `compile_file()` catches syntax/encoding errors and returns `False`; `_check_compileall` catches `OSError`) without spawning redundant `python.exe` subprocesses.
5. **`unittest`**:
   - `--lint-only`: skipped (`skipped: true`, `passed: true`).
   - `--fast`: sets `RL_FAST_CHECK=1` in child env. When `tests/` contains `> 1` top-level `test_*.py` modules and zero nested `test_*.py` files under subdirectories, executes each module concurrently via `ThreadPoolExecutor(max_workers=min(4, len(test_files)))` (`[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", f.name, "-v"]`, `timeout=45` per module) and aggregates pass/fail deterministically in sorted filename order. Falls back to single-process `unittest discover` when `len(test_files) <= 1` or nested test subdirs exist.
   - Full mode (`full`): explicitly pops `RL_FAST_CHECK` from child env. When `tests/` contains `> 1` top-level `test_*.py` modules and zero nested `test_*.py` files under subdirectories, executes non-benchmark modules (`not in BENCHMARK_TEST_MODULES`, currently `{"test_rl_recon.py"}`) concurrently via `ThreadPoolExecutor(max_workers=min(4, len(other_files)))` (`timeout=180` per module), then executes benchmark modules sequentially and completely uncontended (`timeout=180` per module) for accurate 5,000-file latency benchmarking, aggregating results deterministically in sorted filename order. Falls back to single-process `unittest discover` (`timeout=180`) when `len(test_files) <= 1` or nested test subdirs exist.
   - Zero-test guard (Python `3.10`–`3.11` parity): fails loudly (`passed: false`) if `tests/` contains zero `test_*.py` modules (`modules_run: 0`) or if any `unittest` invocation reports `Ran 0 tests` (preventing silent `exit 0` passes on Python `3.10`–`3.11`).

### 1.3 Security & Subprocess Boundaries
- All subprocess calls use `shell=False`, explicit `cwd=repo_root`, bounded timeouts (`7s` `quick_validate.py` in `--fast` mode or `15s` otherwise; `45s` fast test module; `180s` full test suite — deliberate test-runner exception to `rl_tool.py`'s `INV-03` `15s` git-subprocess bound), and UTF-8 decoding with replacement.
- Worst-case `--fast` sequential budget (`7s` `quick_validate.py` + `45s` concurrent test batch = `52s`, in-process `compileall.compile_dir`) stays strictly inside `.agents/hooks.json`'s `typecheck-at-stop` `timeout: 60`.
- Captured error snippets (including `OSError`/`TimeoutExpired` messages and CLI usage errors) are truncated to `<= 4,000` chars and passed through harmonized secret-pattern redaction (private keys, bare `Bearer` tokens, key/secret/token/password assignments including unclosed quotes, `sk-`/`gh[pousr]_`/`github_pat_`/`AIza`/`AKIA`/`xox[baprs]-` tokens, JWTs, and URL credentials) before entering JSON output.
- `.agents/hooks.json` `typecheck-at-stop` automatically invokes `python tools/check.py --fast` once `tools/check.py` exists (`timeout: 60`).

---

## 2. Cross-Host Installer (`tools/install.py`)

### 2.1 CLI Signature, Public Seams & Envelopes
- **CLI Signature:** `python tools/install.py [--target antigravity|claude|all] [--mode link|copy] [--dest-root <custom_dir>] [--uninstall] [--verify]`
  - Runtime: Python `>= 3.10` stdlib only (`0` third-party imports); reconfigures `stdout`/`stderr` to UTF-8 on startup.
  - Public Python seams: `run_install(repo_root: Path, *, target: str | None = None, mode: str = "link", dest_root: Path | None = None, uninstall: bool = False, verify: bool = False) -> tuple[int, dict[str, Any]]` and `main(argv: list[str] | None = None, repo_root: Path | None = None) -> int`.
- **Target Resolution:**
  - When `--dest-root` is omitted, `--target` defaults to `"all"`:
    - `antigravity` → `Path.home() / ".gemini" / "config" / "skills" / "reverse-learn"`
    - `claude` → `Path.home() / ".claude" / "skills" / "reverse-learn"`
    - `all` → `[("antigravity", ...), ("claude", ...)]`
  - When `--dest-root <custom_dir>` is provided:
    - `--target` omitted → `[("custom", dest_root / "reverse-learn")]`.
    - `--target antigravity` or `--target claude` → `[(target, dest_root / "reverse-learn")]`.
    - `--target all` explicitly specified → rejected (`exit 2`, `ERR_INVALID_ARGS`) because two hosts cannot share one `<dest_root>/reverse-learn` directory.
  - `--uninstall` combined with `--verify` → rejected (`exit 2`, `ERR_INVALID_ARGS`).
- **Stdout JSON Envelope (`schemas.md` §§2.1–2.2):**
  - `command`: `"install"`.
  - Success (`exit 0`):
    ```json
    {"ok": true, "command": "install", "data": {"action": "install|uninstall", "mode": "link|copy|null", "source": "...", "verified": true, "results": []}}
    ```
  - Invalid usage / unsafe path / source validation failure (`exit 2`, with `--help` or concrete remediation hints): `ERR_INVALID_ARGS`, `ERR_UNSAFE_PATH`, `ERR_SCHEMA_INVALID`.
  - Filesystem or link-creation failure (`exit 3`, reserving budget before appending partial-operation guidance when `details.completed_results` is non-empty so truncation never drops the recovery hint): `ERR_IO_FAILED`.
  - `_error_envelope` recursively redacts strings inside `error.details` using the same harmonized secret-pattern set (including quoted `Bearer` tokens, escaped quotes, `gh[pousr]_`, `sk-` `>= 12` chars, and bounded URL scheme regexes).

### 2.2 Pre-Validation, Link/Copy & Uninstall Safety Rules
1. **Fail-Closed Pre-Validation (Before Any Filesystem Mutation):**
   - Validate source `skills/reverse-learn/`: on install, regular directory; `SKILL.md` exists as a regular non-reparse file (`<= 64 KB`) passing UTF-8 no-BOM, ASCII-only (`ord < 128`, no disallowed control chars), `<= 100` lines, allowed frontmatter keys (`{name, description, license, compatibility, metadata, allowed-tools}`), `name == "reverse-learn"`, `description` `50..1024` chars with zero `<`/`>` (`REQ-07`), and `compatibility <= 500` chars (ASCII & bidi checks re-run on decoded scalar values); `scripts/` and `scripts/rl_tool.py` exist as regular non-reparse entries; zero symlinks/reparse points exist inside `skills/reverse-learn/` (ignoring `__pycache__` only). On `--uninstall`, skip source lint/schema checks so a broken checkout never blocks uninstall (still resolving `source_dir` when present for overlap protection).
   - Validate every `--dest-root` (raw string checked *before* `Path()` normalization so `""` never turns into `"."`) and resolved destination path: reject empty/whitespace, NUL bytes, drive-relative paths (`C:rel`), NTFS ADS (`:` in any non-drive path segment after stripping `\\?\` on Windows), Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, including trailing spaces/dots before end or extension), existing non-directory `--dest-root`, or any destination equal to, inside, or ancestor of `source_dir` (`exit 2`, `ERR_UNSAFE_PATH`).
   - Classify all targets via `os.lstat` (checking `stat.S_ISLNK` and Windows `FILE_ATTRIBUTE_REPARSE_POINT`) *before* modifying any target so a hostile second target in `--target all` aborts cleanly without mutating the first target.
2. **Link Mode (`--mode link`):**
   - POSIX: `os.symlink(source_resolved, dest_path, target_is_directory=True)` (`link_type = "symlink"`).
   - Windows: attempts `os.symlink(source_resolved, dest_path, target_is_directory=True)` (`link_type = "symlink"`); on `OSError`, falls back to `[%SystemRoot%\System32\cmd.exe, "/d", "/c", "mklink", "/J", str(dest_path), str(source_resolved)]` (`link_type = "junction"`, `shell=False`, `cwd=str(dest_path.parent)`, `timeout=15`, OEM decoding on Windows) **only** after rejecting `cmd.exe` metacharacters/delimiters (`&`, `|`, `<`, `>`, `^`, `%`, `!`, `"`, `;`, `,`, `=`, `\r`, `\n`, `\x00`) in both paths (`exit 2`, `ERR_UNSAFE_PATH`).
   - Never silently falls back to `--mode copy`; reports `exit 3` (`ERR_IO_FAILED`) instructing the user to retry with `--mode copy`.
3. **Copy Mode (`--mode copy`):**
   - Stages into sibling temp directory `.reverse-learn.tmp-<pid>-<rand>` excluding root `evals/`, any `__pycache__/` or `node_modules/`, `*.pyc`, and `.DS_Store` (case-insensitive on directory/file names; file globs applied to files only; refusing any symlink/reparse point encountered; `os.walk(..., onerror=...)` fails loudly).
   - Swaps into `dest_path` using a sibling backup directory (restoring backup on swap failure, surfacing any orphaned `backup_path` in `error.details`, and cleaning staging dir in `finally`). Multi-target `--target all` failures include `details.completed_results`.
4. **Uninstall & Reinstall Overwrite Guard:**
   - Absent → `--uninstall` returns `exit 0` (`removed: false, already_absent: true`).
   - Regular file (not directory, not link) → refused (`exit 2`, `ERR_UNSAFE_PATH`).
   - Directory symlink or NTFS junction: if dangling/broken, safe to uninstall or replace; if live, must resolve to a directory whose `SKILL.md` is a regular non-reparse file declaring `name == "reverse-learn"` (live links to non-directories or foreign directories are refused with `exit 2`, `ERR_UNSAFE_PATH`). On removal, deletes **only** the link entry (`os.rmdir` for dir symlink/junction on Windows, `os.unlink` on POSIX / file link, without calling `os.chmod` through links); **never** calls `shutil.rmtree` on a link so source files stay untouched. Regular-directory removal walks top-down via an explicit `os.scandir()` stack checking `os.lstat` before descending and unlinks any nested symlink/reparse point directly (safe on Python 3.10–3.11 as well as 3.12+), clearing read-only bits on Windows `PermissionError` before retrying once.
   - Regular directory → refused (`exit 2`, `ERR_UNSAFE_PATH`) unless `dest_path / "SKILL.md"` exists as a regular non-reparse file whose frontmatter declares `name == "reverse-learn"`.
5. **Verification (`--verify`):**
   - Runs **before** deleting any previous target's backup: if `--verify` fails on a fresh install, removes the broken newly-created target before returning the error; if `--verify` fails on a reinstall, removes the broken newly-created target and restores `backup_path` back to `dest_path` before raising.
   - Confirms `dest_path` resolves to a directory, `dest_path / "SKILL.md"` passes frontmatter validation, `dest_path / "scripts"` and `dest_path / "scripts" / "rl_tool.py"` exist as regular non-reparse entries, and `[sys.executable, "-B", str(rl_tool), "--help"]` (`shell=False`, `cwd=str(dest_path)`, `timeout=15`, `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `PYTHONDONTWRITEBYTECODE=1`) exits `0`.
   - In `--mode copy`, additionally confirms `dest_path / "evals"` is absent and zero `__pycache__` directories exist under `dest_path`.
   - Captured OS/subprocess error snippets are truncated to `<= 4,000` chars and secret-redacted before entering JSON output.

---

## 3. CI/CD Workflow & Release Packaging Contract (`.github/workflows/ci.yml`)

### 3.1 Triggers, Permissions & Supply-Chain Pinning
- **Triggers:** `push` on `main` and `master`, `pull_request`, and manual `workflow_dispatch`.
- **Least-Privilege Permissions:** Top-level `permissions: contents: read` (zero write scopes, zero secret access).
- **Concurrency:** Group by `${{ github.workflow }}-${{ github.ref }}` with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` so superseded PR pushes cancel cleanly while `main`/`master` branch pushes run to completion.
- **40-Char Commit SHA Pinning Policy:** Every third-party GitHub Action is pinned to a verified full 40-char commit SHA resolved live via `gh api` (never floating `@v*`, `@main`, or `@latest` tags):
  - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`v7.0.1`)
  - `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`v7.1.0`)
- **Job Timeout:** Explicit `timeout-minutes: 15` per matrix leg.

### 3.2 Cross-OS & Python Compatibility Matrix
- **Matrix (`fail-fast: false`):**
  - `os: [ubuntu-latest, windows-latest]`
  - `python-version: ["3.10", "3.13"]`
- **Purpose:** Proves minimum Python `3.10` stdlib compatibility (including the `tomllib`-absent TOML fallback and `datetime.timezone.utc` in `rl_tool.py`) alongside modern Python `3.13` across POSIX and Windows NTFS/Git (`git worktree`, path containment, UTF-8 encoding).

### 3.3 Required CI Verification Steps (Deterministic Parity)
1. **Pre-Install Stdlib-Only Runtime Check:** Before installing any pip package, parse every `.py` file under `skills/`, `tools/`, and `tests/` with Python `ast` and assert that every non-relative top-level import is in `sys.stdlib_module_names`, the version-guarded Python `3.11+` stdlib set (`{"tomllib"}`, wrapped in `try/except ImportError`), or an internal repo module (`rl_tool`, `check`, `install`, `tests`, `tools`, `skills`). Fails loudly if any third-party runtime dependency is introduced.
2. **Pinned Dev-Only Validator Dependency:** Install `PyYAML==6.0.3` solely for `.agents/skills/skill-creator/scripts/quick_validate.py` and `package_skill.py` so `quick_validate` executes as `"passed"` (never `"skipped"`).
3. **Canonical Quality Gate & Bytecode Compile:**
   - Run `python tools/check.py` (full mode, uncontended 5,000-file `recon` latency benchmark included) with `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8`, verifying `exit 0`, `"ok": true`, and `data.checks.frontmatter.quick_validate == "passed"`.
   - Run `python -m compileall -q skills/ tools/ tests/`.
4. **Release `.skill` Bundle Packaging Check:**
   - Run `PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist`.
   - Inspect `.tmp/dist/reverse-learn.skill` with `zipfile.ZipFile`, asserting exact `17` runtime entries (including `SKILL.md` and `scripts/rl_tool.py`) with `evals/` and `__pycache__/` excluded, then remove `.tmp/dist`.
5. **Cross-OS Installer Verification & Rollback Check:**
   - Run `python tools/install.py --mode link --dest-root .tmp/ci-install-link --verify` twice (verifying idempotent `status == "unchanged"` on the second run across both POSIX and Windows), then `--uninstall` and verify `not os.path.lexists(...)` and intact source `SKILL.md`.
   - Run `python tools/install.py --mode copy --dest-root .tmp/ci-install-copy --verify` (`exit 0`, `ok: true`, `verified: true`), then `--uninstall` (`removed: true`), confirm source `skills/reverse-learn/SKILL.md` remains intact and `not os.path.lexists(...)`, and clean up `.tmp/ci-install-*`.

### 3.4 Merge Enforcement
- Feature-branch pull requests into `main`/`master` must require all 4 matrix legs (`ubuntu-latest`/`windows-latest` × Python `3.10`/`3.13`) to pass green before merge.
