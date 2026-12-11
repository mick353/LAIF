import unittest

from scripts import laif_local_read as reader
from scripts import laif_provision_evidence as proof
from scripts import laif_reader_benchmark as bench


def framed(text):
    spans = proof.source_spans(text)
    items = [{"n": i, "text": text[start:end]} for i, (start, end) in enumerate(spans, 1)]
    return spans, items, proof.numbered_lists(items)


class ProvisionEvidenceTests(unittest.TestCase):
    def test_full_numbered_scope_keeps_the_lead_and_all_verified_conditions(self):
        text = ("An applicant may seek a remedy when one of the following applies—\n"
                "(a)\nThe record is incorrect;\n"
                "(b) The record was withheld; or\n"
                "(c) The deadline expired.\n"
                "An unrelated committee meets quarterly.")
        spans, items, groups = framed(text)
        self.assertEqual(len(groups[1]), 3)
        self.assertTrue(items[1]["text"].startswith("(a)\nThe record"))
        answer = {"grants": [{"operative_item": 1, "scope_items": groups[1], "finding": "The listed events permit a remedy."}],
                  "removals": [], "missing_scope_items": []}
        result, _ = proof.derive(answer, text, {"start_offset": 0, "start_line": 1}, spans, items, groups)
        self.assertEqual(result["label"], "EXPLICIT")
        self.assertEqual(result["witnesses"][0]["exact_quote"], text.split("\nAn unrelated")[0])

    def test_single_anchor_cannot_establish_opposite_effects(self):
        text = "The office must release its own findings on request."
        spans, items, groups = framed(text)
        claim = {"operative_item": 1, "scope_items": [], "finding": "An asserted effect."}
        answer = {"grants": [claim], "removals": [claim], "missing_scope_items": []}
        reading, _ = proof.derive(answer, text, {"start_offset": 0, "start_line": 1}, spans, items, groups)
        self.assertEqual(reading["label"], "REVIEW")

    def test_context_export_requires_a_verified_operative_link(self):
        text = "A claimant may appeal. Only a final decision is covered."
        end = text.index(" Only")
        anchor = {"direction": "EXPLICIT", "start_offset": 0, "end_offset": end, "exact_quote": text[:end]}
        context = {"direction": "EXPLICIT", "start_offset": end + 1, "end_offset": len(text),
                   "exact_quote": text[end + 1:], "supports_operation": [0, end]}
        receipt = {"schema": proof.operative.RECEIPT_SCHEMA, "method": {},
                   "source": {"extracted_text_sha256": reader.sha(text.encode())},
                   "reading": {"label": "EXPLICIT", "witnesses": [anchor],
                               "supporting_context": [context, {**context, "supports_operation": [1, end]}]}}
        row = {"id": "proof", "component": "G.1.1", "input_sha256": reader.sha(text.encode())}
        old = bench.to_prediction(row, text, receipt)
        new = bench.to_prediction(row, text, receipt, include_governing_context=True)
        self.assertEqual(len(old["witnesses"]), 1)
        self.assertEqual(len(new["witnesses"]), 2)
        self.assertEqual(new["witnesses"][1]["role"], "governing_context")
