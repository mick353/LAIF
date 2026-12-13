import unittest
from unittest.mock import Mock, patch

from scripts import laif_rule_branches as branches


class RuleBranchTests(unittest.TestCase):
    def setUp(self):
        self.passage = "Every petition, other than a sealed request, is referred to the review panel."
        self.source = {"start_offset": 22, "start_line": 3}
        self.spans = [(0, len(self.passage))]
        self.items = [{"n": 1, "text": self.passage}]
        self.rule = "is referred to the review panel"
        self.exclusion = "other than a sealed request"

    def propose(self, **cases):
        proposals = {}
        for direction, phrase in cases.items():
            raw = {name: [] for name in branches.inventory.GROUPS}
            raw["operative_rules"] = [{"item": 1, "anchor": phrase, "citations": [1]}]
            witnesses = branches.inventory.nominations(raw, self.passage, self.source, self.spans)
            if witnesses:
                proposals.update({f"case_{len(proposals) + 1}": branches.directional_proposals(witnesses, {
                    "case_1": {"effect": direction, "entailed": True, "description": "A defined case.", "citations": [1]}
                }, len(self.items))["case_1"]})
        return proposals

    def read(self, proposals, *effects):
        checks = {name: {"effect": effect, "entailed": effect != "OTHER", "citations": [1],
                         "description": "The clause supplies this outcome for the stated class."}
                  for name, effect in zip(proposals, effects, strict=True)}
        return branches.accepted_reading(proposals, checks, self.items, self.passage, self.source, self.spans)

    def test_split_sentence_keeps_distinct_anchors_and_shared_governing_text(self):
        proposals = self.propose(GRANTS=self.rule, REMOVES=self.exclusion)
        result = self.read(proposals, "GRANTS", "REMOVES")
        self.assertEqual(result["label"], "MIXED")
        self.assertEqual({w["exact_quote"] for w in result["witnesses"]}, {self.rule, self.exclusion})
        for w in result["witnesses"]:
            self.assertEqual(self.passage[w["start_offset"] - 22:w["end_offset"] - 22], w["exact_quote"])
        self.assertEqual({w["exact_quote"] for w in result["supporting_context"]}, {self.passage})
        self.assertEqual({tuple(w["supports_operation"]) for w in result["supporting_context"]},
                         {branches.reconciled.anchor(w) for w in result["witnesses"]})

    def test_non_verbatim_anchor_and_unconfirmed_exclusion_do_not_create_an_effect(self):
        proposals = self.propose(GRANTS=self.rule, REMOVES="except for a sealed request")
        self.assertEqual(len(proposals), 1)
        self.assertEqual(self.read(proposals, "GRANTS")["label"], "EXPLICIT")
        proposals = self.propose(GRANTS=self.rule, REMOVES=self.exclusion)
        self.assertEqual(self.read(proposals, "GRANTS", "OTHER")["label"], "EXPLICIT")

    def test_verified_narrower_superset_of_effects_can_replace_broad_old_anchor(self):
        earlier = branches.reconciled.discover({"cases": [{
            "item": 1, "effect": "GRANTS", "claim": "Petitions are referred.", "citations": [1]
        }]}, self.passage, self.source, self.spans)
        broad = {"label": "EXPLICIT", "witnesses": [earlier["case_1"]["witness"]]}
        new = self.propose(GRANTS=self.rule, REMOVES=self.exclusion)
        self.assertEqual(branches.merge(self.read(new, "GRANTS", "REMOVES"), broad)["label"], "MIXED")
        opposite_only = self.propose(REMOVES=self.exclusion)
        self.assertEqual(branches.merge(self.read(opposite_only, "REMOVES"), broad)["label"], "REVIEW")

    def test_rejected_lead_does_not_abort_independent_source_checks(self):
        checked = {"reading": {"label": "UNRESOLVED", "witnesses": []}}
        error = ValueError("The judgement lacks the required direction of quoted evidence.")
        backend = Mock()
        with patch.object(branches.reconciled, "read_with_backend", side_effect=error), patch.object(
                branches.verified, "read_with_backend", return_value=checked) as fallback:
            result, reason = branches.initial_reading("source", "G.1.0", backend, 1, 2, span=None)
        self.assertEqual(result, checked)
        self.assertEqual(reason, f"ValueError: {error}")
        fallback.assert_called_once_with("source", "G.1.0", backend, 1, 2, span=None)

    def test_unrelated_source_failure_is_still_reported(self):
        with patch.object(branches.reconciled, "read_with_backend", side_effect=ValueError("Bad selection")), patch.object(
                branches.verified, "read_with_backend") as fallback:
            with self.assertRaisesRegex(ValueError, "Bad selection"):
                branches.initial_reading("source", "G.1.0", Mock(), 1, 2, span=None)
        fallback.assert_not_called()

    def test_invalid_lead_proof_is_discarded_before_fresh_checks(self):
        with patch.object(branches.reconciled, "read_with_backend",
                          side_effect=ValueError("The verifier returned an invalid proof.")), patch.object(
                branches.verified, "read_with_backend", return_value={"reading": {}}):
            result, reason = branches.initial_reading("source", "Q1.0", Mock(), 1, 2, span=None)
        self.assertEqual(result, {"reading": {}})
        self.assertIn("invalid proof", reason)

    def test_full_group_checks_unselected_items_once_in_bounded_batches(self):
        phrases = [f"Clause {n} applies." for n in range(14)]
        passage = "\n".join(phrases)
        items = [{"n": n, "text": text} for n, text in enumerate(phrases, 1)]
        spans = [(passage.index(text), passage.index(text) + len(text)) for text in phrases]
        found = {key: [] for key in branches.inventory.GROUPS}
        nominations = {"case_1": {"witness": {"segment": 2}}}

        def batches():
            return list(branches.coverage_batches(found, nominations, items, passage, self.source, spans))

        self.assertEqual(batches(), [])
        found["operative_rules"] = [{}] * branches.inventory.GROUPS["operative_rules"]
        groups = batches()
        self.assertEqual([len(g) for g in groups], [5, 5, 3])
        self.assertEqual([r["witness"]["segment"] for g in groups for r in g.values()],
                         [n for n in range(1, 15) if n != 2])

    def test_invalid_unicode_description_cannot_supply_evidence_or_break_receipt(self):
        rejected = []
        bad = {"description": "invalid\ud800", "effect": "GRANTS", "entailed": True, "citations": [1]}
        good = dict(bad, description="Narrow term")
        result = branches.valid_descriptions({"case_1": bad, "case_2": good}, rejected)
        self.assertEqual(result, {"case_1": {}, "case_2": good})
        self.assertEqual(rejected, ["case_1"])
        branches.reader.encoded(result)

    def test_repair_requires_complete_independent_operations_and_agreement(self):
        grant = {"segment": 1, "direction": "EXPLICIT"}
        withdrawal = {"segment": 2, "direction": "CONTRARY"}
        earlier = {"label": "EXPLICIT", "witnesses": [grant, dict(grant, segment=2)]}
        checked = {"label": "MIXED", "witnesses": [grant, withdrawal]}
        answer = {"item_1": "EXPLICIT", "item_2": "CONTRARY"}
        prior = {"label": "EXPLICIT"}
        result = branches.repair_collision(prior, checked, earlier, [answer, answer], 2)
        self.assertEqual(result["label"], "MIXED")
        self.assertEqual(result["resolved_conflict"], prior)
        for second in ({}, dict(answer, item_2="OTHER"), dict(answer, item_1="CONTRARY")):
            self.assertIs(branches.repair_collision(prior, checked, earlier, [answer, second], 2), prior)
        ambiguous = dict(checked, witnesses=[grant, dict(withdrawal, segment=1)])
        self.assertIs(branches.repair_collision(prior, ambiguous, earlier, [answer, answer], 2), prior)

    def test_recovered_context_keeps_full_source_and_precise_anchor(self):
        witness = self.propose(REMOVES=self.exclusion)["case_1"]["witness"]
        base = {"label": "UNRESOLVED", "witnesses": []}
        result = branches.merge_recovered(base, [witness], self.passage, self.source, self.spans)
        self.assertEqual(result["witnesses"], [witness])
        context, = result["supporting_context"]
        self.assertEqual(context["exact_quote"], self.passage)
        self.assertEqual(context["supports_operation"], [witness["start_offset"], witness["end_offset"]])
        opposing = self.propose(GRANTS=self.rule)["case_1"]["witness"]
        mixed = branches.merge_recovered({"label": "EXPLICIT", "witnesses": [opposing]},
                                        [witness], self.passage, self.source, self.spans)
        self.assertEqual(mixed["supporting_context"], [])

    def test_list_inheritance_requires_consensus_and_a_flat_continuous_sequence(self):
        text = "The waiver covers:\n(a) older leases;\n(b) short leases."
        spans = [(text.index(line), text.index(line) + len(line)) for line in text.splitlines()]
        def witness(i, direction):
            a, b = spans[i-1]
            return branches.cases.source_witness(i, text[a:b], direction, text, self.source, spans)
        grant, child = witness(1, "EXPLICIT"), witness(2, "CONTRARY")
        reading = {"label": "MIXED", "witnesses": [grant, child]}
        roles = dict.fromkeys(("item_1", "item_2", "item_3"), "SUPPLIES")
        batches = [{"item_2": {"witness": child}}]
        def locate(second, groups=batches, passage=text):
            return branches.list_conflict(reading, [roles, second], groups, passage, self.source, spans)
        self.assertIsNone(locate(dict(roles, item_2="WITHDRAWS")))
        self.assertIsNone(locate(roles, []))
        self.assertIsNone(locate(roles, passage=text.replace("(b)", "(c)")))
        conflict = locate(roles)
        for choice in ({}, {"item_2": "INHERITS", "item_3": "SEPARATE"}):
            result = branches.resolve_list(reading, conflict, choice, text, self.source)
            self.assertEqual(result["label"], "REVIEW")
        agreed = {"item_2": "INHERITS", "item_3": "INHERITS"}
        result = branches.resolve_list(reading, conflict, agreed, text, self.source)
        self.assertEqual(result["label"], "EXPLICIT")
        self.assertEqual(result["supporting_context"][0]["exact_quote"], text)
        self.assertEqual(result["resolved_conflict"], reading)

    def test_full_item_check_requires_two_votes_and_no_borrowed_condition(self):
        text = "During closure, a clinic can defer visits.\nNo deferral for urgent care."
        spans = [(0, text.index("\n")), (text.index("\n")+1, len(text))]
        first = branches.cases.source_witness(1, "can defer visits", "EXPLICIT", text, self.source, spans)
        second = branches.cases.source_witness(2, "No deferral", "CONTRARY", text, self.source, spans)
        reading = {"label": "CONTRARY", "witnesses": [second]}
        roles = {"item_1": "SUPPLIES", "item_2": "WITHDRAWS"}
        proposals = {"x": {"witness": first, "proposal": {"effect": "GRANTS", "citations": [1], "item": 1}}}
        def select(other):
            return branches.disputed_phrases(reading, [roles, other], proposals, {"x": {"effect": "OTHER"}},
                                              spans, self.source)
        self.assertFalse(select(dict(roles, item_1="SUPPLY_TERM")))
        self.assertEqual(select(roles), proposals)
        items = [{"n": i, "text": text[a:b]} for i, (a, b) in enumerate(spans, 1)]
        def confirm(ids):
            proof = {"x": {"effect": "GRANTS", "citations": ids, "entailed": True,
                           "description": "The clinic may defer visits during closure."}}
            return branches.qualified_reading(reading, proposals, proof, items, text, self.source, spans)
        self.assertEqual(confirm([1, 2])["label"], "REVIEW")
        self.assertEqual(confirm([1])["label"], "MIXED")
