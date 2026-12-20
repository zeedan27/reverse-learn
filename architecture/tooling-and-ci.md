# Tooling & CI SOP (`tools/check.py`, `tools/install.py`)

> **Status:** Active (Cycle 1 — Phase 3, Slice 3.8).
> **Contract Authority:** [schemas.md](./schemas.md) §§1.1–1.2, 2.1–2.2, 2.5, and `REQ-07`.

## 1. Canonical Quality Gate (`tools/check.py`)

### 1.1 CLI Signature & Output Envelopes
- **CLI Signature:** `python tools/check.py [--fast] [--lint-only]`
  - Runtime: Python `>= 3.10` stdlib only (`0` third-party imports).
  - Public Python seam: `run_checks(repo_root: Path, *, fast: bool = False, lint_only: bool = False) -> tuple[int, dict[str, Any]]` and `main(argv: list[str] | None = None, repo_root: Path | None = None) -> int`.
- **Stdout JSON Envelope (`schemas.md` §§2.1–2.2):**
  - Success (`exit 0`):
    ```json
    {"ok": true, "command": "check", "data": {"mode": "full|fast|lint-only", "checks": {}}}
    ```
  - Check failure (`exit 1`):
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
  - Invalid CLI usage (`exit 2`):
    ```json
    {"ok": false, "command": "check", "error": {"code": "ERR_INVALID_ARGS", "message": "...", "details": {}}}
    ```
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
   - Run `[sys.executable, "-m", "compileall", "-q", *existing_dirs]` for existing directories among `("skills", "tools", "tests")` with `shell=False`, `cwd=repo_root`, `timeout=7` (`--fast`) / `15` (otherwise), `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`.
5. **`unittest`**:
   - `--lint-only`: skipped (`skipped: true`, `passed: true`).
   - `--fast`: sets `RL_FAST_CHECK=1` in child env. When `tests/` contains `> 1` top-level `test_*.py` modules and zero nested `test_*.py` files under subdirectories, executes each module concurrently via `ThreadPoolExecutor(max_workers=min(4, len(test_files)))` (`[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", f.name, "-v"]`, `timeout=45` per module) and aggregates pass/fail deterministically in sorted filename order. Falls back to single-process `unittest discover` when `len(test_files) <= 1` or nested test subdirs exist.
   - Full mode (`full`): explicitly pops `RL_FAST_CHECK` from child env and runs sequential `[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]` (`timeout=180`) for uncontended 5,000-file latency benchmarking.

### 1.3 Security & Subprocess Boundaries
- All subprocess calls use `shell=False`, explicit `cwd=repo_root`, bounded timeouts (`7s` validator/compileall in `--fast` mode or `15s` otherwise; `45s` fast test module; `180s` full test suite — deliberate test-runner exception to `rl_tool.py`'s `INV-03` `15s` git-subprocess bound), and UTF-8 decoding with replacement.
- Worst-case `--fast` sequential budget (`7s` `quick_validate` + `7s` `compileall` + `45s` concurrent test batch = `59s`) stays strictly inside `.agents/hooks.json`'s `typecheck-at-stop` `timeout: 60`.
- Captured error snippets (including `OSError`/`TimeoutExpired` messages) are truncated to `<= 4,000` chars and passed through secret-pattern redaction before entering JSON output.
- `.agents/hooks.json` `typecheck-at-stop` automatically invokes `python tools/check.py --fast` once `tools/check.py` exists (`timeout: 60`).

---

## 2. Cross-Host Installer (`tools/install.py` — Planned in Slice 3.9)
- **Command:** `python tools/install.py [--target antigravity|claude|all] [--mode link|copy] [--dest-root <custom_dir>] [--uninstall] [--verify]`
- **Default targets:** `~/.gemini/config/skills/reverse-learn` (`antigravity`) and `~/.claude/skills/reverse-learn` (`claude`).
- **Safety contract:** `--mode link` uses NTFS directory junction (`cmd /c mklink /J`) on Windows or POSIX symlink; `--mode copy` excludes `evals/` and `__pycache__/`; `--uninstall` refuses (`exit 2`, `ERR_UNSAFE_PATH`) if a target directory lacks `SKILL.md`. Full operational SOP expands in Slice 3.9.
