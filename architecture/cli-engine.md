# CLI Engine SOP (`skills/reverse-learn/scripts/rl_tool.py`)

> **Status:** Active (Cycle 1 — Phase 4, Slice 4.2 Polished).
> **Contract Authority:** [schemas.md](./schemas.md) owns all JSON shapes, exit codes, error codes, and behavioral invariants.

## 1. Runtime Seam & Compatibility
- **Single Canonical Module:** `skills/reverse-learn/scripts/rl_tool.py` owns shared CLI constants, envelope routing, path containment, secret detection/redaction, atomic JSON persistence, untrusted JSON parsing, bounded `git` execution, and all subcommand handlers.
- **Dependencies:** Python `>= 3.10` standard library only (`0` third-party PyPI imports).
- **Python 3.10 Portability:** Use `datetime.timezone.utc` (never `datetime.UTC`) and a stdlib TOML fallback (`_parse_toml_fallback`) when `tomllib` (added in Python 3.11) is unavailable.
- **UTF-8 I/O:** Reconfigure `sys.stdout` / `sys.stderr` to UTF-8 when supported and pass explicit `encoding="utf-8"` on all text reads/writes so Windows `cp1252` locales never crash on non-ASCII repository paths or content.

## 2. Envelope & Exit Code Contract
- Every command prints exactly one UTF-8 JSON object to `stdout`:
  - Success (`exit 0`): `{"ok": true, "command": "<cmd>", "data": {...}}`
  - Failure (`exit 1 | 2 | 3`): `{"ok": false, "command": "<cmd>", "error": {"code": "<ERR_*>", "message": "...", "details": {...}}}`
- Exit codes follow [schemas.md](./schemas.md) Section 2.2:
  - `0`: success
  - `1`: domain validation failure (`ERR_BROKEN_CITATIONS`, `ERR_CHECK_FAILED`)
  - `2`: invalid CLI usage, schema violation, corrupt JSON, or path containment violation (`ERR_INVALID_ARGS`, `ERR_SCHEMA_INVALID`, `ERR_PATH_OUTSIDE_REPO`, `ERR_UNSAFE_PATH`, `ERR_CORRUPT_STATE`)
  - `3`: missing repo, git precondition failure, timeout, or I/O error (`ERR_REPO_NOT_FOUND`, `ERR_NOT_GIT_REPO`, `ERR_UNBORN_HEAD`, `ERR_SANDBOX_EXISTS`, `ERR_SANDBOX_INVALID`, `ERR_GIT_TIMEOUT`, `ERR_GIT_FAILED`, `ERR_IO_FAILED`)
- `argparse` uses a custom subclass raising `RLToolError` so invalid flags return a JSON envelope with `ERR_INVALID_ARGS` (`exit 2`, redacted and pointing to `--help`) rather than raw plain-text stderr. `--help` / `-h` exits `0` cleanly and documents exit codes (`0`–`3`).
- Every user-facing error envelope states what failed plus a concrete next command or remediation (e.g., `sandbox status`, backing up only the corrupt file before `state init` — warning that `--overwrite` resets all three state files — `--home-dir` / `REVERSE_LEARN_HOME`, or fixing `error.details.broken`).
- `main()` catches unexpected `(OSError, RuntimeError)` in addition to `RLToolError` and emits a structured, secret-redacted `ERR_IO_FAILED` (`exit 3`) JSON envelope so raw Python tracebacks never leak.

## 3. Shared Core Helpers & Threat Boundaries

### 3.1 `is_secret_filename(rel_path)` (`REQ-01`, `T-02`)
Hard denylist checked **before** any file open, byte read, binary sniff, or LOC count:
- `.env` and `.env.*` (case-insensitive basename), **except** allowlisted template files: `.env.example`, `.env.sample`, `.env.template`
- `.envrc`, `.npmrc` (case-insensitive basename)
- `*.pem`, `*.key`, `*.p12`, `*.pfx` (case-insensitive)
- `id_rsa*`, `id_ed25519*`, `id_ecdsa*` (case-insensitive basename prefix)
- `*credentials*.json`, `*credentials*.yaml`, `*credentials*.yml` (case-insensitive basename)

Files matching this denylist are recorded by relative POSIX path in `secret_files_present_unopened` and are **never opened**.

### 3.2 `resolve_safe_path(repo_root, raw_path, *, allow_absolute_inside_repo=False)` (`T-01`)
Rejects unsafe paths with `ERR_UNSAFE_PATH` or `ERR_PATH_OUTSIDE_REPO` (`exit 2`):
1. Empty/whitespace string or embedded `\x00` NUL byte → `ERR_UNSAFE_PATH`.
2. Backslashes normalized to `/` for segment inspection (while preserving Windows drive detection).
3. Absolute path (leading `/`, `\\`, or Windows drive root like `C:/`): rejected unless `allow_absolute_inside_repo=True` (and `..` segments are still rejected *before* resolution). UNC paths (`//...` / `\\...`) are rejected immediately with `ERR_PATH_OUTSIDE_REPO` before calling `.resolve()` to avoid Windows SMB network probes. Windows drive-relative paths (`C:rel`) are always rejected with `ERR_UNSAFE_PATH`.
4. Relative segment checks on every path component (both **before** and **after** `.resolve()`):
   - `..` traversal segment → `ERR_PATH_OUTSIDE_REPO`
   - `:` character (NTFS alternate data streams or embedded drive specifier) → `ERR_UNSAFE_PATH`
   - Trailing `.` or space (except literal `.`) → `ERR_UNSAFE_PATH`
   - Windows reserved basename (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, case-insensitive, with or without extension) → `ERR_UNSAFE_PATH`
5. Component-aware containment: resolve `repo_root` and candidate via `Path.resolve()`, then require `resolved.is_relative_to(resolved_root)` (catches symlink escapes and sibling-prefix bypasses such as `../repo-other/a.py`).

### 3.3 `redact_secrets(text)` (`T-02`)
Best-effort defense-in-depth scrubbing applied to subprocess outputs, error messages **and `details`**, and extracted manifest strings (e.g. `package.json` `scripts`, `pyproject.toml` PEP 508 URLs) before serialization or emission:
- PEM private key blocks (`-----BEGIN ... PRIVATE KEY-----` through `-----END ... PRIVATE KEY-----` or end-of-string for truncated keys)
- Credentials embedded in URLs (`scheme://[user]:password@host` → `scheme://[user]:[REDACTED]@host`)
- HTTP `Bearer <token>` values (any non-whitespace token)
- Common API token prefixes (`ghp_`, `github_pat_`, `sk-`, `AIza`, `AKIA`, `xox[baprs]-`)
- JWT three-segment strings (`eyJ...`)
- Generic/prefixed env, CLI, and JSON assignments matching `api[_-]?key`, `secret`, `token`, `password`, or `passwd` (handling quoted values with spaces and JSON `"key": "value"` syntax)

### 3.4 `write_json_atomic(path, payload, *, dir_mode=0o700, file_mode=0o600)` (`INV-02`, `T-07`)
1. Serialize and validate strict RFC 8259 JSON in memory (`json.dumps(..., indent=2, ensure_ascii=False, allow_nan=False) + "\n"`, UTF-8 bytes) before touching disk.
2. Ensure parent directory exists (applying `dir_mode` on POSIX best-effort when newly created).
3. Create sibling temp file `.tmp-<pid>-<random>` in `path.parent` using `os.open(..., os.O_WRONLY | os.O_CREAT | os.O_EXCL, file_mode)` (no symlink following); only unlink in `finally` if this call actually created the temp file.
4. Write bytes, `flush()`, `os.fsync(fd)`, and **close the descriptor before replacing** (mandatory on Windows NTFS).
5. Atomically swap via `os.replace(tmp_path, path)`.
6. On any exception, close any open fd and unlink `tmp_path` in `finally` (if created by this call), leaving the prior valid file untouched.

### 3.5 `read_json_untrusted(path, *, expected_version=1, required_types=None)` (`schemas.md` §2.3)
- Parses file strictly as UTF-8 RFC 8259 JSON (rejecting `NaN`/`Infinity`/`-Infinity`); I/O errors raise `ERR_IO_FAILED` (`exit 3`); invalid UTF-8 (`UnicodeDecodeError`), malformed JSON, or non-`dict` root raises `ERR_CORRUPT_STATE` (`exit 2`).
- Checks `schema_version` is an exact `int` (explicitly rejecting `bool`) equal to `expected_version`; otherwise raises `ERR_CORRUPT_STATE`.
- Checks every field in `required_types` is present and matches its expected Python type (rejecting `bool` when `int` or `float` is required).
- Ignores unknown additive top-level fields for forward compatibility.

### 3.6 `run_git(repo_root, args, *, timeout=15)` (`INV-03`, `T-04`)
- Executes `subprocess.run(["git", *args], shell=False, cwd=str(repo_root), capture_output=True, timeout=timeout)`.
- Decodes `stdout`/`stderr` as UTF-8 (`errors="replace"`).
- Truncates each stream at `65,536` UTF-8 bytes with `"...[TRUNCATED]"` suffix.
- Runs `redact_secrets()` before putting any snippet into `RLToolError` messages or `details`.
- `subprocess.TimeoutExpired` raises `ERR_GIT_TIMEOUT` (`exit 3`) with `sandbox status` recovery guidance.
- `FileNotFoundError` / `OSError` raises `ERR_GIT_FAILED` (`exit 3`) instructing the user to ensure `Git >= 2.25` is installed on `PATH`.
- Non-zero git exits (when `check=True`) raise `ERR_GIT_FAILED` (`exit 3`) pointing to `git status` or `rl_tool.py sandbox status`.

## 4. `recon` Subcommand (`rl_tool.py recon --repo <path>`)

### 4.1 Inputs & Preconditions
- Rejects empty/whitespace `--repo` with `ERR_INVALID_ARGS` (`exit 2`).
- Validates `--repo` exists and is a directory; otherwise raises `ERR_REPO_NOT_FOUND` (`exit 3`).
- Verifies `<repo_root>/.reverse-learn` is not a symlink or NTFS junction/reparse point before writing `recon.json` (raises `ERR_UNSAFE_PATH` / `ERR_PATH_OUTSIDE_REPO`, `exit 2`).
- Never mutates any tracked or untracked file in `<repo>` outside `.reverse-learn/` (`INV-01`).

### 4.2 Walk, Skip & Resource Caps (`T-05`)
- Uses a single-threaded `os.scandir` stack (`follow_symlinks=False` on `is_dir`, `is_file`, and `stat`) sorting `subdirs` by `child_rel` and `file_entries` by `entry.name` for deterministic traversal without redundant NTFS syscalls.
- Prunes ignored directories in-place (case-sensitive canonical names):
  `node_modules`, `.git`, `.next`, `dist`, `build`, `target`, `venv`, `.venv`, `__pycache__`, `.reverse-learn`, `coverage`.
- Skips **both** symlinks and Windows NTFS junctions / reparse points (`FILE_ATTRIBUTE_REPARSE_POINT`) without following them.
- Hard caps:
  - `MAX_WALK_FILES = 10_000` (sets `truncated = True` if another non-secret file exists beyond the cap).
  - `MAX_LOC_FILE_BYTES = 1_048_576` (`1 MB`): files larger than this are counted in `files_scanned` with `loc = 0` and not read; manifest readers also enforce `MAX_LOC_FILE_BYTES`.
  - Binary sniff: reads the file once in binary mode; checks the first `4,096` bytes for `\x00`; if present, marks `loc = 0` and stops reading. Otherwise counts non-empty lines.
- **Bounded Concurrent Read-Only LOC Counting:** Secret files are filtered out in the single-threaded walk **before** any `stat()` or queuing. When `>= 64` non-secret files are collected, `_count_nonempty_loc` runs via stdlib `concurrent.futures.ThreadPoolExecutor(max_workers=min(8, (os.cpu_count() or 4) * 2))` with `ex.map(..., chunksize=64)` (zero shared mutable state, exact input order preserved); smaller repos run sequentially. Aggregation (`total_loc`, `by_language`, `largest_files`) remains single-threaded and deterministic.
- For files matching `is_secret_filename`: adds relative POSIX path to `secret_files_present_unopened` and `continue`s **without opening or stat'ing**.

### 4.3 Manifest & Config Extraction
- `env_example_keys` (`REQ-02`): parses repo-root `.env.example`, `.env.sample`, `.env.template` (sorted unique keys, bounded to `MAX_LOC_FILE_BYTES`), ignoring blanks and `#` comments, splitting on first `=`, optional leading `export ` stripped, keeping only keys matching `^[A-Za-z_][A-Za-z0-9_]*$`, discarding values completely.
- `package_json`: extracts `path`, redacted `scripts`, sorted `dependencies` names, sorted `dev_dependencies` names.
- `pyproject_toml` (additive optional key): extracts `path`, `project_name`, redacted `dependencies` via `tomllib` (3.11+) or `_parse_toml_fallback` (3.10).
- `requirements_txt` (additive optional key): extracts `path` and package names stripped of comments/version specifiers (skipping URL/VCS lines such as `git+...` / `https://...`).
- `cargo_toml` (additive optional key): extracts `path`, `package_name`, `dependencies` via `tomllib` or `_parse_toml_fallback`.
- `detected_configs`: detects `tsconfig.json`, `prisma/schema.prisma`, `Dockerfile`, `docker-compose.yml`, `docker-compose.yaml`, `compose.yml`, `compose.yaml`, direct children `.github/workflows/*.yml` and `.github/workflows/*.yaml`, plus top-level config files matching exact known names.

### 4.4 Local-Only Git Detection & Idempotent Exclude
- Checks `(repo_root / ".git").exists()` first so a non-git directory inside an enclosing git repository never walks upward to the parent repo.
- If present, verifies `git rev-parse --show-toplevel` resolves to `repo_root` (`Path.resolve()`); otherwise treats as `is_git_repo = False`.
- For true git repos:
  - Ensures `<git-common-dir>/info/exclude` (resolved via `git rev-parse --git-path info/exclude`) contains an exact `.reverse-learn/` line, appending it at most once (`git_exclude_configured = True`).
  - Checks `git rev-parse --verify HEAD`: non-zero → `has_commits = False`, `commit_count = 0`, `latest_commit_date = None`, `hotspots = []`.
  - When commits exist: counts total commits (`git rev-list --count HEAD`), latest commit date (`git log -1 --format=%cs`), and file churn hotspots (`git -c core.quotepath=false log -n 200 --name-only --pretty=format:%x1e`), keeping top `15` existing non-secret paths sorted by `(-commits, path)`. If `git log` output hits the `64 KB` cap, marks `truncated = True` and ignores any incomplete trailing line.

### 4.5 Deterministic Size Cap (`INV-04`)
- Output path: `<repo_root>/.reverse-learn/recon.json` via `write_json_atomic` (after verifying `.reverse-learn` is not a symlink/junction).
- Hard ceiling: `24,576` UTF-8 bytes.
- If serialized bytes exceed `24,576`, sets `"truncated": true` and progressively trims:
  1. `tree_depth_3` (down to `100`, `40`, `15`, `0`)
  2. `largest_files` (down to `15`, `8`, `3`, `0`)
  3. `candidate_entrypoints` (down to `15`, `8`, `3`, `0`)
  4. `git_summary.hotspots` (down to `10`, `5`, `0`)
  5. `manifests` dependency/script lists (capped to `30`, `10`, `0`) and `env_example_keys` (capped to `40`, `15`, `0`)
  6. `detected_configs`, `secret_files_present_unopened`, and unbounded string fields (`repo_name`, `project_name`, `package_name` capped to `128` chars), then `totals.by_language` trimmed to top entries sorted by `(-loc, name)`.
  If still above `24,576` bytes in a pathological case, raises `ERR_SCHEMA_INVALID` rather than writing an oversized file.

### 4.6 Stdout Digest
Returns `{"ok": true, "command": "recon", "data": {...}}` containing `recon_path`, `repo_name`, `is_git_repo`, `git_exclude_configured`, `truncated`, `bytes_written`, `files_scanned`, `total_loc`, and `secret_files_count` (never raw secret names or file contents).

## 5. `verify-cite` Subcommand (`rl_tool.py verify-cite`)

### 5.1 Signature & Pure Read-Only Guarantee
- `python rl_tool.py verify-cite --repo <path> --target <file_or_dir> [--require-citations] [--check-tags]`
- Strictly read-only: creates or modifies zero files or directories inside `<repo>`.

### 5.2 `--repo` & `--target` Preconditions
- `--repo`: empty/whitespace → `ERR_INVALID_ARGS` (`exit 2`); missing or non-directory → `ERR_REPO_NOT_FOUND` (`exit 3`).
- `--target`: empty/whitespace → `ERR_INVALID_ARGS` (`exit 2`).
- Validated via `resolve_safe_path(repo_root, raw_target, allow_absolute_inside_repo=True)`:
  - Traversal, escape, or UNC path → `ERR_PATH_OUTSIDE_REPO` (`exit 2`).
  - NUL byte, Windows reserved basename, ADS colon, trailing dot/space, or drive-relative path → `ERR_UNSAFE_PATH` (`exit 2`).
  - Secret file matching `is_secret_filename` → `ERR_UNSAFE_PATH` (`exit 2`).
  - Symlink/NTFS junction targeting outside `--repo` or broken reparse point → `ERR_PATH_OUTSIDE_REPO` / `ERR_UNSAFE_PATH` (`exit 2`).
  - Missing target → `ERR_INVALID_ARGS` (`exit 2`).
  - Single file whose extension is not `.md` or `.json` → `ERR_INVALID_ARGS` (`exit 2`).

### 5.3 Directory Walk Rules
- Deterministic sorted relative POSIX order over `.md` and `.json` files (case-insensitive extension).
- Skips symlinks and Windows NTFS junctions/reparse points (`_is_reparse_or_symlink`).
- Skips secret files matching `is_secret_filename` without opening.
- Skips `SKIP_DIRS - {".reverse-learn"}` so `.reverse-learn/` artifacts are scanned normally while vendor/build dirs are skipped.
- Skips `<repo_root>/.reverse-learn/sandbox` unless `--target` is explicitly inside that sandbox directory.
- Unreadable subdirectories (`PermissionError` / `OSError` during `os.scandir`) raise `ERR_IO_FAILED` (`exit 3`) rather than silently omitting artifacts.

### 5.4 Extraction Rules
- **Artifact Cap:** `MAX_CITE_ARTIFACT_BYTES = 4,194,304` (`4 MB`). Oversized `.md`/`.json` artifacts raise `ERR_INVALID_ARGS` (`exit 2`).
- **Line Splitting:** Artifacts are split strictly on `\r\n`, `\n`, or `\r` (never `str.splitlines()`), keeping line numbers immune to form-feed/Unicode line separators.
- **Markdown (`.md`):**
  - Line-by-line scan skipping CommonMark fenced code blocks (`0..3` leading spaces, ```` ``` ```` or `~~~`, `>= 3` chars; backtick fence info strings must not contain `` ` ``).
  - Parses inline code spans by exact matching backtick-run length (respecting `\` escapes outside code spans); extracts single-backtick spans matching `^(.*):L([0-9]+)(?:-L([0-9]+))?$` (ASCII digits only).
  - Masks all inline code spans before scanning non-image, non-escaped Markdown links `[label](target)` (supporting `<...>` destinations, balanced single-level parentheses such as Next.js `(auth)` route groups, and optional titles). Ignores `http://` and `https://` links; matches `#L([0-9]+)(?:-L([0-9]+))?$` (ASCII digits only).
  - Decodes `file://` URIs via `urllib.parse.urlparse` + `unquote`, allowing only empty or `localhost` netloc (rejecting remote hosts/UNC/`..`), rejecting non-empty `?query` or `#fragment`, normalizing `/C:/...` → `C:/...`, and rejecting embedded `\x00`.
- **JSON (`.json`):**
  - Parses strictly as UTF-8 RFC 8259 JSON via a single-pass iterative `JSONDecoder.raw_decode` walker that rejects `NaN`/`Infinity`, duplicate object keys, trailing data, and nesting deeper than `MAX_JSON_NESTING_DEPTH = 4096` (`ERR_CORRUPT_STATE`, `exit 2`), ensuring identical deep-JSON behavior across Python `3.10`–`3.14+` without relying on CPython's version-specific C-stack recursion limit.
  - Treats every `"citations"` field as a mandatory list of citation strings and every `"citation"` field as a mandatory citation string; wrong-typed fields or non-string list entries fail loudly with `INVALID_LINE_RANGE`.
  - Scans other string values through Markdown extraction (skipping fenced blocks inside multi-line strings) so incidental ISO timestamps never false-trigger.
  - Resolves accurate 1-based `artifact_line` from a `JSONDecoder.raw_decode` value-span index (handling `ensure_ascii=True`, `\/` escapes, dict-key collisions, and duplicate values on the same line).

### 5.5 Per-Citation Validation Order & Error Taxonomy
1. **Path containment & secret guard:**
   - `file://` URI uses `allow_absolute_inside_repo=True`; all other citations use `allow_absolute_inside_repo=False`.
   - `RLToolError` from `resolve_safe_path` maps `ERR_PATH_OUTSIDE_REPO` → `PATH_OUTSIDE_REPO` and `ERR_UNSAFE_PATH` → `UNSAFE_PATH`.
   - Check `is_secret_filename` on raw/relative path **before** any file open → `UNSAFE_PATH`.
2. **Line range sanity:** digit runs exceeding `18` digits, `start < 1`, or `end < start` → `INVALID_LINE_RANGE`.
3. **Existence & regular file:** missing target or directory (not file) → `FILE_NOT_FOUND`.
4. **Line bounds:** cached streaming newline count (`\r\n`, `\n`, `\r` consistently across all file sizes); `end > line_count` → `LINE_OUT_OF_RANGE`.
5. **Evidence tags (`--check-tags`, `.md` only):** masks inline code spans, then checks `\[(?:V|C|I)\](?!\()` on the cited line or its enclosing block:
   - Table row (starts with `|`) or heading line: that line only.
   - List item (or indented continuation of a list item): parent list item line + contiguous indented continuation lines only (never sibling list items).
   - Paragraph: contiguous non-blank lines stopping at blank lines, headings, fences, table rows, and list items.
   - Missing tag → `MISSING_EVIDENCE_TAG`. Structured `.json` `"citations"` arrays are exempt per [schemas.md](./schemas.md) §3.5.
6. **`--require-citations`:** if `checked_count == 0` across all scanned files, appends a violation with `reason: "NO_CITATIONS_FOUND"`.

### 5.6 Stdout Envelopes
- **Success (`exit 0`):** `{"ok": true, "command": "verify-cite", "data": {"target": "<rel>", "files_scanned": <int>, "checked_count": <int>, "broken_count": 0, "require_citations": <bool>, "check_tags": <bool>}}`
- **Failure (`exit 1`):** `{"ok": false, "command": "verify-cite", "error": {"code": "ERR_BROKEN_CITATIONS", "message": "...", "details": {"target": "<rel>", "files_scanned": <int>, "checked_count": <int>, "broken_count": <int>, "broken": [{"artifact": "<rel>", "artifact_line": <int>, "raw_citation": "<str>", "reason": "<REASON>", "detail": "<str>"}]}}}`

## 6. `sandbox` Subcommand (`rl_tool.py sandbox`)

### 6.1 Signatures & Envelope
- `python rl_tool.py sandbox create --repo <path> [--lab-id <slug>] [--copy-env]`
- `python rl_tool.py sandbox status --repo <path>`
- `python rl_tool.py sandbox reset --repo <path>`
- `python rl_tool.py sandbox remove --repo <path>`
- Envelope `"command": "sandbox"`, with `"action": "create" | "status" | "reset" | "remove"` inside `data`.

### 6.2 Input & Precondition Validation
- `--repo`: empty/whitespace → `ERR_INVALID_ARGS` (`exit 2`); missing or non-directory → `ERR_REPO_NOT_FOUND` (`exit 3`).
- `--lab-id`: optional; when provided must match `LAB_ID_RE = ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` (ASCII only — blocks empty string, leading `-`, `/`, `\`, `..`, `:`, shell metacharacters, NUL, non-ASCII, `> 64` chars) → else `ERR_INVALID_ARGS` (`exit 2`).
- Git repo check via `_detect_local_git_repo(repo_root)` (no upward walk to enclosing repo) → else `ERR_NOT_GIT_REPO` (`exit 3`) with **zero filesystem mutations** (`REQ-05`).
- Unborn-HEAD check on `create` via `git rev-parse --verify HEAD` → else `ERR_UNBORN_HEAD` (`exit 3`) with **zero filesystem mutations** (`REQ-05`).
- `.reverse-learn` guard: if `os.path.lexists(rl_dir)` and `_is_reparse_or_symlink(rl_dir)` → `ERR_PATH_OUTSIDE_REPO` (`exit 2`); if `os.path.lexists(rl_dir)` and not `rl_dir.is_dir()` → `ERR_SANDBOX_INVALID` (`exit 3`).

### 6.3 `T-03` Three-Layer Worktree-Pointer Guard
Before any `reset`, `remove` (when path exists), or active `status` inspection, `_verify_valid_sandbox_worktree(repo_root, sandbox_dir)` must pass all three layers; any failure raises `ERR_SANDBOX_INVALID` (`exit 3`) with **zero deletes and zero checkouts**:
1. **Layer A (Path & Reparse):** `os.path.lexists(sandbox_dir)` is True, `not _is_reparse_or_symlink(sandbox_dir)`, `sandbox_dir.is_dir()`, and `os.path.normcase(str(sandbox_dir.resolve())) == os.path.normcase(str((repo_root.resolve() / ".reverse-learn" / "sandbox")))`.
2. **Layer B (`.git` Regular Pointer File & Mutual Back-Pointer):** `dot_git = sandbox_dir / ".git"` exists, `not _is_reparse_or_symlink(dot_git)`, `stat.S_ISREG(os.lstat(dot_git).st_mode)` is True (never a `.git/` directory), `st_size <= 4096`, valid UTF-8 with zero `\x00`, first non-empty line starts with `gitdir:`, the resolved `gitdir:` target is a **direct child directory** of `<git-common-dir>/worktrees/` (`resolved_gitdir.parent == worktrees_root`), and `<resolved_gitdir>/gitdir` is a regular non-reparse file (`<= 4096` bytes, valid UTF-8, no `\x00`) whose resolved path matches `sandbox_dir / ".git"` (preventing sibling linked-worktree pointer swaps).
3. **Layer C (Registered Linked Worktree):** `git -c core.quotepath=false worktree list --porcelain` run in `repo_root` lists `sandbox_dir.resolve()` (compared via `os.path.normcase(str(Path(wt).resolve()))`) as a **linked** worktree (entry index `>= 1`, never the main worktree at index `0`, and distinct from `repo_root.resolve()`).

### 6.4 Metadata Persistence & `state.json.sandbox` Sync
- Lightweight metadata (`schema_version: 1`, `lab_id`, `base_commit`, `dirty_snapshot`, `copied_env_files`, `updated_at`) is stored in `<repo>/.reverse-learn/.sandbox.meta` via `write_json_atomic` / `read_json_untrusted` (extension `.meta` avoids affecting `verify-cite` `.md`/`.json` scanning; removed on `sandbox remove`). Missing `.sandbox.meta` returns `None`; symlink/reparse `.sandbox.meta` raises `ERR_PATH_OUTSIDE_REPO` (`exit 2`); corrupt or non-regular `.sandbox.meta` raises `ERR_CORRUPT_STATE` (`exit 2`).
- If `<repo>/.reverse-learn/state.json` exists: validate it with `read_json_untrusted` **before** mutating disk (reject symlink/junction with `ERR_PATH_OUTSIDE_REPO`, corrupt JSON with `ERR_CORRUPT_STATE`), then update `state["sandbox"]` (`active`, `lab_id`, `base_commit`, `dirty_snapshot`, `path: ".reverse-learn/sandbox"`) and `state["updated_at"]` via `write_json_atomic`. Never create `state.json` if absent.

### 6.5 Action Semantics
- **`create`:**
  - Reject existing `sandbox_dir`: symlink/junction → `ERR_SANDBOX_INVALID` (`exit 3`); existing file/dir → `ERR_SANDBOX_EXISTS` (`exit 3`).
  - Validate existing `state.json` (if present) before disk mutations.
  - Ensure `.reverse-learn/` in `.git/info/exclude` via `_ensure_git_exclude(repo_root)`.
  - Capture snapshot via `git stash create`: if `rc != 0` or output is non-empty and not a valid 40–64 hex SHA → raise `ERR_GIT_FAILED` (`exit 3`, fail loudly rather than dropping dirty edits); if non-empty valid SHA → `base_commit = stash_sha`, `dirty_snapshot = True`; else → `base_commit = head_sha`, `dirty_snapshot = False` (`REQ-04`).
  - Mount worktree via `git worktree add --detach .reverse-learn/sandbox <base_commit>`.
  - If `--copy-env`: copy only repo-root regular non-reparse files matching `^\.env(?:\.[A-Za-z0-9_.-]+)?$` excluding `ENV_EXAMPLE_NAMES`, bounded `<= MAX_LOC_FILE_BYTES`, skipping if `sandbox_dir / name` already exists (tracked in git), writing with `0o600` on POSIX (cleaning up already-copied files if a subsequent copy fails), never printing/returning secret bytes; return `copied_env_count` (int) only.
  - Write `.sandbox.meta` and sync `state.json.sandbox` (if `state.json` exists). On post-`worktree add` failure, attempt best-effort rollback via verified `git worktree remove --force .reverse-learn/sandbox`, removing `.sandbox.meta` only if the sandbox directory is gone.
- **`status`:**
  - If `not os.path.lexists(sandbox_dir)`: return `active: false`, `path: ".reverse-learn/sandbox"`, `lab_id: null`, `base_commit: null`, `dirty_snapshot: false`, `sandbox_head: null`, `modified_files: []`, `untracked_files: []`, `has_changes: false`.
  - Else verify `_verify_valid_sandbox_worktree`, read `.sandbox.meta` / `state.json.sandbox`, run `git rev-parse HEAD` and `git status --porcelain=v1 -z` inside `cwd=sandbox_dir` (failing loudly with `ERR_GIT_FAILED` if truncated at 64 KB). Parse NUL-delimited records so filenames containing `" -> "`, quotes, or Unicode are preserved verbatim. Filter `copied_env_files` out of `untracked_files` so a fresh `--copy-env` sandbox reports `has_changes: false`.
- **`reset`:**
  - Verify `_verify_valid_sandbox_worktree` (fails `ERR_SANDBOX_INVALID` if missing or spoofed).
  - Resolve `base_commit` from `.sandbox.meta` or `state.json.sandbox` (never falling back to sandbox `HEAD`; missing/invalid raises `ERR_SANDBOX_INVALID`, `exit 3`), validate hex SHA + `git cat-file -t <base_commit> == "commit"` inside `sandbox_dir`.
  - Run strictly in `cwd=sandbox_dir`: `git reset --hard <base_commit>` then `git clean -fd` (with `-e /<name>` for each validated entry in `copied_env_files`).
  - Sync `state.json.sandbox` if `state.json` exists.
- **`remove`:**
  - Validate existing `state.json` (if present) **before** any deletion or metadata removal.
  - If `not os.path.lexists(sandbox_dir)`: clean up non-symlink `.sandbox.meta` if present, sync `state.json.sandbox` to inactive if `state.json` exists, return `exit 0` with `{"action": "remove", "removed": false, "already_absent": true, "path": ".reverse-learn/sandbox"}`.
  - Else verify `_verify_valid_sandbox_worktree`.
  - Unlink any `copied_env_files` inside `sandbox_dir` (verifying non-reparse and strict containment inside `sandbox_dir`).
  - Run `git worktree remove --force .reverse-learn/sandbox` from `repo_root`.
  - Remove `.sandbox.meta` if present; sync `state.json.sandbox` to inactive if `state.json` exists; return `{"action": "remove", "removed": true, "already_absent": false, "path": ".reverse-learn/sandbox"}`.

## 7. `state` Subcommand (`rl_tool.py state`)

### 7.1 Signatures & Envelope
- `python rl_tool.py state init --repo <path> [--mode standard|cram] [--deadline YYYY-MM-DD] [--home-dir <path>] [--overwrite]`
- `python rl_tool.py state show --repo <path> [--home-dir <path>]`
- `python rl_tool.py state update --repo <path> [--home-dir <path>] [--phase <0..6>] [--active-module <id>] [--mode standard|cram] [--deadline YYYY-MM-DD] [--readiness <0.0..1.0>] [--demo-runnable true|false] [--run-cmd <str>] [--add-golden-path <slug>] [--register-module <id:tier:title>] [--unlock-module <id>] [--complete-module <id:score>]`
- `python rl_tool.py state mastery --repo <path> --concept <domain.slug> --level <0..3> [--miss <note>] [--home-dir <path>]`
- Envelope `"command": "state"`, with `"action": "init" | "show" | "update" | "mastery"` inside `data`.

### 7.2 Home Directory & Repo Resolution (`--home-dir` / `REVERSE_LEARN_HOME`)
- **Home precedence:** `--home-dir` (if provided, must be non-empty stripped string) → `os.environ.get("REVERSE_LEARN_HOME")` (if non-empty stripped string) → `Path.home() / ".reverse-learn"`. If `Path.home()` raises `(OSError, RuntimeError)`, raises `ERR_IO_FAILED` (`exit 3`) instructing the user to pass `--home-dir <path>` or set `REVERSE_LEARN_HOME`.
- `<home_dir>` stores `profile.json` and `mastery.json` directly (`dir_mode=0o700`, `file_mode=0o600` on POSIX via `write_json_atomic`).
- Home path validation rejects `\x00`, UNC paths (`//` or `\\`), Windows drive-relative paths (`C:rel`), symlink/NTFS junction at `<home_dir>` or `<home_dir>/{profile,mastery}.json` (`ERR_UNSAFE_PATH`, `exit 2`), non-directory `<home_dir>` (`ERR_UNSAFE_PATH`, `exit 2`), or non-regular `profile.json`/`mastery.json` (`ERR_CORRUPT_STATE`, `exit 2`).
- **Repo validation (works for both git and non-git directories):** empty/whitespace `--repo` → `ERR_INVALID_ARGS` (`exit 2`); missing or non-directory `--repo` → `ERR_REPO_NOT_FOUND` (`exit 3`); symlink/NTFS junction `.reverse-learn` or `state.json` → `ERR_PATH_OUTSIDE_REPO` (`exit 2`); non-directory `.reverse-learn` or non-regular `state.json` → `ERR_CORRUPT_STATE` (`exit 2`). If `_detect_local_git_repo(repo_root)` is true, `state init` ensures `.reverse-learn/` in `.git/info/exclude` idempotently.

### 7.3 Untrusted-Read Schema Validation (Forward-Compatible)
- All reads (`profile.json`, `mastery.json`, `state.json`) enforce `MAX_STATE_FILE_BYTES = 4,194,304` (`4 MB`), strict UTF-8 RFC 8259 JSON (rejecting `NaN`/`Infinity`/`-Infinity` and `RecursionError`), `schema_version == 1` (exact `int`, rejecting `bool`), and exact required field types/constraints while **tolerating and preserving unknown additive top-level fields**. Corrupt or invalid persisted files raise `ERR_CORRUPT_STATE` (`exit 2`).
- `_load_existing_state` delegates to `_validate_state_dict` so `sandbox` and `state` share one canonical schema seam.

### 7.4 Action Semantics & Leitner Rules
- **`init`:**
  - Creates default CS-grad `profile.json` (`architecture/schemas.md` §3.1 defaults) and empty `mastery.json` (`{"schema_version": 1, "concepts": {}}`) when missing or when `--overwrite` is passed; otherwise reads, validates, and preserves them untouched.
  - For `state.json`: if missing or `--overwrite`, creates fresh `state.json` (using explicit `--mode`, else `profile["default_mode"]`, syncing `sandbox` from `.sandbox.meta` if an active sandbox exists else `_inactive_sandbox_obj()`, and computing `prior_mastered_concepts` from `mastery.json`); if already present without `--overwrite`, validates and preserves existing progress (`current_phase`, `active_module`, `golden_paths`, `modules`, `readiness_score`, `demo_runnable`, `run_command`, `sandbox`), applies `--mode`/`--deadline` only if explicitly passed, refreshes `prior_mastered_concepts`, and updates `updated_at`.
- **`show`:**
  - Strictly **read-only** (zero disk writes). Loads and validates `profile.json`, `mastery.json`, and `state.json` if present (failing `ERR_CORRUPT_STATE` if any existing file is corrupt).
  - Computes `prior_mastered_concepts` (`REQ-06`: sorted concept IDs in `mastery.json` with `level >= 2` and `any(r != repo_name for r in seen_in_repos)`) and `due_reviews` (sorted by `(next_review, concept)` where `date.fromisoformat(next_review) <= today`).
  - If `state.json` exists, returns `initialized: true` and `state` (with refreshed `prior_mastered_concepts` in the returned view); if absent, returns `initialized: false`, `state: null`, plus `profile`, `prior_mastered_concepts`, `due_reviews`, and `mastery_count`.
- **`update`:**
  - Requires at least one update flag (`ERR_INVALID_ARGS`, `exit 2`) and existing `state.json` (`ERR_INVALID_ARGS`, `exit 2` if uninitialized).
  - Validates all flags and applies mutations to a deep copy in memory **before** calling `write_json_atomic` so any invalid flag leaves prior `state.json` byte-for-byte untouched:
    - `--phase`: strict base-10 int `0..6` → `ERR_SCHEMA_INVALID`
    - `--active-module`: `MODULE_ID_RE = ^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$` (ASCII) → `ERR_SCHEMA_INVALID`
    - `--mode`: `"standard"` or `"cram"` → `ERR_SCHEMA_INVALID`
    - `--deadline`: `^\d{4}-\d{2}-\d{2}$` (ASCII) and valid `date.fromisoformat` → `ERR_SCHEMA_INVALID`
    - `--readiness`: finite float `0.0 <= x <= 1.0` → `ERR_SCHEMA_INVALID`
    - `--demo-runnable`: case-insensitive `"true"` / `"false"` → `ERR_SCHEMA_INVALID`
    - `--run-cmd`: non-empty stripped string `<= 500` chars, no `\x00`/`\r`/`\n`, scrubbed via `redact_secrets()` → `ERR_SCHEMA_INVALID`
    - `--add-golden-path` (repeatable): `GOLDEN_PATH_SLUG_RE = ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` (ASCII), deduplicated preserving order (`<= 50` entries) → `ERR_SCHEMA_INVALID`
    - `--register-module` (repeatable, processed before unlock/complete): `raw.split(":", 2)` → `id` (`MODULE_ID_RE`), `tier` (`"0"|"1"|"2"`), `title` (stripped non-empty `<= 160` chars, no `\x00`/`\r`/`\n`, scrubbed via `redact_secrets()`). Upserts by `id` (preserving `status`/`score` if already present; else `status="locked"`, `score=None`).
    - `--unlock-module` (repeatable): `MODULE_ID_RE`, must exist in `modules` (else `ERR_SCHEMA_INVALID`); sets `status = "unlocked"` when `"locked"` (idempotent; does not regress `"completed"`).
    - `--complete-module` (repeatable): `raw.split(":", 1)` → `id` (`MODULE_ID_RE`, must exist in `modules`), finite `score` in `0.0..1.0`; sets `status = "completed"`, `score = float(score)`.
  - If `mastery.json` exists under resolved `home_dir`, validates it and refreshes `prior_mastered_concepts`.
- **`mastery`:**
  - Validates `--concept` (`CONCEPT_KEY_RE = ^[a-z0-9]+(\.[a-z0-9-]+)+$`, ASCII, `<= 80` chars → `ERR_SCHEMA_INVALID`), `--level` (strict base-10 int `0..3` → `ERR_SCHEMA_INVALID`), and optional `--miss` (non-empty stripped string, no `\x00`, `redact_secrets()` applied **before** truncating to `<= 200` chars → `ERR_INVALID_ARGS` if blank).
  - Loads existing `mastery.json` or initializes empty `{"schema_version": 1, "concepts": {}}` in memory.
  - **Leitner Box Transitions:** `LEITNER_INTERVAL_DAYS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}`:
    - Unseen concept (not yet in `concepts`): `new_box = 1` (`+1d`).
    - Existing concept with `prev_box`: if `level >= 2`, `new_box = min(5, prev_box + 1)`; if `level <= 1`, `new_box = 1`.
    - `next_review = (effective_today + timedelta(days=LEITNER_INTERVAL_DAYS[new_box])).isoformat()`.
  - `seen_in_repos`: deduplicated list preserving order, appending `repo_root.name` if absent, capped to last `50` entries (`[-50:]`).
  - `recent_misses`: if `--miss` given, append redacted/truncated note and cap to last `5` entries (`[-5:]`).
  - Atomically persists `mastery.json` (`0o600` / `0o700`).
