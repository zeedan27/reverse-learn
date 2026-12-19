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

## Phase 3: Organization — 3-Layer Build (Macro Placeholder — Expand After Phase 2)
- [ ] Author `architecture/` SOPs and build `skills/reverse-learn/` (`SKILL.md`, `scripts/rl_tool.py`, `references/`, `templates/`, `evals/`), `tools/check.py`, `tools/install.py`, and `tests/` via TDD vertical slices (`<= 5` code files/slice) with Pre-Build Consistency Audit, Guard-the-Bar adversarial review, and Pre-Checkpoint Convergence Audit.

## Phase 4: Polish (Macro Placeholder — Expand After Phase 3)
- [ ] Audit pedagogy clarity, token/line budgets, prompt-trigger evaluation queries (`evals/evals.json`), error message actionability, and cross-platform Windows/POSIX path formatting across all Markdown references and CLI outputs.

## Phase 5: Execution & Handoff (Macro Placeholder — Expand After Phase 4)
- [ ] Configure pinned GitHub Actions CI (`.github/workflows/ci.yml`), package `.skill` bundle, execute Gate 2 verification + live end-to-end negative-path failure proof + **Co-Pilot Live Verification** (global skill install & live portfolio-repo smoke test), and finalize `architecture/maintenance.md`.
