#!/usr/bin/env python3
"""Canonical quality gate for the reverse-learn repository.

Python >= 3.10 standard library only.
Usage: python tools/check.py [--fast] [--lint-only]
"""

from __future__ import annotations

import argparse
import compileall
import concurrent.futures
import contextlib
import io
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

SKILL_REL_DIR = Path("skills") / "reverse-learn"
QUICK_VALIDATE_REL = Path(".agents") / "skills" / "skill-creator" / "scripts" / "quick_validate.py"
EXPECTED_SKILL_NAME = "reverse-learn"

ALLOWED_FRONTMATTER_KEYS = frozenset(
    {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
)
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
WINDOWS_RESERVED_RE = re.compile(
    r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$",
    re.IGNORECASE,
)
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
FENCE_OPEN_RE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
TOC_HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(?:table[ \t]+of[ \t]+)?contents[ \t]*$", re.IGNORECASE)
MD_ANCHOR_LINK_RE = re.compile(r"\]\(#([^)\s]+)\)")

MAX_ERROR_SNIPPET_CHARS = 4_000
SUBPROCESS_TIMEOUT_SHORT = 15
SUBPROCESS_TIMEOUT_SHORT_FAST = 7
SUBPROCESS_TIMEOUT_FAST_MODULE = 45
SUBPROCESS_TIMEOUT_FULL = 180
BENCHMARK_TEST_MODULES = frozenset({"test_rl_recon.py"})

# Exact line budgets per architecture/schemas.md Section 1.1
REQUIRED_FILES_AND_BUDGETS: dict[str, int | None] = {
    "SKILL.md": 100,
    "scripts/rl_tool.py": None,
    "references/phases/00-calibrate-and-recon.md": 140,
    "references/phases/01-golden-paths.md": 140,
    "references/phases/02-language-bridge.md": 140,
    "references/phases/03-workflows-and-audit.md": 140,
    "references/phases/04-syllabus-and-cram.md": 140,
    "references/phases/05-teach-and-lab.md": 140,
    "references/phases/06-interview-dojo.md": 140,
    "references/bridges/cs-to-js-ts-react.md": 250,
    "references/bridges/cs-to-python-web.md": 250,
    "references/bridges/cs-to-rust-tauri.md": 250,
    "references/workflows/pillars-security-cs-pivots.md": 250,
    "references/resources/canonical-registry.md": 250,
    "templates/SYLLABUS.template.md": 120,
    "templates/DECISION_CARD.template.md": 80,
    "templates/DEFENSE_SHEET.template.md": 150,
    "evals/evals.json": None,
}

TOC_REQUIRED_OVER_150 = frozenset(
    {
        "references/bridges/cs-to-js-ts-react.md",
        "references/bridges/cs-to-python-web.md",
        "references/bridges/cs-to-rust-tauri.md",
        "references/workflows/pillars-security-cs-pivots.md",
        "references/resources/canonical-registry.md",
    }
)

# Trojan-Source bidi controls, zero-width characters, and stray BOMs
FORBIDDEN_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")

# Secret redaction patterns for captured subprocess diagnostics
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


class _CheckArgumentParser(argparse.ArgumentParser):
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


def _configure_stdio_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _utf8_env(base: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base is None else base)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(reparse_flag and (file_attrs & reparse_flag))


def _is_within_root(path: Path, root_resolved: Path) -> bool:
    try:
        return path.resolve(strict=True).is_relative_to(root_resolved)
    except (OSError, RuntimeError):
        return False


def _add_issue(issues: list[dict[str, str]], check: str, path: str, message: str) -> None:
    issues.append({"check": check, "path": path, "message": _redact_secrets(message)})


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def _parse_strict_json(raw_text: str) -> Any:
    def _reject_constant(token: str) -> NoReturn:
        raise ValueError(f"Disallowed JSON constant: {token}")

    return json.loads(
        raw_text,
        object_pairs_hook=_reject_duplicate_json_keys,
        parse_constant=_reject_constant,
    )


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
            out.append(escape_map.get(nxt, nxt))
            idx += 2
            continue
        if ch == '"':
            trailing = text[idx + 1 :].strip()
            if trailing and not trailing.startswith("#"):
                raise ValueError(f"Unexpected trailing characters after quoted string: {trailing!r}")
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
            trailing = text[idx + 1 :].strip()
            if trailing and not trailing.startswith("#"):
                raise ValueError(f"Unexpected trailing characters after quoted string: {trailing!r}")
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
        # Require column-0 closing delimiter so indented '  ---' inside block scalars never truncates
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
            raise ValueError(f"Unexpected indentation at frontmatter line {idx + 2}: {raw_line!r}")
        if ":" not in raw_line:
            raise ValueError(f"Malformed frontmatter line {idx + 2} (expected 'key: value'): {raw_line!r}")

        key, rest = raw_line.split(":", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"Empty key at frontmatter line {idx + 2}")
        if key in result:
            raise ValueError(f"Duplicate top-level frontmatter key: {key!r}")

        value_part = rest.strip()
        header_no_comment = _strip_yaml_comment(value_part)
        # Block scalar (|, |-, >, >-) with optional trailing inline comment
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
                block_lines.append(bline[min(indent, block_indent) :])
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

        # Nested mapping (empty value followed by indented lines)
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
                    raise ValueError(f"Malformed nested frontmatter line {idx + 2} under '{key}': {nline!r}")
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


def _read_utf8_no_bom(path: Path, rel_label: str, check: str, issues: list[dict[str, str]]) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        _add_issue(issues, check, rel_label, f"Unable to read file: {exc}")
        return None
    if raw.startswith(b"\xef\xbb\xbf"):
        _add_issue(issues, check, rel_label, "File must not contain a UTF-8 BOM")
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        _add_issue(issues, check, rel_label, f"Invalid UTF-8 encoding: {exc}")
        return None
    match = FORBIDDEN_UNICODE_RE.search(text)
    if match:
        codepoint = f"U+{ord(match.group(0)):04X}"
        _add_issue(issues, check, rel_label, f"Contains forbidden bidi/zero-width character ({codepoint})")
    return text


def _check_frontmatter(
    repo_root: Path,
    skill_dir: Path,
    skill_root_resolved: Path,
    issues: list[dict[str, str]],
    *,
    short_timeout: int = SUBPROCESS_TIMEOUT_SHORT,
) -> dict[str, Any]:
    check = "frontmatter"
    start_issues = len(issues)
    skill_md = skill_dir / "SKILL.md"
    rel_label = "skills/reverse-learn/SKILL.md"

    if not skill_md.exists() or _is_reparse_or_symlink(skill_md) or not _is_within_root(skill_md, skill_root_resolved):
        _add_issue(issues, check, rel_label, "SKILL.md missing or escapes skill directory")
        return {"passed": False, "quick_validate": "skipped"}

    if not skill_md.is_file():
        _add_issue(issues, check, rel_label, "SKILL.md is not a regular file")
        return {"passed": False, "quick_validate": "skipped"}

    text = _read_utf8_no_bom(skill_md, rel_label, check, issues)
    if text is None:
        return {"passed": False, "quick_validate": "skipped"}

    if any(ord(ch) >= 128 for ch in text):
        _add_issue(issues, check, rel_label, "SKILL.md must be strictly ASCII-only (ord < 128)")

    try:
        fm = _parse_yaml_frontmatter(text)
    except ValueError as exc:
        _add_issue(issues, check, rel_label, str(exc))
        fm = None

    if fm is not None:
        unexpected = sorted(set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS)
        if unexpected:
            _add_issue(issues, check, rel_label, f"Unexpected frontmatter key(s): {', '.join(unexpected)}")

        name = fm.get("name")
        if not isinstance(name, str) or not name.strip():
            _add_issue(issues, check, rel_label, "Missing or non-string 'name' in frontmatter")
        else:
            name_clean = name.strip()
            if name_clean != EXPECTED_SKILL_NAME:
                _add_issue(issues, check, rel_label, f"Frontmatter name must be '{EXPECTED_SKILL_NAME}', got '{name_clean}'")
            if not (1 <= len(name_clean) <= 64) or not SKILL_NAME_RE.match(name_clean):
                _add_issue(issues, check, rel_label, f"Invalid kebab-case skill name: '{name_clean}'")

        desc = fm.get("description")
        if not isinstance(desc, str):
            _add_issue(issues, check, rel_label, "Missing or non-string 'description' in frontmatter")
        else:
            desc_clean = desc.strip()
            if len(desc_clean) < 50:
                _add_issue(issues, check, rel_label, f"Description too short ({len(desc_clean)} chars; min 50)")
            if len(desc_clean) > 1024:
                _add_issue(issues, check, rel_label, f"Description too long ({len(desc_clean)} chars; max 1024)")
            if "<" in desc_clean or ">" in desc_clean:
                _add_issue(issues, check, rel_label, "Description must not contain '<' or '>' (REQ-07)")

        if "compatibility" in fm:
            compat = fm["compatibility"]
            if not isinstance(compat, str):
                _add_issue(issues, check, rel_label, "Frontmatter 'compatibility' must be a string")
            elif len(compat.strip()) > 500:
                _add_issue(issues, check, rel_label, f"Compatibility too long ({len(compat.strip())} chars; max 500)")

    qv_status = "skipped"
    qv_path = repo_root / QUICK_VALIDATE_REL
    if qv_path.is_file() and not _is_reparse_or_symlink(qv_path):
        try:
            proc = subprocess.run(
                [sys.executable, str(qv_path), str(skill_dir)],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=_utf8_env(),
                timeout=short_timeout,
                shell=False,
            )
            if proc.returncode == 0:
                qv_status = "passed"
            else:
                qv_status = "failed"
                detail = _truncate_snippet((proc.stdout or "") + "\n" + (proc.stderr or ""))
                _add_issue(issues, check, QUICK_VALIDATE_REL.as_posix(), f"quick_validate.py failed: {detail}")
        except (OSError, subprocess.TimeoutExpired) as exc:
            qv_status = "failed"
            _add_issue(issues, check, QUICK_VALIDATE_REL.as_posix(), f"quick_validate.py error: {_truncate_snippet(str(exc))}")

    return {"passed": len(issues) == start_issues, "quick_validate": qv_status}


def _has_toc_with_anchor(text: str) -> bool:
    in_toc = False
    for _, line in _iter_unmasked_lines(text):
        if TOC_HEADING_RE.match(line):
            in_toc = True
            continue
        if in_toc:
            if HEADING_RE.match(line):
                return False
            if MD_ANCHOR_LINK_RE.search(line):
                return True
    return False


def _validate_safe_rel_target(raw: str) -> str | None:
    if not raw or "\x00" in raw:
        return "Empty or NUL-containing path"
    lowered = raw.lower()
    if lowered.startswith("file:") or lowered.startswith("//") or raw.startswith("\\\\") or raw.startswith("/"):
        return f"Absolute, UNC, or file:// path disallowed: {raw!r}"
    if WINDOWS_DRIVE_RE.match(raw):
        return f"Windows drive-qualified path disallowed: {raw!r}"
    if "\\" in raw:
        return f"Backslash path separator disallowed in Markdown link: {raw!r}"
    for part in raw.split("/"):
        if not part or part == ".":
            continue
        if ":" in part:
            return f"NTFS alternate data stream / colon disallowed: {raw!r}"
        if WINDOWS_RESERVED_RE.match(part):
            return f"Windows reserved device name disallowed: {raw!r}"
    return None


def _check_layout_and_budgets(
    skill_dir: Path,
    skill_root_resolved: Path,
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    check = "package_layout_and_budgets"
    start_issues = len(issues)
    files_checked = 0

    for rel_posix, max_lines in REQUIRED_FILES_AND_BUDGETS.items():
        target = skill_dir / Path(rel_posix)
        label = f"skills/reverse-learn/{rel_posix}"
        if not target.exists():
            _add_issue(issues, check, label, "Required file is missing")
            continue
        if _is_reparse_or_symlink(target) or not _is_within_root(target, skill_root_resolved):
            _add_issue(issues, check, label, "Required file is a symlink/reparse point or escapes skill directory")
            continue
        if not target.is_file():
            _add_issue(issues, check, label, "Required path is not a regular file")
            continue
        files_checked += 1

        if rel_posix.endswith(".md") and max_lines is not None:
            text = _read_utf8_no_bom(target, label, check, issues)
            if text is None:
                continue
            line_count = len(text.splitlines())
            if line_count > max_lines:
                _add_issue(issues, check, label, f"Line budget exceeded: {line_count} > {max_lines} lines")
            if rel_posix in TOC_REQUIRED_OVER_150 and line_count > 150 and not _has_toc_with_anchor(text):
                _add_issue(
                    issues,
                    check,
                    label,
                    f"File has {line_count} lines (> 150) and requires a '## Contents' TOC with (#anchor) links",
                )

    # Scan any additional entries for symlinks/reparse points and .md / .json UTF-8 hygiene
    try:
        extras = sorted(skill_dir.rglob("*"))
    except OSError as exc:
        _add_issue(issues, check, "skills/reverse-learn", f"Unable to scan skill directory: {_truncate_snippet(str(exc))}")
        extras = []
    for extra in extras:
        if "__pycache__" in extra.parts:
            continue
        rel = extra.relative_to(skill_dir).as_posix()
        if _is_reparse_or_symlink(extra):
            _add_issue(issues, check, f"skills/reverse-learn/{rel}", "Symlink/reparse point disallowed inside skill package")
            continue
        try:
            is_reg_file = extra.is_file()
        except OSError as exc:
            _add_issue(issues, check, f"skills/reverse-learn/{rel}", f"Unable to inspect path: {_truncate_snippet(str(exc))}")
            continue
        if not is_reg_file:
            continue
        if rel in REQUIRED_FILES_AND_BUDGETS:
            continue
        if extra.suffix.lower() in {".md", ".json"}:
            _read_utf8_no_bom(extra, f"skills/reverse-learn/{rel}", check, issues)

    return {"passed": len(issues) == start_issues, "files_checked": files_checked}


def _check_evals_schema(
    skill_dir: Path,
    skill_root_resolved: Path,
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    check = "evals_schema"
    start_issues = len(issues)
    evals_path = skill_dir / "evals" / "evals.json"
    label = "skills/reverse-learn/evals/evals.json"

    if not evals_path.exists() or _is_reparse_or_symlink(evals_path) or not _is_within_root(evals_path, skill_root_resolved):
        return {"passed": False, "eval_count": 0}

    text = _read_utf8_no_bom(evals_path, label, check, issues)
    if text is None:
        return {"passed": False, "eval_count": 0}

    try:
        data = _parse_strict_json(text)
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        _add_issue(issues, check, label, f"Invalid evals.json: {exc}")
        return {"passed": False, "eval_count": 0}

    if not isinstance(data, dict):
        _add_issue(issues, check, label, "Top-level evals.json value must be an object")
        return {"passed": False, "eval_count": 0}

    if data.get("skill_name") != EXPECTED_SKILL_NAME:
        _add_issue(
            issues,
            check,
            label,
            f"skill_name must be '{EXPECTED_SKILL_NAME}', got {data.get('skill_name')!r}",
        )

    evals_list = data.get("evals")
    if not isinstance(evals_list, list) or len(evals_list) == 0:
        _add_issue(issues, check, label, "'evals' must be a non-empty list")
        return {"passed": False, "eval_count": 0}

    seen_ids: set[int] = set()
    for idx, entry in enumerate(evals_list):
        if not isinstance(entry, dict):
            _add_issue(issues, check, label, f"evals[{idx}] must be an object")
            continue

        eval_id = entry.get("id")
        if isinstance(eval_id, bool) or not isinstance(eval_id, int):
            _add_issue(issues, check, label, f"evals[{idx}].id must be a strict integer")
        elif eval_id in seen_ids:
            _add_issue(issues, check, label, f"Duplicate eval id: {eval_id}")
        else:
            seen_ids.add(eval_id)

        for field_name in ("prompt", "expected_output"):
            val = entry.get(field_name)
            if not isinstance(val, str) or not val.strip():
                _add_issue(issues, check, label, f"evals[{idx}].{field_name} must be a non-empty string")

        files_val = entry.get("files")
        if files_val is not None:
            if not isinstance(files_val, list):
                _add_issue(issues, check, label, f"evals[{idx}].files must be a list")
            else:
                for fidx, rel_file in enumerate(files_val):
                    if not isinstance(rel_file, str):
                        _add_issue(issues, check, label, f"evals[{idx}].files[{fidx}] must be a string")
                        continue
                    err = _validate_safe_rel_target(rel_file)
                    if err:
                        _add_issue(issues, check, label, f"evals[{idx}].files[{fidx}]: {err}")
                        continue
                    candidate = skill_dir / Path(rel_file)
                    if _is_reparse_or_symlink(candidate) or not _is_within_root(candidate, skill_root_resolved) or not candidate.is_file():
                        _add_issue(
                            issues,
                            check,
                            label,
                            f"evals[{idx}].files[{fidx}] missing or escapes skill dir: {rel_file!r}",
                        )

        expectations = entry.get("expectations")
        if not isinstance(expectations, list) or len(expectations) == 0:
            _add_issue(issues, check, label, f"evals[{idx}].expectations must be a non-empty list")
        else:
            for eidx, exp in enumerate(expectations):
                if not isinstance(exp, str) or not exp.strip():
                    _add_issue(
                        issues,
                        check,
                        label,
                        f"evals[{idx}].expectations[{eidx}] must be a non-empty string",
                    )

    return {"passed": len(issues) == start_issues, "eval_count": len(evals_list)}


def _gfm_slug(heading_text: str) -> str:
    s = heading_text.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s", "-", s)
    return s


def _iter_unmasked_lines(text: str) -> list[tuple[int, str]]:
    """Return (1-based line_no, line) excluding CommonMark fenced code blocks."""
    out: list[tuple[int, str]] = []
    fence_char = ""
    fence_len = 0
    for line_no, line in enumerate(text.splitlines(), start=1):
        if fence_char:
            close_re = re.compile(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$")
            if close_re.match(line):
                fence_char = ""
                fence_len = 0
            continue
        m = FENCE_OPEN_RE.match(line)
        if m:
            marker = m.group(2)
            info = m.group(3)
            # Backtick info strings cannot contain backticks (CommonMark)
            if marker[0] == "~" or "`" not in info:
                fence_char = marker[0]
                fence_len = len(marker)
                continue
        out.append((line_no, line))
    return out


def _mask_inline_code_spans(line: str) -> str:
    """Replace CommonMark inline backtick code spans with spaces in linear time.

    Per CommonMark 6.1, backslashes do NOT escape closing backticks inside code spans.
    An escaped backtick outside a code span is skipped as literal text.
    """
    n = len(line)
    # Index all backtick runs (pos, length, escaped_prefix)
    runs: list[tuple[int, int, bool]] = []
    i = 0
    while i < n:
        if line[i] == "`":
            # Count preceding consecutive backslashes
            bs = 0
            k = i - 1
            while k >= 0 and line[k] == "\\":
                bs += 1
                k -= 1
            j = i
            while j < n and line[j] == "`":
                j += 1
            runs.append((i, j - i, (bs % 2) == 1))
            i = j
            continue
        i += 1
    if len(runs) < 2:
        return line

    by_len: dict[int, list[int]] = {}
    for pos, length, _ in runs:
        by_len.setdefault(length, []).append(pos)

    chars = list(line)
    idx_in_len: dict[int, int] = {length: 0 for length in by_len}
    ri = 0
    while ri < len(runs):
        pos, length, escaped_open = runs[ri]
        if escaped_open:
            # Cannot open a code span, but advance to next run (single escaped backtick only)
            if length == 1:
                ri += 1
                continue
            # Odd backslash before >=2 backticks escapes only the first backtick
            pos += 1
            length -= 1
            if length not in by_len:
                ri += 1
                continue
        positions = by_len[length]
        cur = idx_in_len[length]
        while cur < len(positions) and positions[cur] <= pos:
            cur += 1
        if cur < len(positions):
            close_pos = positions[cur]
            for k in range(pos, close_pos + length):
                chars[k] = " "
            idx_in_len[length] = cur + 1
            while ri < len(runs) and runs[ri][0] <= close_pos:
                ri += 1
            continue
        idx_in_len[length] = cur
        ri += 1
    return "".join(chars)


def _extract_heading_slugs(text: str) -> set[str]:
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for _, line in _iter_unmasked_lines(text):
        m = HEADING_RE.match(line)
        if m:
            base = _gfm_slug(m.group(1))
            n = counts.get(base, 0)
            counts[base] = n + 1
            slugs.add(base if n == 0 else f"{base}-{n}")
    return slugs


def _extract_markdown_link_targets(line: str) -> list[str]:
    masked = _mask_inline_code_spans(line)
    targets: list[str] = []
    pos = 0
    n = len(masked)
    while pos < n:
        marker = masked.find("](", pos)
        if marker == -1:
            break
        start = marker + 2
        if start >= n:
            break
        if masked[start] == "<":
            end = masked.find(">", start + 1)
            if end == -1:
                pos = start
                continue
            dest = masked[start + 1 : end].strip()
            close_paren = masked.find(")", end + 1)
            pos = close_paren + 1 if close_paren != -1 else end + 1
            if dest:
                targets.append(dest)
            continue

        # Balanced-parentheses scan up to whitespace or closing ')'
        depth = 0
        i = start
        while i < n:
            ch = masked[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            elif ch.isspace() and depth == 0:
                break
            i += 1
        dest = masked[start:i].strip()
        if dest:
            targets.append(dest)
        pos = i + 1
    return targets


def _check_markdown_links(
    skill_dir: Path,
    skill_root_resolved: Path,
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    check = "markdown_links"
    start_issues = len(issues)
    links_checked = 0
    slug_cache: dict[Path, set[str]] = {}

    def _get_slugs(md_path: Path) -> set[str]:
        if md_path not in slug_cache:
            try:
                slug_cache[md_path] = _extract_heading_slugs(md_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                slug_cache[md_path] = set()
        return slug_cache[md_path]

    try:
        md_files = sorted(
            p for p in skill_dir.rglob("*.md") if "__pycache__" not in p.parts and p.is_file() and not _is_reparse_or_symlink(p)
        )
    except OSError as exc:
        _add_issue(issues, check, "skills/reverse-learn", f"Unable to scan markdown files: {_truncate_snippet(str(exc))}")
        return {"passed": False, "links_checked": 0}
    for md_path in md_files:
        rel_label = f"skills/reverse-learn/{md_path.relative_to(skill_dir).as_posix()}"
        try:
            text = md_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        for line_no, raw_line in _iter_unmasked_lines(text):
            for dest in _extract_markdown_link_targets(raw_line):
                lowered = dest.lower()
                if lowered.startswith(("http://", "https://", "mailto:")):
                    continue
                links_checked += 1

                if dest.startswith("#"):
                    anchor = dest[1:].strip()
                    if not anchor or anchor.lower() not in _get_slugs(md_path):
                        _add_issue(issues, check, f"{rel_label}:{line_no}", f"Broken intra-file anchor: {dest!r}")
                    continue

                if "#" in dest:
                    path_part, anchor = dest.split("#", 1)
                else:
                    path_part, anchor = dest, ""

                err = _validate_safe_rel_target(path_part)
                if err:
                    _add_issue(issues, check, f"{rel_label}:{line_no}", err)
                    continue

                candidate = md_path.parent / Path(path_part)
                if _is_reparse_or_symlink(candidate):
                    _add_issue(issues, check, f"{rel_label}:{line_no}", f"Link target is a symlink/reparse point: {dest!r}")
                    continue
                try:
                    resolved = candidate.resolve(strict=False)
                except (OSError, RuntimeError) as exc:
                    _add_issue(issues, check, f"{rel_label}:{line_no}", f"Unable to resolve link target {dest!r}: {_truncate_snippet(str(exc))}")
                    continue
                if not resolved.is_relative_to(skill_root_resolved):
                    _add_issue(issues, check, f"{rel_label}:{line_no}", f"Link escapes skill directory: {dest!r}")
                    continue
                if not resolved.exists():
                    _add_issue(issues, check, f"{rel_label}:{line_no}", f"Link target does not exist: {dest!r}")
                    continue
                if not resolved.is_file():
                    _add_issue(issues, check, f"{rel_label}:{line_no}", f"Link target is not a regular file: {dest!r}")
                    continue
                if anchor and not re.match(r"^L\d+(-L\d+)?$", anchor) and resolved.suffix.lower() == ".md":
                    if anchor.lower() not in _get_slugs(resolved):
                        _add_issue(issues, check, f"{rel_label}:{line_no}", f"Broken anchor in target {dest!r}")

    return {"passed": len(issues) == start_issues, "links_checked": links_checked}


def _check_compileall(
    repo_root: Path,
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    check = "compileall"
    dirs = [name for name in ("skills", "tools", "tests") if (repo_root / name).is_dir()]
    if not dirs:
        return {"passed": True, "dirs": []}
    passed = True
    for name in dirs:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                ok = compileall.compile_dir(str(repo_root / name), quiet=1, maxlevels=10)
        except OSError as exc:
            passed = False
            _add_issue(issues, check, "compileall", f"compileall execution failed for '{name}': {_truncate_snippet(str(exc))}")
            continue
        if not ok:
            passed = False
            detail = _truncate_snippet(buf.getvalue())
            _add_issue(issues, check, "compileall", f"Syntax/compileall check failed for '{name}': {detail}")
    return {"passed": passed, "dirs": dirs}


def _run_unittest_module(
    repo_root: Path,
    pattern: str,
    env: dict[str, str],
    timeout: int,
) -> tuple[str, int, str]:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", pattern, "-v"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
            shell=False,
        )
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return pattern, proc.returncode, combined
    except (OSError, subprocess.TimeoutExpired) as exc:
        return pattern, 1, str(exc)


def _check_unittest(
    repo_root: Path,
    *,
    fast: bool,
    lint_only: bool,
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    check = "unittest"
    if lint_only:
        return {"passed": True, "skipped": True, "fast": False, "modules_run": 0}

    tests_dir = repo_root / "tests"
    if not tests_dir.is_dir():
        _add_issue(issues, check, "tests", "tests/ directory is missing")
        return {"passed": False, "skipped": False, "fast": fast, "modules_run": 0}

    child_env = _utf8_env()
    if fast:
        child_env["RL_FAST_CHECK"] = "1"
    else:
        child_env.pop("RL_FAST_CHECK", None)

    try:
        top_level_files = sorted(
            p for p in tests_dir.iterdir() if p.is_file() and p.name.startswith("test_") and p.name.endswith(".py")
        )
        has_nested_tests = any(
            p.is_file() and p.parent != tests_dir and p.name.startswith("test_") and p.name.endswith(".py")
            for p in tests_dir.rglob("test_*.py")
            if "__pycache__" not in p.parts
        )
    except OSError as exc:
        _add_issue(issues, check, "tests", f"Unable to scan tests/ directory: {_truncate_snippet(str(exc))}")
        return {"passed": False, "skipped": False, "fast": fast, "modules_run": 0}

    if not top_level_files and not has_nested_tests:
        _add_issue(issues, check, "tests", "No test_*.py modules found under tests/.")
        return {"passed": False, "skipped": False, "fast": fast, "modules_run": 0}

    zero_tests_re = re.compile(r"(?m)^Ran 0 tests\b")

    if len(top_level_files) > 1 and not has_nested_tests:
        results: dict[str, tuple[int, str]] = {}
        if fast:
            max_workers = min(4, len(top_level_files))
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
                futs = {
                    pool.submit(_run_unittest_module, repo_root, tf.name, child_env, SUBPROCESS_TIMEOUT_FAST_MODULE): tf.name
                    for tf in top_level_files
                }
                for fut in concurrent.futures.as_completed(futs):
                    name, rc, output = fut.result()
                    results[name] = (rc, output)
        else:
            other_files = [tf for tf in top_level_files if tf.name not in BENCHMARK_TEST_MODULES]
            benchmark_files = [tf for tf in top_level_files if tf.name in BENCHMARK_TEST_MODULES]
            if other_files:
                max_workers = min(4, len(other_files))
                with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
                    futs = {
                        pool.submit(_run_unittest_module, repo_root, tf.name, child_env, SUBPROCESS_TIMEOUT_FULL): tf.name
                        for tf in other_files
                    }
                    for fut in concurrent.futures.as_completed(futs):
                        name, rc, output = fut.result()
                        results[name] = (rc, output)
            for bf in benchmark_files:
                name, rc, output = _run_unittest_module(repo_root, bf.name, child_env, SUBPROCESS_TIMEOUT_FULL)
                results[name] = (rc, output)

        failed = False
        for tf in top_level_files:
            rc, output = results[tf.name]
            if rc != 0:
                failed = True
                _add_issue(issues, check, f"tests/{tf.name}", f"unittest failed (rc={rc}): {_truncate_snippet(output)}")
            elif zero_tests_re.search(output):
                failed = True
                _add_issue(issues, check, f"tests/{tf.name}", "unittest discovered 0 tests.")
        return {"passed": not failed, "skipped": False, "fast": fast, "modules_run": len(top_level_files)}

    _, rc, output = _run_unittest_module(
        repo_root,
        "test_*.py",
        child_env,
        SUBPROCESS_TIMEOUT_FAST_MODULE if fast else SUBPROCESS_TIMEOUT_FULL,
    )
    modules_count = len(top_level_files) if top_level_files else 1
    if rc != 0:
        _add_issue(issues, check, "tests", f"unittest discover failed (rc={rc}): {_truncate_snippet(output)}")
        return {"passed": False, "skipped": False, "fast": fast, "modules_run": modules_count}
    if zero_tests_re.search(output):
        _add_issue(issues, check, "tests", "unittest discover ran 0 tests.")
        return {"passed": False, "skipped": False, "fast": fast, "modules_run": modules_count}

    return {"passed": True, "skipped": False, "fast": fast, "modules_run": modules_count}


def run_checks(repo_root: Path, *, fast: bool = False, lint_only: bool = False) -> tuple[int, dict[str, Any]]:
    mode = "lint-only" if lint_only else ("fast" if fast else "full")
    short_timeout = SUBPROCESS_TIMEOUT_SHORT_FAST if fast else SUBPROCESS_TIMEOUT_SHORT
    try:
        root = repo_root.resolve()
    except (OSError, RuntimeError) as exc:
        return 3, {
            "ok": False,
            "command": "check",
            "error": {
                "code": "ERR_IO_FAILED",
                "message": _truncate_snippet(
                    f"Unable to resolve repository root: {exc}. Verify the working directory and retry."
                ),
                "details": {},
            },
        }
    skills_parent = root / "skills"
    skill_dir = root / SKILL_REL_DIR
    issues: list[dict[str, str]] = []

    if (
        _is_reparse_or_symlink(skills_parent)
        or _is_reparse_or_symlink(skill_dir)
        or not skill_dir.is_dir()
        or not _is_within_root(skill_dir, root)
    ):
        _add_issue(issues, "package_layout_and_budgets", SKILL_REL_DIR.as_posix(), "Skill directory missing, symlinked, or escapes repo root")
        checks: dict[str, Any] = {
            "frontmatter": {"passed": False, "quick_validate": "skipped"},
            "package_layout_and_budgets": {"passed": False, "files_checked": 0},
            "evals_schema": {"passed": False, "eval_count": 0},
            "markdown_links": {"passed": False, "links_checked": 0},
            "compileall": _check_compileall(root, issues),
            "unittest": _check_unittest(root, fast=fast, lint_only=lint_only, issues=issues),
        }
    else:
        skill_root_resolved = skill_dir.resolve()
        checks = {
            "frontmatter": _check_frontmatter(root, skill_dir, skill_root_resolved, issues, short_timeout=short_timeout),
            "package_layout_and_budgets": _check_layout_and_budgets(skill_dir, skill_root_resolved, issues),
            "evals_schema": _check_evals_schema(skill_dir, skill_root_resolved, issues),
            "markdown_links": _check_markdown_links(skill_dir, skill_root_resolved, issues),
            "compileall": _check_compileall(root, issues),
            "unittest": _check_unittest(root, fast=fast, lint_only=lint_only, issues=issues),
        }

    all_passed = not issues and all(bool(entry.get("passed")) for entry in checks.values())
    if all_passed:
        return 0, {
            "ok": True,
            "command": "check",
            "data": {
                "mode": mode,
                "checks": checks,
            },
        }
    return 1, {
        "ok": False,
        "command": "check",
        "error": {
            "code": "ERR_CHECK_FAILED",
            "message": (
                f"Quality gate failed with {len(issues)} issue(s) in {mode} mode. "
                "Fix the items in error.details.issues and re-run 'python tools/check.py'."
            ),
            "details": {
                "mode": mode,
                "checks": checks,
                "issues": issues,
            },
        },
    }


def main(argv: list[str] | None = None, repo_root: Path | None = None) -> int:
    _configure_stdio_utf8()
    parser = _CheckArgumentParser(
        prog="check.py",
        description="Canonical quality gate for reverse-learn.",
        epilog="Exit codes: 0=all checks passed, 1=quality gate failed, 2=invalid CLI arguments, 3=IO/runtime error.",
    )
    parser.add_argument("--fast", action="store_true", help="Run fast checks with RL_FAST_CHECK=1 and concurrent test modules.")
    parser.add_argument("--lint-only", action="store_true", help="Run static/lint/compile checks only (skip unittest).")

    try:
        args = parser.parse_args(argv)
    except _CLIUsageError as exc:
        envelope = {
            "ok": False,
            "command": "check",
            "error": {
                "code": "ERR_INVALID_ARGS",
                "message": _truncate_snippet(f"{exc}. Run 'python tools/check.py --help' for valid options."),
                "details": {},
            },
        }
        sys.stdout.write(json.dumps(envelope, indent=2) + "\n")
        return 2

    try:
        target_root = Path(__file__).resolve().parents[1] if repo_root is None else repo_root
        rc, envelope = run_checks(target_root, fast=bool(args.fast), lint_only=bool(args.lint_only))
    except (OSError, RuntimeError) as exc:
        rc = 3
        envelope = {
            "ok": False,
            "command": "check",
            "error": {
                "code": "ERR_IO_FAILED",
                "message": _truncate_snippet(
                    f"Unexpected filesystem or runtime error: {exc}. Verify paths/permissions and retry."
                ),
                "details": {},
            },
        }
    sys.stdout.write(json.dumps(envelope, indent=2) + "\n")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
