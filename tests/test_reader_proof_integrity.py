import json
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import laif_claim_object as claim
from scripts import laif_model_backend as mb
from scripts import laif_scope_proof as proof
from scripts import laif_review_local_reading as viewer


class ProofReplies:
    kind = "test"

    def __init__(self, replies):
        self.replies = iter(replies)

    def identity(self):
        return {"model": "fixture", "model_digest": "fixture", "runtime": "test", "version": "1",
                "backend": "test", "location": "local", "identity_basis": "fixture", "options": {}}

    def generate(self, system, prompt, schema, limit):
        return {"text": json.dumps(next(self.replies)), "finish": "stop", "usage": {}}


class ReaderProofIntegrityTests(unittest.TestCase):
    def test_cli_replay_review_and_model_identity_are_bound_to_sealed_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, calls, receipt = (root / name for name in ("review.txt", "calls.jsonl", "reading.json"))
            source.write_text("The board may change an earlier decision.", encoding="utf-8")
            reply = {"provides": [1], "rules_out": [], "reason": "The board can change its decision."}
            original = claim.read_with_backend(source, "Q3.0", mb.RecordingBackend(ProofReplies([reply]), calls))
            script = Path(claim.__file__).with_name("laif_local_read.py")
            cmd = [sys.executable, str(script), str(source), "--component", "Q3.0",
                   "--reading-profile", "checked-evidence", "--backend", "replay", "--records", str(calls)]
            subprocess.run([*cmd, "--model", "fixture", "--output", str(receipt)], check=True)
            saved = json.loads(receipt.read_bytes())
            self.assertEqual(original["reading"], saved["reading"])
            self.assertEqual(original["method"]["request_sha256"], saved["method"]["request_sha256"])
            self.assertIn("EXPLICIT", viewer.review(saved, source, records=calls))
            for field in ("model", "model_digest", "options"):
                altered = copy.deepcopy(saved)
                altered["method"][field] = "another identity"
                with self.assertRaisesRegex(ValueError, "sealed model identity"):
                    viewer.review(altered, source, records=calls)
            wrong_model = subprocess.run([*cmd, "--model", "other"], capture_output=True, text=True)
            self.assertNotEqual(wrong_model.returncode, 0)
            self.assertIn("selected model differs", wrong_model.stderr)
            altered = copy.deepcopy(saved)
            altered["reading"]["witnesses"][0]["start_offset"] += 1
            with self.assertRaisesRegex(ValueError, "saved reading differs"):
                viewer.review(altered, source, records=calls)
            source.write_text("A different passage.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source no longer matches"):
                viewer.review(saved, source, records=calls)

    def test_same_segment_requires_separate_exact_words_for_opposite_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "members.txt"
            path.write_text("Members may appeal but guests may not appeal.", encoding="utf-8")
            choices = {"provides": [1], "rules_out": [1], "reason": "Different rights apply to the two groups."}
            def clause(quote, direction):
                return {"segment": 1, "quote": quote, "actor": "appellants", "scope": "membership",
                        "action_object": "appeal", "effect": direction}
            positive = clause("Members may appeal", "provides")
            for negative, expected in (("guests may not appeal", "MIXED"), ("Members may appeal", "REVIEW")):
                backend = ProofReplies([choices, {"clauses": [positive, clause(negative, "excludes")]}])
                result = claim.read_with_backend(path, "Q1.2", backend)
                self.assertEqual(result["reading"]["label"], expected)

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
                proof.read_with_backend(path, "Q2.1", backend)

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
            result = proof.read_with_backend(path, "Q2.2", backend)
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
            result = claim.read_with_backend(path, "Q2.1", backend, 3, 4)
        reading = result["reading"]
        if reading["label"] == "REVIEW":
            self.assertFalse(reading["witnesses"])
            return
        self.assertEqual(reading["label"], "EXPLICIT")
        self.assertTrue(reading["witnesses"])
        self.assertTrue(all("same width" not in w["exact_quote"] for w in reading["witnesses"]))
