import tempfile
import unittest
from pathlib import Path

from scripts import laif_provision_proof as reader
from scripts.laif_model_backend import BackendError
from tests.test_reader_proof_integrity import ProofReplies


def fact(subject, condition="", status="SUPPORTS", item=1):
    return {"operation": "The target states the requirement.", "decision": subject, "basis_item": item,
            "basis": condition, "status": status}


class PerProvisionEvidenceTests(unittest.TestCase):
    def test_independent_provisions_survive_a_misattributed_condition(self):
        lines = ["The fee may be waived on request.", "The bond may be waived if the gallery closes.",
                 "A booking may be waived in a flood.", "An overseas licence can never be waived."]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "notice.txt"
            p.write_bytes("\r\n".join(lines).encode())
            replies = ProofReplies([{"provides": [1, 2, 3], "rules_out": [4], "reason": "Several rules."},
                                    fact("fee may be waived", "gallery closes"),
                                    fact("bond may be waived", "gallery closes"),
                                    fact("booking may be waived", "in a flood")])
            result = reader.read_with_backend(p, "Q2.2", replies)
            self.assertEqual(result["reading"]["label"], "MIXED")
            self.assertEqual([w["segment"] for w in result["reading"]["witnesses"]], [2, 3, 4])
            self.assertEqual([c["status"] for c in result["provision_checks"]], ["UNCLEAR", "SUPPORTS", "SUPPORTS"])
            for check in result["provision_checks"][1:]:
                part = check["proof"]["basis"]
                self.assertEqual("\n".join(lines)[part["start_offset"]:part["end_offset"]], check["answer"]["basis"])

    def test_governing_item_ids_and_unique_substrings_are_checked(self):
        parts = [{"start": 30, "text": "A waiver is available."}, {"start": 0, "text": "During a declared outage:"}]
        status, checks = reader.verify(fact("waiver is available", "declared outage", item=2), parts)
        self.assertEqual(status, "SUPPORTS")
        self.assertEqual(checks["basis"]["start_offset"], 9)
        with self.assertRaises(ValueError):
            reader.verify(fact("waiver is available", "declared outage", item=1), parts)
        with self.assertRaises(ValueError):
            reader.verify(fact("available", "declared outage", item=2), [dict(parts[0], text="available available"), parts[1]])

    def test_identity_change_during_an_individual_proof_stops_the_reading(self):
        class Changed(ProofReplies):
            calls = 0

            def identity(self):
                return {**super().identity(), "model_digest": str(self.calls >= 2)}

            def generate(self, *args):
                self.calls += 1
                return super().generate(*args)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "rule.txt"
            p.write_text("The board applies a common rent scale.", encoding="utf-8")
            backend = Changed([{"provides": [1], "rules_out": [], "reason": "Common rent scale."},
                               fact("board applies", "common rent scale")])
            with self.assertRaisesRegex(BackendError, "identity changed"):
                reader.read_with_backend(p, "Q2.1", backend)
