"""Check source linkage, opposite effects and exact context witnesses."""
import json
import unittest
from unittest.mock import Mock, patch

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

    def test_all_one_sided_findings_search_the_missing_direction(self):
        self.assertEqual(set(linked.directions_to_search("EXPLICIT", audit=False)), {"REMOVES"})
        self.assertEqual(set(linked.directions_to_search("CONTRARY", audit=False)), {"GRANTS"})
        for label in ("UNRESOLVED", "REVIEW", "MIXED"):
            self.assertEqual(set(linked.directions_to_search(label, audit=False)), {"GRANTS", "REMOVES"})
        self.assertEqual(set(linked.directions_to_search("EXPLICIT", audit=True)), {"GRANTS", "REMOVES"})

    def test_scoped_exception_requires_a_cited_condition_from_its_own_list(self):
        text = ("A provider must obtain approval, except for:\n"
                "(A) emergency repairs; or\n(B) reversible adjustments.\n"
                "(3) The provider must file an annual return.")
        spans = linked.spans_for(text)
        items = [{"n": i, "text": text[a:b]} for i, (a, b) in enumerate(spans, 1)]
        self.assertEqual(linked.list_children(items, 2), [3, 5])
        candidate = cases.source_witness(2, "except for:", "EXPLICIT", text, self.source, spans)
        for context_items, expected in (([1, 2], False), ([1, 2, 3], True), ([1, 2, 6], False)):
            proposals = {"clause": candidate}
            decisions = {"clause": {"relation": "REMOVES", "scope": "Scope uncertain.", "context_items": [2]}}
            reply = {"scoped_1": {"relation": "REMOVES", "scope": "Approval waived.", "context_items": context_items}}
            with patch.object(linked.operative, "read_answer", return_value=(reply, {})) as ask:
                linked.recheck_exceptions(items, {"function": "Prior approval"}, "", [], {}, proposals, decisions,
                                          self.prior, text, self.source, spans, Mock(), audit=False)
            payload = json.loads(ask.call_args.args[1]["prompt"])
            self.assertEqual(payload["candidate_clauses"]["scoped_1"]["linked_items"], [1, 3, 5])
            self.assertEqual("scoped_1" in decisions, expected)

    def test_reference_waiver_recheck_uses_full_clause_and_does_not_accept_a_neighbor(self):
        text = "Class B operators need not complete the field demonstration under section 8 if certified."
        spans = linked.spans_for(text)
        items = [{"n": 1, "text": text}]
        candidate = cases.source_witness(1, "need not complete the field demonstration", "CONTRARY",
                                         text, self.source, spans)
        for relation, expected in (("REMOVES", True), ("OTHER", False), ("NEEDS_SOURCE", False)):
            proposals = {"clause": candidate}
            decisions = {"clause": {"relation": "NEEDS_SOURCE", "scope": "", "context_items": []}}
            reply = {"scoped_1": {"relation": relation, "scope": "Conditional field waiver.", "context_items": [1]}}
            with patch.object(linked.operative, "read_answer", return_value=(reply, {})) as ask:
                linked.recheck_exceptions(items, {"function": "Field evaluation"}, "", [], {}, proposals, decisions,
                                          self.prior, text, self.source, spans, Mock(), audit=True)
            payload = json.loads(ask.call_args.args[1]["prompt"])
            self.assertEqual(payload["candidate_clauses"]["scoped_1"]["operative_words"], text)
            self.assertEqual("scoped_1" in decisions, expected)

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

    def test_reader_checks_an_earlier_one_sided_answer_without_a_specific_scope_rule(self):
        text = ("An operator must review live performance against actual outcomes. "
                "Simulation-only pilots are expressly exempt from live performance review.")
        spans = linked.spans_for(text)
        grant = cases.source_witness(1, text[slice(*spans[0])], "EXPLICIT", text, self.source, spans)
        earlier = {"source": self.source, "reading": {"label": "EXPLICIT", "witnesses": [grant]},
                   "method": {"request_sha256": "before", "system_prompt_sha256": "before"}, "usage": {}}
        omission = text[slice(*spans[1])]
        inventory = {"operations": [{"item": 2, "words": omission, "linked_items": [1],
                                     "actor_operation_scope": "Pilots are exempt."}]}
        verifier = {"operation_1": {"relation": "REMOVES", "scope": "The exemption is explicit.",
                                    "context_items": [1]}}
        reconciliation = {
            "evidence_1": {"relation": "GRANTS", "scope": "Operating systems must be reviewed.", "context_items": [1]},
            "evidence_2": {"relation": "REMOVES", "scope": "Pilot systems are exempt.", "context_items": [1, 2]},
        }
        with (patch.object(linked.matched, "read_with_backend", return_value=earlier),
              patch.object(linked.reader, "read_passage", return_value=(text, text, self.source)),
              patch.object(linked.effects, "source_context", return_value=([], {})),
              patch.object(linked.operative, "read_answer",
                           side_effect=[(inventory, {}), (verifier, {}), (reconciliation, {})]) as ask):
            result = linked.read_with_backend("source.txt", "A.2.1", Mock())
        self.assertEqual(result["reading"]["label"], "MIXED")
        first = json.loads(ask.call_args_list[0].args[1]["prompt"])
        self.assertEqual(first["requested_effect"], linked.SEARCHES["REMOVES"])

    def test_live_path_scope_reaches_discovery_and_verification(self):
        text = ("Service operators shall run a marked signal through the operational chain. "
                "Each downstream station shall relay the signal on its normal path. "
                "This test replaces the ordinary weekly exercise.")
        earlier = {"source": self.source, "reading": self.prior,
                   "method": {"request_sha256": "before", "system_prompt_sha256": "before"}, "usage": {}}
        operation = "Service operators shall run a marked signal through the operational chain."
        positive = {"operations": [{"item": 1, "words": operation, "linked_items": [2],
                                    "actor_operation_scope": "Operators exercise the real relay chain."}]}
        verified = {"operation_1": {"relation": "GRANTS", "scope": "Mandatory production-path test.",
                                    "context_items": [1, 2]}}
        reconciliation = {"evidence_1": verified["operation_1"]}
        with (patch.object(linked.matched, "read_with_backend", return_value=earlier),
              patch.object(linked.reader, "read_passage", return_value=(text, text, self.source)),
              patch.object(linked.effects, "source_context", return_value=([], {})),
              patch.object(linked.operative, "read_answer",
                           side_effect=[(positive, {}), ({"operations": []}, {}), (verified, {}),
                                        (reconciliation, {})]) as ask):
            result = linked.read_with_backend("source.txt", "A.2.1", Mock())
        self.assertEqual(result["reading"]["label"], "EXPLICIT")
        self.assertEqual(len(ask.call_args_list), 4)
        for call in ask.call_args_list:
            payload = json.loads(call.args[1]["prompt"])
            self.assertEqual(payload["function"], linked.LIVE_TEST_FUNCTION)
            self.assertEqual(payload["scope_test"], linked.LIVE_TEST_SCOPE)
        self.assertIn(operation, result["reading"]["witnesses"][0]["exact_quote"])

    def test_overlapping_prior_is_removed_only_when_recheck_cites_verified_direction(self):
        text = ("An operator may start service only after a field check, "
                "unless the same check was performed during the preceding quarter.")
        spans = linked.spans_for(text)
        items = [{"n": i, "text": text[a:b]} for i, (a, b) in enumerate(spans, 1)]
        positive = cases.source_witness(1, text[slice(*spans[0])], "EXPLICIT", text, self.source, spans)
        prior = {**positive, "direction": "CONTRARY", "start_offset": self.source["start_offset"],
                 "end_offset": self.source["start_offset"] + len(text), "exact_quote": text}
        previous = {"label": "CONTRARY", "witnesses": [prior]}
        candidates = {"operation_1": positive}
        decisions = {"operation_1": {"relation": "GRANTS", "scope": "A test is essential.", "context_items": [1, 2]}}
        for relation, citations, discarded in (
            ("GRANTS", [1, 2], True), ("GRANTS", [2], False), ("NEEDS_SOURCE", [1, 2], False),
        ):
            reply = {"prior_1": {"relation": relation, "scope": "Different timing.", "context_items": citations}}
            with patch.object(linked.operative, "read_answer", return_value=(reply, {})) as ask:
                updated, trace, _, _ = linked.resolve_prior_overlap(
                    items, {"function": "Field testing"}, "", [], {}, previous,
                    candidates, decisions, self.source, spans, Mock())
            payload = json.loads(ask.call_args.args[1]["prompt"])
            self.assertEqual(payload["verified_alternatives"]["prior_1"][0]["operative_words"], positive["exact_quote"])
            self.assertEqual(trace["discarded"], [prior] if discarded else [])
            reading = linked.select_checked(updated, candidates, decisions, text, self.source, spans, audit=False)
            self.assertEqual(reading["label"], "EXPLICIT" if discarded else "REVIEW")
