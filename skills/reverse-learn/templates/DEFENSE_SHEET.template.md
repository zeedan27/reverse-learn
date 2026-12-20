# Interview Defense Sheet: <repo_name>

- **Mode:** `<standard | cram>`
- **Readiness Score:** `<XX%>` (`>= 75%` target in `standard` mode)
- **Target Role:** `<Junior Software Engineer | Full-Stack | Backend>`
- **Evidence Rule:** Verified `[V]` and code-cited `[C]` claims only — **zero `[I]` tags**. Place `[V]` or `[C]` on the same line, table row, list item, or paragraph as every citation.

## 45-Second Pitch
Write 3–4 natural spoken sentences (`<= 110` words) in the *Architect & Verifier* voice: problem solved, core stack, key engineering boundary you verified, and one production trade-off or refactor you know well.

> "<Problem & users.> <Architecture & stack.> <Auth/data/security boundary verified.> <Honest next refactor.>"

## Architecture & Golden-Path Whiteboard Diagrams
Redraw this flow closed-book on paper in under 2 minutes:

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant A as Route / Controller
    participant D as DB / External API
    U->>A: POST /api/<resource> (payload)
    A->>D: Validated query / mutation
    D-->>A: Result / constraint error
    A-->>U: 200/201 or 400/401/403/500
```

| Hop | Layer | Key Behavior & Failure Code | Citation & Tag |
|---|---|---|---|
| 1 | UI / Entry | `<Trigger & client validation>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 2 | Route / Guard | `<Authn/Authz & 401/403 check>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 3 | Data / Store | `<Query, transaction, or 400/500 path>` | `<path/to/file.ext>:L<start>-L<end>` [C] |

## Top Architectural Decisions
| Card | Topic | Choice | Main Alternative | Verdict | Citation & Tag |
|---|---|---|---|---|---|
| `DC-01` | `<Topic>` | `<Current>` | `<Alternative>` | `<Defensible \| AI Shortcut to Refactor>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| `DC-02` | `<Topic>` | `<Current>` | `<Alternative>` | `<Defensible \| AI Shortcut to Refactor>` | `<path/to/file.ext>:L<start>-L<end>` [C] |

## Top Honest Weaknesses & Refactor Plan
| # | Severity | Weakness / AI Shortcut | Production Refactor Plan | Citation & Tag |
|---|---|---|---|---|
| 1 | `<High>` | `<Concrete bug, missing check, or bottleneck>` | `<Exact change & layer to fix>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 2 | `<Medium>` | `<Concrete reliability or scaling gap>` | `<Exact change & layer to fix>` | `<path/to/file.ext>:L<start>-L<end>` [C] |

## Top 10 BD Interview Questions & CS Pivots
Cover `trace`, `cs-pivot`, `tradeoff`, `change-request`, and `whiteboard`. Keep spoken answers `<= 75` words.

| # | Category | Question | CS Principle | Spoken Answer (`<= 75` words) | Citation & Tag |
|---|---|---|---|---|---|
| 1 | `trace` | `<Walk through core flow>` | `<HTTP / statelessness>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 2 | `cs-pivot` | `<Auth / hashing / JWT>` | `<Hashing vs encoding>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 3 | `cs-pivot` | `<DB query / index / N+1>` | `<B-Tree / ACID>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 4 | `cs-pivot` | `<Async / concurrency>` | `<Event loop vs threads>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 5 | `tradeoff` | `<Decision Card probe>` | `<Design trade-off>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 6 | `tradeoff` | `<Biggest AI shortcut>` | `<Security / coupling>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 7 | `change-request` | `<IDOR / RBAC / pagination>` | `<Authz / complexity>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 8 | `change-request` | `<Rate limit / caching>` | `<HTTP / memory>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 9 | `whiteboard` | `<Closed-book sequence>` | `<Request lifecycle>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |
| 10 | `tradeoff` | `<What breaks at 10x load>` | `<Bottleneck / pooling>` | `<Concise answer>` | `<path/to/file.ext>:L<start>-L<end>` [C] |

## Demo Pre-Flight Checklist
- **Run Command:** `<exact local command>` [V] *(only if runtime-verified; otherwise write `Demo Readiness Alert: <reason>` without `[V]`)*
- **Required Env Var Names (Never Values):** `<VAR_1>, <VAR_2>` (names only from `.env.example` / `.env.sample` / `.env.template` — never paste values)
- **Database / External Service Wake:** Confirm cloud DB is awake and seed data is loaded before the call
- **Ports & Health Check:** Confirm local port(s) are free and primary flow responds without console errors
- **Offline Fallback:** Keep screenshots or a short backup recording ready in case Wi-Fi or free-tier DB sleeps
