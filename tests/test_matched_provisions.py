"""Check semantic vetoes and exact atom locations for opposing provisions."""
import json
import unittest
from unittest.mock import patch

from scripts import laif_matched_provisions as matched
from scripts import laif_provision_cases as cases
from scripts import laif_sentence_read as numbered


class MatchedProvisionTests(unittest.TestCase):
    def setUp(self):
        self.text = "Except for an affirmed denial, the agency shall state the grounds for its decision."
        self.source = {"start_offset": 21, "start_line": 4}
        self.spans = numbered.segments(self.text)

    def row(self, positive, negative):
        return {"provision": {"item": 1, "words": positive, "actor_operation_scope": "Agency gives reasons.",
                              "linked_items": []},
                "exclusion": {"item": 1, "words": negative, "actor_operation_scope": "Agency may omit reasons.",
                              "linked_items": []}}

    def test_two_atoms_in_one_sentence_are_distinct_source_evidence(self):
        provision = "the agency shall state the grounds for its decision"
        exclusion = "Except for an affirmed denial"
        claims = matched.extracted_claims(self.row(provision, exclusion), self.text, self.source, self.spans)
        self.assertEqual([w["exact_quote"] for w in claims], [provision, exclusion])
        self.assertEqual(claims[1]["start_offset"], 21)
        report = matched.apply_checked_claims(
            {"label": "UNRESOLVED", "witnesses": []},
            {"a": claims[0], "b": claims[1]},
            {"a": {"classification": "PROVIDES", "scope": "General obligation"},
             "b": {"classification": "WITHHOLDS", "scope": "Previously affirmed decision"}},
        )
        self.assertEqual(report["label"], "MIXED")

    def test_typography_resolution_reports_original_characters_and_exact_offsets(self):
        text = "The subject’s data must be supplied. The agency may omit a non‑public annex."
        spans = numbered.segments(text)
        witness = matched.bind_words(1, "subject's data", "EXPLICIT", text, self.source, spans)
        self.assertEqual(witness["exact_quote"], "subject’s data")
        start = witness["start_offset"] - self.source["start_offset"]
        end = witness["end_offset"] - self.source["start_offset"]
        self.assertEqual(text[start:end], witness["exact_quote"])
        self.assertIsNone(matched.bind_words(1, "subject's records", "EXPLICIT", text, self.source, spans))

    def test_unrelated_documents_do_not_become_a_mixed_explanation(self):
        claims = matched.extracted_claims(self.row("shall state the grounds", "Except for an affirmed denial"),
                                          self.text, self.source, self.spans)
        previous = {"label": "MIXED", "witnesses": claims}
        report = matched.apply_checked_claims(previous, {"a": claims[0], "b": claims[1]}, {
            "a": {"classification": "OTHER_EFFECT", "scope": "Only document access"},
            "b": {"classification": "OTHER_EFFECT", "scope": "Only document access"},
        })
        self.assertEqual(report["label"], "UNRESOLVED")
        self.assertEqual(report["witnesses"], [])

    def test_one_undivided_excerpt_cannot_alone_verify_both_directions(self):
        self.assertEqual(matched.extracted_claims(self.row(self.text, self.text), self.text, self.source, self.spans), [])
        claims = [cases.source_witness(1, self.text, direction, self.text, self.source, self.spans)
                  for direction in ("EXPLICIT", "CONTRARY")]
        previous = {"label": "REVIEW", "witnesses": []}
        report = matched.apply_checked_claims(previous, {"a": claims[0], "b": claims[1]}, {
            "a": {"classification": "PROVIDES", "scope": "Ordinary duty"},
            "b": {"classification": "WITHHOLDS", "scope": "Stated special case"},
        })
        self.assertEqual(report["label"], "REVIEW")

    def test_an_independent_opposite_classification_does_not_add_a_direction(self):
        witness = cases.source_witness(1, "the agency shall state the grounds", "CONTRARY",
                                       self.text, self.source, self.spans)
        previous = {"label": "UNRESOLVED", "witnesses": []}
        checked = {"a": {"classification": "PROVIDES", "scope": "Ordinary duty"}}
        self.assertEqual(matched.apply_checked_claims(previous, {"a": witness}, checked), previous)

    def test_nested_quotes_alone_do_not_verify_two_opposed_cases(self):
        wide = cases.source_witness(1, self.text, "EXPLICIT", self.text, self.source, self.spans)
        inner = cases.source_witness(1, "Except for an affirmed denial", "CONTRARY",
                                     self.text, self.source, self.spans)
        result = matched.apply_checked_claims({"label": "REVIEW", "witnesses": []}, {"a": wide, "b": inner}, {
            "a": {"classification": "PROVIDES", "scope": "Ordinary rule"},
            "b": {"classification": "WITHHOLDS", "scope": "Proposed departure"},
        })
        self.assertEqual(result["label"], "REVIEW")

    def test_the_scope_checker_sees_only_missing_references_linked_to_a_claim(self):
        witness = cases.source_witness(1, "shall state the grounds", "EXPLICIT",
                                       self.text, self.source, self.spans)
        candidates = {"operation_1": {**witness, "linked_source_items": [2]}}
        gaps = {"2": [{"text": "paragraph 6"}], "3": [{"text": "paragraph 10"}]}
        answer = {"operation_1": {"classification": "UNCERTAIN", "scope": "Requires paragraph 6.", "item": 1}}
        with patch.object(matched.operative, "read_answer", return_value=(answer, {})):
            replies, requests, _ = matched.validate_candidates([], {}, "", [], candidates, object(),
                                                                 reference_gaps=gaps)
        proposal = json.loads(requests[0]["prompt"])["proposed"]["operation_1"]
        self.assertEqual(proposal["unresolved_references"], ["paragraph 6"])
        self.assertEqual(proposal["quote"], "shall state the grounds")
        self.assertNotIn("direction", proposal)
        self.assertEqual(replies, answer)


if __name__ == "__main__":
    unittest.main()
