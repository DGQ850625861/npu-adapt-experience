#!/usr/bin/env python3
"""Validate Conventional Commit messages and pull request titles.

This module uses only the Python standard library. The same script is run
locally, on pushes to main, and by the Policy workflow for pull requests.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


ALLOWED_TYPES = ("feat", "fix", "docs", "refactor", "test", "ci", "build", "chore", "revert")
HEADER_RE = re.compile(
    r"^(?P<type>" + "|".join(ALLOWED_TYPES) + r")"
    r"\((?P<scope>[a-z0-9][a-z0-9._+-]*(?:/[a-z0-9][a-z0-9._+-]*)*)\)"
    r"(?P<breaking>!)?: (?P<subject>.+)$"
)
MAX_HEADER_LENGTH = 100


def validate_message(message: str, kind: str = "commit") -> list[str]:
    """Return a list of policy violations for one commit message or PR title."""
    errors: list[str] = []
    if not isinstance(message, str) or not message.strip():
        return ["message is empty"]
    normalised = message.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if kind == "pr-title" and "\n" in normalised:
        errors.append("pull request title must be a single line")
    lines = normalised.split("\n")
    header = lines[0].rstrip()
    if header != lines[0]:
        errors.append("header must not have trailing whitespace")
    if len(header) > MAX_HEADER_LENGTH:
        errors.append(f"header is {len(header)} characters; maximum is {MAX_HEADER_LENGTH}")
    match = HEADER_RE.fullmatch(header)
    if not match:
        errors.append(
            "header must be '<type>(<scope>): <subject>' with a lowercase type/scope; "
            f"allowed types: {', '.join(ALLOWED_TYPES)}"
        )
    else:
        subject = match.group("subject")
        if subject != subject.strip():
            errors.append("subject must not have leading or trailing whitespace")
        if subject.rstrip().endswith((".", "。")):
            errors.append("subject must not end with a period")
    if kind == "commit" and len(lines) > 1:
        if lines[1] != "":
            errors.append("second line must be blank before a commit body")
        elif not any(line.strip() for line in lines[2:]):
            errors.append("commit body is empty; remove extra blank lines or add an explanation")
    return errors


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def commit_messages_in_range(repo: Path, rev_range: str) -> tuple[list[tuple[str, str]], str | None]:
    """Return [(short_sha, full_message)] for commits in a git revision range."""
    revisions = _git(repo, "rev-list", "--reverse", rev_range)
    if revisions.returncode != 0:
        return [], revisions.stderr.decode("utf-8", errors="replace").strip()
    commits: list[tuple[str, str]] = []
    for sha in revisions.stdout.decode("ascii", errors="replace").splitlines():
        sha = sha.strip()
        if not sha:
            continue
        shown = _git(repo, "show", "-s", "--format=%B", sha)
        if shown.returncode != 0:
            return [], shown.stderr.decode("utf-8", errors="replace").strip()
        commits.append((sha[:12], shown.stdout.decode("utf-8", errors="replace").strip("\r\n")))
    return commits, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--message", help="one complete commit message or PR title")
    source.add_argument("--range", dest="rev_range", help="git revision range, e.g. BASE..HEAD")
    parser.add_argument("--kind", choices=("commit", "pr-title"), default="commit")
    parser.add_argument("--repo", type=Path, default=Path("."), help="path to the git repository")
    args = parser.parse_args(argv)

    failures: list[str] = []
    checked = 0
    if args.message is not None:
        checked = 1
        errors = validate_message(args.message, args.kind)
        label = "PR title" if args.kind == "pr-title" else "commit message"
        for error in errors:
            failures.append(f"{label}: {error}")
    else:
        if args.kind == "pr-title":
            parser.error("--kind pr-title requires --message, not --range")
        commits, git_error = commit_messages_in_range(args.repo, args.rev_range)
        if git_error:
            print(f"cannot inspect commit range {args.rev_range!r}: {git_error}", file=sys.stderr)
            return 2
        checked = len(commits)
        if checked == 0:
            failures.append(f"no commits found in range {args.rev_range!r}")
        for sha, message in commits:
            for error in validate_message(message, "commit"):
                failures.append(f"{sha}: {error}")

    if failures:
        print(f"FAILED: {len(failures)} policy violation(s) in {checked} message(s)", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    verb = "complies" if checked == 1 else "comply"
    print(f"OK: {checked} message(s) {verb} with docs/COMMIT_CONVENTIONS.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
