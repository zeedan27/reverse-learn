# CLI Engine SOP (`skills/reverse-learn/scripts/rl_tool.py`)

> **Status:** Active (Cycle 1 — Phase 3, Slice 3.2). Extended in place by Slices `3.3`–`3.4`.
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
- `argparse` uses a custom subclass raising `RLToolError` so invalid flags return a JSON envelope with `ERR_INVALID_ARGS` (`exit 2`) rather than raw plain-text stderr. `--help` / `-h` exits `0` cleanly.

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
- `subprocess.TimeoutExpired` raises `ERR_GIT_TIMEOUT` (`exit 3`).
- `FileNotFoundError` / `OSError` raises `ERR_GIT_FAILED` (`exit 3`).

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
  - Parses strictly as UTF-8 RFC 8259 JSON rejecting duplicate keys (`object_pairs_hook` → `ERR_CORRUPT_STATE`, `exit 2`).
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
