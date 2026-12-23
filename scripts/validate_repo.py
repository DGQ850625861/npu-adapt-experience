#!/usr/bin/env python3
"""Validate the AI-facing NPU adaptation experience repository (stdlib only)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

STACK_KEYS = ("npu", "os", "python", "cann", "driver", "torch", "torch_npu", "framework")
CATEGORIES = {"launcher", "data", "collective", "operator", "dtype", "numerics", "evaluation", "performance", "environment"}
KINDS = {"fix", "optimization"}
STATUSES = {"draft", "reproduced", "verified", "deprecated"}
STAGES = ("training", "inference")
SIDES = ("cpu-side", "npu-side")
SECTIONS = ["Context", "Analysis", "Change", "Verification", "Limits"]
FIELDS = {"type", "kind", "id", "title", "summary", "model", "version", "target", "stage", "side", "category", "status", "tags", "updated"} | {"stack_" + key for key in STACK_KEYS}
MODEL_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TARGET_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OFFICIAL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
CUSTOM_RE = re.compile(r"^(?P<base>unversioned|[a-z0-9][a-z0-9._-]*)\+custom\.(?P<variant>[a-z0-9][a-z0-9._-]*?)\.r(?P<revision>[1-9][0-9]*)$")
REQUIRED_ROOT_FILES = ("README.md", "LICENSE", "NOTICE", "TAXONOMY.md", "CONTRIBUTING.md", "docs/COMMIT_CONVENTIONS.md", "docs/MERGE_POLICY.md", ".github/workflows/validate.yml", ".github/workflows/policy.yml", "scripts/validate_repo.py", "scripts/check_pr_issue_link.py", "tests/test_validate_repo.py")
SECRET_PATTERNS = (("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")), ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")), ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{32,}\b")), ("private key", re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----")))
PRIVATE_INFO_PATTERNS = (
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("RFC1918 private IPv4", re.compile(r"\b(?:10\.[0-9]{1,3}\.|192\.168\.|172\.(?:1[6-9]|2[0-9]|3[01])\.)[0-9]{1,3}\.[0-9]{1,3}\b")),
    ("SSH Git remote", re.compile(r"\b(?:ssh://git@|git@)[A-Za-z0-9.-]+(?::|/)")),
    ("internal URL", re.compile(r"https?://[^\s)]+\.(?:internal|corp|intranet|intra)\b", re.IGNORECASE)),
    ("personal home path", re.compile(r"(?:/(?:home|Users)/|(?i:[A-Z]:\\Users\\))[A-Za-z0-9._-]+[/\\]")),
    ("credential-like assignment", re.compile(r"(?i)\b(?:password|passwd|api[_-]?key|access[_-]?token|secret)\s*[:=]\s*[\"']?[A-Za-z0-9_./+=-]{8,}")),
)


class FrontMatterError(ValueError):
    pass


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        inner = value[1:-1]
        return inner.replace('\\"', '"').replace("\\\\", "\\") if value[0] == '"' else inner.replace("''", "'")
    return value


def split_frontmatter(text: str) -> tuple[str | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "\n".join(lines[1:i]), "\n".join(lines[i + 1 :])
    raise FrontMatterError("opening '---' has no closing '---'")


def parse_frontmatter(text: str) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        if not raw.strip():
            i += 1
            continue
        if raw[:1].isspace():
            raise FrontMatterError(f"unexpected indentation: {raw!r}")
        m = re.match(r"^([A-Za-z0-9_.-]+):(?:\s*(.*))?$", raw)
        if not m:
            raise FrontMatterError(f"cannot parse line: {raw!r}")
        key, val = m.group(1), (m.group(2) or "").strip()
        if val:
            if val.startswith("["):
                if not val.endswith("]"):
                    raise FrontMatterError(f"unterminated inline list for {key}")
                inner = val[1:-1].strip()
                fields[key] = [] if not inner else [_unquote(x) for x in inner.split(",")]
            else:
                fields[key] = _unquote(val)
            i += 1
            continue
        indent_start = i + 1
        j = indent_start
        while j < len(lines) and (not lines[j].strip() or lines[j][:1].isspace()):
            j += 1
        block = [x for x in lines[indent_start:j] if x.strip()]
        if block and re.match(r"^\s+-\s+", block[0]):
            fields[key] = [_unquote(re.sub(r"^\s+-\s+", "", x)) for x in block]
        elif block and re.match(r"^\s+[A-Za-z0-9_.-]+:", block[0]):
            mapping: dict[str, str] = {}
            for x in block:
                mm = re.match(r"^\s+([A-Za-z0-9_.-]+):\s*(.*)$", x)
                if not mm:
                    raise FrontMatterError(f"cannot parse mapping item: {x!r}")
                mapping[mm.group(1)] = _unquote(mm.group(2))
            fields[key] = mapping
        else:
            fields[key] = ""
        i = j
    return fields


def read_concept(path: Path) -> tuple[dict[str, Any] | None, str | None, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, f"cannot read UTF-8: {exc}", ""
    try:
        fm, body = split_frontmatter(text)
        return (None, "missing YAML front matter", body) if fm is None else (parse_frontmatter(fm), None, body)
    except FrontMatterError as exc:
        return None, str(exc), ""


def meaningful(v: Any) -> bool:
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, list):
        return bool(v) and all(isinstance(x, str) and x.strip() for x in v)
    return False


def safe_rel(v: Any) -> str | None:
    if not isinstance(v, str) or not v or "\\" in v:
        return None
    p = Path(v)
    return None if p.is_absolute() or ".." in p.parts else p.as_posix()


def display(p: Path, root: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


HIDDEN_LINK_PATTERNS = (
    ("Markdown link/image", re.compile(r"!?\[[^\]\n]*\]\([^)\n]*\)")),
    ("reference-style link definition", re.compile(r"^\s{0,3}\[[^\]\n]+\]:\s*\S+")),
    ("reference-style link use", re.compile(r"!?\[[^\]\n]+\]\[[^\]\n]*\]")),
    ("angle-bracket autolink", re.compile(r"<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^<>\s]+>")),
    ("raw HTML link/embed tag", re.compile(r"(?i)<\s*/?\s*(?:a|img|iframe|object|embed|form|link|meta|base|svg|video|audio|source|script)\b[^>]*>")),
)
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1")
_INLINE_OPEN_RE = re.compile(r"!?\[[^\]\n]*\]\(")
_REF_DEF_RE = re.compile(r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*(.*)$")
_SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "#")
_TITLE_OPENERS = "\"'("


def _strip_code_spans(line: str) -> str:
    return _CODE_SPAN_RE.sub("", line)


def _code_span_end(line: str, index: int) -> int | None:
    if index >= len(line) or line[index] != "`":
        return None
    match = _CODE_SPAN_RE.match(line, index)
    return None if match is None else match.end()


def _strip_html_comments(line: str, in_comment: bool) -> tuple[str, bool]:
    """Drop <!-- ... --> regions. Code spans stay literal unless a comment is already open."""
    parts: list[str] = []
    index = 0
    length = len(line)
    while index < length:
        if in_comment:
            end = line.find("-->", index)
            if end == -1:
                return "".join(parts), True
            in_comment = False
            index = end + 3
            continue
        span_end = _code_span_end(line, index)
        if span_end is not None:
            parts.append(line[index:span_end])
            index = span_end
            continue
        if line.startswith("<!--", index):
            in_comment = True
            index += 4
            continue
        parts.append(line[index])
        index += 1
    return "".join(parts), in_comment


def iter_visible_markdown(
    text: str,
    *,
    hide_html_comments: bool = True,
    strip_code_spans: bool = True,
) -> Iterator[str]:
    """Yield prose lines outside fenced code blocks.

    Opening and closing fences must use the same character. A closer counts only
    when its marker startswith the opener, so it is at least as long. HTML
    comments may span lines; text on the same line before and after a comment is
    kept. Inline code spans are removed when strip_code_spans is set.
    """
    fence: str | None = None
    in_comment = False
    for line in text.splitlines():
        if not in_comment:
            marker_match = _FENCE_RE.match(line)
            if marker_match:
                marker = marker_match.group(1)
                if fence is None:
                    fence = marker[0] * len(marker)
                elif marker.startswith(fence):
                    fence = None
                continue
            if fence is not None:
                continue
        if hide_html_comments:
            line, in_comment = _strip_html_comments(line, in_comment)
        if strip_code_spans:
            line = _strip_code_spans(line)
        if line:
            yield line


def check_hidden_links(body: str) -> list[str]:
    """Reject rendered link/image syntax in experience prose; code examples are ignored."""
    problems: list[str] = []
    for prose in iter_visible_markdown(body, hide_html_comments=False):
        for description, pattern in HIDDEN_LINK_PATTERNS:
            if pattern.search(prose):
                problems.append(f"hidden hyperlink is forbidden in Experience body: {description}")
    return problems


def check_experience(path: Path, root: Path, version_dir: Path, target: str, stage: str, side: str) -> list[str]:
    errs: list[str] = []
    label = display(path, root)
    fields, error, body = read_concept(path)
    if error or fields is None:
        return [f"{label}: invalid front matter: {error}"]
    missing = sorted(FIELDS - set(fields))
    extra = sorted(set(fields) - FIELDS)
    if missing:
        errs.append(f"{label}: missing fields {missing}")
    if extra:
        errs.append(f"{label}: unknown fields {extra} (fixed template forbids extras)")
    for k in ("type", "kind", "id", "title", "summary", "model", "version", "target", "stage", "side", "category", "status", "updated"):
        if k in fields and not meaningful(fields[k]):
            errs.append(f"{label}: field '{k}' must be non-empty")
    expected_id = path.relative_to(root / "models").with_suffix("").as_posix()
    if fields.get("type") != "Experience":
        errs.append(f"{label}: type must be 'Experience'")
    if fields.get("kind") not in KINDS:
        errs.append(f"{label}: kind must be one of {sorted(KINDS)}")
    if fields.get("id") != expected_id:
        errs.append(f"{label}: id must equal '{expected_id}'")
    if fields.get("model") != version_dir.parent.name:
        errs.append(f"{label}: model must match directory")
    if fields.get("version") != version_dir.name:
        errs.append(f"{label}: version must match directory")
    if fields.get("target") != target or fields.get("stage") != stage or fields.get("side") != side:
        errs.append(f"{label}: target/stage/side must match directory")
    if fields.get("category") not in CATEGORIES:
        errs.append(f"{label}: category must be one of {sorted(CATEGORIES)}")
    if fields.get("status") not in STATUSES:
        errs.append(f"{label}: status must be one of {sorted(STATUSES)}")
    if not meaningful(fields.get("tags")):
        errs.append(f"{label}: tags must be a non-empty list of strings")
    for key in STACK_KEYS:
        if not meaningful(fields.get("stack_" + key)):
            errs.append(f"{label}: stack_{key} must be non-empty (use 'unknown')")
    updated = fields.get("updated")
    if not isinstance(updated, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", updated):
        errs.append(f"{label}: updated must be YYYY-MM-DD")
    else:
        try:
            date.fromisoformat(updated)
        except ValueError:
            errs.append(f"{label}: updated is not a real date")
    headings: list[str] = []
    for line in iter_visible_markdown(body, strip_code_spans=False):
        if line.startswith("## "):
            headings.append(line[3:].strip())
    if headings != SECTIONS:
        errs.append(f"{label}: headings must be exactly {SECTIONS} in order; got {headings}")
    if len(body.splitlines()) > 160:
        errs.append(f"{label}: body exceeds 160 lines; split or shorten the experience")
    for problem in check_hidden_links(body):
        errs.append(f"{label}: {problem}")
    return errs


def _skip_ws(text: str, index: int) -> int:
    while index < len(text) and text[index] in " \t":
        index += 1
    return index


def _parse_angle_dest(text: str, index: int) -> tuple[str, int] | None:
    chars: list[str] = []
    cursor = index + 1
    while cursor < len(text):
        char = text[cursor]
        if char == "\\" and cursor + 1 < len(text):
            chars.append("\\")
            chars.append(text[cursor + 1])
            cursor += 2
            continue
        if char == ">":
            return "".join(chars), cursor + 1
        if char == "<":
            return None
        chars.append(char)
        cursor += 1
    return None


def _parse_bare_dest(text: str, index: int) -> tuple[str, int] | None:
    """CommonMark bare destination: no spaces, parentheses only when balanced or escaped."""
    chars: list[str] = []
    depth = 0
    cursor = index
    while cursor < len(text):
        char = text[cursor]
        if char in " \t" or ord(char) < 32:
            break
        if char == "\\" and cursor + 1 < len(text):
            chars.append("\\")
            chars.append(text[cursor + 1])
            cursor += 2
            continue
        if char == "(":
            depth += 1
            chars.append(char)
        elif char == ")":
            if depth == 0:
                break
            depth -= 1
            chars.append(char)
        else:
            chars.append(char)
        cursor += 1
    if not chars or depth != 0:
        return None
    return "".join(chars), cursor


def _parse_destination(text: str, index: int) -> tuple[str, int] | None:
    index = _skip_ws(text, index)
    if index >= len(text):
        return None
    if text[index] == "<":
        return _parse_angle_dest(text, index)
    if text[index] == ")":
        return "", index
    return _parse_bare_dest(text, index)


def _parse_title(text: str, index: int) -> int | None:
    closer = ")" if text[index] == "(" else text[index]
    cursor = index + 1
    while cursor < len(text):
        if text[cursor] == "\\" and cursor + 1 < len(text):
            cursor += 2
            continue
        if text[cursor] == closer:
            return cursor + 1
        cursor += 1
    return None


def _read_dest_and_title(text: str, index: int) -> tuple[str, int] | None:
    """Parse a destination plus an optional quoted or parenthesized title."""
    parsed = _parse_destination(text, index)
    if parsed is None:
        return None
    dest, cursor = parsed
    after_ws = _skip_ws(text, cursor)
    if after_ws < len(text) and text[after_ws] in _TITLE_OPENERS and after_ws > cursor:
        title_end = _parse_title(text, after_ws)
        if title_end is None:
            return None
        return dest, title_end
    return dest, after_ws


def _parse_inline_link(text: str, index: int) -> tuple[str, int] | None:
    parsed = _read_dest_and_title(text, index)
    if parsed is None:
        return None
    dest, cursor = parsed
    cursor = _skip_ws(text, cursor)
    if cursor >= len(text) or text[cursor] != ")":
        return None
    return dest, cursor + 1


def _inline_destinations(line: str) -> list[str]:
    destinations: list[str] = []
    pos = 0
    while True:
        match = _INLINE_OPEN_RE.search(line, pos)
        if match is None:
            return destinations
        parsed = _parse_inline_link(line, match.end())
        if parsed is None:
            pos = match.end()
            continue
        dest, end = parsed
        destinations.append(dest)
        pos = end


def _reference_destination(line: str) -> str | None:
    """Return a reference definition's destination, or None when the line is not one.

    The label may use any case (CommonMark compares labels case-insensitively).
    At most three leading spaces are allowed. A colon in ordinary prose does not
    match: after the label there must be a real destination and an optional title.
    """
    match = _REF_DEF_RE.match(line)
    if match is None:
        return None
    label = match.group(1)
    if "[" in label or len(label) > 999 or not " ".join(label.split()).casefold():
        return None
    parsed = _read_dest_and_title(match.group(2), 0)
    if parsed is None:
        return None
    dest, cursor = parsed
    if _skip_ws(match.group(2), cursor) != len(match.group(2)):
        return None
    return dest


def _local_link_problem(source: Path, root: Path, raw_dest: str) -> str | None:
    if raw_dest.startswith(_SKIP_LINK_PREFIXES):
        return None
    dest = unquote(raw_dest.split("#", 1)[0].split("?", 1)[0])
    if not dest:
        return None
    if source.is_relative_to(root / "models") and dest.startswith("/"):
        candidate = root / "models" / dest.lstrip("/")
    else:
        candidate = source.parent / dest
    if candidate.exists():
        return None
    return f"{display(source, root)}: broken local link '{raw_dest}'"


def check_links(root: Path) -> list[str]:
    errors: list[str] = []
    skip = {".git", "__pycache__", ".venv", "node_modules"}
    for source in sorted(root.rglob("*.md")):
        if any(part in skip for part in source.parts):
            continue
        for line in iter_visible_markdown(source.read_text(encoding="utf-8")):
            for raw in _inline_destinations(line):
                problem = _local_link_problem(source, root, raw)
                if problem:
                    errors.append(problem)
            raw = _reference_destination(line)
            if raw is None:
                continue
            problem = _local_link_problem(source, root, raw)
            if problem:
                errors.append(problem)
    return errors


def check_okf(root: Path) -> list[str]:
    errs: list[str] = []
    models = root / "models"
    for p in sorted(models.rglob("*.md")):
        label = display(p, root)
        try:
            text = p.read_text(encoding="utf-8")
            fm, body = split_frontmatter(text)
        except (OSError, UnicodeError, FrontMatterError) as exc:
            errs.append(f"{label}: {exc}")
            continue
        if p.name == "index.md":
            if p.parent == models:
                fields = parse_frontmatter(fm) if fm is not None else {}
                if fields.get("okf_version") != "0.1" or set(fields) - {"okf_version"}:
                    errs.append(f"{label}: root index.md must only declare okf_version: 0.1")
            elif fm is not None:
                errs.append(f"{label}: non-root index.md must not have front matter")
            if not body.strip():
                errs.append(f"{label}: index.md body is empty")
        elif p.name == "log.md":
            if fm is not None:
                errs.append(f"{label}: log.md must not have front matter")
            dates = [m.group(1).strip() for line in text.splitlines() if (m := re.match(r"^##\s+(.*)$", line))]
            if any(not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in dates):
                errs.append(f"{label}: log date heading is not YYYY-MM-DD")
            elif dates != sorted(dates, reverse=True):
                errs.append(f"{label}: log date sections must be newest-first")
        else:
            fields = parse_frontmatter(fm) if fm is not None else {}
            if not meaningful(fields.get("type")):
                errs.append(f"{label}: OKF concept needs a non-empty type")
    return errs


def check_public_boundary(root: Path) -> list[str]:
    errs: list[str] = []
    skip = {".git", "__pycache__", ".venv", "node_modules"}
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            path = Path(current) / name
            rel = display(path, root)
            if name in {".env"} or name.startswith((".env.", "id_rsa", "id_ed25519")) or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}:
                errs.append(f"{rel}: forbidden credential filename")
                continue
            try:
                if path.stat().st_size <= 2_000_000:
                    text = path.read_bytes().decode("utf-8", errors="ignore")
                else:
                    continue
            except OSError:
                continue
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(text):
                    errs.append(f"{rel}: high-confidence secret marker ({label})")
            for label, pattern in PRIVATE_INFO_PATTERNS:
                if pattern.search(text):
                    errs.append(f"{rel}: prohibited public-boundary marker ({label})")
    return errs


def validate_repo(root: str | os.PathLike[str]) -> list[str]:
    root_path = Path(root).resolve()
    errs: list[str] = []
    for rel in REQUIRED_ROOT_FILES:
        p = root_path / rel
        if not p.is_file() or p.stat().st_size == 0:
            errs.append(f"{rel}: required file missing or empty")
    models = root_path / "models"
    if not models.is_dir():
        return errs + ["models/: missing OKF bundle root"]
    for name in ("index.md", "log.md"):
        if not (models / name).is_file():
            errs.append(f"models/{name}: missing")
    allowed_root = {"index.md", "log.md"}
    for p in models.iterdir():
        if p.is_file() and p.name not in allowed_root:
            errs.append(f"{display(p, root_path)}: unexpected file at bundle root")
    model_dirs = sorted(p for p in models.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
    if not model_dirs:
        errs.append("models/: no model directories")
    for model_dir in model_dirs:
        if not MODEL_RE.fullmatch(model_dir.name):
            errs.append(f"{display(model_dir, root_path)}: invalid model slug")
        if not (model_dir / "index.md").is_file():
            errs.append(f"{display(model_dir, root_path)}/index.md: missing")
        version_dirs = sorted(p for p in model_dir.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
        if not version_dirs:
            errs.append(f"{display(model_dir, root_path)}: no version directory")
        for p in sorted(model_dir.iterdir()):
            if p.is_file() and p.name != "index.md":
                errs.append(f"{display(p, root_path)}: unexpected file in model directory")
        for version_dir in version_dirs:
            v = version_dir.name
            prefix = display(version_dir, root_path)
            if not (OFFICIAL_RE.fullmatch(v) or CUSTOM_RE.fullmatch(v)) or v == "unversioned":
                errs.append(f"{prefix}: invalid version directory name")
            if not (version_dir / "index.md").is_file():
                errs.append(f"{prefix}/index.md: missing")
            meta_path = version_dir / "metadata.json"
            if not meta_path.is_file():
                errs.append(f"{prefix}/metadata.json: missing")
                continue
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                errs.append(f"{prefix}/metadata.json: invalid JSON: {exc}")
                continue
            if not isinstance(meta, dict) or set(meta) != {"schema_version", "model", "version", "targets"}:
                errs.append(f"{prefix}/metadata.json: top-level keys must be schema_version, model, version, targets")
                continue
            if meta.get("schema_version") != 1:
                errs.append(f"{prefix}/metadata.json: schema_version must be 1")
            model = meta.get("model")
            if not isinstance(model, dict) or set(model) != {"slug", "name"} or model.get("slug") != model_dir.name or not meaningful(model.get("name")):
                errs.append(f"{prefix}/metadata.json: invalid model object")
            version = meta.get("version")
            if not isinstance(version, dict) or set(version) != {"slug", "official_release", "upstream_version", "custom_suffix", "base_verified"}:
                errs.append(f"{prefix}/metadata.json: invalid version object fields")
                continue
            if version.get("slug") != v:
                errs.append(f"{prefix}/metadata.json: version.slug must match directory")
            official = version.get("official_release")
            suffix = version.get("custom_suffix")
            upstream = version.get("upstream_version")
            verified = version.get("base_verified")
            if official is True:
                if not OFFICIAL_RE.fullmatch(v) or v == "unversioned" or suffix is not None or not meaningful(upstream) or verified is not True:
                    errs.append(f"{prefix}/metadata.json: inconsistent official version fields")
            elif official is False:
                m = CUSTOM_RE.fullmatch(v)
                if not m or suffix != v.split("+", 1)[1]:
                    errs.append(f"{prefix}/metadata.json: custom version needs +custom.<variant>.r<N> and matching custom_suffix")
                elif m.group("base") == "unversioned":
                    if upstream is not None or verified is not False:
                        errs.append(f"{prefix}/metadata.json: unversioned custom needs upstream_version null and base_verified false")
                elif not meaningful(upstream) or verified is not True:
                    errs.append(f"{prefix}/metadata.json: confirmed custom baseline needs upstream_version and base_verified true")
            else:
                errs.append(f"{prefix}/metadata.json: official_release must be boolean")
            targets = meta.get("targets")
            if not isinstance(targets, dict) or not targets:
                errs.append(f"{prefix}/metadata.json: targets must be a non-empty object")
                continue
            target_dirs = sorted(p for p in version_dir.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
            if set(targets) != {p.name for p in target_dirs}:
                errs.append(f"{prefix}/metadata.json: targets keys must match target directories")
            for p in sorted(version_dir.iterdir()):
                if p.is_file() and p.name not in {"metadata.json", "index.md"}:
                    errs.append(f"{display(p, root_path)}: unexpected version-level file (profiles/reports are not allowed)")
            expected: dict[str, tuple[str, str, str]] = {}
            for tname, tdata in targets.items():
                tprefix = f"{prefix}/metadata.json: targets.{tname}"
                if not TARGET_RE.fullmatch(tname) or tname not in {p.name for p in target_dirs}:
                    errs.append(f"{tprefix}: invalid or missing target directory")
                    continue
                if not isinstance(tdata, dict) or set(tdata) != {"display", "documents"} or not meaningful(tdata.get("display")):
                    errs.append(f"{tprefix}: must contain only display and documents")
                    continue
                docs = tdata.get("documents")
                if not isinstance(docs, dict) or set(docs) != set(STAGES):
                    errs.append(f"{tprefix}.documents: must contain training and inference")
                    continue
                tdir = version_dir / tname
                if not (tdir / "index.md").is_file():
                    errs.append(f"{display(tdir, root_path)}/index.md: missing")
                for p in sorted(tdir.iterdir()):
                    if p.name not in {"index.md", *STAGES}:
                        errs.append(f"{display(p, root_path)}: unexpected target-level artifact")
                for stage in STAGES:
                    if not isinstance(docs.get(stage), dict) or set(docs.get(stage) or {}) != set(SIDES):
                        errs.append(f"{tprefix}.documents.{stage}: must contain cpu-side and npu-side arrays")
                        continue
                    for side in SIDES:
                        items = docs[stage][side]
                        if not isinstance(items, list):
                            errs.append(f"{tprefix}.documents.{stage}.{side}: must be an array")
                            continue
                        leaf = tdir / stage / side
                        if not (leaf / "index.md").is_file():
                            errs.append(f"{display(leaf, root_path)}/index.md: missing")
                        for item in items:
                            rel = safe_rel(item)
                            if rel is None or not rel.startswith(f"{tname}/{stage}/{side}/") or not rel.endswith(".md"):
                                errs.append(f"{tprefix}.documents.{stage}.{side}: invalid path {item!r}")
                                continue
                            if rel in expected:
                                errs.append(f"{tprefix}: duplicate document {rel}")
                                continue
                            expected[rel] = (tname, stage, side)
            actual = {p.relative_to(version_dir).as_posix() for p in version_dir.rglob("*.md") if p.name != "index.md"}
            registered = set(expected)
            for rel in sorted(actual - registered):
                errs.append(f"{prefix}/{rel}: concept not registered (or obsolete Profile/Case/Report document)")
            for rel, (tname, stage, side) in expected.items():
                p = version_dir / rel
                if not p.is_file():
                    errs.append(f"{prefix}/{rel}: registered document missing")
                else:
                    errs.extend(check_experience(p, root_path, version_dir, tname, stage, side))
    errs.extend(check_okf(root_path))
    errs.extend(check_links(root_path))
    errs.extend(check_public_boundary(root_path))
    return errs


def collect_stats(root: str | os.PathLike[str]) -> dict[str, int]:
    rp = Path(root).resolve()
    stats = {"models": 0, "versions": 0, "targets": 0, "experiences": 0, "training": 0, "inference": 0}
    models = rp / "models"
    for md in sorted(models.glob("*")):
        if not md.is_dir() or md.name.startswith((".", "_")):
            continue
        stats["models"] += 1
        for vd in sorted(p for p in md.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))):
            mp = vd / "metadata.json"
            if not mp.is_file():
                continue
            stats["versions"] += 1
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
                for _, tdata in meta.get("targets", {}).items():
                    stats["targets"] += 1
                    for stage in STAGES:
                        for side in SIDES:
                            items = tdata["documents"][stage][side]
                            stats["experiences"] += len(items)
                            stats[stage] += len(items)
            except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError):
                continue
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    root = args.root.resolve()
    errs = validate_repo(root)
    if errs:
        print(f"FAILED: {len(errs)} problem(s) in {root}", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    stats = collect_stats(root)
    print("OK: " + ", ".join(f"{v} {k}" for k, v in stats.items()) + "; fixed Experience template, metadata, links, OKF and public-boundary checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
