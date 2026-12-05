import unittest

from scripts.laif_llm_passages import blocks, evidence_context


class PassagePlanningTests(unittest.TestCase):
    def assert_partition(self, text, budget):
        spans = blocks(text, budget)
        position = 0
        for start, end in spans:
            self.assertEqual(start, position)
            self.assertGreater(end, start)
            self.assertLessEqual(len(text[start:end].encode()), budget)
            position = end
        self.assertEqual(position, len(text))
        self.assertEqual("".join(text[a:b] for a, b in spans), text)
        return [text[a:b] for a, b in spans]

    def test_oversized_single_line_and_unbroken_unicode_token(self):
        text = ("界🪶 e\u0301 " * 4000) + ("🪶" * 4000)
        for budget in (4, 17, 257, 4600):
            with self.subTest(budget=budget):
                self.assertGreater(len(self.assert_partition(text, budget)), 1)

    def test_prefers_whole_lines_then_sentence_then_word(self):
        self.assertEqual(self.assert_partition("abc\r\n12345 XYZ", 9)[0], "abc\r\n")
        self.assertEqual(self.assert_partition("abc\r\n12345", 4)[0], "abc")
        self.assertEqual(self.assert_partition("This ends. New words follow.", 16)[0], "This ends. ")
        self.assertEqual(self.assert_partition("some leafwords", 8)[0], "some ")
        self.assertEqual(self.assert_partition("A\u2028B CDEF", 6)[0], "A\u2028")
        self.assertEqual(self.assert_partition(" \n  \n", 2), [" \n", "  ", "\n"])

    def test_boundary_inputs_and_impossible_character(self):
        self.assertEqual(blocks("", 1), [])
        self.assertEqual(blocks("🪶", 4), [(0, 1)])
        with self.assertRaisesRegex(ValueError, "character"):
            blocks("a🪶", 3)
        for invalid in (0, -1, False, 2.5):
            with self.assertRaises(ValueError):
                blocks("x", invalid)
            with self.assertRaises(ValueError):
                evidence_context("x", [(0, 1)], invalid)

    def test_distant_quotes_have_balanced_context_and_deterministic_order(self):
        text = "0" * 150
        anchors = [(100, 103), (40, 42)]
        result = evidence_context(text, anchors, 45)
        self.assertEqual(result, [(30, 52), (90, 113)])
        self.assertEqual(evidence_context(text, anchors[::-1], 45), result)
        self.assertEqual(evidence_context(text, anchors, 150), [(0, 150)])

    def test_overlapping_and_repeated_spans_only_spend_their_union(self):
        text = "abcdefghijklmnopqrst"
        anchors = [(2, 6), (4, 7), (7, 9), (2, 6)]
        self.assertEqual(evidence_context(text, anchors, 7), [(2, 9)])
        self.assertEqual(evidence_context(text, [(0, 1), (3, 4)], 7), [(0, 7)])
        with self.assertRaisesRegex(ValueError, "exceed"):
            evidence_context(text, anchors, 6)

    def test_unicode_offsets_coverage_and_budget_when_neighbouring_quotes_meet(self):
        text = "🤹é東界😊x" * 8
        anchors = [(0, 1), (7, 9), (9, 10), (41, 44), (47, 48)]
        required = sum(len(text[a:b].encode()) for a, b in anchors)
        for budget in range(required, len(text.encode()) + 2):
            spans = evidence_context(text, anchors, budget)
            self.assertTrue(all(any(lo <= a < b <= hi for lo, hi in spans) for a, b in anchors))
            self.assertTrue(all(a[1] < b[0] for a, b in zip(spans, spans[1:])))
            self.assertLessEqual(sum(len(text[a:b].encode()) for a, b in spans), budget)
        with self.assertRaisesRegex(ValueError, "exceed"):
            evidence_context(text, anchors, required - 1)

    def test_invalid_and_empty_anchor_sets(self):
        self.assertEqual(evidence_context("content", [], 3), [])
        for invalid in [(-1, 1), (1, 1), (1, 0), (0, 9), (0.5, 2), (False, 2)]:
            with self.assertRaises(ValueError):
                evidence_context("content", [invalid], 3)


if __name__ == "__main__":
    unittest.main()
