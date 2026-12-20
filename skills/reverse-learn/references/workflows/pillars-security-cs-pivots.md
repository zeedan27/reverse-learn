# Production Pillars, 15 AI-Code Security Traps & CS Viva Pivots

> **Purpose:** Reference catalog for Phase 3 (`WORKFLOW_AUDIT.md` & Decision Cards), Phase 5 (active teaching pivots), and Phase 6 (Bangladesh 3-layer interview drills). **Policy:** Audit the user's local repository statically (or inside `.reverse-learn/sandbox`) only—never edit parent `<repo>` files outside `.reverse-learn/`, never scan external URLs/hosts, and never generate weaponized exploit payloads.

## Contents
- [1. The 5 Production Pillars (P1-P5)](#1-the-5-production-pillars-p1-p5)
- [2. The 15 Classic AI Vibe-Coding Security and Reliability Traps](#2-the-15-classic-ai-vibe-coding-security-and-reliability-traps)
- [3. Bangladesh 3-Layer Interview CS Viva Pivot Matrix](#3-bangladesh-3-layer-interview-cs-viva-pivot-matrix)
- [4. Decision Card and Dojo Calibration](#4-decision-card-and-dojo-calibration)

## 1. The 5 Production Pillars (P1-P5)
Activate **only** pillars evidenced by real code citations in this repository; explicitly skip unused pillars.

| Pillar | Repo Signals to Look For | Canonical Concept Slugs | Skip When |
|---|---|---|---|
| **P1: Network, HTTP & Rendering Lifecycle** | Route handlers, REST/RPC controllers, `fetch`/Axios clients, CORS middleware, SSR vs. CSR boundaries, WebSockets/SSE | `http.status-401-vs-403`, `http.cors-preflight`, `http.idempotency`, `http.ssr-vs-csr` | Pure offline CLI/library with zero HTTP or IPC endpoints. |
| **P2: Auth, Sessions & Identity** | Login/signup routes, JWT sign/verify, `HttpOnly`/`SameSite` cookies, session stores, OAuth callbacks, bcrypt/Argon2, RBAC middleware | `auth.jwt-encoding`, `auth.session-vs-jwt`, `auth.rbac-guards`, `auth.password-hashing` | Repo has zero user accounts, login flows, or protected roles. |
| **P3: Data Persistence, State & Concurrency** | SQL/NoSQL schemas, Prisma/Drizzle/SQLAlchemy queries, migrations, transactions, Redis/caches, connection pools, React/global state | `db.btree-indexing`, `db.orm-lazy-n-plus-one`, `db.acid-transactions`, `db.race-lost-update` | Purely stateless tool with no database, file ledger, or shared mutable state. |
| **P4: AI-Code Security & Reliability Audit** | Golden-Path routes handling untrusted input, object IDs, authz, secrets, error handling, pagination, timeouts, and third-party APIs | `sec.idor-ownership`, `sec.input-validation`, `sec.secret-boundary`, `sec.error-handling` | Always run a concise pass over `CORE` Golden Paths. |
| **P5: Runtime, Build & Deployment Glue** | `package.json`, `pyproject.toml`, `Cargo.toml`, `tsconfig.json`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/*.yml`, `manifests.env_example_keys` | `ops.env-build-vs-runtime`, `ops.docker-layers`, `ops.lockfile-reproducibility` | Only skip container/CI subtopics absent from `recon.json`'s `manifests.detected_configs`. |

## 2. The 15 Classic AI Vibe-Coding Security and Reliability Traps
Scan `CORE` Golden Paths for these patterns and record verified findings (`[C]` or `[I]` on the same row) in `WORKFLOW_AUDIT.md`. **Never** patch parent `<repo>` files—describe the refactor in prose only.

| ID | Sev | Trap Class | Code-Cited Signal | Production Impact | Honest Refactor Direction |
|---|---|---|---|---|---|
| `TRAP-01` | High | `localStorage` / `sessionStorage` tokens | `localStorage.setItem("token", ...)` | Any XSS script can steal auth tokens silently. | Move session/refresh tokens to `HttpOnly`, `Secure`, `SameSite` cookies. |
| `TRAP-02` | High | Missing ownership / IDOR on `[id]`/`{id}` routes | `findUnique({ where: { id } })` without `userId` check | User A reads/modifies User B's record by changing the ID. | Enforce server-side `where: { id, ownerId: session.userId }` + `403`/`404`. |
| `TRAP-03` | High | Trusting client-supplied identity, role, or price | Reading `userId`, `role`, or `total` from `req.body` | Self-role elevation or price tampering. | Derive identity/role from verified server session; recompute totals from DB. |
| `TRAP-04` | High | Unvalidated request body | Relying on erased TS `interface` or raw `dict` | Malformed types, unexpected keys, mass assignment. | Parse inputs through Zod/Pydantic allowlists before business logic. |
| `TRAP-05` | High | Raw SQL / NoSQL query interpolation | `` `SELECT ... ${input}` `` or raw `$where` strings | SQL/NoSQL injection and data exfiltration. | Use parameterized queries / ORM query builders exclusively. |
| `TRAP-06` | High | Client-exposed or hardcoded secrets | Secrets in `NEXT_PUBLIC_*`/`VITE_*` or literal API keys | Anyone inspecting the browser bundle extracts keys. | Keep secrets server-only via runtime env vars; rotate leaked keys. |
| `TRAP-07` | High | Permissive CORS config | `origin: "*"` with credentials or reflected `Origin` | Cross-site origins can read authenticated responses. | Allowlist explicit exact origins; never combine `*` with credentials. |
| `TRAP-08` | High | Weak JWT / password handling | `jwt.decode()` without verify, fallback `"secret"`, fast hash | Forged tokens or instant offline password cracking. | Fail closed without env secret; verify signature/alg/exp; use bcrypt/Argon2. |
| `TRAP-09` | Med | Missing rate limits / payload / timeout bounds | Auth, upload, or LLM endpoints with no limit or timeout | Brute force, runaway AI spend, or hung workers. | Add route rate limits, body-size caps, and explicit outbound timeouts. |
| `TRAP-10` | Med | Unbounded queries / missing field projection | `findMany()` with no `take`/`limit` or returning full `User` | Memory/DB DoS and leaked `passwordHash` fields. | Require cursor/offset pagination and explicit response field selection. |
| `TRAP-11` | Med | N+1 query loops | `await db.query(...)` or lazy ORM read inside `for`/`map` | Latency explodes linearly as row count grows. | Batch with `JOIN`, `IN`, `selectinload`, or ORM `include`. |
| `TRAP-12` | Med | Non-atomic read-modify-write | Check balance/count in JS/Python, then separate `UPDATE` | Lost updates or double-submit race conditions. | Wrap in DB transaction with atomic conditional `UPDATE` or row lock. |
| `TRAP-13` | Med | Swallowed errors / leaked stack traces | Empty `catch (e) {}`, `except: pass`, or returning raw error | Silent corruption or internal schema/secret leakage. | Fail loudly in server logs (redacted); return safe generic client error. |
| `TRAP-14` | Med | Async & resource leaks | Blocking I/O in `async def`, dropped `await`, pool per request | Event-loop stalls, silent failures, exhausted DB connections. | Use async drivers or threadpool; await promises; reuse singleton pools. |
| `TRAP-15` | Low | Missing CSRF defense / unsafe HTML sinks | Cookie mutations with `SameSite=None`, `dangerouslySetInnerHTML` | Cross-site state change or stored/reflected XSS. | Use `SameSite=Lax`/`Strict` + CSRF token; escape or sanitize HTML. |

## 3. Bangladesh 3-Layer Interview CS Viva Pivot Matrix
Panels rarely stop at framework syntax—they pivot from your repo directly into university CS fundamentals.

| Repo Signal | Core CS Pillar | Typical Escalation Question | Key Anchor Points |
|---|---|---|---|
| Prisma / SQL / MongoDB queries | **DBMS** | "Why is this query slow at 1M rows? What prevents double-booking?" | B-Tree index selectivity & write cost; N+1 elimination; ACID isolation levels; optimistic/pessimistic locks. |
| JWT / Cookies / OAuth / Login | **Security & Crypto** | "Is a JWT payload encrypted? How do you revoke it immediately?" | Base64Url encoding vs. encryption vs. salted hashing; HMAC/RSA signature verification; blocklist/short-TTL refresh rotation; `401` vs. `403`. |
| `async/await` / Node / FastAPI / Tokio | **OS & Concurrency** | "How is this different from Java threads? What happens if you block?" | Non-blocking I/O event loop vs. preemptive OS threads; GIL/process workers; deadlock (`MutexGuard` across `.await`); connection pooling. |
| REST API / CORS / SSR / WebSockets | **Networking & Web** | "Why does `curl` succeed while the browser blocks the same POST?" | Browser Same-Origin Policy & `OPTIONS` preflight; TCP/TLS handshake; stateless HTTP; idempotency (`GET`/`PUT`/`DELETE` vs. `POST`). |
| Services / Controllers / DI | **Software Design & OOP** | "If we swap Stripe or PostgreSQL tomorrow, which exact files change?" | Separation of concerns, Dependency Inversion (SOLID), coupling/cohesion, composition over inheritance. |

## 4. Decision Card and Dojo Calibration
- **`Defensible` Verdict:** Use when the choice fits portfolio/MVP constraints and the learner can state one alternative and why it loses here.
- **`AI Shortcut to Refactor` Verdict:** Use for `High`/`Medium` traps or accidental boilerplate. Turn it into a strength using the honest *Architect & Verifier* stance: *"I designed the user flow and directed AI scaffolding; when auditing the boundary I caught `<trap>`, and my refactor plan is `<concrete change>`."*
- **Cross-File Links:** Author cards with [DECISION_CARD.template.md](../../templates/DECISION_CARD.template.md) and pull external reading hubs strictly from [canonical-registry.md](../resources/canonical-registry.md).
