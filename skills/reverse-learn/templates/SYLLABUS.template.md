# Study Syllabus: <repo_name>

> **Evidence Rule:** If you include any source citation in this syllabus (e.g., `` `path/to/file.ext:L10-L25` [C] ``), place `[C]`, `[V]`, or `[I]` on the **same line, table row, list item, or paragraph**.

## Mode & T-Minus Plan
- **Repo:** `<repo_name>`
- **Mode:** `<standard | cram>`
- **Deadline:** `<YYYY-MM-DD | none (default 5-day plan)>`
- **Demo Runnable:** `<true | false | untested>` (run command: `<cmd or n/a>`)
- **Sandbox Mode:** `<ready (git worktree) | static-only fallback (no git commits)>`
- **Prior Mastered Concepts:** `<count>` collapsed into `[Transfer Check]` items (from earlier repos)

| Day / Window | Focus | Target Modules | Gate |
|---|---|---|---|
| `<Day 1>` | `<Boot, runtime, core flow>` | `M01` | `Predict + Lab + Mastery` |
| `<Day 2>` | `<Auth, data, CS pivots>` | `M02` | `Predict + Lab + Mastery` |

## Tier 0: Minimum Viable Defense
> *Finish these first (`standard` mode). Covers the core Golden Paths an interviewer drills in the first 10 minutes.*

| ID | Module Title | Golden Path / Pillars | Key Concepts & False Friends | Break & Fix Lab | Status | Score |
|---|---|---|---|---|---|---|
| `M01` | `<Runtime & Boot Glue>` | `<gp-slug / P1, P5>` | `<concept.slug>` | `<lab-slug or static>` | `unlocked` | `-` |
| `M02` | `<Auth & Session Lifecycle>` | `<gp-slug / P2>` | `<concept.slug>` | `<lab-slug or static>` | `locked` | `-` |

## Tier 1: Production Depth
> *Solidify data integrity, concurrency, AI-code security traps, and Decision Cards (`standard` mode).*

| ID | Module Title | Golden Path / Pillars | Key Concepts & False Friends | Break & Fix Lab | Status | Score |
|---|---|---|---|---|---|---|
| `M03` | `<Validated Write & DB Schema>` | `<gp-slug / P3>` | `<concept.slug>` | `<lab-slug or static>` | `locked` | `-` |
| `M04` | `<Security Findings & Refactors>` | `<DC-01..DC-04 / P4>` | `<concept.slug>` | `<lab-slug or static>` | `locked` | `-` |

## Tier 2: Stretch
> *High-leverage polish for top firms and live requirement-change rounds (`standard` mode).*

| ID | Module Title | Golden Path / Pillars | Key Concepts & False Friends | Break & Fix Lab | Status | Score |
|---|---|---|---|---|---|---|
| `M05` | `<Scaling, Trade-Offs & Mock Defense>` | `<All / P1-P5>` | `<concept.slug>` | `<optional>` | `locked` | `-` |

## 48-Hour Cram Blocks
> *Used **instead of** Tier 0/1/2 when in `cram` mode. Keep all 3 blocks active (no passive reading).*

| Block | ID | Duration | Active Focus | Deliverable / Gate | Status |
|---|---|---|---|---|---|
| 1 | `M01` | `45 min` | Golden Path traces + top False Friends (`LANGUAGE_TRIAGE.md`) | Redraw 1 sequence diagram from memory | `unlocked` |
| 2 | `M02` | `45 min` | Top 3–5 Decision Cards + AI weaknesses + CS Viva Pivots | Deliver 2-sentence honest pitch per card | `locked` |
| 3 | `M03` | `45 min` | Rapid-fire 3-Layer BD Interview Dojo + Closed-Book Whiteboard | Complete `dojo/scorecard.md` + `DEFENSE_SHEET.md` | `locked` |

- **Cram Skeleton Checkpoint:** Draft `.reverse-learn/DEFENSE_SHEET.md` with verified `[C]`/`[V]` citations only (zero `[I]` tags).
