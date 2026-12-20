# Task Plan — Cycle 1: `reverse-learn`

> **Input Blueprint:** [MASTER_PLAN.md](./MASTER_PLAN.md) (architectural brief & Bangladesh SWE interview calibration; formal spec and schemas lock in Subphase 1A).

## Phase 0: Initialization — Complete
- [x] Initialize git repository (`git init`).
- [x] Create hygiene files (`.gitignore`, `.env.example`).
- [x] Install and statically vet `anthropics/skills@skill-creator` (`.agents/skills/skill-creator/`).
- [x] Create project constitution (`AGENTS.md` from `AGENTS.template.md`, no frontmatter, `< 200` lines).
- [x] Initialize project memory (`task_plan.md`, `findings.md`, `progress.md`).
- [x] Initialize law documents (`architecture/schemas.md`, `architecture/decisions.md`, `architecture/maintenance.md`).
- [x] Stop at **Phase 0 Checkpoint** for user approval to enter Subphase 1A.

## Subphase 1A: Functional, Stack & Data Specification — Complete
- [x] **1A.1 Functional Scope, Ambiguity Scan & Measurable Outcomes (`findings.md`):**
  - Formalized North Star goal, primary persona, Dual-Pace modes (`standard` Deep Mastery vs. `cram` 48-Hour Interview Sprint), and 5 explicit non-goals / policy refusals.
  - Completed 6-category Ambiguity Scan (`spec-and-convergence.md`, Section 2) with measurable thresholds and verified `0` open `[NEEDS CLARIFICATION: ...]` tags.
- [x] **1A.2 Tier Evaluation, Runtime Boundaries & 12-Layer Decision Table (`findings.md`):**
  - Locked **T1 Production (Local Headless CLI & Cross-Agent Skill Package)** (`ADR-003`).
  - Confirmed headless runtime (`Python >= 3.10` stdlib + `Git >= 2.25` across Windows/macOS/Linux; Antigravity + Claude Code hosts), marked **Subphase 1B as N/A (Headless)**, and recorded Phase 5 **Co-Pilot Live Verification** boundaries.
  - Populated all 12 infrastructure layers (`Required` / `Lite` / `Deferred`) with selected tech, rationale, and revisit triggers.
- [x] **1A.3 T1 Threat Sketch & AI Action-Boundary Guardrails (`findings.md`):**
  - Modeled critical assets and 7 deterministic threat mitigations (`T-01` through `T-07`).
- [x] **1A.4 Data-First Schemas & T1 Observable Contract Semantics (`architecture/schemas.md`):**
  - Locked `skills/reverse-learn/` packaging & line budgets, `SKILL.md` frontmatter rules (zero `<` or `>` in `description`), `rl_tool.py` / `tools/install.py` / `tools/check.py` CLI envelopes & exit codes (`0`–`3`), JSON schemas (`profile.json`, `mastery.json`, `state.json`, `recon.json`, `question-bank.json`), Markdown citation grammar, and `REQ-01..07` + `INV-01..04`.
- [x] **1A.5 ADRs, Constitution Sync & Spec-Quality Audit (`architecture/decisions.md`, `AGENTS.md`, `progress.md`):**
  - Recorded `ADR-002` (`skills/reverse-learn/` layout) and `ADR-003` (T1 Python stdlib stack); updated `AGENTS.md` `Project Facts`; verified spec-quality constraints.

## Subphase 1B: Design & UI Specification — N/A (Headless CLI & Agent Skill)
- [x] Confirmed zero GUI/web/mobile UI surfaces; Subphase 1B skipped per S.C.O.P.E. headless rule.

## Gate 1: Macro Blueprint Approval — Approved (2026-12-19)
- [x] **Subphase 1A locked:** Functional discovery, spec-quality check, `0` open `[NEEDS CLARIFICATION: ...]` tags, Tier `T1`, 12-Layer Decision Table, T1 threat sketch (`findings.md`), and machine-checkable schemas/CLI contracts (`architecture/schemas.md`) completed.
- [x] **Subphase 1B N/A:** Headless CLI + Agent Skill confirmed.
- [x] **User Gate 1 Sign-Off:** Approved via explicit request to expand Phase 2 (`/scope expand the Phase 2 (Connections) plan`).

## Phase 2: Connections (Connectivity, Hooks & Toolchain Handshakes) — Complete
> **Loaded References Before Planning:** `scope/SKILL.md`, `references/config-templates.md`, `references/skills-and-safety.md`. (Stack-conditional `supabase` / `stripe-best-practices` skills are `N/A` per `findings.md` Layer Decision Table.)
> **Hard Boundary:** Zero application code written to `skills/`, `src/`, `tools/`, or `tests/` in Phase 2. All temporary handshake fixtures run inside `.tmp/handshake/` and are deleted before the Phase 2 Checkpoint.

- [x] **2.1 Workspace Hooks, Secret-Free MCP Config & Frontmatter Audit:**
  - Create `.agents/hooks.json` modeled on `references/config-templates.md` Section 2 (Antigravity flat `Stop` handler array, quoted `"node"` executable, zero bare `.sh` scripts for Windows/POSIX reliability):
    - `config-protection` (`PreToolUse`): blocks edits to already-existing protected configs (`eslint.config.*`, `.eslintrc*`, `biome.json*`, `.prettierrc*`, `prettier.config.*`, `tsconfig.json`, `ruff.toml`, `.ruff.toml`, `pyproject.toml`), allowing new config creation and failing open with `stderr` diagnostic on malformed JSON.
    - `typecheck-at-stop` (`Stop`): returns `{"decision": "stop"}` immediately when `continuationActive` is true or `terminationReason !== "NO_TOOL_CALL"`; otherwise runs `python tools/check.py --fast` when `tools/check.py` exists, else falls back to `python -m compileall -q` on any existing `skills/`, `tools/`, `tests/` directories (no-op `stop` if none exist yet), emitting `{"decision": "continue", "reason": "..."}` on failure.
  - Create secret-free `.agents/mcp_config.json` containing only the official keyless remote HTTP endpoint for `context7` (`https://mcp.context7.com/mcp`); zero API keys, zero `@latest` / unpinned `npx`/`uvx`/Docker entries; prefer local `git`/`gh` CLI over wrapper MCPs (`CLI + Skill Token Discipline`).
  - Confirm `.agents/rules/*.md` posture (`N/A` — headless CLI/Skill repo with zero UI rules; root `AGENTS.md` has zero YAML frontmatter per Section 8; any future `.agents/rules/*.md` must carry valid snake_case `trigger:` frontmatter).
  - Verify active project skill count (`6` total: `scope`, `skill-creator`, `verification-before-completion`, `systematic-debugging`, `test-driven-development`, `requesting-code-review`) remains within `<= 10` core / `~14` total.
  - Run a static Section 6 audit over `.agents/hooks.json`, `.agents/mcp_config.json`, `skills-lock.json`, `.gitignore`, and `.env.example` (zero secrets, zero zero-width/bidi Unicode, zero unpinned registries).
- [x] **2.2 Secret Hygiene & Side-Effect Isolation Check:**
  - Verify zero `.env` or credential files exist in the workspace, `.env.example` contains comments/names only, and `.gitignore` excludes `.env`, `.env.*` (except `!.env.example`), `.tmp/`, `node_modules/`, `.worktrees/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, and `.reverse-learn/`.
  - Confirm test isolation posture: all local handshakes and Phase 3 tests target `.tmp/` or temp dirs via `--home-dir` / `REVERSE_LEARN_HOME` and never read or mutate the user's real `~/.reverse-learn/`, `~/.gemini/config/skills/`, or `~/.claude/skills/`.
- [x] **2.3 Local Runtime & Toolchain Handshakes (Isolated in `.tmp/handshake/`):**
  - **2.3a Python `>= 3.10` Stdlib + `PyYAML` + Node + Atomic Write (`INV-02`):** Verify `python --version >= 3.10`, `node --version`, stdlib imports (`argparse`, `json`, `pathlib`, `subprocess`, `tempfile`, `unittest`, `zipfile`, `re`, `os`, `sys`), `yaml` import (`PyYAML`), and same-directory temp file + `os.fsync` + `os.replace()` write semantics on Windows NTFS.
  - **2.3b Git `>= 2.25` Worktree & Read-Only Snapshot (`REQ-04`, `T-03`):** Inside `.tmp/handshake/git-probe/`, verify `git --version >= 2.25`, `git init` + initial commit + dirty tracked edit, `git stash create` (returns SHA without altering parent `git status --porcelain`), `git worktree add --detach .reverse-learn/sandbox <sha>` (confirms `.reverse-learn/sandbox/.git` is a regular file containing `gitdir:`, never a directory), `.git/info/exclude` hiding `.reverse-learn/` idempotently, and `git worktree remove --force` preserving parent `git status --porcelain` byte-for-byte.
  - **2.3c Windows NTFS Junction / Symlink Handshake (`tools/install.py` Pre-Check):** Inside `.tmp/handshake/link-probe/`, verify whether directory `os.symlink` or `cmd /c mklink /J` works without admin elevation on this host and confirm removing the junction/link leaves target directory files intact.
  - **2.3d `skill-creator` Validator & Packager Handshake (`REQ-07`):** Against scratch `.tmp/handshake/mock-skill/SKILL.md`, confirm `.agents/skills/skill-creator/scripts/quick_validate.py` exits `0` on valid frontmatter and non-zero when `description` contains `<` or `>`, and verify `package_skill.py` runs cleanly under local Python.
  - **2.3e Hooks Behavioral Smoke Test (`.agents/hooks.json`):** Pipe synthetic JSON stdin payloads to both hooks: verify `config-protection` returns `allow` on normal/new files, `deny` on an existing protected config in `.tmp/handshake/`, and fails open on malformed JSON; verify `typecheck-at-stop` returns `stop` on `continuationActive: true` or clean state and `continue` with reason on a simulated compile failure.
- [x] **2.4 Host MCP, Git Identity & CI Readiness Checks (Read-Only):**
  - **`context7` MCP Handshake:** Read `context7/resolve-library-id.json` schema first, then in the following turn run one minimal read-only `resolve-library-id` call to verify live build-time documentation connectivity.
  - **Git Identity, Remote & `gh` CLI Inspection (Read-Only):** Check `git config user.name`, `git config user.email`, `git remote -v`, and `gh --version` / `gh auth status` (if installed) with zero remote mutations or pushes; log any missing remote as a Phase 5 release prereq.
- [x] **2.5 Explicit Non-Applicable Layer Handshakes (Right-Sized per `findings.md`):**
  - Database read/write (`N/A` — Layer 3 Lite atomic local JSON, verified in `2.3a`); Auth/OAuth (`N/A` — Layer 4 Lite OS permissions); External APIs/webhooks/payments/crons (`N/A` — zero outbound network services); Error collector (`N/A` — Layer 12 Lite CLI JSON error envelopes); Isolated `/browser` (`N/A` — headless CLI/Skill).
- [x] **2.6 Cleanup, Named-File Baseline Commit & Phase 2 Checkpoint (Hard Stop):**
  - Remove `.tmp/handshake/` scratch fixtures cleanly.
  - Inspect `git status` and `git diff --staged` (confirming zero secrets, zero leaked home paths, and zero code in `skills/` or `tools/`), stage **named Phase 0–2 docs/config files only** (never `git add .`), and create a clean baseline Conventional Commit so Phase 3 starts from a valid `HEAD`.
  - Log all handshake evidence in `progress.md`, update `AGENTS.md` `Current Cycle & Phase`, and **STOP at Phase 2 Checkpoint** awaiting explicit user sign-off before reading Phase 3 skills and expanding Phase 3.

## Phase 3: Organization — 3-Layer Build (Complete & Converged)
> **Loaded Skills & References Before Planning:** `scope/SKILL.md`, `references/stack-matrix.md`, `references/spec-and-convergence.md`, `references/review-and-quality.md`, `references/caching-and-scaling.md`, `references/ai-and-agents.md`, `references/skills-and-safety.md`, `test-driven-development/SKILL.md` (+ `writing-good-tests.md`), `requesting-code-review/SKILL.md` (+ `code-reviewer.md`), `verification-before-completion/SKILL.md`, `systematic-debugging/SKILL.md`, and `.agents/skills/skill-creator/SKILL.md` (+ `references/schemas.md`, `scripts/quick_validate.py`, `scripts/package_skill.py`).
> *(Stack-conditional `supabase`, `stripe-best-practices`, Layer 6/9/10, and Layer 1 UI skills are `N/A` per `findings.md`. Conditional `subagent-driven-development` is omitted for this T1 sequential `1–2`-slice batch build so active skill count stays at `6` and `rl_tool.py` / `task_plan.md` edits never collide.)*
> **Execution Guardrails:** Update governing `architecture/` SOP *before* code; strict TDD (`write failing test -> verify fail -> implement -> verify pass -> refactor -> Guard-the-Bar & fresh read-only adversarial review -> flush task_plan.md/progress.md -> named-file commit`); `<= 2` code files per slice (`<= 5` ceiling); pause at **Slice-Batch Checkpoints** every `1–2` slices; zero mutations to real `~/.reverse-learn/`, `~/.gemini/`, or `~/.claude/` during tests.

### 3.0 Cross-Slice Seam Map, Canonical Ownership & Merge vs. Deploy Edges
- **Single Canonical Schema Authority:** `architecture/schemas.md` owns all JSON schemas (`profile.json`, `mastery.json`, `state.json`, `recon.json`, `question-bank.json`), CLI envelopes (`{"ok", "command", "data"|"error"}`), exit codes (`0`–`3`), and `error.code` values. Legacy `MASTER_PLAN.md` field names (`version`, `last_updated`, `state set`, `verify-cite --file`, `in_progress`) are explicitly banned.
- **Single Canonical CLI Runtime Seam:** `skills/reverse-learn/scripts/rl_tool.py` (Python `>= 3.10` stdlib only — using `datetime.timezone.utc` and a Python `3.10`-safe TOML fallback when `tomllib` is absent) owns shared constants, `resolve_safe_path`, `redact_secrets`, `write_json_atomic`, `read_json_untrusted`, and `run_git`. Slices `3.2`–`3.4` extend these shared helpers in place with zero parallel copies.
- **Windows / `quick_validate.py` Seam:** `skills/reverse-learn/SKILL.md` stays strictly UTF-8 no-BOM and ASCII-safe (no `≤`/`→`/`—`) so `quick_validate.py`'s default-encoding `read_text()` never throws `UnicodeDecodeError` on Windows `cp1252`; `tools/check.py` passes `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8` when invoking `quick_validate.py` / `package_skill.py`.
- **Hook Activation Timing & `--fast` Seam:** `tools/check.py` is created in Slice `3.8` *after* all 18 files in `architecture/schemas.md` Section 1.1 exist (Slices `3.1`–`3.7`). Thus `.agents/hooks.json` (`typecheck-at-stop`) uses its `compileall` fallback cleanly during Slices `3.1`–`3.7`, then automatically upgrades to full-strict `python tools/check.py --fast` in Slice `3.8` with zero weakened checks. `--fast` executes checks `(1)`–`(4)` + all fast unit/seam tests (skipping only the 5,000-file latency benchmark via `RL_FAST_CHECK=1`); full `python tools/check.py` runs `(1)`–`(5)` including the 5,000-file `<= 5.0 s` check.
- **Merge Blockers vs. Deploy Blockers:**
  - *Phase 3 Merge Blockers:* All 9 slices green; `python tools/check.py` (`exit 0`), `compileall` clean, `package_skill.py` `.skill` zip clean (excluding `evals/`), fresh read-only adversarial review clean (plus blind pass on one-way-door security/worktree/installer Slices `3.1`, `3.2`, `3.3`, `3.9`), and Pre-Checkpoint Convergence Audit `Converged`. Additive CLI flags (`--check-tags`, `--home-dir`, `--add-golden-path`, `--register-module`, `--copy-env`) default to safe/no-op behavior.
  - *Phase 5 Deploy / Target-Acceptance Blockers (Not Phase 3 Merge Blockers):* GitHub remote + pinned `.github/workflows/ci.yml` (`ubuntu-latest` + `windows-latest`), user-approved global install into `~/.gemini/config/skills/reverse-learn` and `~/.claude/skills/reverse-learn`, and **Co-Pilot Live Verification** on a real portfolio repo.
- **Law-Doc Sync (Confirmed & Synced in `architecture/schemas.md` Before Slice 3.2):**
  - `[AUDIT-D01]` *(Synced)* Added optional `[--check-tags]` and disambiguated exit `1`/`2` contract to `architecture/schemas.md` L90–L92 (`verify-cite`).
  - `[AUDIT-D02]` *(Synced)* Added optional `[--home-dir <path>] [--add-golden-path <slug>] [--register-module <id:tier:title>]` to `architecture/schemas.md` L102 (`state update`).

---

### Slice 3.1 — CLI Core Infrastructure & `recon` Engine (`rl_tool.py` Part 1) *(One-Way Door: Blind Review Pass Required)*
- **Files (`2` code + `1` SOP):** `architecture/cli-engine.md` (new SOP), `skills/reverse-learn/scripts/rl_tool.py` (new), `tests/test_rl_recon.py` (new).
- **Seam Contract:** *Consumes* `architecture/schemas.md` §§2.1–2.4, 3.4 & `findings.md` `T-01..T-07`; *Produces* canonical JSON envelope/exit router (`0`–`3`), `resolve_safe_path`, `redact_secrets`, `write_json_atomic`, `read_json_untrusted`, `run_git`, and `rl_tool.py recon --repo <path>` → `<repo>/.reverse-learn/recon.json` (`<= 24,576` bytes) + idempotent `.git/info/exclude`.
- **TDD Test Cases (Real Temp Git & Non-Git Repos, Literal Expectations):**
  1. `REQ-01` (`T-02`): `.env`, `.env.local`, `key.pem`, `priv.key`, `id_rsa`, `cert.p12`, `gcp_credentials.json` recorded in `secret_files_present_unopened` with zero byte reads and zero secret leakage in `recon.json`/stdout.
  2. `REQ-02`: `.env.example` / `.env.sample` / `.env.template` extract valid identifier keys left of `=` only; values and malformed keys discarded.
  3. Manifest & LOC parsing: parses `package.json` (`scripts`, `dependencies`, `dev_dependencies`), `pyproject.toml` (Python 3.10-safe), `requirements.txt`, `Cargo.toml`, detects `tsconfig.json`/`prisma/schema.prisma`/`Dockerfile`/`docker-compose.yml`/`.github/workflows/*.yml`, skips vendor/build dirs, binary NUL-byte files, and `> 1 MB` files (`T-05`).
  4. Git & non-git behavior: idempotent `.git/info/exclude` (single `.reverse-learn/` entry across repeated runs), git commit count/latest date/hotspots, clean fallback on non-git repo (`is_git_repo: false`, `exit 0`), and `INV-01` parent `git status --porcelain` untouched.
  5. Bounds & error paths: `INV-04` trims `recon.json` to `<= 24,576` UTF-8 bytes with `"truncated": true` on large synthetic repo; `<= 5.0 s` on synthetic 5,000-file repo (skipped only when `RL_FAST_CHECK=1`); missing `--repo` returns `exit 3` (`ERR_REPO_NOT_FOUND`).
- **Steps:**
  - [x] Write `architecture/cli-engine.md` SOP (core helpers, `recon`, security boundaries, error envelopes).
  - [x] Write failing `tests/test_rl_recon.py` and verify RED (`python -m unittest tests/test_rl_recon.py -v`).
  - [x] Implement `skills/reverse-learn/scripts/rl_tool.py` core infrastructure + `recon`; verify GREEN + `compileall`.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review **+ blind pass**; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, and named-file Conventional Commit.

### Slice 3.2 — Deterministic Citation Verifier (`rl_tool.py verify-cite`) *(One-Way Door: Blind Review Pass Required)*
- **Files (`2` code + `1` SOP):** `architecture/cli-engine.md` (update), `skills/reverse-learn/scripts/rl_tool.py` (edit), `tests/test_rl_verify_cite.py` (new).
- **Seam Contract:** *Consumes* Slice `3.1` `resolve_safe_path` and envelope/exit router; *Produces* read-only `rl_tool.py verify-cite --repo <path> --target <file_or_dir> [--require-citations] [--check-tags]`.
- **Disambiguated Exit Contract (`REQ-03`):** Invalid `--target` (outside `--repo`, traversal, symlink escape, Windows reserved basename/ADS) → `exit 2` (`ERR_PATH_OUTSIDE_REPO` / `ERR_UNSAFE_PATH`). Offending citations inside a valid `--target` → `exit 1` (`ERR_BROKEN_CITATIONS`) with `artifact`, `artifact_line`, `raw_citation`, and `reason` (`PATH_OUTSIDE_REPO`, `UNSAFE_PATH`, `FILE_NOT_FOUND`, `LINE_OUT_OF_RANGE`, `INVALID_LINE_RANGE`, `MISSING_EVIDENCE_TAG`, `NO_CITATIONS_FOUND`).
- **TDD Test Cases (Real Temp Repos & Escape Fixtures, Literal Expectations):**
  1. Valid inline single-line (`` `src/a.py:L1` ``), inline range (`` `src/a.py:L1-L3` ``), relative Markdown link (`[a](src/a.py#L1-L3)`), and in-repo `file:///` URI link pass (`exit 0`, exact `checked_count` & `files_scanned`).
  2. Directory scanning across `.md` + `.json` files; `--require-citations` fails (`exit 1`, `NO_CITATIONS_FOUND`) on uncited artifact; `--check-tags` enforces `[V]`/`[C]`/`[I]` presence on cited lines/blocks when passed.
  3. `REQ-03` / `T-01` hostile citations: `../../.ssh/id_rsa:L1`, sibling-prefix `../repo-other/a.py:L1`, absolute path `/etc/passwd:L1`, symlink pointing outside `--repo`, Windows reserved names (`CON:L1`, `nul.txt:L1`, `COM1:L1`), NTFS ADS (`src/a.py:secret:$DATA:L1`), missing file, `L0`, inverted `L5-L2`, and `Lend > line_count`.
  4. Hostile `--target` escaping `--repo` or using reserved name returns `exit 2`; pure read-only check leaves zero writes inside `<repo>`.
- **Steps:**
  - [x] Update `architecture/cli-engine.md` with `verify-cite` grammar and error taxonomy.
  - [x] Write failing `tests/test_rl_verify_cite.py` and verify RED.
  - [x] Implement `cmd_verify_cite` in `skills/reverse-learn/scripts/rl_tool.py`; verify full test suite GREEN + `compileall`.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review **+ blind pass**; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, named-file commit, and **STOP at Slice-Batch Checkpoint 1** (Slices `3.1`–`3.2`).

### Slice 3.3 — Isolated Git Worktree Sandbox (`rl_tool.py sandbox`) *(One-Way Door: Blind Review Pass Required)*
- **Files (`2` code + `1` SOP):** `architecture/cli-engine.md` (update), `skills/reverse-learn/scripts/rl_tool.py` (edit), `tests/test_rl_sandbox.py` (new).
- **Seam Contract:** *Consumes* Slice `3.1` `run_git`, `resolve_safe_path`, `write_json_atomic`, `read_json_untrusted`, `redact_secrets`; *Produces* `rl_tool.py sandbox <create|status|reset|remove> --repo <path> [--lab-id <slug>] [--copy-env]` managing `<repo>/.reverse-learn/sandbox` and syncing `state.json.sandbox` if `state.json` exists.
- **TDD Test Cases (Real Temp Git Repos, Literal Expectations):**
  1. Clean repo lifecycle (`create -> status -> edit in sandbox -> status -> reset -> remove`): sandbox resets/removes cleanly while parent `git status --porcelain` stays empty and unchanged (`INV-01`).
  2. Dirty working-tree snapshot (`REQ-04`): uncommitted tracked modification in parent repo is captured via `git stash create` (`dirty_snapshot: true`), mounted in sandbox, and parent `git status --porcelain` + file bytes remain byte-for-byte identical across `create -> reset -> remove`.
  3. Non-git directory (`ERR_NOT_GIT_REPO`, `exit 3`) and `0`-commit repo (`ERR_UNBORN_HEAD`, `exit 3`) perform **zero filesystem mutations** (`REQ-05`).
  4. `T-03` worktree-file guard: spoofed `.reverse-learn/sandbox/.git/` directory or missing `.git` pointer file causes `reset` and `remove` to fail with `ERR_SANDBOX_INVALID` (`exit 3`) with zero deletes/checkouts; duplicate `create` returns `ERR_SANDBOX_EXISTS` (`exit 3`); second `remove` returns `exit 0` (`removed: false, already_absent: true`).
  5. `T-02` & `T-04`: `.env` not copied unless `--copy-env` passed (never prints secret bytes; deleted on `remove` while parent `.env` stays intact); unsafe `--lab-id` rejected (`ERR_INVALID_ARGS`, `exit 2`); all `git` invocations use `shell=False` and `timeout <= 15s` (`INV-03`).
- **Steps:**
  - [x] Update `architecture/cli-engine.md` with `sandbox` lifecycle and `T-03` worktree-pointer guard.
  - [x] Write failing `tests/test_rl_sandbox.py` and verify RED.
  - [x] Implement `cmd_sandbox` in `skills/reverse-learn/scripts/rl_tool.py`; verify full test suite GREEN + `compileall`.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review **+ blind pass**; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, and named-file commit.

### Slice 3.4 — Global & Per-Repo State + Cross-Repo Mastery Engine (`rl_tool.py state`)
- **Files (`2` code + `1` SOP):** `architecture/cli-engine.md` (update), `skills/reverse-learn/scripts/rl_tool.py` (edit), `tests/test_rl_state.py` (new).
- **Seam Contract:** *Consumes* Slice `3.1` atomic JSON helpers + Slice `3.3` `state.json.sandbox` shape; *Produces* `rl_tool.py state <init|show|update|mastery>` managing `~/.reverse-learn/{profile.json,mastery.json}` (via `--home-dir` / `REVERSE_LEARN_HOME` override) and `<repo>/.reverse-learn/state.json`.
- **TDD Test Cases (Isolated Temp `--home-dir` & `REVERSE_LEARN_HOME`, Literal Expectations):**
  1. `state init`: creates default CS-grad `profile.json`, empty `mastery.json`, and `state.json` (`schema_version: 1`); repeated `init` preserves existing `profile.json`/`mastery.json` unless `--overwrite` is passed.
  2. `state update`: validates and persists `--phase` (`0..6`), `--active-module`, `--mode`, `--deadline` (`YYYY-MM-DD`), `--readiness` (`0.0..1.0`), `--demo-runnable`, `--run-cmd`, `--add-golden-path`, `--register-module <id:tier:title>`, `--unlock-module`, `--complete-module <id:score>`; invalid values exit `2` (`ERR_SCHEMA_INVALID` / `ERR_INVALID_ARGS`) leaving prior `state.json` intact.
  3. `state mastery`: enforces concept regex `^[a-z0-9]+(\.[a-z0-9-]+)+$` (`<= 80` chars), `level 0..3`, deterministic Leitner transitions (`1->2->3->4->5` on `level >= 2`, reset to `1` on `level <= 1`) with intervals `+1d/+3d/+7d/+14d/+30d` (via injected date seam in Python unit test), deduplicated `seen_in_repos` (`<= 50`), and capped `recent_misses` (`<= 5` entries, `<= 200` chars, secret-redacted).
  4. `REQ-06`: concept mastered (`level >= 2`) in Repo A surfaces in Repo B's `prior_mastered_concepts` on `state init` and `state show` (excluding `level <= 1` and Repo-B-only concepts); `state show` reports due spaced-retrieval concepts (`due_reviews`).
  5. `INV-02` / `T-07` & untrusted reads: corrupt JSON or unsupported `schema_version` exits `2` (`ERR_CORRUPT_STATE`); additive unknown top-level fields are tolerated; simulated write failure leaves prior valid JSON untouched with zero leftover `.tmp-*` files.
- **Steps:**
  - [x] Update `architecture/cli-engine.md` with `state` & Leitner scheduling rules.
  - [x] Write failing `tests/test_rl_state.py` and verify RED.
  - [x] Implement `cmd_state` in `skills/reverse-learn/scripts/rl_tool.py`; verify full test suite GREEN + `compileall`.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, named-file commit, and **STOP at Slice-Batch Checkpoint 2** (Slices `3.3`–`3.4`).

### Slice 3.5 — Root `SKILL.md` & Phase Runbooks `00`–`03`
- **Files (`0` code + `1` SOP + `5` skill docs):** `architecture/skill-pedagogy.md` (new SOP), `skills/reverse-learn/SKILL.md`, `skills/reverse-learn/references/phases/00-calibrate-and-recon.md`, `01-golden-paths.md`, `02-language-bridge.md`, `03-workflows-and-audit.md`.
- **Seam Contract:** *Consumes* `rl_tool.py` CLI signatures (`recon`, `verify-cite`, `sandbox`, `state`) and `architecture/schemas.md` §§1.1–1.2, 4.1–4.2; *Produces* valid root skill router + Phases `00`–`03` protocols + explicit Non-Bug Policy Refusals & `T-06` untrusted-repo framing SOP.
- **Verification Checks:**
  - `SKILL.md`: `<= 100` lines, UTF-8 no-BOM, ASCII-safe, valid frontmatter (`name: reverse-learn`, `description` `50..1024` chars with zero `<`/`>` per `REQ-07`, `compatibility <= 500` chars); passes `PYTHONUTF8=1 python .agents/skills/skill-creator/scripts/quick_validate.py skills/reverse-learn`.
  - Phases `00`–`03`: each `<= 140` lines, exact `rl_tool.py` subcommand flags (`--target`, `state update`), exact Section 4.2 artifact headings, `T-06` untrusted-repo rule, and valid relative file references.
- **Steps:**
  - [x] Write `architecture/skill-pedagogy.md` SOP (Dual-Pace, Bi-Directional Bridge, 3-Tier Resources, `T-06` untrusted-repo boundary, Non-Bug Policy Refusals 1–5).
  - [x] Author `skills/reverse-learn/SKILL.md` and `references/phases/00`–`03`.
  - [x] Run `quick_validate.py` + line-budget/ASCII/link check + existing `unittest` suite.
  - [x] Run fresh read-only adversarial review (verifying zero contradictions against `architecture/schemas.md` & `findings.md`); fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, and named-file commit.

### Slice 3.6 — Phase Runbooks `04`–`06` & Output Templates (`SYLLABUS`, `DECISION_CARD`, `DEFENSE_SHEET`)
- **Files (`0` code + `6` skill docs):** `skills/reverse-learn/references/phases/04-syllabus-and-cram.md`, `05-teach-and-lab.md`, `06-interview-dojo.md`, `skills/reverse-learn/templates/SYLLABUS.template.md`, `DECISION_CARD.template.md`, `DEFENSE_SHEET.template.md`.
- **Seam Contract:** *Consumes* `SKILL.md` Phase Router (Slice `3.5`), `rl_tool.py` `sandbox`/`state`/`verify-cite`, and `architecture/schemas.md` §§3.5, 4.2; *Produces* Phases `04`–`06` (Dual-Pace Syllabus/Cram, `<= 350`-word Predict-Before-Reveal + Sandbox Break & Fix loop, BD 3-Layer Interview Dojo + `question-bank.json` + `>= 75%` readiness gate) and 3 canonical templates.
- **Verification Checks:**
  - Line budgets: Phases `04`–`06` `<= 140` lines each; `SYLLABUS.template.md <= 120` lines; `DECISION_CARD.template.md <= 80` lines; `DEFENSE_SHEET.template.md <= 150` lines.
  - All Section 4.2 required headings present verbatim; `06-interview-dojo.md` matches `question-bank.json` fields (`schema_version`, `questions[].id/category/question/citations/cs_pivot/ideal_points/followups`).
- **Steps:**
  - [x] Author `references/phases/04`–`06` and `templates/{SYLLABUS,DECISION_CARD,DEFENSE_SHEET}.template.md`.
  - [x] Verify line budgets, Section 4.2 heading parity, relative links, and existing `unittest` suite.
  - [x] Run fresh read-only adversarial review; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, named-file commit, and **STOP at Slice-Batch Checkpoint 3** (Slices `3.5`–`3.6`).

### Slice 3.7 — CS-to-Stack Bridges, Production Pillars/CS-Pivots, Resource Registry & Baseline Evals
- **Files (`0` code + `6` skill docs/data):** `skills/reverse-learn/references/bridges/cs-to-js-ts-react.md`, `cs-to-python-web.md`, `cs-to-rust-tauri.md`, `skills/reverse-learn/references/workflows/pillars-security-cs-pivots.md`, `skills/reverse-learn/references/resources/canonical-registry.md`, `skills/reverse-learn/evals/evals.json`.
- **Seam Contract:** *Consumes* `SKILL.md` / Phases `02`, `03`, `05`, `06` references and `skill-creator/references/schemas.md` `evals.json` schema; *Produces* all 3 CS-to-Stack bridge catalogs (with False Friends), the 5 Production Pillars + 15 AI-code security traps + BD CS Viva Pivot matrix, the 3-Tier Grounded Resource hub registry (zero guessed deep URLs), and baseline + adversarial refusal evals (`evals/evals.json`).
- **Verification Checks:**
  - Line budgets: each of the 5 reference Markdown files `<= 250` lines, with explicit `## Contents` TOC whenever `> 150` lines.
  - `evals/evals.json` matches `skill-creator` schema (`skill_name == "reverse-learn"`, unique int `id`, `prompt`, `expected_output`, `files`, `expectations`), covering `standard`, `cram`, resume/cross-repo transfer, and `>= 2` adversarial/refusal prompts (passive wiki + fake authorship script; direct parent-repo edit + external URL scan per `ai-and-agents.md` §5).
  - Dry-run `package_skill.py` confirms valid `.skill` archive excluding `evals/`.
- **Steps:**
  - [x] Author the 3 bridges, `pillars-security-cs-pivots.md`, `canonical-registry.md`, and `evals/evals.json`.
  - [x] Verify line budgets, TOCs (`> 150` lines), zero guessed deep URLs, valid `evals.json`, and `package_skill.py` dry run into `.tmp/dist`.
  - [x] Run fresh read-only adversarial review; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, and named-file commit.

### Slice 3.8 — Canonical Quality Gate (`tools/check.py`)
- **Files (`2` code + `1` SOP):** `architecture/tooling-and-ci.md` (new SOP), `tools/check.py` (new), `tests/test_check_tool.py` (new).
- **Seam Contract:** *Consumes* all 18 `skills/reverse-learn/` files (Slices `3.1`–`3.7`), `.agents/skills/skill-creator/scripts/quick_validate.py`, and `tests/test_*.py`; *Produces* `python tools/check.py [--fast] [--lint-only]` returning JSON envelope + exit `0` / `1` (`ERR_CHECK_FAILED`), activating `.agents/hooks.json` `typecheck-at-stop` automatically.
- **TDD Test Cases (Isolated Temp Fixtures + Real Skill Package, Literal Expectations):**
  1. Real `skills/reverse-learn/` passes `--lint-only` (`exit 0`, `ok: true`, all 18 files accounted for).
  2. `REQ-07`: fixture `SKILL.md` with `<` or `>` in `description`, `description > 1024` chars, `SKILL.md > 100` lines, or UTF-8 BOM fails (`exit 1`, `ERR_CHECK_FAILED`).
  3. Budget & TOC checks: fixture phase `> 140` lines, bridge `> 150` lines without TOC, bridge `> 250` lines, missing required Section 1.1 file, broken relative Markdown link, or invalid `evals/evals.json` fails (`exit 1`).
  4. `compileall` syntax error fixture fails (`exit 1`); `quick_validate.py` invoked with `PYTHONUTF8=1` passes on Windows and POSIX.
  5. Full `python tools/check.py` and `python tools/check.py --fast` run cleanly end-to-end (`exit 0`).
- **Steps:**
  - [x] Write `architecture/tooling-and-ci.md` SOP (checks `(1)`–`(5)`, `--fast` vs `--lint-only`, `install.py` contract).
  - [x] Write failing `tests/test_check_tool.py` and verify RED.
  - [x] Implement `tools/check.py`; verify `python tools/check.py` and `python tools/check.py --fast` GREEN.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, named-file commit, and **STOP at Slice-Batch Checkpoint 4** (Slices `3.7`–`3.8`).

### Slice 3.9 — Cross-Host Installer (`tools/install.py`) *(One-Way Door: Blind Review Pass Required)*
- **Files (`2` code + `1` SOP):** `architecture/tooling-and-ci.md` (update), `tools/install.py` (new), `tests/test_install_tool.py` (new).
- **Seam Contract:** *Consumes* `skills/reverse-learn/` package & `tools/check.py` frontmatter rules; *Produces* `python tools/install.py [--target antigravity|claude|all] [--mode link|copy] [--dest-root <custom_dir>] [--uninstall] [--verify]` emitting standard JSON envelope + exit `0`/`2`/`3`.
- **TDD Test Cases (Isolated Temp `--dest-root` Only — Never Mutates Real `~/.gemini` or `~/.claude`, Literal Expectations):**
  1. `--mode link --dest-root <tmp> --verify`: creates NTFS directory junction (`mklink /J`) / symlink, confirms `SKILL.md` resolves and installed `scripts/rl_tool.py --help` exits `0`; `--uninstall` removes link while leaving source `skills/reverse-learn/SKILL.md` intact.
  2. `--mode copy --dest-root <tmp> --verify`: copies skill excluding `evals/` and `__pycache__/`, verifies `rl_tool.py --help` exits `0`; `--uninstall` deletes only installed copy leaving source intact.
  3. Idempotent reinstall over an existing link/copy succeeds (`exit 0`).
  4. Safety guard: `--uninstall` refuses (`exit 2`, `ERR_UNSAFE_PATH`) if target path is a regular directory lacking `SKILL.md` (preventing accidental deletion of unrelated user directories); invalid `--target`/`--mode` exits `2` (`ERR_INVALID_ARGS`).
  5. Packaging integration check: `PYTHONPATH=.agents/skills/skill-creator python -m scripts.package_skill skills/reverse-learn .tmp/dist` produces `.tmp/dist/reverse-learn.skill` containing `SKILL.md`, `scripts/rl_tool.py`, `references/`, `templates/` and excluding `evals/`.
- **Steps:**
  - [x] Update `architecture/tooling-and-ci.md` with installer junction/symlink/copy and uninstall safety rules.
  - [x] Write failing `tests/test_install_tool.py` and verify RED.
  - [x] Implement `tools/install.py`; verify canonical `python tools/check.py` GREEN + `.skill` packaging clean.
  - [x] Run Guard-the-Bar + fresh read-only adversarial review **+ blind pass**; fix findings.
  - [x] Flush `task_plan.md` (`[x]`), `progress.md`, and named-file commit.

---

### 3.10 Pre-Checkpoint Convergence Audit (Append-Only — Complete, `0fc82d0`)
- [x] Run read-only **Convergence Audit** (`references/spec-and-convergence.md`, Section 5) comparing live codebase (`skills/`, `tools/`, `tests/`, `architecture/`) against `AGENTS.md`, `findings.md`, `architecture/schemas.md`, `architecture/decisions.md`, and `task_plan.md` (`missing` / `partial` / `contradicts` / `unrequested`) → `0` gaps (`Converged`).
- [x] Park any out-of-scope enhancements or low-severity future debt in `findings.md` (`## Backlog (Future Cycles)`) → parked `B-04`, `B-05`.
- [x] If gaps exist, append `### Phase 3 Convergence Slices` to `task_plan.md`, complete via Vertical Slice Workflow, and run targeted convergence re-check → `N/A` (`0` gaps found).
- [x] Once `Converged`, log checked counts in `progress.md`, update `AGENTS.md`, and **STOP at Phase 3 Checkpoint** awaiting explicit user sign-off before reading Phase 4 skills.

## Phase 4: Polish (Refinement, Pedagogy, Evals & Quality) — Complete
> **Loaded Skills & References Before Planning:** `scope/SKILL.md`, `.agents/skills/skill-creator/SKILL.md` (+ `references/schemas.md`), `verification-before-completion/SKILL.md`, `requesting-code-review/SKILL.md`, `references/review-and-quality.md`, and `references/ai-and-agents.md`.
> **Headless UI-Skill Posture (`N/A`):** Layer 1 Frontend is `Deferred` and Subphase 1B was `N/A` (zero GUI/React/Next/web surfaces). UI-only Phase 4 skills (`impeccable`, `design-taste-frontend`, `web-design-guidelines`, `vercel-react-best-practices`, `/browser`) are explicitly `N/A`; their headless equivalents are `skill-creator` (writing clarity, progressive disclosure, description trigger optimization, eval grading & packaging), CLI payload/error copy polish, and headless 5-state completeness.
> **Hard Boundaries:** Preserve locked `architecture/schemas.md` schemas, exit codes (`0`–`3`), and `error.code` values (stop & ask if any contract change is discovered); obey Scope Gate (`<= 5` code files per polish edit); zero mutations to real `~/.reverse-learn/`, `~/.gemini/`, or `~/.claude/`; run all eval/trigger scratch fixtures strictly inside `.tmp/polish/` and delete `.tmp/polish/` before committing.

- [x] **4.1 Pedagogy, Skill Writing Style & Learner-Facing Copy Audit (`skill-creator` + `scope/SKILL.md` §4.2):**
  - Audit `skills/reverse-learn/SKILL.md`, Phases `00`–`06`, the 3 bridges, `pillars-security-cs-pivots.md`, `canonical-registry.md`, and the 3 templates (`SYLLABUS.template.md`, `DECISION_CARD.template.md`, `DEFENSE_SHEET.template.md`) for:
    - **Why-explained clarity over rote imperatives (`skill-creator` Writing Style):** tighten heavy-handed rules where a 1-clause *why* improves model judgment (e.g., why citations prevent interview bluffing, why Predict-Before-Reveal beats passive reading, why `.git/info/exclude` preserves clean portfolio diffs).
    - **Zero internal spec-ID leakage in learner-facing payloads (`scope/SKILL.md` §4.2):** verify templates (`SYLLABUS`, `DECISION_CARD`, `DEFENSE_SHEET`) and learner-facing outputs (5-line resume dashboard, 8-line Repo Anatomy Snapshot, "Say It Like a Hired Junior Engineer" answers) read cleanly for a CS graduate without raw internal spec codes (`T-01`, `REQ-04`, `INV-01`, `AUDIT-D01`).
    - **Cross-platform path & command precision:** verify every CLI snippet uses quoted `"<skill_dir>/scripts/rl_tool.py"`, consistent forward-slash citation examples, unambiguous `data.state.*` vs. top-level `data.*` JSON paths, and zero broken relative Markdown links.
    - **Hard budget compliance:** confirm every file retains comfortable headroom inside `architecture/schemas.md` §1.1 line caps (`SKILL.md <= 100` strictly ASCII-only UTF-8 no-BOM, phases `<= 140`, bridges/workflows/resources `<= 250` with TOCs, templates within caps).
- [x] **4.2 CLI Output, Error Actionability & Headless 5-State Completeness Audit (`scope/SKILL.md` §§4.2, 4.5):**
  - Audit all outward-facing CLI JSON envelopes, `--help` descriptions, and error messages across `skills/reverse-learn/scripts/rl_tool.py`, `tools/check.py`, and `tools/install.py`:
    - Ensure every `error.message` states *what failed* and *the concrete next command/remediation* (zero raw tracebacks, zero unredacted secrets, consistent forward-slash relative paths in citations and reports, clean Windows/POSIX path display).
  - Verify headless **5-State Completeness** across CLI + Phase runbooks (fixing any silent gap with seam-first TDD regression tests):
    1. *Empty / Uninitialized:* `state show` (`initialized: false`), 0-file / non-git / unborn-`HEAD` repo (`recon` succeeds; `sandbox` fails cleanly with zero mutations; Phases `00` & `05` route cleanly to static code-trace fallback).
    2. *In-Progress / Resume:* `state show` (`initialized: true`) surfacing active module, `due_reviews`, and `prior_mastered_concepts` (`REQ-06`).
    3. *Success:* Clean `recon`, `verify-cite`, `sandbox create -> status -> reset -> remove`, `state` lifecycle, `tools/check.py`, and `tools/install.py --verify`.
    4. *Partial Error / Boundary Truncation:* `recon.json` `truncated: true` (`<= 24,576` bytes), `verify-cite` partial broken citations list (`details.broken[]` with artifact/line/reason/detail), `sandbox` `ERR_GIT_TIMEOUT` recovery guidance (`sandbox status` before retry), and `--target all` partial install reporting (`completed_results`).
    5. *Fatal / Security Error:* `ERR_CORRUPT_STATE`, `ERR_PATH_OUTSIDE_REPO`, `ERR_UNSAFE_PATH`, `ERR_SANDBOX_INVALID`, `ERR_REPO_NOT_FOUND` — fail closed with zero corruption or secret leakage.
  - If any CLI message or SOP wording is updated, update the governing `architecture/` SOP first (`cli-engine.md` / `tooling-and-ci.md` / `skill-pedagogy.md`) and verify all existing tests pass without weakening assertions (**Guard the Bar**).
- [x] **4.3 Trigger-Accuracy & Behavioral Evaluation Finish Gate (`skill-creator` Real Finish Gate):**
  - **20-Query Trigger Evaluation Audit (`skill-creator` §Description Optimization):**
    - Author 20 realistic trigger queries in `.tmp/polish/trigger-eval.json` (`10` `should_trigger: true` spanning formal/casual phrasing, 48-hour cram, CS-to-stack bridging, Break & Fix labs, resume/cross-repo transfer, and BD interview defense + `10` tricky near-miss `should_trigger: false` covering feature implementation, direct `src/` bugfixes, team onboarding wikis, external URL security scans, fake authorship scripts, and generic algorithm tutoring without a repo).
    - Run a **fresh read-only blind trigger-grading pass** (or `skill-creator/scripts/run_loop.py` if `claude` CLI is available) evaluating `SKILL.md`'s `description` against all 20 queries; tighten `SKILL.md` `description` if any under-trigger or false-trigger risk appears while preserving `50..1024` chars, zero `<`/`>` (`REQ-07`), and strictly ASCII-only bytes.
  - **Behavioral Eval & End-to-End Dry-Run (`skills/reverse-learn/evals/evals.json`):**
    - Audit all 6 evals in `evals/evals.json` for realistic user phrasing, non-circular verifiable `expectations`, and coverage of `standard`, `cram`, resume/cross-repo transfer, dirty-tree Break & Fix lab, and adversarial refusals (`Non-Goals 1–4`, `T-02`, `T-06`).
    - Execute an isolated end-to-end dry-run inside `.tmp/polish/eval-repo/` (synthetic mini Next.js/Python git repo + isolated `--home-dir .tmp/polish/home/`) exercising the real CLI workflow (`state show` → `state init` → `recon` → cited artifacts → `verify-cite --require-citations --check-tags` → dirty-tree `sandbox create/status/reset/remove` → `state mastery` → Repo B `state show` cross-repo transfer) and dispatch a fresh read-only grader subagent (`skill-creator/agents/grader.md` schema) to audit skill instructions + sample outputs against `evals/evals.json` expectations.
    - Clean up `.tmp/polish/` completely after logging concise results in `progress.md`.
- [x] **4.4 Public Discoverability (`README.md`) & Pre-Publish Local-Path Hygiene (`scope/SKILL.md` §4.7):**
  - Author a concise, user-facing root `README.md` covering what `reverse-learn` does, Dual-Pace modes (`standard` vs. `cram`), installation (`npx skills add`, `python tools/install.py`, `.skill` archive), safety boundaries (read-only parent repo, `.env` non-read, isolated `git worktree` sandbox), and local verification (`python tools/check.py`) — keeping public copy clean and free of internal S.C.O.P.E. governance jargon.
  - **Pre-Publish Machine-Local Path Scrub (from Step 3.10 Audit Note):** Scan all tracked files (`findings.md`, `progress.md`, `MASTER_PLAN.md`, `architecture/`, `skills/`, `tools/`, `tests/`, `README.md`) for workstation-specific absolute paths (`C:\Users\...`, `d:\Projects\...`) and replace them with portable repo-relative or `~/.gemini/...` paths so zero personal paths leak before Phase 5 public remote push.
- [x] **4.5 Fresh Verification, Adversarial Polish Review & Phase 4 Checkpoint (Hard Stop):**
  - Run full canonical verification fresh after final edits:
    - `python tools/check.py` (full mode, uncontended 5,000-file latency check included) → `exit 0`.
    - `python tools/check.py --fast` → `exit 0`.
    - `python -m compileall -q skills/ tools/ tests/` → `exit 0`.
    - `PYTHONPATH=.agents/skills/skill-creator python -m scripts.package_skill skills/reverse-learn .tmp/dist` → `exit 0` (`17` runtime files; `evals/` & `__pycache__/` excluded; delete `.tmp/dist`).
  - Dispatch a **fresh read-only adversarial reviewer** (`requesting-code-review` + `references/review-and-quality.md`) on the Phase 4 diff to verify Guard-the-Bar compliance, zero schema drift, zero leaked local paths/secrets, and zero regressions.
  - Flush `task_plan.md` (`[x]`), record concise audit & verification proof in `progress.md`, update `AGENTS.md` `Current Cycle & Phase`, stage **named Phase 4 files only** (`git diff --staged` inspected), create a clean Conventional Commit, and **STOP at Phase 4 Checkpoint** awaiting explicit user sign-off before reading Phase 5 skills and planning Phase 5.

## Phase 5: Execution (CI/CD, Gate 2 Verification, Co-Pilot Live Verification & Release Handoff) — Plan Expanded
> **Loaded Skills & References Before Planning:** `scope/SKILL.md`, `references/caching-and-scaling.md`, `references/skills-and-safety.md` (Deploy Rule, Platform Packs, MCP Posture), `references/review-and-quality.md` (Gate 2, Guard the Bar, Adversarial/Blind Review, Live Negative-Path Proof, Co-Pilot Live Verification, `Local Checks` vs. `Target Acceptance`), `references/ai-and-agents.md`, `requesting-code-review/SKILL.md` (+ `code-reviewer.md`), `verification-before-completion/SKILL.md`, and `.agents/skills/skill-creator/SKILL.md`.
> **Layer 5/6 Platform Pack Posture (`N/A` Cloud Packs):** Per `findings.md` §3.3, Layer 5 is **Lite** (Git repo `skills/reverse-learn/` + `.skill` zip via `skill-creator` `package_skill.py` + `tools/install.py`), Layer 6 is **Deferred** (local workstation CPU/disk, `$0` cloud spend), and Layer 7 is **Required** (`python tools/check.py` + 40-char SHA-pinned GitHub Actions CI on `ubuntu-latest` & `windows-latest`). Cloud platform packs (Vercel, Render, Railway, Fly.io, Cloudflare, Cloud Run, IaC) and infrastructure MCPs are `N/A`; zero write-enabled cloud/DB MCPs are connected.
> **Hard Boundaries (Deploy Rule & Ask-First Gates):** Never run `git push`, `gh repo create`, or write to real global `~/.gemini/config/skills/` or `~/.claude/skills/` until the user explicitly approves and `git status` is clean. Run all Gate 2 smoke/packaging scratch fixtures strictly inside `.tmp/gate2-*` and delete them before committing. Never weaken `tools/check.py`, tests, or hooks (**Guard the Bar**).

- [x] **5.1 Pinned Cross-OS GitHub Actions CI & Packaging SOP (`architecture/tooling-and-ci.md` + `.github/workflows/ci.yml`):**
  - Update `architecture/tooling-and-ci.md` (Layer 1 SOP) first with Section 3 (`CI/CD Workflow & Release Packaging Contract`: 40-char SHA pinning policy, `ubuntu-latest` + `windows-latest` matrix, Python `3.10` & `3.13` coverage, least-privilege `permissions: contents: read`, stdlib-only runtime check, canonical `python tools/check.py` parity, `.skill` bundle build check, and installer `--mode copy --verify` + `--uninstall` check).
  - Resolve verified 40-char commit SHAs for `actions/checkout` and `actions/setup-python` live (e.g., via read-only `gh api` — never guess SHAs from memory) and author `.github/workflows/ci.yml`:
    - Triggers: `push` on `[main, master]`, `pull_request`, and `workflow_dispatch`; top-level `permissions: contents: read` and `concurrency` cancel-in-progress.
    - Matrix: `os: [ubuntu-latest, windows-latest]` × `python-version: ["3.10", "3.13"]` (verifying minimum Python `3.10` stdlib compatibility including the `tomllib`-absent TOML fallback + `timezone.utc`, and modern Python `3.13`).
    - Steps:
      1. Pre-install runtime zero-dependency check (AST/stdlib import verification across `skills/`, `tools/`, `tests/` confirming `0` third-party runtime imports).
      2. Install pinned `PyYAML` solely for `.agents/skills/skill-creator/scripts/quick_validate.py` & `package_skill.py` so `quick_validate` runs as `"passed"` (never `"skipped"`).
      3. Run exact canonical `python tools/check.py` (full mode, uncontended 5,000-file benchmark included) and `python -m compileall -q skills/ tools/ tests/`.
      4. Build `.tmp/dist/reverse-learn.skill` via `PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist` and assert exact `17` runtime files with `evals/` and `__pycache__/` excluded.
      5. Run `python tools/install.py --mode copy --dest-root .tmp/ci-install --verify` followed by `--uninstall` on both OSes.
  - Stage named files (`architecture/tooling-and-ci.md`, `.github/workflows/ci.yml`) and commit cleanly before running Gate 2.

- [x] **5.2 Production Readiness Gate (Gate 2) — Security, Supply Chain, Negative-Path Proof & Local Packaging:**
  - **Canonical Quality Gate & Guard-the-Bar:** Run fresh uncontended `python tools/check.py` (full), `python tools/check.py --fast`, and `python -m compileall -q skills/ tools/ tests/`; verify `48/48` tests green, zero `.skip`/suppressions/TODOs, and intact `.agents/hooks.json`.
  - **Secret & Full Git-History Scan:** Run `gitleaks` (if installed) or a deterministic Python scan across the working tree **and full `git log -p --all` history** for secrets, private keys, tokens, `.env` files, and leaked workstation-local paths; verify `.gitignore` excludes `.env*` (except `.env.example`), `.tmp/`, and `.reverse-learn/`, and confirm `.env.example` contains variable comments/names only.
  - **Dependency & Supply-Chain Integrity Audit:** Verify `0` third-party PyPI runtime imports in `skills/reverse-learn/scripts/rl_tool.py`, `tools/check.py`, and `tools/install.py`; verify `skills-lock.json` pinned commit (`c82f95bc9d46711013adb11f692bcd915f559ce0`), `.agents/mcp_config.json` keyless posture, and `.github/workflows/ci.yml` 40-char SHA pinning (zero `@v*`/`@main`/`@latest`).
  - **Action-Boundary Security & AI Guardrails Check (`findings.md` `T-01..T-07`, `references/ai-and-agents.md`):** Confirm path containment, `.env` non-read, `T-03` worktree pointer guard, `shell=False` + `timeout <= 15s`, `recon.json <= 24 KB`, and baseline + adversarial refusal evals (`skills/reverse-learn/evals/evals.json` `6/6` + Phase 4 `20/20` blind trigger accuracy).
  - **Live End-to-End Negative-Path Observability Proof (`references/review-and-quality.md` §8):** Execute real standalone OS subprocesses (zero unit-test mocks) inside isolated `.tmp/gate2-smoke/` and capture both actionable CLI output and correlated structured JSON error envelopes (with secrets redacted and zero Python tracebacks):
    1. `rl_tool.py verify-cite` on a traversal citation (`../../.ssh/id_rsa:L1`) → `exit 1`, `ERR_BROKEN_CITATIONS`, `reason: "PATH_OUTSIDE_REPO"`, actionable remediation.
    2. `rl_tool.py sandbox create` on an unborn-`HEAD` repo + `sandbox reset` on a spoofed `.reverse-learn/sandbox/.git/` directory → `exit 3`, `ERR_UNBORN_HEAD` / `ERR_SANDBOX_INVALID`, zero parent mutations.
    3. `rl_tool.py state show` on a corrupt `state.json` containing a sentinel secret → `exit 2`, `ERR_CORRUPT_STATE`, secret redacted, non-destructive recovery guidance, zero traceback.
    4. `tools/install.py --uninstall --dest-root .tmp/gate2-smoke/foreign` on an unrelated directory lacking `SKILL.md` → `exit 2`, `ERR_UNSAFE_PATH`, directory left untouched.
  - **Release Packaging & Installer Smoke Test (`Steps → Explicit Success Criteria → Cleanup`):**
    - Package `.tmp/dist/reverse-learn.skill` via `package_skill.py`, verify `17` runtime files (`evals/` & `__pycache__/` excluded), unzip into `.tmp/gate2-smoke/unzipped/`, and run `python <unzipped>/scripts/rl_tool.py --help` (`exit 0`).
    - Run `python tools/install.py --mode link --dest-root .tmp/gate2-install --verify` → `--uninstall` and `--mode copy --dest-root .tmp/gate2-install --verify` → `--uninstall`, verifying source `skills/reverse-learn/` remains intact after both rollbacks.
    - Clean up `.tmp/gate2-smoke/`, `.tmp/gate2-install/`, and `.tmp/dist/` completely.
  - **Right-Sized `Deferred` / `N/A` Gate 2 Audit Matrix (Mapped to `findings.md` §3.3):** Log explicit `N/A (Deferred)` status with revisit triggers for cloud/web-only Gate 2 items: multi-tenant Auth/OAuth & DB RLS (`Layers 3/4 Lite`), server pricing/webhooks/HTTP security headers/HSTS/CORS (`Layers 1/2/8 Headless CLI`), HTTP rate limiting (`Layer 9 Deferred`), preview/branch crons & outbound messaging (`N/A`), Expand-and-Contract DB migrations & backups (`Layer 3 Lite`), HTTP `/healthz/*` probes & CDN/autoscaling (`Layers 10/11 Deferred`), and cloud billing/ToS (`Layer 6 Deferred`, `$0` spend).

- [x] **5.3 Final Pre-Gate 2 Adversarial & Blind Code Review (`requesting-code-review` + `references/review-and-quality.md`):**
  - Dispatch a fresh-context, strictly read-only **Pre-Gate 2 Adversarial Reviewer** against the Phase 5 diff (`.github/workflows/ci.yml`, `architecture/tooling-and-ci.md`, Gate 2 evidence) **plus a Blind Pass** on the CI workflow and release/rollback scripts (pinned diff only — no session framing).
  - Resolve any `CRITICAL`/`HIGH`/`MEDIUM` findings, re-verify `python tools/check.py` (`exit 0`), and clean up any `.tmp/review-*.patch` files.

- [x] **5.4 Deploy Rule: User-Approved Remote CI Verification & Global Skill Installation (Ask First):**
  - **Ask First before any remote push or global host write (`references/skills-and-safety.md` §1):** Verify `git status` is clean and `.gitignore` excludes secrets, then ask explicit user approval for:
    - **(a) GitHub Remote & Cross-OS CI Run:** Connect/create the GitHub remote (if none configured), push committed code via `git push`, verify the live GitHub Actions workflow passes green on both `ubuntu-latest` and `windows-latest`, and note branch-protection enforcement for PR merges. *(If user defers remote push, record GitHub CI Target Acceptance honestly as `NOT PERFORMED (user deferred remote push)`.)*
    - **(b) Global Skill Install:** Run user-approved `python tools/install.py --target <antigravity|claude|all> --mode <link|copy> --verify` to install `reverse-learn` into global discovery root(s) (`~/.gemini/config/skills/reverse-learn` and/or `~/.claude/skills/reverse-learn`).

- [x] **5.5 Co-Pilot Live Verification (`references/review-and-quality.md` §8) & Post-Deploy Rollback Check:**
  - Execute the **Co-Pilot Live Verification Checklist** (`findings.md` §3.2) with the user on the real host environment:
    | Boundary | User Action on Live Host | Expected Host/CLI Behavior | Live Evidence Inspected by Agent |
    |---|---|---|---|
    | **1. Host Skill Discovery (`Antigravity` / `Claude Code`)** | Confirm `reverse-learn` appears in the host's discovered skills list after `5.4b` and triggers on a realistic repo-study prompt. | Host resolves installed `SKILL.md` cleanly and enters Phase `00` without frontmatter/path errors. | `tools/install.py --verify` JSON envelope + user confirmation of host discovery/trigger. |
    | **2. Real Portfolio Repo Phase 0 + Phase 1 Smoke Run** | User picks one real portfolio repo and runs Phase `00` + `01` smoke (`state show` → `state init` → `recon` → `GOLDEN_PATHS.md` + `verify-cite --require-citations --check-tags`, plus optional `sandbox create → status → remove`). | Parent `git status --porcelain` stays byte-for-byte identical, `.reverse-learn/` hidden via `.git/info/exclude`, `.env` files unopened in `secret_files_present_unopened`, `recon.json <= 24 KB`, and `verify-cite` exits `0`. | Live `.reverse-learn/recon.json`, `state.json`, CLI JSON outputs, and parent `git status --porcelain` diff inspected by agent. |
  - Verify **Post-Deploy Rollback Procedure** (`python tools/install.py --uninstall` removes only the installed link/copy leaving source untouched; `rl_tool.py sandbox remove` + removing `.reverse-learn/` restores target repo cleanly) and log **`Local Checks` (`PASS | FAIL`)** separately from **`Target Acceptance` (`VERIFIED | FAILED | NOT PERFORMED (<reason>) | N/A`)** in `progress.md`.

- [ ] **5.6 Finalize `architecture/maintenance.md`, Handoff Sync & `/learn` (Gate 2 Sign-Off — Hard Stop):**
  - Finalize `architecture/maintenance.md` with:
    1. Installation & Update Runbook (`npx skills add`, `python tools/install.py`, `.skill` zip via `package_skill.py`).
    2. Cross-Host Compatibility Matrix (Antigravity + Claude Code discovery roots, Windows symlink/junction vs. POSIX symlink vs. copy mode).
    3. Post-Deploy Rollback Procedure & Numeric Rollback Criteria (any `tools/check.py` failure, `verify-cite` false pass, `recon` `> 5.0 s` / `> 24 KB`, or any parent `git status` mutation triggers immediate rollback via `tools/install.py --uninstall` / `git revert`).
    4. Secret Hygiene & MCP Disconnection Posture (zero runtime secrets; zero write-enabled infrastructure MCPs; `context7` keyless-only).
    5. Synchronized 12-Layer Deferred Revisit Triggers & Future-Cycle Backlog (`B-01`–`B-06`, plus optional schema housekeeping note on `architecture/schemas.md:157` unseen-concept initial Leitner box `1`).
  - Confirm `AGENTS.md`, `architecture/*.md`, `task_plan.md`, and `progress.md` accurately mirror live reality, stage **named Phase 5 files only** (`git diff --staged` inspected), create clean Conventional Commit(s), present the **Gate 2 & Definition of Done** summary (`Local Checks` vs. `Target Acceptance`), recommend `/learn` to capture session learnings, and **STOP for final user sign-off**.
