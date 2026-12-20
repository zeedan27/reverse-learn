#!/usr/bin/env python3
"""Cross-host installer for the reverse-learn Agent Skill.

Python >= 3.10 standard library only.
Usage:
    python tools/install.py [--target antigravity|claude|all]
                            [--mode link|copy]
                            [--dest-root <custom_dir>]
                            [--uninstall]
                            [--verify]
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

SKILL_NAME = "reverse-learn"
SKILL_REL_DIR = Path("skills") / SKILL_NAME

ALLOWED_FRONTMATTER_KEYS = frozenset(
    {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
)
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
WINDOWS_RESERVED_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])[ .]*(\..*)?$",
    re.IGNORECASE,
)
WINDOWS_DRIVE_PREFIX_RE = re.compile(r"^[A-Za-z]:")
WINDOWS_DRIVE_REL_RE = re.compile(r"^[A-Za-z]:(?![\\/])")
CMD_METACHAR_RE = re.compile(r'[&|<>^%!";,=\r\n\x00]')
FORBIDDEN_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")
FORBIDDEN_ASCII_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

EXCLUDE_DIRS_LOWER = frozenset({"__pycache__", "node_modules"})
ROOT_EXCLUDE_DIRS_LOWER = frozenset({"evals"})
EXCLUDE_FILES_LOWER = frozenset({".ds_store"})
EXCLUDE_GLOBS_LOWER = ("*.pyc",)

IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
MAX_SKILL_MD_BYTES = 65_536
MAX_SKILL_MD_LINES = 100
MAX_ERROR_SNIPPET_CHARS = 4_000
SUBPROCESS_TIMEOUT = 15

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)", re.DOTALL),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        re.compile(
            r"(?i)\b(authorization\s*[:=]\s*bearer\s+)(?:\"(?:[^\"\\]|\\.)*(?:\"|$)|'(?:[^'\\]|\\.)*(?:'|$)|[^\s\"'`,;]+)"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)\b(bearer\s+)(?:\"(?:[^\"\\]|\\.)*(?:\"|$)|'(?:[^'\\]|\\.)*(?:'|$)|[^\s\"'`,;]+)"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)\b((?:[A-Z0-9_]*_)?(?:api[_-]?key|secret|token|password|passwd)[\"']?)\s*([:=])\s*"
            r"(?:\"(?:[^\"\\]|\\.)*(?:\"|$)|'(?:[^'\\]|\\.)*(?:'|$)|[^\s\"'`,;]+)"
        ),
        r"\1\2[REDACTED]",
    ),
    (
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{20,}"
            r"|AIza[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
        ),
        "[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        "[REDACTED_TOKEN]",
    ),
    (
        re.compile(r"([A-Za-z][A-Za-z0-9+.-]{0,15}://[^/\s:@]*:)[^@\s/]+(@)"),
        r"\1[REDACTED]\2",
    ),
)


class _CLIUsageError(Exception):
    """Raised on invalid CLI arguments to emit a structured exit-2 envelope."""


class _InstallError(Exception):
    """Structured installer error mapped to schemas.md exit codes and error codes."""

    def __init__(
        self,
        exit_code: int,
        error_code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        safe_message = _truncate_snippet(message)
        super().__init__(safe_message)
        self.exit_code = exit_code
        self.error_code = error_code
        self.message = safe_message
        self.details = details or {}


class _InstallArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _CLIUsageError(message)


def _redact_secrets(text: str) -> str:
    redacted = text
    for pattern, repl in _SECRET_PATTERNS:
        redacted = pattern.sub(repl, redacted)
    return redacted


def _truncate_snippet(text: str, limit: int = MAX_ERROR_SNIPPET_CHARS) -> str:
    cleaned = _redact_secrets(text.strip())
    if len(cleaned) <= limit:
        return cleaned
    marker = "...[TRUNCATED]"
    return cleaned[: max(0, limit - len(marker))] + marker


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_secrets(value)
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _redact_value(v) for k, v in value.items()}
    return value


def _configure_stdio_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _utf8_env(*, no_bytecode: bool = False) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if no_bytecode:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _lstat_or_none(path: Path) -> os.stat_result | None:
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None
    except NotADirectoryError as exc:
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Path parent is not a directory: {path} ({exc})") from exc
    except (OSError, ValueError) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to stat path {path}: {exc}") from exc


def _is_reparse_or_symlink_stat(st: os.stat_result) -> bool:
    if stat.S_ISLNK(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_flag and (file_attrs & reparse_flag))


def _is_reparse_or_symlink(path: Path) -> bool:
    st = _lstat_or_none(path)
    return False if st is None else _is_reparse_or_symlink_stat(st)


def _is_dir_link_stat(st: os.stat_result) -> bool:
    if stat.S_ISDIR(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    dir_flag = getattr(stat, "FILE_ATTRIBUTE_DIRECTORY", 0)
    return bool(dir_flag and (file_attrs & dir_flag))


def _detect_link_type(st: os.stat_result) -> str:
    if stat.S_ISLNK(st.st_mode):
        return "symlink"
    tag = getattr(st, "st_reparse_tag", 0)
    if tag == IO_REPARSE_TAG_MOUNT_POINT:
        return "junction"
    return "reparse"


def _clear_readonly_and_retry(func, path: Path, *, is_dir: bool = False) -> None:
    try:
        func(path)
    except PermissionError:
        if os.name != "nt":
            raise
        os.chmod(path, stat.S_IRWXU if is_dir else (stat.S_IWRITE | stat.S_IREAD))
        func(path)


def _remove_link_only(path: Path) -> None:
    """Remove only a symlink or NTFS junction entry — never recurses into target."""
    st = os.lstat(path)
    if not _is_reparse_or_symlink_stat(st):
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Refusing link-only removal on non-link path: {path}")
    if os.name == "nt" and _is_dir_link_stat(st):
        os.rmdir(path)
    else:
        os.unlink(path)


def _safe_rmtree_dir(root: Path) -> None:
    """Remove a directory tree without ever descending into symlinks/junctions.

    Uses an explicit top-down os.scandir() stack checking os.lstat before
    descending so NTFS junctions are never traversed on Python 3.10-3.11.
    """
    root_st = os.lstat(root)
    if _is_reparse_or_symlink_stat(root_st):
        _remove_link_only(root)
        return

    dirs_to_remove: list[Path] = []
    stack: list[Path] = [root]
    while stack:
        current = stack.pop()
        dirs_to_remove.append(current)
        with os.scandir(current) as it:
            for entry in it:
                entry_path = Path(entry.path)
                st = os.lstat(entry_path)
                if _is_reparse_or_symlink_stat(st):
                    _remove_link_only(entry_path)
                elif stat.S_ISDIR(st.st_mode):
                    stack.append(entry_path)
                else:
                    _clear_readonly_and_retry(os.unlink, entry_path, is_dir=False)

    for dir_path in reversed(dirs_to_remove):
        _clear_readonly_and_retry(os.rmdir, dir_path, is_dir=True)


def _remove_entry_safely(path: Path, kind: str) -> None:
    if kind in {"dir_link", "file_link"}:
        _remove_link_only(path)
    elif kind == "safe_copy_dir":
        st = _lstat_or_none(path)
        if st is None:
            return
        if _is_reparse_or_symlink_stat(st):
            _remove_link_only(path)
            return
        _safe_rmtree_dir(path)
    else:
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Refusing to remove unclassified path: {path}")


def _strip_yaml_comment(value: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(value):
        if escaped:
            escaped = False
            continue
        if in_double and ch == "\\":
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "'" and not in_double:
            in_single = not in_single
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or value[idx - 1].isspace():
                return value[:idx].rstrip()
    return value.rstrip()


def _parse_yaml_quoted_double(text: str) -> str:
    if len(text) < 2 or text[0] != '"':
        raise ValueError("Invalid double-quoted YAML scalar")
    out: list[str] = []
    idx = 1
    while idx < len(text):
        ch = text[idx]
        if ch == "\\":
            if idx + 1 >= len(text):
                raise ValueError("Unterminated escape sequence in YAML string")
            nxt = text[idx + 1]
            if nxt in {"x", "u", "U"}:
                width = {"x": 2, "u": 4, "U": 8}[nxt]
                hex_part = text[idx + 2 : idx + 2 + width]
                if len(hex_part) != width or not re.fullmatch(r"[0-9A-Fa-f]+", hex_part):
                    raise ValueError(f"Invalid \\{nxt} escape sequence in YAML string")
                codepoint = int(hex_part, 16)
                if codepoint > 0x10FFFF or 0xD800 <= codepoint <= 0xDFFF:
                    raise ValueError(f"Out-of-range Unicode escape \\{nxt}{hex_part} in YAML string")
                out.append(chr(codepoint))
                idx += 2 + width
                continue
            escape_map = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "/": "/", " ": " "}
            if nxt not in escape_map:
                raise ValueError(f"Unsupported escape sequence \\{nxt} in YAML string")
            out.append(escape_map[nxt])
            idx += 2
            continue
        if ch == '"':
            rest = text[idx + 1 :]
            if rest and not rest.isspace():
                stripped = rest.lstrip()
                if stripped.startswith("#"):
                    if rest == stripped:
                        raise ValueError(f"Missing whitespace before inline comment after quoted string: {rest!r}")
                else:
                    raise ValueError(f"Unexpected trailing characters after quoted string: {stripped!r}")
            return "".join(out)
        out.append(ch)
        idx += 1
    raise ValueError("Unclosed double-quoted YAML string")


def _parse_yaml_quoted_single(text: str) -> str:
    if len(text) < 2 or text[0] != "'":
        raise ValueError("Invalid single-quoted YAML scalar")
    out: list[str] = []
    idx = 1
    while idx < len(text):
        ch = text[idx]
        if ch == "'":
            if idx + 1 < len(text) and text[idx + 1] == "'":
                out.append("'")
                idx += 2
                continue
            rest = text[idx + 1 :]
            if rest and not rest.isspace():
                stripped = rest.lstrip()
                if stripped.startswith("#"):
                    if rest == stripped:
                        raise ValueError(f"Missing whitespace before inline comment after quoted string: {rest!r}")
                else:
                    raise ValueError(f"Unexpected trailing characters after quoted string: {stripped!r}")
            return "".join(out)
        out.append(ch)
        idx += 1
    raise ValueError("Unclosed single-quoted YAML string")


def _parse_yaml_scalar(raw_value: str) -> str:
    cleaned = raw_value.strip()
    if not cleaned:
        return ""
    if cleaned[0] == '"':
        return _parse_yaml_quoted_double(cleaned)
    if cleaned[0] == "'":
        return _parse_yaml_quoted_single(cleaned)
    return _strip_yaml_comment(cleaned)


def _parse_yaml_frontmatter(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        raise ValueError("Missing opening YAML frontmatter delimiter '---'")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].rstrip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Missing closing YAML frontmatter delimiter '---'")

    fm_lines = lines[1:end_idx]
    result: dict[str, Any] = {}
    idx = 0
    while idx < len(fm_lines):
        raw_line = fm_lines[idx]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue
        if raw_line[0].isspace():
            raise ValueError(f"Unexpected indentation at frontmatter line {idx + 2}")
        if ":" not in raw_line:
            raise ValueError(f"Malformed frontmatter line {idx + 2}")

        key, rest = raw_line.split(":", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"Empty key at frontmatter line {idx + 2}")
        if key in result:
            raise ValueError(f"Duplicate top-level frontmatter key: {key!r}")

        value_part = rest.strip()
        header_no_comment = _strip_yaml_comment(value_part)
        if header_no_comment in {"|", "|-", ">", ">-"}:
            folded = header_no_comment.startswith(">")
            strip_final = header_no_comment.endswith("-")
            block_lines: list[str] = []
            idx += 1
            block_indent: int | None = None
            while idx < len(fm_lines):
                bline = fm_lines[idx]
                if not bline.strip():
                    block_lines.append("")
                    idx += 1
                    continue
                indent = len(bline) - len(bline.lstrip(" "))
                if indent == 0:
                    break
                if block_indent is None:
                    block_indent = indent
                elif indent < block_indent:
                    raise ValueError(f"Inconsistent block scalar indentation at frontmatter line {idx + 2}")
                block_lines.append(bline[block_indent:])
                idx += 1
            while block_lines and block_lines[-1] == "":
                block_lines.pop()
            if folded:
                joined = " ".join(part.strip() if part.strip() else "\n" for part in block_lines)
                joined = re.sub(r" *\n *", "\n", joined)
            else:
                joined = "\n".join(block_lines)
            if not strip_final and joined:
                joined += "\n"
            result[key] = joined
            continue

        if not value_part or value_part.startswith("#"):
            nested: dict[str, Any] = {}
            idx += 1
            while idx < len(fm_lines):
                nline = fm_lines[idx]
                nstrip = nline.strip()
                if not nstrip or nstrip.startswith("#"):
                    idx += 1
                    continue
                if not nline[0].isspace():
                    break
                if ":" not in nstrip:
                    raise ValueError(f"Malformed nested frontmatter line {idx + 2} under '{key}'")
                nkey, nrest = nstrip.split(":", 1)
                nkey = nkey.strip()
                if not nkey:
                    raise ValueError(f"Empty nested key at frontmatter line {idx + 2} under '{key}'")
                if nkey in nested:
                    raise ValueError(f"Duplicate nested frontmatter key '{key}.{nkey}'")
                nested[nkey] = _parse_yaml_scalar(nrest)
                idx += 1
            result[key] = nested if nested else ""
            continue

        result[key] = _parse_yaml_scalar(value_part)
        idx += 1

    return result


def _validate_decoded_ascii_scalar(field: str, value: str, *, error_code: str, skill_md: Path) -> None:
    if FORBIDDEN_UNICODE_RE.search(value):
        raise _InstallError(2, error_code, f"SKILL.md '{field}' contains forbidden bidi/zero-width Unicode: {skill_md}")
    if FORBIDDEN_ASCII_CTRL_RE.search(value):
        raise _InstallError(2, error_code, f"SKILL.md '{field}' contains forbidden control character: {skill_md}")
    if any(ord(ch) >= 128 for ch in value):
        raise _InstallError(2, error_code, f"SKILL.md '{field}' must be strictly ASCII-only: {skill_md}")


def _validate_skill_md(skill_md: Path, *, error_code: str = "ERR_SCHEMA_INVALID") -> dict[str, Any]:
    st = _lstat_or_none(skill_md)
    if st is None or _is_reparse_or_symlink_stat(st) or not stat.S_ISREG(st.st_mode):
        raise _InstallError(2, error_code, f"SKILL.md missing, non-regular, or symlinked: {skill_md}")
    if st.st_size > MAX_SKILL_MD_BYTES:
        raise _InstallError(2, error_code, f"SKILL.md exceeds {MAX_SKILL_MD_BYTES} bytes ({st.st_size}): {skill_md}")
    try:
        raw = skill_md.read_bytes()
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to read SKILL.md: {exc}") from exc

    if raw.startswith(b"\xef\xbb\xbf"):
        raise _InstallError(2, error_code, f"SKILL.md must not contain a UTF-8 BOM: {skill_md}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _InstallError(2, error_code, f"SKILL.md is not valid UTF-8: {exc}") from exc
    if FORBIDDEN_UNICODE_RE.search(text):
        raise _InstallError(2, error_code, f"SKILL.md contains forbidden bidi/zero-width Unicode: {skill_md}")
    if FORBIDDEN_ASCII_CTRL_RE.search(text):
        raise _InstallError(2, error_code, f"SKILL.md contains forbidden ASCII control character: {skill_md}")
    if any(ord(ch) >= 128 for ch in text):
        raise _InstallError(2, error_code, f"SKILL.md must be strictly ASCII-only: {skill_md}")
    line_count = len(text.splitlines())
    if line_count > MAX_SKILL_MD_LINES:
        raise _InstallError(
            2,
            error_code,
            f"SKILL.md exceeds {MAX_SKILL_MD_LINES} lines ({line_count}): {skill_md}",
        )

    try:
        fm = _parse_yaml_frontmatter(text)
    except ValueError as exc:
        raise _InstallError(2, error_code, f"Invalid SKILL.md frontmatter: {exc}") from exc

    unexpected = sorted(set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS)
    if unexpected:
        raise _InstallError(2, error_code, f"Unexpected SKILL.md frontmatter key(s): {', '.join(unexpected)}")

    name = fm.get("name")
    if not isinstance(name, str):
        raise _InstallError(2, error_code, f"SKILL.md frontmatter 'name' must be '{SKILL_NAME}', got {name!r}")
    _validate_decoded_ascii_scalar("name", name, error_code=error_code, skill_md=skill_md)
    if name.strip() != SKILL_NAME or not SKILL_NAME_RE.match(name.strip()):
        raise _InstallError(2, error_code, f"SKILL.md frontmatter 'name' must be '{SKILL_NAME}', got {name!r}")

    desc = fm.get("description")
    if not isinstance(desc, str):
        raise _InstallError(2, error_code, "SKILL.md frontmatter 'description' must be a string")
    _validate_decoded_ascii_scalar("description", desc, error_code=error_code, skill_md=skill_md)
    desc_clean = desc.strip()
    if len(desc_clean) < 50 or len(desc_clean) > 1024:
        raise _InstallError(
            2,
            error_code,
            f"SKILL.md description must be 50..1024 chars (got {len(desc_clean)})",
        )
    if "<" in desc_clean or ">" in desc_clean:
        raise _InstallError(2, error_code, "SKILL.md description must not contain '<' or '>' (REQ-07)")

    if "compatibility" in fm:
        compat = fm["compatibility"]
        if not isinstance(compat, str):
            raise _InstallError(2, error_code, "SKILL.md 'compatibility' must be a string <= 500 chars")
        _validate_decoded_ascii_scalar("compatibility", compat, error_code=error_code, skill_md=skill_md)
        if len(compat.strip()) > 500:
            raise _InstallError(2, error_code, "SKILL.md 'compatibility' must be a string <= 500 chars")

    return fm


def _resolve_source_dir_optional(repo_root: Path) -> Path | None:
    source_dir = repo_root / SKILL_REL_DIR
    st = _lstat_or_none(source_dir)
    if st is None:
        return None
    try:
        return source_dir.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to resolve source skill directory: {exc}") from exc


def _validate_source_package(repo_root: Path) -> Path:
    source_dir = repo_root / SKILL_REL_DIR
    st = _lstat_or_none(source_dir)
    if st is None or _is_reparse_or_symlink_stat(st) or not stat.S_ISDIR(st.st_mode):
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Source skill directory missing or unsafe: {source_dir}")

    try:
        source_resolved = source_dir.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to resolve source skill directory: {exc}") from exc

    _validate_skill_md(source_resolved / "SKILL.md", error_code="ERR_SCHEMA_INVALID")

    scripts_dir = source_resolved / "scripts"
    scripts_st = _lstat_or_none(scripts_dir)
    if scripts_st is None or _is_reparse_or_symlink_stat(scripts_st) or not stat.S_ISDIR(scripts_st.st_mode):
        raise _InstallError(
            2,
            "ERR_SCHEMA_INVALID",
            f"Source scripts/ directory missing or unsafe: {scripts_dir}. Run 'python tools/check.py --lint-only' to inspect skill package issues.",
        )

    rl_tool = scripts_dir / "rl_tool.py"
    rl_st = _lstat_or_none(rl_tool)
    if rl_st is None or _is_reparse_or_symlink_stat(rl_st) or not stat.S_ISREG(rl_st.st_mode):
        raise _InstallError(
            2,
            "ERR_SCHEMA_INVALID",
            f"Source scripts/rl_tool.py missing or unsafe: {rl_tool}. Run 'python tools/check.py --lint-only' to inspect skill package issues.",
        )

    def _on_walk_error(err: OSError) -> None:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to scan source directory: {err}") from err

    for dirpath, dirnames, filenames in os.walk(source_resolved, followlinks=False, onerror=_on_walk_error):
        # Ignore __pycache__ only so symlinks named node_modules inside source are caught.
        dirnames[:] = [d for d in sorted(dirnames) if d.lower() != "__pycache__"]
        base = Path(dirpath)
        for entry_name in dirnames + sorted(filenames):
            entry = base / entry_name
            entry_st = _lstat_or_none(entry)
            if entry_st is not None and _is_reparse_or_symlink_stat(entry_st):
                raise _InstallError(
                    2,
                    "ERR_UNSAFE_PATH",
                    f"Symlink/reparse point disallowed inside source skill package: {entry}",
                )

    return source_resolved


def _validate_dest_root(raw_path: Path | str) -> Path:
    raw_str = str(raw_path)
    if not raw_str or not raw_str.strip():
        raise _InstallError(2, "ERR_UNSAFE_PATH", "Destination root path must not be empty")
    if "\x00" in raw_str:
        raise _InstallError(2, "ERR_UNSAFE_PATH", "Destination root path must not contain NUL bytes")

    check_str = raw_str
    if os.name == "nt" and check_str.startswith("\\\\?\\"):
        check_str = check_str[4:]

    if WINDOWS_DRIVE_REL_RE.match(check_str):
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Drive-relative destination path disallowed: {raw_str!r}")

    remainder = WINDOWS_DRIVE_PREFIX_RE.sub("", check_str, count=1) if os.name == "nt" else check_str
    for segment in re.split(r"[\\/]+", remainder):
        if not segment or segment in {".", ".."}:
            continue
        if ":" in segment:
            raise _InstallError(2, "ERR_UNSAFE_PATH", f"NTFS ADS / colon disallowed in destination path: {raw_str!r}")
        if WINDOWS_RESERVED_RE.match(segment):
            raise _InstallError(2, "ERR_UNSAFE_PATH", f"Windows reserved device name disallowed: {raw_str!r}")

    candidate = Path(raw_str)
    if not candidate.is_absolute():
        try:
            candidate = Path.cwd() / candidate
        except OSError as exc:
            raise _InstallError(3, "ERR_IO_FAILED", f"Unable to resolve current working directory: {exc}") from exc

    st = _lstat_or_none(candidate)
    if st is not None:
        if not _is_reparse_or_symlink_stat(st) and not stat.S_ISDIR(st.st_mode):
            raise _InstallError(2, "ERR_UNSAFE_PATH", f"Destination root exists and is not a directory: {candidate}")
        if _is_reparse_or_symlink_stat(st):
            try:
                is_dir = candidate.is_dir()
            except OSError as exc:
                raise _InstallError(3, "ERR_IO_FAILED", f"Unable to inspect destination root link: {exc}") from exc
            if not is_dir:
                raise _InstallError(2, "ERR_UNSAFE_PATH", f"Destination root is a broken or non-directory link: {candidate}")
    else:
        for ancestor in candidate.parents:
            anc_st = _lstat_or_none(ancestor)
            if anc_st is None:
                continue
            if not _is_reparse_or_symlink_stat(anc_st) and not stat.S_ISDIR(anc_st.st_mode):
                raise _InstallError(
                    2,
                    "ERR_UNSAFE_PATH",
                    f"Destination root ancestor exists and is not a directory: {ancestor}",
                )
            if _is_reparse_or_symlink_stat(anc_st):
                try:
                    anc_is_dir = ancestor.is_dir()
                except OSError as exc:
                    raise _InstallError(
                        3, "ERR_IO_FAILED", f"Unable to inspect destination root ancestor link: {exc}"
                    ) from exc
                if not anc_is_dir:
                    raise _InstallError(
                        2,
                        "ERR_UNSAFE_PATH",
                        f"Destination root ancestor is a broken or non-directory link: {ancestor}",
                    )
            break

    return candidate


def _validate_no_source_overlap(dest_path: Path, source_resolved: Path) -> None:
    try:
        parent_resolved = dest_path.parent.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Unable to resolve destination parent: {exc}") from exc
    dest_norm = parent_resolved / dest_path.name
    if (
        dest_norm == source_resolved
        or dest_norm.is_relative_to(source_resolved)
        or source_resolved.is_relative_to(dest_norm)
    ):
        raise _InstallError(
            2,
            "ERR_UNSAFE_PATH",
            f"Destination path overlaps source skill directory: {dest_norm}",
        )


def _resolve_targets(target: str | None, dest_root: Path | None) -> list[tuple[str, Path]]:
    if dest_root is not None:
        if target == "all":
            raise _InstallError(
                2,
                "ERR_INVALID_ARGS",
                "Cannot combine --dest-root with --target all; specify a single host or omit --target",
            )
        label = target if target in {"antigravity", "claude"} else "custom"
        validated_root = _validate_dest_root(dest_root)
        return [(label, validated_root / SKILL_NAME)]

    effective_target = "all" if target is None else target
    try:
        home = Path.home()
    except (OSError, RuntimeError) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to determine user home directory: {exc}") from exc
    mapping = {
        "antigravity": home / ".gemini" / "config" / "skills" / SKILL_NAME,
        "claude": home / ".claude" / "skills" / SKILL_NAME,
    }
    if effective_target == "all":
        return [("antigravity", _validate_dest_root(mapping["antigravity"].parent) / SKILL_NAME),
                ("claude", _validate_dest_root(mapping["claude"].parent) / SKILL_NAME)]
    if effective_target in mapping:
        return [(effective_target, _validate_dest_root(mapping[effective_target].parent) / SKILL_NAME)]
    raise _InstallError(2, "ERR_INVALID_ARGS", f"Unsupported target: {effective_target!r}")


def _verify_owned_skill_dir(dir_path: Path, display_path: Path) -> None:
    skill_md = dir_path / "SKILL.md"
    skill_st = _lstat_or_none(skill_md)
    if skill_st is None or _is_reparse_or_symlink_stat(skill_st) or not stat.S_ISREG(skill_st.st_mode):
        raise _InstallError(
            2,
            "ERR_UNSAFE_PATH",
            f"Refusing to modify directory without a regular SKILL.md: {display_path}. Move or remove the directory manually, or pass a different --dest-root.",
        )
    try:
        if skill_st.st_size > MAX_SKILL_MD_BYTES:
            raise ValueError(f"SKILL.md exceeds {MAX_SKILL_MD_BYTES} bytes")
        raw = skill_md.read_bytes()
        text = raw.decode("utf-8")
        if text.startswith("\ufeff"):
            raise ValueError("UTF-8 BOM present")
        fm = _parse_yaml_frontmatter(text)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise _InstallError(
            2,
            "ERR_UNSAFE_PATH",
            f"Refusing to modify directory with invalid SKILL.md ({exc}): {display_path}. Inspect or remove it manually, or pass a different --dest-root.",
        ) from exc
    name = fm.get("name")
    if not isinstance(name, str) or name.strip() != SKILL_NAME:
        raise _InstallError(
            2,
            "ERR_UNSAFE_PATH",
            f"Refusing to modify directory belonging to another skill ({name!r}): {display_path}. Choose a different --dest-root or remove the conflicting skill manually.",
        )


def _classify_existing_target(dest_path: Path) -> str:
    st = _lstat_or_none(dest_path)
    if st is None:
        return "absent"
    if _is_reparse_or_symlink_stat(st):
        try:
            resolved = dest_path.resolve(strict=True)
        except (OSError, RuntimeError):
            # Dangling/broken link: safe to replace or uninstall.
            return "dir_link" if (os.name == "nt" and _is_dir_link_stat(st)) else "file_link"
        if not resolved.is_dir():
            raise _InstallError(
                2,
                "ERR_UNSAFE_PATH",
                f"Refusing to modify link pointing to a non-directory target: {dest_path}. Move or remove it manually, or pass a different --dest-root.",
            )
        _verify_owned_skill_dir(resolved, dest_path)
        return "dir_link"
    if not stat.S_ISDIR(st.st_mode):
        raise _InstallError(2, "ERR_UNSAFE_PATH", f"Target path exists and is not a directory or link: {dest_path}")

    _verify_owned_skill_dir(dest_path, dest_path)
    return "safe_copy_dir"


def _cmd_exe_path() -> str:
    sys_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or r"C:\Windows"
    candidate = Path(sys_root) / "System32" / "cmd.exe"
    if candidate.is_file():
        return str(candidate)
    return "cmd"


def _create_dir_link(source_resolved: Path, dest_path: Path) -> str:
    """Create a directory symlink (or NTFS junction fallback on Windows)."""
    try:
        os.symlink(str(source_resolved), str(dest_path), target_is_directory=True)
        return "symlink"
    except OSError as symlink_exc:
        if os.name != "nt":
            raise _InstallError(
                3,
                "ERR_IO_FAILED",
                f"Failed to create symlink at {dest_path}: {symlink_exc}. Retry with --mode copy.",
            ) from symlink_exc

    dest_str = str(dest_path)
    src_str = str(source_resolved)
    if CMD_METACHAR_RE.search(dest_str) or CMD_METACHAR_RE.search(src_str):
        raise _InstallError(
            2,
            "ERR_UNSAFE_PATH",
            "Refusing cmd.exe junction fallback because path contains shell metacharacters or delimiters. Use --mode copy.",
        )
    try:
        proc = subprocess.run(
            [_cmd_exe_path(), "/d", "/c", "mklink", "/J", dest_str, src_str],
            cwd=str(dest_path.parent),
            capture_output=True,
            text=True,
            encoding="oem" if os.name == "nt" else "utf-8",
            errors="replace",
            timeout=SUBPROCESS_TIMEOUT,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise _InstallError(
            3,
            "ERR_IO_FAILED",
            f"Failed to create NTFS junction at {dest_path}: {exc}. Retry with --mode copy.",
        ) from exc

    st = _lstat_or_none(dest_path)
    if proc.returncode != 0 or st is None or not _is_reparse_or_symlink_stat(st):
        detail = _truncate_snippet((proc.stdout or "") + "\n" + (proc.stderr or ""))
        raise _InstallError(
            3,
            "ERR_IO_FAILED",
            f"mklink /J failed (rc={proc.returncode}): {detail}. Retry with --mode copy.",
        )
    return "junction"


def _should_exclude_rel(rel_path: Path, *, is_dir: bool) -> bool:
    parts_lower = [part.lower() for part in rel_path.parts]
    if any(part in EXCLUDE_DIRS_LOWER for part in parts_lower):
        return True
    if parts_lower and parts_lower[0] in ROOT_EXCLUDE_DIRS_LOWER:
        return True
    if is_dir:
        return False
    name_lower = rel_path.name.lower()
    if name_lower in EXCLUDE_FILES_LOWER:
        return True
    return any(fnmatch.fnmatch(name_lower, pat) for pat in EXCLUDE_GLOBS_LOWER)


def _copy_skill_tree(source_resolved: Path, stage_dir: Path) -> None:
    def _on_walk_error(err: OSError) -> None:
        raise _InstallError(3, "ERR_IO_FAILED", f"Unable to read source directory during copy: {err}") from err

    stage_dir.mkdir(parents=False, exist_ok=False)
    for dirpath, dirnames, filenames in os.walk(source_resolved, followlinks=False, onerror=_on_walk_error):
        rel_dir = Path(dirpath).relative_to(source_resolved)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            cand_rel = rel_dir / d if rel_dir != Path(".") else Path(d)
            if _should_exclude_rel(cand_rel, is_dir=True):
                continue
            cand = Path(dirpath) / d
            if _is_reparse_or_symlink(cand):
                raise _InstallError(2, "ERR_UNSAFE_PATH", f"Refusing symlink/reparse directory in source: {cand}")
            (stage_dir / cand_rel).mkdir(parents=True, exist_ok=True)
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            cand_rel = rel_dir / fname if rel_dir != Path(".") else Path(fname)
            if _should_exclude_rel(cand_rel, is_dir=False):
                continue
            src_file = Path(dirpath) / fname
            if _is_reparse_or_symlink(src_file):
                raise _InstallError(2, "ERR_UNSAFE_PATH", f"Refusing symlink/reparse file in source: {src_file}")
            dst_file = stage_dir / cand_rel
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)


def _make_sibling_temp_path(dest_path: Path, tag: str) -> Path:
    return dest_path.parent / f".{SKILL_NAME}.{tag}-{os.getpid()}-{secrets.token_hex(6)}"


def _restore_backup(backup_path: Path, dest_path: Path, cause: Exception) -> NoReturn:
    try:
        dest_st = _lstat_or_none(dest_path)
    except _InstallError:
        dest_st = None
    if dest_st is None:
        try:
            os.rename(backup_path, dest_path)
        except OSError as restore_exc:
            raise _InstallError(
                3,
                "ERR_IO_FAILED",
                f"Install failed ({cause}) AND backup restore failed ({restore_exc}). "
                f"Original target remains at {backup_path}.",
                details={"backup_path": str(backup_path), "target_path": str(dest_path)},
            ) from restore_exc
        if isinstance(cause, _InstallError):
            raise cause
        raise _InstallError(3, "ERR_IO_FAILED", f"Install failed and rolled back cleanly: {cause}") from cause

    raise _InstallError(
        3,
        "ERR_IO_FAILED",
        f"Install failed ({cause}) and rollback was skipped because {dest_path} already exists. "
        f"Original backup remains at {backup_path}.",
        details={"backup_path": str(backup_path), "target_path": str(dest_path)},
    ) from cause


def _cleanup_backup_after_install(backup_path: Path, existing_kind: str, dest_path: Path) -> None:
    try:
        _remove_entry_safely(backup_path, existing_kind)
    except (OSError, _InstallError) as exc:
        raise _InstallError(
            3,
            "ERR_IO_FAILED",
            f"New install is live at {dest_path}, but failed to remove old backup {backup_path}: {exc}",
            details={"installed_path": str(dest_path), "orphaned_backup_path": str(backup_path)},
        ) from exc


def _install_link(
    source_resolved: Path,
    dest_path: Path,
    existing_kind: str,
    *,
    verify: bool = False,
) -> dict[str, Any]:
    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Failed to create parent directory {dest_path.parent}: {exc}") from exc

    if existing_kind == "dir_link":
        try:
            st = os.lstat(dest_path)
        except OSError as exc:
            raise _InstallError(3, "ERR_IO_FAILED", f"Unable to inspect existing link {dest_path}: {exc}") from exc
        try:
            current_target = dest_path.resolve(strict=True)
        except (OSError, RuntimeError):
            current_target = None
        if current_target == source_resolved:
            if verify:
                _verify_installed(dest_path, mode="link")
            return {
                "path": str(dest_path),
                "status": "unchanged",
                "link_type": _detect_link_type(st),
            }

    if existing_kind == "absent":
        link_type = _create_dir_link(source_resolved, dest_path)
        if verify:
            try:
                _verify_installed(dest_path, mode="link")
            except Exception:
                try:
                    _remove_link_only(dest_path)
                except (OSError, _InstallError):
                    pass
                raise
        return {"path": str(dest_path), "status": "installed", "link_type": link_type}

    backup_path = _make_sibling_temp_path(dest_path, "bak")
    try:
        os.rename(dest_path, backup_path)
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Failed to back up existing target {dest_path}: {exc}") from exc

    try:
        link_type = _create_dir_link(source_resolved, dest_path)
    except Exception as exc:
        _restore_backup(backup_path, dest_path, exc)

    if verify:
        try:
            _verify_installed(dest_path, mode="link")
        except Exception as exc:
            try:
                _remove_link_only(dest_path)
            except (OSError, _InstallError):
                pass
            _restore_backup(backup_path, dest_path, exc)

    _cleanup_backup_after_install(backup_path, existing_kind, dest_path)
    return {"path": str(dest_path), "status": "reinstalled", "link_type": link_type}


def _install_copy(
    source_resolved: Path,
    dest_path: Path,
    existing_kind: str,
    *,
    verify: bool = False,
) -> dict[str, Any]:
    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Failed to create parent directory {dest_path.parent}: {exc}") from exc

    stage_dir = _make_sibling_temp_path(dest_path, "tmp")
    try:
        _copy_skill_tree(source_resolved, stage_dir)
        if existing_kind == "absent":
            if _lstat_or_none(dest_path) is not None:
                raise _InstallError(
                    2,
                    "ERR_UNSAFE_PATH",
                    f"Destination appeared concurrently during install: {dest_path}",
                )
            os.rename(stage_dir, dest_path)
            if verify:
                try:
                    _verify_installed(dest_path, mode="copy")
                except Exception:
                    try:
                        _safe_rmtree_dir(dest_path)
                    except (OSError, _InstallError):
                        pass
                    raise
            return {"path": str(dest_path), "status": "installed", "link_type": None}

        backup_path = _make_sibling_temp_path(dest_path, "bak")
        os.rename(dest_path, backup_path)
        try:
            os.rename(stage_dir, dest_path)
        except Exception as exc:
            _restore_backup(backup_path, dest_path, exc)
        if verify:
            try:
                _verify_installed(dest_path, mode="copy")
            except Exception as exc:
                try:
                    _safe_rmtree_dir(dest_path)
                except (OSError, _InstallError):
                    pass
                _restore_backup(backup_path, dest_path, exc)
        _cleanup_backup_after_install(backup_path, existing_kind, dest_path)
        return {"path": str(dest_path), "status": "reinstalled", "link_type": None}
    except _InstallError:
        raise
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Failed to install copy at {dest_path}: {exc}") from exc
    finally:
        try:
            if _lstat_or_none(stage_dir) is not None:
                _safe_rmtree_dir(stage_dir)
        except (OSError, _InstallError):
            pass


def _uninstall_target(dest_path: Path, existing_kind: str) -> dict[str, Any]:
    if existing_kind == "absent":
        return {"path": str(dest_path), "removed": False, "already_absent": True}
    try:
        _remove_entry_safely(dest_path, existing_kind)
    except OSError as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Failed to remove {dest_path}: {exc}") from exc
    return {"path": str(dest_path), "removed": True, "already_absent": False}


def _verify_installed(dest_path: Path, *, mode: str) -> None:
    try:
        resolved = dest_path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed path failed to resolve: {dest_path}: {exc}") from exc
    if not resolved.is_dir():
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed path is not a directory: {dest_path}")

    _validate_skill_md(resolved / "SKILL.md", error_code="ERR_SCHEMA_INVALID")

    scripts_dir = resolved / "scripts"
    scripts_st = _lstat_or_none(scripts_dir)
    if scripts_st is None or _is_reparse_or_symlink_stat(scripts_st) or not stat.S_ISDIR(scripts_st.st_mode):
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed scripts/ directory missing or unsafe: {scripts_dir}")

    rl_tool = scripts_dir / "rl_tool.py"
    rl_st = _lstat_or_none(rl_tool)
    if rl_st is None or _is_reparse_or_symlink_stat(rl_st) or not stat.S_ISREG(rl_st.st_mode):
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed scripts/rl_tool.py missing or unsafe: {rl_tool}")

    if mode == "copy":
        if _lstat_or_none(resolved / "evals") is not None:
            raise _InstallError(3, "ERR_IO_FAILED", f"Copy install must exclude evals/: {resolved / 'evals'}")

        def _on_walk_error(err: OSError) -> None:
            raise _InstallError(3, "ERR_IO_FAILED", f"Unable to inspect installed copy: {err}") from err

        for dirpath, dirnames, filenames in os.walk(resolved, followlinks=False, onerror=_on_walk_error):
            rel_dir = Path(dirpath).relative_to(resolved)
            if rel_dir == Path("."):
                for entry_name in dirnames + filenames:
                    if entry_name.lower() in ROOT_EXCLUDE_DIRS_LOWER:
                        raise _InstallError(
                            3,
                            "ERR_IO_FAILED",
                            f"Copy install must exclude root evals/: {Path(dirpath) / entry_name}",
                        )
            for d in dirnames:
                if d.lower() == "__pycache__":
                    raise _InstallError(
                        3,
                        "ERR_IO_FAILED",
                        f"Copy install must exclude __pycache__/: {Path(dirpath) / d}",
                    )

    try:
        proc = subprocess.run(
            [sys.executable, "-B", str(rl_tool), "--help"],
            cwd=str(resolved),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_utf8_env(no_bytecode=True),
            timeout=SUBPROCESS_TIMEOUT,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed rl_tool.py --help failed to run: {exc}") from exc

    if proc.returncode != 0:
        detail = _truncate_snippet((proc.stdout or "") + "\n" + (proc.stderr or ""))
        raise _InstallError(3, "ERR_IO_FAILED", f"Installed rl_tool.py --help exited {proc.returncode}: {detail}")


def _error_envelope(
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
    *,
    preserve_suffix: str = "",
) -> dict[str, Any]:
    if preserve_suffix:
        safe_suffix = _redact_secrets(preserve_suffix)
        base_budget = max(0, MAX_ERROR_SNIPPET_CHARS - len(safe_suffix))
        final_message = _truncate_snippet(message, limit=base_budget) + safe_suffix
    else:
        final_message = _truncate_snippet(message)
    return {
        "ok": False,
        "command": "install",
        "error": {
            "code": error_code,
            "message": final_message,
            "details": _redact_value(details) if details else {},
        },
    }


def run_install(
    repo_root: Path,
    *,
    target: str | None = None,
    mode: str = "link",
    dest_root: Path | str | None = None,
    uninstall: bool = False,
    verify: bool = False,
) -> tuple[int, dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        if target is not None and target not in {"antigravity", "claude", "all"}:
            raise _InstallError(2, "ERR_INVALID_ARGS", f"Invalid --target value: {target!r}")
        if mode not in {"link", "copy"}:
            raise _InstallError(2, "ERR_INVALID_ARGS", f"Invalid --mode value: {mode!r}")
        if uninstall and verify:
            raise _InstallError(
                2,
                "ERR_INVALID_ARGS",
                "Cannot combine --uninstall with --verify. Run --uninstall alone, or run install with --verify.",
            )

        try:
            resolved_repo = repo_root.resolve()
        except (OSError, RuntimeError) as exc:
            raise _InstallError(3, "ERR_IO_FAILED", f"Unable to resolve repository root: {exc}") from exc

        if uninstall:
            source_resolved: Path | None = _resolve_source_dir_optional(resolved_repo)
        else:
            source_resolved = _validate_source_package(resolved_repo)

        targets = _resolve_targets(target, dest_root)

        # Pre-validate ALL targets before mutating any filesystem entry.
        planned: list[tuple[str, Path, str]] = []
        for host_label, dest_path in targets:
            if source_resolved is not None:
                _validate_no_source_overlap(dest_path, source_resolved)
            existing_kind = _classify_existing_target(dest_path)
            planned.append((host_label, dest_path, existing_kind))

        if uninstall:
            for host_label, dest_path, existing_kind in planned:
                entry = _uninstall_target(dest_path, existing_kind)
                entry["target"] = host_label
                results.append(entry)
            return 0, {
                "ok": True,
                "command": "install",
                "data": {
                    "action": "uninstall",
                    "mode": None,
                    "source": str(source_resolved) if source_resolved is not None else None,
                    "verified": False,
                    "results": results,
                },
            }

        assert source_resolved is not None
        for host_label, dest_path, existing_kind in planned:
            if mode == "link":
                entry = (
                    _install_link(source_resolved, dest_path, existing_kind, verify=True)
                    if verify
                    else _install_link(source_resolved, dest_path, existing_kind)
                )
            else:
                entry = (
                    _install_copy(source_resolved, dest_path, existing_kind, verify=True)
                    if verify
                    else _install_copy(source_resolved, dest_path, existing_kind)
                )
            entry["target"] = host_label
            if verify:
                entry["verified"] = True
            results.append(entry)

        return 0, {
            "ok": True,
            "command": "install",
            "data": {
                "action": "install",
                "mode": mode,
                "source": str(source_resolved),
                "verified": bool(verify),
                "results": results,
            },
        }
    except _InstallError as exc:
        details = dict(exc.details)
        suffix = ""
        if results:
            details["completed_results"] = results
            suffix = (
                f" Partial operation: {len(results)} earlier target(s) succeeded "
                "(see error.details.completed_results); re-run for the failed target or run "
                "'python tools/install.py --uninstall' to clean up."
            )
        return exc.exit_code, _error_envelope(exc.error_code, exc.message, details, preserve_suffix=suffix)
    except (OSError, RuntimeError) as exc:
        details = {"completed_results": results} if results else {}
        suffix = ""
        if results:
            suffix = (
                f" Partial operation: {len(results)} earlier target(s) succeeded "
                "(see error.details.completed_results); re-run for the failed target or run "
                "'python tools/install.py --uninstall' to clean up."
            )
        return 3, _error_envelope(
            "ERR_IO_FAILED",
            f"Unexpected filesystem error: {exc}.",
            details,
            preserve_suffix=suffix,
        )


def main(argv: list[str] | None = None, repo_root: Path | None = None) -> int:
    _configure_stdio_utf8()
    parser = _InstallArgumentParser(
        prog="install.py",
        description="Cross-host installer for the reverse-learn Agent Skill.",
        epilog="Exit codes: 0=ok, 2=invalid args/unsafe path/invalid source, 3=IO or link/verify error.",
    )
    parser.add_argument(
        "--target",
        choices=("antigravity", "claude", "all"),
        default=None,
        help="Target host skill directory (defaults to 'all' unless --dest-root is set).",
    )
    parser.add_argument(
        "--mode",
        choices=("link", "copy"),
        default="link",
        help="Install via symlink/junction ('link') or standalone copy ('copy').",
    )
    parser.add_argument(
        "--dest-root",
        default=None,
        help="Custom parent directory where reverse-learn/ will be installed.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove installed reverse-learn skill directory or link.",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify installed SKILL.md and scripts/rl_tool.py --help.",
    )

    try:
        args = parser.parse_args(argv)
    except _CLIUsageError as exc:
        sys.stdout.write(
            json.dumps(
                _error_envelope("ERR_INVALID_ARGS", f"{exc}. Run 'python tools/install.py --help' for valid options."),
                indent=2,
            )
            + "\n"
        )
        return 2

    try:
        target_root = Path(__file__).resolve().parents[1] if repo_root is None else repo_root
    except (OSError, RuntimeError) as exc:
        sys.stdout.write(
            json.dumps(
                _error_envelope(
                    "ERR_IO_FAILED",
                    f"Unable to resolve repository root: {exc}. Verify the working directory and retry.",
                ),
                indent=2,
            )
            + "\n"
        )
        return 3
    if args.dest_root is not None and (not args.dest_root or not args.dest_root.strip()):
        sys.stdout.write(
            json.dumps(
                _error_envelope(
                    "ERR_UNSAFE_PATH",
                    "Destination root path must not be empty. Pass a valid directory path to --dest-root or omit it to use default host skill directories.",
                ),
                indent=2,
            )
            + "\n"
        )
        return 2

    dest_root = args.dest_root if args.dest_root is not None else None
    rc, envelope = run_install(
        target_root,
        target=args.target,
        mode=args.mode,
        dest_root=dest_root,
        uninstall=bool(args.uninstall),
        verify=bool(args.verify),
    )
    sys.stdout.write(json.dumps(envelope, indent=2) + "\n")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
