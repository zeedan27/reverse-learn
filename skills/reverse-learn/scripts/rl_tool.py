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

try:  # Python 3.11+
    import tomllib as _tomllib
except ImportError:  # Python 3.10 fallback
    _tomllib = None

SCHEMA_VERSION = 1
MAX_WALK_FILES = 10_000
MAX_LOC_FILE_BYTES = 1_048_576  # 1 MB
BINARY_SNIFF_BYTES = 4_096
MAX_RECON_BYTES = 24_576  # 24 KB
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
    has_drive = bool(WINDOWS_DRIVE_RE.match(normalized))
    if has_drive and (len(normalized) < 3 or normalized[2] != "/"):
        raise RLToolError(
            "ERR_UNSAFE_PATH",
            f"Windows drive-relative path rejected: {raw_path!r}",
            exit_code=2,
        )
    is_abs = normalized.startswith("/") or normalized.startswith("//") or has_drive

    try:
        resolved_root = repo_root.resolve()
    except OSError as exc:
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
        except OSError as exc:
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
    except OSError as exc:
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
    repo_root = repo_p.resolve()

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


def _emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _build_parser() -> _JSONArgumentParser:
    parser = _JSONArgumentParser(
        prog="rl_tool.py",
        description="Deterministic local CLI helpers for the reverse-learn skill.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_recon = sub.add_parser("recon", help="Scan a repository and emit .reverse-learn/recon.json.")
    p_recon.add_argument("--repo", required=True, help="Path to target repository.")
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
