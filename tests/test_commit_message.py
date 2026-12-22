"""Unit tests for the Conventional Commit / PR title policy."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_commit_message import validate_message  # noqa: E402


class CommitMessageTests(unittest.TestCase):
    def test_valid_messages(self) -> None:
        examples = [
            "feat(flashocc/v1.0.0/training/npu-side): add HCCL float64 guidance",
            "fix(flashocc/v1.0.0/inference/cpu-side): correct GT version constraint",
            "feat(flashocc/unversioned+custom.fisheye.r1/training/npu-side): add operator guidance",
            "refactor(models): split training and inference branches",
            "ci(repo): enforce commit policy checks!",
            "revert(governance): restore previous merge rules",
            "docs(governance): explain squash-only merging\n\nKeep one commit per pull request and record the rationale.",
        ]
        for message in examples:
            with self.subTest(message=message):
                self.assertEqual([], validate_message(message))

    def test_missing_or_wrong_type_is_rejected(self) -> None:
        self.assertTrue(validate_message("add docs for NPU"))
        self.assertTrue(validate_message("Feat(repo): uppercase type"))
        self.assertTrue(validate_message("feature(repo): unknown type"))

    def test_scope_is_required_and_lowercase(self) -> None:
        self.assertTrue(validate_message("feat: missing scope"))
        self.assertTrue(validate_message("feat(Repo): uppercase scope"))
        self.assertTrue(validate_message("feat(repo//bad): malformed scope"))
        self.assertEqual([], validate_message("feat(repo/tooling): nested scope"))

    def test_subject_rules(self) -> None:
        self.assertTrue(validate_message("docs(governance): ends with a period."))
        self.assertTrue(validate_message("docs(governance): ends with a Chinese period。"))
        self.assertTrue(validate_message("docs(governance):  two spaces after colon"))
        self.assertTrue(validate_message("docs(governance):" + " " * 90 + "x"))

    def test_body_requires_a_blank_second_line(self) -> None:
        errors = validate_message("fix(repo): repair gate\nbody without a blank line")
        self.assertTrue(any("second line must be blank" in item for item in errors))

    def test_pr_title_must_be_single_line(self) -> None:
        errors = validate_message("fix(repo): repair gate\n\nmore detail", "pr-title")
        self.assertTrue(any("single line" in item for item in errors))
        self.assertEqual([], validate_message("fix(repo): repair gate", "pr-title"))

    def test_empty_message_is_rejected(self) -> None:
        self.assertEqual(["message is empty"], validate_message(" \n "))


if __name__ == "__main__":
    unittest.main()
