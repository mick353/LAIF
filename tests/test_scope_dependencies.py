import unittest

from scripts import laif_scope_dependencies as dep


class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.text = "An inspector may proceed without a signature.\nOnly for sealed goods.\nA fee applies."
        self.spans = [(self.text.index(line), self.text.index(line) + len(line)) for line in self.text.splitlines()]
        self.source = {"start_offset": 87, "start_line": 12}
        w = dep.cases.source_witness(1, "without a signature", "CONTRARY", self.text, self.source, self.spans)
        self.checked = {"label": "CONTRARY", "witnesses": [w]}
        self.answer = {"effect": "REMOVES", "primary": [1], "dependent": [2]}

    def apply(self, other, reading=None):
        return dep.apply(reading or self.checked, self.checked, [self.answer, other], self.text, self.source, self.spans)

    def contested(self, segment=1):
        a, b = self.spans[segment - 1]
        broad = dep.cases.source_witness(segment, self.text[a:b], "EXPLICIT", self.text, self.source, self.spans)
        return {"label": "REVIEW", "witnesses": [broad, *self.checked["witnesses"]]}

    def test_condition_is_context_not_an_independent_claim(self):
        result = self.apply(dict(self.answer, dependent=[2, 3]))
        self.assertEqual(result["witnesses"], self.checked["witnesses"])
        self.assertEqual([w["segment"] for w in result["supporting_context"]], [1, 2])
        w = result["supporting_context"][1]
        self.assertEqual(w["exact_quote"], "Only for sealed goods.")
        self.assertEqual(w["extracted_line"], 13)
        self.assertEqual(self.text[w["start_offset"] - 87:w["end_offset"] - 87], w["exact_quote"])

    def test_collision_requires_consensus_and_retains_original(self):
        prior = self.contested()
        result = self.apply(self.answer, prior)
        self.assertEqual(result["label"], "CONTRARY")
        self.assertEqual(result["resolved_conflict"], prior)
        for bad in ( {"effect": "BOTH"}, {"primary": [True]}, {"dependent": [0]}, {"primary": [2]},
                    {"effect": "UNCLEAR"}, {"effect": "GRANTS"}, {"dependent": [4]}):
            self.assertIs(self.apply(dict(self.answer, **bad), prior), prior)
        self.assertIs(self.apply({}, prior), prior)

    def test_never_erase_independent_or_unaccounted_operations(self):
        for i in (2, 3):
            prior = self.contested(i)
            self.assertIs(self.apply(self.answer, prior), prior)
        prior = dict(self.contested(), source_gaps=[{"item": 1}])
        self.assertIs(self.apply(self.answer, prior), prior)
        prior = dict(self.contested(), label="MIXED")
        self.assertIs(self.apply(self.answer, prior), prior)

    def test_two_role_checks_must_link_the_same_side(self):
        one = {"item_1": "WITHDRAWS", "item_2": "WITHDRAWAL_TERM", "item_3": "OTHER"}
        two = dict(one, item_3="SUPPLY_TERM")
        result = dep.link(self.checked, self.checked, [one, two], self.text, self.source, self.spans)
        self.assertEqual([w["segment"] for w in result["supporting_context"]], [1, 2])
        for bad in ({}, dict(one, item_2="BOTH"), dict(one, item_2="INVALID")):
            self.assertIs(dep.link(self.checked, self.checked, [one, bad], self.text, self.source,
                                   self.spans), self.checked)

    def test_continuous_source_keeps_exact_layout_and_proof_anchors(self):
        def item(i, side):
            a, b = self.spans[i - 1]
            return dep.cases.source_witness(i, self.text[a:b], side, self.text, self.source, self.spans)

        first = item(1, "CONTRARY")
        second = item(2, "CONTRARY")
        third = item(3, "EXPLICIT")
        reading = {"label": "MIXED", "witnesses": [first, second, third]}
        out = dep.consecutive(reading, self.text, self.source)
        self.assertEqual(out["witnesses"], reading["witnesses"])
        run, = out["supporting_context"]
        self.assertEqual(run["exact_quote"], self.text[:self.spans[1][1]])
        self.assertEqual(len(run["linked_operations"]), 2)
        reading["witnesses"] = [first, item(3, "CONTRARY")]
        self.assertFalse(dep.consecutive(reading, self.text, self.source)["supporting_context"])

    def test_contested_reading_with_independent_direction_stays_held(self):
        one = {"item_1": "WITHDRAWS", "item_2": "WITHDRAWAL_TERM", "item_3": "OTHER"}
        prior = self.contested()
        self.assertIs(dep.link(prior, self.checked, [one, dict(one, item_2="SUPPLIES")],
                               self.text, self.source, self.spans), prior)

    def test_marker_and_text_cannot_be_voted_on_separately(self):
        text = "(a)\nFirst clause.\n(b)\n\nSeparate paragraph."
        spans = [(text.index(line), text.index(line) + len(line)) for line in text.splitlines() if line]
        grouped, labels = dep.logical_items({}, text, spans)
        self.assertEqual(labels, {1: 2})
        self.assertEqual(grouped["source"][0], {"n": 2, "text": "(a)\nFirst clause."})
        self.assertEqual(dep.expand({"item_1": "SUPPLIES"}, labels), {})
        answer = dep.expand({"item_2": "SUPPLY_TERM"}, labels)
        self.assertEqual(answer, {"item_1": "OTHER", "item_2": "SUPPLY_TERM"})

    def test_disputed_prerequisite_keeps_independent_imposition(self):
        from scripts import laif_prerequisite_status as status
        response = {"item_1": "WAIVED", "item_2": "WAIVER_TERM", "item_3": "REQUIRED"}
        translated = status.translate(response)
        prior = self.contested()
        self.assertIs(dep.link(prior, self.checked, [translated, translated], self.text,
                               self.source, self.spans), prior)
        self.assertEqual(status.translate({"item_1": "unknown"}), {})
        self.assertEqual(status.translate({"item_1": []}), {})
        single = status.translate(dict(response, item_3="OTHER"))
        result = dep.link(prior, self.checked, [single, single], self.text, self.source, self.spans)
        self.assertEqual(result["label"], "CONTRARY")
        self.assertEqual(result["resolved_conflict"], prior)

    def test_short_list_tail_requires_agreement_and_keeps_original_position(self):
        text = "A waiver applies to the following classes:\nMinors."
        spans = [(0, text.index("\n")), (text.index("\n") + 1, len(text))]
        w = dep.cases.source_witness(1, text[:spans[0][1]], "EXPLICIT", text, self.source, spans)
        reading = {"label": "EXPLICIT", "witnesses": [w]}
        roles = {"item_1": "SUPPLIES", "item_2": "SUPPLY_TERM"}
        result = dep.link(reading, reading, [roles, roles], text, self.source, spans)
        clause, = result["supporting_context"]
        self.assertEqual(clause["exact_quote"], "Minors.")
        self.assertEqual(clause["start_offset"], 87 + spans[1][0])
        partial = dep.link(reading, reading, [roles, dict(roles, item_2="OTHER")], text, self.source, spans)
        self.assertFalse(partial["supporting_context"])

    def test_other_side_context_cannot_mask_the_operative_item(self):
        text = "A trial may be omitted.\nThe waiver excludes leased assets."
        spans = [(0, text.index("\n")), (text.index("\n") + 1, len(text))]
        grant = dep.cases.source_witness(1, text[:spans[0][1]], "EXPLICIT", text, self.source, spans)
        bar = dep.cases.source_witness(2, "excludes leased assets", "CONTRARY", text, self.source, spans)
        context = dep.cases.source_witness(2, text[spans[1][0]:], "EXPLICIT", text, self.source, spans)
        context["supports_operation"] = [grant["start_offset"], grant["end_offset"]]
        reading = {"label": "MIXED", "witnesses": [grant, bar], "supporting_context": [context]}
        roles = {"item_1": "SUPPLIES", "item_2": "WITHDRAWS"}
        result = dep.link(reading, reading, [roles, roles], text, self.source, spans)
        self.assertEqual(result["witnesses"], [grant, bar])
        self.assertEqual(result["supporting_context"][-1]["direction"], "CONTRARY")
        self.assertEqual(result["supporting_context"][-1]["exact_quote"], text[spans[1][0]:])
        wrong = dict(roles, item_2="SUPPLY_TERM")
        self.assertEqual(dep.link(reading, reading, [wrong, wrong], text, self.source, spans)
                         ["supporting_context"], [context])
