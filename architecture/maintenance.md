# Maintenance & Operations Runbook

> **Status:** Finalized (Cycle 1 — Phase 5, Step 5.6). Mirrors production reality for `reverse-learn` (`Tier 1 Local Headless CLI & Cross-Agent Skill Package`).
> **Authoritative Siblings:** Schemas & CLI envelopes live in `architecture/schemas.md`; CLI engine rules in `architecture/cli-engine.md`; CI & installer contracts in `architecture/tooling-and-ci.md`; ADRs in `architecture/decisions.md`; 12-Layer Decision Table & Backlog in `findings.md`.

---

## 1. Installation & Update Runbook

### 1.1 Prerequisites
- **Python `>= 3.10`** (standard library only at runtime — `0` third-party PyPI dependencies)
- **Git `>= 2.25`** (`git worktree` support)
- **Dev/CI-only dependency:** `PyYAML==6.0.3` (required only by `.agents/skills/skill-creator/scripts/quick_validate.py` and `package_skill.py`)

### 1.2 Installation Methods
1. **Local Cross-Host Installer (Recommended for Active Development):**
   ```bash
   # Link into both Antigravity and Claude Code + verify SKILL.md & rl_tool.py --help
   python tools/install.py --target all --mode link --verify

   # Standalone copy (excludes evals/, __pycache__/, node_modules/, *.pyc, .DS_Store)
   python tools/install.py --target all --mode copy --verify

   # Custom discovery root (single target or omit --target)
   python tools/install.py --dest-root <custom_dir> --mode copy --verify
   ```
2. **GitHub Distribution (`npx skills`):**
   ```bash
   npx skills add zeedan27/reverse-learning-skill --skill reverse-learn
   ```
3. **Portable `.skill` Archive (`skill-creator` Packager):**
   ```bash
   # POSIX / Bash
   PYTHONPATH=.agents/skills/skill-creator PYTHONUTF8=1 python -m scripts.package_skill skills/reverse-learn .tmp/dist

   # Windows PowerShell
   $env:PYTHONPATH=".agents/skills/skill-creator"; $env:PYTHONUTF8="1"; python -m scripts.package_skill skills/reverse-learn .tmp/dist
   ```
   Produces `.tmp/dist/reverse-learn.skill` (`17` runtime files; excludes `evals/` and `__pycache__/`).

### 1.3 Updating an Existing Installation
- **`--mode link` installs:** Pull the latest commit (`git pull`) and run `python tools/check.py` followed by `python tools/install.py --target all --mode link --verify` (returns `status: "unchanged"`, `verified: true`).
- **`--mode copy` installs:** Pull the latest commit, run `python tools/check.py`, then re-run `python tools/install.py --target all --mode copy --verify`. The installer stages a sibling backup, verifies the new copy, and automatically restores the prior installation if `--verify` fails.
- **CI/CD Enforcement:** Every push to `main`/`master` and pull request runs `.github/workflows/ci.yml` (40-char SHA-pinned `actions/checkout` & `actions/setup-python`, `permissions: contents: read`, `ubuntu-latest` + `windows-latest` × Python `3.10` & `3.13`). For team/PR workflows, enable GitHub branch protection requiring all `Verify` matrix legs to pass before merge.

---

## 2. Cross-Host Compatibility Matrix

| Host | Global Discovery Root | Project Discovery Root | Default Link Mode | Verified Behavior |
|---|---|---|---|---|
| **Google Antigravity** | `~/.gemini/config/skills/reverse-learn` | `.agents/skills/reverse-learn` | Symlink (Windows NTFS `mklink /J` junction fallback if symlink privilege unavailable) | `SKILL.md` indexed in `<skills>` without BOM/ASCII/frontmatter errors; `rl_tool.py` runs under host Python `>= 3.10`. |
| **Claude Code** | `~/.claude/skills/reverse-learn` | `.claude/skills/reverse-learn` | Symlink (Windows NTFS `mklink /J` junction fallback) | `SKILL.md` discovered cleanly; `--mode copy` available if host disables symlinks. |

- **Windows Encoding Note:** `skills/reverse-learn/SKILL.md` must remain strictly UTF-8 no-BOM, LF, and ASCII-only (`ord < 128`) so `quick_validate.py` never fails under default Windows `cp1252`. `tools/check.py` passes `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8` to validator subprocesses.
- **Python `3.10` Parity Note:** `skills/reverse-learn/scripts/rl_tool.py` uses `datetime.timezone.utc`, a stdlib TOML fallback when `tomllib` is absent, and a single-pass iterative RFC 8259 JSON parser (`MAX_JSON_NESTING_DEPTH = 4096`) to match Python `3.10`–`3.14` identically.

---

## 3. Post-Deploy Rollback Procedure & Numeric Criteria

### 3.1 Numeric Rollback Triggers (Immediate Rollback Required)
Roll back immediately if **any** of the following thresholds trip against the verified Cycle 1 baseline:
- **Quality Gate:** `python tools/check.py` exits non-zero (`> 0` failed checks or `< 49` discovered tests passing).
- **Citation Integrity:** `rl_tool.py verify-cite` produces `>= 1` false pass on a missing file, out-of-range line, or repo-escaping path.
- **Recon Performance / Size Budget:** `rl_tool.py recon` exceeds `5.0 s` on the 5,000-file benchmark or emits `recon.json > 24,576` bytes.
- **Parent Repo Isolation:** Any `rl_tool.py` subcommand (`recon`, `verify-cite`, `sandbox`, `state`) alters parent `<repo>` `git status --porcelain` by `>= 1` byte or leaves `> 1` worktree after `sandbox remove`.
- **Secret Hygiene:** Any `.env*` secret byte is read or leaked into `recon.json`, `state.json`, or CLI error envelopes (`> 0` unredacted hits).

### 3.2 Rollback Steps
1. **Remove Global Skill Links/Copies (Leaves Source Intact):**
   ```bash
   python tools/install.py --target all --uninstall
   ```
   Confirm `ok: true` and verify `skills/reverse-learn/SKILL.md` remains intact in the repo. (If uninstalling a corrupted link manually, delete only the link/directory at `~/.gemini/config/skills/reverse-learn` and `~/.claude/skills/reverse-learn`.)
2. **Revert Repository Commit:**
   ```bash
   git revert <bad-commit-sha>
   python tools/check.py
   ```
   Re-install the last known-good revision via `python tools/install.py --target all --mode link --verify`.
3. **Clean Up a Target Portfolio Repo (If Needed):**
   ```bash
   python skills/reverse-learn/scripts/rl_tool.py sandbox remove --repo <target-repo>
   ```
   Then delete `<target-repo>/.reverse-learn/` and (optionally) remove the `.reverse-learn/` line from `<target-repo>/.git/info/exclude`. Verify `git -C <target-repo> status --porcelain` is unchanged.
4. **Recover Corrupt Study State Without Losing Cross-Repo History:**
   Never run `state init --overwrite` blindly (it resets `profile.json`, `mastery.json`, and `state.json`). Inspect the specific JSON path named in `ERR_CORRUPT_STATE`, back it up, fix or remove only that file, and re-run `state show`.

---

## 4. Secret Hygiene & MCP Posture

- **Zero Runtime Secrets:** `reverse-learn` uses `$0` external APIs and requires zero `.env` keys (`.env.example` contains comments only). Never commit `.env*` files; `.gitignore` excludes `.env`, `.env.*` (`!.env.example`), `.tmp/`, `.worktrees/`, and `.reverse-learn/`.
- **Secret Rotation (`N/A` for Runtime):** No application secrets or OAuth tokens exist to rotate. If a developer's GitHub CLI (`gh`) token or CI secret is ever added in a future cycle, rotate via GitHub Settings and record the procedure here before enabling.
- **MCP Disconnection Posture:** `.agents/mcp_config.json` contains only the keyless, read-only remote `context7` documentation server (`https://mcp.context7.com/mcp`). Zero write-enabled database, cloud, or infrastructure MCP servers are connected to this repository.
- **Supply-Chain Pinning:** External build-time skill `.agents/skills/skill-creator` is pinned in `skills-lock.json` (`c82f95bc9d46711013adb11f692bcd915f559ce0`). Both GitHub Actions in `.github/workflows/ci.yml` are pinned to full 40-char commit SHAs.

---

## 5. Synchronized Deferred Layer Revisit Triggers & Future-Cycle Backlog

### 5.1 Deferred / Lite Infrastructure Layers (Synced with `findings.md` §3.3)
| Layer | Status | Revisit Trigger |
|---|---|---|
| **1 Frontend** | `Deferred` | User requests a standalone local web dashboard or HTML progress viewer in Cycle 2+. |
| **3 Database & Storage** | `Lite` | Global `mastery.json` exceeds `10,000` concept events or concurrent multi-process writes are needed. |
| **4 Auth & Permissions** | `Lite` | Cloud sync or shared team/cohort leaderboard features are introduced. |
| **5 Hosting & Deployment** | `Lite` | Publishing an accompanying docs site or PyPI wrapper package. |
| **6 Cloud & Compute** | `Deferred` | Automated cloud batch scanning or hosted eval runners are requested. |
| **9 Rate Limiting** | `Deferred` | Exposing any local HTTP daemon or hosted API endpoint. |
| **10 Caching & CDN** | `Deferred` | `recon` exceeds `5.0 s` on large monorepos requiring incremental git-tree hash caching. |
| **11 Load Balancing & Scaling** | `Deferred` | Multi-user hosted service architecture is ever adopted. |
| **12 Error Tracking & Logs** | `Lite` | Opt-in local `.reverse-learn/logs/cli.jsonl` rotation needed for debugging multi-step lab failures. |

### 5.2 Future-Cycle Backlog (Synced with `findings.md` §5)
- **`B-01` (Track A):** Standalone static HTML progress & flashcards export (`rl_tool.py export-html`).
- **`B-02` (Track A):** Additional language bridge packs (`Go`, `C# / .NET`, `Java Spring Boot`, `PHP / Laravel`).
- **`B-03` (Track C):** Incremental git-tree SHA caching for `rl_tool.py recon` if `> 5.0 s` on `> 5,000`-file monorepos.
- **`B-04` (Track A):** Optional CLI profile editor (`rl_tool.py state profile --set-lang / --set-role`).
- **`B-05` (Track C):** Extract shared `tools/_frontmatter.py` helper for `tools/check.py` and `tools/install.py` if a 3rd script is added under `tools/`.
- **`B-06` (Track A):** Optional `--allowed-tags V,C` flag on `rl_tool.py verify-cite` to enforce zero `[I]` tags in `DEFENSE_SHEET.md` / `scorecard.md` deterministically.
- **Schema Housekeeping Note (Next Track A Schema Sync):** Explicitly document in `architecture/schemas.md` (around line `157`) that unseen concepts initialize at Leitner box `1` (`+1d`) even when first scored at `level >= 2`.
