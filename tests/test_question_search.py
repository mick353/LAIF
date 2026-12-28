"""Passage discovery must never silently turn layout changes into evidence of support."""
from hashlib import sha256
from pathlib import Path
import unittest

from laif_engine.evidence_search import passages
from scripts.laif_auto_criteria import judge, markdown


class QuestionSearch(unittest.TestCase):
    def check(self, text):
        result = judge(text)
        self.assertEqual(len(result["review_questions"]), 8)
        for question in result["review_questions"]:
            spans = question["locations"]
            self.assertEqual(len(spans), question["candidate_count"])
            self.assertEqual(len(set(map(tuple, spans))), len(spans))
            for a, b in spans:
                self.assertTrue(0 <= a < b <= len(text))
            for p in question["passages"]:
                self.assertIn([p["start_char"], p["end_char"]], spans)
                for q in (p, p.get("context_after", p)):
                    quote = text[q["start_char"]:q["end_char"]]
                    self.assertEqual(quote, q["exact_quote"])
                    self.assertEqual(q["quote_sha256"], sha256(quote.encode()).hexdigest())
        return result

    def test_wrapped_right_and_following_exception(self):
        text = ("🛶\r\n\r\n1. A recipient may request an explanation\r\nof the decision in writing.\r\n"
                "2. This excludes emergency orders.\r\n3. A separate review is available.")
        result = self.check(text)
        lead = result["review_questions"][0]["passages"][0]
        self.assertEqual(lead["extracted_line"], 3)
        self.assertEqual(lead["exact_quote"], text.split("\r\n\r\n")[1].split("\r\n2.")[0])
        self.assertTrue(lead["context_after"]["exact_quote"].endswith("available."))
        self.assertFalse(result["criteria"][0]["components"][0]["supported"])

    def test_keep_structure_and_pagination(self):
        for join in ("\n\n", "\r\n \r\n", "\f", "\n<!-- PDF page 5 -->\n", "\n• ", "\n(a) ", "\n# Heading\n"):
            text = "The decision requires" + join + "an explanation."
            with self.subTest(join=join):
                self.assertFalse(any("decision" in text[a:b] and "explanation" in text[a:b]
                                     for a, b, _ in passages(text)))

    def test_rank_to_end_and_deduplicate(self):
        filler = "A decision requires an explanation.\n"
        text = filler * 180 + "Affected people can obtain an explanation of the decision and its limitations."
        row = self.check(text)["review_questions"][0]
        self.assertEqual(row["candidate_count"], 181)
        self.assertEqual(len(row["passages"]), 2)
        self.assertTrue(any(p["extracted_line"] == 181 for p in row["passages"]))

    def test_rendering_preserves_raw_diagnostics_and_gates(self):
        text = "Providers must explain the decision."
        result = self.check(text)
        report = "\n".join(markdown(result))
        self.assertIn("Not yet judged", report)
        self.assertIn("Questions to resolve", report)
        self.assertIn("Passages to inspect", report)
        self.assertIn("PARTIAL_SUPPORT", str(result["criteria"]))
        self.assertNotIn("PARTIAL_SUPPORT", report)
        blocked = judge(text, evidence_eligible=False)
        self.assertEqual(blocked["review_questions"], [])
        self.assertNotIn(text, "\n".join(markdown(blocked)))
        self.assertIn("SOURCE_VERIFICATION_REQUIRED", "\n".join(markdown(blocked)))

    def test_real_retained_wrapped_provision(self):
        text = (Path(__file__).resolve().parents[1] / "docs/verified/raw/eu_ai_act_2024_1689.md").read_text(encoding="utf8")
        start = text.index("1. Any affected person subject to a decision")
        row = self.check(text)["review_questions"][0]
        lead = next(p for p in row["passages"] if p["start_char"] == start)
        self.assertIn("the main elements of the decision taken.", lead["exact_quote"])
        self.assertIn("2. Paragraph 1", lead["context_after"]["exact_quote"])
        self.assertIn("3. This Article", lead["context_after"]["exact_quote"])

    def test_large_sentence_is_flagged(self):
        spans = list(passages("A decision " * 400))
        self.assertGreater(len(spans), 1)
        self.assertTrue(all(cut and b-a <= 1600 for a, b, cut in spans))
