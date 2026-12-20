#!/usr/bin/env python3
"""Deterministic local CLI helper for the reverse-learn agent skill.

Python >= 3.10 standard library only. Single canonical runtime seam for
repository reconnaissance, citation verification, git worktree sandboxing,
and cross-repo mastery state.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import unquote, urlparse

try:  # Python 3.11+
    import tomllib as _tomllib
except ImportError:  # Python 3.10 fallback
    _tomllib = None

SCHEMA_VERSION = 1
MAX_WALK_FILES = 10_000
MAX_LOC_FILE_BYTES = 1_048_576  # 1 MB
BINARY_SNIFF_BYTES = 4_096
MAX_RECON_BYTES = 24_576  # 24 KB
MAX_CITE_ARTIFACT_BYTES = 4 * 1024 * 1024  # 4 MB
MAX_SUBPROCESS_BYTES = 65_536  # 64 KB
DEFAULT_GIT_TIMEOUT = 15
MAX_GIT_LOG_COMMITS = 200
MAX_HOTSPOTS = 15
MAX_LARGEST_FILES = 20
MAX_ENTRYPOINTS = 25
TRUNCATION_MARKER = "...[TRUNCATED]"

SKIP_DIRS = frozenset(
    {
        "node_modules",
        ".git",
        ".next",
        "dist",
        "build",
        "target",
        "venv",
        ".venv",
        "__pycache__",
        ".reverse-learn",
        "coverage",
    }
)

ENV_EXAMPLE_NAMES = frozenset({".env.example", ".env.sample", ".env.template"})
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
WINDOWS_RESERVED_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$",
    re.IGNORECASE,
)
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".tsx": "TypeScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".c": "C",
    ".h": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".php": "PHP",
    ".rb": "Ruby",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".html": "HTML",
    ".sql": "SQL",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".md": "Markdown",
    ".prisma": "Prisma",
    ".graphql": "GraphQL",
    ".gql": "GraphQL",
    ".vue": "Vue",
    ".svelte": "Svelte",
}

KNOWN_CONFIG_NAMES = frozenset(
    {
        "tsconfig.json",
        "jsconfig.json",
        "next.config.js",
        "next.config.mjs",
        "next.config.ts",
        "vite.config.js",
        "vite.config.ts",
        "vite.config.mjs",
        "tailwind.config.js",
        "tailwind.config.ts",
        "postcss.config.js",
        "postcss.config.mjs",
        "eslint.config.js",
        "eslint.config.mjs",
        "biome.json",
        "biome.jsonc",
        "ruff.toml",
        ".ruff.toml",
        "Dockerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
        "vercel.json",
        "wrangler.toml",
        "wrangler.jsonc",
        "tauri.conf.json",
    }
)

KNOWN_CONFIG_REL_PATHS = frozenset(
    {
        "prisma/schema.prisma",
        "src-tauri/tauri.conf.json",
    }
)

ENTRYPOINT_BASENAMES = frozenset(
    {
        "page.tsx",
        "page.ts",
        "page.jsx",
        "page.js",
        "layout.tsx",
        "route.ts",
        "route.js",
        "middleware.ts",
        "middleware.js",
        "proxy.ts",
        "main.py",
        "app.py",
        "server.py",
        "wsgi.py",
        "asgi.py",
        "manage.py",
        "index.ts",
        "index.tsx",
        "index.js",
        "index.jsx",
        "server.ts",
        "server.js",
        "main.ts",
        "main.js",
        "main.rs",
        "lib.rs",
        "schema.prisma",
        "Dockerfile",
    }
)

# Defense-in-depth secret redaction patterns (order matters: PEM block first).
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]{0,40}PRIVATE KEY-----|\Z)",
            re.DOTALL,
        ),
        "[REDACTED]",
    ),
    (
        re.compile(r"([A-Za-z][A-Za-z0-9+.-]{0,15}://[^:\s/@]*:)([^@\s/]+)(@)"),
        r"\1[REDACTED]\3",
    ),
    (
        re.compile(r"(Bearer\s+)(\S+)", re.IGNORECASE),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}"
            r"|AIza[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
        ),
        "[REDACTED]",
    ),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        "[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)((?:api[_-]?key|secret|token|password|passwd)[\"']?\s*[:=]\s*)"
            r"(?:\"((?:[^\"\\]|\\.)*)(?:\"|$)|'((?:[^'\\]|\\.)*)(?:'|$)|([^\s\"',;]+))"
        ),
        lambda m: (
            f'{m.group(1)}"[REDACTED]"'
            if m.group(2) is not None
            else (
                f"{m.group(1)}'[REDACTED]'"
                if m.group(3) is not None
                else f"{m.group(1)}[REDACTED]"
            )
        ),
    ),
)

_RE_REQ_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")
_URL_PREFIXES = ("git+", "http://", "https://", "file://", "svn+", "hg+", "bzr+", "ssh://")
_MAX_MANIFEST_NAME_CHARS = 128


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _redact_value(v) for k, v in value.items()}
    return value


class RLToolError(Exception):
    """Structured domain, validation, or environment error mapped to JSON output."""

    def __init__(
        self,
        code: str,
        message: str,
        exit_code: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        safe_message = redact_secrets(message)
        super().__init__(safe_message)
        self.code = code
        self.message = safe_message
        self.exit_code = exit_code
        self.details = _redact_value(details) if details else {}


class _JSONArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises RLToolError instead of printing plain text."""

    def error(self, message: str):
        raise RLToolError(
            code="ERR_INVALID_ARGS",
            message=message,
            exit_code=2,
            details={},
        )


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _configure_stdio_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def redact_secrets(text: str) -> str:
    """Scrub common secret formats from text prior to emission or persistence."""
    if not text:
        return text
    result = text
    for pattern, replacement in _SECRET_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def _cap_and_decode(raw: bytes, max_bytes: int = MAX_SUBPROCESS_BYTES) -> str:
    truncated = len(raw) > max_bytes
    chunk = raw[:max_bytes]
    decoded = redact_secrets(chunk.decode("utf-8", errors="replace"))
    if truncated:
        decoded += TRUNCATION_MARKER
    return decoded


def _is_reparse_or_symlink(path: Path | os.DirEntry[str]) -> bool:
    """Return True for POSIX/Windows symlinks and Windows NTFS junctions/reparse points."""
    try:
        if path.is_symlink():
            return True
        if isinstance(path, Path):
            target_str = str(path)
            if hasattr(os.path, "isjunction") and os.path.isjunction(target_str):
                return True
            st = os.lstat(target_str)
        else:
            if hasattr(path, "is_junction") and path.is_junction():
                return True
            st = path.stat(follow_symlinks=False)
        attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        return bool(attrs & reparse_flag)
    except OSError:
        return True


def is_secret_filename(rel_path: str | Path) -> bool:
    """Return True if rel_path matches the hard non-read secret denylist (REQ-01)."""
    raw = rel_path.as_posix() if isinstance(rel_path, Path) else str(rel_path)
    name = raw.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name in ENV_EXAMPLE_NAMES:
        return False
    if name == ".env" or name.startswith(".env.") or name in {".envrc", ".npmrc"}:
        return True
    if name.endswith((".pem", ".key", ".p12", ".pfx")):
        return True
    if name.startswith(("id_rsa", "id_ed25519", "id_ecdsa")):
        return True
    if "credentials" in name and name.endswith((".json", ".yaml", ".yml")):
        return True
    return False


def _validate_relative_segments(normalized: str) -> None:
    if not normalized or normalized == ".":
        return
    for seg in normalized.split("/"):
        if not seg or seg == ".":
            continue
        if seg == "..":
            raise RLToolError(
                "ERR_PATH_OUTSIDE_REPO",
                f"Path traversal segment rejected: {normalized!r}",
                exit_code=2,
            )
        if ":" in seg:
            raise RLToolError(
                "ERR_UNSAFE_PATH",
                f"Colon or stream specifier rejected in path: {normalized!r}",
                exit_code=2,
            )
        if seg.endswith((".", " ")):
            raise RLToolError(
                "ERR_UNSAFE_PATH",
                f"Trailing dot or space rejected in path: {normalized!r}",
                exit_code=2,
            )
        if WINDOWS_RESERVED_RE.match(seg):
            raise RLToolError(
                "ERR_UNSAFE_PATH",
                f"Windows reserved device name rejected in path: {normalized!r}",
                exit_code=2,
            )


def resolve_safe_path(
    repo_root: Path,
    raw_path: str,
    *,
    allow_absolute_inside_repo: bool = False,
) -> Path:
    """Resolve raw_path strictly within repo_root with portable safety checks (T-01)."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise RLToolError("ERR_UNSAFE_PATH", "Path must be a non-empty string.", exit_code=2)
    if "\x00" in raw_path:
        raise RLToolError("ERR_UNSAFE_PATH", "NUL byte rejected in path.", exit_code=2)

    normalized = raw_path.replace("\\", "/")
    # Reject UNC paths immediately before calling .resolve() to avoid Windows SMB probes.
    if normalized.startswith("//"):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            f"UNC path rejected: {raw_path!r}",
            exit_code=2,
        )
    has_drive = bool(WINDOWS_DRIVE_RE.match(normalized))
    if has_drive and (len(normalized) < 3 or normalized[2] != "/"):
        raise RLToolError(
            "ERR_UNSAFE_PATH",
            f"Windows drive-relative path rejected: {raw_path!r}",
            exit_code=2,
        )
    is_abs = normalized.startswith("/") or has_drive

    try:
        resolved_root = repo_root.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_REPO_NOT_FOUND", f"Invalid repository root: {exc}", exit_code=3) from exc

    if is_abs:
        if not allow_absolute_inside_repo:
            raise RLToolError(
                "ERR_PATH_OUTSIDE_REPO",
                f"Absolute path rejected: {raw_path!r}",
                exit_code=2,
            )
        # Check raw segments before resolution so embedded '..' never passes (T-01).
        tail = normalized[3:] if has_drive else normalized.lstrip("/")
        _validate_relative_segments(tail)
        candidate_input = Path(raw_path)
        try:
            resolved_candidate = candidate_input.resolve()
        except (OSError, RuntimeError) as exc:
            raise RLToolError("ERR_UNSAFE_PATH", f"Cannot resolve path: {exc}", exit_code=2) from exc
        if not resolved_candidate.is_relative_to(resolved_root):
            raise RLToolError(
                "ERR_PATH_OUTSIDE_REPO",
                f"Path escapes repository root: {raw_path!r}",
                exit_code=2,
            )
        rel_str = resolved_candidate.relative_to(resolved_root).as_posix()
        _validate_relative_segments(rel_str)
        return resolved_candidate

    _validate_relative_segments(normalized)
    candidate_input = resolved_root / normalized
    try:
        resolved_candidate = candidate_input.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_UNSAFE_PATH", f"Cannot resolve path: {exc}", exit_code=2) from exc

    if not resolved_candidate.is_relative_to(resolved_root):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            f"Path escapes repository root: {raw_path!r}",
            exit_code=2,
        )
    # Re-validate resolved relative segments so symlinks cannot target reserved names/ADS.
    rel_str = resolved_candidate.relative_to(resolved_root).as_posix()
    _validate_relative_segments(rel_str)
    return resolved_candidate


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-standard JSON constant rejected: {token}")


def write_json_atomic(
    path: Path,
    payload: Any,
    *,
    dir_mode: int = 0o700,
    file_mode: int = 0o600,
) -> bytes:
    """Serialize payload in memory and atomically replace path (INV-02, T-07)."""
    try:
        encoded = (
            json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise RLToolError("ERR_SCHEMA_INVALID", f"Payload is not valid JSON: {exc}", exit_code=2) from exc

    parent = path.parent
    try:
        if not parent.exists():
            parent.mkdir(parents=True, exist_ok=True)
            if os.name == "posix":
                try:
                    os.chmod(parent, dir_mode)
                except OSError:
                    pass
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Failed to create directory {parent}: {exc}", exit_code=3) from exc

    tmp_path = parent / f".tmp-{os.getpid()}-{secrets.token_hex(6)}"
    fd: int | None = None
    created_tmp = False
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_BINARY"):
            flags |= os.O_BINARY
        fd = os.open(str(tmp_path), flags, file_mode)
        created_tmp = True
        view = memoryview(encoded)
        total = 0
        while total < len(view):
            written = os.write(fd, view[total:])
            if written <= 0:
                raise OSError("Short write while persisting temporary JSON file")
            total += written
        os.fsync(fd)
        os.close(fd)
        fd = None
        os.replace(tmp_path, path)
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Atomic write failed for {path.name}: {exc}", exit_code=3) from exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if created_tmp and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return encoded


def _is_exact_type(value: Any, expected: type | tuple[type, ...]) -> bool:
    types = expected if isinstance(expected, tuple) else (expected,)
    for t in types:
        if t is int and isinstance(value, bool):
            continue
        if t is float and isinstance(value, bool):
            continue
        if isinstance(value, t):
            return True
    return False


def read_json_untrusted(
    path: Path,
    *,
    expected_version: int = SCHEMA_VERSION,
    required_types: dict[str, type | tuple[type, ...]] | None = None,
) -> dict[str, Any]:
    """Parse persisted JSON strictly as untrusted input (schemas.md §2.3)."""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            f"Invalid UTF-8 encoding in {path.name}: {exc}",
            exit_code=2,
        ) from exc
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Cannot read JSON file {path.name}: {exc}", exit_code=3) from exc

    try:
        data = json.loads(raw_text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            f"Malformed JSON in {path.name}: {exc}",
            exit_code=2,
        ) from exc

    if not isinstance(data, dict):
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            f"Expected JSON object root in {path.name}.",
            exit_code=2,
        )

    ver = data.get("schema_version")
    if isinstance(ver, bool) or not isinstance(ver, int) or ver != expected_version:
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            f"Unsupported schema_version in {path.name}: expected {expected_version}, got {ver!r}.",
            exit_code=2,
        )

    if required_types:
        for field, expected_type in required_types.items():
            if field not in data:
                raise RLToolError(
                    "ERR_CORRUPT_STATE",
                    f"Missing required field {field!r} in {path.name}.",
                    exit_code=2,
                )
            if not _is_exact_type(data[field], expected_type):
                raise RLToolError(
                    "ERR_CORRUPT_STATE",
                    f"Invalid type for field {field!r} in {path.name}.",
                    exit_code=2,
                )

    return data


def run_git(
    repo_root: Path,
    args: list[str],
    *,
    timeout: int = DEFAULT_GIT_TIMEOUT,
    check: bool = True,
) -> tuple[int, str, str]:
    """Execute git with shell=False, bounded timeout, and redacted output (INV-03, T-04)."""
    cmd = ["git", *args]
    try:
        proc = subprocess.run(
            cmd,
            shell=False,
            cwd=str(repo_root),
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RLToolError(
            "ERR_GIT_TIMEOUT",
            f"git command timed out after {timeout}s: {' '.join(args[:3])}",
            exit_code=3,
            details={"args": args[:4], "timeout_seconds": timeout},
        ) from exc
    except OSError as exc:
        raise RLToolError(
            "ERR_GIT_FAILED",
            f"Failed to invoke git: {exc}",
            exit_code=3,
        ) from exc

    stdout = _cap_and_decode(proc.stdout or b"")
    stderr = _cap_and_decode(proc.stderr or b"")
    if check and proc.returncode != 0:
        raise RLToolError(
            "ERR_GIT_FAILED",
            f"git exited {proc.returncode}: {stderr.strip() or stdout.strip()}",
            exit_code=3,
            details={"returncode": proc.returncode, "stderr": stderr.strip()},
        )
    return proc.returncode, stdout, stderr


def _strip_toml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "'" and not in_double:
            in_single = not in_single
        elif ch == "#" and not in_single and not in_double:
            return line[:idx]
    return line


def _parse_toml_string(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return text[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1]
    return text


def _parse_toml_array(raw: str) -> list[str]:
    inner = raw.strip()
    if inner.startswith("["):
        inner = inner[1:]
    if inner.endswith("]"):
        inner = inner[:-1]
    items: list[str] = []
    for match in re.finditer(r'"((?:[^"\\]|\\.)*)"|\'([^\']*)\'', inner):
        if match.group(1) is not None:
            items.append(match.group(1).replace('\\"', '"').replace("\\\\", "\\"))
        else:
            items.append(match.group(2))
    return items


def _split_toml_key_path(header: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    for ch in header:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
        elif ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
        elif ch == "." and not in_single and not in_double:
            part = _parse_toml_string("".join(buf))
            if part:
                parts.append(part)
            buf = []
        else:
            buf.append(ch)
    tail = _parse_toml_string("".join(buf))
    if tail:
        parts.append(tail)
    return parts


def _update_array_state(text: str, depth: int, in_single: bool, in_double: bool) -> tuple[int, bool, bool, bool]:
    escaped = False
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "'" and not in_double:
            in_single = not in_single
        elif not in_single and not in_double:
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return depth, in_single, in_double, True
    return depth, in_single, in_double, False


def _parse_toml_fallback(text: str) -> dict[str, Any]:
    """Minimal stdlib TOML subset parser for Python 3.10 compatibility."""
    root: dict[str, Any] = {}
    section_path: list[str] = []
    in_array_table = False
    pending_key_parts: list[str] | None = None
    pending_buf: list[str] = []
    arr_state: tuple[int, bool, bool] = (0, False, False)

    def _current_table() -> dict[str, Any]:
        node = root
        for part in section_path:
            existing = node.get(part)
            if not isinstance(existing, dict):
                existing = {}
                node[part] = existing
            node = existing
        return node

    def _assign_dotted(table: dict[str, Any], key_parts: list[str], value: Any) -> None:
        node = table
        for part in key_parts[:-1]:
            existing = node.get(part)
            if not isinstance(existing, dict):
                existing = {}
                node[part] = existing
            node = existing
        if key_parts:
            node[key_parts[-1]] = value

    for raw_line in text.splitlines():
        line = _strip_toml_comment(raw_line).strip()
        if not line:
            continue

        if pending_key_parts is not None:
            pending_buf.append(line)
            d, s, q, closed = _update_array_state(line, *arr_state)
            arr_state = (d, s, q)
            if closed:
                if not in_array_table:
                    _assign_dotted(
                        _current_table(),
                        pending_key_parts,
                        _parse_toml_array(" ".join(pending_buf)),
                    )
                pending_key_parts = None
                pending_buf = []
                arr_state = (0, False, False)
            continue

        if line.startswith("[[") and line.endswith("]]"):
            # Do not bleed [[bin]]/[[bench]] entries into prior [package]/[dependencies] tables.
            section_path = []
            in_array_table = True
            continue

        if line.startswith("[") and line.endswith("]"):
            header = line[1:-1].strip()
            section_path = _split_toml_key_path(header)
            in_array_table = False
            _current_table()
            continue

        if in_array_table or "=" not in line:
            continue
        key_raw, val_raw = line.split("=", 1)
        key_parts = _split_toml_key_path(key_raw.strip())
        if not key_parts:
            continue
        val = val_raw.strip()
        table = _current_table()

        if val.startswith("["):
            d, s, q, closed = _update_array_state(val, 0, False, False)
            if closed:
                _assign_dotted(table, key_parts, _parse_toml_array(val))
            else:
                pending_key_parts = key_parts
                pending_buf = [val]
                arr_state = (d, s, q)
        elif val.startswith("{") and val.endswith("}"):
            _assign_dotted(table, key_parts, {"_inline": val})
        elif val.startswith(('"', "'")):
            _assign_dotted(table, key_parts, _parse_toml_string(val))
        else:
            _assign_dotted(table, key_parts, val)

    return root


def _parse_toml(text: str) -> dict[str, Any]:
    if _tomllib is not None:
        return _tomllib.loads(text)
    return _parse_toml_fallback(text)


def _count_nonempty_loc(file_path: Path, size_bytes: int) -> int:
    """Single-open binary sniff + fast non-empty line count."""
    if size_bytes <= 0 or size_bytes > MAX_LOC_FILE_BYTES:
        return 0
    try:
        with open(file_path, "rb") as fh:
            head = fh.read(BINARY_SNIFF_BYTES)
            if b"\x00" in head:
                return 0
            if size_bytes <= BINARY_SNIFF_BYTES:
                data = head
            else:
                data = head + fh.read(MAX_LOC_FILE_BYTES - len(head) + 1)
    except OSError:
        return 0
    if len(data) > MAX_LOC_FILE_BYTES:
        return 0
    return sum(1 for line in data.splitlines() if line.strip())


def _read_text_bounded(file_path: Path, max_bytes: int = MAX_LOC_FILE_BYTES) -> str | None:
    """Read UTF-8 text bounded by max_bytes to prevent manifest RAM bombs (T-05)."""
    try:
        if file_path.stat().st_size > max_bytes:
            return None
        with open(file_path, "rb") as fh:
            raw = fh.read(max_bytes + 1)
        if len(raw) > max_bytes or b"\x00" in raw[:BINARY_SNIFF_BYTES]:
            return None
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return None


def _parse_env_example_keys(file_path: Path) -> set[str]:
    """Extract valid identifier keys left of '=' only; discard values (REQ-02)."""
    keys: set[str] = set()
    text = _read_text_bounded(file_path)
    if text is None:
        return keys
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        left = line.split("=", 1)[0].strip()
        if left.startswith("export "):
            left = left[7:].strip()
        if ENV_KEY_RE.match(left):
            keys.add(left)
    return keys


def _parse_package_json(file_path: Path) -> dict[str, Any] | None:
    text = _read_text_bounded(file_path)
    if text is None:
        return None
    try:
        raw = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    scripts_raw = raw.get("scripts")
    scripts: dict[str, str] = {}
    if isinstance(scripts_raw, dict):
        for k, v in sorted(scripts_raw.items()):
            if isinstance(k, str) and isinstance(v, str):
                scripts[k] = redact_secrets(v)[:240]
    deps = raw.get("dependencies")
    dev_deps = raw.get("devDependencies")
    return {
        "path": "package.json",
        "scripts": scripts,
        "dependencies": sorted(k for k in deps if isinstance(k, str)) if isinstance(deps, dict) else [],
        "dev_dependencies": (
            sorted(k for k in dev_deps if isinstance(k, str)) if isinstance(dev_deps, dict) else []
        ),
    }


def _parse_pyproject_toml(file_path: Path) -> dict[str, Any] | None:
    text = _read_text_bounded(file_path)
    if text is None:
        return None
    try:
        parsed = _parse_toml(text)
    except ValueError:
        return None
    project = parsed.get("project") if isinstance(parsed, dict) else None
    name = project.get("name") if isinstance(project, dict) else None
    deps_raw = project.get("dependencies") if isinstance(project, dict) else None
    deps = [redact_secrets(str(d)) for d in deps_raw if isinstance(d, str)] if isinstance(deps_raw, list) else []
    return {
        "path": "pyproject.toml",
        "project_name": redact_secrets(name) if isinstance(name, str) else None,
        "dependencies": sorted(deps),
    }


def _parse_requirements_txt(file_path: Path) -> dict[str, Any] | None:
    text = _read_text_bounded(file_path)
    if text is None:
        return None
    deps: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        if line.lower().startswith(_URL_PREFIXES):
            continue
        match = _RE_REQ_NAME.match(line)
        if match:
            deps.append(match.group(1))
    return {
        "path": "requirements.txt",
        "dependencies": sorted(set(deps)),
    }


def _parse_cargo_toml(file_path: Path) -> dict[str, Any] | None:
    text = _read_text_bounded(file_path)
    if text is None:
        return None
    try:
        parsed = _parse_toml(text)
    except ValueError:
        return None
    pkg = parsed.get("package") if isinstance(parsed, dict) else None
    name = pkg.get("name") if isinstance(pkg, dict) else None
    deps_raw = parsed.get("dependencies") if isinstance(parsed, dict) else None
    deps = sorted(k for k in deps_raw if isinstance(k, str)) if isinstance(deps_raw, dict) else []
    return {
        "path": "Cargo.toml",
        "package_name": redact_secrets(name) if isinstance(name, str) else None,
        "dependencies": deps,
    }


def _detect_local_git_repo(repo_root: Path) -> bool:
    """Return True only when repo_root itself owns a .git dir/file (no parent walk-up)."""
    dot_git = repo_root / ".git"
    if not dot_git.exists():
        return False
    rc, stdout, _ = run_git(repo_root, ["rev-parse", "--show-toplevel"], check=False)
    if rc != 0:
        return False
    top = stdout.strip()
    if not top:
        return False
    try:
        return Path(top).resolve() == repo_root.resolve()
    except OSError:
        return False


def _ensure_git_exclude(repo_root: Path) -> bool:
    """Idempotently add '.reverse-learn/' to git's local info/exclude file."""
    rc, stdout, _ = run_git(repo_root, ["rev-parse", "--git-path", "info/exclude"], check=False)
    if rc != 0:
        return False
    raw_exclude = stdout.strip()
    if not raw_exclude:
        return False
    exclude_path = Path(raw_exclude)
    if not exclude_path.is_absolute():
        exclude_path = repo_root / exclude_path
    try:
        exclude_path.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude_path.read_text(encoding="utf-8", errors="replace") if exclude_path.exists() else ""
        lines = [line.strip() for line in existing.splitlines()]
        if ".reverse-learn/" in lines:
            return True
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        with open(exclude_path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"{prefix}.reverse-learn/\n")
        return True
    except OSError:
        return False


def _collect_git_summary(repo_root: Path, existing_non_secret: set[str]) -> tuple[dict[str, Any], bool]:
    empty: dict[str, Any] = {
        "has_commits": False,
        "commit_count": 0,
        "latest_commit_date": None,
        "hotspots": [],
    }
    rc, _, _ = run_git(repo_root, ["rev-parse", "--verify", "HEAD"], check=False)
    if rc != 0:
        return empty, False

    rc_count, out_count, _ = run_git(repo_root, ["rev-list", "--count", "HEAD"], check=False)
    commit_count = int(out_count.strip()) if rc_count == 0 and out_count.strip().isdigit() else 0

    rc_date, out_date, _ = run_git(repo_root, ["log", "-1", "--format=%cs"], check=False)
    latest_date = out_date.strip() if rc_date == 0 and out_date.strip() else None

    log_truncated = False
    hotspots: list[dict[str, Any]] = []
    rc_log, out_log, _ = run_git(
        repo_root,
        ["-c", "core.quotepath=false", "log", "-n", str(MAX_GIT_LOG_COMMITS), "--name-only", "--pretty=format:%x1e"],
        check=False,
    )
    if rc_log == 0 and out_log:
        if out_log.endswith(TRUNCATION_MARKER):
            log_truncated = True
            out_log = out_log[: -len(TRUNCATION_MARKER)]
            # Drop potentially cut trailing line after truncation.
            if "\n" in out_log:
                out_log = out_log.rsplit("\n", 1)[0]
            else:
                out_log = ""
        counts: Counter[str] = Counter()
        for commit_block in out_log.split("\x1e"):
            seen_in_commit: set[str] = set()
            for raw_line in commit_block.splitlines():
                rel = raw_line.strip().replace("\\", "/")
                if not rel or is_secret_filename(rel):
                    continue
                if rel in existing_non_secret and rel not in seen_in_commit:
                    seen_in_commit.add(rel)
                    counts[rel] += 1
        ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:MAX_HOTSPOTS]
        hotspots = [{"path": p, "commits": c} for p, c in ranked]

    return (
        {
            "has_commits": True,
            "commit_count": commit_count,
            "latest_commit_date": latest_date,
            "hotspots": hotspots,
        },
        log_truncated,
    )


def _serialize_json(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def _trim_recon_to_budget(recon: dict[str, Any]) -> tuple[dict[str, Any], bytes]:
    """Deterministically trim recon.json to <= 24,576 UTF-8 bytes (INV-04)."""
    encoded = _serialize_json(recon)
    if len(encoded) <= MAX_RECON_BYTES:
        return recon, encoded

    recon["truncated"] = True

    def _fits() -> bytes | None:
        raw = _serialize_json(recon)
        return raw if len(raw) <= MAX_RECON_BYTES else None

    # Step 1: Trim directory tree list.
    for limit in (100, 40, 15, 0):
        recon["tree_depth_3"] = recon["tree_depth_3"][:limit]
        if (raw := _fits()) is not None:
            return recon, raw

    # Step 2: Trim largest_files.
    for limit in (15, 8, 3, 0):
        recon["largest_files"] = recon["largest_files"][:limit]
        if (raw := _fits()) is not None:
            return recon, raw

    # Step 3: Trim candidate_entrypoints.
    for limit in (15, 8, 3, 0):
        recon["candidate_entrypoints"] = recon["candidate_entrypoints"][:limit]
        if (raw := _fits()) is not None:
            return recon, raw

    # Step 4: Trim git hotspots.
    git_summary = recon.get("git_summary", {})
    for limit in (10, 5, 0):
        if isinstance(git_summary.get("hotspots"), list):
            git_summary["hotspots"] = git_summary["hotspots"][:limit]
        if (raw := _fits()) is not None:
            return recon, raw

    # Step 5: Trim manifest dependency lists, scripts, and env_example_keys.
    manifests = recon.get("manifests", {})
    for limit in (30, 10, 0):
        for mkey in ("package_json", "pyproject_toml", "requirements_txt", "cargo_toml"):
            entry = manifests.get(mkey)
            if isinstance(entry, dict):
                if isinstance(entry.get("dependencies"), list):
                    entry["dependencies"] = entry["dependencies"][:limit]
                if isinstance(entry.get("dev_dependencies"), list):
                    entry["dev_dependencies"] = entry["dev_dependencies"][:limit]
                if isinstance(entry.get("scripts"), dict):
                    keys = list(entry["scripts"].keys())[:limit]
                    entry["scripts"] = {k: entry["scripts"][k] for k in keys}
        if isinstance(manifests.get("env_example_keys"), list):
            manifests["env_example_keys"] = manifests["env_example_keys"][: max(limit, 0)]
        if (raw := _fits()) is not None:
            return recon, raw

    # Step 6: Trim detected_configs, secret list, and unbounded string fields if still oversized.
    for limit in (20, 5, 0):
        if isinstance(manifests.get("detected_configs"), list):
            manifests["detected_configs"] = manifests["detected_configs"][:limit]
        if isinstance(recon.get("secret_files_present_unopened"), list):
            recon["secret_files_present_unopened"] = recon["secret_files_present_unopened"][:limit]
        if (raw := _fits()) is not None:
            return recon, raw

    if isinstance(recon.get("repo_name"), str) and len(recon["repo_name"]) > _MAX_MANIFEST_NAME_CHARS:
        recon["repo_name"] = recon["repo_name"][:_MAX_MANIFEST_NAME_CHARS]
    for mkey, name_key in (("pyproject_toml", "project_name"), ("cargo_toml", "package_name")):
        entry = manifests.get(mkey)
        if isinstance(entry, dict) and isinstance(entry.get(name_key), str):
            if len(entry[name_key]) > _MAX_MANIFEST_NAME_CHARS:
                entry[name_key] = entry[name_key][:_MAX_MANIFEST_NAME_CHARS]
    if (raw := _fits()) is not None:
        return recon, raw

    by_lang = recon.get("totals", {}).get("by_language", {})
    if isinstance(by_lang, dict):
        top_langs = sorted(by_lang.items(), key=lambda kv: (-kv[1]["loc"], kv[0]))
        for limit in (10, 5, 0):
            recon["totals"]["by_language"] = dict(top_langs[:limit])
            if (raw := _fits()) is not None:
                return recon, raw

    raise RLToolError(
        "ERR_SCHEMA_INVALID",
        f"recon.json exceeds {MAX_RECON_BYTES} bytes even after truncation.",
        exit_code=2,
    )


def _count_loc_for_item(item: tuple[str, str, int, str | None]) -> int:
    return _count_nonempty_loc(Path(item[0]), item[2])


def run_recon(repo_path: Path | str) -> dict[str, Any]:
    """Perform deterministic, secret-safe repository reconnaissance (REQ-01, REQ-02, INV-04)."""
    raw_repo = str(repo_path) if not isinstance(repo_path, Path) else str(repo_path)
    if not raw_repo.strip():
        raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
    repo_p = Path(raw_repo)
    if not repo_p.exists() or not repo_p.is_dir():
        raise RLToolError(
            "ERR_REPO_NOT_FOUND",
            f"Repository directory not found: {repo_p}",
            exit_code=3,
        )
    try:
        repo_root = repo_p.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_REPO_NOT_FOUND", f"Invalid repository root: {exc}", exit_code=3) from exc

    rl_dir = repo_root / ".reverse-learn"
    if os.path.lexists(rl_dir) and _is_reparse_or_symlink(rl_dir):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            "Refusing to write inside symlinked or junctioned .reverse-learn directory.",
            exit_code=2,
        )
    resolve_safe_path(repo_root, ".reverse-learn/recon.json")

    files_scanned = 0
    total_loc = 0
    truncated = False
    by_language: dict[str, dict[str, int]] = {}
    tree_dirs: set[str] = set()
    secret_files: list[str] = []
    detected_configs: list[str] = []
    entrypoints: list[str] = []
    largest_files: list[dict[str, Any]] = []
    existing_non_secret: set[str] = set()
    env_example_keys: set[str] = set()
    env_example_paths: list[Path] = []
    non_secret_items: list[tuple[str, str, int, str | None]] = []

    stack: list[tuple[str, str, int]] = [(str(repo_root), "", 0)]
    while stack and not truncated:
        dirpath, rel_dir_posix, depth = stack.pop()
        subdirs: list[tuple[str, str, int]] = []
        file_entries: list[os.DirEntry[str]] = []
        try:
            with os.scandir(dirpath) as it:
                for entry in it:
                    name = entry.name
                    if _is_reparse_or_symlink(entry):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if name not in SKIP_DIRS:
                            child_rel = name if not rel_dir_posix else f"{rel_dir_posix}/{name}"
                            child_depth = depth + 1
                            if child_depth <= 3:
                                tree_dirs.add(f"{child_rel}/")
                            subdirs.append((entry.path, child_rel, child_depth))
                    elif entry.is_file(follow_symlinks=False):
                        file_entries.append(entry)
        except OSError:
            continue

        # Sort deterministic traversal order; push reversed so pop() visits ascending.
        subdirs.sort(key=lambda item: item[1])
        for sub in reversed(subdirs):
            stack.append(sub)

        file_entries.sort(key=lambda e: e.name)
        for entry in file_entries:
            fname = entry.name
            rel_posix = fname if not rel_dir_posix else f"{rel_dir_posix}/{fname}"

            # REQ-01: Check hard secret denylist BEFORE any open(), stat(), or queuing.
            if is_secret_filename(rel_posix):
                secret_files.append(rel_posix)
                continue

            if files_scanned >= MAX_WALK_FILES:
                truncated = True
                break

            files_scanned += 1
            existing_non_secret.add(rel_posix)

            try:
                size_bytes = entry.stat(follow_symlinks=False).st_size
            except OSError:
                size_bytes = 0

            ext = os.path.splitext(fname)[1].lower()
            lang = LANGUAGE_BY_EXT.get(ext)
            non_secret_items.append((entry.path, rel_posix, size_bytes, lang))

            if not rel_dir_posix and fname.lower() in ENV_EXAMPLE_NAMES:
                env_example_paths.append(Path(entry.path))

            if (
                (not rel_dir_posix and fname in KNOWN_CONFIG_NAMES)
                or rel_posix in KNOWN_CONFIG_REL_PATHS
                or (rel_dir_posix == ".github/workflows" and ext in {".yml", ".yaml"})
            ):
                detected_configs.append(rel_posix)

            if fname in ENTRYPOINT_BASENAMES:
                entrypoints.append(rel_posix)

    # Phase B: Read-only LOC counting (bounded threads overlap NTFS/AV open latency).
    if len(non_secret_items) < 64:
        loc_results = [_count_loc_for_item(item) for item in non_secret_items]
    else:
        max_workers = min(8, (os.cpu_count() or 4) * 2)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            loc_results = list(executor.map(_count_loc_for_item, non_secret_items, chunksize=64))

    # Phase C: Single-threaded deterministic aggregation.
    for (_, rel_posix, size_bytes, lang), loc in zip(non_secret_items, loc_results):
        total_loc += loc
        if lang is not None:
            lang_entry = by_language.setdefault(lang, {"files": 0, "loc": 0})
            lang_entry["files"] += 1
            lang_entry["loc"] += loc
        largest_files.append({"path": rel_posix, "loc": loc, "bytes": size_bytes})

    for env_path in env_example_paths:
        env_example_keys.update(_parse_env_example_keys(env_path))

    largest_files.sort(key=lambda item: (-item["bytes"], item["path"]))
    sorted_by_lang = {
        k: by_language[k]
        for k in sorted(by_language, key=lambda name: (-by_language[name]["loc"], name))
    }

    manifests: dict[str, Any] = {
        "env_example_keys": sorted(env_example_keys),
        "detected_configs": sorted(set(detected_configs)),
    }

    pkg_path = repo_root / "package.json"
    if not _is_reparse_or_symlink(pkg_path) and pkg_path.is_file():
        parsed_pkg = _parse_package_json(pkg_path)
        if parsed_pkg is not None:
            manifests["package_json"] = parsed_pkg

    pyproject_path = repo_root / "pyproject.toml"
    if not _is_reparse_or_symlink(pyproject_path) and pyproject_path.is_file():
        parsed_pyproject = _parse_pyproject_toml(pyproject_path)
        if parsed_pyproject is not None:
            manifests["pyproject_toml"] = parsed_pyproject

    reqs_path = repo_root / "requirements.txt"
    if not _is_reparse_or_symlink(reqs_path) and reqs_path.is_file():
        parsed_reqs = _parse_requirements_txt(reqs_path)
        if parsed_reqs is not None:
            manifests["requirements_txt"] = parsed_reqs

    cargo_path = repo_root / "Cargo.toml"
    if not _is_reparse_or_symlink(cargo_path) and cargo_path.is_file():
        parsed_cargo = _parse_cargo_toml(cargo_path)
        if parsed_cargo is not None:
            manifests["cargo_toml"] = parsed_cargo

    is_git_repo = _detect_local_git_repo(repo_root)
    git_exclude_configured = _ensure_git_exclude(repo_root) if is_git_repo else False
    if is_git_repo:
        git_summary, git_log_truncated = _collect_git_summary(repo_root, existing_non_secret)
        if git_log_truncated:
            truncated = True
    else:
        git_summary = {
            "has_commits": False,
            "commit_count": 0,
            "latest_commit_date": None,
            "hotspots": [],
        }

    recon: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "repo_name": repo_root.name,
        "scanned_at": _utc_now_iso(),
        "is_git_repo": is_git_repo,
        "git_exclude_configured": git_exclude_configured,
        "truncated": truncated,
        "totals": {
            "files_scanned": files_scanned,
            "total_loc": total_loc,
            "by_language": sorted_by_lang,
        },
        "tree_depth_3": sorted(tree_dirs),
        "manifests": manifests,
        "candidate_entrypoints": sorted(set(entrypoints))[:MAX_ENTRYPOINTS],
        "largest_files": largest_files[:MAX_LARGEST_FILES],
        "git_summary": git_summary,
        "secret_files_present_unopened": sorted(set(secret_files)),
    }

    recon, _ = _trim_recon_to_budget(recon)
    out_path = repo_root / ".reverse-learn" / "recon.json"
    written_bytes = write_json_atomic(out_path, recon)

    return {
        "recon_path": ".reverse-learn/recon.json",
        "repo_name": recon["repo_name"],
        "is_git_repo": is_git_repo,
        "git_exclude_configured": git_exclude_configured,
        "truncated": recon["truncated"],
        "bytes_written": len(written_bytes),
        "files_scanned": files_scanned,
        "total_loc": total_loc,
        "secret_files_count": len(secret_files),
    }


_INLINE_CITE_RE = re.compile(r"^(.*):L([0-9]+)(?:-L([0-9]+))?$", re.ASCII)
_MD_LINK_RE = re.compile(
    r"\[(?:[^\[\]\r\n]|\[[^\[\]\r\n]*\])*\]\((<[^<>\r\n]+>|(?:[^()\s\r\n]|\([^()\r\n]*\))+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\)"
)
_MD_FRAG_LINE_RE = re.compile(r"#L([0-9]+)(?:-L([0-9]+))?$", re.ASCII)
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_EVIDENCE_TAG_RE = re.compile(r"\[(?:V|C|I)\](?!\()")
_LIST_ITEM_RE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")
_HEADING_RE = re.compile(r"^ {0,3}#{1,6}\s+")
_SPLIT_LINES_RE = re.compile(r"\r\n|\n|\r")
_MAX_LINE_DIGITS = 18
_CITE_EXTS = frozenset({".md", ".json"})
_CITE_SKIP_DIRS = SKIP_DIRS - {".reverse-learn"}


def _split_lines_strict(text: str) -> list[str]:
    """Split text strictly on CRLF, LF, or CR (never form-feed or Unicode separators)."""
    if not text:
        return []
    parts = _SPLIT_LINES_RE.split(text)
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _parse_line_number(raw_digits: str) -> int | None:
    if not raw_digits or len(raw_digits) > _MAX_LINE_DIGITS:
        return None
    try:
        return int(raw_digits)
    except ValueError:
        return None


def _is_escaped(text: str, index: int) -> bool:
    """Return True if index is preceded by an odd number of backslashes."""
    backslashes = 0
    pos = index - 1
    while pos >= 0 and text[pos] == "\\":
        backslashes += 1
        pos -= 1
    return (backslashes % 2) == 1


def _scan_inline_code_spans(line: str) -> list[tuple[int, int, str, int]]:
    """Return (start, end, inner_text, fence_len) in O(n) using length-grouped run index."""
    runs: list[tuple[int, int]] = []
    by_len: dict[int, list[int]] = {}
    n = len(line)
    i = 0
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            run_len = j - i
            runs.append((i, run_len))
            by_len.setdefault(run_len, []).append(len(runs) - 1)
            i = j
        else:
            i += 1
    if not runs:
        return []

    spans: list[tuple[int, int, str, int]] = []
    cursors: dict[int, int] = {length: 0 for length in by_len}
    pos_idx = 0
    while pos_idx < len(runs):
        start, tick_len = runs[pos_idx]
        if _is_escaped(line, start):
            pos_idx += 1
            continue
        group = by_len[tick_len]
        cur = cursors[tick_len]
        while cur < len(group) and group[cur] <= pos_idx:
            cur += 1
        cursors[tick_len] = cur
        if cur < len(group):
            close_run_idx = group[cur]
            close_start, _ = runs[close_run_idx]
            cursors[tick_len] = cur + 1
            spans.append((start, close_start + tick_len, line[start + tick_len : close_start], tick_len))
            pos_idx = close_run_idx + 1
            continue
        pos_idx += 1
    return spans


def _mask_inline_code_spans(line: str, spans: list[tuple[int, int, str, int]] | None = None) -> str:
    if "`" not in line:
        return line
    if spans is None:
        spans = _scan_inline_code_spans(line)
    if not spans:
        return line
    chars = list(line)
    for start, end, _, _ in spans:
        for idx in range(start, end):
            chars[idx] = " "
    return "".join(chars)


def _file_uri_to_local_path(uri: str) -> str:
    """Decode a file:// URI to a local path string, rejecting remote hosts, UNC, query, and extra fragment."""
    if "?" in uri:
        raise RLToolError(
            "ERR_UNSAFE_PATH",
            f"Query string rejected in file URI citation: {uri!r}",
            exit_code=2,
        )
    if "#" in uri:
        raise RLToolError(
            "ERR_UNSAFE_PATH",
            f"Unexpected fragment rejected in file URI citation: {uri!r}",
            exit_code=2,
        )
    parsed = urlparse(uri)
    if parsed.scheme.lower() != "file":
        raise RLToolError("ERR_UNSAFE_PATH", f"Unsupported URI scheme in citation: {uri!r}", exit_code=2)
    netloc = unquote(parsed.netloc or "")
    if netloc and netloc.lower() != "localhost":
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            f"Remote file URI host rejected: {uri!r}",
            exit_code=2,
        )
    local_path = unquote(parsed.path or "")
    if "\x00" in local_path:
        raise RLToolError("ERR_UNSAFE_PATH", "NUL byte rejected in file URI.", exit_code=2)
    if local_path.startswith("//"):
        raise RLToolError("ERR_PATH_OUTSIDE_REPO", f"UNC file URI rejected: {uri!r}", exit_code=2)
    # Normalize file:///C:/... -> C:/... on Windows.
    if len(local_path) >= 3 and local_path[0] == "/" and local_path[2] == ":" and local_path[1].isalpha():
        local_path = local_path[1:]
    if not local_path:
        raise RLToolError("ERR_UNSAFE_PATH", f"Empty path in file URI: {uri!r}", exit_code=2)
    return local_path


def _strip_link_target(raw_target: str) -> str:
    text = raw_target.strip()
    if text.startswith("<"):
        end_idx = text.find(">")
        if end_idx != -1:
            return text[1:end_idx].strip()
    # Strip optional link title after whitespace.
    parts = text.split(None, 1)
    return parts[0] if parts else text


def _build_line_range_citation(
    line_no: int,
    raw_citation: str,
    raw_path: str,
    start_raw: str,
    end_raw: str | None,
    *,
    is_file_uri: bool,
    check_tag: bool,
) -> dict[str, Any]:
    start_line = _parse_line_number(start_raw)
    end_line = _parse_line_number(end_raw) if end_raw is not None else start_line
    if start_line is None or end_line is None:
        return {
            "artifact_line": line_no,
            "raw_citation": raw_citation,
            "raw_path": raw_path,
            "start_line": 0,
            "end_line": 0,
            "is_file_uri": is_file_uri,
            "parse_error": ("INVALID_LINE_RANGE", f"Line number out of supported bounds in {raw_citation!r}"),
            "check_tag": check_tag,
        }
    return {
        "artifact_line": line_no,
        "raw_citation": raw_citation,
        "raw_path": raw_path,
        "start_line": start_line,
        "end_line": end_line,
        "is_file_uri": is_file_uri,
        "parse_error": None,
        "check_tag": check_tag,
    }


def _extract_citations_from_line(line: str, line_no: int) -> list[dict[str, Any]]:
    """Extract inline code and non-image, non-escaped Markdown link citations from one line."""
    found: list[dict[str, Any]] = []
    code_spans = _scan_inline_code_spans(line) if "`" in line else []

    for start, end, inner, tick_len in code_spans:
        # Only single-backtick code spans are citations (multi-backtick wraps literal examples).
        if tick_len != 1:
            continue
        span = inner.strip()
        cite_match = _INLINE_CITE_RE.fullmatch(span)
        if not cite_match:
            continue
        raw_path = cite_match.group(1).strip()
        found.append(
            _build_line_range_citation(
                line_no,
                line[start:end],
                raw_path,
                cite_match.group(2),
                cite_match.group(3),
                is_file_uri=False,
                check_tag=True,
            )
        )

    masked = _mask_inline_code_spans(line, code_spans)
    for match in _MD_LINK_RE.finditer(masked):
        start_pos = match.start()
        # Skip Markdown images (![alt](...)) and backslash-escaped links (\[label](...)).
        if start_pos > 0 and masked[start_pos - 1] == "!" and not _is_escaped(masked, start_pos - 1):
            continue
        if _is_escaped(masked, start_pos):
            continue
        target = _strip_link_target(match.group(1))
        lower = target.lower()
        if lower.startswith(("http://", "https://")):
            continue
        frag_match = _MD_FRAG_LINE_RE.search(target)
        if not frag_match:
            continue
        base_target = target[: frag_match.start()]
        if not base_target:
            continue
        is_file_uri = lower.startswith("file:")
        if not is_file_uri:
            base_target = unquote(base_target)
        found.append(
            _build_line_range_citation(
                line_no,
                line[match.start() : match.end()],
                base_target,
                frag_match.group(1),
                frag_match.group(2),
                is_file_uri=is_file_uri,
                check_tag=True,
            )
        )

    return found


def _match_fence_open(line: str) -> tuple[str, int] | None:
    """Match a CommonMark opening code fence (0..3 leading spaces; backtick info has no '`')."""
    match = _FENCE_OPEN_RE.match(line)
    if not match:
        return None
    marker = match.group(1)
    if marker[0] == "`" and "`" in line[match.end() :]:
        return None
    return marker[0], len(marker)


def _is_fence_close(line: str, fence_char: str, fence_len: int) -> bool:
    stripped = line.lstrip(" ")
    leading_spaces = len(line) - len(stripped)
    if leading_spaces > 3:
        return False
    tail = stripped.rstrip(" \t")
    return len(tail) >= fence_len and tail == fence_char * len(tail)


def _extract_md_citations(lines: list[str], *, line_offset: int = 0) -> list[dict[str, Any]]:
    """Scan Markdown lines skipping CommonMark fenced code blocks (``` or ~~~, >= 3 chars)."""
    found: list[dict[str, Any]] = []
    fence_char: str | None = None
    fence_len = 0

    for idx, line in enumerate(lines, start=1):
        if fence_char is None:
            opened = _match_fence_open(line)
            if opened is not None:
                fence_char, fence_len = opened
                continue
        else:
            if _is_fence_close(line, fence_char, fence_len):
                fence_char = None
                fence_len = 0
            continue
        found.extend(_extract_citations_from_line(line, line_offset + idx))
    return found


def _is_fence_line(line: str) -> bool:
    return _match_fence_open(line) is not None


def _line_has_real_evidence_tag(line: str) -> bool:
    masked = _mask_inline_code_spans(line)
    for match in _EVIDENCE_TAG_RE.finditer(masked):
        if not _is_escaped(masked, match.start()):
            return True
    return False


def _has_evidence_tag_in_block(lines: list[str], line_no: int) -> bool:
    """Return True if unmasked [V], [C], or [I] appears on line_no or its scoped block."""
    if not lines or line_no < 1 or line_no > len(lines):
        return False
    idx = line_no - 1
    current = lines[idx]
    if _line_has_real_evidence_tag(current):
        return True

    stripped = current.lstrip()
    # Table row or heading: scope strictly to this line.
    if stripped.startswith("|") or _HEADING_RE.match(current):
        return False

    # List item: scope to item line plus contiguous indented continuation lines only.
    list_match = _LIST_ITEM_RE.match(current)
    if list_match:
        base_indent = len(list_match.group(1))
        for j in range(idx + 1, len(lines)):
            nxt = lines[j]
            if not nxt.strip() or _is_fence_line(nxt) or _HEADING_RE.match(nxt) or nxt.lstrip().startswith("|"):
                break
            if _LIST_ITEM_RE.match(nxt):
                break
            if len(nxt) - len(nxt.lstrip()) <= base_indent:
                break
            if _line_has_real_evidence_tag(nxt):
                return True
        return False

    # If this line is an indented continuation of a preceding list item, check that item's block.
    cur_indent = len(current) - len(current.lstrip())
    if cur_indent > 0:
        parent_idx: int | None = None
        for j in range(idx - 1, -1, -1):
            prev = lines[j]
            if not prev.strip() or _is_fence_line(prev) or _HEADING_RE.match(prev) or prev.lstrip().startswith("|"):
                break
            prev_list = _LIST_ITEM_RE.match(prev)
            if prev_list:
                if len(prev_list.group(1)) < cur_indent:
                    parent_idx = j
                break
            if len(prev) - len(prev.lstrip()) == 0:
                break
        if parent_idx is not None:
            return _has_evidence_tag_in_block(lines, parent_idx + 1)

    # Paragraph: contiguous non-blank lines stopping at headings/fences/tables/lists.
    start = idx
    while start > 0:
        prev = lines[start - 1]
        if (
            not prev.strip()
            or _is_fence_line(prev)
            or _HEADING_RE.match(prev)
            or prev.lstrip().startswith("|")
            or _LIST_ITEM_RE.match(prev)
        ):
            break
        start -= 1

    end = idx
    while end + 1 < len(lines):
        nxt = lines[end + 1]
        if (
            not nxt.strip()
            or _is_fence_line(nxt)
            or _HEADING_RE.match(nxt)
            or nxt.lstrip().startswith("|")
            or _LIST_ITEM_RE.match(nxt)
        ):
            break
        end += 1

    for j in range(start, end + 1):
        if _line_has_real_evidence_tag(lines[j]):
            return True
    return False


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key rejected: {key!r}")
        obj[key] = val
    return obj


def _parse_structured_citation(raw_value: str, line_no: int) -> dict[str, Any]:
    """Parse a mandatory citation string from a JSON 'citation'/'citations' field."""
    text = raw_value.strip()
    if not text:
        return {
            "artifact_line": line_no,
            "raw_citation": raw_value,
            "raw_path": "",
            "start_line": 0,
            "end_line": 0,
            "is_file_uri": False,
            "parse_error": ("INVALID_LINE_RANGE", "Empty citation string."),
            "check_tag": False,
        }
    if text.lower().startswith("file:"):
        frag_match = _MD_FRAG_LINE_RE.search(text)
        if not frag_match:
            return {
                "artifact_line": line_no,
                "raw_citation": raw_value,
                "raw_path": text,
                "start_line": 0,
                "end_line": 0,
                "is_file_uri": True,
                "parse_error": ("INVALID_LINE_RANGE", f"Missing #L<line> fragment in citation: {text!r}"),
                "check_tag": False,
            }
        return _build_line_range_citation(
            line_no,
            raw_value,
            text[: frag_match.start()],
            frag_match.group(1),
            frag_match.group(2),
            is_file_uri=True,
            check_tag=False,
        )
    cite_match = _INLINE_CITE_RE.fullmatch(text)
    if not cite_match:
        return {
            "artifact_line": line_no,
            "raw_citation": raw_value,
            "raw_path": text,
            "start_line": 0,
            "end_line": 0,
            "is_file_uri": False,
            "parse_error": ("INVALID_LINE_RANGE", f"Citation must match <path>:L<start>[-L<end>]: {text!r}"),
            "check_tag": False,
        }
    return _build_line_range_citation(
        line_no,
        raw_value,
        cite_match.group(1).strip(),
        cite_match.group(2),
        cite_match.group(3),
        is_file_uri=False,
        check_tag=False,
    )


def _extract_json_citations(raw_text: str) -> list[dict[str, Any]]:
    """Iteratively walk JSON via raw_decode preserving exact 1-based line numbers (no recursion limit)."""
    decoder = json.JSONDecoder(parse_constant=_reject_json_constant)
    n = len(raw_text)
    pos = 0
    line_no = 1
    found: list[dict[str, Any]] = []

    def _advance(end_pos: int) -> None:
        nonlocal pos, line_no
        if end_pos > pos:
            line_no += len(_SPLIT_LINES_RE.findall(raw_text[pos:end_pos]))
            pos = end_pos

    def _skip_ws() -> None:
        i = pos
        while i < n and raw_text[i] in " \t\r\n":
            i += 1
        _advance(i)

    def _invalid_field_entry(raw_val: Any, detail: str, entry_line: int) -> dict[str, Any]:
        preview = repr(raw_val)
        if len(preview) > 256:
            preview = preview[:256] + "..."
        return {
            "artifact_line": entry_line,
            "raw_citation": preview,
            "raw_path": "",
            "start_line": 0,
            "end_line": 0,
            "is_file_uri": False,
            "parse_error": ("INVALID_LINE_RANGE", detail),
            "check_tag": False,
        }

    # Explicit stack entries: [kind, mode, state]
    # kind: "value" (state=None), "obj" (state="key"|"after_val"), "arr" (state="item"|"after_val")
    stack: list[list[Any]] = [["value", "normal", None]]
    while stack:
        frame = stack[-1]
        kind, mode, state = frame
        _skip_ws()
        if pos >= n:
            raise RLToolError("ERR_CORRUPT_STATE", "Unexpected end of JSON artifact.", exit_code=2)

        if kind == "obj":
            ch = raw_text[pos]
            if state == "start":
                if ch == "}":
                    _advance(pos + 1)
                    stack.pop()
                    continue
                frame[2] = "key"
                state = "key"
            if state == "key":
                if ch != '"':
                    raise RLToolError("ERR_CORRUPT_STATE", "Expected JSON object key string.", exit_code=2)
                try:
                    key, key_end = decoder.raw_decode(raw_text, pos)
                except (json.JSONDecodeError, ValueError) as exc:
                    raise RLToolError("ERR_CORRUPT_STATE", f"Malformed JSON object key: {exc}", exit_code=2) from exc
                _advance(key_end)
                _skip_ws()
                if pos >= n or raw_text[pos] != ":":
                    raise RLToolError("ERR_CORRUPT_STATE", "Expected ':' after JSON object key.", exit_code=2)
                _advance(pos + 1)
                frame[2] = "after_val"
                child_mode = "citations" if key == "citations" else ("citation" if key == "citation" else "normal")
                stack.append(["value", child_mode, None])
                continue
            # state == "after_val"
            if ch == ",":
                _advance(pos + 1)
                frame[2] = "key"
                continue
            if ch == "}":
                _advance(pos + 1)
                stack.pop()
                continue
            raise RLToolError("ERR_CORRUPT_STATE", f"Expected ',' or '}}' in JSON object at line {line_no}.", exit_code=2)

        if kind == "arr":
            ch = raw_text[pos]
            if state == "start":
                if ch == "]":
                    _advance(pos + 1)
                    stack.pop()
                    continue
                frame[2] = "after_val"
                stack.append(["value", mode, None])
                continue
            # state == "after_val"
            if ch == ",":
                _advance(pos + 1)
                frame[2] = "after_val"
                stack.append(["value", mode, None])
                continue
            if ch == "]":
                _advance(pos + 1)
                stack.pop()
                continue
            raise RLToolError("ERR_CORRUPT_STATE", f"Expected ',' or ']' in JSON array at line {line_no}.", exit_code=2)

        # kind == "value"
        stack.pop()
        start_line = line_no
        ch = raw_text[pos]
        if ch == "{":
            if mode in ("citations", "citation", "citations_item"):
                try:
                    val, end_pos = decoder.raw_decode(raw_text, pos)
                except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                    raise RLToolError("ERR_CORRUPT_STATE", f"Malformed or excessively nested JSON value: {exc}", exit_code=2) from exc
                detail = (
                    "Expected citation string inside 'citations' list, got dict."
                    if mode == "citations_item"
                    else f"'{mode}' field must be {'a list of citation strings' if mode == 'citations' else 'a string'}, got dict."
                )
                found.append(_invalid_field_entry(val, detail, start_line))
                _advance(end_pos)
                continue
            _advance(pos + 1)
            stack.append(["obj", "normal", "start"])
        elif ch == "[":
            if mode in ("citation", "citations_item"):
                try:
                    val, end_pos = decoder.raw_decode(raw_text, pos)
                except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                    raise RLToolError("ERR_CORRUPT_STATE", f"Malformed or excessively nested JSON value: {exc}", exit_code=2) from exc
                detail = (
                    "Expected citation string inside 'citations' list, got list."
                    if mode == "citations_item"
                    else "'citation' field must be a string, got list."
                )
                found.append(_invalid_field_entry(val, detail, start_line))
                _advance(end_pos)
                continue
            item_mode = "citations_item" if mode == "citations" else "normal"
            _advance(pos + 1)
            stack.append(["arr", item_mode, "start"])
        elif ch == '"':
            try:
                val, end_pos = decoder.raw_decode(raw_text, pos)
            except (json.JSONDecodeError, ValueError) as exc:
                raise RLToolError("ERR_CORRUPT_STATE", f"Malformed JSON string: {exc}", exit_code=2) from exc
            if mode in ("citations_item", "citation"):
                found.append(_parse_structured_citation(val, start_line))
            elif mode == "citations":
                found.append(
                    _invalid_field_entry(
                        val,
                        "'citations' field must be a list of citation strings.",
                        start_line,
                    )
                )
            elif "`" in val or "](" in val:
                # Route through Markdown scanner so fenced code blocks in JSON strings are ignored.
                extracted = _extract_md_citations(_split_lines_strict(val))
                for cite in extracted:
                    cite["artifact_line"] = start_line
                    cite["check_tag"] = False
                found.extend(extracted)
            _advance(end_pos)
        else:
            try:
                val, end_pos = decoder.raw_decode(raw_text, pos)
            except (json.JSONDecodeError, ValueError) as exc:
                raise RLToolError("ERR_CORRUPT_STATE", f"Malformed JSON scalar: {exc}", exit_code=2) from exc
            if mode == "citations":
                found.append(
                    _invalid_field_entry(
                        val,
                        f"'citations' field must be a list of citation strings, got {type(val).__name__}.",
                        start_line,
                    )
                )
            elif mode == "citations_item":
                found.append(
                    _invalid_field_entry(
                        val,
                        f"Expected citation string inside 'citations' list, got {type(val).__name__}.",
                        start_line,
                    )
                )
            elif mode == "citation":
                found.append(
                    _invalid_field_entry(
                        val,
                        f"'citation' field must be a string, got {type(val).__name__}.",
                        start_line,
                    )
                )
            _advance(end_pos)

    _skip_ws()
    if pos < n:
        raise RLToolError("ERR_CORRUPT_STATE", f"Trailing data after JSON root at line {line_no}.", exit_code=2)
    return found


def _count_file_lines(path: Path, cache: dict[Path, int]) -> int:
    """Consistent streaming line counter across all file sizes (handles CRLF, LF, and CR)."""
    if path in cache:
        return cache[path]
    size = path.stat().st_size
    if size == 0:
        cache[path] = 0
        return 0
    count = 0
    prev_was_cr = False
    last_byte = b""
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65_536)
            if not chunk:
                break
            if prev_was_cr:
                # Earlier '\r' already counted as one break; consume paired '\n' if present.
                if chunk[:1] == b"\n":
                    chunk = chunk[1:]
                prev_was_cr = False
                if not chunk:
                    continue
            # Count '\r\n' as one, standalone '\n' as one, standalone '\r' as one.
            cr_count = chunk.count(b"\r")
            lf_count = chunk.count(b"\n")
            crlf_count = chunk.count(b"\r\n")
            count += cr_count + lf_count - crlf_count
            if chunk[-1:] == b"\r":
                prev_was_cr = True
            last_byte = chunk[-1:]
    if last_byte and last_byte not in (b"\n", b"\r"):
        count += 1
    cache[path] = count
    return count


def _collect_verify_targets(repo_root: Path, target_path: Path) -> list[Path]:
    """Return deterministically sorted .md/.json artifact files under target_path."""
    if target_path.is_file():
        return [target_path]

    try:
        sandbox_root = (repo_root / ".reverse-learn" / "sandbox").resolve()
        target_resolved = target_path.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_UNSAFE_PATH", f"Cannot resolve scan target: {exc}", exit_code=2) from exc
    allow_sandbox = target_resolved.is_relative_to(sandbox_root)

    files: list[Path] = []
    stack: list[Path] = [target_resolved]
    while stack:
        current = stack.pop()
        subdirs: list[Path] = []
        file_entries: list[Path] = []
        try:
            with os.scandir(current) as it:
                for entry in it:
                    if _is_reparse_or_symlink(entry):
                        continue
                    entry_path = Path(entry.path)
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name in _CITE_SKIP_DIRS:
                            continue
                        try:
                            resolved_entry = entry_path.resolve()
                        except (OSError, RuntimeError):
                            continue
                        if not allow_sandbox and resolved_entry == sandbox_root:
                            continue
                        subdirs.append(entry_path)
                    elif entry.is_file(follow_symlinks=False):
                        rel_posix = entry_path.relative_to(repo_root).as_posix()
                        if is_secret_filename(rel_posix):
                            continue
                        if entry_path.suffix.lower() in _CITE_EXTS:
                            file_entries.append(entry_path)
        except OSError as exc:
            raise RLToolError(
                "ERR_IO_FAILED",
                f"Cannot scan directory {current.name}: {exc}",
                exit_code=3,
            ) from exc
        subdirs.sort(key=lambda p: p.relative_to(repo_root).as_posix())
        for sub in reversed(subdirs):
            stack.append(sub)
        file_entries.sort(key=lambda p: p.relative_to(repo_root).as_posix())
        files.extend(file_entries)

    files.sort(key=lambda p: p.relative_to(repo_root).as_posix())
    return files


def _read_cite_artifact(path: Path) -> str:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Cannot stat artifact {path.name}: {exc}", exit_code=3) from exc
    if size > MAX_CITE_ARTIFACT_BYTES:
        raise RLToolError(
            "ERR_INVALID_ARGS",
            f"Artifact exceeds {MAX_CITE_ARTIFACT_BYTES} bytes: {path.name}",
            exit_code=2,
        )
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Cannot read artifact {path.name}: {exc}", exit_code=3) from exc
    if len(raw) > MAX_CITE_ARTIFACT_BYTES:
        raise RLToolError(
            "ERR_INVALID_ARGS",
            f"Artifact exceeds {MAX_CITE_ARTIFACT_BYTES} bytes: {path.name}",
            exit_code=2,
        )
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            f"Invalid UTF-8 encoding in artifact {path.name}: {exc}",
            exit_code=2,
        ) from exc


def run_verify_cite(
    repo_path: Path | str,
    target_path: Path | str,
    *,
    require_citations: bool = False,
    check_tags: bool = False,
) -> dict[str, Any]:
    """Read-only verification of source citations inside .md/.json artifacts (REQ-03)."""
    raw_repo = str(repo_path)
    raw_target = str(target_path)
    if not raw_repo.strip():
        raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
    if not raw_target.strip():
        raise RLToolError("ERR_INVALID_ARGS", "Target path must be non-empty.", exit_code=2)

    repo_p = Path(raw_repo)
    if not repo_p.exists() or not repo_p.is_dir():
        raise RLToolError(
            "ERR_REPO_NOT_FOUND",
            f"Repository directory not found: {repo_p}",
            exit_code=3,
        )
    try:
        repo_root = repo_p.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_REPO_NOT_FOUND", f"Invalid repository root: {exc}", exit_code=3) from exc

    resolved_target = resolve_safe_path(repo_root, raw_target, allow_absolute_inside_repo=True)
    target_rel = resolved_target.relative_to(repo_root).as_posix()
    if is_secret_filename(raw_target) or is_secret_filename(target_rel):
        raise RLToolError(
            "ERR_UNSAFE_PATH",
            f"Refusing to scan secret-denylisted target: {raw_target!r}",
            exit_code=2,
        )
    if not resolved_target.exists():
        raise RLToolError(
            "ERR_INVALID_ARGS",
            f"Target path not found inside repository: {raw_target!r}",
            exit_code=2,
        )
    if resolved_target.is_file() and resolved_target.suffix.lower() not in _CITE_EXTS:
        raise RLToolError(
            "ERR_INVALID_ARGS",
            f"Unsupported artifact extension (expected .md or .json): {target_rel!r}",
            exit_code=2,
        )

    artifacts = _collect_verify_targets(repo_root, resolved_target)
    line_cache: dict[Path, int] = {}
    broken: list[dict[str, Any]] = []
    checked_count = 0

    for artifact in artifacts:
        art_rel = artifact.relative_to(repo_root).as_posix()
        raw_text = _read_cite_artifact(artifact)
        is_md = artifact.suffix.lower() == ".md"
        if is_md:
            md_lines = _split_lines_strict(raw_text)
            citations = _extract_md_citations(md_lines)
        else:
            md_lines = []
            try:
                json.loads(
                    raw_text,
                    parse_constant=_reject_json_constant,
                    object_pairs_hook=_reject_duplicate_json_keys,
                )
            except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                raise RLToolError(
                    "ERR_CORRUPT_STATE",
                    f"Malformed or excessively nested JSON in artifact {art_rel}: {exc}",
                    exit_code=2,
                ) from exc
            citations = _extract_json_citations(raw_text)

        for cite in citations:
            checked_count += 1
            art_line = cite["artifact_line"]
            raw_citation = cite["raw_citation"]
            if cite["parse_error"] is not None:
                reason, detail = cite["parse_error"]
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": reason,
                        "detail": detail,
                    }
                )
                continue

            raw_cite_path = cite["raw_path"]
            is_file_uri = cite["is_file_uri"]
            start_line = cite["start_line"]
            end_line = cite["end_line"]

            # 1. Path containment & secret non-read check.
            try:
                check_path = _file_uri_to_local_path(raw_cite_path) if is_file_uri else raw_cite_path
                resolved_cite = resolve_safe_path(
                    repo_root,
                    check_path,
                    allow_absolute_inside_repo=is_file_uri,
                )
            except RLToolError as exc:
                reason = "PATH_OUTSIDE_REPO" if exc.code == "ERR_PATH_OUTSIDE_REPO" else "UNSAFE_PATH"
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": reason,
                        "detail": exc.message,
                    }
                )
                continue

            cite_rel = resolved_cite.relative_to(repo_root).as_posix()
            if is_secret_filename(check_path) or is_secret_filename(cite_rel):
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": "UNSAFE_PATH",
                        "detail": "Secret-denylisted file cannot be cited or read.",
                    }
                )
                continue

            # 2. Line range sanity.
            if start_line < 1 or end_line < start_line:
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": "INVALID_LINE_RANGE",
                        "detail": f"Invalid line range L{start_line}-L{end_line}.",
                    }
                )
                continue

            # 3. Existence & regular file (resolve_safe_path already blocked escaping symlinks/junctions).
            if not resolved_cite.exists() or not resolved_cite.is_file():
                detail = (
                    f"Cited file does not exist: {cite_rel}"
                    if not resolved_cite.exists()
                    else f"Cited path is not a regular file: {cite_rel}"
                )
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": "FILE_NOT_FOUND",
                        "detail": detail,
                    }
                )
                continue

            # 4. Line bounds check.
            try:
                total_lines = _count_file_lines(resolved_cite, line_cache)
            except OSError as exc:
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": "FILE_NOT_FOUND",
                        "detail": f"Cannot read cited file: {exc}",
                    }
                )
                continue

            if end_line > total_lines:
                broken.append(
                    {
                        "artifact": art_rel,
                        "artifact_line": art_line,
                        "raw_citation": raw_citation,
                        "reason": "LINE_OUT_OF_RANGE",
                        "detail": f"Line {end_line} exceeds {total_lines} lines in {cite_rel}.",
                    }
                )
                continue

            # 5. Optional evidence-tag enforcement (.md only; JSON citation arrays exempt).
            if check_tags and is_md and cite["check_tag"]:
                if not _has_evidence_tag_in_block(md_lines, art_line):
                    broken.append(
                        {
                            "artifact": art_rel,
                            "artifact_line": art_line,
                            "raw_citation": raw_citation,
                            "reason": "MISSING_EVIDENCE_TAG",
                            "detail": "Missing [V], [C], or [I] evidence tag on cited line or block.",
                        }
                    )

    if require_citations and checked_count == 0:
        broken.append(
            {
                "artifact": target_rel,
                "artifact_line": 1,
                "raw_citation": "",
                "reason": "NO_CITATIONS_FOUND",
                "detail": "No source citations found while --require-citations is enabled.",
            }
        )

    if broken:
        raise RLToolError(
            "ERR_BROKEN_CITATIONS",
            f"Found {len(broken)} invalid citation(s) in {target_rel}",
            exit_code=1,
            details={
                "target": target_rel,
                "files_scanned": len(artifacts),
                "checked_count": checked_count,
                "broken_count": len(broken),
                "broken": broken,
            },
        )

    return {
        "target": target_rel,
        "files_scanned": len(artifacts),
        "checked_count": checked_count,
        "broken_count": 0,
        "require_citations": require_citations,
        "check_tags": check_tags,
    }


def _emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")


SANDBOX_REL_PATH = ".reverse-learn/sandbox"
SANDBOX_META_NAME = ".sandbox.meta"
LAB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$", re.ASCII)
GIT_SHA_RE = re.compile(r"^[0-9a-fA-F]{40,64}$", re.ASCII)
ENV_COPY_NAME_RE = re.compile(r"^\.env(?:\.[A-Za-z0-9_.-]+)?$", re.ASCII)
MAX_GITDIR_POINTER_BYTES = 4_096


def _norm_path(path: Path) -> str:
    return os.path.normcase(str(path.resolve()))


def _validate_lab_id(lab_id: str | None) -> str | None:
    if lab_id is None:
        return None
    if not isinstance(lab_id, str) or not LAB_ID_RE.fullmatch(lab_id):
        raise RLToolError(
            "ERR_INVALID_ARGS",
            "Invalid --lab-id: must match ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$.",
            exit_code=2,
        )
    return lab_id


def _is_valid_env_copy_name(name: str) -> bool:
    if not isinstance(name, str) or not ENV_COPY_NAME_RE.fullmatch(name):
        return False
    if name.lower() in ENV_EXAMPLE_NAMES:
        return False
    if "/" in name or "\\" in name or ":" in name or "\x00" in name:
        return False
    if name in {".", ".."} or name.endswith((".", " ")):
        return False
    return not WINDOWS_RESERVED_RE.match(name)


def _resolve_sandbox_repo(repo_path: Path | str) -> tuple[Path, Path, Path]:
    raw_repo = str(repo_path)
    if not raw_repo.strip():
        raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
    repo_p = Path(raw_repo)
    if not repo_p.exists() or not repo_p.is_dir():
        raise RLToolError(
            "ERR_REPO_NOT_FOUND",
            f"Repository directory not found: {repo_p}",
            exit_code=3,
        )
    try:
        repo_root = repo_p.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError("ERR_REPO_NOT_FOUND", f"Invalid repository root: {exc}", exit_code=3) from exc

    rl_dir = repo_root / ".reverse-learn"
    if os.path.lexists(rl_dir):
        if _is_reparse_or_symlink(rl_dir):
            raise RLToolError(
                "ERR_PATH_OUTSIDE_REPO",
                "Refusing to operate inside symlinked or junctioned .reverse-learn directory.",
                exit_code=2,
            )
        if not rl_dir.is_dir():
            raise RLToolError(
                "ERR_SANDBOX_INVALID",
                ".reverse-learn exists and is not a directory.",
                exit_code=3,
            )

    sandbox_dir = rl_dir / "sandbox"
    return repo_root, rl_dir, sandbox_dir


def _require_git_repo(repo_root: Path) -> None:
    if not _detect_local_git_repo(repo_root):
        raise RLToolError(
            "ERR_NOT_GIT_REPO",
            f"Directory is not the root of a local git repository: {repo_root.name}",
            exit_code=3,
        )


def _get_git_common_dir(repo_root: Path) -> Path:
    rc, stdout, stderr = run_git(
        repo_root,
        ["rev-parse", "--git-common-dir"],
        check=False,
    )
    if rc != 0 or not stdout.strip():
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Unable to determine git common directory: {stderr.strip()}",
            exit_code=3,
        )
    raw = stdout.strip()
    common = Path(raw)
    if not common.is_absolute():
        common = repo_root / common
    try:
        return common.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot resolve git common directory: {exc}",
            exit_code=3,
        ) from exc


def _list_registered_worktrees(repo_root: Path) -> list[Path]:
    """Parse `git worktree list --porcelain` (compatible with Git >= 2.25)."""
    rc, stdout, stderr = run_git(
        repo_root,
        ["-c", "core.quotepath=false", "worktree", "list", "--porcelain"],
        check=False,
    )
    if rc != 0:
        raise RLToolError(
            "ERR_GIT_FAILED",
            f"Failed to list git worktrees: {stderr.strip()}",
            exit_code=3,
        )
    if stdout.endswith(TRUNCATION_MARKER):
        raise RLToolError(
            "ERR_GIT_FAILED",
            "git worktree list output exceeded 64 KB cap and was truncated.",
            exit_code=3,
        )
    worktrees: list[Path] = []
    for line in stdout.splitlines():
        if line.startswith("worktree "):
            wt_raw = line[len("worktree ") :]
            if wt_raw:
                try:
                    worktrees.append(Path(wt_raw).resolve())
                except (OSError, RuntimeError):
                    continue
    return worktrees


def _verify_valid_sandbox_worktree(repo_root: Path, sandbox_dir: Path) -> None:
    """Enforce T-03 three-layer worktree-pointer guard before reset/remove/active status."""
    expected_sandbox = repo_root.resolve() / ".reverse-learn" / "sandbox"

    # Layer A: Path & Reparse
    if not os.path.lexists(sandbox_dir):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox directory does not exist.",
            exit_code=3,
        )
    if _is_reparse_or_symlink(sandbox_dir) or not sandbox_dir.is_dir():
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox path is not a regular directory (symlink/junction or non-dir rejected).",
            exit_code=3,
        )
    try:
        resolved_sandbox = sandbox_dir.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot resolve sandbox path: {exc}",
            exit_code=3,
        ) from exc
    if _norm_path(resolved_sandbox) != _norm_path(expected_sandbox):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox path does not resolve strictly to <repo>/.reverse-learn/sandbox.",
            exit_code=3,
        )

    # Layer B: .git Regular Pointer File inside <git-common-dir>/worktrees/
    dot_git = sandbox_dir / ".git"
    if not os.path.lexists(dot_git) or _is_reparse_or_symlink(dot_git):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file is missing or is a symlink/reparse point.",
            exit_code=3,
        )
    try:
        st = os.lstat(dot_git)
    except OSError as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot stat sandbox .git pointer file: {exc}",
            exit_code=3,
        ) from exc
    if not stat.S_ISREG(st.st_mode):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git must be a regular worktree pointer file, not a directory.",
            exit_code=3,
        )
    if st.st_size > MAX_GITDIR_POINTER_BYTES:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file exceeds size bound.",
            exit_code=3,
        )
    try:
        raw_ptr = dot_git.read_bytes()
    except OSError as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot read sandbox .git pointer file: {exc}",
            exit_code=3,
        ) from exc
    if b"\x00" in raw_ptr:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file contains NUL byte.",
            exit_code=3,
        )
    try:
        ptr_text = raw_ptr.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file is not valid UTF-8.",
            exit_code=3,
        ) from exc

    first_line = next((ln.strip() for ln in ptr_text.splitlines() if ln.strip()), "")
    if not first_line.startswith("gitdir:"):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file does not start with 'gitdir:'.",
            exit_code=3,
        )
    gitdir_raw = first_line[len("gitdir:") :].strip()
    if not gitdir_raw:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox .git pointer file has empty gitdir target.",
            exit_code=3,
        )
    gitdir_path = Path(gitdir_raw)
    if not gitdir_path.is_absolute():
        gitdir_path = sandbox_dir / gitdir_path
    try:
        resolved_gitdir = gitdir_path.resolve()
    except (OSError, RuntimeError) as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot resolve sandbox gitdir target: {exc}",
            exit_code=3,
        ) from exc

    common_dir = _get_git_common_dir(repo_root)
    worktrees_root = (common_dir / "worktrees").resolve()
    if (
        not resolved_gitdir.is_dir()
        or _norm_path(resolved_gitdir.parent) != _norm_path(worktrees_root)
    ):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox gitdir target is not a direct child directory inside <git-common-dir>/worktrees/.",
            exit_code=3,
        )

    # Mutual back-pointer check: <resolved_gitdir>/gitdir must point back to sandbox/.git (T-03).
    back_ptr_file = resolved_gitdir / "gitdir"
    if not os.path.lexists(back_ptr_file) or _is_reparse_or_symlink(back_ptr_file):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Worktree back-pointer file (<gitdir>/gitdir) is missing or a symlink.",
            exit_code=3,
        )
    try:
        back_st = os.lstat(back_ptr_file)
        if not stat.S_ISREG(back_st.st_mode) or back_st.st_size > MAX_GITDIR_POINTER_BYTES:
            raise RLToolError(
                "ERR_SANDBOX_INVALID",
                "Worktree back-pointer file (<gitdir>/gitdir) is invalid.",
                exit_code=3,
            )
        back_raw = back_ptr_file.read_bytes()
    except OSError as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot read worktree back-pointer file: {exc}",
            exit_code=3,
        ) from exc
    if b"\x00" in back_raw:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Worktree back-pointer file contains NUL byte.",
            exit_code=3,
        )
    try:
        back_text = next((ln.strip() for ln in back_raw.decode("utf-8").splitlines() if ln.strip()), "")
    except UnicodeDecodeError as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Worktree back-pointer file is not valid UTF-8.",
            exit_code=3,
        ) from exc
    if not back_text:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Worktree back-pointer file is empty.",
            exit_code=3,
        )
    back_path = Path(back_text)
    if not back_path.is_absolute():
        back_path = resolved_gitdir / back_path
    try:
        if _norm_path(back_path) != _norm_path(resolved_sandbox / ".git"):
            raise RLToolError(
                "ERR_SANDBOX_INVALID",
                "Worktree back-pointer (<gitdir>/gitdir) does not match sandbox .git file.",
                exit_code=3,
            )
    except (OSError, RuntimeError) as exc:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            f"Cannot resolve worktree back-pointer: {exc}",
            exit_code=3,
        ) from exc

    # Layer C: Registered Linked Worktree (index >= 1, distinct from main worktree)
    registered = _list_registered_worktrees(repo_root)
    norm_sandbox = _norm_path(resolved_sandbox)
    norm_root = _norm_path(repo_root)
    if norm_sandbox == norm_root:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox path resolves to the main repository root.",
            exit_code=3,
        )
    linked_norms = {_norm_path(wt) for wt in registered[1:]}
    if norm_sandbox not in linked_norms:
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox directory is not registered as a linked git worktree of this repository.",
            exit_code=3,
        )


def _read_sandbox_meta(rl_dir: Path) -> dict[str, Any] | None:
    meta_path = rl_dir / SANDBOX_META_NAME
    if not os.path.lexists(meta_path):
        return None
    if _is_reparse_or_symlink(meta_path):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            "Refusing to read symlinked or junctioned .sandbox.meta file.",
            exit_code=2,
        )
    if not meta_path.is_file():
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            ".sandbox.meta exists and is not a regular file.",
            exit_code=2,
        )
    data = read_json_untrusted(
        meta_path,
        expected_version=SCHEMA_VERSION,
        required_types={"dirty_snapshot": bool},
    )
    copied_raw = data.get("copied_env_files", [])
    copied = [n for n in copied_raw if isinstance(n, str) and _is_valid_env_copy_name(n)] if isinstance(copied_raw, list) else []
    lab_id_raw = data.get("lab_id")
    lab_id = lab_id_raw if isinstance(lab_id_raw, str) and LAB_ID_RE.fullmatch(lab_id_raw) else None
    base_raw = data.get("base_commit")
    base_commit = base_raw if isinstance(base_raw, str) and GIT_SHA_RE.fullmatch(base_raw) else None
    return {
        "schema_version": SCHEMA_VERSION,
        "lab_id": lab_id,
        "base_commit": base_commit,
        "dirty_snapshot": bool(data.get("dirty_snapshot", False)),
        "copied_env_files": copied,
        "updated_at": data.get("updated_at") if isinstance(data.get("updated_at"), str) else None,
    }


def _write_sandbox_meta(
    rl_dir: Path,
    *,
    lab_id: str | None,
    base_commit: str,
    dirty_snapshot: bool,
    copied_env_files: list[str],
) -> None:
    meta_path = rl_dir / SANDBOX_META_NAME
    if os.path.lexists(meta_path) and _is_reparse_or_symlink(meta_path):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            "Refusing to overwrite symlinked .sandbox.meta file.",
            exit_code=2,
        )
    write_json_atomic(
        meta_path,
        {
            "schema_version": SCHEMA_VERSION,
            "lab_id": lab_id,
            "base_commit": base_commit,
            "dirty_snapshot": dirty_snapshot,
            "copied_env_files": copied_env_files,
            "updated_at": _utc_now_iso(),
        },
    )


def _remove_sandbox_meta(rl_dir: Path) -> None:
    meta_path = rl_dir / SANDBOX_META_NAME
    if os.path.lexists(meta_path) and not _is_reparse_or_symlink(meta_path) and meta_path.is_file():
        try:
            meta_path.unlink()
        except OSError:
            pass


def _load_existing_state(rl_dir: Path) -> dict[str, Any] | None:
    state_path = rl_dir / "state.json"
    if not os.path.lexists(state_path):
        return None
    if _is_reparse_or_symlink(state_path):
        raise RLToolError(
            "ERR_PATH_OUTSIDE_REPO",
            "Refusing to read symlinked state.json.",
            exit_code=2,
        )
    if not state_path.is_file():
        raise RLToolError(
            "ERR_CORRUPT_STATE",
            "state.json exists and is not a regular file.",
            exit_code=2,
        )
    return read_json_untrusted(state_path, expected_version=SCHEMA_VERSION)


def _sync_state_sandbox(
    rl_dir: Path,
    sandbox_obj: dict[str, Any],
    *,
    existing_state: dict[str, Any] | None = None,
) -> None:
    state = existing_state if existing_state is not None else _load_existing_state(rl_dir)
    if state is None:
        return
    state["sandbox"] = sandbox_obj
    state["updated_at"] = _utc_now_iso()
    write_json_atomic(rl_dir / "state.json", state)


def _inactive_sandbox_obj() -> dict[str, Any]:
    return {
        "active": False,
        "lab_id": None,
        "base_commit": None,
        "dirty_snapshot": False,
        "path": SANDBOX_REL_PATH,
    }


def _copy_repo_env_files(repo_root: Path, sandbox_dir: Path) -> list[str]:
    """Copy repo-root .env* files (excluding example templates) into sandbox without leaking bytes."""
    copied: list[str] = []
    try:
        entries = sorted(os.scandir(repo_root), key=lambda e: e.name)
    except OSError as exc:
        raise RLToolError("ERR_IO_FAILED", f"Failed to scan repo root for .env files: {exc}", exit_code=3) from exc

    for entry in entries:
        name = entry.name
        if not _is_valid_env_copy_name(name):
            continue
        if _is_reparse_or_symlink(entry):
            continue
        if not entry.is_file(follow_symlinks=False):
            continue
        src = repo_root / name
        dst = sandbox_dir / name
        # Skip if already tracked in the worktree (never clobber tracked files).
        if os.path.lexists(dst):
            continue
        try:
            st = os.lstat(src)
            if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_LOC_FILE_BYTES:
                continue
            data = src.read_bytes()
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_BINARY"):
                flags |= os.O_BINARY
            fd = os.open(str(dst), flags, 0o600)
            copied.append(name)
            try:
                view = memoryview(data)
                total = 0
                while total < len(view):
                    written = os.write(fd, view[total:])
                    if written <= 0:
                        raise OSError("Short write while copying env file")
                    total += written
            finally:
                os.close(fd)
        except OSError as exc:
            _cleanup_copied_env_files(sandbox_dir, copied)
            raise RLToolError("ERR_IO_FAILED", f"Failed to copy env file {name}: {exc}", exit_code=3) from exc
    return copied


def _cleanup_copied_env_files(sandbox_dir: Path, copied_names: list[str]) -> None:
    resolved_sandbox = sandbox_dir.resolve()
    for name in copied_names:
        if not _is_valid_env_copy_name(name):
            continue
        target = sandbox_dir / name
        if not os.path.lexists(target) or _is_reparse_or_symlink(target):
            continue
        try:
            resolved_target = target.resolve()
            if not resolved_target.is_relative_to(resolved_sandbox) or not target.is_file():
                continue
            target.unlink()
        except OSError:
            pass


def _parse_porcelain_z(stdout: str, copied_env_set: set[str]) -> tuple[list[str], list[str]]:
    """Parse `git status --porcelain=v1 -z` records preserving literal filenames."""
    modified: list[str] = []
    untracked: list[str] = []
    tokens = stdout.split("\x00")
    idx = 0
    while idx < len(tokens):
        entry = tokens[idx]
        idx += 1
        if not entry or len(entry) < 4:
            continue
        xy = entry[:2]
        rel = entry[3:].replace("\\", "/")
        if xy[0] in {"R", "C"} or xy[1] in {"R", "C"}:
            # In `-z` mode, rename/copy is followed by a second NUL-terminated orig path.
            idx += 1
        if xy == "??":
            if rel in copied_env_set:
                continue
            untracked.append(rel)
        else:
            modified.append(rel)
    return sorted(set(modified)), sorted(set(untracked))


def run_sandbox_create(
    repo_path: Path | str,
    *,
    lab_id: str | None = None,
    copy_env: bool = False,
) -> dict[str, Any]:
    validated_lab_id = _validate_lab_id(lab_id)
    repo_root, rl_dir, sandbox_dir = _resolve_sandbox_repo(repo_path)
    _require_git_repo(repo_root)

    # Check unborn HEAD before any filesystem mutations (REQ-05).
    rc_head, out_head, _ = run_git(repo_root, ["rev-parse", "--verify", "HEAD"], check=False)
    head_sha = out_head.strip()
    if rc_head != 0 or not GIT_SHA_RE.fullmatch(head_sha):
        raise RLToolError(
            "ERR_UNBORN_HEAD",
            "Repository has no commits yet (unborn HEAD); create an initial commit first.",
            exit_code=3,
        )

    # Reject existing sandbox path before any mutations.
    if os.path.lexists(sandbox_dir):
        if _is_reparse_or_symlink(sandbox_dir):
            raise RLToolError(
                "ERR_SANDBOX_INVALID",
                "Existing sandbox path is a symlink or junction.",
                exit_code=3,
            )
        raise RLToolError(
            "ERR_SANDBOX_EXISTS",
            f"Sandbox already exists at {SANDBOX_REL_PATH}; remove or reset it first.",
            exit_code=3,
        )

    # Validate existing state.json before mutating disk.
    existing_state = _load_existing_state(rl_dir)

    _ensure_git_exclude(repo_root)

    # REQ-04: Capture uncommitted tracked edits with read-only `git stash create`.
    # Fail loudly if `git stash create` exits non-zero or emits unexpected output.
    rc_stash, out_stash, err_stash = run_git(repo_root, ["stash", "create"], check=False)
    if rc_stash != 0:
        raise RLToolError(
            "ERR_GIT_FAILED",
            f"git stash create failed: {err_stash.strip() or out_stash.strip()}",
            exit_code=3,
            details={"returncode": rc_stash},
        )
    stash_sha = out_stash.strip()
    if stash_sha:
        if not GIT_SHA_RE.fullmatch(stash_sha):
            raise RLToolError(
                "ERR_GIT_FAILED",
                f"git stash create returned unexpected output: {stash_sha[:80]!r}",
                exit_code=3,
            )
        base_commit = stash_sha
        dirty_snapshot = True
    else:
        base_commit = head_sha
        dirty_snapshot = False

    run_git(repo_root, ["worktree", "add", "--detach", SANDBOX_REL_PATH, base_commit])

    copied_env_files: list[str] = []
    try:
        if copy_env:
            copied_env_files = _copy_repo_env_files(repo_root, sandbox_dir)
        _write_sandbox_meta(
            rl_dir,
            lab_id=validated_lab_id,
            base_commit=base_commit,
            dirty_snapshot=dirty_snapshot,
            copied_env_files=copied_env_files,
        )
        _sync_state_sandbox(
            rl_dir,
            {
                "active": True,
                "lab_id": validated_lab_id,
                "base_commit": base_commit,
                "dirty_snapshot": dirty_snapshot,
                "path": SANDBOX_REL_PATH,
            },
            existing_state=existing_state,
        )
    except Exception:
        # Best-effort rollback of newly mounted worktree if post-mount steps fail.
        removed_ok = False
        try:
            _verify_valid_sandbox_worktree(repo_root, sandbox_dir)
            _cleanup_copied_env_files(sandbox_dir, copied_env_files)
            rc_rb, _, _ = run_git(repo_root, ["worktree", "remove", "--force", SANDBOX_REL_PATH], check=False)
            removed_ok = rc_rb == 0 or not os.path.lexists(sandbox_dir)
        except RLToolError:
            removed_ok = not os.path.lexists(sandbox_dir)
        if removed_ok:
            _remove_sandbox_meta(rl_dir)
        raise

    return {
        "action": "create",
        "path": SANDBOX_REL_PATH,
        "lab_id": validated_lab_id,
        "base_commit": base_commit,
        "dirty_snapshot": dirty_snapshot,
        "copied_env_count": len(copied_env_files),
    }


def run_sandbox_status(repo_path: Path | str) -> dict[str, Any]:
    repo_root, rl_dir, sandbox_dir = _resolve_sandbox_repo(repo_path)
    _require_git_repo(repo_root)

    if not os.path.lexists(sandbox_dir):
        return {
            "action": "status",
            "active": False,
            "path": SANDBOX_REL_PATH,
            "lab_id": None,
            "base_commit": None,
            "dirty_snapshot": False,
            "sandbox_head": None,
            "modified_files": [],
            "untracked_files": [],
            "has_changes": False,
        }

    _verify_valid_sandbox_worktree(repo_root, sandbox_dir)

    meta = _read_sandbox_meta(rl_dir)
    existing_state = _load_existing_state(rl_dir)
    state_sb = existing_state.get("sandbox") if isinstance(existing_state, dict) and isinstance(existing_state.get("sandbox"), dict) else {}

    lab_id = meta["lab_id"] if meta else state_sb.get("lab_id")
    base_commit = meta["base_commit"] if meta else state_sb.get("base_commit")
    dirty_snapshot = bool(meta["dirty_snapshot"]) if meta else bool(state_sb.get("dirty_snapshot", False))
    copied_env_files = set(meta["copied_env_files"]) if meta else set()

    rc_head, out_head, _ = run_git(sandbox_dir, ["rev-parse", "HEAD"], check=False)
    sandbox_head = out_head.strip() if rc_head == 0 and GIT_SHA_RE.fullmatch(out_head.strip()) else None

    _, out_status, _ = run_git(
        sandbox_dir,
        ["status", "--porcelain=v1", "-z"],
        check=True,
    )
    if out_status.endswith(TRUNCATION_MARKER):
        raise RLToolError(
            "ERR_GIT_FAILED",
            "git status output exceeded 64 KB cap and was truncated.",
            exit_code=3,
        )
    modified_files, untracked_files = _parse_porcelain_z(out_status, copied_env_files)
    head_moved = bool(base_commit and sandbox_head and sandbox_head != base_commit)

    return {
        "action": "status",
        "active": True,
        "path": SANDBOX_REL_PATH,
        "lab_id": lab_id,
        "base_commit": base_commit,
        "dirty_snapshot": dirty_snapshot,
        "sandbox_head": sandbox_head,
        "modified_files": modified_files,
        "untracked_files": untracked_files,
        "has_changes": bool(modified_files or untracked_files or head_moved),
    }


def run_sandbox_reset(repo_path: Path | str) -> dict[str, Any]:
    repo_root, rl_dir, sandbox_dir = _resolve_sandbox_repo(repo_path)
    _require_git_repo(repo_root)
    _verify_valid_sandbox_worktree(repo_root, sandbox_dir)

    meta = _read_sandbox_meta(rl_dir)
    existing_state = _load_existing_state(rl_dir)
    state_sb = existing_state.get("sandbox") if isinstance(existing_state, dict) and isinstance(existing_state.get("sandbox"), dict) else {}

    target_commit = (
        meta["base_commit"]
        if meta and meta.get("base_commit")
        else state_sb.get("base_commit")
    )
    if not isinstance(target_commit, str) or not GIT_SHA_RE.fullmatch(target_commit):
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Unable to determine a valid base commit for sandbox reset (metadata missing or invalid).",
            exit_code=3,
        )

    rc_type, out_type, _ = run_git(sandbox_dir, ["cat-file", "-t", target_commit], check=False)
    if rc_type != 0 or out_type.strip() != "commit":
        raise RLToolError(
            "ERR_SANDBOX_INVALID",
            "Sandbox base commit is missing or is not a valid commit object.",
            exit_code=3,
        )

    run_git(sandbox_dir, ["reset", "--hard", target_commit])

    clean_args = ["clean", "-fd"]
    copied_env_files = meta["copied_env_files"] if meta else []
    for name in copied_env_files:
        if _is_valid_env_copy_name(name):
            clean_args.extend(["-e", f"/{name}"])
    run_git(sandbox_dir, clean_args)

    lab_id = meta["lab_id"] if meta else state_sb.get("lab_id")
    dirty_snapshot = bool(meta["dirty_snapshot"]) if meta else bool(state_sb.get("dirty_snapshot", False))
    _sync_state_sandbox(
        rl_dir,
        {
            "active": True,
            "lab_id": lab_id,
            "base_commit": target_commit,
            "dirty_snapshot": dirty_snapshot,
            "path": SANDBOX_REL_PATH,
        },
        existing_state=existing_state,
    )

    return {
        "action": "reset",
        "path": SANDBOX_REL_PATH,
        "base_commit": target_commit,
    }


def run_sandbox_remove(repo_path: Path | str) -> dict[str, Any]:
    repo_root, rl_dir, sandbox_dir = _resolve_sandbox_repo(repo_path)
    _require_git_repo(repo_root)

    # Validate existing state.json BEFORE any deletion or metadata removal.
    existing_state = _load_existing_state(rl_dir)

    if not os.path.lexists(sandbox_dir):
        _remove_sandbox_meta(rl_dir)
        _sync_state_sandbox(rl_dir, _inactive_sandbox_obj(), existing_state=existing_state)
        return {
            "action": "remove",
            "removed": False,
            "already_absent": True,
            "path": SANDBOX_REL_PATH,
        }

    _verify_valid_sandbox_worktree(repo_root, sandbox_dir)

    meta = _read_sandbox_meta(rl_dir)
    if meta and meta.get("copied_env_files"):
        _cleanup_copied_env_files(sandbox_dir, meta["copied_env_files"])

    run_git(repo_root, ["worktree", "remove", "--force", SANDBOX_REL_PATH])
    _remove_sandbox_meta(rl_dir)
    _sync_state_sandbox(rl_dir, _inactive_sandbox_obj(), existing_state=existing_state)

    return {
        "action": "remove",
        "removed": True,
        "already_absent": False,
        "path": SANDBOX_REL_PATH,
    }


def _build_parser() -> _JSONArgumentParser:
    parser = _JSONArgumentParser(
        prog="rl_tool.py",
        description="Deterministic local CLI helpers for the reverse-learn skill.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_recon = sub.add_parser("recon", help="Scan a repository and emit .reverse-learn/recon.json.")
    p_recon.add_argument("--repo", required=True, help="Path to target repository.")

    p_verify = sub.add_parser(
        "verify-cite",
        help="Verify source citations inside .md/.json artifacts (read-only).",
    )
    p_verify.add_argument("--repo", required=True, help="Path to target repository.")
    p_verify.add_argument("--target", required=True, help="Artifact file or directory inside repository.")
    p_verify.add_argument(
        "--require-citations",
        action="store_true",
        help="Fail if zero citations are found across scanned artifacts.",
    )
    p_verify.add_argument(
        "--check-tags",
        action="store_true",
        help="Require [V], [C], or [I] evidence tags on cited Markdown lines or blocks.",
    )

    p_sandbox = sub.add_parser(
        "sandbox",
        help="Manage isolated git worktree sandbox under .reverse-learn/sandbox.",
    )
    sb_sub = p_sandbox.add_subparsers(dest="sandbox_action", required=True)

    p_sb_create = sb_sub.add_parser("create", help="Create isolated detached git worktree sandbox.")
    p_sb_create.add_argument("--repo", required=True, help="Path to target repository.")
    p_sb_create.add_argument("--lab-id", default=None, help="Optional lab identifier slug.")
    p_sb_create.add_argument(
        "--copy-env",
        action="store_true",
        help="Copy repo-root .env* files (excluding templates) into the sandbox.",
    )

    for act, desc in (
        ("status", "Inspect sandbox worktree status."),
        ("reset", "Reset sandbox worktree back to its base commit."),
        ("remove", "Remove sandbox worktree safely."),
    ):
        p_act = sb_sub.add_parser(act, help=desc)
        p_act.add_argument("--repo", required=True, help="Path to target repository.")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio_utf8()
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    command = raw_argv[0] if raw_argv and not raw_argv[0].startswith("-") else "cli"

    try:
        parser = _build_parser()
        args = parser.parse_args(raw_argv)
        command = args.command
        if command == "recon":
            if not args.repo or not args.repo.strip():
                raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
            data = run_recon(args.repo)
            _emit({"ok": True, "command": command, "data": data})
            return 0
        if command == "verify-cite":
            if not args.repo or not args.repo.strip():
                raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
            if not args.target or not args.target.strip():
                raise RLToolError("ERR_INVALID_ARGS", "Target path must be non-empty.", exit_code=2)
            data = run_verify_cite(
                args.repo,
                args.target,
                require_citations=bool(args.require_citations),
                check_tags=bool(args.check_tags),
            )
            _emit({"ok": True, "command": command, "data": data})
            return 0
        if command == "sandbox":
            if not args.repo or not args.repo.strip():
                raise RLToolError("ERR_INVALID_ARGS", "Repository path must be non-empty.", exit_code=2)
            sb_action = args.sandbox_action
            if sb_action == "create":
                data = run_sandbox_create(
                    args.repo,
                    lab_id=args.lab_id,
                    copy_env=bool(args.copy_env),
                )
            elif sb_action == "status":
                data = run_sandbox_status(args.repo)
            elif sb_action == "reset":
                data = run_sandbox_reset(args.repo)
            elif sb_action == "remove":
                data = run_sandbox_remove(args.repo)
            else:
                raise RLToolError("ERR_INVALID_ARGS", f"Unknown sandbox action: {sb_action}", exit_code=2)
            _emit({"ok": True, "command": command, "data": data})
            return 0
        raise RLToolError("ERR_INVALID_ARGS", f"Unknown command: {command}", exit_code=2)
    except RLToolError as exc:
        _emit(
            {
                "ok": False,
                "command": command,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            }
        )
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
