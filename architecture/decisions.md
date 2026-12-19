# Architecture Decision Records (ADR)

## ADR-001: Vetted External Skill — `anthropics/skills@skill-creator`
- **Date:** 2026-12-19
- **Status:** Accepted
- **Source:** `https://github.com/anthropics/skills.git` (`@skill-creator`), installed via `npx --yes skills add anthropics/skills@skill-creator -y`
- **Local Path:** `.agents/skills/skill-creator/`
- **Role:** Authoring, validating (`quick_validate.py`), packaging, and optimizing `reverse-learn`'s `SKILL.md` frontmatter and eval prompts during Specification & Build.
- **Static Vetting (S.C.O.P.E. Section 6):**
  - Provenance: Official `anthropics/skills` repository (`LICENSE.txt` present, 202 lines).
  - Size: `SKILL.md` is 485 lines (`< 500` limit).
  - Security scan across all 18 files: `0` zero-width/bidi Unicode characters; `0` hits for `git add .`, `ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL`, `enableAllProjectMcpServers`, `curl`, `wget`, `urllib`, or `requests.`.
  - Note on installer report: `Gen: Safe`, `Snyk: Low Risk`, `Socket: WARN/CRITICAL (gptAnomaly)`. Reviewed `SKILL.md` in full—standard instructional prose with no malicious directives, telemetry beacons, or credential harvesting.

---

## ADR-002: Standard `skills/reverse-learn/` Repository Layout
- **Date:** 2026-12-19
- **Status:** Accepted
- **Context:** `MASTER_PLAN.md` initially sketched `reverse-learn/` at the repository root, whereas the `skills` CLI ecosystem (`npx skills add <owner>/<repo> --skill reverse-learn`, evidenced by `skills-lock.json` `"skillPath": "skills/skill-creator/SKILL.md"`) and `skill-creator`'s `package_skill.py` (`skills/public/<my-skill>`) discover skills inside a `skills/<skill-name>/` directory.
- **Decision:** Place the portable skill package at `skills/reverse-learn/` (`SKILL.md`, `scripts/rl_tool.py`, `references/`, `templates/`, `evals/`), operational developer scripts at `tools/` (`install.py`, `check.py`), and automated seam/integration tests at `tests/`.
- **Consequences:** Works out-of-the-box with `npx skills add`, `package_skill.py` (`.skill` zip output, excluding `evals/`), Antigravity (`~/.gemini/config/skills/reverse-learn`), and Claude Code (`~/.claude/skills/reverse-learn`), while cleanly separating distributable skill files from build/test tooling.

---

## ADR-003: Tier 1 Local Headless CLI & Zero-Dependency Python 3.10+ Stdlib Stack
- **Date:** 2026-12-19
- **Status:** Accepted
- **Context:** The user has a ~1-month graduation deadline and needs deterministic guarantees (zero hallucinated `file:line` citations, safe `git worktree` Break & Fix labs, cross-repo mastery persistence) across Windows, macOS, and Linux without spending weeks building a regex AST compiler or requiring `pip install` inside target portfolio repos.
- **Decision:** Lock **Tier 1 (T1 Production Local Headless CLI & Portable Agent Skill)** using **Python `>= 3.10` standard library only** (`unittest` for automated testing, `json`/`pathlib`/`subprocess`/`argparse` for `rl_tool.py`) + **Git `>= 2.25`** + modular Markdown phase/bridge references. Non-applicable web/cloud infrastructure layers (1, 6, 9, 10, 11) are marked `Deferred` with explicit revisit triggers in `findings.md`.
- **Consequences:** Zero external runtime dependencies, zero API cost, instant portability on any developer machine with Python + Git, and full T1 rigor on CLI contracts, path containment, secret hygiene, and real-git seam tests.
