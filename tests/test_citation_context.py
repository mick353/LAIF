"""Check structural context independently of the decision or model."""
from unittest import TestCase

from scripts import laif_citation_context as context


class CitationContext(TestCase):
    def around(self, text, needle, bounds=None):
        start = text.index(needle)
        units = context.local_units(text, bounds or (0, len(text)))
        a, b = context.expand((start, start+len(needle)), units)
        self.assertLessEqual(a, start)
        self.assertGreaterEqual(b, start+len(needle))
        return text[a:b]

    def test_multiline_qualification(self):
        text = "Other procedure. All workers receive\na call, except visitors. End."
        self.assertEqual(self.around(text, "a call"), "All workers receive\na call, except visitors.")

    def test_separate_items_and_paragraphs(self):
        text = "Duties:\n(a) arrange a hearing;\n(b) record the minutes.\n\nAnnex"
        self.assertEqual(self.around(text, "hearing"), "(a) arrange a hearing;")
        self.assertEqual(self.around(text, "record"), "(b) record the minutes.")

    def test_multi_unit_anchor_never_loses_a_word(self):
        text = "Résumé. Provide notice. Éviter les doublons. Last."
        self.assertEqual(self.around(text, "notice. Éviter"), "Provide notice. Éviter les doublons.")

    def test_window_and_overlong_block_boundaries(self):
        text = "Excluded words begin this clause but stop before a secret."
        a, b = text.index("begin"), text.index(" before")
        self.assertEqual(self.around(text, "clause", (a,b)), text[a:b])
        self.assertEqual(self.around("m "*900 + "target "+"x "*900, "target"), "target")
        for window in ((-1, 8), (True, 5), (2,2), (0,len(text)+1)):
            with self.assertRaises(ValueError):
                context.local_units(text, window)
