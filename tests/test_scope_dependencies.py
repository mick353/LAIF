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
