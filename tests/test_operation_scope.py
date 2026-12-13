import unittest
from unittest.mock import Mock, patch

from scripts import laif_operation_scope as ops
from scripts import laif_rule_branches as branches


class OperationScopeTests(unittest.TestCase):
    def setUp(self):
        self.source = {"start_line": 30, "start_offset": 130}

    def reading(self, text, *anchors):
        self.text = text
        self.spans = branches.verified.provision_spans(text)
        witnesses = [ops.cases.source_witness(i, q, "EXPLICIT", text, self.source, self.spans)
                     for i, q in anchors]
        self.assertTrue(all(witnesses))
        return {"label": "EXPLICIT", "witnesses": witnesses, "supporting_context": []}

    def apply(self, component, reading, votes):
        def check(queries):
            requests = list(queries)
            self.assertEqual(len(requests), 2)
            self.assertNotEqual(requests[0]["system"], requests[1]["system"])
            for r, v in zip(requests, votes):
                self.assertEqual(set(r["schema"]["properties"]), set(v))
            return votes
        return ops.refine(component, reading, {}, self.text, self.source, self.spans, check)

    def test_reinstatement_does_not_reverse_the_whole_item(self):
        text = "Leave is waived for staff apart from the chair."
        reading = self.reading(text, (1, text), (1, "waived for staff"), (1, "apart from the chair"))
        vote = {"phrase_1": "EXEMPT", "phrase_2": "REINSTATED"}
        result = self.apply("Q2.2", reading, [vote, vote])
        self.assertEqual(result["label"], "MIXED")
        self.assertEqual([(w["direction"], w["exact_quote"]) for w in result["witnesses"]],
                         [("EXPLICIT", "waived for staff"), ("CONTRARY", "apart from the chair")])
        self.assertEqual(result["supporting_context"][0]["exact_quote"], text)
        self.assertEqual(result["supporting_context"][0]["supports_operation"],
                         list(ops.reconciled.anchor(result["witnesses"][1])))
        self.assertEqual(reading["label"], "EXPLICIT")
        self.assertEqual(self.apply("Q2.2", reading, [vote, dict(vote, phrase_2="OTHER")])["label"], "REVIEW")
        self.assertEqual(self.apply("Q2.2", reading, [dict(vote, phrase_1="OTHER")]*2)["label"], "REVIEW")

    def test_split_requires_same_item_and_no_overlap(self):
        for text, anchors in [("The delay is excused.", [(1, "delay is"), (1, "is excused")]),
                              ("Use paper.\nAvoid paste.", [(1, "paper"), (2, "paste")])]:
            r = self.reading(text, *anchors)
            self.assertIs(self.apply("Q2.2", r, []), r)

    def test_access_to_review_needs_its_own_remedy(self):
        r = self.reading("A member may seek review.\nThe reply is final.", (1, "may seek review"))
        vote = {"item_1": "ROUTE", "item_2": "ROUTE"}
        result = self.apply("Q3.0", r, [vote]*2)
        self.assertEqual(result["label"], "UNRESOLVED")
        self.assertFalse(result["witnesses"])
        self.assertEqual(result["resolved_conflict"], r)
        conditional = self.apply("Q3.0", r, [vote, dict(vote, item_2="TERM")])
        self.assertEqual(conditional["label"], "UNRESOLVED")
        for other in ("BAR", "CHANGE", "UNCLEAR"):
            self.assertEqual(self.apply("Q3.0", r, [vote, dict(vote, item_2=other)])["label"], "REVIEW")

    def test_change_requires_an_operative_object(self):
        r = self.reading("The chair may amend the handbook.", (1, "may amend"))
        text = {"item_1": "TEXT_ONLY"}
        change = {"item_1": "CHANGE"}
        self.assertEqual(self.apply("Q3.0", r, [text, text])["label"], "UNRESOLVED")
        self.assertEqual(self.apply("Q3.0", r, [change, text])["label"], "REVIEW")
        r = self.reading("The chair may amend a ruling under the handbook.", (1, "may amend"))
        self.assertIs(self.apply("Q3.0", r, [change, change]), r)

    def test_revision_terms_stop_at_a_different_subject(self):
        r = self.reading("The board may cancel an award.\nIt must first consult.\nPay fees promptly.",
                         (1, "may cancel"))
        vote = {"item_1": "CHANGE", "item_2": "TERM", "item_3": "OTHER"}
        result = self.apply("Q3.0", r, [vote]*2)
        self.assertEqual(result["supporting_context"][0]["exact_quote"], self.text.rsplit("\n", 1)[0])
        self.assertEqual(result["witnesses"], r["witnesses"])
        self.assertIs(self.apply("Q3.0", r, [vote, dict(vote, item_2="BAR")]), r)

    def test_one_confirmed_remedy_cannot_hide_a_bar_in_a_separate_case(self):
        r = self.reading("Awards may be varied.\nFines cannot be changed.", (1, "may be varied"))
        vote = {"item_1": "CHANGE", "item_2": "BAR"}
        self.assertEqual(self.apply("Q3.0", r, [vote]*2)["label"], "REVIEW")
        with self.assertRaisesRegex(ValueError, "bounds"):
            ops.attach(r, r["witnesses"][0], *self.spans[1], self.text, self.source, "terms")

    def test_inherited_context_is_bounded_and_requires_every_entry(self):
        text = "Copy the order to:\n(a) the owner,\n(b) the tenant, and\n(c) the clerk."
        r = self.reading(text + "\n(d) Publish the index.", (1, "Copy the order"), (3, "tenant"))
        vote = dict.fromkeys(["item_2", "item_3", "item_4"], "SHARED")
        result = self.apply("A.1.2", r, [vote]*2)
        self.assertEqual(result["supporting_context"][0]["exact_quote"], text)
        self.assertEqual(result["witnesses"], r["witnesses"])
        self.assertIs(self.apply("A.1.2", r, [vote, dict(vote, item_4="SEPARATE")]), r)
        for key, value in (("label", "REVIEW"), ("source_gaps", [{"item": 3}])):
            held = {**r, key: value}
            self.assertIs(self.apply("A.1.2", held, []), held)

    def test_printed_scope_cannot_override_a_negative_grammar_check(self):
        head = "Bring:"
        text = head + "\n(a) hat,\n(b) coat,\n(c) store your bags."
        r = self.reading(text, (1, head), (2, "(a) hat,"), (3, "(b) coat,"))
        vote = {"item_2": "SHARED", "item_3": "SHARED", "item_4": "SEPARATE"}
        blocked = set()
        r = ops.refine("A.1.2", r, {}, text, self.source, self.spans, lambda _: [vote]*2, blocked)
        self.assertEqual(blocked, {len(head)+1})
        result = ops.printed.complete(r, text, self.source, blocked_lists=blocked)
        self.assertFalse(any("bags" in c["exact_quote"] for c in result["supporting_context"]))

    def test_preserve_cited_intervening_term_but_never_jump_uncited_gaps(self):
        r = self.reading("Grades can be revised.\nSend a copy.\nNo automatic change.", (1, "can be revised"))
        vote = {"item_1": "CHANGE", "item_2": "TERM", "item_3": "TERM"}
        votes = [vote, dict(vote, item_2="OTHER")]
        self.assertIs(self.apply("Q3.0", r, votes), r)
        item = ops.cases.source_witness(2, "Send a copy.", "EXPLICIT", self.text, self.source, self.spans)
        anchor = list(ops.reconciled.anchor(r["witnesses"][0]))
        r["supporting_context"] = [dict(item, supports_operation=anchor)]
        result = self.apply("Q3.0", r, votes)
        self.assertEqual(result["supporting_context"][-1]["exact_quote"], self.text)
        self.assertIs(self.apply("Q3.0", r, [vote, dict(vote, item_2="BAR")]), r)

    def test_list_boundaries_preserve_unicode(self):
        for mark in ("\u2014", "\uff1a", ":", "?"):
            head = "Notify" + mark
            text = head + "\n(a) a donor,\n(b) a buyer."
            r = self.reading(text, (1, head), (3, "buyer"))
            vote = {"item_2": "SHARED", "item_3": "SHARED"}
            result = self.apply("A.1.2", r, [] if mark == "?" else [vote]*2)
            self.assertEqual(bool(result["supporting_context"]), mark != "?")

    def test_opposing_context_does_not_break_later_same_side_run(self):
        text = "Use filters.\nExcept at night.\nUse masks.\nUse gloves."
        r = self.reading(text, (1, "Use filters."), (2, "Except at night."), (3, "Use masks."), (4, "Use gloves."))
        r["label"] = "MIXED"
        r["witnesses"][1]["direction"] = "CONTRARY"
        r = ops.attach(r, r["witnesses"][0], 0, self.spans[2][1], text, self.source, "governing")
        result = branches.dependencies.consecutive(r, text, self.source)
        runs = [w["exact_quote"] for w in result["supporting_context"] if w["relation"] == "continuous_source"]
        self.assertEqual(runs, ["Use masks.\nUse gloves."])

    def test_restore_only_an_isolated_leading_printed_number(self):
        for prefix in ("7. ", "12) ", "  (iii) ", "1.5 ", "(note) ", "Clause 2. ", "8.\n", "A. "):
            text = prefix + "Record the decision."
            i = len(branches.verified.provision_spans(text))
            r = self.reading(text, (i, "Record the decision."))
            result = ops.printed.complete(r, text, self.source)
            expected = [text] if prefix in ("7. ", "12) ", "  (iii) ") else []
            self.assertEqual([w["exact_quote"] for w in result["supporting_context"]], expected)
            self.assertEqual(result["witnesses"], r["witnesses"])

    def test_a_separate_procedure_does_not_cancel_a_confirmed_remedy(self):
        r = self.reading("Costs may be varied.\nA party may also apply for a hearing.", (1, "varied"), (2, "apply"))
        vote = {"item_1": "CHANGE", "item_2": "ROUTE"}
        result = self.apply("Q3.0", r, [vote]*2)
        self.assertEqual(result["label"], "EXPLICIT")
        self.assertEqual(result["witnesses"], r["witnesses"][:1])
        self.assertFalse(result["supporting_context"])
        r["supporting_context"] = [{**r["witnesses"][0],
                                   "supports_operation": list(ops.reconciled.anchor(r["witnesses"][1]))}]
        linked = self.apply("Q3.0", r, [vote]*2)
        self.assertEqual(linked["supporting_context"][0]["exact_quote"], self.text.splitlines()[1])
        self.assertEqual(linked["supporting_context"][0]["supports_operation"],
                         list(ops.reconciled.anchor(r["witnesses"][0])))
        self.assertEqual(self.apply("Q3.0", r, [vote, dict(vote, item_2="BAR")])["label"], "REVIEW")

    def test_object_review_requires_a_cited_target_and_handles_disagreements(self):
        r = self.reading("The council can correct a result.\nIt can edit the handbook.", (1, "correct a result"))
        items = [{"n": i, "text": self.text[a:b]} for i, (a, b) in enumerate(self.spans, 1)]
        def decide(left, right):
            def vote(queries):
                self.assertEqual(len(queries), 2)
                self.assertNotIn("witnesses", queries[0]["prompt"])
                self.assertNotEqual(queries[0]["system"], queries[1]["system"])
                return [left, right]
            return ops.check_object(r, items, vote)
        result = {"object_words": "a result", "kind": "OUTCOME"}
        general = {"object_words": "the handbook", "kind": "GENERAL_TEXT"}
        self.assertIs(decide(result, result), r)
        self.assertEqual(decide(result, general)["label"], "REVIEW")
        self.assertEqual(decide(general, general)["label"], "REVIEW")
        self.assertEqual(decide(result, dict(result, object_words="made up"))["label"], "REVIEW")
        self.assertEqual(decide(result, dict(result, object_words="handbook"))["label"], "REVIEW")
        self.assertEqual(decide(result, dict(result, object_words="."))["label"], "REVIEW")
        wording = self.reading("The council can correct a result.\nIt can edit the handbook.", (2, "edit"))
        self.assertEqual(ops.check_object(wording, items, lambda _: [general]*2)["label"], "UNRESOLVED")

    def test_reject_partial_unknown_and_extra_model_votes(self):
        for malformed in ({}, {"p": "true"}, {"p": "OK", "q": "OK"}, None):
            with patch.object(ops.reconciled, "read_answer", return_value=(malformed, {})):
                with self.assertRaisesRegex(ValueError, "Incomplete operation"):
                    ops.audit(ops.questions({}, ["p"], ["OK"], ["test"]), Mock(), [], [], [])
