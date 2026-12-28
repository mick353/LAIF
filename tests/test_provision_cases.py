"""Verify the boundary between provisional case discovery and issued evidence."""
import unittest
from unittest.mock import Mock, patch

from scripts import laif_provision_cases as cases
from scripts import laif_sentence_read as numbered


class ProvisionCaseTests(unittest.TestCase):
    def setUp(self):
        self.passage = ("The panel refunds duplicate fees. It must withhold refunds for a waiver previously accepted. "
                        "It acknowledges all submissions.")
        self.spans = numbered.segments(self.passage)
        self.source = {"start_offset": 40, "start_line": 3}
        self.positive = self.witness(1, "refunds duplicate fees", "EXPLICIT")
        self.negative = self.witness(2, "must withhold refunds for a waiver previously accepted", "CONTRARY")

    def witness(self, item, words, direction):
        return cases.source_witness(item, words, direction, self.passage, self.source, self.spans)

    def apply(self, reading, candidates, answer):
        result = {"reading": reading}
        cases.apply_contrast(result, answer, candidates, self.passage, self.source, self.spans)
        return result["reading"]

    def test_a_new_direction_requires_an_exact_quote_in_its_nominated_item(self):
        initial = {"label": "EXPLICIT", "witnesses": [self.positive]}
        candidates = {"2": ["CONTRARY"]}
        invalid = self.apply(initial, candidates, {
            "2": {"reason": "Copied from a different sentence.", "gives": "", "removes": "acknowledges all submissions"},
        })
        self.assertEqual(invalid, initial)
        actual = self.apply(initial, candidates, {
            "2": {"reason": "A case where the refund must be withheld.", "gives": "", "removes": self.negative["exact_quote"]},
        })
        self.assertEqual(actual["label"], "MIXED")
        self.assertEqual(actual["witnesses"], [self.positive, self.negative])
        self.assertEqual(actual["witnesses"][1]["extracted_line"], 3)

    def test_identical_words_cannot_be_the_only_proof_of_both_directions(self):
        initial = {"label": "EXPLICIT", "witnesses": [self.positive]}
        result = self.apply(initial, {"1": ["CONTRARY"]}, {
            "1": {"reason": "Unfounded extra direction", "gives": "", "removes": self.positive["exact_quote"]},
        })
        self.assertEqual(result["label"], "EXPLICIT")
        self.assertEqual(result["witnesses"], [self.positive])

    def test_missing_wording_does_not_become_a_polarity(self):
        current = {"label": "UNRESOLVED", "witnesses": []}
        register = [
            {"anchor": 2, "anchor_words": "fabricated condition", "relation": "BLOCKS"},
            {"anchor": 1, "anchor_words": "refunds duplicate fees", "relation": "ENABLES"},
        ]
        earlier = {"selection": {"rules_out": [2, 8]}, "witnesses": []}
        result = cases.candidate_items(register, earlier, current, self.passage, self.source, self.spans)
        self.assertEqual(result, {"1": ["EXPLICIT"], "2": ["CONTRARY"]})
        self.assertIsNone(self.witness(2, "fabricated condition", "CONTRARY"))

    def test_every_item_is_checked_for_a_missing_direction(self):
        current = {"label": "EXPLICIT", "witnesses": [self.positive]}
        register = [{"anchor": 1, "anchor_words": "refunds duplicate fees", "governing_items": [2],
                     "relation": "ENABLES"}]
        earlier = {"selection": {}, "witnesses": [self.positive]}
        result = cases.candidate_items(register, earlier, current, self.passage, self.source, self.spans)
        self.assertEqual(result, {"1": ["CONTRARY"], "2": ["CONTRARY"], "3": ["CONTRARY"]})

    def test_contrast_cannot_introduce_an_unnominated_direction(self):
        initial = {"label": "UNRESOLVED", "witnesses": []}
        result = self.apply(initial, {"2": ["EXPLICIT"]}, {
            "2": {"reason": "This sentence separately denies a refund.", "gives": "", "removes": self.negative["exact_quote"]},
        })
        self.assertEqual(result, initial)

    def test_partial_recovery_compares_cases_before_issuing_a_firm_label(self):
        result = {"reading": {"label": "EXPLICIT", "witnesses": [self.positive]}, "usage": {},
                  "provision_cases": {"candidates": {"1": ["EXPLICIT"], "2": ["CONTRARY"]},
                                      "prior_reading": {"label": "UNRESOLVED", "witnesses": []}}}
        items = [{"n": i, "text": self.passage[a:b]} for i, (a, b) in enumerate(self.spans, 1)]
        model_result = {"2": {"reason": "The second case lacks an operative denial.", "gives": "", "removes": ""}}
        with patch.object(cases.operative, "read_answer", return_value=(model_result, {})) as check:
            cases.compare_partial(result, items, {"function": "Return a fee."}, [], self.passage,
                                  self.source, self.spans, Mock())
        self.assertIn("verified_case", check.call_args.args[1]["prompt"])
        self.assertEqual(result["reading"]["label"], "REVIEW")
        self.assertEqual(result["reading"]["witnesses"], [self.positive])

    def test_an_unsupported_addition_does_not_displace_existing_evidence(self):
        previous = {"label": "EXPLICIT", "witnesses": [self.positive]}
        result = {"reading": {"label": "MIXED", "witnesses": [self.positive, self.negative]}, "usage": {},
                  "provision_cases": {"prior_reading": previous}}
        verdict = {"case_2": {"established": False, "operative_words": "", "reason": "A different obligation."}}
        with patch.object(cases.operative, "read_answer", return_value=(verdict, {})):
            cases.verify_additions(result, self.passage, {"function": "Return a fee."}, [], Mock())
        self.assertEqual(result["reading"], previous)
        self.assertEqual(result["provision_cases"]["new_case_proofs"], verdict)


if __name__ == "__main__":
    unittest.main()
