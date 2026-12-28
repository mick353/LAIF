"""Coordinate and malformed-output checks for the research reader."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

from scripts import laif_local_read as reader

SPEC = importlib.util.spec_from_file_location(
    "reconstruct", Path(__file__).resolve().parents[1] / "docs/research/swift-paired-20261228/reconstruct.py")
rc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rc)


class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.text = ("Under the charter:\n(a) At the harbour,\nthe operator must disclose reasons.\n"
                     "(b) The café is closed.\n(c) Reasons must be withheld for sealed records,\n"
                     "unless the custodian consents.")
        self.source = dict(start_offset=97, start_line=4, passage_sha256=reader.sha(self.text.encode()))
        self.answer = dict(required_relationship="Operator owes reasons", strongest_objection="Scope",
                           missing_source=False, cases=[
                               dict(anchor=2, foundation=[1], limits=[], effect="PROVIDED",
                                    actor_action_and_condition="Disclose reasons"),
                               dict(anchor=4, foundation=[1], limits=[5], effect="WITHHELD",
                                    actor_action_and_condition="Sealed records unless authorised")])

    def result(self):
        return rc.assemble(self.answer, self.text, self.source, rc.parts(self.text))

    def test_mixed_preserves_wraps_and_omits_unselected_text(self):
        reading = self.result()
        self.assertEqual(reading["label"], "MIXED")
        ws = reading["witnesses"]
        self.assertEqual([w["items"] for w in ws], [[1], [1, 2], [4, 5]])
        self.assertIn("harbour,\nthe", ws[1]["exact_quote"])
        self.assertIn("custodian consents.", ws[-1]["exact_quote"])
        for w in ws:
            start, end = w["start_offset"] - 97, w["end_offset"] - 97
            self.assertEqual(w["exact_quote"], self.text[start:end])
            self.assertEqual(w["quote_sha256"], reader.sha(w["exact_quote"].encode()))
            self.assertNotIn("café", w["exact_quote"])
            self.assertEqual(w["extracted_line"], 4 + self.text[:start].count("\n"))

    def test_unresolved_and_dependent(self):
        self.answer["cases"] = []
        self.assertEqual(self.result()["label"], "UNRESOLVED")
        self.answer["missing_source"] = True
        self.assertEqual(self.result()["label"], "REVIEW")

    def test_same_anchor_cannot_prove_both_effects(self):
        self.answer["cases"][0]["anchor"] = 4
        self.assertEqual(self.result()["label"], "REVIEW")
        self.assertFalse(self.result()["witnesses"])

    def test_exact_source_required(self):
        spans = rc.parts(self.text)
        with self.assertRaises(ValueError):
            rc.assemble(self.answer, self.text.replace("sealed", "public"), self.source, spans)
        with self.assertRaises(ValueError):
            rc.assemble(self.answer, self.text, self.source, spans[::-1])

    def test_rejects_missing_or_fabricated_evidence(self):
        for field, bad in [("anchor", True), ("anchor", 0), ("limits", [6]),
                           ("effect", "ALLOW"), ("foundation", ["2"]), ("quote", "invented")]:
            item = deepcopy(self.answer)
            item["cases"][0][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                rc.validate(item, 5)

    def test_empty_and_paragraph_boundaries(self):
        with self.assertRaises(ValueError):
            rc.parts("   ")
        self.text = self.text.replace("charter:\n", "charter:\n\n")
        self.source["passage_sha256"] = reader.sha(self.text.encode())
        self.assertTrue(all(len(w["items"]) == 1 for w in self.result()["witnesses"] if 1 in w["items"]))


if __name__ == "__main__":
    unittest.main()
