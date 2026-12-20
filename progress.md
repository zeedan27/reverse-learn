# Progress Log

## Cycle 1 — Phase 0: Initialization (2026-12-19)
- **Git & Hygiene:**
  - Ran `git init` in the repository root (clean new repo initialized).
  - Created `.gitignore` (excludes `.env`, `.env.*` except `.env.example`, `.tmp/`, `node_modules/`, `.worktrees/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.reverse-learn/`).
  - Created `.env.example` (notes zero runtime API keys required for v1).
- **External Skill Install & Static Vetting:**
  - Ran `npx --yes skills add anthropics/skills@skill-creator -y` → exit `0`, installed to `.agents/skills/skill-creator/`.
  - Installer risk summary: `Gen: Safe`, `Snyk: Low Risk`, `Socket: 1 alert (gptAnomaly)`.
  - Static Section 6 scan across all 18 files: `bidi=0`, `hits=0` for `git add .`, `ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL`, `enableAllProjectMcpServers`, `curl`, `wget`, `urllib`, `requests.`. `SKILL.md` is 485 lines (`< 500` limit). Recorded in `architecture/decisions.md` (`ADR-001`).
- **Constitution & Law Docs Created:**
  - `AGENTS.md` (copied verbatim from `AGENTS.template.md`, only Phase 0 `Project Facts` populated, no frontmatter).
  - `task_plan.md`, `findings.md`, `progress.md`.
  - `architecture/schemas.md`, `architecture/decisions.md`, `architecture/maintenance.md`.
- **Hard Halt Respected:** Zero application code created in `reverse-learn/`, `src/`, or `tools/`.
- **Status:** Phase 0 Complete — **Stopped at Phase 0 Checkpoint** awaiting user approval for Subphase 1A.

---

## Cycle 1 — Subphase 1A: Functional, Stack & Data Specification (2026-12-19)
- **Required References Read in Full Before Planning:**
  - `scope/SKILL.md`, `references/skills-and-safety.md`, `references/stack-matrix.md`, `references/spec-and-convergence.md`, `references/ai-and-agents.md`.
  - `.agents/skills/skill-creator/SKILL.md`, `scripts/quick_validate.py`, `scripts/package_skill.py`, and `skills-lock.json`.
- **Key Empirical Findings & ADRs:**
  - Verified local runtime: `Python 3.14.2` (`unittest` + `PyYAML` available; `pytest` absent → locked stdlib `unittest` so zero pip dependencies are required anywhere).
  - Verified `quick_validate.py` rejects `<` and `>` inside `SKILL.md` `description` → encoded as `REQ-07` in `architecture/schemas.md`.
  - Verified `npx skills add` and `package_skill.py` canonical layout uses `skills/<skill-name>/SKILL.md` → locked `skills/reverse-learn/` in `ADR-002`.
  - Locked **Tier 1 (T1 Production Local Headless CLI & Portable Agent Skill)** in `ADR-003`; confirmed **Subphase 1B is N/A (Headless)**.
- **Law & Memory Documents Locked:**
  - `findings.md`: Measurable functional spec, 6-category Ambiguity Scan (`0` open `[NEEDS CLARIFICATION]`), 12-Layer Decision Table (all 12 layers assigned `Required` / `Lite` / `Deferred` with revisit triggers), T1 Threat Sketch (`T-01`..`T-07`), and Future-Cycle Backlog (`B-01`..`B-03`).
  - `architecture/schemas.md`: Packaging & line-budget table, `SKILL.md` frontmatter schema, `rl_tool.py` / `tools/install.py` / `tools/check.py` JSON output envelopes & exit codes (`0`–`3`), 5 JSON persistence schemas, citation grammar, and `REQ-01..07` + `INV-01..04`.
  - `architecture/decisions.md`: Added `ADR-002` and `ADR-003`.
  - `AGENTS.md`: Locked `Project Facts` (Tier, Stack, Core Commands, Current Cycle & Phase).
  - `task_plan.md`: Checked off Subphase 1A, marked Subphase 1B `N/A`, and prepared Gate 1 Macro Blueprint with high-level Phase 2–5 placeholders.
- **Hard Halt Respected:** Zero application code created in `skills/`, `src/`, `tools/`, or `tests/`.
- **Status:** Subphase 1A Complete — **Stopped at Subphase 1A Checkpoint & Gate 1 (Macro Blueprint Approval)** awaiting explicit user approval.

---

## Cycle 1 — Gate 1 Approved & Phase 2 Plan Expanded (2026-12-19)
- **Gate 1 Sign-Off:** User approved advancing past Gate 1 via `/scope expand the Phase 2 (Connections) plan`.
- **Required Phase 2 References Read in Full Before Planning:**
  - `scope/SKILL.md`, `references/config-templates.md`, `references/skills-and-safety.md`.
  - Confirmed stack-conditional Phase 2 skills (`supabase`, `stripe-best-practices`) are `N/A` per `findings.md` Layer Decision Table.
- **Plan Updates:**
  - Expanded **Phase 2: Connections** in `task_plan.md` (`2.1`–`2.6`: `.agents/hooks.json` & secret-free `.agents/mcp_config.json` posture, static Section 6 audit, secret/isolation checks, isolated `.tmp/handshake/` probes for Python/PyYAML/Node/atomic-write, Git worktree + `git stash create`, Windows NTFS junction/symlink, `skill-creator` validator, hook stdin smoke tests, read-only `context7` MCP + git/CI readiness check, and clean baseline named-file commit).
  - Kept Phases 3–5 as high-level placeholders; updated `AGENTS.md` `Current Cycle & Phase`.
- **Hard Halt Respected:** Zero hooks/configs written and zero handshakes executed yet; zero code written to `skills/`, `src/`, `tools/`, or `tests/`.
- **Status:** **Stopped at Phase 2 Plan Expansion** awaiting user confirmation to execute Phase 2 handshakes and configs.

---

## Cycle 1 — Phase 2: Connections (2026-12-19)
- **2.1 Workspace Configs & Static Section 6 Audit:**
  - Created `.agents/hooks.json` (`config-protection` `PreToolUse` + Antigravity flat `Stop` `typecheck-at-stop`, quoted `"node"` commands, zero `.sh` scripts).
  - Created secret-free `.agents/mcp_config.json` (`context7` remote HTTP endpoint only).
  - Static audit across `.agents/hooks.json`, `.agents/mcp_config.json`, `skills-lock.json`, `.gitignore`, `.env.example`: `JSON_OK=True`, `ERRORS=[]` (`0` zero-width/bidi Unicode, `0` secret patterns, `0` unpinned runners, `AGENTS.md` has zero frontmatter, `.agents/rules/` absent as headless N/A).
- **2.2 Secret Hygiene & Isolation:** `ENV_FILES_EXCEPT_EXAMPLE=[]`, `MISSING_GITIGNORE=[]`.
- **2.3 Isolated Toolchain Handshakes (`.tmp/handshake/`, deleted after verification):**
  - `2.3a PASS` `python=3.14.2`, `node=v26.13.0`, `pyyaml=6.0.3`, `atomic_replace=OK` (same-dir temp file + `fsync` + `os.replace`).
  - `2.3b PASS` `git version 2.52.0.windows.1`, `git stash create` (`55d30560`) left parent `git status --porcelain` unchanged, `worktree add --detach` created regular `.git` pointer file with `gitdir:`, `.git/info/exclude` hid `.reverse-learn/`, `worktree remove --force` preserved parent status byte-for-byte.
  - `2.3c PASS` `os_symlink=True`, `ntfs_junction=True`; removing link/junction left target sentinel file intact.
  - `2.3d PASS` `quick_validate.py` exit `0` on valid frontmatter, exit `1` on `<angle>` description (`REQ-07`); `package_skill.py` produced `mock-skill.skill` when run as `python -m scripts.package_skill` from `.agents/skills/skill-creator`.
  - **Self-Anneal Note (2.3d):** Direct `python .../package_skill.py` failed with `ModuleNotFoundError: No module named 'scripts.quick_validate'` → resolved by invoking via `python -m scripts.package_skill` with `cwd=.agents/skills/skill-creator` (or `PYTHONPATH`). Updated `AGENTS.md` `Core Commands` build command accordingly.
  - `2.3e PASS` `config-protection` (`allow`, `allow` new protected file, `deny` existing `tsconfig.json`, fail-open `{}` + stderr on malformed JSON); `typecheck-at-stop` (`stop` on `continuationActive`, `stop` clean dir, `continue` with reason on syntax error in `tools/broken.py`).
- **2.4 Host MCP & Git/CI Readiness (Read-Only):**
  - `context7` `resolve-library-id` live handshake succeeded (`/python/cpython`, High reputation, `53,977` snippets).
  - `git config user.name` & `user.email` configured; `git remote -v` empty (Phase 5 release prereq); `gh 2.105.0` authenticated.
- **2.5 Non-Applicable Layers:** Remote DB, Auth/OAuth, External APIs/webhooks/crons, Error collector, and `/browser` confirmed `N/A` (right-sized per `findings.md`).
- **2.6 Cleanup & Baseline Commit:** Deleted `.tmp/handshake/` (`handshake_exists=False`). Ready for named-file baseline commit and Phase 2 Checkpoint stop.
- **Hard Halt Respected:** Zero application code written in `skills/`, `src/`, `tools/`, or `tests/`.

---

## Cycle 1 — Phase 3 Plan Expansion & Pre-Build Consistency Audit (2026-12-19)
- **Required Phase 3 References & Active Skills Read in Full Before Planning:**
  - S.C.O.P.E. references: `scope/SKILL.md`, `references/stack-matrix.md`, `references/spec-and-convergence.md`, `references/review-and-quality.md`, `references/caching-and-scaling.md`, `references/ai-and-agents.md`, `references/skills-and-safety.md`.
  - Active skills: `test-driven-development` (+ `writing-good-tests.md`), `requesting-code-review` (+ `code-reviewer.md`), `verification-before-completion`, `systematic-debugging`, `.agents/skills/skill-creator` (+ `references/schemas.md`, `scripts/quick_validate.py`, `scripts/package_skill.py`).
  - Confirmed `supabase`, `stripe-best-practices`, Layer 6/9/10, and Layer 1 UI skills are `N/A`; `subagent-driven-development` deferred for T1 sequential `1–2`-slice batch execution (active skill count stays at `6`).
- **Phase 3 Plan Expanded (`task_plan.md`):**
  - Mapped 9 vertical slices (`3.1`–`3.9`, max `2` code files per slice vs. `<= 5` ceiling) + `3.10` append-only Pre-Checkpoint Convergence Audit:
    - `3.1`: Core CLI engine + `rl_tool.py recon` (SOP + TDD + blind review pass)
    - `3.2`: `rl_tool.py verify-cite` (TDD + blind review pass) → *Slice-Batch Checkpoint 1*
    - `3.3`: `rl_tool.py sandbox` (TDD + blind review pass)
    - `3.4`: `rl_tool.py state` & Leitner mastery engine (TDD) → *Slice-Batch Checkpoint 2*
    - `3.5`: `architecture/skill-pedagogy.md` + `SKILL.md` + Phases `00`–`03`
    - `3.6`: Phases `04`–`06` + `SYLLABUS` / `DECISION_CARD` / `DEFENSE_SHEET` templates → *Slice-Batch Checkpoint 3*
    - `3.7`: 3 CS-to-Stack bridges + `pillars-security-cs-pivots.md` + `canonical-registry.md` + `evals/evals.json`
    - `3.8`: `architecture/tooling-and-ci.md` + `tools/check.py` (activates strict `typecheck-at-stop` hook) → *Slice-Batch Checkpoint 4*
    - `3.9`: `tools/install.py` (TDD + blind review pass) → `3.10` Convergence Audit
  - Kept Phases 4–5 as high-level placeholders.
- **Strictly Read-Only Pre-Build Consistency Audit (`spec-and-convergence.md`, Section 4):**
  - **1. Constitution & Gate Conflicts (`CRITICAL`):** `0` findings. All 9 slices obey Scope Gate (`<= 2` code files), TDD, named-file commits, zero `.env` reads, and zero mutations to real `~/.reverse-learn/`, `~/.gemini/`, `~/.claude/`.
  - **2. Requirement, Schema, Threat & Screen Coverage (`HIGH`):** `100%` mapped (`REQ-01..07`, `INV-01..04`, `T-01..07`, all 5 JSON schemas, all 18 Section 1.1 files, both `tools/*.py`, all 5 Non-Goals/Policy Refusals; UI screens `N/A`).
  - **3. Cross-Artifact Drift (`HIGH` / `MEDIUM` / `LOW`):**
    - `HIGH` `[AUDIT-D01]`: `findings.md` L33 specifies optional `verify-cite --check-tags` (`[V]`/`[C]`/`[I]`), omitted from `architecture/schemas.md` L90. *Action:* Ask user confirmation to add `[--check-tags]` to `architecture/schemas.md` L90 before Slice `3.1`.
    - `HIGH` `[AUDIT-D02]`: `architecture/schemas.md` L102 `state update` omits CLI flags to write `golden_paths`, register new `modules` (`id:tier:title`), or pass `--home-dir <path>` (required by L43/L179/L192). *Action:* Ask user confirmation to add optional `[--home-dir <path>] [--add-golden-path <slug>] [--register-module <id:tier:title>]` to `architecture/schemas.md` L102 before Slice `3.1`.
    - `MEDIUM` `[AUDIT-D03]` *(Resolved in `task_plan.md`)*: Python `3.10` lacks `tomllib` and `datetime.UTC`, and `quick_validate.py` uses default encoding (`cp1252` on Windows). Locked `datetime.timezone.utc`, Python `3.10`-safe TOML fallback, ASCII-safe `SKILL.md`, and `PYTHONUTF8=1`/`PYTHONIOENCODING=utf-8` in `tools/check.py`.
    - `MEDIUM` `[AUDIT-D04]` *(Resolved in `task_plan.md`)*: Sequenced `tools/check.py` in Slice `3.8` (after all 18 skill files exist) so `.agents/hooks.json` `typecheck-at-stop` stays green via `compileall` during Slices `3.1`–`3.7` and promotes cleanly to strict `python tools/check.py --fast` in Slice `3.8`; defined `--fast` vs. full `check`.
    - `MEDIUM` `[AUDIT-D05]` *(Resolved in `task_plan.md`)*: Disambiguated `verify-cite` exit `2` (hostile `--target` argument) vs. exit `1` (`ERR_BROKEN_CITATIONS` with machine-readable `reason` per offending citation) reconciling `schemas.md` L92 and `REQ-03` L283.
    - `LOW` `[AUDIT-D06]` *(Resolved in `task_plan.md`)*: Explicitly pinned `architecture/schemas.md` names over legacy `MASTER_PLAN.md` draft names; allowed additive optional manifest keys (`pyproject_toml`, `requirements_txt`, `cargo_toml`) in `recon.json` under `schemas.md` L78 & `INV-04`.
    - Open `[NEEDS CLARIFICATION: ...]` tags: `0`.
  - **4. Unmapped Slices (`MEDIUM`):** `0` findings (zero gold-plating).
  - **5. Cross-Slice Seam Contracts & Blocking Edges (`HIGH`):** Resolved in `task_plan.md` §3.0 (canonical ownership, `Consumes / Produces` per slice, and Merge vs. Phase 5 Deploy blockers separated).
- **Hard Halt Respected:** Zero application code written in `skills/`, `src/`, `tools/`, `tests/`, or `architecture/` SOPs.
- **Status:** **Stopped at Phase 3 Plan Expansion & Consistency Audit** awaiting user sign-off on `[AUDIT-D01]`/`[AUDIT-D02]` schema alignment and approval to execute Batch 1 (Slices `3.1`–`3.2`).

---

## Cycle 1 — Phase 3, Slice 3.1: `rl_tool.py` Core Infrastructure & `recon` Engine (2026-12-20)
- **Pre-Slice Docs Baseline Commit:** `5d0e027` (`docs: record Phase 3 plan expansion and pre-build consistency audit`).
- **Artifacts Created/Updated:**
  - `architecture/cli-engine.md` (Layer 1 SOP: envelope/exit contract, `is_secret_filename`, `resolve_safe_path`, `redact_secrets`, `write_json_atomic`, `read_json_untrusted`, `run_git`, `recon` walk/caps/manifests/git/size-trimming).
  - `skills/reverse-learn/scripts/rl_tool.py` (Python `>= 3.10` stdlib only; `0` third-party imports).
  - `tests/test_rl_recon.py` (`14` real-repo & helper tests).
- **TDD & Latency Ruling:**
  - RED verified: `8 failures, 5 errors` (`rl_tool.py` absent).
  - `Ruling:` Initial `os.walk` took `8.01s` and sequential `os.scandir` took `6.18s` on 5,000 temp files due to Windows NTFS/Defender per-open latency (`walk=0.042s`, `seq_read=8.430s`, `pool8_read=1.210s`). Added bounded stdlib `concurrent.futures.ThreadPoolExecutor(max_workers=min(8, (os.cpu_count() or 4) * 2))` for read-only `_count_nonempty_loc` when `>= 64` non-secret files are collected; secret filtering stays single-threaded *before* `stat()`/queuing and aggregation stays single-threaded deterministic.
- **Adversarial & Blind Review + Round 2 Interdiff Findings Closed:**
  - Dispatched fresh read-only `Contract Adversarial Reviewer` + `Blind Code Reviewer` (Round 1) and `Round 2 Interdiff Reviewer`:
    - NTFS junction/reparse-point skip in walk and write refusal on `.reverse-learn` (including broken junctions/symlinks); manifest reparse check ordered before `is_file()`.
    - Fixed quadratic ReDoS in `_SECRET_PATTERNS` (64 KB probe now `0.021s` total across all 6 patterns), prefixed env vars, empty-user URLs, short `Bearer`, quoted spaces, unclosed quotes, JSON `"api_key"`, truncated PEM, `_cap_and_decode` redact-before-append marker preservation, `RLToolError` `super().__init__(safe_message)` + recursive `details` redaction, and `pyproject.toml` PEP 508 credential redaction.
    - Extended secret denylist (`id_ed25519*`, `id_ecdsa*`, `.envrc`, `.npmrc`, `*.pfx`, `*credentials*.yaml/.yml`).
    - Hardened `resolve_safe_path` (`allow_absolute_inside_repo=True` pre-resolution `..` rejection, drive-relative `C:rel`, post-resolution relative symlink check).
    - Hardened `read_json_untrusted` (`UnicodeDecodeError`, `NaN`/`Infinity`, `bool`-as-`int`/`float`) & `write_json_atomic` (`allow_nan=False`, `O_EXCL` ownership flag).
    - Fixed Python 3.10 `_parse_toml_fallback` (linear-time multiline array bracket state with quoted `]`, unescaped `\"`/`\\`, `[[array_of_tables]]` isolation, quoted dotted headers, dotted keys).
    - Fixed `MAX_WALK_FILES` boundary `truncated` flag, `git -c core.quotepath=false`, 64 KB `git log` truncation handling, manifest `MAX_LOC_FILE_BYTES` bound, `requirements.txt` URL skipping, empty `--repo` rejection, direct-child `.github/workflows/*.yml`, `_trim_recon_to_budget` name cap & `(-loc, name)` sort, removed unowned `# type: ignore[override]`.
    - Split vacuous PEM test into independent assertions and patched both `builtins.open` and `io.open`.
- **Fresh Verification Evidence:**
  - `python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 14 tests in 14.533s` — `OK` (`exit 0`, includes 5,000-file `<= 5.0s` latency & `total_loc == 5000` assertion).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 14 tests in 10.534s` — `OK (skipped=1)` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0` (no output).
  - `python skills/reverse-learn/scripts/rl_tool.py --help` → `exit 0`.
  - Regex 64 KB linear-time probe: `pat[0..5]` `0.0001s`–`0.0094s` (`0.021s` total).
- **Schema Sync Pending Before Slice 3.2:** `architecture/schemas.md` intentionally left untouched in Slice 3.1; awaiting user sign-off on `[AUDIT-D01]` (`verify-cite --check-tags`) and `[AUDIT-D02]` (`state update` flags).
- **Commit:** `feat(cli): add rl_tool core infrastructure and deterministic recon engine` (this commit).

---

## Cycle 1 — Phase 3, Slice 3.2: Deterministic Citation Verifier (`rl_tool.py verify-cite`) (2026-12-20)
- **Pre-Slice Schema Sync (User Approved):**
  - Synced `[AUDIT-D01]` (`verify-cite --check-tags` + disambiguated exit `1`/`2` contract; fixed `LINE_OUT_OF_RANGE` spelling) and `[AUDIT-D02]` (`state update` flags `--home-dir`, `--add-golden-path`, `--register-module`) into `architecture/schemas.md`.
- **Artifacts Created/Updated:**
  - `architecture/cli-engine.md` (UNC guard note + Section 5 `verify-cite` SOP; header updated to `Slices 3.3–3.4`).
  - `skills/reverse-learn/scripts/rl_tool.py` (`resolve_safe_path` UNC & `RuntimeError` hardening + `verify-cite` subcommand, Python `>= 3.10` stdlib only).
  - `tests/test_rl_verify_cite.py` (`7` test methods covering valid citations, dir scan, `--require-citations`, `--check-tags` scoping, hostile citations/targets, pure read-only guarantee, and Round 1–3 regressions).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **TDD Cycle:**
  - RED verified: `5` initial test methods (`11` failures incl. subTests) failed with expected `invalid choice: 'verify-cite'`.
  - GREEN verified: initial suite `19/19` passed (`21.832s`).
- **Adversarial & Blind Review (3 Rounds, All Findings Closed):**
  - **Round 1** (fresh `Contract Adversarial Reviewer` + `Blind Code Reviewer`): fixed CommonMark fence rules (inline triple-backticks, 4-space indents), `>4,300`-digit `ValueError` + `re.ASCII`, parenthesized Next.js route paths & `<...>` destinations, inline code-span/double-backtick/escape masking, duplicate/wrong-typed JSON citations, `?query`/`#fragment` rejection in `file://` URIs, consistent streaming `\r\n`/`\n`/`\r` line counter & `_split_lines_strict`, heading/list-continuation/backticked-tag scoping, removed dead `_check_broken_symlink_escape`, caught `(OSError, RuntimeError)`, raised `ERR_IO_FAILED` on unreadable subdirectories.
  - **Round 2** (`Round 2 Interdiff Reviewer`): replaced recursive JSON walker with iterative explicit-stack walker, converted `_scan_inline_code_spans` to O(n) length-grouped run index, fixed `<[^<>\r\n]+>` backtracking & hoisted link title, rejected empty trailing `?`/`#` on `file://` URIs, ignored escaped `\[C]` tags, caught `(OSError, RuntimeError)` on remaining `.resolve()` calls, and added a blank line in the `r2.md` test fixture to isolate the escaped-tag paragraph.
  - **Round 3** (`Round 3 Interdiff Reviewer`, final check under 3-round cap): confirmed Fixes 2, 3, 4, 5, 6, and 8 had `0` surviving findings; applied remaining 5 surgical fixes (`RecursionError` handling on `json.loads` and `raw_decode`, object-key decode error wrapping, empty direct-call rejection, and `repr(val)` 256-char + `"..."` truncation test assertion).
- **Fresh Verification Evidence:**
  - `python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 21 tests in 24.594s` — `OK` (`exit 0`, includes 5,000-file `<= 5.0s` latency check).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 21 tests in 20.619s` — `OK (skipped=1)` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
  - `python skills/reverse-learn/scripts/rl_tool.py verify-cite --help` → `exit 0`.
- **Status:** Slice 3.2 Complete — **STOPPED at Slice-Batch Checkpoint 1 (Slices 3.1–3.2)** awaiting approval to start Slice 3.3.
- **Commit:** `feat(cli): add deterministic verify-cite verifier and sync audit schema flags` (`f4a7dae`).

---

## Cycle 1 — Phase 3, Slice 3.3: Isolated Git Worktree Sandbox (`rl_tool.py sandbox`) (2026-12-20)
- **Artifacts Created/Updated:**
  - `architecture/cli-engine.md` (header updated to Slice 3.3; appended Section 6 `sandbox` SOP synced with Round 1–2 hardening).
  - `skills/reverse-learn/scripts/rl_tool.py` (`sandbox` subcommands `create`, `status`, `reset`, `remove`, Python `>= 3.10` stdlib only).
  - `tests/test_rl_sandbox.py` (`7` test methods covering clean lifecycle, `REQ-04` dirty snapshot, `REQ-05` non-git/unborn-HEAD zero mutations, `T-03` worktree-pointer guards, `T-02` `--copy-env` & `T-04` `--lab-id`, `state.json` sync, `INV-03` timeout/`shell=False`/`cwd`, and Round 1–2 regressions).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Two-Way-Door Ruling:**
  - `Ruling:` Store sandbox metadata (`schema_version: 1`, `lab_id`, `base_commit`, `dirty_snapshot`, `copied_env_files`, `updated_at`) in `<repo>/.reverse-learn/.sandbox.meta` — *why:* persists `base_commit`/`lab_id`/`copied_env_files` across `create -> status -> reset -> remove` even when `state.json` does not exist yet, while the `.meta` extension prevents `verify-cite` `.md`/`.json` directory scans from touching it — *cost if wrong:* low (internal file removed on `sandbox remove`, easy to fold into `state.json` later if `state init` becomes mandatory).
- **TDD Cycle:**
  - RED verified: `5` failures (`invalid choice: 'sandbox'`) + `1` passing (`test_inv03_run_git_timeout_and_shell_false` against existing `run_git`).
  - Initial GREEN: `26/27` passed; fixed Windows `core.autocrlf` CRLF normalization on sandbox checkout assertions in `test_req04_dirty_working_tree_snapshot_preserves_parent` (keeping parent assertions strict byte-for-byte) → `6/6` sandbox tests OK.
- **Adversarial & Blind Review (2 Rounds, All Findings Closed):**
  - **Round 1** (fresh `Contract Adversarial Reviewer` + `Blind Code Reviewer`): made `git stash create` non-zero/unexpected output fail loudly (`ERR_GIT_FAILED`, `exit 3`), made `_read_sandbox_meta` fail loudly on symlink (`ERR_PATH_OUTSIDE_REPO`) and corrupt/non-regular file (`ERR_CORRUPT_STATE`), removed silent `reset` fallback to moved sandbox `HEAD`, added Layer B direct-child check and mutual `<gitdir>/gitdir` back-pointer verification (`T-03`), moved `state.json` pre-validation before any deletion in `run_sandbox_remove`, switched `status` to `git status --porcelain=v1 -z` (with 64 KB truncation rejection for both `status` and `worktree list`), added rollback cleanup for `_copy_repo_env_files` and conditional `.sandbox.meta` cleanup in `run_sandbox_create`, reused `_norm_path` across call sites, eliminated silent `if _create_dir_link(...)` skips and dead `head_sha` assignment, and added targeted regression tests (updating Windows readonly `.git` unlink and NTFS `>` filename handling).
  - **Round 2** (`Round 2 Interdiff Reviewer`): confirmed all Round 1 items clean; closed 2 surgical findings (`_copy_repo_env_files` now appends `name` immediately after `os.open` so partial write failures clean up; `_load_existing_state` checks `state_path.is_file()` and raises `ERR_CORRUPT_STATE` on non-regular files) plus regression tests for corrupt `state.json` on absent-sandbox `remove` and mid-copy `os.write` cleanup.
- **Fresh Verification Evidence:**
  - `python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 28 tests in 50.975s` — `OK` (`exit 0`, includes 5,000-file `<= 5.0s` latency benchmark).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 28 tests in 48.248s` — `OK (skipped=1)` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
  - `python skills/reverse-learn/scripts/rl_tool.py sandbox --help` → `exit 0`.
- **Status:** Slice 3.3 Complete — Ready for Slice 3.4 (`rl_tool.py state`).
- **Commit:** `feat(cli): add isolated git worktree sandbox with T-03 pointer guards` (`b0e4fcf`).

---

## Cycle 1 — Phase 3, Slice 3.4: Global & Per-Repo State + Cross-Repo Mastery Engine (`rl_tool.py state`) (2026-12-20)
- **Artifacts Created/Updated:**
  - `architecture/cli-engine.md` (header updated to Slice 3.4; appended Section 7 `state` SOP covering `--home-dir` / `REVERSE_LEARN_HOME` precedence, forward-compatible untrusted-read validation, `init`/`show`/`update`/`mastery` semantics, and Leitner rules).
  - `skills/reverse-learn/scripts/rl_tool.py` (added `state` subcommands `init`, `show`, `update`, `mastery`, shared `_validate_state_dict` inside `_load_existing_state`, `MAX_STATE_FILE_BYTES` + `RecursionError` + duplicate-key rejection in `read_json_untrusted`, Python `>= 3.10` stdlib only).
  - `tests/test_rl_state.py` (`5` comprehensive test methods using isolated temp `--home-dir` / `REVERSE_LEARN_HOME` with literal expected values; zero touches to real `~/.reverse-learn/`).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **TDD Cycle:**
  - RED verified: `Ran 5 tests in 9.093s — FAILED (failures=10, errors=2)` (`invalid choice: 'state'`, `AttributeError: ... has no attribute 'run_state_mastery'`).
  - Initial GREEN: `Ran 5 tests in 40.989s — OK`.
- **Adversarial Review (2 Rounds, All 5 Findings Closed, 0 New Findings):**
  - **Round 1** (fresh read-only `Contract Adversarial Reviewer`): added `object_pairs_hook=_reject_duplicate_json_keys` to `read_json_untrusted`; moved `_read_sandbox_meta` pre-validation and `is_file()` overwrite checks ahead of global `profile.json`/`mastery.json` writes in `run_state_init` and guarded `sandbox` with `not _is_reparse_or_symlink(sb_dir)`; unified `repo_name` source for `prior_mastered_concepts` across `init`/`show`/`update` to prefer existing `state["repo_name"]`; removed dead `today` parameter from `run_state_init`; added targeted regression tests (duplicate JSON keys, corrupt `.sandbox.meta` pre-write abort, symlinked/junctioned `sandbox` path, directory `profile.json` on `--overwrite`, `--unlock-module` non-regression & `--register-module` upsert preserving `status`/`score`, Python-API `bool` rejection, mocked symlinked `state.json` guard, and renamed-repo `repo_name` consistency).
  - **Round 2** (`send_message` interdiff re-review): all 5 Round 1 findings graded `closed`; `0` new findings survived.
- **Guard-the-Bar:** Zero `.skip`, deleted assertions, weakened thresholds, unowned suppressions, stubs, or `TODO`/`FIXME` entries.
- **Fresh Verification Evidence:**
  - `python -m unittest discover -s tests -p "test_*.py" -v` → `32/33` passed (`test_rl_recon` 13/14, `test_rl_sandbox` 7/7, `test_rl_state` 5/5, `test_rl_verify_cite` 7/7); `test_latency_5000_files_under_5_seconds` hit transient NTFS/AV jitter (`5.32s` vs `5.0s`) and passed on immediate rerun:
    - `python -m unittest tests.test_rl_recon.ReconCLITests.test_latency_5000_files_under_5_seconds -v` → `Ran 1 test in 16.895s — OK` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
  - `python skills/reverse-learn/scripts/rl_tool.py state --help` → `exit 0`.
- **Status:** Slice 3.4 Complete — **STOPPED at Slice-Batch Checkpoint 2 (Slices 3.3–3.4)** awaiting approval to start Slice 3.5.
- **Commit:** `feat(cli): add state persistence and cross-repo Leitner mastery engine` (this commit).

---

## Cycle 1 — Phase 3, Slice 3.5: Root `SKILL.md` & Phase Runbooks `00`–`03` (2026-12-20)
- **Artifacts Created/Updated:**
  - `architecture/skill-pedagogy.md` (`56` lines — Layer 1 SOP: Dual-Pace, Bi-Directional Bridge, 3-Tier Resources, `T-02`/`T-06` boundaries, Non-Bug Policy Refusals 1–5, canonical CLI boundary).
  - `skills/reverse-learn/SKILL.md` (`43 / 100` lines — UTF-8 no-BOM, LF, strictly ASCII-only, `name='reverse-learn'`, `description` `760` chars with zero `<`/`>`, `compatibility` `132` chars).
  - `skills/reverse-learn/references/phases/00-calibrate-and-recon.md` (`75 / 140` lines).
  - `skills/reverse-learn/references/phases/01-golden-paths.md` (`69 / 140` lines).
  - `skills/reverse-learn/references/phases/02-language-bridge.md` (`61 / 140` lines).
  - `skills/reverse-learn/references/phases/03-workflows-and-audit.md` (`69 / 140` lines).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, `0` HIGH, `2` MEDIUM, `2` LOW — All Closed):**
  - Clarified in `00-calibrate-and-recon.md` that v1 `state init` persists the default CS-grad profile unless the user manually edits `~/.reverse-learn/profile.json` (in-session overrides apply without corrupting the schema).
  - Aligned secret non-read denylist across `skill-pedagogy.md`, `SKILL.md`, `00`, and `03` with `architecture/cli-engine.md` §3.1 (`.envrc`, `.npmrc`, `id_ed25519*`, `id_ecdsa*`, `*.pfx`, `*credentials*.json/.yaml/.yml`, and `recon.json`'s `secret_files_present_unopened`).
  - Qualified nested `recon.json` field paths (`manifests.detected_configs`, `manifests.env_example_keys`, `totals.files_scanned`, `totals.total_loc`) across `00`, `02`, and `03`.
- **Fresh Verification Evidence:**
  - `PYTHONUTF8=1 python .agents/skills/skill-creator/scripts/quick_validate.py skills/reverse-learn` → `Skill is valid!` (`exit 0`).
  - `python .agents/skills/skill-creator/scripts/quick_validate.py skills/reverse-learn` (default Windows encoding) → `Skill is valid!` (`exit 0`).
  - Inline budget/ASCII/BOM/LF/bidi/link/heading/legacy-token/denylist/qualified-path validator → `ALL_POST_FIX_CHECKS_PASSED` (`exit 0`).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 33 tests in 70.517s — OK (skipped=1)` (`exit 0`, zero failures).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
- **Status:** Slice 3.5 Complete — Ready for Slice 3.6 (Phases `04`–`06` & Output Templates).
- **Commit:** `feat(skill): add pedagogy SOP, root SKILL.md router, and phase 00-03 runbooks` (`8d6393f`).

---

## Cycle 1 — Phase 3, Slice 3.6: Phase Runbooks `04`–`06` & Output Templates (2026-12-20)
- **Artifacts Created/Updated:**
  - `skills/reverse-learn/references/phases/04-syllabus-and-cram.md` (`71 / 140` lines).
  - `skills/reverse-learn/references/phases/05-teach-and-lab.md` (`71 / 140` lines).
  - `skills/reverse-learn/references/phases/06-interview-dojo.md` (`88 / 140` lines).
  - `skills/reverse-learn/templates/SYLLABUS.template.md` (`50 / 120` lines).
  - `skills/reverse-learn/templates/DECISION_CARD.template.md` (`28 / 80` lines).
  - `skills/reverse-learn/templates/DEFENSE_SHEET.template.md` (`66 / 150` lines).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, `0` HIGH, `2` MEDIUM, `4` LOW — All Closed):**
  - `DEFENSE_SHEET.template.md`: removed backticks around `[V]` on `Run Command` (avoiding `_mask_inline_code_spans` masking under `verify-cite --check-tags`) and made `[V]` conditional on runtime verification; aligned tag-scoping phrase to `same line, table row, list item, or paragraph`.
  - `05-teach-and-lab.md`: separated `sandbox status --repo .` (sandbox changes) from read-only `git status --porcelain` in `<repo>` (parent isolation); qualified `data.state.*` vs top-level `data.{prior_mastered_concepts, due_reviews}`; replaced hardcoded `Java/C++/Python` with `profile.json` (`known_languages`).
  - `06-interview-dojo.md`: added `.reverse-learn/recon.json` (`manifests.env_example_keys`) to `## 1. Inputs` and qualified `data.state.*` vs top-level `data.prior_mastered_concepts`.
- **Fresh Verification Evidence:**
  - `PYTHONUTF8=1 python .agents/skills/skill-creator/scripts/quick_validate.py skills/reverse-learn` → `Skill is valid!` (`exit 0`).
  - `python .agents/skills/skill-creator/scripts/quick_validate.py skills/reverse-learn` (default Windows encoding) → `Skill is valid!` (`exit 0`).
  - Inline budget/BOM/LF/bidi/heading/schema/link/legacy-token/`[I]`-ban validator → `ALL_SLICE_3_6_CHECKS_PASSED` & `ALL_POST_FIX_CHECKS_PASSED` (`exit 0`).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 33 tests in 81.514s — OK (skipped=1)` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
- **Status:** Slice 3.6 Complete — **STOPPED at Slice-Batch Checkpoint 3 (Slices 3.5–3.6)** awaiting approval to start Slice 3.7.
- **Commit:** `feat(skill): add phase 04-06 runbooks and syllabus/card/defense templates` (`d546194`).

---

## Cycle 1 — Phase 3, Slice 3.7: CS-to-Stack Bridges, Production Pillars, Resource Registry & Evals (2026-12-20)
- **Artifacts Created/Updated:**
  - `skills/reverse-learn/references/bridges/cs-to-js-ts-react.md` (`64 / 250` lines, `## Contents` TOC, `9` False Friends).
  - `skills/reverse-learn/references/bridges/cs-to-python-web.md` (`60 / 250` lines, `## Contents` TOC, `8` False Friends).
  - `skills/reverse-learn/references/bridges/cs-to-rust-tauri.md` (`59 / 250` lines, `## Contents` TOC, `8` False Friends).
  - `skills/reverse-learn/references/workflows/pillars-security-cs-pivots.md` (`57 / 250` lines, `## Contents` TOC, Pillars `P1`–`P5`, `TRAP-01`–`TRAP-15`, BD CS Viva Pivot Matrix).
  - `skills/reverse-learn/references/resources/canonical-registry.md` (`71 / 250` lines, `## Contents` TOC, `17` verified stable hub URLs, `10` Tier 3 `[Search Query]` templates).
  - `skills/reverse-learn/evals/evals.json` (`6` evals: `standard`, `cram`, resume/cross-repo transfer, sandbox Break & Fix, and `2` adversarial/refusal evals).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, `0` Spec Findings, `1` MEDIUM + `2` LOW Standards Findings — All Closed):**
  - `cs-to-python-web.md:53`: Clarified that `except Exception:` swallows `HTTPException` and runtime exceptions while bare `except:` / `except BaseException:` swallows `asyncio.CancelledError` (Python 3.8+).
  - `cs-to-rust-tauri.md:51`: Clarified that `tauri::State<'_, Mutex<T>>` wraps `Arc` internally (`Arc<Mutex<T>>` is needed when cloning into background `tokio::spawn` tasks).
  - `cs-to-js-ts-react.md:53`: Clarified that `async` functions wrap throws into a rejected `Promise`, bypassing local `try/catch` when unawaited and causing an unhandled rejection only if callers also omit `await`/`.catch()`.
- **Fresh Verification Evidence:**
  - Inline Slice 3.7 validator (`18/18` Section 1.1 files, budgets, TOCs & intra-file anchors, UTF-8 no-BOM, LF, zero bidi/ZW, relative links, zero legacy tokens, `17/17` stable hub URLs, `evals.json` schema, `15/15` traps, concept slug regex) → `ALL_SLICE_3_7_CHECKS_PASSED` & `ALL_POST_FIX_CHECKS_PASSED` (`exit 0`).
  - `quick_validate.py` under `PYTHONUTF8=1` and default Windows encoding → `Skill is valid!` (`exit 0`).
  - `package_skill.py` dry run into `.tmp/dist` (cleaned up) → `ZIP_POST_FIX_OK count=17` (all 17 runtime files included; `evals/evals.json` and `__pycache__/` excluded, `exit 0`).
  - `RL_FAST_CHECK=1 python -m unittest discover -s tests -p "test_*.py" -v` → `Ran 33 tests in 55.119s — OK (skipped=1)` (`exit 0`).
  - `python -m compileall -q skills/ tests/` → `exit 0`.
- **Status:** Slice 3.7 Complete — Ready for Slice 3.8 (`tools/check.py`).
- **Commit:** `feat(skill): add CS-to-stack bridges, production pillars, resource registry, and evals` (`1d2f9ae`).

---

## Cycle 1 — Phase 3, Slice 3.8: Canonical Quality Gate (`tools/check.py`) (2026-12-20)
- **Artifacts Created/Updated:**
  - `architecture/tooling-and-ci.md` (Layer 1 SOP: checks `(1)`–`(5)`, `--fast` vs. `--lint-only` vs. `full`, JSON envelopes/exit codes `0`/`1`/`2`, `7s`/`45s` fast timeouts fitting `.agents/hooks.json`'s `60s` stop hook, `180s` full test-runner exception to `rl_tool.py`'s `INV-03` `15s` git bound, and Slice 3.9 `install.py` contract summary).
  - `tools/check.py` (Python `>= 3.10` stdlib only; `frontmatter` + `quick_validate.py`, `package_layout_and_budgets`, `evals_schema`, `markdown_links`, `compileall`, `unittest`).
  - `tests/test_check_tool.py` (`5` seam/fixture test methods with literal expected values; zero recursive full-repo `check.py` invocations).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Two-Way-Door Ruling:**
  - `Ruling:` Run top-level `tests/test_*.py` modules concurrently (`ThreadPoolExecutor(max_workers=min(4, len(test_files)))`) under `--fast` (`RL_FAST_CHECK=1`, `7s + 7s + 45s = 59s < 60s` stop-hook timeout), and sequentially without `RL_FAST_CHECK` in full mode (`timeout=180`) — *why:* fits `.agents/hooks.json` `typecheck-at-stop` `timeout: 60` without dropping any unit/seam tests while keeping the 5,000-file latency benchmark uncontended — *cost if wrong:* low (single function `_check_unittest`, falls back cleanly when nested tests exist).
- **TDD Cycle:**
  - RED verified: `Ran 5 tests in 0.189s — FAILED (failures=1, errors=4)` (`tools/check.py` absent).
  - Initial GREEN: `tests/test_check_tool.py` `5/5` passed (`12.103s`); `check.py --lint-only` `exit 0` (`18` files, `6` evals, `76` links); `check.py --fast` `exit 0` (`22.66s`); full `check.py` `exit 0` (`84.76s`).
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, 2 Rounds, All Findings Closed):**
  - **Round 1 (`0` CRITICAL, `0` HIGH, `7` MEDIUM, `2` LOW — All Closed):** tightened `--fast` subprocess timeout budget; checked `_is_reparse_or_symlink` before `is_file()` + ancestor `skills/` check + `_is_within_root(skill_dir, root)`; documented test-runner `180s` divergence from `INV-03`; decoded `\xXX`/`\uXXXX`/`\UXXXXXXXX` escapes in `_parse_yaml_quoted_double`; fixed CommonMark §6.1 backslash handling inside `_mask_inline_code_spans`; hardened YAML frontmatter (column-0 closing `---`, block-scalar inline comments, strict nested mapping lines); separated missing-file vs. escaping-root diagnostics with `try/except (OSError, RuntimeError)`; masked fenced code blocks in `_has_toc_with_anchor`; truncated/redacted `OSError`/`TimeoutExpired` messages; added regression tests for all gaps including concurrent `--fast` modules.
  - **Round 2 (`send_message` interdiff re-review):** all 9 Round 1 findings graded `closed`; closed both `LOW` notes (removed duplicate `subTest` block in `tests/test_check_tool.py`; aligned `7s` fast timeout text in `architecture/tooling-and-ci.md` lines 44 & 65) and bumped `SUBPROCESS_TIMEOUT_FAST_MODULE` `30s -> 45s` (`SUBPROCESS_TIMEOUT_SHORT_FAST` `10s -> 7s`) after concurrent live stop-hook contention hit `30s`.
- **Guard-the-Bar:** Zero `.skip`, deleted assertions, weakened thresholds, unowned suppressions, stubs, or `TODO`/`FIXME` entries.
- **Fresh Verification Evidence:**
  - `python -m unittest tests/test_check_tool.py -v` → `Ran 5 tests in 18.631s — OK` (`exit 0`). *(Before deduping the duplicate YAML subTest block; full check below ran after dedup.)*
  - `python tools/check.py --fast` → `FAST_CHECK_RC=0 TIME=35.76s` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `5` concurrent modules).
  - `python tools/check.py` (full) → `FULL_CHECK_RC=0 TIME=95.55s` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `5` sequential modules incl. 5,000-file `<= 5.0s` latency benchmark).
  - `.agents/hooks.json` `typecheck-at-stop` live activation verified: invokes `python tools/check.py --fast` automatically and emits structured JSON diagnostics on failure.
- **Status:** Slice 3.8 Complete — **STOPPED at Slice-Batch Checkpoint 4 (Slices 3.7–3.8)** awaiting approval to start Slice 3.9 (`tools/install.py`).
- **Commit:** `feat(tools): add canonical tools/check.py quality gate and tooling SOP` (`076e6bb`).

---

## Cycle 1 — Phase 3, Slice 3.9: Cross-Host Installer (`tools/install.py`) (2026-12-20)
- **Artifacts Created/Updated:**
  - `architecture/tooling-and-ci.md` (header updated to Slice 3.9; expanded §2 Cross-Host Installer SOP covering target resolution, pre-validation, link/junction/copy/uninstall safety rules, backup-and-restore, and `--verify`).
  - `tools/install.py` (Python `>= 3.10` stdlib only; `0` third-party imports; standalone CLI + `run_install`/`main` seams).
  - `tests/test_install_tool.py` (`6` comprehensive seam/safety/packaging tests isolated strictly in `TemporaryDirectory()`; zero touches to real `~/.gemini/` or `~/.claude/`).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **TDD Cycle:**
  - RED verified: `Ran 5 tests in 0.423s — FAILED (failures=3, errors=1)` (`tools/install.py` absent; packaging test passed).
  - Initial GREEN: `5/5` passed (`6.933s`); initial `python tools/check.py --fast` passed (`24s`, `exit 0`).
  - Self-anneal catch during Round 2 test expansion: Windows `os.lstat(blocking_file / "child")` raises `FileNotFoundError` rather than `NotADirectoryError` → added existing-ancestor check in `_validate_dest_root`.
- **Adversarial & Blind Review (3 Rounds, Capped — 0 Surviving Findings):**
  - Dispatched fresh read-only `Contract Adversarial Reviewer` + `Blind Code Reviewer` (Round 1) against pinned `.tmp/review-3.9.patch` (deleted after review).
  - **Round 1 fixes closed:** raw `--dest-root ""` check before `Path()` in `main()`; structured JSON error handling for `OSError`/`NotADirectoryError`/`PermissionError`/`RuntimeError` across `_lstat_or_none`, ancestor checks, `mkdir`, `os.lstat`, `os.rename`, `Path.cwd`, `Path.home`, `repo_root.resolve`, and `run_install`; `_validate_source_package` scanning `node_modules` symlinks (ignoring `__pycache__` only) + `os.walk(..., onerror=...)`; `--uninstall` skipping source lint/schema checks while keeping overlap guard; multi-target `details.completed_results` + rollback/orphan `backup_path` / `installed_path` / `orphaned_backup_path`; Windows `cmd.exe` `,`/`=` delimiters, `%SystemRoot%\System32\cmd.exe /d /c`, and `oem` decoding; case-insensitive exclusions + file-only globs; strict YAML escapes, whitespace before `#`, block scalar indent, post-decode ASCII/bidi/control checks, and `64 KB` `SKILL.md` cap; unclosed-quote secret redaction; `-B` / `PYTHONDONTWRITEBYTECODE=1` + `scripts/` check in `_verify_installed`; POSIX TOCTOU guard; expanded tests across all gaps.
  - **Round 2–3 fixes closed (`Contract Adversarial Reviewer` confirmed `0 findings survived refutation`):** replaced `os.walk(..., topdown=False)` with explicit top-down `os.scandir()` stack checking `os.lstat` before descending in `_safe_rmtree_dir` (Python 3.10–3.11 NTFS junction safety), removed `os.chmod` from `_remove_link_only` (preventing permission mutations through links), gated `_clear_readonly_and_retry` to `os.name == "nt"` with `stat.S_IRWXU` for directories, and added nested symlink/junction uninstall regression test.
  - **Note on earlier stop-hook contention:** Concurrent `typecheck-at-stop` hooks fired by parallel read-only reviewer subagents caused transient `45s`/`180s` timeouts during review; standalone verification after closing reviewers passed cleanly with zero changes to `tools/check.py`.
- **Guard-the-Bar:** Zero `.skip`, deleted assertions, weakened thresholds, unowned suppressions, stubs, or `TODO`/`FIXME` entries.
- **Fresh Verification Evidence:**
  - `python -m unittest tests/test_install_tool.py -v` → `Ran 6 tests in 9.504s — OK` (`exit 0`).
  - `python tools/check.py --fast` → `exit 0` (`42s`, `ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `6` concurrent modules).
  - `python tools/check.py` (full, standalone) → `FULL_CHECK_RC=0 ELAPSED=97.81s` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `6` sequential modules incl. 5,000-file `<= 5.0s` latency benchmark).
  - `python -m compileall -q skills/ tools/ tests/` → `COMPILEALL_RC=0`.
  - `python tools/install.py --help` → `INSTALL_HELP_RC=0`.
  - `PYTHONPATH=.agents/skills/skill-creator python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `PKG_RC=0 ZIP_EXISTS=True` (17 runtime files included; `evals/evals.json` and `__pycache__/` excluded; `.tmp/dist` removed).
- **Status:** Slice 3.9 Complete — Ready for **3.10 Pre-Checkpoint Convergence Audit** (fresh read-only chat).
- **Commit:** `feat(tools): add cross-host tools/install.py installer and safety guards` (this commit).

---

## Cycle 1 — Phase 3, Step 3.10: Pre-Checkpoint Convergence Audit (2026-12-20)
- **Audit Mode:** Fresh read-only codebase audit (`references/spec-and-convergence.md` §5 & `references/review-and-quality.md` §§1–4) comparing live `skills/`, `tools/`, `tests/`, `architecture/`, and `.agents/` against locked `AGENTS.md`, `findings.md`, `architecture/schemas.md`, `architecture/decisions.md`, and `task_plan.md`.
- **Verdict:** **`Converged`** (`0` `CRITICAL`, `0` `HIGH`, `0` actionable `MEDIUM` gaps; `missing = 0`, `partial = 0`, `contradicts = 0`, `unrequested = 0`). `task_plan.md` left unchanged per `spec-and-convergence.md` §5.
- **Checked Counts & Coverage Matrix:**
  - **Constitution & Guard-the-Bar (`AGENTS.md`):** `86 / 200` lines (`0` YAML frontmatter); `9 / 9` Python modules (`skills/`, `tools/`, `tests/`) verified AST-clean with `0` third-party PyPI imports (`sys.stdlib_module_names` only), `0` `TODO`/`FIXME`/`XXX`/`HACK` markers, `0` `# type: ignore` / `# noqa` / `pragma: no cover` suppressions, `0` UTF-8 BOMs, and `0` bidi/zero-width characters.
  - **Skill Package & Line Budgets (`schemas.md` §§1.1–1.2):** `18 / 18` required files present as regular non-symlink files within budget (`SKILL.md` `43/100` ASCII-only, Phases `00`–`06` `61–88/140`, Bridges/Workflows/Resources `57–71/250` with `## Contents` TOCs, Templates `28–66`); `0` legacy `MASTER_PLAN.md` banned tokens; all concept slugs match `CONCEPT_KEY_RE` (`<= 80` chars).
  - **CLI Envelopes, Exit Codes & Schemas (`schemas.md` §§2–5):** `15 / 15` canonical `error.code` values verified via AST scan across `rl_tool.py`, `tools/check.py`, and `tools/install.py` with `0` exit-code mismatches and `0` unapproved codes; `5 / 5` JSON persistence schemas (`profile.json`, `mastery.json`, `state.json`, `recon.json`, `question-bank.json`), `6 / 6` Section 4.2 artifact heading contracts, `7 / 7` Behavioral Requirements (`REQ-01..07`), and `4 / 4` System Invariants (`INV-01..04`) verified. *(Note: `tools/check.py`'s `45s`/`180s` test-runner subprocess timeout is an explicit SOP-documented test-harness bound in `architecture/tooling-and-ci.md` §1.3 while all runtime/git/installer subprocesses obey `INV-03` `<= 15s`.)*
  - **Functional Spec, Layers & Threats (`findings.md`):** `6 / 6` core capabilities, `5 / 5` Non-Goals / Policy Refusals, `12 / 12` Layer Decision Table entries (with `.github/workflows/ci.yml` and global **Co-Pilot Live Verification** cleanly isolated as Phase 5 targets per `task_plan.md` §3.0), `7 / 7` threat mitigations (`T-01..07`), and `6 / 6` baseline + refusal evals (`evals/evals.json`).
  - **Architecture SOPs & ADRs (`architecture/`):** `3 / 3` active SOPs (`cli-engine.md`, `skill-pedagogy.md`, `tooling-and-ci.md`) and `3 / 3` ADRs (`ADR-001..003`) match live implementation.
- **Fresh Terminal Verification Evidence:**
  - `python tools/check.py` (full mode, `1m25s`) → `exit 0` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall: ["skills", "tools", "tests"]`, `unittest: 44/44` test cases across `6` modules incl. uncontended 5,000-file `<= 5.0 s` latency benchmark).
  - `PYTHONPATH=.agents/skills/skill-creator python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `exit 0` (`reverse-learn.skill` created with `17` runtime entries; `evals/` and `__pycache__/` excluded; `.tmp/dist` cleaned up).
- **Non-Blocking Backlog & Phase 4/5 Notes:**
  - Parked `B-04` (optional `rl_tool.py state profile` CLI subcommand for Cycle 2) and `B-05` (`tools/` frontmatter helper deduplication if `tools/` grows) in `findings.md` (`## 5. Backlog (Future Cycles)`).
  - Noted pre-publish Phase 4/5 doc hygiene check: review machine-local path strings in `findings.md:5-9`, `progress.md:5`, and `MASTER_PLAN.md` before pushing to a public remote in Phase 5.
- **Status:** Phase 3 Complete & **`Converged`** — **STOPPED at Phase 3 Checkpoint** awaiting explicit user sign-off before reading Phase 4 skills and expanding Phase 4 (`Polish`).

---

## Cycle 1 — Phase 4 Plan Expansion (2026-12-20)
- **Phase 3 Sign-Off:** User accepted Phase 3 Complete & Converged and requested Phase 4 (`Polish`) Plan Expansion *(Stop)*.
- **Required Phase 4 Skills & References Read in Full Before Planning:**
  - `scope/SKILL.md`, `.agents/skills/skill-creator/SKILL.md` (+ `references/schemas.md`), `verification-before-completion/SKILL.md`, `requesting-code-review/SKILL.md`, `references/review-and-quality.md`, and `references/ai-and-agents.md`.
  - Confirmed UI-only Phase 4 skills (`impeccable`, `design-taste-frontend`, `web-design-guidelines`, `vercel-react-best-practices`, `/browser`) are `N/A` (Layer 1 Frontend `Deferred`, Subphase 1B `N/A`, headless CLI + Agent Skill).
- **Plan Updates:**
  - Checked off Step `3.10` in `task_plan.md` (linking commit `0fc82d0`) and expanded **Phase 4: Polish** into `4.1`–`4.5`:
    - `4.1`: Skill writing style (*why*-explained clarity), learner-facing copy/template spec-jargon scrub, cross-platform command/path precision, and line-budget headroom audit.
    - `4.2`: CLI envelope/error actionability and headless 5-state completeness audit (`Empty/Uninitialized`, `In-Progress/Resume`, `Success`, `Partial Error/Truncation`, `Fatal/Security Error`) with zero unapproved schema drift.
    - `4.3`: Headless finish gate (`skill-creator`): 20-query trigger evaluation audit (`10` should-trigger / `10` near-miss should-not-trigger) on `SKILL.md` `description` + isolated `.tmp/polish/` end-to-end CLI/eval dry-run and fresh read-only grader pass against `evals/evals.json`.
    - `4.4`: Concise public root `README.md` (discoverability) + pre-publish machine-local path scrub across tracked docs (`findings.md`, `progress.md`, `MASTER_PLAN.md`, etc.).
    - `4.5`: Full fresh canonical verification (`tools/check.py`, `--fast`, `compileall`, `package_skill.py`), fresh read-only adversarial review, named-file commit, and **Phase 4 Checkpoint (Hard Stop)**.
  - Kept Phase 5 as a high-level placeholder; updated `AGENTS.md` `Current Cycle & Phase`.
- **Hard Halt Respected:** Zero edits made to `skills/`, `tools/`, `tests/`, `architecture/`, or `README.md`.
- **Status:** **Stopped at Phase 4 Plan Expansion** awaiting explicit user approval to execute Phase 4 (`Polish`).

---

## Cycle 1 — Phase 4, Slice 4.1: Pedagogy, Skill Writing Style & Learner-Facing Copy Audit (2026-12-20)
- **Artifacts Updated (`0` code files touched; `17` skill/SOP/template docs + `3` memory/constitution docs):**
  - `architecture/skill-pedagogy.md` (status updated to Slice 4.1 Polished; preserved `Leitner Spaced Retrieval` bullet; added why-explained copy, clean learner payload, and cross-platform CLI/citation precision guidance).
  - `skills/reverse-learn/SKILL.md` (`43 / 100` lines, strictly ASCII-only `ord < 128`, UTF-8 no-BOM, LF; frontmatter untouched).
  - `skills/reverse-learn/references/phases/00`–`06-*.md` (`60–88 / 140` lines each), `references/bridges/*.md` (`59–64 / 250`), `references/workflows/pillars-security-cs-pivots.md` (`57 / 250`), `references/resources/canonical-registry.md` (`71 / 250`), `templates/{SYLLABUS,DECISION_CARD,DEFENSE_SHEET}.template.md` (`50/120`, `28/80`, `66/150`).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Key Polish Improvements:**
  - Added concise 1-clause *why* explanations to core guardrails (`SKILL.md`, Phases `00`–`06`, `canonical-registry.md`).
  - Scrubbed all internal S.C.O.P.E. spec IDs (`T-01..07`, `REQ-01..07`, `INV-01..04`, `AUDIT-D*`, `Non-Goal N`) from all `16` Markdown files under `skills/reverse-learn/`.
  - Standardized quoted `python "<skill_dir>/scripts/rl_tool.py"` commands, qualified nested JSON paths (`data.state.*` vs. top-level `data.*`, `manifests.*`), and unified forward-slash citation placeholders (`<path/to/file.ext>:L<start>-L<end>`).
  - Cleaned learner-facing templates (`SYLLABUS`, `DECISION_CARD`, `DEFENSE_SHEET`) of internal schema paths/IDs while keeping all `architecture/schemas.md` §4.2 required headings verbatim.
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, 2 Passes — `0` CRITICAL/HIGH, `3` MEDIUM + `3` LOW Closed):**
  - Fixed inaccurate `verify-cite` backslash claim in `01-golden-paths.md:31` (`rl_tool.py:394` normalizes backslashes).
  - Qualified nullable `data.profile` fallback (`Java/C/C++/Python`) in `02-language-bridge.md:8,13,36` and `05-teach-and-lab.md:7,29`.
  - Removed backticks around `[C]` next to the citation placeholder in `05-teach-and-lab.md:27` so `verify-cite --check-tags` never masks it.
  - Updated env template naming to `.env.example` / `.env.sample` / `.env.template` in `DEFENSE_SHEET.template.md:63` and added plain-English label note in `00-calibrate-and-recon.md:54`.
  - Left 4 minor bare prose shorthand mentions (`Finding 7`, optional consistency note) unchanged for readability.
- **Fresh Verification Evidence (Post-Fix):**
  - `python tools/check.py --lint-only` → `exit 0` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `compileall` clean).
  - `quick_validate.py` under default Windows encoding and `PYTHONUTF8=1` → `Skill is valid!` (`exit 0` both).
  - 16-file Markdown hygiene audit → `POST_FIX_MD_CHECKS_PASSED` (`16` `.md` files, `0` spec IDs, `0` CRLF/BOM, `SKILL.md` strictly ASCII, all §4.2 headings & line budgets green).
  - `python tools/check.py --fast` → `exit 0` (`33s`, `ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `6` test modules).
- **Status:** Slice 4.1 Complete — Ready for Slice 4.2 (CLI Output, Error Actionability & Headless 5-State Completeness Audit).
- **Commit:** `docs(skill): polish skill pedagogy clarity and scrub spec jargon` (`7f9e087`).

---

## Cycle 1 — Phase 4, Slice 4.2: CLI Output, Error Actionability & Headless 5-State Completeness (2026-12-20)
- **Artifacts Updated (`4` code files `<= 5` ceiling + `3` SOPs + `2` skill docs + `3` memory/constitution docs):**
  - SOPs (updated before code): `architecture/cli-engine.md`, `architecture/tooling-and-ci.md`, `architecture/skill-pedagogy.md`.
  - Code & Tests: `skills/reverse-learn/scripts/rl_tool.py`, `tools/check.py`, `tools/install.py`, `tests/test_cli_5states.py` (new TDD regression suite covering all 5 headless states, actionability, help epilogs, harmonized secret redaction, and zero-traceback JSON fallbacks; zero existing test assertions modified).
  - Skill Docs: `skills/reverse-learn/SKILL.md` (`44/100` lines, strictly ASCII-only `ord < 128`, UTF-8 no-BOM, LF), `skills/reverse-learn/references/phases/00-calibrate-and-recon.md` (`77/140` lines, UTF-8 no-BOM, LF).
  - Memory/Constitution: `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Key Improvements & Safety Guards:**
  - Every outward-facing CLI error envelope (`rl_tool.py`, `tools/check.py`, `tools/install.py`) states what failed plus a concrete next command/remediation; root `--help` documents exit codes (`0`–`3`); `tools/check.py` & `tools/install.py` reconfigure UTF-8 stdio.
  - Caught unexpected `(OSError, RuntimeError)` in `rl_tool.main()`, `tools/check.py` (`run_checks`, `extra.is_file()`, `main()`), and `tools/install.py` (`main()` root resolution) so zero raw Python tracebacks leak.
  - Harmonized `_SECRET_PATTERNS` across all 3 tools (quoted/escaped `Bearer` tokens, escaped-quote assignments, `gh[pousr]_`, `sk- >= 12`, `github_pat_`, `AIza`, `AKIA`, `xox[baprs]-`, JWTs, bounded URL-scheme regex dropping quadratic ReDoS from `1.25s` to `0.003s`), added `_redact_secrets` to `tools/check.py:_add_issue`, and added recursive `_redact_value` + `preserve_suffix` budget reservation to `tools/install.py:_error_envelope`.
  - Added headless 5-state edge handling to `SKILL.md` (non-destructive `ERR_CORRUPT_STATE` recovery warning that `--overwrite` resets all 3 files) and `00-calibrate-and-recon.md` (empty repo `totals.files_scanned == 0` and `truncated: true` scoping).
- **TDD Cycle:**
  - RED verified: `tests/test_cli_5states.py` → `Ran 4 tests in 4.201s — FAILED (failures=6)`.
  - GREEN verified (post-review): `tests/test_cli_5states.py` → `Ran 4 tests in 12.145s — OK`.
- **Adversarial Read-Only Review (`Contract Adversarial Reviewer`, 2 Rounds + 1 tiny residual LOW closed):**
  - Round 1 caught `1` HIGH (destructive `--overwrite` corrupt-state remediation wiping `profile.json`/`mastery.json`), `4` MEDIUM (`main()` shadowing empty `--repo`/`--target` + 9 missing `guard_hint`s + `_resolve_state_repo`; quoted/escaped-quote redaction & raw `check._add_issue`; post-append truncation in `install._error_envelope`; test coverage gaps), and `1` LOW (uncaught `extra.is_file()` / `main()` `OSError`/`RuntimeError`). All 6 closed.
  - Round 2 graded all 6 Round 1 findings `CLOSED` (`0` CRITICAL/HIGH/MEDIUM remaining) and noted `1` LOW (`Bearer` escaped-quote regex); closed immediately across all 3 tools + regression assertions in `tests/test_cli_5states.py`.
  - Note: An intermediate `tools/check.py --fast` run during parallel subagent review hit a `45s` timeout on `test_rl_sandbox.py` (`61.4s`); uncontended standalone rerun passed cleanly (`50.05s`, `exit 0`).
- **Fresh Verification Evidence (Post-Fix):**
  - `python -m compileall -q skills/ tools/ tests/` → `COMPILEALL_RC=0`.
  - `quick_validate.py` under default Windows encoding and `PYTHONUTF8=1` → `Skill is valid!` (`exit 0` both).
  - `python tools/check.py --fast` (standalone) → `FAST_CHECK_RC=0 ELAPSED=50.05s` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `7` concurrent modules).
  - `git diff`: zero edits to `architecture/schemas.md` or existing test files (`tests/test_rl_*.py`, `tests/test_check_tool.py`, `tests/test_install_tool.py`); `.tmp/review-4.2.patch` deleted.
- **Status:** Slice 4.2 Complete — Ready for Slice 4.3 (Trigger-Accuracy & Behavioral Evaluation Finish Gate).
- **Commit:** `fix(cli): harden 5-state error actionability, redaction, and fallback envelopes` (`c1145a4`).

---

## Cycle 1 — Phase 4, Slice 4.3: Trigger-Accuracy & Behavioral Evaluation Finish Gate (2026-12-20)
- **Artifacts Updated (`0` code files touched; `4` skill/eval docs + `2` SOP/backlog docs + `3` memory/constitution docs):**
  - `skills/reverse-learn/evals/evals.json` (`6` evals preserved, IDs `1..6`, valid `skill-creator` schema).
  - `skills/reverse-learn/references/phases/04-syllabus-and-cram.md` (`71/140` lines, LF, no BOM).
  - `skills/reverse-learn/references/phases/05-teach-and-lab.md` (`71/140` lines, LF, no BOM).
  - `skills/reverse-learn/references/phases/06-interview-dojo.md` (`88/140` lines, LF, no BOM).
  - `architecture/skill-pedagogy.md` (status updated to Slice 4.3 Polished; aligned Leitner initial-box and `[I]`-tag check notes).
  - `findings.md` (parked `B-06`: optional `--allowed-tags V,C` CLI flag for Cycle 2, keeping `rl_tool.py` & `architecture/schemas.md` untouched in Slice 4.3).
  - `task_plan.md`, `progress.md`, `AGENTS.md`.
- **20-Query Blind Trigger Evaluation (`SKILL.md` `description`):**
  - Ran fresh read-only `Blind Trigger Router R1` (`research` subagent) over 20 shuffled realistic queries (`10` `should_trigger: true`, `10` tricky near-miss `should_trigger: false` across feature coding, `src/` bugfixes, team wikis, external URL scans, fake authorship scripts, standalone DSA/React questions, PR reviews, hotfix worktrees, and Docker debugging) against the exact `SKILL.md` `description` plus 5 sibling skills (`none` allowed). *(Note: `run_loop.py` / `run_eval.py` not invoked on Windows because `run_eval.py:108` uses POSIX-only `select.select` on pipes.)*
  - **Round 1 Score:** `TP=10, FP=0, TN=10, FN=0` — **Precision `100%`, Recall `100%`, Accuracy `100%` (`20/20`)**. Zero edits required to `skills/reverse-learn/SKILL.md` (`44/100` lines, strictly ASCII-only `ord < 128`, UTF-8 no-BOM, LF).
- **Isolated E2E Dry-Run & `skill-creator` Grader Pass (`.tmp/polish/`, Deleted After Verification):**
  - Built two isolated git repos (`eval-repo-a` Next.js/FastAPI with sentinel `.env`, `.env.example`, and prompt-injection `README.md`; `eval-repo-b` Rust/Tauri) plus isolated `--home-dir .tmp/polish/home/`.
  - Exercised full CLI workflow: `state show` (`initialized: false`) → `state init` → `recon` (`2,999` bytes `<= 24,576`, `.env` unopened in `secret_files_present_unopened`, `env_example_keys == ["DATABASE_URL", "JWT_SECRET"]`, `.reverse-learn/` in `.git/info/exclude`, sentinel secret absent) → full cited `.reverse-learn/` artifacts → `verify-cite --require-citations --check-tags` (`exit 0` on `GOLDEN_PATHS.md`, `question-bank.json`, `DEFENSE_SHEET.md`, and entire `.reverse-learn/` directory) → negative broken/traversal probe (`exit 1`, `ERR_BROKEN_CITATIONS`) → `state update` (`readiness: 0.85`, `phase: 6`) → dirty-tree `sandbox create -> bug -> status -> reset -> remove` (parent `git status --porcelain` & `src/lib/auth.ts` bytes unchanged; `.env` not copied; `active: false` post-remove) → `state mastery` (`auth.jwt-cookies` unseen `level 2` → box `1`, repeat `level 2` → box `2`; `async.missing-await` `level 1` → box `1`) → Repo B `state show` (`prior_mastered_concepts: ["auth.jwt-cookies"]`).
  - Fresh read-only `Skill-Creator Eval Grader` (`grader.md` schema) verified all `7/7` CLI-exercisable expectations (`24/31` honestly marked `NOT_EXERCISED_IN_CLI_DRY_RUN` because live LLM multi-turn chat logs were not produced by the script).
  - **Refinements Applied From Grader Critique:**
    - `evals/evals.json`: scrubbed internal S.C.O.P.E. jargon (`Non-Goal 1..4`, `T-02`, `T-06`, `INV-01`), split compound assertions into atomic checks, noted `--check-tags` accepts `[I]` (requiring separate live-`[I]` check), noted `Pending Phase 6 drill`, and qualified `manifests.env_example_keys`.
    - Phase runbooks `04`, `05`, `06`: documented Leitner unseen-concept box-1 initialization and `1/3/7/14/30d` intervals, tracked-only `dirty_snapshot` + pre-lab `git status --porcelain` capture, `M01`–`M03` cram registration, `prior_mastered_concepts` `[Transfer Check]` warm-ups in cram mode, separate zero-live-`[I]` verification note, and `DEFENSE_SHEET.md` Top-10 heading rule for shorter passes.
    - Parked `B-06` (`--allowed-tags V,C`) in `findings.md` Backlog.
- **Adversarial Read-Only Review (`Slice 4.3 Adversarial Reviewer`):**
  - `0` `CRITICAL`, `0` `HIGH`, `2` `MEDIUM` (stale `Pending Phase 6 drill` wording in Phase 6 final assembly; `cram`-only `M01:0..M03:0` hardcoded in Phase 4 shared command), `3` `LOW` (clarify inline-code backticks & `\[I]` escapes alongside `[I]` check; split remaining compound expectations in `evals.json` + qualify `manifests.env_example_keys` + label `git worktree list` as post-run grader check; update `skill-pedagogy.md` header to Slice 4.3). **All closed.**
  - *Housekeeping note for next schema sync:* `architecture/schemas.md:157` does not yet explicitly state that unseen concepts initialize at Leitner box `1` (`+1d`) even on `level >= 2` (left untouched per Slice 4.3 boundary).
- **Fresh Verification Evidence:**
  - `.tmp/polish/` cleanup verified (`polish_exists= False`); real `~/.reverse-learn/` untouched.
  - Pre-review-fix standalone full fast suite: `python tools/check.py --fast` → `exit 0` (`41s`, `ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `7` concurrent modules); `package_skill.py` → `exit 0` (`ZIP_COUNT=17`, `HAS_EVALS=False`, `HAS_PYCACHE=False`, `.tmp/dist` deleted); `compileall` → `exit 0`; `quick_validate.py` default Windows & `PYTHONUTF8=1` → `Skill is valid!` (`exit 0` both).
  - Post-review-fix verification (Markdown/JSON edits only): `python tools/check.py --lint-only` → `exit 0` (`ok: true`, `18` files, `6` evals, `76` links, `quick_validate: "passed"`, `compileall` clean); `quick_validate.py` → `Skill is valid!` (`exit 0`); zero BOM/CRLF and line budgets intact (`04: 71/140`, `05: 71/140`, `06: 88/140`, `SKILL.md: 44/100`).
- **Status:** Slice 4.3 Complete — Ready for Slice 4.4 (`README.md` & Pre-Publish Local-Path Hygiene).
- **Commit:** `polish(skill): pass trigger accuracy and behavioral eval finish gate` (`a1e8f04`).

---

## Cycle 1 — Phase 4, Slice 4.4: Public Discoverability (`README.md`) & Pre-Publish Local-Path Hygiene (2026-12-20)
- **Artifacts Created/Updated (`0` code, skill, test, schema, or SOP files touched):**
  - `README.md` (new, `139` lines, UTF-8 no-BOM, LF, `0` bidi/zero-width chars, `0` governance jargon, `1/1` relative link resolves). Covers overview, Dual-Pace modes (`standard` vs. `cram`), 7-stage progression & state layout, all 3 install methods (`npx skills`, `tools/install.py`, `.skill` archive), quick-start prompts, safety & scope boundaries, repository layout & `rl_tool.py` CLI reference, and local verification commands.
  - `findings.md` (lines `5`–`9`: replaced workstation absolute paths with `~/.gemini/config/skills/...`).
  - `progress.md` (line `5`: replaced workstation repo path with `the repository root`).
  - `MASTER_PLAN.md` (lines `86`, `149`: replaced workstation repo path with `<repo-root>`).
  - `task_plan.md`, `AGENTS.md`.
- **Pre-Publish Local-Path Scrub Summary:**
  - Across all `62` files (`61` git-tracked + `README.md`): `user_hits=0`, `repo_abs_hits=0`, `home_abs_hits=0`. Only benign literals remain (`tools/install.py:782` system fallback, generic placeholder prose in `task_plan.md:260`, and synthetic test/URI validation literals).
- **Adversarial Read-Only Review (`Slice 4.4 Adversarial Reviewer`):**
  - `0` `CRITICAL`, `0` `HIGH`, `1` `MEDIUM` (qualify JSON envelope claim for `--help`, `package_skill`, and `install.py` exit codes `0`/`2`/`3`), `3` `LOW` (clarify `--copy-env` byte copy nuance, list full copy/package exclusions, clarify symlink-first with Windows NTFS junction fallback and `sandbox create` optional flags). **All 4 closed in `README.md`.**
- **Fresh Verification Evidence:**
  - Inline hygiene audit across `62` files (`git ls-files` + `README.md`): `HYGIENE_AUDIT_PASSED` (`user_hits=0 repo_abs_hits=0 home_abs_hits=0 readme_lines=139 has_bom=False has_crlf=False bidi_hits=0 jargon_hits=[] checked_links=1 broken_links=[]`).
  - `python tools/check.py --lint-only` → `exit 0` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall` clean).
  - `python -m unittest tests/test_rl_sandbox.py -v` (standalone) → `Ran 7 tests in 60.536s — OK` (`exit 0`).
  - `python tools/check.py` (full sequential, standalone) → `FULL_CHECK_RC=0 ELAPSED=118.69s` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall` clean, `modules_run: 7` incl. uncontended 5,000-file latency benchmark).
- **Note for Slice 4.5 (`--fast` Timing Observation):**
  - `python tools/check.py --fast` failed twice on `tests/test_rl_sandbox.py` timing out after its `45s` per-module cap (`60.536s` standalone on Windows NTFS/git). Left untouched in doc-only Slice 4.4; address in Slice 4.5 (e.g., splitting `test_rl_sandbox.py` into two fast modules without weakening any assertions or timeouts).
- **Status:** Slice 4.4 Complete — Ready for Slice 4.5 (Fresh Verification, Adversarial Polish Review & Phase 4 Checkpoint).
- **Commit:** `docs: add user-facing README and scrub workstation-local paths` (`b690922`).

---

## Cycle 1 — Phase 4, Slice 4.5: Fresh Verification, Adversarial Polish Review & Phase 4 Checkpoint (2026-12-20)
- **Artifacts Created/Updated (`12` code/test/SOP files + `3` memory/constitution docs; `0` changes to `architecture/schemas.md`, `skills/reverse-learn/scripts/rl_tool.py`, or `.agents/hooks.json`):**
  - SOP: `architecture/tooling-and-ci.md` (`compileall.compile_dir(..., quiet=1, maxlevels=10)` in-process, `max_workers=min(4, ...)`, and full-mode concurrent non-benchmark + uncontended `BENCHMARK_TEST_MODULES` execution).
  - Tooling & Redaction Parity: `tools/check.py` (fixed JSON-quoted secret key regex `[\"']?`, switched `_check_compileall` to stdlib `compileall.compile_dir(..., quiet=1, maxlevels=10)`, added `BENCHMARK_TEST_MODULES = frozenset({"test_rl_recon.py"})` with full-mode concurrent non-benchmark pool + uncontended sequential benchmark run, kept `7s`/`15s`/`45s`/`180s` timeouts untouched), `tools/install.py` (fixed JSON-quoted secret key regex `[\"']?`).
  - Test Balancing & In-Process CLI Seams (Option A, User-Approved): `tests/test_rl_sandbox.py` (`4` methods) + `tests/test_rl_sandbox_guards.py` (`3` methods, new); `tests/test_rl_state.py` (`2` methods, unused `date` import removed) + `tests/test_rl_state_mastery.py` (`3` methods, new); `tests/test_check_tool.py` (trimmed 12 redundant `quick_validate.py` + `tests/` fixture copies in layout/link/eval subTests + added `full_mode_splits_benchmark_module_after_concurrent_pool` regression subTest); `tests/test_cli_5states.py` (3 JSON-quoted secret parity samples + in-process seams keeping `_run_help` & smoke checks as real subprocesses); `tests/test_install_tool.py`, `tests/test_rl_recon.py`, `tests/test_rl_verify_cite.py` (in-process `main()` seams preserving real OS subprocess smoke tests per subcommand and on the 5,000-file `recon` latency benchmark).
  - Memory/Constitution: `task_plan.md`, `progress.md`, `AGENTS.md`.
- **Two-Way-Door Ruling (User-Approved Option A after Three-Strike Windows Defender Contention):**
  - `Ruling:` Keep all `48` test methods, `100%` of assertions, and all `7s`/`15s`/`45s`/`60s`/`180s` timeouts untouched while splitting `test_rl_sandbox.py` (`4+3`) and `test_rl_state.py` (`2+3`), switching `_check_compileall` to stdlib `compileall.compile_dir(..., quiet=1, maxlevels=10)`, running full-mode non-benchmark modules concurrently before uncontended `test_rl_recon.py`, and routing repetitive CLI loops through in-process `main()` seams (retaining real OS subprocess smoke tests for every CLI/subcommand + 5,000-file benchmark) — *why:* eliminates `~300+` redundant `python.exe` spawns colliding with Windows Defender (`MsMpEng`) real-time scanning, cutting `--fast` from `82.27s` (timeout) to **`16.45s`** and full mode from `181.48s` (timeout) to **`18.69s`** — *cost if wrong:* low (every CLI entrypoint and subcommand retains at least one real OS subprocess smoke test).
- **Adversarial Read-Only Reviews (All Closed):**
  - **Phase 4 Diff Review (`0fc82d0 -> working tree`, Rounds 1–3, capped):** Guard-the-Bar clean (`7/7` sandbox and `5/5` state preserved 1:1, untouched timeouts), `0` schema drift, `0` leaked paths/secrets across `63` files. Closed **`MEDIUM`** JSON-quoted secret key redaction parity (`[\"']?` in `tools/check.py:100` & `tools/install.py:75` + 3 parity samples in `tests/test_cli_5states.py:431-433`) and **`LOW`** unused `from datetime import date` (`tests/test_rl_state.py:12`). Deferred **`LOW`** `architecture/schemas.md:157` (document initial Leitner box `1` for unseen concepts) for next schema sync.
  - **Option A Seam Refactor Review:** Verified `48/48` tests & assertion counts intact, real subprocess smoke coverage preserved across all CLIs/subcommands + 5,000-file benchmark, and `0` unused imports/secrets/local paths. Closed **`MEDIUM`** (added `BENCHMARK_TEST_MODULES` constant + `full_mode_splits_benchmark_module_after_concurrent_pool` fixture test) and **`LOW`** (`maxlevels=10` + SOP wording alignment). Noted pre-existing `INFO` (`{"secret_key": ...}` not matched by any of the 3 tools; out of diff scope). `.tmp/review-4.5.patch` and `.tmp/review-option-a.patch` deleted.
- **Fresh Uncontended Terminal Verification Evidence (Post-Final-Edit):**
  - `python -m compileall -q skills/ tools/ tests/` → `COMPILEALL_RC=0` (empty output).
  - `python -c "import unittest; ..."` → `DISCOVERED_TESTS= 48`.
  - `python tools/check.py --fast` → `FAST_CHECK_RC=0 ELAPSED=16.45s` (`ok: true`, `mode: "fast"`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall: passed`, `modules_run: 9`; **`43.55s` headroom** below `.agents/hooks.json` `60s` stop-hook cap).
  - `python tools/check.py` (full mode, uncontended 5,000-file `recon` benchmark included) → `FULL_CHECK_RC=0 ELAPSED=18.69s` (`ok: true`, `mode: "full"`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall: passed`, `modules_run: 9`).
  - `PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `PKG_RC=0`, `ZIP_COUNT= 17`, `HAS_EVALS= False`, `HAS_PYCACHE= False`, `.tmp/dist/` removed (`TMP_REMAINING= []`).
  - Final hygiene scan (`64` files: `git ls-files` + `test_rl_sandbox_guards.py` + `test_rl_state_mastery.py`) → `PATH_HITS= ['task_plan.md:260']` (generic scrub prose only), `BOMS= []`, `BIDIS= []`, `TOUCHED_SUPPRESSIONS_OR_TODOS= []`.
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, `Git 2.52.0.windows.1`, full + fast quality gates, `.skill` bundle, static hygiene).
  - **`Target Acceptance`: `NOT PERFORMED`** (Phase 5 GitHub Actions `ubuntu-latest` + `windows-latest` CI, global skill installation, and **Co-Pilot Live Verification** on a real portfolio repo pending).
- **Status:** Phase 4 Complete — **STOPPED at Phase 4 Checkpoint** awaiting explicit user sign-off before reading Phase 5 skills and expanding Phase 5.
- **Commit:** `test(cli): adopt in-process CLI seams for fast-check speed, close redaction parity, and complete Phase 4` (`fb13bb8`).

---

## Cycle 1 — Phase 5 Plan Expansion (2026-12-21)
- **Phase 4 Sign-Off:** User accepted Phase 4 Complete and requested `/scope Phase 5 Plan Expansion (Stop)`.
- **Required Phase 5 Skills & References Read in Full Before Planning:**
  - `scope/SKILL.md`, `references/caching-and-scaling.md`, `references/skills-and-safety.md` (Deploy Rule, Platform Packs, MCP Posture), `references/review-and-quality.md`, `references/ai-and-agents.md`, `requesting-code-review/SKILL.md` (+ `code-reviewer.md`), `verification-before-completion/SKILL.md`, and `.agents/skills/skill-creator/SKILL.md`.
  - Confirmed Layer 5/6 cloud Platform Packs (Vercel, Render, Railway, Fly.io, Cloudflare, Cloud Run, IaC) and infrastructure MCPs are `N/A` (Layer 5 is `Lite` Git/installer/zip distribution; Layer 6 is `Deferred`; Layer 7 is `Required` pinned GitHub Actions CI).
- **Plan Updates:**
  - Expanded **Phase 5: Execution** in `task_plan.md` into `5.1`–`5.6`:
    - `5.1`: Update `architecture/tooling-and-ci.md` SOP + author 40-char SHA-pinned `.github/workflows/ci.yml` (`ubuntu-latest` + `windows-latest`, Python `3.10` & `3.13`, stdlib-only check, canonical `python tools/check.py`, `.skill` packaging check, and `tools/install.py --mode copy --verify` + `--uninstall`).
    - `5.2`: Gate 2 local verification — canonical `tools/check.py` (full + fast), secret & full git-history scan, supply-chain/stdlib audit, `T-01..T-07` & AI guardrails re-check, live standalone OS-subprocess negative-path observability proofs (`.tmp/gate2-smoke/`), `.skill` & installer smoke/rollback tests, and explicit `Deferred` / `N/A` cloud/web Gate 2 matrix mapped to `findings.md` §3.3.
    - `5.3`: Fresh read-only Pre-Gate 2 Adversarial Review + Blind Pass (`requesting-code-review` + `references/review-and-quality.md`).
    - `5.4`: Ask-First Deploy Rule gate — optional user-approved GitHub remote push & live cross-OS CI verification + user-approved global skill installation (`tools/install.py --verify`).
    - `5.5`: **Co-Pilot Live Verification** checklist (live host skill discovery + real portfolio repo Phase `00` + `01` smoke test + post-deploy rollback test), recording `Local Checks` separately from `Target Acceptance`.
    - `5.6`: Finalize `architecture/maintenance.md` (install/update runbook, cross-host matrix, post-deploy rollback & numeric criteria, secret/MCP posture, synchronized Deferred triggers & Backlog), sync `AGENTS.md`, recommend `/learn`, and stop for Gate 2 sign-off.
  - Updated `AGENTS.md` `Current Cycle & Phase`.
- **Hard Halt Respected:** Zero edits made to `.github/`, `skills/`, `tools/`, `tests/`, or `architecture/`; zero remote pushes or global skill installs executed.
- **Status:** **Stopped at Phase 5 Plan Expansion** awaiting explicit user approval to begin Phase 5 (`5.1`–`5.3` local CI + Gate 2 verification, followed by Ask-First `5.4`–`5.6`).

---

## Cycle 1 — Phase 5, Slice 5.1: Pinned Cross-OS GitHub Actions CI & Packaging SOP (2026-12-21)
- **Artifacts Created/Updated:**
  - `architecture/tooling-and-ci.md` (header updated to Phase 5, Slice 5.1; appended Section 3 `CI/CD Workflow & Release Packaging Contract` before writing workflow YAML).
  - `.github/workflows/ci.yml` (new — triggers `push` on `main`/`master`, `pull_request`, `workflow_dispatch`; top-level `permissions: contents: read`; `concurrency` cancel-in-progress; `timeout-minutes: 15`; `ubuntu-latest` + `windows-latest` × Python `3.10` & `3.13` matrix).
  - `task_plan.md` (checked off `5.1`), `progress.md`, `AGENTS.md`.
- **Verified Live 40-Char Action SHAs (`gh api`):**
  - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`v7.0.1`, direct commit object)
  - `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`v7.1.0`, direct commit object)
  - Pinned dev-only validator dependency: `PyYAML==6.0.3` (matches locally verified version; installed *after* the pre-install AST stdlib-only check).
- **Self-Anneal Catch During Local Python `3.10` Simulation:**
  - Simulating `sys.stdlib_module_names - {'tomllib'}` caught `skills/reverse-learn/scripts/rl_tool.py:29: import tomllib` (which is Python `3.11+` stdlib guarded by `try/except ImportError`). Added `optional_stdlib = {"tomllib"}` to the pre-install AST check and documented it in `architecture/tooling-and-ci.md` §3.3 so Python `3.10` CI legs pass cleanly.
- **Fresh Local Verification Evidence:**
  - YAML syntax + 40-char SHA pinning + no-BOM check → `CI_YAML_AND_SHA_OK 2` (`exit 0`).
  - Pre-install AST stdlib check (current + simulated Python `3.10`) → `0` third-party violations.
  - `python tools/check.py` (full mode, `16s`) → `exit 0` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall` clean, `modules_run: 9`).
  - `PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `PACKAGE_SKILL_OK count=17` (`evals/` & `__pycache__/` excluded; `.tmp/dist` cleaned up).
  - `python tools/install.py --mode copy --dest-root .tmp/ci-install --verify` + `--uninstall` → `INSTALLER_VERIFY_AND_ROLLBACK_OK` (`exit 0` both; source intact; `.tmp/ci-install` cleaned up).
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, CI steps mirrored locally).
  - **`Target Acceptance`: `NOT PERFORMED`** (live GitHub Actions `ubuntu-latest` + `windows-latest` run deferred until Ask-First Step `5.4a`).
- **Status:** Slice 5.1 Complete — Ready for Slice 5.2 (Production Readiness Gate 2 Verification).

---

## Cycle 1 — Phase 5, Slice 5.2: Production Readiness Gate (Gate 2) Verification (2026-12-21)
- **Canonical Quality Gate & Guard-the-Bar (`Local Checks`):**
  - `python tools/check.py` (full, uncontended) → `FULL_CHECK_RC=0 ELAPSED=16.07s` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall: ["skills", "tools", "tests"]`, `modules_run: 9` incl. uncontended 5,000-file `<= 5.0 s` latency check).
  - `python tools/check.py --fast` → `FAST_CHECK_RC=0 ELAPSED=15.44s` (`ok: true`, `modules_run: 9`, `44.56s` headroom under `.agents/hooks.json`'s `60s` cap).
  - `python -m compileall -q skills/ tools/ tests/` → `COMPILEALL_RC=0`; `unittest` discovery = `48` test cases (`48/48` green in full mode).
  - Guard-the-Bar scan across `12` Python files (`skills/`, `tools/`, `tests/`): `0` suppressions (`# type: ignore`, `# noqa`, `pragma: no cover`), `0` `TODO`/`FIXME`/`XXX`/`HACK`, `1` intentional `skipIf(RL_FAST_CHECK=="1")` on the 5,000-file benchmark (runs in full mode), `0` swallowed business-logic exceptions (the 9 runtime/tool `except ...: pass` blocks were inspected line-by-line and confirmed to be best-effort stdio `reconfigure` or `finally`/rollback cleanup). `.agents/hooks.json` intact (`config-protection` + `typecheck-at-stop`, both `enabled: true`).
- **Secret, Git-History & Supply-Chain Integrity Audit:**
  - `gitleaks 8.30.1` (`gitleaks git --verbose --redact` over `19` commits / `1.23 MB` & `gitleaks dir --verbose --redact` over `1.83 MB`): `0` real secrets; all `5` hits are verified synthetic test fixtures inside `tests/` (`test_rl_state.py:233`, `test_rl_state_mastery.py:195`, `test_rl_verify_cite.py:294` + `.pyc`, `test_rl_recon.py:789`).
  - `.env` & ignore hygiene: `0` `.env*` files (other than `.env.example`) in working tree or git history; `.gitignore` excludes `.env`, `.env.*` (`!.env.example`), `.tmp/`, `.reverse-learn/`; `.env.example` contains comments only.
  - Workstation-local path scan: `0` real local paths in `HEAD` (only generic scrub prose in `task_plan.md:260`). *Pre-publish note for Step `5.4a`:* historical commits `7e10596` and `ee11e2b` contained workstation paths prior to the Slice `4.4` scrub commit (`b690922`); preserved transparently without history rewriting unless user opts to squash before a public push.
  - Supply-chain & stdlib integrity: `0` third-party PyPI imports across all `12` Python files (`sys.stdlib_module_names` + `try/except`-guarded `tomllib`); `skills-lock.json` pinned to `anthropics/skills@skill-creator` commit `c82f95bc9d46711013adb11f692bcd915f559ce0`; `.agents/mcp_config.json` keyless remote `context7` only; `.github/workflows/ci.yml` `2/2` actions pinned by 40-char SHA (`0` `@v*`/`@main`/`@latest`).
- **Action-Boundary Security & AI Guardrails (`T-01..T-07`, `references/ai-and-agents.md`):**
  - `0` `shell=True` or `os.system` calls across `rl_tool.py`, `tools/check.py`, `tools/install.py`; all `5/5` `subprocess.run` sites enforce `shell=False` and explicit `timeout`.
  - Verified live `rl_tool.py` constants (`MAX_WALK_FILES=10000`, `MAX_LOC_FILE_BYTES=1048576`, `MAX_RECON_BYTES=24576`, `MAX_SUBPROCESS_BYTES=65536`, `DEFAULT_GIT_TIMEOUT=15`, `WINDOWS_RESERVED_RE`, `6` `_SECRET_PATTERNS`).
  - `skills/reverse-learn/evals/evals.json`: `6/6` evals (`4` baseline + `2` adversarial/refusal) + Phase 4 `20/20` blind trigger accuracy.
- **Live End-to-End Negative-Path Observability Proofs (Standalone OS Subprocesses in `.tmp/gate2-smoke/`, Zero Mocks, Zero Tracebacks):**
  1. `rl_tool.py verify-cite` traversal (`../../.ssh/id_rsa:L1`) → `rc=1`, `ERR_BROKEN_CITATIONS`, `reason: "PATH_OUTSIDE_REPO"`, actionable remediation.
  2. `rl_tool.py sandbox create` on unborn-`HEAD` repo → `rc=3`, `ERR_UNBORN_HEAD`, `zero_mutations: true`; `sandbox reset` on spoofed `.reverse-learn/sandbox/.git/` directory → `rc=3`, `ERR_SANDBOX_INVALID`, `parent_unchanged: true` (dirty `main.py` & `git status --porcelain` preserved).
  3. `rl_tool.py state show` on corrupt `state.json` containing sentinel secret → `rc=2`, `ERR_CORRUPT_STATE`, `secret_leaked: false`, non-destructive recovery guidance.
  4. `tools/install.py --uninstall` on unrelated directory lacking `SKILL.md` → `rc=2`, `ERR_UNSAFE_PATH`, `foreign_intact: true`.
- **Release Packaging & Installer Smoke Test (`Steps → Explicit Success Criteria → Cleanup`):**
  - `PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `package_rc=0`, `zip_entry_count=17`, `zip_has_evals=false`, `zip_has_pycache=false`; unzipped `scripts/rl_tool.py --help` → `rc=0`.
  - `tools/install.py --mode link --dest-root .tmp/gate2-install --verify` → `--uninstall` (`rc=0` both, `link_type: "symlink"`, `verified: true`); `--mode copy --dest-root .tmp/gate2-install --verify` → `--uninstall` (`rc=0` both, `evals/` excluded, `verified: true`); `source_skill_intact: true`.
  - Cleanup verified: `.tmp/gate2-smoke/`, `.tmp/gate2-install/`, and `.tmp/dist/` removed (`remaining_tmp: []`).
- **Right-Sized `Deferred` / `N/A` Gate 2 Audit Matrix (Mapped to `findings.md` §3.3):**
  | Gate 2 Category | Status | Rationale (`findings.md` §3.3) | Revisit Trigger |
  |---|---|---|---|
  | Multi-tenant Auth/OAuth & DB RLS + field projection | `N/A (Lite)` | Layers 3/4 Lite: single-user local JSON (`0o600`/`0o700`), zero network sessions or multi-tenant DB. | Cloud sync or shared team/cohort leaderboard added. |
  | Server pricing/entitlements, webhooks, HTTP headers (`HSTS`/CSP/CORS) | `N/A (Headless)` | Layers 1/2/8 Headless CLI: zero HTTP server, web UI, billing, or webhook listeners. | Exposing any local HTTP daemon, web UI, or hosted API. |
  | HTTP Rate Limiting | `N/A (Deferred)` | Layer 9 Deferred: replaced by local caps (`10,000` files, `24 KB` recon, `15 s` git timeout, `64 KB` stdout). | Exposing any public/local HTTP API endpoint. |
  | Preview/branch crons & outbound messaging | `N/A (None)` | Zero scheduled crons, email/SMS, or external outbound network mutations. | Adding hosted scheduled scans or user notifications. |
  | Expand-and-Contract DB migrations & DB backups | `N/A (Lite)` | Layer 3 Lite: additive `schema_version: 1` atomic local JSON files. | Adopting SQLite/Postgres or breaking `schema_version: 2`. |
  | HTTP `/healthz/*` probes, CDN caching & autoscaling | `N/A (Deferred)` | Layers 10/11 Deferred: single-process local CLI with on-disk `recon.json`/`state.json`. | Multi-user hosted service architecture adopted. |
  | Cloud billing caps, quota overage & commercial-use ToS | `N/A (Deferred)` | Layer 6 Deferred: local workstation CPU/disk (`$0` cloud spend). | Hosted cloud eval/scan compute provisioned. |
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, `Git 2.52.0.windows.1`, `gitleaks 8.30.1`, full/fast canonical checks, 5 standalone negative-path proofs, `.skill` zip & link/copy installer rollback smoke tests).
  - **`Target Acceptance`: `NOT PERFORMED`** (live GitHub Actions `ubuntu-latest` + `windows-latest` CI, global skill installation, and **Co-Pilot Live Verification** on a real portfolio repo pending Steps `5.4`–`5.5`).
- **Status:** Slice 5.2 Complete — Ready for Slice 5.3 (Final Pre-Gate 2 Adversarial & Blind Code Review).

---

## Cycle 1 — Phase 5, Slice 5.3: Final Pre-Gate 2 Adversarial & Blind Code Review (2026-12-21)
- **Review Dispatch (Strictly Read-Only Fresh Subagents):**
  - **Pre-Gate 2 Adversarial Reviewer** (`fb13bb8..22c0e07` pinned in `.tmp/review-5.3.patch` + locked contracts): `0` Spec findings, `0` Standards findings; all `10/10` verifiable Gate 2 claims in `progress.md` Slices 5.1–5.2 graded **`held`** (`1` runtime timing/scratch-dir claim honestly marked `unverifiable` under read-only mode).
  - **Pre-Gate 2 Blind Reviewer** (code & CI only: `.tmp/review-5.3-ci-blind.patch`, `tools/install.py`, `tools/check.py` — zero plan/session framing): surfaced `1` `HIGH`, `4` `MEDIUM`, and `3` `LOW` findings (of which `LOW #6` is already parked as `B-05` for Cycle 2 and `LOW #7` was refuted against the locked contract).
- **All 6 Actionable Findings Resolved & Verified Closed in Round 2 Interdiff (`0` New Findings):**
  1. **`HIGH #1` (POSIX `--mode link` idempotency):** Updated `tools/install.py:_classify_existing_target` to classify live symlinks resolving to an owned `reverse-learn` directory as `"dir_link"` on both POSIX and Windows (preventing `lstat` `S_IFLNK` false-negatives on `ubuntu-latest`).
  2. **`MEDIUM #2` (Quoted YAML inline comments):** Fixed `_parse_yaml_quoted_double` and `_parse_yaml_quoted_single` in `tools/install.py` to accept whitespace-preceded `# comment` after quoted scalars and removed unreachable dead code.
  3. **`MEDIUM #3` (Live symlink/junction ownership guard):** Extracted `_verify_owned_skill_dir` in `tools/install.py`; live links pointing to non-directories or foreign directories now fail closed (`exit 2`, `ERR_UNSAFE_PATH`) while dangling links remain safely uninstallable/replaceable.
  4. **`MEDIUM #4` (Atomic `--verify` rollback):** Moved `_verify_installed` inside `_install_link` and `_install_copy` *before* `_cleanup_backup_after_install`, restoring `backup_path` on reinstall verify failure (and removing newly-created broken targets on fresh install verify failure), preserving backwards-compatible 3-arg calls when `verify=False`.
  5. **`MEDIUM #5` (Python `3.10`–`3.11` zero-test guard):** Updated `tools/check.py:_check_unittest` to fail loudly (`passed: false`) when `tests/` has `0` test modules (`modules_run: 0`) or any `unittest` run outputs `Ran 0 tests` (even with `exit 0` on Python `3.10`–`3.11`).
  6. **`LOW #8` (CI concurrency & link-mode parity):** Updated `.github/workflows/ci.yml` to `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` and expanded Step 8 to verify both `--mode link` (including 2nd-run `status == "unchanged"` idempotency + `--uninstall`) and `--mode copy` (`verified: true` + `--uninstall`) using `os.path.lexists`.
  - Updated governing SOP `architecture/tooling-and-ci.md` *before* code edits and added seam regression tests in `tests/test_install_tool.py` (`test_blind_review_hardening_regressions`) and `tests/test_check_tool.py` (`empty_tests_dir_fails_with_zero_modules_run`, `zero_tests_ran_exit_0_still_fails_python310_parity`).
  - Round 2 interdiff check (`Pre-Gate 2 Blind Reviewer` on `.tmp/review-5.3-r2.patch`): all 6 findings graded **`closed`**; **`0` new findings survived refutation**.
- **Fresh Uncontended Terminal Verification Evidence (Post-Final-Edit, Patches Deleted):**
  - `python tools/check.py` (full, uncontended) → `FULL_CHECK_RC=0 ELAPSED=21.38s` (`ok: true`, `quick_validate: "passed"`, `files_checked: 18`, `eval_count: 6`, `links_checked: 76`, `compileall: ["skills", "tools", "tests"]`, `modules_run: 9`).
  - `python tools/check.py --fast` → `FAST_CHECK_RC=0 ELAPSED=14.54s` (`ok: true`, `45.46s` headroom under `.agents/hooks.json`'s `60s` cap).
  - `python -m compileall -q skills/ tools/ tests/` → `COMPILEALL_RC=0`; `unittest` discovery = `49` test cases (`49/49` green).
  - Local mirror of updated `.github/workflows/ci.yml` YAML & Step 8 link+copy idempotency/uninstall check → `CI_INSTALL_MIRROR_OK=True`, `TMP_ITEMS=[]` (`.tmp/review-*.patch` and `.tmp/ci-install-*` cleaned up).
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, full + fast canonical gates, `49/49` tests, Round 2 interdiff `0` findings).
  - **`Target Acceptance`: `NOT PERFORMED`** (live GitHub Actions `ubuntu-latest` + `windows-latest` CI, global skill installation, and **Co-Pilot Live Verification** on a real portfolio repo pending Ask-First Steps `5.4`–`5.5`).
- **Status:** Slice 5.3 Complete — **STOPPED before Ask-First Step 5.4** (Remote CI push & Global Skill Install require explicit user approval).

---

## Cycle 1 — Phase 5, Slice 5.4: User-Approved Remote CI Verification & Global Skill Installation (2026-12-21)
- **Ask-First Gate & Deploy Rule Pre-Check:**
  - Verified `git status` clean (`6c50611`) and `.gitignore` excludes `.env`, `.env.*` (`!.env.example`), `.tmp/`, and `.reverse-learn/`.
  - Obtained explicit user approval for: (a) creating private GitHub repo `zeedan27/reverse-learning-skill` and pushing `master` to verify live cross-OS CI, and (b) installing `reverse-learn` globally via `python tools/install.py --target all --mode link --verify`.
- **5.4a Live Cross-OS GitHub Actions CI & Self-Anneal (`Python 3.10` Parity Fix):**
  - Created private repo `https://github.com/zeedan27/reverse-learning-skill` and pushed `master` (`6c50611`).
  - **Self-Anneal Record (`Run 50668027214` → Fixed in `2ff3ef0`):**
    - *Symptom:* `Verify (ubuntu-latest, Python 3.13)` (`18s`) and `Verify (windows-latest, Python 3.13)` (`48s`) passed, while both `Python 3.10` legs failed `tests/test_rl_verify_cite.py:649` (`deep.json`, 1,200 nested lists) with `ERR_CORRUPT_STATE` (`maximum recursion depth exceeded while decoding a JSON array`).
    - *Root Cause:* `rl_tool.py:run_verify_cite` ran a `json.loads()` pre-pass before the iterative `_extract_json_citations()` walker. On Python `3.10`, CPython's C `_json` checks `sys.getrecursionlimit()` (`1000`), failing at ~990 levels before reaching `_extract_json_citations()`, whereas Python `3.12+` uses a larger C-stack limit.
    - *Fix + Seam Regression Test:* Updated `architecture/cli-engine.md` §5.4 first; upgraded `_extract_json_citations()` in `skills/reverse-learn/scripts/rl_tool.py` into a single-pass strict RFC 8259 iterative parser with per-object duplicate-key rejection (`seen_keys` + `object_pairs_hook`) and an explicit `MAX_JSON_NESTING_DEPTH = 4096` cap, removing the redundant `json.loads()` pre-pass; added direct duplicate-key and `MAX_JSON_NESTING_DEPTH + 1` boundary assertions in `tests/test_rl_verify_cite.py`. Verified locally with full `python tools/check.py` (`exit 0`, `ok: true`, `9/9` modules) and pushed `2ff3ef0`.
    - *Prevention:* Documented deterministic single-pass iterative JSON parsing & `MAX_JSON_NESTING_DEPTH = 4096` in `architecture/cli-engine.md` §5.4; cross-OS Python `3.10` + `3.13` CI guards against version-specific stdlib regressions on every push/PR.
  - **Live CI Run `50668544876` (`2ff3ef0`, All 4/4 Matrix Legs Passed):**
    - `Verify (ubuntu-latest, Python 3.10)`: **PASS** (`28s`)
    - `Verify (ubuntu-latest, Python 3.13)`: **PASS** (`19s`)
    - `Verify (windows-latest, Python 3.10)`: **PASS** (`1m18s`)
    - `Verify (windows-latest, Python 3.13)`: **PASS** (`42s`)
  - *Branch Protection Note:* For future PR workflows on `master`, enable GitHub branch protection requiring the `Verify` status checks to pass before merge (private repo; manual GitHub Settings toggle or `gh api` on user request).
- **5.4b Global Skill Installation (`--target all --mode link --verify`):**
  - Ran `python tools/install.py --target all --mode link --verify` → `exit 0` (`ok: true`, `verified: true`):
    - Antigravity: `~/.gemini/config/skills/reverse-learn` (`status: "installed"`, `link_type: "symlink"`, `verified: true`).
    - Claude Code: `~/.claude/skills/reverse-learn` (`status: "installed"`, `link_type: "symlink"`, `verified: true`).
  - Re-verified idempotency after `2ff3ef0` → `exit 0` (`status: "unchanged"`, `verified: true` for both hosts).
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, full `python tools/check.py` `exit 0`, global link installs verified on both hosts).
  - **`Target Acceptance`: `PARTIAL`** — GitHub Actions cross-OS CI (`ubuntu-latest` + `windows-latest` × `Python 3.10` & `3.13`): **`VERIFIED`** (`Run 50668544876`). Live host skill discovery & real portfolio repo Phase `00` + `01` smoke run + post-deploy rollback check: **`NOT PERFORMED`** (pending Step `5.5` **Co-Pilot Live Verification**).
- **Status:** Slice 5.4 Complete — Ready for **Step 5.5 (Co-Pilot Live Verification & Post-Deploy Rollback Check)**.

---

## Cycle 1 — Phase 5, Slice 5.5: Co-Pilot Live Verification & Post-Deploy Rollback Check (2026-12-21)
- **Co-Pilot Live Verification Checklist (`references/review-and-quality.md` §8 & `findings.md` §3.2):**
  - **Boundary 1 — Host Skill Discovery (`Antigravity` + `Claude Code`):**
    - `python tools/install.py --target all --mode link --verify` → `exit 0` (`ok: true`, `verified: true`) for both `~/.gemini/config/skills/reverse-learn` (`antigravity`, `symlink`) and `~/.claude/skills/reverse-learn` (`claude`, `symlink`).
    - Confirmed `reverse-learn` appears in Antigravity's live `<skills>` registry with zero frontmatter/path errors, and user confirmed live host discovery (`"it shows."`).
  - **Boundary 2 — Real Portfolio Repo Phase `00` + `01` Smoke Run (`apigraft`, via globally installed `~/.gemini/config/skills/reverse-learn/scripts/rl_tool.py` + isolated `--home-dir`):**
    - Baseline `git status --porcelain`: clean (`0` bytes).
    - `state show` → `exit 0` (`initialized: false`); `state init --mode standard` → `exit 0` (`ok: true`, `repo_name: "apigraft"`).
    - `recon` → `exit 0` (`ok: true`), `recon.json` = `6,102` bytes (`<= 24,576`, `truncated: false`), `files_scanned: 106`, `total_loc: 68,321` (`56` TypeScript files, `45` git commits), `env_example_keys` extracted `11` key names only from `.env.example`, `secret_files_present_unopened: []`, `.reverse-learn/` added to `.git/info/exclude`, and parent `git status --porcelain` stayed byte-for-byte identical.
    - Generated cited `.reverse-learn/GOLDEN_PATHS.md` (`src/cli.ts`, `src/cli-commands.ts`, `src/contracts/envelopes.ts`, `tsconfig.json`) and ran `verify-cite --require-citations --check-tags` → `exit 0` (`ok: true`, `files_scanned: 1`, `checked_count: 7`, `broken_count: 0`) + `state update --phase 1 --add-golden-path cli-dispatch-envelope` (`exit 0`, `current_phase: 1`).
    - Live sandbox lifecycle (`sandbox create --lab-id copilot-smoke` → mutate `sandbox/src/cli.ts` → `sandbox status` → `sandbox reset` → `sandbox remove` → idempotent 2nd `sandbox remove`): all `exit 0`; `.reverse-learn/sandbox/.git` verified as a regular worktree pointer file; parent `git status --porcelain` stayed byte-for-byte identical throughout; `git worktree list` restored to `1` worktree.
- **Post-Deploy Rollback Procedure Verified Live:**
  - **Target Portfolio Repo Rollback (`apigraft`):** Removed `.reverse-learn/` and restored `.git/info/exclude` cleanly; verified `RL_DIR_REMOVED=True`, `FINAL_PARENT_GIT_STATUS_IDENTICAL=True`, and `.tmp/copilot-home` deleted (`COPILOT_HOME_CLEANED=True`).
  - **Global Skill Install Rollback Roundtrip:** Ran `python tools/install.py --target all --uninstall` → `exit 0` (`ok: true`, both `~/.gemini/config/skills/reverse-learn` and `~/.claude/skills/reverse-learn` removed, source `skills/reverse-learn/SKILL.md` intact), then immediately restored via `python tools/install.py --target all --mode link --verify` → `exit 0` (`ok: true`, `verified: true` for both hosts).
- **Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, `Git 2.52.0.windows.1`, full `python tools/check.py` `exit 0`, zero working-tree pollution).
  - **`Target Acceptance`: `VERIFIED`** — GitHub Actions cross-OS CI (`ubuntu-latest` + `windows-latest` × `Python 3.10` & `3.13`, `Run 50668544876`), live Antigravity + Claude Code global link installs & host discovery, live Phase `00` + `01` + `sandbox` smoke run on real portfolio repo (`apigraft`), and live post-deploy rollback roundtrip all verified.
- **Status:** Slice 5.5 Complete — Ready for **Step 5.6 (Finalize `architecture/maintenance.md`, Handoff Sync & Gate 2 Sign-Off)**.

---

## Cycle 1 — Phase 5, Step 5.6: Finalize `architecture/maintenance.md`, Handoff Sync & Gate 2 Sign-Off (2026-12-21)
- **Artifacts Finalized:**
  - `architecture/maintenance.md`: Finalized operational runbook covering (1) Installation & Update Runbook (`tools/install.py`, `npx skills add`, `package_skill.py`), (2) Cross-Host Compatibility Matrix (Antigravity + Claude Code, Windows symlink/junction & `cp1252` notes, Python `3.10` parity), (3) Post-Deploy Rollback Procedure & Numeric Rollback Criteria, (4) Secret Hygiene & MCP Disconnection Posture (`$0` runtime secrets, keyless `context7` only, SHA-pinned CI & `skills-lock.json`), and (5) Synchronized 12-Layer Deferred/Lite Revisit Triggers + Future-Cycle Backlog (`B-01`–`B-06` + `architecture/schemas.md:157` housekeeping note).
  - Synced `task_plan.md` (Phase 5 Complete), `AGENTS.md` (`Current Cycle & Phase`), and `progress.md`.
- **Gate 2 & Definition of Done Verification Split:**
  - **`Local Checks`: `PASS`** (Windows host, `Python 3.14.2`, `Git 2.52.0.windows.1`, fresh `python tools/check.py` full + `--fast` + `compileall`, `49/49` tests green, `gitleaks` clean, `0` workstation-local paths in `HEAD`, `0` Guard-the-Bar loosenings).
  - **`Target Acceptance`: `VERIFIED`** (GitHub Actions cross-OS CI `ubuntu-latest` + `windows-latest` × `Python 3.10` & `3.13` `Run 50668544876`, live Antigravity + Claude Code global symlink installs & host discovery, live Phase `00` + `01` + `sandbox` smoke run on real portfolio repo `apigraft`, and live post-deploy rollback roundtrip).
- **Remote Repo Rename:** Renamed GitHub repository from `zeedan27/reverse-learning-skill` to `zeedan27/reverse-learn` (`origin` updated via `gh repo rename reverse-learn --yes`) and synced `README.md` + `architecture/maintenance.md`.
- **Status:** **Cycle 1 — Phase 5 Complete (Gate 2 Satisfied — STOPPED for Final User Sign-Off & `/learn`)**.
