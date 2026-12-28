import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_model_backend as mb
from scripts import laif_scope_proof as proof
from tests.test_model_backend import StubServer


class ScopeProofTests(unittest.TestCase):
    def test_missing_justification_withdraws_only_positive_and_replays(self):
        def answer(body):
            data = json.loads(body["messages"][1]["content"])
            if data["question"] != proof.PROFILE:
                return json.dumps({"provides": [1], "rules_out": [2], "reason": "Proposed mixed effect."})
            return json.dumps({"first": {"item": 1, "quote": "extend the time"},
                               "second": {"item": 0, "quote": ""}, "counterexample": "POSSIBLE",
                               "reason": "No condition for extending time is identified."})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text.txt"
            path.write_bytes(b"Officials can extend the time. For appeals no extensions exist.")
            records = path.with_suffix(".jsonl")
            server = StubServer(content=answer)
            self.addCleanup(server.close)
            backend = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), records)
            result = proof.read_with_backend(path, "Q2.2", backend)
            self.assertEqual(result["prior_reading"]["label"], "MIXED")
            self.assertEqual(result["reading"]["label"], "CONTRARY")
            self.assertEqual(result["reading"]["witnesses"][0]["segment"], 2)
            replay = proof.read_with_backend(path, "Q2.2", mb.ReplayBackend(records))
            for key in ("reading", "proof_anchors", "scope_proof"):
                self.assertEqual(result[key], replay[key])

    def test_proof_quotes_must_locate_uniquely_inside_selected_segment(self):
        source = {"start_offset": 90}
        passage = "All fees match. Fee and Fee."
        reply = {"first": {"item": 1, "quote": "fees"}, "second": {"item": 1, "quote": "match"},
                 "reason": "The same charges apply.", "counterexample": "EXCLUDED"}
        success, rows = proof.assess(reply, passage, source)
        self.assertTrue(success)
        self.assertEqual(rows[0]["start_offset"], 94)
        for bad in ({"item": 0, "quote": ""}, {"item": 2, "quote": "Fee"},
                    {"item": 1, "quote": "Fee"}, {"item": True, "quote": "fees"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                proof.assess({**reply, "first": bad}, passage, source)

    def test_checked_governing_words_reopen_at_the_original_offsets(self):
        from scripts import laif_review_local_reading as review
        def answer(body):
            data = json.loads(body["messages"][1]["content"])
            if data.get("question") == proof.PROFILE:
                items = data["segments"]
                n = next(i["n"] for i in items if "residents" in i["text"])
                m = next(i["n"] for i in items if "equal fees" in i["text"])
                return json.dumps({"first": {"item": n, "quote": "residents"}, "second": {"item": m, "quote": "equal fees"},
                                   "counterexample": "EXCLUDED", "reason": "Both groups pay the same charge."})
            return json.dumps({"provides": [1], "rules_out": [], "reason": "The fees are set at parity.",
                               "binding": "Applies to the residents."})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fees.md"
            path.write_bytes(b"# Charges\nOrdinary residents of both towns:\n- must pay equal fees.")
            server = StubServer(content=answer)
            self.addCleanup(server.close)
            result = proof.read_with_backend(path, "Q2.1", mb.LocalServerBackend(server.url, "stub-model"),
                                             3, 3, context=True, apply_condition=True)
            self.assertEqual(result["reading"]["label"], "EXPLICIT")
            self.assertIn("Comparable cases (line 2)  residents", review.review(result, path))
            result["proof_anchors"][0]["start_offset"] += 1
            with self.assertRaisesRegex(ValueError, "proof_anchors"):
                review.review(result, path)
