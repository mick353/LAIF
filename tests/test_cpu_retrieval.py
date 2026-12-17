"""Offline invariants for the development-only CPU evidence retriever."""
import unittest

from scripts import laif_cpu_retrieval as search


class RetrievalTests(unittest.TestCase):
    def test_unicode_offsets_and_no_omission(self):
        text = "  🪁 " + "\n".join(str(i) for i in range(150))
        spans = list(search.windows(text))
        self.assertEqual(len(spans), 4)
        self.assertEqual(spans[0][0], 2)
        self.assertEqual(spans[-1][1], len(text))
        for start, end, quote in spans:
            self.assertEqual(quote, text[start:end])
        self.assertEqual(spans[1][2].split()[:36], spans[0][2].split()[36:])
        self.assertEqual(list(search.windows("   ")), [])

    def test_lexical_and_fusion(self):
        spans = [(0, 1, "attempt"), (2, 3, "exercise"), (4, 5, "permission")]
        self.assertEqual(search.lexical(spans, "Permission?")[0], 2)
        self.assertEqual(search.lexical(spans, "unrelated"), [0, 1, 2])
        self.assertEqual(search.hybrid([1, 2, 0], [0, 2, 1]), [0, 1, 2])
        self.assertEqual(search.hybrid([0], [0]), [0])

    def test_no_scores_when_source_empty(self):
        with self.assertRaisesRegex(ValueError, "Empty source"):
            search.rank("  ", None, None)
        self.assertEqual(len(set(search.QUERIES)), len(search.CODES)*3)
