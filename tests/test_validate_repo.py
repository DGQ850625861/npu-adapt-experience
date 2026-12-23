"""Tests for the fixed-template, AI-facing repository validator."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate_repo import collect_stats, parse_frontmatter, validate_repo  # noqa: E402

VERSION = "models/flashocc/flashoccv2+custom.fisheye.r1"
TARGET = VERSION + "/atlas-900-a3-ascend-910c"
EXAMPLE = TARGET + "/training/cpu-side/mmcv-cuda0-literal-check-use-torchrun.md"


class ValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "repo"
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def edit(self, rel: str, old: str, new: str) -> None:
        p = self.root / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")

    def errors(self) -> list[str]:
        return validate_repo(self.root)

    def test_repository_is_valid_and_stats_shape(self) -> None:
        self.assertEqual([], self.errors())
        stats = collect_stats(self.root)
        self.assertGreater(stats["models"], 0)
        self.assertGreaterEqual(stats["versions"], stats["models"])
        self.assertGreaterEqual(stats["targets"], stats["versions"])
        self.assertEqual(stats["experiences"], stats["training"] + stats["inference"])

    def test_frontmatter_parser_reads_inline_list_and_flat_stack(self) -> None:
        parsed = parse_frontmatter('type: Experience\ntags: [hccl, float64]\nstack_npu: Ascend 910C\nstack_cann: "8.5.0"\nupdated: 2026-12-22')
        self.assertEqual(["hccl", "float64"], parsed["tags"])
        self.assertEqual("Ascend 910C", parsed["stack_npu"])
        self.assertEqual("8.5.0", parsed["stack_cann"])

    def test_new_experience_is_discovered_without_metadata_registration(self) -> None:
        before = collect_stats(self.root)
        old_id = "flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/cpu-side/mmcv-cuda0-literal-check-use-torchrun"
        new_id = "flashocc/flashoccv2+custom.fisheye.r1/atlas-900-a3-ascend-910c/training/cpu-side/auto-discovered"
        text = (self.root / EXAMPLE).read_text(encoding="utf-8").replace(f"id: {old_id}", f"id: {new_id}")
        target = self.root / TARGET / "training/cpu-side/auto-discovered.md"
        target.write_text(text, encoding="utf-8")
        self.assertEqual([], self.errors())
        after = collect_stats(self.root)
        self.assertEqual(before["experiences"] + 1, after["experiences"])
        self.assertEqual(before["training"] + 1, after["training"])

    def test_metadata_documents_registry_is_rejected(self) -> None:
        path = self.root / VERSION / "metadata.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["targets"]["atlas-900-a3-ascend-910c"]["documents"] = {}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        self.assertTrue(any("must contain only display" in e for e in self.errors()))

    def test_removed_profile_artifact_is_rejected(self) -> None:
        (self.root / TARGET / "profile.md").write_text(
            "---\ntype: Hardware Target Profile\n---\n", encoding="utf-8"
        )
        errs = self.errors()
        self.assertTrue(any("unexpected target-level artifact" in e for e in errs), errs)
        self.assertTrue(any("unexpected experience path" in e for e in errs), errs)

    def test_broken_local_link_is_reported(self) -> None:
        with (self.root / EXAMPLE).open("a", encoding="utf-8") as f:
            f.write("\n[broken](missing.md)\n")
        self.assertTrue(any("broken local link" in e for e in self.errors()))

    def test_wrong_frontmatter_id_is_reported(self) -> None:
        self.edit(EXAMPLE, "id: flashocc/", "id: wrong/")
        self.assertTrue(any("id must equal" in e for e in self.errors()))

    def test_wrong_stage_frontmatter_is_reported(self) -> None:
        self.edit(EXAMPLE, "stage: training", "stage: inference")
        self.assertTrue(any("target/stage/side must match directory" in e for e in self.errors()))

    def test_only_fix_or_optimization_kind_is_allowed(self) -> None:
        self.edit(EXAMPLE, "kind: fix", "kind: tutorial")
        self.assertTrue(any("kind must be one of ['fix', 'optimization']" in e for e in self.errors()))

    def test_extra_frontmatter_field_is_rejected(self) -> None:
        self.edit(EXAMPLE, "category: launcher", "category: launcher\nseverity: high")
        self.assertTrue(any("unknown fields ['severity']" in e for e in self.errors()))

    def test_non_fixed_heading_is_rejected(self) -> None:
        self.edit(EXAMPLE, "## Verification", "## 验证")
        self.assertTrue(any("headings must be exactly" in e for e in self.errors()))

    def test_missing_stack_key_is_reported(self) -> None:
        self.edit(EXAMPLE, "stack_torch_npu: unknown\n", "")
        self.assertTrue(any("stack_torch_npu" in e for e in self.errors()))

    def test_version_slug_must_match_directory(self) -> None:
        self.edit(VERSION + "/metadata.json", '"slug": "flashoccv2+custom.fisheye.r1"', '"slug": "wrong"')
        self.assertTrue(any("version.slug must match directory" in e for e in self.errors()))

    def test_non_root_index_frontmatter_violates_okf(self) -> None:
        p = self.root / TARGET / "training/npu-side/index.md"
        p.write_text("---\ntype: Index\n---\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertTrue(any("non-root index.md must not have front matter" in e for e in self.errors()))

    def test_update_log_is_not_part_of_bundle(self) -> None:
        p = self.root / "models/log.md"
        p.write_text("# Directory Update Log\n", encoding="utf-8")
        self.assertTrue(any("unexpected file at bundle root" in e for e in self.errors()))

    def test_high_confidence_secret_marker_is_reported(self) -> None:
        p = self.root / "notes.txt"
        p.write_text("AKIA" + "A" * 16, encoding="utf-8")
        self.assertTrue(any("high-confidence secret marker" in e for e in self.errors()))

    def test_prohibited_private_markers_are_reported(self) -> None:
        cases = {
            "email": "alice" + "@" + "example.com",
            "private IP": "10." + "1.2.3",
            "SSH remote": "git" + "@github.com:org/repo.git",
            "internal URL": "https://" + "git.corp/repo",
            "personal home": "/home/" + "alice/repo",
            "credential assignment": "pass" + "word=abcd1234",
        }
        p = self.root / "notes.txt"
        for label, sample in cases.items():
            with self.subTest(label=label):
                p.write_text(sample, encoding="utf-8")
                self.assertTrue(
                    any("prohibited public-boundary marker" in e for e in self.errors()),
                    label,
                )

    def test_links_in_code_are_ignored(self) -> None:
        with (self.root / EXAMPLE).open("a", encoding="utf-8") as f:
            f.write("\n```python\n# [example](missing.md)\n```\n")
        self.assertEqual([], self.errors())

    def test_hidden_hyperlink_syntax_is_rejected(self) -> None:
        example = self.root / EXAMPLE
        original = example.read_text(encoding="utf-8")
        samples = {
            "Markdown link": "[click here](https://example.com/page)",
            "Markdown image": "![tracking pixel](https://example.com/pixel.png)",
            "reference definition": "[click][ref]\n\n[ref]: https://example.com/page",
            "angle autolink": "<https://example.com/page>",
            "raw HTML anchor": '<a href="https://example.com/page">click</a>',
            "raw HTML iframe": '<iframe src="https://example.com/embed"></iframe>',
        }
        for label, sample in samples.items():
            with self.subTest(label=label):
                example.write_text(original + "\n" + sample + "\n", encoding="utf-8", newline="\n")
                self.assertTrue(
                    any("hidden hyperlink is forbidden" in e for e in self.errors()),
                    label,
                )

    def test_visible_raw_url_and_backtick_path_are_allowed(self) -> None:
        with (self.root / EXAMPLE).open("a", encoding="utf-8") as f:
            f.write("\n参考：https://example.com/public-documentation\n相关路径：`../npu-side/example.md`\n")
        self.assertEqual([], self.errors())

    def test_titled_inline_links_use_destination_only(self) -> None:
        path = self.root / "models/index.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\n"
            + "\n".join(
                [
                    '* [double](flashocc/ "model")',
                    "* [single](flashocc/ 'model')",
                    "* [paren](flashocc/ (model))",
                    '* [angle](<flashocc/> "model")',
                    '* [root](/flashocc/ "model")',
                    '* [fragment](flashocc/index.md#section "title")',
                    '* [web](https://example.com/docs "title")',
                    "* [secure](http://example.com/docs 'title')",
                    '* [mail](mailto:local-user "title")',
                    "* [hash](#section (title))",
                    "* [spaced bare](no such file.md)",
                    "`[code](does-not-exist.md)`",
                    '* [missing double](no-such-dir/ "gone")',
                    "* [missing single](no-such-file.md 'gone')",
                    "* [missing angle](<no-such file.md>)",
                    '* [missing root](/no-such.md "gone")',
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        self.assertEqual(
            [
                "models/index.md: broken local link 'no-such-dir/'",
                "models/index.md: broken local link 'no-such-file.md'",
                "models/index.md: broken local link 'no-such file.md'",
                "models/index.md: broken local link '/no-such.md'",
            ],
            self.errors(),
        )

    def test_reference_definitions_are_checked(self) -> None:
        path = self.root / "models/index.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\n"
            + "\n".join(
                [
                    "* [missing][m]",
                    "* [present][Ok]",
                    '[m]: does-not-exist.md "missing title"',
                    "[Ok]: flashocc/",
                    "[my id]: does-not-exist-label.md 'gone'",
                    "[CASE]: does-not-exist-case.md (gone)",
                    "[web]: https://example.com/docs",
                    "[plain]: http://example.com/docs",
                    "[mail]: mailto:local-user",
                    "[anchor]: #local",
                    '[spaced]: <flashocc/index.md> "title"',
                    "   [three]: does-not-exist-three.md",
                    "See the note: does-not-exist-prose.md is prose",
                    "[prose]: this is not a path: does-not-exist-prose.md",
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        self.assertEqual(
            [
                "models/index.md: broken local link 'does-not-exist.md'",
                "models/index.md: broken local link 'does-not-exist-label.md'",
                "models/index.md: broken local link 'does-not-exist-case.md'",
                "models/index.md: broken local link 'does-not-exist-three.md'",
            ],
            self.errors(),
        )

    def test_reference_definitions_in_fence_or_comment_are_ignored(self) -> None:
        path = self.root / "models/index.md"
        path.write_text(
            path.read_text(encoding="utf-8")
            + "\n"
            + "\n".join(
                [
                    "```markdown",
                    "[fenced]: does-not-exist.md",
                    "```",
                    "~~~text",
                    '[tilde]: does-not-exist.md "title"',
                    "~~~",
                    "<!--",
                    "[html]: does-not-exist.md",
                    "-->",
                    '<!-- [html-inline]: does-not-exist.md "x" -->',
                    "`[code]: does-not-exist.md`",
                    "    [four]: does-not-exist.md",
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        self.assertEqual([], self.errors())

    def test_experience_headings_skip_fences_and_html_comments(self) -> None:
        path = self.root / EXAMPLE
        original = path.read_text(encoding="utf-8")
        prepends = {
            "tilde fence": "~~~text\n## fake heading in tilde fence\n~~~\n\n",
            "short tilde closer": "~~~~\n## fake heading in tilde fence\n~~~\n## still inside fence\n~~~~\n\n",
            "backtick fence": "```python\n## fake heading in backtick fence\n```\n\n",
            "tilde does not close backticks": "```\n## fake heading in backtick fence\n~~~\n## still inside backtick fence\n```\n\n",
            "multiline comment": "<!--\n## commented heading\n-->\n\n",
            "single-line comment": "<!-- ## commented heading -->\n\n",
            "fence inside comment": "<!--\n~~~\n## commented heading\n-->\n\n",
        }
        for label, block in prepends.items():
            with self.subTest(label=label):
                path.write_text(
                    original.replace("## Limits", block + "## Limits", 1),
                    encoding="utf-8",
                    newline="\n",
                )
                self.assertEqual([], self.errors())
        with self.subTest(label="comment splits heading text"):
            path.write_text(
                original.replace("## Limits", "## Lim<!-- commented heading -->its", 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual([], self.errors())
        with self.subTest(label="trailing comment keeps heading"):
            path.write_text(
                original.replace("## Limits", "## Limits <!-- ## commented heading -->", 1),
                encoding="utf-8",
                newline="\n",
            )
            self.assertEqual([], self.errors())

    def test_extra_experience_heading_is_rejected(self) -> None:
        self.edit(EXAMPLE, "## Limits", "## Limits\n\n## Extra")
        self.assertTrue(any("headings must be exactly" in e for e in self.errors()))

    def test_html_comment_does_not_hide_forbidden_hyperlink(self) -> None:
        with (self.root / EXAMPLE).open("a", encoding="utf-8") as f:
            f.write("\n<!-- [click](https://example.com/page) -->\n")
        self.assertTrue(any("hidden hyperlink is forbidden" in e for e in self.errors()))


if __name__ == "__main__":
    unittest.main()
