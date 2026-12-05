import unittest

from scripts.laif_llm_passages import complete_line_context


class CompleteLineContext(unittest.TestCase):
    def test_source_lines_keep_inherited_qualifications_with_each_anchor(self):
        left = "No officer is authorised to overturn a result in either division.\n"
        right = "A council may overturn a result, except where confirmation is pending.\n"
        text = left + "Filler.\n" * 28 + right
        starts = [text.index("authorised"), text.rindex("overturn")]
        spans = complete_line_context(text, [(s, s + 10) for s in starts], len((left + right).encode()) + 1)
        self.assertEqual([text[start:end] for start, end in spans], [left, right])

    def test_inseparable_line_reports_overflow_and_does_not_drop_an_anchor(self):
        text = "Never " + "λ" * 190
        with self.assertRaises(ValueError):
            complete_line_context(text, [(20, 24)], 128)
