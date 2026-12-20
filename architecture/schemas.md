# Schemas, CLI Contracts & Behavioral Invariants

> **Status:** Locked in Subphase 1A (Cycle 1 — Tier: T1 Local Headless CLI & Portable Agent Skill).
> **Single Canonical Authority:** All CLI subcommands (`skills/reverse-learn/scripts/rl_tool.py`, `tools/install.py`, `tools/check.py`), test assertions (`tests/`), and Markdown templates (`skills/reverse-learn/templates/`) derive their field names, exit codes, and error codes strictly from this document.

---

## 1. Skill Package & Frontmatter Contract (`skills/reverse-learn/`)

### 1.1 Directory & Line-Budget Contract
| Path (relative to repo root) | Required | Hard Budget / Constraint |
|---|---|---|
| `skills/reverse-learn/SKILL.md` | Yes | `<= 100` lines; UTF-8 without BOM; valid YAML frontmatter |
| `skills/reverse-learn/scripts/rl_tool.py` | Yes | Python `>= 3.10` stdlib only (`0` third-party imports) |
| `skills/reverse-learn/references/phases/00-calibrate-and-recon.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/01-golden-paths.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/02-language-bridge.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/03-workflows-and-audit.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/04-syllabus-and-cram.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/05-teach-and-lab.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/phases/06-interview-dojo.md` | Yes | `<= 140` lines |
| `skills/reverse-learn/references/bridges/cs-to-js-ts-react.md` | Yes | `<= 250` lines (TOC required if `> 150` lines) |
| `skills/reverse-learn/references/bridges/cs-to-python-web.md` | Yes | `<= 250` lines (TOC required if `> 150` lines) |
| `skills/reverse-learn/references/bridges/cs-to-rust-tauri.md` | Yes | `<= 250` lines (TOC required if `> 150` lines) |
| `skills/reverse-learn/references/workflows/pillars-security-cs-pivots.md` | Yes | `<= 250` lines (TOC required if `> 150` lines) |
| `skills/reverse-learn/references/resources/canonical-registry.md` | Yes | `<= 250` lines (TOC required if `> 150` lines) |
| `skills/reverse-learn/templates/SYLLABUS.template.md` | Yes | `<= 120` lines |
| `skills/reverse-learn/templates/DECISION_CARD.template.md` | Yes | `<= 80` lines |
| `skills/reverse-learn/templates/DEFENSE_SHEET.template.md` | Yes | `<= 150` lines |
| `skills/reverse-learn/evals/evals.json` | Yes | Valid JSON matching `skill-creator` eval prompt schema; excluded from `.skill` zip |

### 1.2 `SKILL.md` Frontmatter Schema (Compatible with `quick_validate.py`, Antigravity & Claude Code)
- **Allowed Top-Level Keys Only:** `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`.
- **`name`:** `"reverse-learn"` (string, required, regex `^[a-z0-9]+(-[a-z0-9]+)*$`, `1..64` chars).
- **`description`:** string, required, `50..1024` chars, **MUST NOT contain `<` or `>` characters** (`quick_validate.py` hard rejection rule); states what the skill does, explicit trigger phrases/contexts, and explicit "Not for ..." exclusions.
- **`compatibility`:** optional string `<= 500` chars (e.g., `"Requires Python 3.10+ and Git 2.25+ for deterministic CLI helpers; works in Google Antigravity and Claude Code."`).

---

## 2. Observable CLI Contract Semantics (`rl_tool.py`, `tools/install.py`, `tools/check.py`)

### 2.1 Authoritative Owner, Consumers & Output Envelope
- **Owner:** `skills/reverse-learn/scripts/rl_tool.py` owns all writes to `<target-repo>/.reverse-learn/{recon.json,state.json}`, `<target-repo>/.git/info/exclude` (`.reverse-learn/` entry), `<target-repo>/.reverse-learn/sandbox/`, and `~/.reverse-learn/{profile.json,mastery.json}` (overridable in tests via `--home-dir <path>` or `REVERSE_LEARN_HOME` env var so tests never touch the developer's real `~/.reverse-learn/`!).
- **Consumers:** Host AI coding agent (Antigravity / Claude Code) and automated test suite (`tests/`).
- **Standard JSON Output Envelope (`stdout`, UTF-8):**
  - Success (`exit 0`):
    ```json
    {
      "ok": true,
      "command": "recon",
      "data": {}
    }
    ```
  - Failure (`exit 1 | 2 | 3`):
    ```json
    {
      "ok": false,
      "command": "verify-cite",
      "error": {
        "code": "ERR_BROKEN_CITATIONS",
        "message": "Found 2 invalid citations in .reverse-learn/GOLDEN_PATHS.md",
        "details": {}
      }
    }
    ```

### 2.2 Deterministic Exit Codes & Machine Error Codes
| Exit Code | Meaning | Canonical `error.code` Values |
|---|---|---|
| `0` | Command succeeded and all validations passed | N/A (`"ok": true`) |
| `1` | Domain validation failed (e.g. broken citations, failed lint/test check) | `ERR_BROKEN_CITATIONS`, `ERR_CHECK_FAILED` |
| `2` | Invalid CLI usage, bad JSON payload, schema violation, or path containment violation | `ERR_INVALID_ARGS`, `ERR_SCHEMA_INVALID`, `ERR_PATH_OUTSIDE_REPO`, `ERR_UNSAFE_PATH`, `ERR_CORRUPT_STATE` |
| `3` | Environment or Git precondition error / subprocess timeout | `ERR_REPO_NOT_FOUND`, `ERR_NOT_GIT_REPO`, `ERR_UNBORN_HEAD`, `ERR_SANDBOX_EXISTS`, `ERR_SANDBOX_INVALID`, `ERR_GIT_TIMEOUT`, `ERR_GIT_FAILED`, `ERR_IO_FAILED` |

### 2.3 Idempotency, Atomicity, Timeout & Compatibility Rules
1. **Subprocess Bounds:** Every `git` call uses `subprocess.run(argv, shell=False, cwd=..., capture_output=True, timeout=15)`. Captured `stdout`/`stderr` streams are truncated at `65,536` bytes (`64 KB`) with `"...[TRUNCATED]"` marker and passed through secret-pattern redaction before entering error envelopes. A timeout raises `ERR_GIT_TIMEOUT` (exit `3`), treated as an `unknown` partial state requiring `sandbox status` inspection before retry.
2. **Atomic Persistence (`write_json_atomic`):** State mutations serialize and schema-validate in memory first, write to a sibling `.tmp-<pid>-<rand>` file in the target directory (`0o600` permissions on POSIX; parent `~/.reverse-learn` created with `0o700`), flush + `os.fsync`, and swap via `os.replace()`. Failed writes clean up the temp file in `finally` and leave prior valid JSON untouched.
3. **Untrusted-Read Parsing & Forward Compatibility:** Persisted JSON files (`profile.json`, `mastery.json`, `state.json`, `recon.json`) are parsed strictly as untrusted input on read—validating `schema_version == 1` and required field types, rejecting corrupt JSON with `ERR_CORRUPT_STATE` (exit `2`) rather than crashing with unhandled `KeyError`/`TypeError`, and ignoring unknown additive top-level fields for forward compatibility.
4. **Idempotency:**
   - `recon`: Safe to re-run repeatedly; appends `.reverse-learn/` to `.git/info/exclude` at most once (exact line match check).
   - `verify-cite`: Pure read-only check; zero filesystem writes.
   - `sandbox remove`: Idempotent when sandbox is already absent (`"removed": false, "already_absent": true`, exit `0`).
   - `state init`: Preserves existing `~/.reverse-learn/profile.json` and `~/.reverse-learn/mastery.json` unless `--overwrite` is explicitly passed.

### 2.4 Subcommand Signatures (`rl_tool.py`)
1. **`recon`**
   - `python rl_tool.py recon --repo <path>`
   - Writes `<repo>/.reverse-learn/recon.json` (`<= 24,576` bytes), ensures `.reverse-learn/` in `<repo>/.git/info/exclude` (when `.git/` exists), and returns compact digest in `data`.
2. **`verify-cite`**
   - `python rl_tool.py verify-cite --repo <path> --target <file_or_dir> [--require-citations] [--check-tags]`
   - Scans `<target>` (single `.md`/`.json` file or directory of `.md`/`.json` files inside `<repo>`) for source citations.
   - Invalid/hostile `--target` (outside `--repo`, traversal, symlink/junction escape, Windows reserved basename/ADS, UNC path, missing target, unsupported single-file extension) exits `2` (`ERR_PATH_OUTSIDE_REPO`, `ERR_UNSAFE_PATH`, or `ERR_INVALID_ARGS`). Offending citations inside a valid `--target` exit `1` (`ERR_BROKEN_CITATIONS`) with `details.broken[]` entries containing `artifact`, `artifact_line`, `raw_citation`, `reason` (`PATH_OUTSIDE_REPO`, `UNSAFE_PATH`, `FILE_NOT_FOUND`, `LINE_OUT_OF_RANGE`, `INVALID_LINE_RANGE`, `MISSING_EVIDENCE_TAG`, `NO_CITATIONS_FOUND`), and `detail`. Optional `--check-tags` enforces `[V]`, `[C]`, or `[I]` presence on cited lines/blocks in Markdown artifacts (structured `.json` citation arrays are exempt per Section 3.5). Returns `exit 0` with `data.checked_count` and `data.files_scanned` if every citation passes path-containment, existence, and `1 <= start <= end <= line_count` checks (and `checked_count >= 1` when `--require-citations` is passed).
3. **`sandbox`**
   - `python rl_tool.py sandbox create --repo <path> [--lab-id <slug>] [--copy-env]`
   - `python rl_tool.py sandbox status --repo <path>`
   - `python rl_tool.py sandbox reset --repo <path>`
   - `python rl_tool.py sandbox remove --repo <path>`
   - Enforces `T-03` worktree-file guard (`.reverse-learn/sandbox/.git` must be a file containing `gitdir:`, never a directory) before `reset` or `remove`.
4. **`state`**
   - `python rl_tool.py state init --repo <path> [--mode standard|cram] [--deadline YYYY-MM-DD] [--home-dir <path>] [--overwrite]`
   - `python rl_tool.py state show --repo <path> [--home-dir <path>]`
   - `python rl_tool.py state update --repo <path> [--home-dir <path>] [--phase <0..6>] [--active-module <id>] [--mode standard|cram] [--deadline YYYY-MM-DD] [--readiness <0.0..1.0>] [--demo-runnable true|false] [--run-cmd <str>] [--add-golden-path <slug>] [--register-module <id:tier:title>] [--unlock-module <id>] [--complete-module <id:score>]`
   - `python rl_tool.py state mastery --repo <path> --concept <domain.slug> --level <0..3> [--miss <note>] [--home-dir <path>]`

### 2.5 Operational Tools (`tools/install.py` & `tools/check.py`)
1. **`tools/install.py`**
   - `python tools/install.py [--target antigravity|claude|all] [--mode link|copy] [--dest-root <custom_dir>] [--uninstall] [--verify]`
   - Default targets: `~/.gemini/config/skills/reverse-learn` (`antigravity`) and `~/.claude/skills/reverse-learn` (`claude`).
   - `--mode link` uses NTFS directory junction (`cmd /c mklink /J`) on Windows when `os.symlink` lacks privilege, or POSIX symlink on macOS/Linux, falling back cleanly to `--mode copy` only if explicitly requested or reported. `--verify` confirms `SKILL.md` and `scripts/rl_tool.py` resolve and execute `rl_tool.py --help`.
2. **`tools/check.py`**
   - `python tools/check.py [--fast] [--lint-only]`
   - Executes: `(1)` `SKILL.md` frontmatter validation (both internal stdlib validator and `.agents/skills/skill-creator/scripts/quick_validate.py` if present), `(2)` line-count budget & TOC validation on all `skills/reverse-learn/**/*.md` files per Section 1.1, `(3)` relative Markdown file-link integrity check across `skills/reverse-learn/`, `(4)` `compileall` syntax check across `skills/`, `tools/`, `tests/`, and `(5)` (unless `--lint-only`) full `unittest` suite (`tests/test_*.py`).

---

## 3. JSON Persistence Schemas

### 3.1 `~/.reverse-learn/profile.json`
```json
{
  "schema_version": 1,
  "known_languages": {
    "Java": "university-intermediate",
    "C": "university-intermediate",
    "C++": "university-intermediate",
    "Python": "university-intermediate"
  },
  "unfamiliar_targets": ["JavaScript", "TypeScript", "React", "Next.js", "FastAPI", "Rust"],
  "graduation_target": "2027-01",
  "market_context": "Bangladesh Junior SWE Technical Interviews (3-Layer Workflow + CS Viva Pivot)",
  "target_roles": ["Junior Software Engineer", "Full-Stack Engineer", "Backend Engineer"],
  "default_mode": "standard",
  "updated_at": "2026-12-19T16:30:00Z"
}
```
- **Constraints:** `schema_version == 1`; `known_languages` non-empty object (`string -> string`); `default_mode in {"standard", "cram"}`; `updated_at` ISO-8601 UTC string.

### 3.2 `~/.reverse-learn/mastery.json`
```json
{
  "schema_version": 1,
  "concepts": {
    "auth.jwt-cookies": {
      "level": 2,
      "leitner_box": 3,
      "next_review": "2026-12-22",
      "seen_in_repos": ["ai-resume-builder"],
      "recent_misses": ["Forgot that JWT payload is Base64Url-encoded, not encrypted"],
      "updated_at": "2026-12-19T16:30:00Z"
    }
  }
}
```
- **Constraints:**
  - Concept key regex: `^[a-z0-9]+(\.[a-z0-9-]+)+$` (`<= 80` chars).
  - `level`: integer `0..3` (`0` = unseen, `1` = recognizes, `2` = explains accurately, `3` = defends & applies under interview pressure).
  - `leitner_box`: integer `1..5` (intervals: box 1 = `+1d`, box 2 = `+3d`, box 3 = `+7d`, box 4 = `+14d`, box 5 = `+30d`; drops to box `1` if new `level <= 1`, increments up to `5` when `level >= 2`).
  - `seen_in_repos`: deduplicated list of repo names (`<= 50` entries).
  - `recent_misses`: capped ring buffer of most recent `5` miss notes (`<= 200` chars each).

### 3.3 `<target-repo>/.reverse-learn/state.json`
```json
{
  "schema_version": 1,
  "repo_name": "ai-resume-builder",
  "mode": "standard",
  "current_phase": 0,
  "active_module": null,
  "deadline": "2027-01-15",
  "demo_runnable": null,
  "run_command": null,
  "sandbox": {
    "active": false,
    "lab_id": null,
    "base_commit": null,
    "dirty_snapshot": false,
    "path": ".reverse-learn/sandbox"
  },
  "golden_paths": [],
  "modules": [],
  "readiness_score": 0.0,
  "prior_mastered_concepts": [],
  "updated_at": "2026-12-19T16:30:00Z"
}
```
- **Constraints:**
  - `mode in {"standard", "cram"}`
  - `current_phase`: integer `0..6`
  - `deadline`: `null` or `YYYY-MM-DD`
  - `demo_runnable`: `null | true | false`
  - `readiness_score`: float `0.0 <= x <= 1.0`
  - Each item in `modules`: `{"id": "M01", "title": "...", "tier": 0|1|2, "status": "locked"|"unlocked"|"completed", "score": null|0.0..1.0}`

### 3.4 `<target-repo>/.reverse-learn/recon.json`
```json
{
  "schema_version": 1,
  "repo_name": "ai-resume-builder",
  "scanned_at": "2026-12-19T16:30:00Z",
  "is_git_repo": true,
  "git_exclude_configured": true,
  "truncated": false,
  "totals": {
    "files_scanned": 84,
    "total_loc": 6420,
    "by_language": {
      "TypeScript": {"files": 52, "loc": 4810},
      "CSS": {"files": 4, "loc": 310}
    }
  },
  "tree_depth_3": ["src/", "src/app/", "src/lib/", "prisma/"],
  "manifests": {
    "package_json": {
      "path": "package.json",
      "scripts": {"dev": "next dev", "build": "next build"},
      "dependencies": ["next", "react", "@prisma/client", "zod", "jose"],
      "dev_dependencies": ["typescript", "prisma"]
    },
    "env_example_keys": ["DATABASE_URL", "JWT_SECRET"],
    "detected_configs": ["tsconfig.json", "prisma/schema.prisma", "Dockerfile"]
  },
  "candidate_entrypoints": ["src/app/page.tsx", "src/middleware.ts", "prisma/schema.prisma"],
  "largest_files": [{"path": "src/lib/auth.ts", "loc": 240, "bytes": 7810}],
  "git_summary": {
    "has_commits": true,
    "commit_count": 42,
    "latest_commit_date": "2026-11-30",
    "hotspots": [{"path": "src/lib/auth.ts", "commits": 14}]
  },
  "secret_files_present_unopened": [".env", ".env.local"]
}
```
- **Hard Size Invariant:** Serialized UTF-8 byte length of `recon.json` MUST be `<= 24,576` bytes (`24 KB`). If initial serialization exceeds `24,576` bytes, `recon` progressively trims `tree_depth_3`, `largest_files`, and dependency lists and sets `"truncated": true`.

### 3.5 `<target-repo>/.reverse-learn/dojo/question-bank.json`
```json
{
  "schema_version": 1,
  "questions": [
    {
      "id": "Q-01",
      "category": "trace|cs-pivot|tradeoff|change-request|whiteboard",
      "question": "Walk through login from form submit to cookie storage.",
      "citations": ["src/app/api/login/route.ts:L14-L42"],
      "cs_pivot": "Why is Base64Url inside a JWT not encryption, and how does HMAC-SHA256 detect tampering?",
      "ideal_points": ["POST JSON body validated by Zod", "bcrypt.compare checks salted hash", "HttpOnly SameSite=Lax cookie set"],
      "followups": ["How do you revoke this JWT immediately on password reset?"]
    }
  ]
}
```

---

## 4. Citation Grammar & Markdown Artifact Contracts

### 4.1 Canonical Citation Patterns Verified by `verify-cite`
1. **Inline Code Citation:** `` `<rel_posix_path>:L<start>` `` or `` `<rel_posix_path>:L<start>-L<end>` `` (e.g., `` `src/lib/auth.ts:L18-L39` ``).
2. **Markdown Link Citation:** `[<label>](<rel_or_file_uri>#L<start>)` or `[<label>](<rel_or_file_uri>#L<start>-L<end>)`.
   - For `file:///` URIs, the resolved local path MUST sit inside `--repo` (`Path.resolve().is_relative_to(repo_root)`).
3. **Evidence Tags:**
   - `[V]` — Runtime-verified in live command/server/sandbox execution.
   - `[C]` — Code-cited against an existing source file & valid line range (`verify-cite` passed).
   - `[I]` — Inferred architectural rationale or static heuristic not yet executed.

### 4.2 Required Sections in Generated Study Artifacts
| Artifact | Required Sections | Must Pass `verify-cite` |
|---|---|---|
| `GOLDEN_PATHS.md` | `## Overview`, `## Golden Paths` (3–5 paths, each with hop table + `mermaid` `sequenceDiagram`), `## Codebase Triage (Core vs Glue vs AI Slop)` | Yes (`--require-citations`) |
| `LANGUAGE_TRIAGE.md` | `## Must Master (Write-Level)`, `## Read-Only Familiarity (Boilerplate)`, `## Ignore Completely`, `## False Friends in This Repo` | Yes (`--require-citations`) |
| `WORKFLOW_AUDIT.md` | `## Active Production Pillars & CS Viva Pivots`, `## AI-Code Security & Reliability Findings`, `## Decision Card Index` | Yes (`--require-citations`) |
| `SYLLABUS.md` | `## Mode & T-Minus Plan`, `## Tier 0: Minimum Viable Defense`, `## Tier 1: Production Depth`, `## Tier 2: Stretch` (or `## 48-Hour Cram Blocks` in `cram` mode) | Yes |
| `cards/DC-<NN>-<slug>.md` | `What the Code Does [C]`, `Main Alternative`, `Trade-Offs & CS Pivot`, `Verdict`, `Honest Interview Framing` | Yes (`--require-citations`) |
| `DEFENSE_SHEET.md` | `## 45-Second Pitch`, `## Architecture & Golden-Path Whiteboard Diagrams`, `## Top Architectural Decisions`, `## Top Honest Weaknesses & Refactor Plan`, `## Top 10 BD Interview Questions & CS Pivots`, `## Demo Pre-Flight Checklist` | Yes (`--require-citations`) |

---

## 5. Behavioral Requirements (`WHEN → THEN`) & System Invariants

### 5.1 Behavioral Requirements
- **REQ-01 (Secret Non-Read):** `WHEN` `rl_tool.py recon` encounters `.env`, `.env.*` (other than `.env.example`, `.env.sample`, `.env.template`), `*.pem`, `*.key`, `id_rsa*`, `*.p12`, or `*credentials*.json` `→ THEN` it records the relative filename under `secret_files_present_unopened` and NEVER opens or reads bytes from that file.
- **REQ-02 (Env Example Key-Only Extraction):** `WHEN` `rl_tool.py recon` parses `.env.example` / `.env.sample` / `.env.template` `→ THEN` it extracts only trimmed variable identifiers left of `=` matching `^[A-Za-z_][A-Za-z0-9_]*$` and discards everything right of `=`.
- **REQ-03 (Citation Boundary Enforcement):** `WHEN` `rl_tool.py verify-cite` inspects an artifact containing a path outside `--repo`, a `..` escape, a symlink resolving outside `--repo`, a Windows reserved basename, a missing file, or `Lend > file_line_count` `→ THEN` it exits `1` (`ERR_BROKEN_CITATIONS`) or `2` (`ERR_PATH_OUTSIDE_REPO` / `ERR_UNSAFE_PATH`) and lists every offending citation.
- **REQ-04 (Dirty Working-Tree Safe Sandbox):** `WHEN` `rl_tool.py sandbox create` runs in a git repository with uncommitted tracked edits `→ THEN` it captures a snapshot commit via `git stash create` without altering the parent index or working tree, mounts `.reverse-learn/sandbox` at that commit, and leaves parent `git status --porcelain` unchanged.
- **REQ-05 (Non-Git & Unborn-HEAD Graceful Failure):** `WHEN` `rl_tool.py sandbox create` runs in a directory without `.git` or with `0` commits `→ THEN` it exits `3` with `ERR_NOT_GIT_REPO` or `ERR_UNBORN_HEAD` and performs zero filesystem mutations.
- **REQ-06 (Cross-Repo Mastery Transfer):** `WHEN` `rl_tool.py state init` or `state show` runs on Repo B while `~/.reverse-learn/mastery.json` already records concepts at `level >= 2` from Repo A `→ THEN` `state.json` / `state show` surfaces those concept IDs in `prior_mastered_concepts` so Phase 2–4 collapses them into transfer checks instead of re-teaching from scratch.
- **REQ-07 (Frontmatter Angle-Bracket Ban):** `WHEN` `python tools/check.py` validates `skills/reverse-learn/SKILL.md` `→ THEN` it fails (`exit 1`) if `description` contains `<` or `>`, exceeds `1024` chars, or if `SKILL.md` exceeds `100` lines.

### 5.2 Always-True System Invariants
- **INV-01:** Parent `<target-repo>` tracked and untracked files outside `.reverse-learn/` are never modified or deleted by any `rl_tool.py` subcommand.
- **INV-02:** Every JSON state file written by `rl_tool.py` is written atomically via same-directory temp file + `os.replace()`; an interrupted write never corrupts an existing state file.
- **INV-03:** Every `subprocess.run` invocation uses `shell=False`, explicit `cwd`, and `timeout <= 15` seconds.
- **INV-04:** `recon.json` never exceeds `24,576` UTF-8 bytes on disk.
