"""Check source linkage, opposite effects and exact context witnesses."""
import unittest

from scripts import laif_linked_operations as linked
from scripts import laif_provision_cases as cases


class LinkedOperationTests(unittest.TestCase):
    def test_publisher_inline_markers_preserve_source_offsets(self):
        text = "The registrar may amend the notice.(2) The inspector cannot revise it.[9/2026](3A) It may be withdrawn."
        spans = linked.spans_for(text)
        self.assertEqual(len(spans), 3)
        self.assertEqual("".join(text[a:b] for a, b in spans), text)
        self.assertTrue(text[spans[2][0]:].startswith("(3A)"))

    def test_referential_clause_keeps_its_own_source_location(self):
        text = "The inspector cannot revise the record, which the panel may amend."
        spans = linked.spans_for(text)
        self.assertEqual([text[a:b] for a, b in spans],
                         ["The inspector cannot revise the record, ", "which the panel may amend."])

    def setUp(self):
        self.text = ("On receiving a permitted application, the central panel shall:\n"
                     "correct the controlling record. The inspector cannot correct the controlling record.")
        self.source = {"start_offset": 100, "start_line": 3}
        self.spans = linked.spans_for(self.text)
        self.prior = {"label": "UNRESOLVED", "witnesses": []}

    def witness(self, n, direction, words):
        return cases.source_witness(n, words, direction, self.text, self.source, self.spans)

    def test_verified_governing_source_is_preserved_without_creating_a_direction(self):
        grant = self.witness(2, "EXPLICIT", "correct the controlling record")
        report = linked.select_checked(self.prior, {"a": grant}, {
            "a": {"relation": "GRANTS", "scope": "A central panel acts on a permitted application.",
                  "context_items": [1]},
        }, self.text, self.source, self.spans, audit=True)
        self.assertEqual(report["label"], "EXPLICIT")
        self.assertIn("shall:\ncorrect the controlling record.", report["witnesses"][0]["exact_quote"])
        self.assertEqual(report["witnesses"][0]["operative_offsets"], [grant["start_offset"], grant["end_offset"]])
        self.assertIn("shall:", report["supporting_context"][0]["exact_quote"])
        self.assertEqual(report["supporting_context"][0]["supports_operation"],
                         [grant["start_offset"], grant["end_offset"]])

    def test_a_missing_governing_reference_is_held_for_review(self):
        grant = self.witness(2, "EXPLICIT", "correct the controlling record")
        report = linked.select_checked(self.prior, {"a": grant}, {
            "a": {"relation": "NEEDS_SOURCE", "scope": "The governing provision is missing.", "context_items": []},
        }, self.text, self.source, self.spans, audit=False)
        self.assertEqual(report["label"], "REVIEW")
        self.assertFalse(report["witnesses"])

    def test_badly_copied_words_supply_only_a_candidate_source_unit(self):
        proposed = linked.unpack({"operations": [{"item": 2, "words": "not copied from the record",
                                                   "actor_operation_scope": "Correction", "linked_items": [1]}]},
                                "EXPLICIT", self.text, self.source, self.spans)
        self.assertEqual(proposed[0]["exact_quote"], "correct the controlling record.")
        report = linked.select_checked(self.prior, {"a": proposed[0]}, {
            "a": {"relation": "OTHER", "scope": "Different scope", "context_items": []},
        }, self.text, self.source, self.spans, audit=True)
        self.assertEqual(report["label"], "UNRESOLVED")
        self.assertEqual(report["witnesses"], [])

    def test_two_actors_with_opposite_powers_require_separate_operative_words(self):
        grant = self.witness(2, "EXPLICIT", "correct the controlling record")
        refusal = self.witness(3, "CONTRARY", "cannot correct the controlling record")
        report = linked.select_checked(self.prior, {"a": grant, "b": refusal}, {
            "a": {"relation": "GRANTS", "scope": "The central panel can act.", "context_items": [1]},
            "b": {"relation": "REMOVES", "scope": "The inspector is barred.", "context_items": []},
        }, self.text, self.source, self.spans, audit=True)
        self.assertEqual(report["label"], "MIXED")
        self.assertEqual([w["direction"] for w in report["witnesses"]], ["EXPLICIT", "CONTRARY"])
        self.assertTrue(linked.matched.has_separate_directions(report["witnesses"]))
