"""Test blind reading and the source check through the local consultation workflow."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_llm_review as review
from scripts import laif_llm_evidence_audit as protocol
from tests.test_llm_session import LocalRuntime


MIXED = {"supports": [1], "excludes": [2], "reason": "General grant and defined exception."}
OPEN = {"supports": [], "excludes": [], "reason": "The comparison is unspecified."}


class EvidenceAudit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.original = self.root / "source.txt"
        self.original.write_text(
            "The panel can replace allocations.\nFor final rounds, it cannot change allocations.",
            encoding="utf-8")
        self.runtime = LocalRuntime()
        self.sent = []

    def run_live(self, *replies, method=protocol.METHOD):
        queue = iter(replies)

        def respond(port, endpoint, payload=None):
            if endpoint != "generate":
                return self.runtime(port, endpoint, payload)
            self.sent.append(json.loads(payload["prompt"]))
            return {**self.runtime.response, "response": json.dumps(next(queue))}

        with patch.object(reader, "request", side_effect=respond):
            return review.review(self.original, self.root / "results", self.runtime.model, 11434, 0,
                                 ["Q3.0"], passage_bytes=1024, method=method)

    def test_blind_comparison_never_passes_the_first_answer_and_can_withhold_it(self):
        result = self.run_live(MIXED, OPEN)
        row, = result["components"]
        self.assertNotIn("first_reading", self.sent[1])
        self.assertEqual(row["status"], "READERS_DISAGREE")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(len(self.sent), 2)

    def test_mixed_label_comes_from_both_directions_with_exact_offsets_and_replay(self):
        result = self.run_live(MIXED, MIXED, {"supports": "SUPPORTED", "excludes": "SUPPORTED", "reason": "Both are cited."})
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual(self.sent[2]["first_reading"]["evidence"][1]["source_id"], 2)
        for citation in row["proposal"]["evidence"]:
            self.assertEqual(self.original.read_text(encoding="utf-8")[citation["start"]:citation["end"]],
                             citation["quote"])
        with patch.object(reader, "request", side_effect=AssertionError("Replay used the network")):
            self.assertEqual(review.review(self.original, self.root / "results", offline=True), result)

    def test_two_matching_labels_cannot_override_a_negative_evidence_check(self):
        result = self.run_live(MIXED, MIXED, {"supports": "OVERSTATED", "excludes": "SUPPORTED",
                                             "reason": "The grant applies to a smaller group."})
        row, = result["components"]
        self.assertEqual(row["status"], "EVIDENCE_NOT_UPHELD")
        self.assertNotIn("provisional_label", row)
        self.assertIn("smaller group", review.display(result))

    def test_invalid_shared_location_abstains_as_incomplete(self):
        result = self.run_live({**MIXED, "excludes": [1]})
        row, = result["components"]
        self.assertEqual(row["status"], "INCOMPLETE_READING")
        self.assertNotIn("provisional_label", row)

    def test_matching_directions_can_have_different_material_scope(self):
        second = {**MIXED, "reason": "A separate commission acts on an earlier draft."}
        result = self.run_live(MIXED, second, {"supports": "SUPPORTED", "excludes": "SUPPORTED",
                                              "shared_scope": "DIFFERENT", "reason": "The actors disagree."},
                               method=protocol.SCOPE_METHOD)
        row, = result["components"]
        self.assertNotIn("first_reading", self.sent[1])
        self.assertEqual(self.sent[2]["second_reading"]["reason"], second["reason"])
        self.assertEqual(row["status"], "READERS_DISAGREE")
        self.assertNotIn("provisional_label", row)

    def test_same_sentence_can_supply_both_directions(self):
        self.original.write_text("The panel may replace allocations except finals, which it must leave intact.",
                                 encoding="utf-8")
        mixed = {"supports": [1], "excludes": [1], "reason": "The grant excludes final allocations."}
        result = self.run_live(mixed, mixed, {"supports": "SUPPORTED", "excludes": "SUPPORTED",
                                              "shared_scope": "SAME", "reason": "Power stops at final allocations."},
                               method=protocol.SCOPE_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual({entry["source_id"] for entry in row["proposal"]["evidence"]}, {1})

    def test_bounded_check_only_requests_directions_the_proposal_asserts(self):
        firm = {**MIXED, "excludes": []}
        check = {"supports": "SUPPORTED", "shared_scope": "SAME", "reason": "Both identify the same power."}
        result = self.run_live(firm, firm, check, method=protocol.BOUNDED_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(row["evidence_audit"]["excludes"], "NOT_ASSERTED")
        reading = row["proposal"]
        with self.assertRaisesRegex(ValueError, "Unexpected fields"):
            protocol.audit({**check, "excludes": "INSUFFICIENT"}, reading, scoped=True, bounded=True)
        with self.assertRaisesRegex(ValueError, "bounded explanation"):
            protocol.audit({**check, "reason": "x" * 421}, reading, scoped=True, bounded=True)

    def test_audit_cannot_add_a_direction(self):
        with self.assertRaises(ValueError):
            protocol.audit({"supports": "SUPPORTED", "excludes": "SUPPORTED", "reason": "Added a direction."},
                           {"evidence": [{"direction": "EXPLICIT"}]})
