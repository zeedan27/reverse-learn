# Reverse-Learn: Definitive Architecture & Implementation Blueprint

> **Independent Architectural Decision Record & Master Specification**
> **Target Platforms:** Google Antigravity (`~/.gemini/config/skills/reverse-learn` & `.agents/skills/reverse-learn`) + Claude Code (`~/.claude/skills/reverse-learn` & `.claude/skills/reverse-learn`)
> **Primary Calibration:** Final-month CS graduate (Java, C, C++, Python academic baseline) preparing AI-built portfolio repositories for hyper-competitive technical interviews (specifically calibrated for the Bangladesh SWE job market).

---

## 1. Executive Verdict: Independent Critique of Prior Proposals

### 1.1 Google AI Mode Proposal — Verdict: *Right Problem Framing, Fragile Execution*
* **What it got right:** Identified the "Black-Box Portfolio" problem, the *CS-to-Production Language Bridge* (`Must Master / Read-Only / Skip`), the *5 Beyond-Language Technical Pillars*, programmer-transition speedruns (*Learn X in Y Minutes*, *OWASP Cheat Sheets*, *roadmap.sh*), and `USER_PROFILE` calibration.
* **Where it fails in practice:**
  1. **Passive Textbook Trap:** Left as pure prompt instructions, an LLM still generates long explanatory essays. Reading an AI essay about AI-written code produces the illusion of competence ("makes sense while reading") followed by total blank-out when an interviewer asks a follow-up question.
  2. **Unverified Citations & Hallucinated Line Numbers:** Asking an LLM in prose to "link every concept to exact file and line numbers" without a deterministic verification script causes drifted or fabricated line citations.
  3. **Unsafe Mutation Advice:** Telling a user to "comment out line 42 on a scratch branch" inside a portfolio repo without automated `git worktree` isolation risks dirty commits and broken demos right before interviews.

### 1.2 Sonnet's 624-Line Plan — Verdict: *Brilliant Pedagogy, Dangerous Over-Engineering*
* **What we KEEP from Sonnet (High-Leverage Wins):**
  1. **Active Prediction Before Explanation:** The learner predicts behavior or traces data before seeing the explanation.
  2. **Honest AI-Era Ownership ("Architect & Verifier"):** Never coach fake line-by-line authorship; train confident architectural ownership, verification, and critique via **Decision Cards** and a **1-Page Defense Sheet**.
  3. **False-Friends Language Catalogue:** Focusing on constructs that *look* like Java/C++/Python but behave differently at runtime (`interface` erasure, eager `Promise`, single-threaded event loop, lexical `this`, structural typing).
  4. **Slop / Dead-Code Filtering to *Shrink* the Syllabus:** Identifying dead AI boilerplate so the learner skips studying garbage and uses it as an answer to *"What would you refactor?"*
  5. **Isolated `git worktree` Sandbox + `.git/info/exclude` + Global Cross-Repo Mastery Ledger.**
* **What we CUT or REDESIGN from Sonnet (Procrastination & Fragility Traps):**
  1. **KILL: Building a Regex Static-Analysis Compiler (`9 Python scripts + 250-node hardcoded YAML AST detectors + 3 planted-bug fixture repos + weekly GitHub Actions CI`).**
     * *Why:* You graduate **next month**. Hand-authoring regex AST detectors in Python stdlib for TypeScript, React, Next.js App Router, FastAPI, Prisma, Supabase, and MongoDB will burn 3 weeks debugging false positives—and regex *still* cannot reliably trace middleware chains or IDOR bugs. Meanwhile, the host coding agent *already* has `ripgrep` search + exact line-numbered file readers (`read_file`).
     * *Decision:* **Scripts Index & Verify; Agents Analyze.** Replace 9 brittle scripts with **one** zero-dependency, ~300-line cross-platform Python CLI (`scripts/rl_tool.py`) handling the 4 deterministic tasks LLMs actually fail at: fast repo/manifest/git-churn indexing (`recon`), mathematical `file:Lstart-Lend` citation validation (`verify-cite`), safe `git worktree` lifecycle (`sandbox`), and JSON state/mastery persistence (`state`).
  2. **REDESIGN: Mandatory Live Middleware Injection (`trace.py` Lifecycle Tape) Before Teaching.**
     * *Why:* Injecting custom logging middleware into arbitrary Next.js Edge / Vite / FastAPI apps on Windows frequently breaks builds or fails when an old portfolio repo's free-tier cloud DB (Supabase/Neon/Atlas) is paused.
     * *Decision:* Separate **Static Verified Code Trace (`[C]` exact `file:line` hop chain + Mermaid sequence diagram)**—which works on 100% of repos in 60 seconds—from **Optional Live Sandbox Trace (`[V]` via existing dev server / `curl` / browser network check)**. If a repo fails to run locally, flag a **"Demo Readiness Alert"** (with a dedicated fix-it checklist) without blocking architectural study today.
  3. **REDESIGN: Rigid Single-Speed Micro-Gating.**
     * *Why:* Forcing 70% quiz gates + mandatory worktree labs on every sub-module breaks down when a company calls on Tuesday for a Thursday technical interview.
     * *Decision:* Ship a **Dual-Pace Engine**: **`Deep Mastery Mode`** (3–7 days/repo, full Predict $\rightarrow$ Lab $\rightarrow$ Dojo gates) and **`48-Hour Interview Cram Mode`** (2–3 hours/repo, Golden Paths + Decision Cards + AI Weaknesses + Rapid-Fire Interview Grilling). Both modes remain strictly *active*—never a passive wall of text.
  4. **FIX: Outdated Antigravity Specs & Over-Closed Resource Registry.**
     * Use verified Antigravity discovery paths (`~/.gemini/config/skills/reverse-learn/` globally, `.agents/skills/reverse-learn/` per workspace) and native subagent delegation (`research` subagent for read-only mapping) alongside Claude Code compatibility (`~/.claude/skills/reverse-learn/`).
     * Upgrade the static 20-link resource list to a **3-Tier Grounded Resource Protocol** that uses live documentation MCP tools (`context7` when installed) + curated programmer-transition hubs + explicit search queries (zero guessed deep URLs).

---

## 2. The Missing Dimension: The Bangladesh SWE Interview Reality

Neither prior AI accounted for how technical interviews actually operate in Bangladesh's hyper-competitive junior/fresh-grad market (product firms, offshore R&D engineering centers, fintechs, and top local software houses).

### 2.1 How Interviewers Grill AI-Built Projects Today
Interviewers in Bangladesh **already assume you used AI** (Cursor, Claude, Antigravity, ChatGPT). Using AI does not disqualify you. **Being unable to trace the workflow or answer the underlying CS fundamentals disqualifies you immediately.**

Panels consistently run a **3-Layer Drill-Down** on your CV projects:
1. **Layer 1 — End-to-End Workflow Trace ("Walk Me Through X"):**
   * *"When a user clicks Login / Checkout / Upload in your app, trace every hop from the UI event to the database query and back. What headers travel? Where does validation happen? What status codes return on failure?"*
2. **Layer 2 — The "Repo $\rightarrow$ Core CS Fundamentals" Pivot (The #1 Eliminator):**
   * Bangladeshi interview panels rarely keep project questions purely about framework trivia—they **pivot directly from your repo into university CS fundamentals (DBMS, Networking, OS/Concurrency, OOP/Design)**:
     * *Your repo uses Prisma / SQL / MongoDB* $\rightarrow$ Indexing (B-Tree), N+1 queries, ACID transactions, race conditions (double-submit/lost update), normalization vs. denormalization.
     * *Your repo uses JWT / Sessions / OAuth* $\rightarrow$ Stateless vs. stateful HTTP, hashing (+ salt/work-factor) vs. encryption vs. encoding (*"Is a JWT payload encrypted?"*), `401` vs. `403`, XSS vs. CSRF.
     * *Your repo uses `async/await` in Node.js or FastAPI* $\rightarrow$ Single-threaded Event Loop & non-blocking I/O vs. Java/C++ OS multi-threading, blocking the event loop, connection pooling.
     * *Your repo has folders/services* $\rightarrow$ Separation of concerns, Dependency Injection, SOLID trade-offs, where coupling exists.
3. **Layer 3 — Live Requirement Change & Edge-Case Defense:**
   * *"Right now any authenticated user hits `/api/items/[id]`. What happens if User A passes User B's ID? If we add Admin approval or pagination tomorrow, which exact files change?"*
   * *Note:* Many local on-site interviews happen **closed-laptop with pen and paper**. If you can only recognize code while staring at VS Code, you fail. You must be able to **draw the box-and-arrow sequence from memory**.

### 2.2 Architectural Consequence: The Dual Bridge
`reverse-learn` therefore implements a **Bi-Directional Bridge**:
* **Bridge A (Known CS $\rightarrow$ Unfamiliar Stack Syntax):** Uses Java/C++/Python mental models + False Friends to compress TypeScript/JS/React/FastAPI learning by 80%.
* **Bridge B (Repo Workflow $\rightarrow$ Core CS Viva/Interview Theory):** Every production workflow extracted from your repo explicitly links to and drills the exact DBMS, Networking, OS/Concurrency, and Security fundamentals interviewers pivot to. Studying one repo simultaneously prepares you for general technical rounds.

---

## 3. Core Design Invariants (Hard Rules in Root `SKILL.md`)

1. **Resume First, Never Re-Dump:** On trigger, check `.reverse-learn/state.json`. If present, display a 5-line dashboard (Mode, Current Phase/Module, Readiness Score, T-Minus Deadline, Next Action) and continue directly.
2. **Scripts Index & Verify; Model Explains; Learner Predicts:** Never invent file paths, line numbers, dependency versions, or counts. Every code citation (`path/to/file:L12-L28`) must come from an actual line-numbered read and pass `python scripts/rl_tool.py verify-cite`.
3. **Explicit Evidence Tags:**
   * `[V]` **Runtime-Verified** (observed by running a command, test, or dev server check).
   * `[C]` **Code-Cited** (verified directly in source lines and checked by `verify-cite`).
   * `[I]` **Inferred** (architectural intent or heuristic pattern not yet runtime-tested).
4. **Active Prediction Before Reveal:** Never output a multi-page passive tutorial. Present one focused mechanism or code trace anchor ($\le 350$ words), ask the learner to predict/trace first (offering a 2-step hint ladder if stuck), then reveal and bridge.
5. **Zero Working-Tree Pollution:** `.reverse-learn/` is excluded via `.git/info/exclude` (never modifying tracked `.gitignore`). All Break & Fix mutations execute exclusively inside `.reverse-learn/sandbox/` (`git worktree`) and clean up afterward.
6. **3-Tier Grounded Resources Only:** Never guess deep documentation URLs. Resolve via (1) live doc MCP (`context7`) / verified web lookup, (2) curated stable hubs in `references/resources/canonical-registry.md`, or (3) explicitly labeled `[Search Query]` strings.
7. **Honest AI-Era Ownership:** Never script fake claims of manual authorship. Train the **"Architect & Verifier"** stance: *"I designed the product flow, directed AI implementation, verified the auth/data boundaries, and here is the trade-off I would refactor for scale."*
8. **Token & Context Discipline:** Keep root `SKILL.md` under 100 lines. Load only **one** `references/phases/0X-*.md` file at a time. Delegate broad multi-file scanning to read-only subagents (`research` in Antigravity / `Task` in Claude Code) that write structured summaries to `.reverse-learn/` and return $< 250$ tokens to chat.

---

## 4. Packaging & Directory Architecture

### 4.1 Skill Repository Layout (`d:\Projects\reverse-learning-skill`)

```text
reverse-learning-skill/
├── MASTER_PLAN.md                           # This architectural specification
├── install.py                               # Cross-platform installer (Antigravity + Claude Code, copy or symlink/junction)
└── reverse-learn/                           # The portable skill package
    ├── SKILL.md                             # Lean entry point & router (<= 100 lines)
    ├── scripts/
    │   └── rl_tool.py                       # Zero-dependency Python 3.10+ deterministic helper CLI
    ├── references/
    │   ├── phases/
    │   │   ├── 00-calibrate-and-recon.md    # Profile + 5-probe diagnostic + fast automated repo scan + mode selection
    │   │   ├── 01-golden-paths.md           # 3-5 end-to-end feature traces + AI slop/dead-code triage
    │   │   ├── 02-language-bridge.md        # Write / Read-Only / Ignore triage + Java/C++/Python False Friends
    │   │   ├── 03-workflows-and-audit.md    # 5 Production Pillars + Repo->CS Theory Pivots + AI Security Audit
    │   │   ├── 04-syllabus-and-cram.md      # T-Minus Dependency Syllabus (Standard) OR 48h Sprint Pack (Cram)
    │   │   ├── 05-teach-and-lab.md          # Predict -> Reveal -> CS Pivot -> Git-Worktree Break & Fix loop
    │   │   └── 06-interview-dojo.md         # 3-Layer BD Interview Simulator + Closed-Book Whiteboard + Defense Sheet
    │   ├── bridges/
    │   │   ├── cs-to-js-ts-react.md         # Java/C++/Python -> JS, TypeScript, Node, React, Next.js
    │   │   ├── cs-to-python-web.md          # Academic Python -> FastAPI, AsyncIO, Pydantic, SQLAlchemy
    │   │   └── cs-to-rust-tauri.md          # C/C++ -> Rust ownership, Result/Option, Serde, Tauri IPC
    │   ├── workflows/
    │   │   └── pillars-security-cs-pivots.md # 5 non-language pillars, 15 AI-code security traps, BD CS theory pivots
    │   └── resources/
    │       └── canonical-registry.md        # 3-tier link policy + verified free programmer-transition hubs
    └── templates/
        ├── SYLLABUS.template.md             # Tiered study plan & module checklist
        ├── DECISION_CARD.template.md        # Architectural choice, alternative, trade-off, honest interview pitch
        └── DEFENSE_SHEET.template.md        # Night-before-interview 1-pager (Pitch, Mermaid map, Top 10 Q&A, Weaknesses)
```

### 4.2 Per-Repo & Global State Layout

```text
~/.reverse-learn/                            # Global across ALL your portfolio repos
├── profile.json                             # Known languages, graduation date, target roles, preferred pace
└── mastery.json                             # Cross-repo concept mastery (0-3), review dates, weak spots, repo history

<target-repo>/.reverse-learn/                # Auto-added to <target-repo>/.git/info/exclude
├── state.json                               # Active mode (standard|cram), current phase, unlocked modules, readiness %
├── recon.json                               # Deterministic output of `rl_tool.py recon`
├── GOLDEN_PATHS.md                          # 3-5 verified end-to-end user-action traces + Mermaid sequence diagrams + slop list
├── LANGUAGE_TRIAGE.md                       # Must-Master (Write) vs Read-Only vs Ignore + repo-cited False Friends
├── WORKFLOW_AUDIT.md                        # Active production pillars + AI security/architecture findings + CS Pivots
├── SYLLABUS.md                              # Personalized roadmap (or CRAM_PACK.md in 48h Cram Mode)
├── modules/                                 # Generated progressively on unlock (M01-auth-flow.md, M02-data-write.md...)
├── cards/                                   # Decision Cards (DC-01-auth-storage.md, DC-02-orm-choice.md...)
├── dojo/
│   ├── question-bank.json                   # Repo-grounded 3-layer questions (Trace, CS Pivot, Why/Trade-off, Change Request)
│   └── scorecard.md                         # Session scores & "Say It Better" coaching history
├── DEFENSE_SHEET.md                         # Final 1-page printable/reviewable night-before-interview master sheet
└── sandbox/                                 # Ephemeral `git worktree` created ONLY during Break & Fix labs, then removed
```

### 4.3 Verified Cross-Host Installation (`install.py`)
* **Google Antigravity:**
  * Global discovery path: `~/.gemini/config/skills/reverse-learn/`
  * Workspace discovery path (optional): `<repo>/.agents/skills/reverse-learn/`
* **Claude Code:**
  * Global discovery path: `~/.claude/skills/reverse-learn/`
  * Project discovery path (optional): `<repo>/.claude/skills/reverse-learn/`
* `install.py` auto-detects installed agent directories on Windows (`%USERPROFILE%`), macOS, and Linux, installs globally (supporting `--link` directory junctions on Windows / symlinks on POSIX so edits in `d:\Projects\reverse-learning-skill\reverse-learn` reflect live without re-copying!), and verifies `SKILL.md` frontmatter constraints (`name` $\le 64$ chars, `description` $\le 1024$ chars).

---

## 5. Deterministic Tooling Spec: `scripts/rl_tool.py`

A single, dependency-free Python 3 standard-library script (`pathlib`, `json`, `subprocess`, `re`, `hashlib`, `datetime`, `argparse`) that runs identically on Windows PowerShell, WSL, macOS, and Linux.

### Subcommand 1: `recon`
`python "<skill_dir>/scripts/rl_tool.py" recon --repo .`
* **Actions:**
  1. Ensures `.reverse-learn/` exists and appends `.reverse-learn/` to `.git/info/exclude` if inside a git repo.
  2. Walks the repository (excluding `node_modules`, `.git`, `.next`, `dist`, `build`, `target`, `.venv`, `venv`, `__pycache__`, `.reverse-learn`, lockfiles).
  3. Tallies file counts & LOC per language extension; identifies top 15 largest source files and potential auto-generated/vendor files.
  4. Parses manifests & key configs directly (`package.json` dependencies + scripts, `tsconfig.json`, `pyproject.toml` / `requirements.txt`, `Cargo.toml`, `prisma/schema.prisma`, Drizzle/SQL migrations, `Dockerfile` / `docker-compose.yml`, `.env.example` keys—**never reading `.env` secret values!**).
  5. Extracts candidate entrypoints & route roots (`app/`, `src/app/`, `pages/`, `src/routes/`, `main.py`, `app.py`, `server.ts`, `middleware.ts`, `src-tauri/src/main.rs`).
  6. Runs lightweight `git log` statistics (commit count, date span, top 10 most-churned files).
  7. Writes `<repo>/.reverse-learn/recon.json` ($\le 15$ KB) and prints a concise summary to stdout.

### Subcommand 2: `verify-cite`
`python "<skill_dir>/scripts/rl_tool.py" verify-cite --repo . --file .reverse-learn/GOLDEN_PATHS.md`
* **Actions:**
  1. Scans markdown/JSON artifacts in `.reverse-learn/` for all citations matching `` `path/to/file.ext:L12` `` or `` `path/to/file.ext:L12-L34` `` (and `[text](file:///.../file.ext#L12-L34)`).
  2. Verifies every referenced file exists under `--repo`, `Lstart >= 1`, `Lend >= Lstart`, and `Lend <= actual_line_count`.
  3. Optionally checks `--anchor "token"` if structured citations specify an identifier expected in that line range.
  4. Exits `0` if 100% valid; exits `1` with exact broken citations so the agent **must** re-read and fix them before showing the user.

### Subcommand 3: `sandbox`
`python "<skill_dir>/scripts/rl_tool.py" sandbox <create|status|reset|remove> --repo . [--lab-id mut-drop-await]`
* **Actions:**
  1. `create`: Uses `git stash create` if the working tree has uncommitted edits (capturing dirty state *without* modifying or stashing the user's working tree!) or `HEAD` if clean, then runs `git worktree add --detach .reverse-learn/sandbox <commit>`. Copies untracked `.env` / `.env.local` *only if user confirms* for local runtime labs, never committing them.
  2. `status`: Reports diff inside `.reverse-learn/sandbox` and confirms the parent working tree's `git status` is untouched.
  3. `reset`: Runs `git checkout -- . && git clean -fd` *strictly* inside `.reverse-learn/sandbox` (verified via resolved path containment check).
  4. `remove`: Runs `git worktree remove --force .reverse-learn/sandbox` and prunes stale worktree metadata.

### Subcommand 4: `state`
`python "<skill_dir>/scripts/rl_tool.py" state <init|show|set|mastery> ...`
* **Actions:**
  1. Manages `~/.reverse-learn/profile.json` and `~/.reverse-learn/mastery.json` (creating `~/.reverse-learn/` with default CS-grad profile template if absent).
  2. Manages `<repo>/.reverse-learn/state.json` (mode, phase, modules unlocked, readiness score, due spaced-retrieval items, cross-repo mastered concept lookup so previously mastered concepts are flagged `[ALREADY_MASTERED_IN: <other-repo>]`).

---

## 6. Phase-by-Phase Execution Protocol

Each phase lives in its own `references/phases/0X-*.md` file ($\le 140$ lines) with deterministic **Inputs $\rightarrow$ Actions $\rightarrow$ Artifact Written $\rightarrow$ Verification Gate $\rightarrow$ User Checkpoint**.

### Phase 0: Fast Calibrate, Automated Recon & Mode Selection (~3–5 mins)
1. **Load/Create Global Profile (`~/.reverse-learn/profile.json`):**
   * If missing, initialize from user's stated background (defaults: `Java, C, C++, Python (University CS)`, graduation timeline, target roles `Junior SWE / Full-Stack / Backend`) and ask 3 ultra-short confirmation questions (known languages, days until next interview/deadline, **Mode choice: `Standard Deep Mastery` vs `48-Hour Interview Cram`**).
2. **Run `rl_tool.py recon`:**
   * Inspect `recon.json` *without* reading raw source files yet.
3. **Stack-Targeted 5-Snippet Micro-Diagnostic (First Run Only, Skippable in Cram Mode):**
   * Pick 5 tiny 4-line code/workflow probes tailored to the detected stack (e.g., for Next.js/TS: missing `await` return value, `interface` runtime erasure on raw `req.json()`, `401` vs `403`, browser vs `curl` CORS behavior, where JWT cookies vs `localStorage` fail). Seeds initial `mastery.json` honestly.
4. **Output:** Present a crisp **8-line Repo Anatomy Snapshot** (Stack, Architecture Style, Entrypoints, LOC breakdown, Demo Runnability check) and transition immediately to Phase 1.

### Phase 1: Golden Paths & AI-Slop Filter
1. **Subagent Recon Delegation (Context Protection):**
   * In Antigravity (`invoke_subagent` with `research`) or Claude Code (`Task`), dispatch a focused mapper prompt reading `recon.json` + entrypoints/routes/schemas in ranged chunks ($\le 150$ lines per read) to trace **3–5 Golden Paths** (real end-to-end features, e.g.: *1. Auth/Session Lifecycle, 2. Core Write/Mutation Flow, 3. Core Read/Dashboard Query or External AI/API Integration*) AND flag **AI Slop / Dead / Over-Wrapped Files**.
   * *(Fallback if single-agent host: run ranged reads sequentially without pasting code into chat.)*
2. **Write `.reverse-learn/GOLDEN_PATHS.md`:**
   * Each Golden Path lists ordered hops (`UI Trigger -> Client State/Fetch -> Route/Middleware -> Validation -> Business Logic -> ORM/DB -> Response`) with exact `file:Lstart-Lend` `[C]` citations + a clean **Mermaid `sequenceDiagram`** the learner can memorize for whiteboard interviews.
   * **Slop & Refactor Map:** Classifies major folders/files into `CORE (Must Study)`, `GLUE (Skim Only)`, and `AI SLOP / DEAD (Skip Studying — Refactor Candidate)`.
3. **Gate:** Run `rl_tool.py verify-cite` on `GOLDEN_PATHS.md` (must pass 100%). Ask learner to confirm the 3–5 Golden Paths (and optionally check if `npm run dev` / backend server starts locally; if broken, log a `Demo Readiness` card).

### Phase 2: The CS-to-Production Language Bridge & 20/80 Syntax Triage
1. Load matching bridge reference (`references/bridges/cs-to-js-ts-react.md`, etc.).
2. Audit patterns actually appearing across `CORE` files on the Golden Paths (cross-referencing `~/.reverse-learn/mastery.json` so already-mastered syntax from prior repos is collapsed into a 1-line refresher).
3. **Write `.reverse-learn/LANGUAGE_TRIAGE.md`:**
   * **Bucket 1 — Must Master (Write-Level, ~20% of language):** High-frequency constructs on Golden Paths. Each entry shows: *Construct $\rightarrow$ Exact Repo Snippet (`file:Lstart-Lend`) $\rightarrow$ Java/C++/Python Analogue $\rightarrow$ **The False Friend (Where Intuition Breaks)***.
   * **Bucket 2 — Read-Only Familiarity (AI / Framework Boilerplate):** Complex generic utility types, framework config magic, ORM DSLs, Tailwind strings. Teaches *how to read the shape in 10 seconds* and explicitly grants permission **never to memorize writing it from scratch**.
   * **Bucket 3 — Ignore Completely:** Unused/legacy language features outside this repo and modern interviews.
4. **Gate:** `verify-cite` passes. Learner acknowledges triage.

### Phase 3: Dual-Layer Workflow Deconstructor & AI-Code Security Audit
1. Load `references/workflows/pillars-security-cs-pivots.md`.
2. Activate only the **Production Pillars** present in this repo:
   * **P1: Network, HTTP & Rendering Lifecycle** (Headers, JSON serialization, CORS preflight, REST status codes, SSR vs CSR / Server Actions / WebSockets) $\leftrightarrow$ *CS Pivot: TCP/TLS handshake, stateless HTTP, idempotency (`GET/PUT/DELETE` vs `POST`).*
   * **P2: Auth, Sessions & Identity** (JWT vs Stateful Sessions, Access/Refresh rotation, `HttpOnly/Secure/SameSite` cookies, OAuth2, bcrypt/Argon2, middleware guards, RBAC) $\leftrightarrow$ *CS Pivot: Hashing vs Encryption vs Base64 Encoding, revocation trade-offs, `401` vs `403`.*
   * **P3: Data Persistence, State & Concurrency** (Connection pooling, ORM vs raw SQL, migrations, Zod/Pydantic trust-boundary validation, transactions) $\leftrightarrow$ *CS Pivot: B-Tree indexes, N+1 problem, ACID transactions, race conditions / isolation levels.*
   * **P4: AI-Code Security & Reliability Audit** (Scans Golden Paths for the 15 classic AI vibe-coding vulnerabilities: `localStorage` tokens, missing server-side authz / IDOR on `[id]` routes, unvalidated `req.body`, raw query interpolation, leaked secrets / `NEXT_PUBLIC_` misuse, permissive CORS, swallowed `catch (e) {}` blocks, missing rate limits / pagination).
   * **P5: Runtime, Build & Deployment Glue** (Package manager + lockfiles, TS transpilation/bundling, `.env` build-time vs runtime injection, Docker layers, CI/CD) $\leftrightarrow$ *CS Pivot: Compilation vs interpretation, OS processes, environment isolation.*
3. **Write `.reverse-learn/WORKFLOW_AUDIT.md` + Decision Cards (`.reverse-learn/cards/DC-*.md`):**
   * Every key architectural choice and every security/reliability weakness gets a **Decision Card** containing: *What the repo does `[C]` $\rightarrow$ Main Alternative $\rightarrow$ Trade-offs $\rightarrow$ Verdict (`Defensible` vs `AI Shortcut to Refactor`) $\rightarrow$ 2-Sentence Honest BD Interview Answer*.
4. **Gate:** `verify-cite` passes.

### Phase 4: Syllabus Generation (`Standard Mode`) OR Sprint Pack (`48h Cram Mode`)
* **If `Standard Mode`:**
  * Generates `.reverse-learn/SYLLABUS.md` ($\le 120$ lines), grouping concepts into **4–6 Mechanism-Driven Modules** ordered by dependency + interview weight (e.g., *M01: Runtime & Boot Glue, M02: Login Click to Cookie/JWT, M03: Validated Data Write & DB Schema, M04: Protected Read, State & Concurrency, M05: AI Security Weaknesses & Refactoring, M06: Full Mock Defense*).
  * Cuts modules into **Tier 0 (Minimum Viable Defense — finish first!)**, **Tier 1 (Solid Production Depth)**, and **Tier 2 (Stretch Polish)** mapped against the user's T-minus days.
* **If `48-Hour Cram Mode`:**
  * Generates `.reverse-learn/SYLLABUS.md` in Sprint layout + drafts initial `DEFENSE_SHEET.md` skeleton immediately, compressing study into **3 high-intensity 45-minute blocks**: (1) Golden Path Walkthrough & False Friends, (2) Decision Cards & Top 5 AI Weaknesses/CS Pivots, (3) Live 3-Layer BD Interview Dojo.

### Phase 5: The Active Teaching & Sandbox Break-and-Fix Loop (Repeats Per Module)
Executed **one focused teaching turn at a time** ($\le 350$ words per turn):
1. **Anchor `[C]`:** Display 8–15 lines from the user's own repo (`file:Lstart-Lend`).
2. **Predict Prompt:** Ask **one** concrete execution/trace question (*"If `req.cookies.token` is expired at line 24, trace which branch runs, what HTTP status returns, and what the React caller at `useAuth.ts:L41` actually does with that response."*). Stop and wait for the user's prediction!
   * *If stuck:* Provide Hint 1 (where to look) $\rightarrow$ Hint 2 (CS analogy) before revealing.
3. **Reveal + Dual Bridge:** Confirm or correct their prediction, show the Java/C++/Python False-Friend contrast, and ask **1 quick BD Interview CS Pivot check** (e.g., *"Quick check: why couldn't the client just edit `userId` inside that JWT payload?"*).
4. **Grounded Fast-Track Resource:** Attach **1** targeted resource (via `context7` / `canonical-registry.md` / `[Search Query]`) scoped to 10–20 minutes max (e.g., *"Read only the 'Stateless JWT Revocation' section — 8 mins"*).
5. **Sandbox Break & Fix Micro-Lab (1 per module in Standard Mode; optional in Cram Mode):**
   * Run `rl_tool.py sandbox create --repo . --lab-id <id>`.
   * Apply a 1–3 line realistic bug inside `.reverse-learn/sandbox` (e.g., drop `await` on DB call, break CORS origin, remove `WHERE user_id = current_user`, omit required Zod field).
   * Ask learner to predict the exact failure layer & error signature $\rightarrow$ run/inspect in sandbox (or trace statically if offline) $\rightarrow$ learner states the fix $\rightarrow$ `rl_tool.py sandbox remove --repo .` (verifying main working tree is 100% clean).
6. **Mastery Update:** `rl_tool.py state mastery` updates `~/.reverse-learn/mastery.json` and schedules spaced retrieval. Every 3rd turn includes a **3-Sentence Teach-Back**.

### Phase 6: The Bangladesh 3-Layer Interview Dojo & `DEFENSE_SHEET.md`
Simulates a real technical interview panel with zero hand-holding during the question, followed by sharp coaching after each answer:
1. **4 Drill Formats:**
   * **Drill 1 — Closed-Book Whiteboard Trace:** Learner writes out the end-to-end flow of a Golden Path *from memory* (endpoints, payloads, middleware, DB tables, failure codes).
   * **Drill 2 — The Repo $\rightarrow$ CS Theory Pivot Escalator:** Starts on a file in their repo, then escalates 2 levels deeper into DBMS / Concurrency / Networking / Security fundamentals.
   * **Drill 3 — "Why Did You Build It This Way?" & Honest AI Critique:** Tests Decision Cards and AI-code weaknesses (*"What is the biggest production bug or scaling bottleneck in your repo right now, and how would you fix it?"*).
   * **Drill 4 — Live Requirement Change ("Where Do You Touch?"):** Gives a realistic feature change (e.g., *"Add rate limiting + soft delete + admin role check"*) and grades whether the learner identifies every impacted layer/file and edge case.
2. **4-Dimension Grading Rubric (0–3 per dimension, max 12):**
   * **Mechanism Accuracy (0–3):** Names the real request hops, data structures, and failure paths in this repo (not generic buzzwords).
   * **CS Fundamentals Depth (0–3):** Connects implementation to underlying DB/OS/Network/Security principles accurately.
   * **Trade-Off Maturity (0–3):** Names at least one alternative and explains *when* each wins.
   * **Authentic Ownership (0–3):** Confident, honest framing of what was architected, verified, and what would be refactored next.
   * *After every graded answer:* Output a **"Say It Like a Hired Junior Engineer (<= 75 words)"** model answer calibrated to natural spoken interview English.
3. **Final Deliverable — `.reverse-learn/DEFENSE_SHEET.md`:**
   * Assembled once readiness hits $\ge 75\%$ (or at the end of Cram Mode):
     1. **45-Second Spoken Project Pitch**
     2. **Memorizable Mermaid Architecture & Golden-Path Sequence Diagrams**
     3. **Top 8 Architectural Decision Cards (Table Summary)**
     4. **Top 5 Honest Weaknesses / AI Shortcuts & Exact Production Refactor Plan**
     5. **Top 10 High-Probability Interview Questions + Bulletproof Talking Points**
     6. **Demo-Day Pre-Flight Checklist** (env vars, seed data, ports, fallback screenshots if cloud DB sleeps).

---

## 7. Exact Core Schemas & Draft `SKILL.md`

### 7.1 `~/.reverse-learn/profile.json`
```json
{
  "version": 1,
  "known_languages": {
    "Java": "university-intermediate",
    "C": "university-intermediate",
    "C++": "university-intermediate",
    "Python": "university-intermediate"
  },
  "unfamiliar_targets": ["JavaScript", "TypeScript", "React", "Next.js", " Production Web/Auth/DevOps"],
  "graduation_target": "2027-01",
  "market_context": "Bangladesh SWE Junior / Associate Technical Interviews",
  "target_roles": ["Junior Software Engineer", "Backend / Full-Stack Engineer", "AI / DevOps Engineer"],
  "default_mode": "standard",
  "resource_policy": "100% free, fast programmer-transition docs, zero beginner fluff"
}
```

### 7.2 `<repo>/.reverse-learn/state.json`
```json
{
  "version": 1,
  "repo_name": "example-ai-saas",
  "mode": "standard",
  "current_phase": 5,
  "active_module": "M02",
  "deadline": "2027-01-15",
  "demo_runnable": true,
  "run_command": "npm run dev",
  "golden_paths": ["auth-login-jwt", "create-workspace-tx", "ai-stream-endpoint"],
  "modules": [
    {"id": "M01", "title": "Runtime, Next.js Bundling & Env Boundaries", "tier": 0, "status": "completed", "score": 0.85},
    {"id": "M02", "title": "Auth Lifecycle: Login Form to HttpOnly Cookie & Middleware", "tier": 0, "status": "in_progress", "score": 0.50}
  ],
  "readiness_score": 0.48,
  "last_updated": "2026-12-19"
}
```

### 7.3 Root `reverse-learn/SKILL.md` (Lean Production Router)
```markdown
---
name: reverse-learn
description: >-
  Turns an AI-built repository into a personalized CS-to-Production study course,
  workflow simulator, and technical interview defense lab for its creator.
  Use when the user wants to understand how their own AI-generated project works,
  bridge Java/C++/Python university knowledge to unfamiliar stacks (JS/TS/React/Next.js/FastAPI/Rust),
  learn non-language workflows (HTTP, auth, security, DB, DevOps), or prepare to defend
  their repo in competitive software engineering interviews. Not for writing routine features
  or generating generic team onboarding docs.
---

# Reverse-Learn

Transform the user's AI-built repository into an active CS-to-Production curriculum, workflow trace map, and interview defense lab. **Scripts index and verify; you explain and bridge; the learner predicts and defends.**

## 1. Startup & Resume Protocol
1. Check if `.reverse-learn/state.json` exists in the active repo.
2. **If it exists:** Run `python "<skill_dir>/scripts/rl_tool.py" state show --repo .`, print a 5-line status dashboard (Mode, Phase/Module, Readiness %, Deadline, Next Action), load ONLY the active phase file from `references/phases/`, and resume. Do NOT re-scan or re-summarize the repo.
3. **If missing:** Load `references/phases/00-calibrate-and-recon.md` and begin Phase 0.

## 2. Hard Invariants (Never Violate)
1. **Verified Citations Only:** Never invent file paths, line numbers, routes, or counts. Every source citation (`path/file.ext:L10-L25`) must come from an actual line-numbered file view and pass `python "<skill_dir>/scripts/rl_tool.py" verify-cite`.
2. **Evidence Tags:** Tag repo claims `[V]` runtime-verified, `[C]` code-cited (`verify-cite` passed), or `[I]` inferred. Interview questions and Defense Sheets use `[V]` and `[C]` only.
3. **Predict Before Reveal:** Never dump a passive textbook wall. Keep teaching turns <= 350 words. Anchor on 8-15 lines of the user's code, ask ONE prediction/trace question first, offer a 2-step hint ladder if stuck, then reveal.
4. **Dual Bridge (Syntax + CS Viva Pivot):** Map unfamiliar syntax from `~/.reverse-learn/profile.json` languages (highlighting False Friends), AND connect every repo workflow (Auth, DB, Async, HTTP) to core university CS interview theory (DBMS indexing/ACID, OS concurrency/event loop, Networking, Security).
5. **Working-Tree Safety:** `.reverse-learn/` must stay in `.git/info/exclude`. All Break & Fix mutations happen strictly inside `.reverse-learn/sandbox` via `rl_tool.py sandbox` and are removed after the lab.
6. **3-Tier Grounded Resources:** Never guess deep URLs. Use (1) live doc MCP (`context7`) / verified search if available, (2) verified hubs in `references/resources/canonical-registry.md`, or (3) explicit `[Search Query]: ...` strings.
7. **Honest AI-Era Ownership:** Coach the *Architect & Verifier* stance ("I designed the flow, directed the agent, verified the boundaries, and here is what I'd refactor"), never fake manual typing claims.
8. **Context Discipline:** Load ONE phase file at a time. Read source files in <= 150-line ranges along Golden Paths. Delegate multi-file mapping to a read-only subagent (`research` / `Task`) writing to `.reverse-learn/` when available.

## 3. Phase Router (Load Only the Active Phase File)
| Phase | File | Artifact / Gate |
|---|---|---|
| 0. Calibrate & Recon | `references/phases/00-calibrate-and-recon.md` | `profile.json`, `recon.json`, Mode (`standard` \| `cram`) |
| 1. Golden Paths & Slop Filter | `references/phases/01-golden-paths.md` | `GOLDEN_PATHS.md` (`verify-cite` passed + user confirms) |
| 2. CS-to-Stack Language Bridge | `references/phases/02-language-bridge.md` | `LANGUAGE_TRIAGE.md` (Write / Read-Only / Ignore + False Friends) |
| 3. Workflows, CS Pivots & Audit | `references/phases/03-workflows-and-audit.md` | `WORKFLOW_AUDIT.md` + `cards/DC-*.md` (`verify-cite` passed) |
| 4. Syllabus / 48h Cram Pack | `references/phases/04-syllabus-and-cram.md` | `SYLLABUS.md` (tiered by T-minus deadline) |
| 5. Active Teach & Sandbox Lab | `references/phases/05-teach-and-lab.md` | `modules/M*.md`, `mastery.json` updates, clean worktree lab |
| 6. 3-Layer Interview Dojo | `references/phases/06-interview-dojo.md` | `dojo/scorecard.md` + `DEFENSE_SHEET.md` |
```

---

## 8. Execution & Build Roadmap (48-Hour Build Cap Rule)

> **Strategic Mandate:** You are graduating next month. Building `reverse-learn` must take **1–2 days maximum**, not 3 weeks, so 90%+ of your calendar goes to mastering your portfolio repos and practicing interviews.

| Milestone | Scope | Effort |
|---|---|---|
| **Step 1: Core Engine & Installer** | Build `reverse-learn/SKILL.md`, `scripts/rl_tool.py` (`recon`, `verify-cite`, `sandbox`, `state`), and `install.py` (installing live via junction/symlink into `~/.gemini/config/skills/reverse-learn` and `~/.claude/skills/reverse-learn`). | ~2 hours |
| **Step 2: Phase Protocols & Templates** | Write all 7 lean phase runbooks (`references/phases/00` through `06`) and the 3 output templates (`SYLLABUS`, `DECISION_CARD`, `DEFENSE_SHEET`). | ~2 hours |
| **Step 3: Bridges, Pillars & Resource Registry** | Author `cs-to-js-ts-react.md`, `cs-to-python-web.md`, `cs-to-rust-tauri.md`, `pillars-security-cs-pivots.md` (with Bangladesh CS Viva pivots + 15 AI security traps), and `canonical-registry.md`. | ~2 hours |
| **Step 4: Live Smoke Test on Repo #1** | Run `rl_tool.py` self-tests, then immediately point `reverse-learn` at your **#1 highest-priority CV repository** to generate your first `GOLDEN_PATHS.md`, `WORKFLOW_AUDIT.md`, and `DEFENSE_SHEET.md`. | Immediate |
