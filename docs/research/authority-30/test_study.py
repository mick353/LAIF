"""Run with unittest discovery in this folder. No inference or reference files needed."""
import json
import unittest

import score
import compact
import decision
import matrix


class Study(unittest.TestCase):
    text = "The committee may investigate. Staff are exempt."
    component = "G.1.0"

    def resolve(self, a, b, first=True, second=True):
        packet, _, schema = decision.request(self.text, self.component)
        data = dict(provided=dict(applies=first, units=a), expressly_excluded=dict(applies=second, units=b))
        return decision.resolve(self.text, self.component, packet, data, schema)

    def test_sides_independent(self):
        self.assertEqual(self.resolve([], [], False, False)["label"], "UNRESOLVED")
        self.assertEqual(self.resolve([1], [], True, False)["label"], "EXPLICIT")
        self.assertEqual(self.resolve([], [2], False, True)["label"], "CONTRARY")
        self.assertEqual(self.resolve([1], [2])["label"], "MIXED")
        for pred in (self.resolve([], [1]), self.resolve([1], [2], True, False)):
            self.assertEqual(pred["label"], "REVIEW")
            self.assertFalse(pred["witnesses"])

    def test_scope_and_deduplication(self):
        w = self.resolve([2, 1, 1], [2])["witnesses"]
        self.assertEqual(len(w), 2)
        self.assertEqual(w[0]["quote"], self.text)
        self.assertEqual(w[1]["quote"], "Staff are exempt.")
        self.assertEqual([v["polarity"] for v in w], ["support", "contrary"])

    def test_malformed_answers(self):
        for invalid in (True, -1, 0, 3, 2.5, "1"):
            with self.assertRaises(ValueError):
                self.resolve([invalid], [1])
        with self.assertRaises(ValueError):
            json.loads('{"id":1,"id":2}', object_pairs_hook=matrix.unique)
        with self.assertRaises(ValueError):
            matrix.check({}, {"type": "object", "properties": {"new": {}}})
        with self.assertRaises(ValueError):
            matrix.check("other", {"type": "string", "enum": ["yes", "no"]})

    def test_zero_sentinel_and_missing(self):
        p, _, schema = compact.request(self.text, self.component)
        side = dict(actor=1, rule=1, target=1, status="established", context=[])
        for change in (dict(status="missing"), dict(actor=0)):
            data = dict(provided=side, excluded=dict(side, **change))
            self.assertEqual(compact.resolve(self.text, self.component, p, data, schema)["label"], "REVIEW")
        data = dict(provided=side, excluded=dict(side, context=[dict(first=0, last=0)]))
        with self.assertRaises(ValueError):
            compact.resolve(self.text, self.component, p, data, schema)

    def test_refuse_invalid_references(self):
        atom = dict(start=0, end=3, polarity="support")
        row = dict(id="sample", mandatory=[atom], label="EXPLICIT")
        for change in [dict(id="wrong"), dict(input_sha256="bad"), dict(component="bad"),
                       dict(label="MIXED"), dict(mandatory=[dict(atom, sha256="bad")]),
                       dict(mandatory=[dict(atom, end=200)])]:
            with self.assertRaises(ValueError):
                score.reference("sample", self.component, self.text, dict(row, **change))

    def test_agreement_and_error(self):
        base = self.resolve([1], [], True, False)
        other = self.resolve([], [2], False, True)
        arms = dict(score.arms(self.text, base, other, "decision"))
        self.assertEqual(arms["hold"]["label"], "REVIEW")
        self.assertEqual(arms["add"]["witnesses"], base["witnesses"])
        error = dict(other, label="UNAVAILABLE", witnesses=[], error="failed")
        arms = dict(score.arms(self.text, base, error, "decision"))
        self.assertEqual(arms["hold"], error)
