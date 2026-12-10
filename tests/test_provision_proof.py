import tempfile
import unittest
from pathlib import Path

from scripts import laif_provision_proof as reader
from scripts import laif_provision_choices as choices
from scripts import laif_reader_benchmark as bench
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

    def test_closed_choices_bind_only_to_focus_or_governing_source_and_keep_offsets(self):
        pieces = [{"start": 20, "text": "Étudier le dossier, appliquer la règle."},
                  {"start": 0, "text": "En cas de panne:"}]
        units = choices.units(pieces)
        answer = {"operation": "The provision applies the rule on failure.", "status": "YES", "focus": 2, "basis": 3}
        status, anchors = choices.verify(answer, units)
        self.assertEqual(status, "SUPPORTS")
        self.assertEqual(anchors["focus"]["start_offset"], 20 + pieces[0]["text"].index("appliquer"))
        self.assertEqual(anchors["basis"]["end_offset"], len(pieces[1]["text"]))
        for bad in ({"focus": 3}, {"basis": 0}, {"basis": True}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                choices.verify(answer | bad, units)

    def test_identical_provision_requests_are_recorded_once_and_still_check_identity(self):
        backend = ProofReplies([{"value": 7}])
        unique = bench.DistinctRequests(backend)
        args = ("test", "same source", {}, 10)
        first = unique.generate(*args)
        self.assertEqual(first['text'], '{"value": 7}')
        self.assertEqual(unique.generate(*args), first)
        backend.identity = lambda: {"model_digest": "changed"}
        with self.assertRaisesRegex(BackendError, "identity changed"):
            unique.generate(*args)
