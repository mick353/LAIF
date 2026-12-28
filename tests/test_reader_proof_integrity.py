import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_claim_object as claim
from scripts import laif_model_backend as mb
from scripts import laif_scope_proof as proof


class ProofReplies:
    def __init__(self, replies):
        self.replies = iter(replies)

    def identity(self):
        return {"model": "fixture", "model_digest": "fixture", "runtime": "test", "version": "1",
                "backend": "test", "location": "local", "identity_basis": "fixture", "options": {}}

    def generate(self, system, prompt, schema, limit):
        return {"text": json.dumps(next(self.replies)), "finish": "stop", "usage": {}}


class ReaderProofIntegrityTests(unittest.TestCase):
    def test_proof_cannot_attest_a_single_model_if_weights_change_during_its_answer(self):
        class ChangingModel(ProofReplies):
            calls = 0

            def identity(self):
                return {**super().identity(), "model_digest": "changed" if self.calls >= 2 else "initial"}

            def generate(self, *args):
                self.calls += 1
                return super().generate(*args)

        backend = ChangingModel([
            {"provides": [1], "rules_out": [], "reason": "Equal pay is mandatory."},
            {"first": {"item": 1, "quote": "Workers on identical shifts"},
             "second": {"item": 1, "quote": "shall draw equal pay"}, "counterexample": "EXCLUDED",
             "reason": "The rule requires equal pay for the named group."},
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pay.txt"
            path.write_bytes(b"Workers on identical shifts shall draw equal pay.")
            with self.assertRaises((ValueError, mb.BackendError)):
                proof.read_with_backend(path, "Q2.1", backend, apply_condition=True,
                                        recover_citation=True, bind_evidence=True)

    def test_one_operative_exception_cannot_validate_a_different_report_as_its_only_witness(self):
        source = ("The hall normally closes at dusk. During a storm warning the hall may stay open as a shelter. "
                  "The weekly bulletin lists opening hours.")
        backend = ProofReplies([
            {"provides": [3], "rules_out": [], "reason": "The bulletin establishes the exception."},
            {"first": {"item": 2, "quote": "may stay open as a shelter"},
             "second": {"item": 2, "quote": "During a storm warning"}, "counterexample": "EXCLUDED",
             "reason": "A storm warning qualifies the hall for late opening."},
            {"difference": "A storm warning permits the departure.", "item": 2,
             "quote": "During a storm warning", "criterion": "IDENTIFIED"},
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hall.txt"
            path.write_bytes(source.encode())
            result = proof.read_with_backend(path, "Q2.2", backend, apply_condition=True,
                                             recover_citation=True, bind_evidence=True)
        reading = result["reading"]
        if reading["label"] == "REVIEW":
            self.assertFalse(reading["witnesses"])
            return
        self.assertEqual(reading["label"], "EXPLICIT")
        positives = [w for w in reading["witnesses"] if w["direction"] == "EXPLICIT"]
        self.assertTrue(positives)
        self.assertTrue(all(w["segment"] == 2 for w in positives), "The public evidence must identify the source rule.")
        for w in positives:
            self.assertEqual(w["exact_quote"], source[w["start_offset"]:w["end_offset"]])

    def test_rejected_governed_item_is_not_retained_as_evidence_for_an_independent_award(self):
        source = ("# Terms\nThe policy requires:\n(a) the same width in all data tables;\n"
                  "(b) the same award for applications with identical merit.")
        backend = ProofReplies([
            {"provides": [1, 2], "rules_out": [], "binding": "The policy governs the tables and the award.",
             "reason": "Both obligations refer to uniformity."},
            {"first": {"item": 4, "quote": "identical merit"}, "second": {"item": 3, "quote": "same width"},
             "counterexample": "EXCLUDED", "reason": "Both statements repeat a standard."},
            {"account": "Only the table dimensions are regulated here.", "words": "same width", "kind": "OTHER"},
        ])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            path.write_bytes(source.encode())
            result = claim.read_with_backend(path, "Q2.1", backend, 3, 4, context=True, bind_evidence=True)
        reading = result["reading"]
        if reading["label"] == "REVIEW":
            self.assertFalse(reading["witnesses"])
            return
        self.assertEqual(reading["label"], "EXPLICIT")
        self.assertTrue(reading["witnesses"])
        self.assertTrue(all("same width" not in w["exact_quote"] for w in reading["witnesses"]))
