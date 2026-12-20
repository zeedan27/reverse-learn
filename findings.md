# Findings, Stack Decisions & Threat Model

## 1. Verified Tooling & Capability Inventory
- **Universal Core Skills (loaded globally):**
  - `scope` (`C:\Users\Zeedan\.gemini\config\skills\scope\SKILL.md`)
  - `verification-before-completion` (`C:\Users\Zeedan\.gemini\config\skills\verification-before-completion\SKILL.md`)
  - `systematic-debugging` (`C:\Users\Zeedan\.gemini\config\skills\systematic-debugging\SKILL.md`)
  - `test-driven-development` (`C:\Users\Zeedan\.gemini\config\skills\test-driven-development\SKILL.md`)
  - `requesting-code-review` (`C:\Users\Zeedan\.gemini\config\skills\requesting-code-review\SKILL.md`)
- **Project-Specific Skill (installed & vetted in Phase 0):**
  - `skill-creator` (`anthropics/skills@skill-creator`, pinned commit `c82f95bc9d46711013adb11f692bcd915f559ce0` in `skills-lock.json`) — local path `.agents/skills/skill-creator/SKILL.md` (`485` lines, static Section 6 scan clean; `ADR-001`).
- **Build-Time / Host-Session MCP Servers:**
  - `context7` (keyless remote documentation lookup; optional at skill runtime with offline fallback to `canonical-registry.md` + labeled search queries).
- **Local Runtime Verified:**
  - `Python 3.14.2` (`stdlib` `unittest`, `json`, `pathlib`, `subprocess`, `argparse`, `zipfile`, plus `PyYAML` present for `quick_validate.py`); target minimum runtime locked to **Python `>= 3.10`** stdlib (`0` third-party PyPI runtime dependencies) + **Git `>= 2.25`**.

---

## 2. Subphase 1A Functional Specification (Locked)

### 2.1 North Star & Primary Persona
- **North Star Goal:** Transform any user-created, AI-built software repository into an active, citation-verified CS-to-Production learning course, end-to-end workflow tracer, isolated `git worktree` Break & Fix lab, and 3-layer technical interview defense simulator.
- **Default Target Persona (configurable via `~/.reverse-learn/profile.json`):** Final-semester / fresh-graduate Computer Science student with university-level proficiency in **Java, C, C++, and Python**, minimal formal training in modern production stacks (**JavaScript, TypeScript, React, Next.js, FastAPI async/ORM, Rust/Tauri**) and production plumbing (HTTP lifecycles, auth/sessions, web security, DB indexing/transactions, build/DevOps), preparing for competitive junior SWE interviews in Bangladesh within a 1-to-30-day window.

### 2.2 Core Functional Capabilities & Measurable Acceptance Thresholds
1. **Dual-Pace Execution Modes (`standard` vs. `cram`):**
   - `standard` (*Deep Mastery*, 3–7 days/repo): Executes Phases `0 → 6` with dependency-ordered modules (`Tier 0` MVD, `Tier 1` Solid, `Tier 2` Depth), Predict-Before-Reveal teaching turns (`<= 350` words/turn), 1 sandbox Break & Fix lab per module, spaced-retrieval updates in `~/.reverse-learn/mastery.json`, and 3-Layer Interview Dojo gating (`>= 75%` readiness score for final sign-off).
   - `cram` (*48-Hour Interview Sprint*, 2–3 hours/repo): Skips the 5-probe initial diagnostic and optional Break & Fix mutations unless requested; immediately produces `GOLDEN_PATHS.md`, `LANGUAGE_TRIAGE.md` (False Friends focus), `WORKFLOW_AUDIT.md` + Decision Cards, a Sprint `SYLLABUS.md` (`3 x 45-min` active blocks), and enters Phase 6 rapid-fire 3-Layer Interview Dojo + `DEFENSE_SHEET.md` assembly.
2. **Deterministic Repo Reconnaissance (`rl_tool.py recon`):**
   - Scans up to `10,000` files (skipping ignored vendor/build directories and files `> 1,048,576` bytes for LOC counting), parses manifest metadata (`package.json`, `tsconfig.json`, `pyproject.toml`, `requirements.txt`, `Cargo.toml`, `prisma/schema.prisma`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/*.yml`, and variable **names only** from `.env.example` / `.env.sample` / `.env.template`), computes git commit/churn hotspots, ensures `.reverse-learn/` is present in `.git/info/exclude`, and emits `<repo>/.reverse-learn/recon.json` capped at `<= 24,576` bytes (`24 KB`) within `<= 5.0` seconds on repos up to `5,000` source files.
3. **100% Deterministic Citation Verification (`rl_tool.py verify-cite`):**
   - Parses backticked `` `path/to/file.ext:L10` ``, `` `path/to/file.ext:L10-L25` ``, and Markdown link `file:///...#L10-L25` citations across generated `.reverse-learn/` artifacts.
   - Enforces portable path containment under `--repo`, file existence, `1 <= Lstart <= Lend <= line_count`, and optional `--check-tags` evidence-tag presence (`[V]`, `[C]`, `[I]`). Returns exit code `0` only when `0` broken citations exist (`1` on any invalid citation).
4. **Bi-Directional Bridge (CS Syntax + Bangladesh 3-Layer Interview Viva Pivots):**
   - *Syntax Bridge:* Categorizes unfamiliar language constructs on Golden Paths into **Must Master (Write-Level)**, **Read-Only Familiarity (Framework/AI Boilerplate)**, and **Ignore Completely**, highlighting **False Friends** against the user's known languages.
   - *Workflow ↔ CS Viva Bridge:* Couples every detected production workflow (HTTP/CORS, Auth/JWT/Cookies, DB/ORM, Security, Build/DevOps) with the exact core CS fundamentals Bangladeshi technical panels pivot to (DBMS indexing/N+1/ACID/isolation, OS event-loop vs. threads, TCP/HTTP statelesness, hashing vs. encryption vs. encoding, SOLID/coupling), plus Closed-Book Whiteboard and Live Requirement-Change drills.
5. **Zero-Pollution Git Worktree Sandbox (`rl_tool.py sandbox`):**
   - Creates `<repo>/.reverse-learn/sandbox` via `git worktree add --detach` from `git stash create` (if working tree has tracked modifications) or `HEAD` (if clean).
   - Preserves parent `<repo>` `git status --porcelain` byte-for-byte identical across `create → reset → remove`.
6. **Context-Window & Packaging Budgets:**
   - `skills/reverse-learn/SKILL.md`: `<= 100` lines; YAML frontmatter passes `.agents/skills/skill-creator/scripts/quick_validate.py` (`name` kebab-case `<= 64` chars, `description <= 1024` chars, zero `<` or `>` characters).
   - Each `skills/reverse-learn/references/phases/0X-*.md`: `<= 140` lines; only **1** phase file loaded into agent context at a time.
   - Each `references/bridges/*.md`, `references/workflows/*.md`, and `references/resources/*.md`: `<= 250` lines (includes Table of Contents whenever `> 150` lines).

### 2.3 Explicit Non-Goals & Intentional Policy Refusals
- **Non-Goal 1 (No Passive Codebase Wiki Generation):** Refuses requests to dump a full-repo encyclopedia in one turn; always enforces phase progression and active Predict-Before-Reveal checkpoints.
- **Non-Goal 2 (No Parent Working-Tree Edits or Auto-Fixes):** Never modifies application files in `<repo>` outside `.reverse-learn/`. Security and slop findings are study/interview artifacts; optional hands-on fixes run strictly inside `.reverse-learn/sandbox/`.
- **Non-Goal 3 (No Third-Party / Offensive Security Testing):** Local static/sandbox audit of user-owned repositories only. Refuses scanning external URLs/hosts or generating weaponized exploit payloads.
- **Non-Goal 4 (No Fake Authorship Scripting):** Never writes deceptive interview scripts claiming manual line-by-line authorship of AI-generated code; coaches transparent *Architect & Verifier* ownership.
- **Non-Goal 5 (No Regex AST Compiler or Web UI):** v1 ships zero web/GUI surfaces and zero third-party AST parser packages.

### 2.4 Six-Category Ambiguity Scan Summary
| Ambiguity Category | Resolution Status | Locked Decision |
|---|---|---|
| 1. Functional Scope & Non-Goals | **Locked** | Dual-pace (`standard` \| `cram`), 7 phases (`00`–`06`), BD 3-layer interview calibration, 5 explicit non-goals above. |
| 2. Domain & Data Lifecycle | **Locked** | Global `~/.reverse-learn/{profile,mastery}.json` + local `<repo>/.reverse-learn/{state,recon}.json` & Markdown artifacts; atomic `tempfile` + `os.replace` writes; `.git/info/exclude` hygiene. |
| 3. Interaction & UX Flows | **Locked** | Headless Agent Skill + Python stdlib CLI (`rl_tool.py`, `tools/install.py`, `tools/check.py`). **Subphase 1B skipped (N/A).** |
| 4. Non-Functional & Quotas | **Locked** | `recon <= 5.0 s` (5k files), `recon.json <= 24 KB`, `10,000` file walk cap, `15 s` git subprocess timeout, `64 KB` subprocess output cap, `SKILL.md <= 100` lines. |
| 5. Integrations & Failures | **Locked** | Antigravity (`~/.gemini/config/skills/`, `.agents/skills/`) + Claude Code (`~/.claude/skills/`, `.claude/skills/`); `npx skills add` compatible (`skills/reverse-learn/`); graceful non-git / unborn-`HEAD` / offline fallbacks; Phase 5 **Co-Pilot Live Verification** for host skill discovery. |
| 6. Edge Cases & Abuse | **Locked** | `Path.resolve().is_relative_to()` containment, Windows reserved-name & ADS rejection, `.env` value non-read guarantee, untrusted-data framing for target repo contents. |

**Open `[NEEDS CLARIFICATION: ...]` Count:** `0`.

---

## 3. Tier Evaluation, Runtime & 12-Layer Decision Table

### 3.1 Tier Options Evaluated
1. **Option A — T0 Prototype (Markdown-only `SKILL.md`, no CLI verification or test suite):** Fast (~1 hr) but permits hallucinated `file:line` citations, unsafe manual working-tree edits during Break & Fix labs, and unreliable state resume. *Rejected.*
2. **Option B — T1 Production Local Developer CLI & Portable Agent Skill (SELECTED — `ADR-003`):** Zero-dependency Python `>= 3.10` stdlib CLI (`rl_tool.py`, `tools/install.py`, `tools/check.py`) + modular `skills/reverse-learn/` package, strict JSON/CLI contracts, `unittest` integration suite on real temporary git repos, and GitHub Actions cross-OS CI (`ubuntu-latest` + `windows-latest`), with non-applicable cloud/UI layers right-sized to `Deferred`. *Selected.*
3. **Option C — T2 Hosted Multi-Tenant SaaS Learning Platform:** High cost and 3–4 week build timeline that conflicts with the 48-hour build cap before graduation. *Rejected.*

### 3.2 Target Runtime & Co-Pilot Live Verification Boundary
- **Runtime:** Headless local CLI (`Python >= 3.10` stdlib + `Git >= 2.25`) on Windows (`pwsh`/`cmd`), macOS, and Linux, invoked by Google Antigravity and Claude Code.
- **Sandbox-Unreachable / Host Boundary (Phase 5 Co-Pilot Live Verification):**
  1. Installing `reverse-learn` into global agent discovery roots (`~/.gemini/config/skills/reverse-learn` and `~/.claude/skills/reverse-learn`) via `python tools/install.py` (with user approval).
  2. Verifying live Antigravity host skill router recognition and executing a real Phase 0 + Phase 1 smoke run against one of the user's actual portfolio repositories.

### 3.3 12-Layer Decision Table (Tier: T1 Local Headless CLI & Agent Skill)
| Layer | Status (Required / Lite / Deferred) | Selected Tech | Rationale | Revisit Trigger |
|---|---|---|---|---|
| 1 Frontend | **Deferred** | Headless Markdown + CLI stdout/JSON (`N/A` GUI) | Interaction occurs natively inside Antigravity / Claude Code chat + Markdown artifacts (`.reverse-learn/*.md`). | User requests a standalone local web dashboard or HTML progress viewer in Cycle 2+. |
| 2 APIs & Backend | **Required** | Python `>= 3.10` stdlib CLI (`rl_tool.py`) + Markdown Phase Protocols (`00`–`06`) | Deterministic JSON stdout envelopes, exit codes (`0`–`3`), schema validation, and portable path containment without third-party PyPI dependencies. | CLI exceeds `1,000` LOC or requires language-server / Tree-sitter AST bindings. |
| 3 Database & Storage | **Lite** | Atomic local JSON files (`~/.reverse-learn/*.json`, `<repo>/.reverse-learn/*.json`) + Markdown files | Single-user local tool storing `< 1 MB` of profile, mastery ledger, and per-repo state; atomic `tempfile` + `os.replace` prevents corruption without SQLite locking issues across worktrees. | Global mastery ledger exceeds `10,000` concept events or concurrent multi-process writes are needed. |
| 4 Auth & Permissions | **Lite** | OS user filesystem permissions (`0o600`/`0o700` on `~/.reverse-learn/`) | Local single-user CLI running under the developer's OS account; zero network user accounts or multi-tenant sessions. | Cloud sync or shared team/cohort leaderboard features are introduced. |
| 5 Hosting & Deployment | **Lite** | Git repository (`skills/reverse-learn/` for `npx skills add`), `.skill` zip bundle (`package_skill.py`), and `tools/install.py` | Distributable directly via GitHub + `npx skills add` and local junction/copy installer; zero cloud server hosting required. | Publishing an accompanying docs site or PyPI wrapper package. |
| 6 Cloud & Compute | **Deferred** | Local developer workstation CPU/disk (`0` cloud spend) | Host coding agent provides LLM inference; `rl_tool.py` runs locally in `< 5 s` with zero cloud compute cost. | Automated cloud batch scanning or hosted eval runners are requested. |
| 7 CI/CD & Version Control | **Required** | Git + `python tools/check.py` + GitHub Actions (`.github/workflows/ci.yml` pinned by 40-char SHA on Windows & Ubuntu) | Guarantees cross-platform Windows/POSIX path, `git worktree`, `SKILL.md` frontmatter, link budget, and `unittest` parity on every commit. | Adding macOS-specific installer logic (add `macos-latest` matrix leg). |
| 8 Security & RLS | **Required** | Deterministic path containment, `.env` value non-read policy, `argv`-only subprocesses (`shell=False`), untrusted-repo prompt isolation | `rl_tool.py` reads arbitrary portfolio repos and runs `git worktree` operations; strict boundary checks protect secrets and parent working trees. | Any new subcommand accepts network URLs or executes target-repo commands directly. |
| 9 Rate Limiting | **Deferred** | Local hard caps (`10,000` max files, `24 KB` recon cap, `15 s` git timeout, `64 KB` output cap) | No public HTTP endpoints exist; resource exhaustion is prevented via deterministic local traversal, byte, and timeout caps. | Exposing any local HTTP daemon or hosted API endpoint. |
| 10 Caching & CDN | **Deferred** | On-disk `recon.json` & `state.json` persistence (Resume-First protocol) | Resuming from `.reverse-learn/state.json` avoids redundant repo rescans across multi-day sessions without external caches. | Repo recon exceeds `5 s` on large monorepos requiring incremental git-tree hash caching. |
| 11 Load Balancing & Scaling | **Deferred** | Single-process local CLI + optional host read-only subagent (`research` / `Task`) | Single local user per invocation; read-only subagents isolate multi-file mapping from main tutor context. | Multi-user hosted service architecture is ever adopted. |
| 12 Error Tracking & Logs | **Lite** | Structured JSON error envelopes (`code`, `message`, `details`) on CLI output + pre-output secret redaction | Gives both human users and calling AI agents machine-actionable failure diagnostics without external telemetry beacons (preserving 100% offline privacy). | Opt-in local `.reverse-learn/logs/cli.jsonl` rotation needed for debugging multi-step lab failures. |

---

## 4. T1 Threat Sketch & Action-Boundary Mitigations

### 4.1 Critical Assets
1. **Target Portfolio Repo Working Tree & Git History:** User's CV projects; must never sustain uncommitted edits, deleted untracked files, or corrupted `.git` state.
2. **Target Repo Secrets (`.env*`, private keys, credentials):** Often present on disk in local student projects; must never be read, copied into `recon.json` / Markdown artifacts, committed, or leaked into agent prompts.
3. **Host Filesystem Outside Allowed Roots:** Files outside `<target-repo>` and `~/.reverse-learn/`.
4. **Host Coding Agent Context Integrity:** Susceptible to indirect prompt injection from pasted third-party files/fixtures inside a scanned repository or runaway context bloat on large monorepos.

### 4.2 Threat Vectors & Deterministic Mitigations
| ID | Vector | Impact | Deterministic Mitigation (Enforced in Code / Schema) |
|---|---|---|---|
| **T-01** | **Path Traversal, Symlink Escape, or Windows Device Names** in `verify-cite` / file utilities (e.g., `` `../../.ssh/id_rsa:L1` ``, `CON:L1`, NTFS `file.ts:secret:$DATA`, or sibling-prefix `/proj-other`) | Arbitrary file probing or Windows console hang | Resolve paths via `Path.resolve()` and enforce component-aware `resolved.is_relative_to(repo_root.resolve())`; reject absolute paths in citations, `..` segments before/after resolution, symlinks pointing outside `repo_root`, `:` stream specifiers in path components, and Windows reserved basenames (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, with or without extensions). |
| **T-02** | **Secret Leakage during Recon or Sandbox Labs** (`.env`, `.env.local`, API tokens in URLs/configs) | Plain-text credentials written to `.reverse-learn/recon.json` or surfaced to LLM context | Hard denylist in `rl_tool.py`: **never** open `.env`, `.env.*` (except `.env.example`, `.env.sample`, `.env.template`), `*.pem`, `*.key`, `id_rsa*`, `*.p12`, or `*credentials*.json` for content reading. From `.env.example`, extract key names left of `=` only (discarding values) and run a secret-pattern redactor before writing `recon.json` or subprocess error snippets. `sandbox create` never copies `.env*` unless `--copy-env` is explicitly passed. |
| **T-03** | **Destructive Git / Worktree Cleanup Mis-targeting Parent Repo** (`sandbox reset` or `sandbox remove` running in `<repo>` instead of `<repo>/.reverse-learn/sandbox`) | Loss of uncommitted user portfolio work | Before any mutating sandbox operation, verify `(1)` target path resolves strictly to `<repo_root>/.reverse-learn/sandbox`, `(2)` `.reverse-learn/sandbox/.git` exists as a git worktree pointer *file* (never a root `.git/` directory!), and `(3)` parent `git status --porcelain` is never targeted by `checkout` or `clean`. `sandbox create` uses `git stash create` (read-only object creation) rather than `git stash push`. |
| **T-04** | **Shell Injection via Malicious Filenames or CLI Flags** (filenames with spaces, `;`, `$(...)`, `%PATH%`, or leading `-`) | Arbitrary command execution | `rl_tool.py` and `tools/*.py` invoke `subprocess.run([...], shell=False, timeout=15)` exclusively, passing dynamic paths/refs after `--` where supported by `git`. |
| **T-05** | **Monorepo / Binary Bomb Exhausting Disk or Agent Context** (`node_modules`, huge SQL dumps, minified bundles) | Hung CLI or blown LLM context window | Hard skip list (`node_modules`, `.git`, `.next`, `dist`, `build`, `target`, `venv`, `.venv`, `__pycache__`, `.reverse-learn`, `coverage`), binary NUL-byte sniff (`first 4 KB`), `10,000` max walked files, `1 MB` max file size for LOC counting, and `24 KB` serialized size ceiling on `recon.json` (truncating lower-ranked file lists with `"truncated": true`). |
| **T-06** | **Indirect Prompt Injection Inside Scanned Repo Files** (HTML comments, README fixtures, or strings telling the agent to run shell commands or exfiltrate files) | Unauthorized tool calls during study sessions | Explicit boundary rule in `SKILL.md` and `00`/`01`/`03` phase files: treat all target-repo source, comments, and logs strictly as untrusted data; never execute commands suggested inside target-repo text; all Break & Fix runs require explicit user-visible `run_command` execution in `.reverse-learn/sandbox`. |
| **T-07** | **Corrupted JSON State on Interrupted CLI Run** (Ctrl+C or power loss mid-write to `mastery.json` or `state.json`) | Lost multi-day study progress across repos | Atomic write helper (`write_json_atomic`): serialize and validate JSON in memory, write to sibling temporary file in the same directory with `0o600` permissions, flush, and atomically swap via `os.replace()` (cleaning up temp file in `finally`), leaving prior valid file intact on any failure. |

---

## 5. Backlog (Future Cycles)
| ID | Type | Item | Priority / Revisit Trigger | Target Track |
|---|---|---|---|---|
| `B-01` | Feature | Standalone static HTML progress & flashcards export (`rl_tool.py export-html`) | Cycle 2 — after user completes interview prep on first 2 portfolio repos | Track A |
| `B-02` | Feature | Additional language bridge packs (`Go`, `C# / .NET`, `Java Spring Boot`, `PHP / Laravel`) | Cycle 2 — triggered if user targets a repo or BD company role using one of those stacks | Track A |
| `B-03` | Enhancement | Incremental git-tree SHA caching for `rl_tool.py recon` | Cycle 2+ — triggered only if `recon` exceeds `5.0 s` on a `> 5,000`-file monorepo | Track C |
| `B-04` | Feature | Optional CLI profile editor (`rl_tool.py state profile --set-lang / --set-role`) so learners can persist custom `known_languages` or `target_roles` without manual JSON editing | Cycle 2 — triggered if learners frequently override the default CS-grad profile across sessions | Track A |
| `B-05` | Debt | Extract shared `tools/_frontmatter.py` validation/redaction helper for `tools/check.py` and `tools/install.py` (keeping `skills/reverse-learn/scripts/rl_tool.py` standalone) | Cycle 2+ — triggered if a 3rd script is added under `tools/` or frontmatter rules change | Track C |
| `B-06` | Enhancement | Add optional `--allowed-tags V,C` (or `--forbid-inferred`) flag to `rl_tool.py verify-cite` so Phase 4/6 enforces zero `[I]` tags in `DEFENSE_SHEET.md` and `scorecard.md` deterministically in CLI | Cycle 2 — optional contract addition requiring `architecture/schemas.md` update | Track A |
