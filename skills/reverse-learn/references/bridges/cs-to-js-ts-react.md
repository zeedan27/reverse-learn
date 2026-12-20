# CS-to-Production Bridge: JavaScript, TypeScript, Node.js, React & Next.js

> **Audience:** University CS graduate (`Java`, `C`, `C++`, `Python` baseline) studying `CORE` Golden Paths in JS/TS/React/Next.js repos. Load only when `recon.json` detects this stack.

## Contents
- [1. Must Master (Write-Level)](#1-must-master-write-level)
- [2. Read-Only Familiarity (10-Second Heuristics)](#2-read-only-familiarity-10-second-heuristics)
- [3. Ignore Completely (Shrink the Syllabus)](#3-ignore-completely-shrink-the-syllabus)
- [4. False Friends Catalog](#4-false-friends-catalog)
- [5. CS Viva Pivot Pointers](#5-cs-viva-pivot-pointers)

## 1. Must Master (Write-Level)
Focus only on constructs actually present on this repo's `CORE` Golden Paths (~20% of the language).

| Construct | Java / C++ / Python Analogue | Why Interviewers Test It |
|---|---|---|
| `const` / `let` block scoping | `final` / local block var (C++/Java) | `const` locks the binding, not object/array mutation (`arr.push()` still works). |
| Arrow functions & closures | Java lambdas / Python `lambda` + nested `def` | Callbacks capture outer variables by reference; causes stale state in React effects. |
| Destructuring, spread (`...`), rest | Python tuple/dict unpacking (`*args`, `**kwargs`) | Shallow copy (`{ ...obj, k: v }`) drives immutable React state and route payloads. |
| `async` / `await`, `Promise.all` | `CompletableFuture` / Python `asyncio.gather` | Distinguishes sequential waterfalls from concurrent I/O on a single event loop. |
| `map` / `filter` / `reduce` | Java Streams / Python list comprehensions | Core array transformation without mutating source state. |
| ESM `import` / `export` | Java `import` / Python modules | Static module boundaries, default vs. named exports, and tree-shaking. |
| TS unions, discriminated unions, `Record<K, V>`, `unknown` vs. `any` | C++ `std::variant` / Java `sealed interface` / `Map<K,V>` | Models API states safely; `unknown` forces narrowing while `any` disables type checks. |
| React `useState`, `useEffect`, props, immutable updates | Observer pattern + pure render function | Explains when components re-render and why derived state should not duplicate props. |
| Next.js Server vs. Client Components (`"use client"`) | Server-rendered template vs. SPA JS bundle | Controls bundle size and where DB calls/secrets are legally allowed to execute. |
| Route Handlers (`route.ts`) & `middleware.ts` | Servlet / FastAPI route + HTTP filter | Real trust boundary for auth, validation, status codes, and headers. |

## 2. Read-Only Familiarity (10-Second Heuristics)
You do **not** need to memorize writing these from scratch—learn to read their shape quickly:
- **TS utility & mapped generics** (`Partial<T>`, `Pick<T, K>`, `Omit<T, K>`, `Awaited<T>`, `infer`): Read as compile-time type transforms over a base object shape; strip generics when tracing runtime behavior.
- **Schema inference** (`z.infer<typeof Schema>`): Read the runtime validator (`Schema`) first; the TS type is automatically derived from it.
- **ORM generated types** (Prisma/Drizzle return & input types): Read the schema table definition and the `.select` / `.include` fields to know which columns actually cross the wire.
- **Tailwind utility chains**: Skim layout/visibility classes (`flex`, `grid`, `hidden`, `md:*`) only when debugging UI state; ignore color/spacing tokens during architecture defense.
- **Framework config boilerplate** (`tsconfig.json`, `next.config.*`, `eslint.config.*`): Know the purpose of key flags (`strict`, `paths`, `images`), not every option name.

## 3. Ignore Completely (Shrink the Syllabus)
Skip these unless explicitly present in a `CORE` Golden-Path file:
- Legacy `var` hoisting puzzles and `arguments` object quirks.
- Manual prototype-chain manipulation (`__proto__`, `Object.create`) and deep JS `class` inheritance hierarchies.
- Deprecated `with` statements and `eval()`.
- Legacy React class components (`componentDidMount`, `this.setState`) and Pages Router APIs when the repo uses App Router.
- Hand-memorizing bundler plugin AST configs or CSS animation keyframes.

## 4. False Friends Catalog
Concepts where academic `Java` / `C++` / `Python` intuition breaks at runtime. Track each slug with `python "<skill_dir>/scripts/rl_tool.py" state mastery`:

| Concept Slug | What CS Intuition Expects | What Actually Happens at Runtime |
|---|---|---|
| `ts.runtime-erasure` | Like Java generics/classes, `interface User` validates incoming JSON at runtime. | TS types are completely erased during compilation. Raw `req.json()` can contain missing or malicious fields unless validated by Zod/schema code. |
| `ts.structural-typing` | A type satisfies `User` only if it explicitly writes `implements User` (nominal). | Any object with matching property shapes satisfies `User` (duck typing at compile time), including extra properties passed via variables. |
| `async.event-loop` | Concurrency means multiple OS threads executing code in parallel. | Node.js runs JS on a single thread with non-blocking I/O via an event loop. CPU-heavy loops block every concurrent request. |
| `async.missing-await` | Calling an `async` function behaves like Python (returns a lazy coroutine that does not start). | JS `Promise` is **eager**—it starts executing immediately on call. Dropping `await` returns a pending `Promise` object (always truthy in `if (res)` checks). |
| `async.unhandled-rejection` | `try { return doAsync(); } catch (e)` catches failures thrown inside `doAsync`. | An `async` function converts thrown errors into a rejected `Promise`. Without `await`, the local `try/catch` is bypassed; if the caller also omits `await` or `.catch()`, it becomes an unhandled rejection. |
| `js.this-binding` | `this` always refers to the owning class instance like Java/C++. | Regular functions bind `this` dynamically at the call site (often `undefined` when detached as a callback). Arrow functions capture lexical `this`. |
| `js.equality-truthiness` | `==` behaves like Python value equality, and `[]`/`{}` are falsy. | `==` performs implicit coercion (`"0" == 0` is `true`). Always use `===`. Both `[]` and `{}` are **truthy** in JS. |
| `react.state-immutability` | Mutating `items.push(x)` and calling `setItems(items)` triggers a re-render. | React compares state references with `Object.is`. Same reference means skipped re-render; create a new array/object (`[...items, x]`). |
| `nextjs.server-client-boundary` | Environment variables and helper imports stay private to the backend. | Any module imported by a `"use client"` file ships to the browser. Only `NEXT_PUBLIC_*` vars belong client-side; server secrets must never cross the boundary. |

## 5. CS Viva Pivot Pointers
Pair every active construct above with its interview fundamentals in [pillars-security-cs-pivots.md](../workflows/pillars-security-cs-pivots.md):
- **OS & Concurrency:** Single-threaded event loop, microtask (Promise) vs. macrotask (timer/I/O) queues, non-blocking I/O vs. Java/C++ thread pools.
- **Compilers & Memory:** Compile-time type erasure, heap capture in closures (why stale closures retain old state), GC vs. manual free.
- **Networking & Trust Boundaries:** JSON serialization over stateless HTTP, server-side runtime validation after `interface` erasure, bundle boundaries.
- **Grounded Lookup Hubs:** Use [canonical-registry.md](../resources/canonical-registry.md) (Tier 2 hubs or `[Search Query]` strings) when refreshing a specific construct.
