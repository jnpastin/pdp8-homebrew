"""Tests for the link checker and the JSON artifact comparison."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import check_links as L  # noqa: E402
import json_content_diff as J  # noqa: E402


class Anchors(unittest.TestCase):
    def test_github_rules(self):
        text = "# 4.2 Current Page\n## `MS_EFF` and RUN\n## Repeat\n## Repeat\n"
        self.assertEqual(L.anchors(text), {"42-current-page", "ms_eff-and-run", "repeat", "repeat-1"})

    def test_headings_inside_a_fence_are_ignored(self):
        self.assertEqual(L.anchors("```\n# not a heading\n```\n# Real\n"), {"real"})


class Links(unittest.TestCase):
    def tree(self, files):
        root = Path(tempfile.mkdtemp())
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        return root

    def test_good_links_pass(self):
        root = self.tree({"docs/a.md": "[b](b.md#two) [self](#one) [web](https://example.com)\n# One\n",
                          "docs/b.md": "## Two\n"})
        self.assertEqual(L.check(root), (2, []))

    def test_missing_file_and_missing_anchor_fail(self):
        root = self.tree({"docs/a.md": "[x](gone.md) [y](b.md#three)\n", "docs/b.md": "## Two\n"})
        n, bad = L.check(root)
        self.assertEqual((n, bad), (2, [("docs/a.md", "gone.md"), ("docs/a.md", "b.md#three")]))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(L.main([str(root)]), 1)
        self.assertIn("2 links, 2 bad", out.getvalue())


class JsonContentDiff(unittest.TestCase):
    def test_line_references_are_ignored(self):
        old = {"fields": [{"name": "A", "width": 1, "source": {"line": 10}}]}
        new = {"fields": [{"name": "A", "width": 1, "source": {"line": 12}}]}
        self.assertEqual(J.differences(old, new), [])

    def test_keyed_lists_match_by_key(self):
        old = {"fields": [{"name": "A", "width": 1}, {"name": "B", "width": 2}]}
        new = {"fields": [{"name": "B", "width": 3}, {"name": "A", "width": 1}, {"name": "C", "width": 1}]}
        self.assertEqual(J.differences(old, new), [       # in the new list's order
            "~ .fields[name=B].width: 2 -> 3",
            '+ .fields[name=C] = {"name": "C", "width": 1}',
        ])

    def test_exit_status(self):
        d = Path(tempfile.mkdtemp())
        (d / "a.json").write_text('{"x": 1}', encoding="utf-8")
        (d / "b.json").write_text('{"x": 2}', encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(J.main([str(d / "a.json"), str(d / "a.json")]), 0)
            self.assertEqual(J.main([str(d / "a.json"), str(d / "b.json")]), 1)


if __name__ == "__main__":
    unittest.main()
