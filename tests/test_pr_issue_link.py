"""Unit tests for the PR-to-issue association policy."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_pr_issue_link import check_issue_links, extract_issue_numbers  # noqa: E402


class IssueLinkTests(unittest.TestCase):
    def test_extracts_supported_keywords_and_deduplicates(self) -> None:
        body = "Closes #12\nFixes #34. resolves #56; refs #78, references #90 and Fixes #12 again"
        self.assertEqual([12, 34, 56, 78, 90], extract_issue_numbers(body))

    def test_plain_mentions_and_code_examples_do_not_satisfy_policy(self) -> None:
        body = "Related to #12.\n\n```text\nCloses #99\n```\nUse `Refs #100` in descriptions."
        self.assertEqual([], extract_issue_numbers(body))

    def test_missing_issue_reference_is_rejected(self) -> None:
        errors = check_issue_links("No issue linked here.", lambda number: {"number": number})
        self.assertTrue(any("must link at least one repository issue" in e for e in errors))

    def test_existing_issue_passes(self) -> None:
        body = "Fixes #8\n\nThis change closes the reported adaptation problem."
        self.assertEqual([], check_issue_links(body, lambda number: {"number": number, "state": "open"}))

    def test_missing_issue_is_rejected(self) -> None:
        errors = check_issue_links("Closes #404", lambda number: None)
        self.assertTrue(any("does not exist" in e for e in errors))

    def test_pull_request_number_is_rejected(self) -> None:
        errors = check_issue_links("Refs #11", lambda number: {"number": number, "pull_request": {}})
        self.assertTrue(any("is a pull request, not an issue" in e for e in errors))

    def test_every_link_must_resolve(self) -> None:
        errors = check_issue_links("Closes #8, Refs #999", lambda number: None if number == 999 else {"number": number})
        self.assertEqual(1, len(errors))
        self.assertIn("#999", errors[0])

    def test_lookup_failure_is_reported(self) -> None:
        def broken(number: int):
            raise RuntimeError("API unavailable")

        errors = check_issue_links("Closes #8", broken)
        self.assertTrue(any("could not verify" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
