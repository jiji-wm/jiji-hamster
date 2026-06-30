import sys
import os.path

# add the hamster module to the path (mirrors tests/test_stuff.py)
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "../src")))

import unittest

from hamster.lib.blocks import mark_blocks_continued, should_mark_continued


class TestMarkBlocksContinued(unittest.TestCase):
    """The pure helper behind the +/repeat button's same-day `..` injection.

    Marks every block's FIRST line as continued (`..`); bullets, `>` scope
    headers, extension lines and blank lines are interior and never touched.
    """

    def test_marks_each_star_block(self):
        self.assertEqual(
            mark_blocks_continued("* foo\n* bar"),
            ".. foo\n.. bar",
        )

    def test_implicit_first_line_marked_bullet_untouched(self):
        self.assertEqual(
            mark_blocks_continued("working on X\n- detail"),
            ".. working on X\n- detail",
        )

    def test_scope_bullet_format_only_glance_marked(self):
        # The user's "glance / blank / scope header / bullet" format: only the
        # implicit opener (the glance) is a block first line; everything else is
        # interior and must come back byte-identical.
        src = "Working on component search\n\n▸ devel · component_search\n   • fixed the test"
        expected = ".. Working on component search\n\n▸ devel · component_search\n   • fixed the test"
        self.assertEqual(mark_blocks_continued(src), expected)

    def test_idempotent_on_already_continued(self):
        once = mark_blocks_continued("* foo\n* bar")
        self.assertEqual(mark_blocks_continued(once), once)

    def test_continued_with_space_normalized(self):
        # `.. foo` stays `.. foo`; `..foo` normalizes to `.. foo`.
        self.assertEqual(mark_blocks_continued(".. foo"), ".. foo")
        self.assertEqual(mark_blocks_continued("..foo"), ".. foo")

    def test_star_without_space(self):
        self.assertEqual(mark_blocks_continued("*foo"), ".. foo")

    def test_leading_indent_preserved(self):
        self.assertEqual(mark_blocks_continued("  * foo"), "  .. foo")

    def test_triple_dot_interior_untouched(self):
        # `...` (ellipsis) is not the continued marker; an interior `...` line
        # must come back byte-identical, not be promoted to a block opener.
        self.assertEqual(
            mark_blocks_continued("* foo\n... see yesterday's note"),
            ".. foo\n... see yesterday's note",
        )

    def test_triple_dot_as_first_line_marked_whole(self):
        # `...` as the (implicit) first line: marked continued with the whole
        # text preserved, no marker mis-stripped.
        self.assertEqual(
            mark_blocks_continued("... see yesterday"),
            ".. ... see yesterday",
        )

    def test_no_space_continued_marker_accepted(self):
        # The design allows `..Pimcore` (no space); it stays a continued opener.
        self.assertEqual(mark_blocks_continued("..Pimcore work"), ".. Pimcore work")

    def test_empty_and_whitespace_unchanged(self):
        self.assertEqual(mark_blocks_continued(""), "")
        self.assertEqual(mark_blocks_continued("   \n  "), "   \n  ")
        self.assertEqual(mark_blocks_continued(None), None)


class TestShouldMarkContinued(unittest.TestCase):
    """The same-day policy gate: inject only when source and clone share a day."""

    def test_same_day_marks(self):
        self.assertTrue(should_mark_continued("2026-06-30", "2026-06-30"))

    def test_different_day_does_not_mark(self):
        self.assertFalse(should_mark_continued("2026-06-29", "2026-06-30"))

    def test_real_date_objects(self):
        # The callsite passes hamster day values (a date subclass); exercise the
        # real type boundary, not just strings.
        import datetime
        self.assertTrue(should_mark_continued(datetime.date(2026, 6, 30),
                                              datetime.date(2026, 6, 30)))
        self.assertFalse(should_mark_continued(datetime.date(2026, 6, 29),
                                               datetime.date(2026, 6, 30)))


if __name__ == "__main__":
    unittest.main()
