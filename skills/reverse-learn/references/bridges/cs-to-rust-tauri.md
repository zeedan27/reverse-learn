# CS-to-Production Bridge: Rust & Tauri Desktop IPC

> **Audience:** `C`, `C++`, `Java`, `Python` CS graduate studying `CORE` Golden Paths in Rust + Tauri v2 (`src-tauri/src/`). Load only when `recon.json` detects this stack.

## Contents
- [1. Must Master (Write-Level)](#1-must-master-write-level)
- [2. Read-Only Familiarity (10-Second Heuristics)](#2-read-only-familiarity-10-second-heuristics)
- [3. Ignore Completely (Shrink the Syllabus)](#3-ignore-completely-shrink-the-syllabus)
- [4. False Friends Catalog](#4-false-friends-catalog)
- [5. CS Viva Pivot Pointers](#5-cs-viva-pivot-pointers)

## 1. Must Master (Write-Level)
Focus only on constructs actually present on this repo's `CORE` Golden Paths (~20% of the language).

| Construct | C / C++ / Java / Python Analogue | Why Interviewers Test It |
|---|---|---|
| Ownership & borrowing (`&T`, `&mut T`) | C++ `unique_ptr` + strict compile-time reader-writer rule | Aliasing XOR mutability prevents use-after-free and data races without a GC. |
| `Option<T>`, `Result<T, E>`, `?`, `match` | Explicit tagged union replacing `null` and exceptions | Forces callers to handle missing values and recoverable errors explicitly. |
| `struct`, `impl`, `trait` | C++ struct/methods + Java interface (composition over inheritance) | Models domain data and shared behavior without OOP class hierarchies. |
| `String` vs. `&str`; `Vec<T>` vs. `&[T]` | `std::string` vs. `std::string_view`; `std::vector` vs. `std::span` | Separates heap-owning buffers from zero-copy borrowed views. |
| `serde` `Serialize` / `Deserialize` | Jackson/Pydantic JSON codecs generated at compile time | Powers the frontend-to-Rust JSON IPC contract and config parsing. |
| `tokio` `async fn` + `.await` | Cooperative async tasks on a work-stealing threadpool | Handles concurrent I/O without blocking UI or worker threads. |
| `#[tauri::command]` & `tauri::State<T>` | RPC endpoint + DI singleton guarded by `Mutex` / `RwLock` | Core bridge connecting WebView frontend actions to native OS logic. |
| Frontend `invoke("cmd", { args })` & capabilities | Async HTTP/JSON RPC call + least-privilege ACL manifest | Defines the untrusted WebView-to-native trust boundary. |

## 2. Read-Only Familiarity (10-Second Heuristics)
You do **not** need to memorize writing these from scratch—learn to read their shape quickly:
- **Explicit lifetimes (`'a`, `'static`)**: Read as compiler annotations stating "this returned reference cannot outlive the input reference it borrows from."
- **Derive & handler macros** (`#[derive(Debug, Serialize)]`, `tauri::generate_handler![]`): Read as compile-time code generation; skip expanding macro internals unless debugging a missing command registration.
- **Trait bounds (`Send + Sync + 'static`)**: Read `Send` as "safe to move across threads," `Sync` as "safe to share `&T` across threads," and `'static` as "owns its data (no dangling short borrows)."
- **`Cargo.toml` features & `tauri.conf.json` / capabilities**: Check enabled plugins, allowed shell/filesystem scopes, and permissions (security boundary).

## 3. Ignore Completely (Shrink the Syllabus)
Skip these unless explicitly present in a `CORE` Golden-Path file:
- `unsafe` raw pointers, manual allocator APIs, and C FFI bindings.
- Higher-ranked trait bounds (`for<'a>`), GATs, and complex type-level programming.
- Hand-writing `Future::poll` state machines and `Pin<Box<...>>` internals.
- Authoring custom procedural macro (`proc-macro`) crates.

## 4. False Friends Catalog
Concepts where `C` / `C++` / `Java` intuition breaks in Rust and Tauri. Track each slug with `python "<skill_dir>/scripts/rl_tool.py" state mastery`:

| Concept Slug | What CS Intuition Expects | What Actually Happens at Runtime / Compile Time |
|---|---|---|
| `rust.move-semantics` | `let b = a;` copies `a` (C++) or creates two aliases (Java). | For non-`Copy` types (`String`, `Vec`), assignment **moves** ownership; `a` becomes invalid at compile time. Use `.clone()` (deep copy) or borrow `&a`. |
| `rust.option-result` | Calling `.unwrap()` throws a catchable exception like Java. | Rust has no `null` or normal exceptions. `.unwrap()` on `None`/`Err` **panics** and aborts the task/process; use `?` or `match` for recoverable errors. |
| `rust.borrow-checker` | Memory safety requires either manual `free()` or a tracing GC. | Deterministic RAII (`Drop`) frees memory at scope exit, while the borrow checker enforces `many &T` OR `one &mut T` at compile time (zero GC pauses). |
| `rust.utf8-strings` | `s[0]` returns the first character in `O(1)` like C/C++/Java. | Rust strings are guaranteed valid UTF-8 with variable byte widths, so integer indexing `s[0]` is forbidden. Iterate `.chars()` or slice valid UTF-8 byte bounds. |
| `rust.lazy-futures` | Calling an `async fn` starts background work immediately like a JS `Promise`. | Rust `Future`s are **lazy**—nothing runs until `.await`ed or spawned onto an executor (`tokio::spawn`). |
| `rust.mutex-across-await` | Holding a `std::sync::MutexGuard` inside an `async fn` is safe as long as you lock in order. | Yielding at `.await` while holding a blocking `std::sync::MutexGuard` can deadlock the executor thread or block unrelated tasks. Scope/drop the guard before `.await`, or use `tokio::sync::Mutex`. |
| `rust.arc-mutex-threads` | `Rc<RefCell<T>>` works inside shared `tauri::State<T>`. | Tauri commands execute across multiple threads, requiring `Send + Sync` state such as `tauri::State<'_, Mutex<T>>` (`State` manages the `Arc` internally; wrap in `Arc<Mutex<T>>` when cloning into background `tokio::spawn` tasks). `Rc`/`RefCell` are rejected by the compiler. |
| `tauri.ipc-serialization` | Calling a Tauri command shares JS/Rust memory synchronously like a local function call. | `invoke()` is an **async JSON-serialized IPC boundary** (JS `camelCase` keys map to Rust `snake_case` args by default). Large binaries need streaming/paths, and inputs from the WebView remain untrusted. |

## 5. CS Viva Pivot Pointers
Pair every active construct above with its interview fundamentals in [pillars-security-cs-pivots.md](../workflows/pillars-security-cs-pivots.md):
- **OS & Memory:** Stack vs. heap allocation, RAII deterministic destruction vs. stop-the-world GC, aliasing XOR mutability preventing data races.
- **Concurrency:** Deadlock conditions (hold-and-wait across `.await`), `Mutex` vs. `RwLock`, atomic reference counting (`Arc`).
- **Desktop Security & IPC:** Process isolation between WebView and native core, capability-based least privilege, untrusted input validation at the IPC boundary.
- **Grounded Lookup Hubs:** Use [canonical-registry.md](../resources/canonical-registry.md) (Tier 2 hubs or `[Search Query]` strings) when refreshing a specific construct.
