"""Evidence coverage tests for the authored review comparison."""
import unittest

from scripts import laif_authored_comparison as audit


class AuthoredComparisonTests(unittest.TestCase):
    def setUp(self):
        self.text = "One. Two. Three."
        self.author = dict(criterion_id="A.3",
                           source_excerpts=[self.span(0, 4), self.span(5, 9)])
        self.rule = dict(criterion_id="A.3", components=[dict(witnesses=[
            dict(**self.span(0, 4), polarity="QUALIFIED_MENTION"),
            dict(**self.span(0, 4), polarity="QUALIFIED_MENTION"),
            dict(**self.span(8, 16), polarity="EXPLICIT_REQUIREMENT"),
        ])])
        self.question = dict(criterion_id="A.3", passages=[
            dict(**self.span(1, 4), context_after=self.span(5, 9)),
        ])

    def span(self, a, b):
        quote = self.text[a:b]
        return dict(start_char=a, end_char=b, exact_quote=quote,
                    quote_sha256=audit.sha(quote.encode()))

    def test_separate_channels_deduplication_and_punctuation(self):
        result = audit.measure(self.text, self.rule, self.author, self.question)
        self.assertEqual(result["excerpts"], 2)
        self.assertEqual(result["rule"], 1)
        self.assertEqual(result["explicit"], 0)
        self.assertEqual(result["core"], 1)
        self.assertEqual(result["with_context"], 2)
        self.assertEqual(result["contained"], 0)

    def test_reject_cross_criterion_or_wrong_source(self):
        with self.assertRaisesRegex(ValueError, "Mismatched criterion"):
            audit.measure(self.text, self.rule, self.author, dict(self.question, criterion_id="Q2"))
        with self.assertRaisesRegex(ValueError, "Source span"):
            audit.measure(self.text.upper(), self.rule, self.author, self.question)
        self.question["passages"][0]["context_after"]["quote_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Source span"):
            audit.measure(self.text, self.rule, self.author, self.question)

    def test_candidate_list_separate_from_selected_passages(self):
        self.question.update(candidate_count=2, locations=[[1, 4], [5, 9]])
        result = audit.measure(self.text, self.rule, self.author, self.question)
        self.assertEqual(result["candidates"], 2)
        self.assertEqual(result["core"], 1)
        self.question["locations"].pop()
        with self.assertRaisesRegex(ValueError, "Invalid candidate"):
            audit.measure(self.text, self.rule, self.author, self.question)

    def test_coverage_and_reproduction(self):
        report = audit.report()
        self.assertEqual(report.count("### "), 7)
        self.assertEqual(report.count("**different**"), 4)
        self.assertIn("12 of 16 criteria", report)
        committed = audit.DOCS / "AUTHORED_COMPARISON.md"
        self.assertEqual(report, committed.read_text(encoding="utf-8"))
