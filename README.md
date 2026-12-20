![reverse-learn banner](docs/banner.jpg)

# reverse-learn

Turn a user-owned, AI-built software repository into an active, citation-verified CS-to-Production study course, end-to-end workflow tracer, isolated `git worktree` Break & Fix lab, and 3-layer technical interview defense simulator for **Google Antigravity** and **Claude Code**.

**Scripts index and verify; the agent explains and bridges; you predict and defend.**

## Prerequisites

- **Python >= 3.10** (standard library only — zero third-party runtime dependencies)
- **Git >= 2.25**
- Works on Windows (`pwsh`/`cmd`), macOS, and Linux
- Host coding agent: **Google Antigravity** or **Claude Code**

## Dual-Pace Modes

| Mode | Best For | Pace & Scope |
|---|---|---|
| `standard` *(Deep Mastery)* | 3–7 days per repository | Runs all 7 stages (`0`–`6`) with `<= 350`-word Predict-Before-Reveal teaching turns, CS-to-stack syntax bridges (`Java/C/C++/Python` to `JS/TS/React/Next.js`, `FastAPI/AsyncIO`, and `Rust/Tauri`) with False Friends, isolated `git worktree` Break & Fix labs, cross-repo spaced retrieval (`~/.reverse-learn/mastery.json`), and a 3-layer interview dojo (`>= 75%` readiness score). |
| `cram` *(48-Hour Interview Sprint)* | 2–3 hours per repository | Skips the initial diagnostic and optional sandbox labs unless requested. Produces `GOLDEN_PATHS.md`, `LANGUAGE_TRIAGE.md`, `WORKFLOW_AUDIT.md` with Decision Cards, a `3 x 45-min` Sprint `SYLLABUS.md`, rapid-fire Interview Dojo drills, and `DEFENSE_SHEET.md`. |

## 7-Stage Progression & State Layout

The skill loads one stage runbook at a time from [skills/reverse-learn/SKILL.md](skills/reverse-learn/SKILL.md):

| Stage | Focus | Primary Output / Gate |
|---|---|---|
| `0` | Calibrate & Recon | `profile.json`, `recon.json`, `state.json`, pace selection (`standard` \| `cram`) |
| `1` | Golden Paths & Slop Triage | `GOLDEN_PATHS.md` (verified citations + confirmed user-action paths) |
| `2` | Language Bridge | `LANGUAGE_TRIAGE.md` (Write / Read-Only / Ignore + False Friends) |
| `3` | Workflows & Audit | `WORKFLOW_AUDIT.md` + `cards/DC-*.md` (production pillars & CS viva pivots) |
| `4` | Syllabus / Cram Plan | `SYLLABUS.md` (dependency-ordered study blocks or `3 x 45-min` sprint) |
| `5` | Teach & Sandbox Lab | `modules/M*.md`, `mastery.json`, clean worktree Break & Fix lab |
| `6` | Interview Dojo | `dojo/question-bank.json`, `dojo/scorecard.md`, `DEFENSE_SHEET.md` |

Where state is stored:

- **Global across repos:** `~/.reverse-learn/profile.json` and `~/.reverse-learn/mastery.json` (cross-repo concept mastery and spaced-retrieval review schedule; override in scripts via `--home-dir` or `REVERSE_LEARN_HOME`).
- **Per repository:** `<target-repo>/.reverse-learn/` (`state.json`, `recon.json`, Markdown artifacts, `cards/`, `modules/`, `dojo/`, and temporary `sandbox/`). Added idempotently to `.git/info/exclude` without modifying tracked `.gitignore`.

## Installation

### 1. `npx skills` (once published to GitHub)

```bash
npx skills add zeedan27/reverse-learn --skill reverse-learn
```

### 2. Local Installer (`tools/install.py`)

Link the skill into both **Google Antigravity** (`~/.gemini/config/skills/reverse-learn`) and **Claude Code** (`~/.claude/skills/reverse-learn`) using symlinks (with Windows NTFS directory junction fallback), and verify that `SKILL.md` and `scripts/rl_tool.py --help` resolve cleanly:

```bash
python tools/install.py --target all --mode link --verify
```

Common options:

- `--target antigravity` or `--target claude` — install for a single host
- `--dest-root <custom_dir>` — install into a custom parent directory as `<custom_dir>/reverse-learn` (omit `--target` or pass a single host; `--target all` cannot be combined with `--dest-root`)
- `--mode copy` — standalone copy excluding root `evals/`, `__pycache__/`, `node_modules/`, `*.pyc`, and `.DS_Store`
- `--uninstall` — remove an installed link or `reverse-learn` directory (refuses to delete unrelated directories)

### 3. Portable `.skill` Archive

Build `.tmp/dist/reverse-learn.skill` (contains runtime skill files and excludes root `evals/`, `__pycache__/`, `node_modules/`, `*.pyc`, and `.DS_Store`):

```bash
# Bash / POSIX
PYTHONPATH=.agents/skills/skill-creator python -m scripts.package_skill skills/reverse-learn .tmp/dist
```

```powershell
# PowerShell
$env:PYTHONPATH=".agents/skills/skill-creator"; python -m scripts.package_skill skills/reverse-learn .tmp/dist
```

## Quick Start Prompts

Open any repository you own in Antigravity or Claude Code and prompt:

- **Deep study (`standard`):** `Use reverse-learn to help me master this repo from my Java/C++/Python background for a junior SWE interview.`
- **48-hour sprint (`cram`):** `Run reverse-learn in cram mode on this repo. My interview is in 48 hours.`
- **Resume a previous session:** `Resume reverse-learn on this repo and show my current status and due reviews.`

## Safety & Scope Boundaries

- **Read-only parent repository:** Never edits, deletes, or auto-fixes application files outside `.reverse-learn/`. Keeps `.reverse-learn/` in `.git/info/exclude` so your portfolio `git status` and diffs stay clean.
- **Secret non-read policy:** During scanning and citation checks, never opens `.env`, `.env.*` (except `.env.example`, `.env.sample`, and `.env.template`, which extract variable names left of `=` only), `.envrc`, `.npmrc`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, `id_ecdsa*`, `*.p12`, `*.pfx`, or `*credentials*.json`/`.yaml`/`.yml`. CLI error output redacts secret patterns before printing.
- **Isolated `git worktree` sandbox:** `rl_tool.py sandbox create` mounts `.reverse-learn/sandbox` from `HEAD` or captures uncommitted tracked edits via `git stash create` without altering the parent working tree. `reset` and `remove` verify the `.git` worktree pointer file before mutating or removing the sandbox. Repo-root `.env*` files are not copied into the sandbox unless `--copy-env` is explicitly passed (never printed).
- **Deterministic citation checks & untrusted data:** `rl_tool.py verify-cite` enforces repository path containment, file existence, valid line ranges, and optional evidence-tag checks (`[V]`, `[C]`, `[I]`). Target-repo code, comments, READMEs, and logs are treated strictly as untrusted data, never executable instructions.
- **Explicit refusals:** Refuses one-shot passive repo encyclopedia dumps, direct source-file edits/auto-fixes, external URL or offensive security scanning, and fake manual-authorship interview scripts (coaches transparent *Architect & Verifier* ownership).

## Architecture

![reverse-learn system architecture](docs/architecture.svg)

*`Host Coding Agent` invokes `SKILL.md` (loading one active phase runbook at a time), which delegates deterministic repo scanning, citation verification, isolated `git worktree` Break & Fix sandboxes, and cross-repo Leitner mastery state to `rl_tool.py` without mutating the parent repository.*

## Repository Layout & Deterministic CLI

```text
skills/reverse-learn/          # Portable skill package (SKILL.md, scripts/, references/, templates/, evals/)
├── SKILL.md                   # Entry point & stage router
└── scripts/rl_tool.py         # Zero-dependency Python 3.10+ stdlib CLI helper
tools/
├── install.py                 # Cross-host installer (link/junction, copy, uninstall, verify)
└── check.py                   # Canonical quality gate (frontmatter, budgets, links, compileall, unittest)
tests/                         # Automated unittest suite
```

### `rl_tool.py` Subcommands

Invoke via `python skills/reverse-learn/scripts/rl_tool.py <subcommand> --help` (or `<skill_dir>/scripts/rl_tool.py` once installed):

| Subcommand | Purpose |
|---|---|
| `recon --repo <path>` | Scan repo metadata/manifests/git hotspots and write `.reverse-learn/recon.json` (`<= 24 KB`). |
| `verify-cite --repo <path> --target <path>` | Read-only check of source citations and optional `--require-citations` / `--check-tags`. |
| `sandbox <create\|status\|reset\|remove> --repo <path>` | Manage the isolated git worktree under `.reverse-learn/sandbox` (`create` accepts optional `--lab-id <slug>` and `--copy-env`). |
| `state <init\|show\|update\|mastery> --repo <path>` | Manage `~/.reverse-learn/{profile,mastery}.json` and `.reverse-learn/state.json`. |

For non-`--help` invocations, `rl_tool.py`, `tools/install.py`, and `tools/check.py` return structured JSON envelopes on `stdout` (exit `1` applies to `rl_tool.py verify-cite` and `tools/check.py`; `tools/install.py` uses `0`, `2`, `3`):

| Exit Code | Meaning |
|---|---|
| `0` | Success (`"ok": true`) |
| `1` | Domain validation failed (e.g., broken citations or quality check failure) |
| `2` | Invalid arguments, unsafe/escaping path, schema mismatch, or corrupt state |
| `3` | Environment, missing repository, git precondition, timeout, or I/O error |

## Local Verification

```bash
# Full quality gate (frontmatter, budgets, eval schema, links, compileall, all tests incl. 5,000-file recon benchmark)
python tools/check.py

# Fast check (RL_FAST_CHECK=1 with concurrent test modules)
python tools/check.py --fast

# Static checks only (skips unittest)
python tools/check.py --lint-only

# Direct unittest run
python -m unittest discover -s tests -p "test_*.py" -v
```
