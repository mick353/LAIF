import unittest

from scripts import laif_reader_benchmark as benchmark
from scripts import laif_reconciled_provisions as provisions


class ReconciledProvisionTests(unittest.TestCase):
    def setUp(self):
        self.parts = [
            "The Board must give its reasons for refusing an application.",
            "Reasons may be withheld for a sealed application.",
            "A review officer may extend the filing period.",
            "Sealed applications are those identified in Schedule 4.",
        ]
        self.text = "\n".join(self.parts)
        self.source = {"start_offset": 0, "start_line": 1,
                       "extracted_text_sha256": provisions.reader.sha(self.text.encode())}
        self.spans = [(self.text.index(part), self.text.index(part) + len(part)) for part in self.parts]
        self.items = [{"n": i, "text": part} for i, part in enumerate(self.parts, 1)]
        answer = {"cases": [
            self.proposal(1, "GRANTS"), self.proposal(2, "REMOVES"), self.proposal(3, "REMOVES"),
        ]}
        self.proposals = provisions.discover(answer, self.text, self.source, self.spans)

    def proposal(self, item, effect):
        return {"item": item, "effect": effect, "claim": self.parts[item - 1], "citations": [item]}

    def select(self, checks):
        return provisions.select(self.proposals, checks, self.items, self.text, self.source, self.spans)

    @staticmethod
    def proof(effect, citations, entailed=True):
        return {"effect": effect, "citations": citations, "entailed": entailed,
                "description": "The operative effect as checked against the numbered source."}

    def test_mixed_uses_two_operative_spans_and_attached_context(self):
        reading = self.select({"case_1": self.proof("GRANTS", [1]),
                               "case_2": self.proof("REMOVES", [2, 4]),
                               "case_3": self.proof("OTHER", [3], False)})
        self.assertEqual(reading["label"], "MIXED")
        self.assertEqual([w["exact_quote"] for w in reading["witnesses"]], self.parts[:2])
        receipt = {"schema": provisions.operative.RECEIPT_SCHEMA, "reading": reading,
                   "source": self.source, "method": {}}
        row = {"id": "example", "component": "A.1.0", "input_sha256": self.source["extracted_text_sha256"]}
        prediction = benchmark.to_prediction(row, self.text, receipt, include_governing_context=True)
        self.assertEqual([(w["polarity"], w["quote"]) for w in prediction["witnesses"]],
                         [("support", self.parts[0]), ("contrary", self.parts[1]), ("contrary", self.parts[3])])
        self.assertEqual(prediction["witnesses"][-1]["role"], "governing_context")
        self.assertEqual(len(benchmark.to_prediction(row, self.text, receipt)["witnesses"]), 2)

    def test_unentailed_case_and_unbound_proof_cannot_add_a_direction(self):
        reading = self.select({"case_1": self.proof("GRANTS", [1]),
                               "case_2": self.proof("REMOVES", [2], False),
                               "case_3": self.proof("REMOVES", [2])})
        self.assertEqual(reading["label"], "EXPLICIT")
        self.assertEqual([w["exact_quote"] for w in reading["witnesses"]], self.parts[:1])

    def test_unresolved_reference_does_not_revoke_an_independent_positive(self):
        self.proposals |= provisions.discover({"cases": [self.proposal(1, "GRANTS"),
                                                       self.proposal(2, "REMOVES"),
                                                       self.proposal(3, "REMOVES"),
                                                       self.proposal(4, "NEEDS_SOURCE")]},
                                               self.text, self.source, self.spans)
        reading = self.select({"case_1": self.proof("GRANTS", [1]),
                               "case_2": self.proof("OTHER", [2], False),
                               "case_3": self.proof("OTHER", [3], False),
                               "case_4": self.proof("NEEDS_SOURCE", [4], False)})
        self.assertEqual(reading["label"], "EXPLICIT")
        self.assertEqual(reading["source_gaps"][0]["item"], 4)

    def test_dropped_case_remains_when_a_separate_check_established_it(self):
        reading = self.select({"case_1": self.proof("GRANTS", [1]),
                               "case_2": self.proof("OTHER", [2], False),
                               "case_3": self.proof("OTHER", [3], False)})
        earlier = self.select({"case_1": self.proof("OTHER", [1], False),
                               "case_2": self.proof("REMOVES", [2, 4]),
                               "case_3": self.proof("OTHER", [3], False)})
        result = provisions.reconcile_checked(reading, earlier)
        self.assertEqual(result["label"], "MIXED")
        self.assertEqual({w["exact_quote"] for w in result["witnesses"]}, set(self.parts[:2]))
        self.assertEqual(result["supporting_context"][0]["exact_quote"], self.parts[3])

    def test_overlap_between_checked_operations_requires_review(self):
        reading = self.select({"case_1": self.proof("GRANTS", [1]),
                               "case_2": self.proof("OTHER", [2], False),
                               "case_3": self.proof("OTHER", [3], False)})
        disputed = {**reading["witnesses"][0], "direction": "CONTRARY"}
        earlier = {"label": "CONTRARY", "witnesses": [disputed]}
        result = provisions.reconcile_checked(reading, earlier)
        self.assertEqual(result["label"], "REVIEW")
        self.assertTrue(result["review_cause"])
