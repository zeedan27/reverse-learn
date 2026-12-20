# Canonical Resource Registry (3-Tier Grounded Policy)

> **Rule:** Never invent or guess deep documentation URLs—guessed paths go stale or 404 and erode learner trust. Resolve external references strictly in Tier 1 -> Tier 2 -> Tier 3 order, keep resources **100% free** with zero beginner fluff, and attach **at most 1 resource per teaching turn** scoped to `<= 15-20` minutes.

## Contents
- [1. 3-Tier Grounded Resource Protocol](#1-3-tier-grounded-resource-protocol)
- [2. Curated Stable Official and Transition Hubs (Tier 2)](#2-curated-stable-official-and-transition-hubs-tier-2)
- [3. Standard Tier 3 Search Query Templates](#3-standard-tier-3-search-query-templates)

## 1. 3-Tier Grounded Resource Protocol
1. **Tier 1 — Live Grounded Lookup (Preferred When Available):**
   - If a live documentation MCP (`context7`: `resolve-library-id` -> `query-docs`) or verified web search tool is available in the host session, fetch the exact relevant section directly.
2. **Tier 2 — Curated Stable Hubs (Section 2 Below):**
   - When Tier 1 is unavailable or offline, link **only** the verified top-level/stable hub URLs listed in Section 2 and tell the learner which topic/section name to open (e.g., *"Open Next.js Docs and read the Server and Client Components page — ~10 mins"*).
   - Do **not** append unverified deep slugs or invented `#anchor` fragments.
3. **Tier 3 — Explicit Search Query String:**
   - When no hub covers the exact mechanism, output an explicitly labeled query string:
     `[Search Query]: <exact focused query>`

## 2. Curated Stable Official and Transition Hubs (Tier 2)
Only stable root/docs hub URLs belong here.

### Programmer-Transition Speedruns
| Hub | URL | Best For |
|---|---|---|
| Learn X in Y Minutes | https://learnxinyminutes.com/ | 10-minute syntax speedrun when bridging from Java/C++/Python. |
| roadmap.sh | https://roadmap.sh/ | Quick visual check of Backend, Frontend, and DevOps concept maps. |

### JS, TypeScript, React, Next.js & Node.js
| Hub | URL | Best For |
|---|---|---|
| MDN Web Docs | https://developer.mozilla.org/ | HTTP status codes, CORS preflight, cookies, Fetch API, JS closures/Promises. |
| TypeScript Docs | https://www.typescriptlang.org/docs/ | Unions, structural typing, narrowing, type erasure, `tsconfig.json`. |
| React Learn | https://react.dev/learn | State immutability, rendering lifecycle, `useEffect` pitfalls. |
| Next.js Docs | https://nextjs.org/docs | App Router Server vs. Client Components, Route Handlers, Middleware, `NEXT_PUBLIC_`. |
| Node.js Docs | https://nodejs.org/docs/ | Event loop phases, streams, async I/O, environment variables. |

### Python Web (FastAPI, Pydantic, SQLAlchemy)
| Hub | URL | Best For |
|---|---|---|
| Python 3 Docs | https://docs.python.org/3/ | `asyncio`, typing, context managers, exceptions, GIL overview. |
| FastAPI Docs | https://fastapi.tiangolo.com/ | `Depends()`, `async def` vs. `def`, request validation, security utilities. |
| Pydantic Docs | https://docs.pydantic.dev/ | `BaseModel`, strict vs. lax coercion, `model_dump`, field projection. |
| SQLAlchemy Docs | https://docs.sqlalchemy.org/ | 2.0 `select()`, `AsyncSession`, transactions, `selectinload`/`joinedload`. |

### Rust & Tauri
| Hub | URL | Best For |
|---|---|---|
| The Rust Book | https://doc.rust-lang.org/book/ | Ownership, borrowing, `Option`/`Result`, traits, UTF-8 strings, concurrency. |
| Tauri v2 Docs | https://v2.tauri.app/ | IPC commands, managed state, capability permissions, WebView boundary. |

### Security, Databases & DevOps
| Hub | URL | Best For |
|---|---|---|
| OWASP Cheat Sheet Series | https://cheatsheetseries.owasp.org/ | Auth, JWT, session cookies, CSRF, XSS, IDOR, SQL injection defenses. |
| PostgreSQL Docs | https://www.postgresql.org/docs/ | B-Tree indexes, `EXPLAIN`, ACID transactions, isolation levels, locks. |
| Prisma Docs | https://www.prisma.io/docs | Schema modeling, migrations, transactions, relation loading, pagination. |
| Docker Docs | https://docs.docker.com/ | Multi-stage layers, env injection, container process isolation. |

## 3. Standard Tier 3 Search Query Templates
Use verbatim when directing a learner to a narrow subtopic without guessing a deep URL:
- **HTTP / CORS:** `[Search Query]: MDN CORS preflight OPTIONS credentials Access-Control-Allow-Origin`
- **JWT & Revocation:** `[Search Query]: OWASP JSON Web Token cheat sheet revocation HttpOnly SameSite`
- **IDOR & Access Control:** `[Search Query]: OWASP insecure direct object reference authorization check server side`
- **DBMS Indexing & N+1:** `[Search Query]: PostgreSQL B-tree index selectivity N+1 query problem explain analyze`
- **ACID & Lost Updates:** `[Search Query]: PostgreSQL transaction isolation levels lost update SELECT FOR UPDATE`
- **JS Event Loop:** `[Search Query]: MDN JavaScript event loop microtask queue promises vs setTimeout`
- **Next.js App Router Boundary:** `[Search Query]: Next.js docs Server and Client Components composition boundary`
- **FastAPI Sync vs. Async:** `[Search Query]: FastAPI async def vs def threadpool blocking I/O`
- **Rust Async Mutex:** `[Search Query]: Tokio shared state MutexGuard across await deadlock`
- **Tauri v2 Security:** `[Search Query]: Tauri v2 capabilities permissions IPC command security`
