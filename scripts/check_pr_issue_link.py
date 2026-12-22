#!/usr/bin/env python3
"""Require a PR description to link at least one existing repository issue.

Uses only the Python standard library. In GitHub Actions the event payload and
token are taken from the standard GITHUB_* environment variables provided by
the runner. Locally, pass --body/--body-file and GITHUB_TOKEN (or GH_TOKEN).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any, Callable

# Keywords GitHub recognizes as closing references, plus plain reference words.
ISSUE_REF_RE = re.compile(
    r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|references?)\s*:?\s+#([1-9][0-9]*)\b"
)
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")


def _strip_code(text: str) -> str:
    """Remove fenced/inline code so examples in docs do not satisfy the rule."""
    kept: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            if fence is None:
                fence = marker[0] * len(marker)
            elif marker.startswith(fence):
                fence = None
            continue
        if fence is None:
            kept.append(INLINE_CODE_RE.sub("", line))
    return "\n".join(kept)


def extract_issue_numbers(body: str | None) -> list[int]:
    """Return unique linked issue numbers in first-seen order."""
    if not body:
        return []
    numbers: list[int] = []
    for match in ISSUE_REF_RE.finditer(_strip_code(body)):
        number = int(match.group(1))
        if number not in numbers:
            numbers.append(number)
    return numbers


def check_issue_links(body: str | None, lookup: Callable[[int], dict[str, Any] | None]) -> list[str]:
    """Check syntax and that every referenced number belongs to a real issue."""
    numbers = extract_issue_numbers(body)
    if not numbers:
        return [
            "PR description must link at least one repository issue using "
            "'Closes #N', 'Fixes #N', 'Resolves #N', or 'Refs #N'"
        ]
    errors: list[str] = []
    for number in numbers:
        try:
            issue = lookup(number)
        except Exception as exc:  # noqa: BLE001 - surface API/network failures as validation errors
            errors.append(f"issue #{number}: could not verify via GitHub API: {exc}")
            continue
        if not issue:
            errors.append(f"linked issue #{number} does not exist in this repository")
        elif "pull_request" in issue:
            errors.append(f"linked #{number} is a pull request, not an issue")
        elif issue.get("number") not in (None, number):
            errors.append(f"issue lookup returned unexpected number {issue.get('number')!r}")
    return errors


def _github_lookup(repo: str, token: str | None, api_url: str) -> Callable[[int], dict[str, Any] | None]:
    base = api_url.rstrip("/")

    def lookup(number: int) -> dict[str, Any] | None:
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "npu-adapt-issue-link-check"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(f"{base}/repos/{repo}/issues/{number}", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise RuntimeError(f"GitHub API HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"GitHub API unavailable: {exc.reason}") from exc

    return lookup


def _body_from_arguments(args: argparse.Namespace, parser: argparse.ArgumentParser) -> tuple[str, str | None]:
    if args.body is not None and args.body_file is not None:
        parser.error("use only one of --body and --body-file")
    if args.body is not None:
        return args.body, args.repo
    if args.body_file is not None:
        with open(args.body_file, encoding="utf-8") as handle:
            return handle.read(), args.repo
    event_path = args.event_path or os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        parser.error("provide --body/--body-file or set GITHUB_EVENT_PATH to a GitHub pull_request event JSON")
    with open(event_path, encoding="utf-8") as handle:
        event = json.load(handle)
    pr = event.get("pull_request") or {}
    repo = args.repo or (event.get("repository") or {}).get("full_name")
    if not repo:
        repo = os.environ.get("GITHUB_REPOSITORY")
    return pr.get("body") or "", repo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--body", help="PR description text")
    parser.add_argument("--body-file", help="file containing PR description")
    parser.add_argument("--event-path", help="GitHub pull_request event JSON path (defaults to GITHUB_EVENT_PATH)")
    parser.add_argument("--repo", help="owner/repo (defaults to event repository or GITHUB_REPOSITORY)")
    args = parser.parse_args(argv)
    body, repo = _body_from_arguments(args, parser)
    if not repo:
        parser.error("repository is required via --repo or GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    api_url = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
    errors = check_issue_links(body, _github_lookup(repo, token, api_url))
    if errors:
        print("FAILED: PR issue-link policy violation:", file=sys.stderr)
        for problem in errors:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    nums = ", ".join(f"#{n}" for n in extract_issue_numbers(body))
    print(f"OK: PR description links existing repository issue(s): {nums}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
