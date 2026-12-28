"""Regression coverage for source-scope routing and explicit denials."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import laif_denial_audit as audit
from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative


class SourceScopeReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "source.txt"
        self.path.write_bytes(b"The board may revise the decision. The committee cannot set its hearing date.")
        _, self.passage, self.source = base.read_passage(self.path)
        self.initial = operative.derive({"provides": [1], "rules_out": [2], "reason": "Two claims."},
                                        self.passage, self.source)
        self.result = {"source": self.source, "reading": self.initial, "usage": {},
                       "method": {"request_sha256": "first"}}
        self.backend = Mock()

    def run_denial(self, finding, evidence):
        answer = {"checks": [{"candidate": 1, "finding": finding, "evidence": evidence, "reason": "Scope checked."}]}
        with patch.object(audit.operative, "read_answer", return_value=(answer, {})):
            return audit.audit_reading(copy.deepcopy(self.result), self.path, "Q3.0", self.backend, None, None)

    def test_different_power_does_not_count_as_opposite_direction(self):
        result = self.run_denial("DIFFERENT_FUNCTION", [])
        self.assertEqual(result["reading"]["label"], "EXPLICIT")
        self.assertEqual(result["reading"]["witnesses"], self.initial["witnesses"][:1])
        self.assertEqual(result["denial_audit"]["initial_reading"]["label"], "MIXED")

    def test_denial_requires_a_source_location_and_missing_proof_is_reviewed(self):
        self.assertEqual(self.run_denial("DIRECT_DENIAL", [2])["reading"]["label"], "MIXED")
        for evidence in ([], [99], [True]):
            with self.subTest(evidence=evidence):
                result = self.run_denial("DIRECT_DENIAL", evidence)
                self.assertEqual(result["reading"]["label"], "REVIEW")
                self.assertEqual(result["reading"]["witnesses"], [])

    def test_independent_check_only_runs_on_review(self):
        for label in ("REVIEW", "MIXED", "UNRESOLVED"):
            with self.subTest(label=label):
                initial = copy.deepcopy(self.result)
                initial["reading"]["label"] = label
                with (patch.object(audit.checked, "read_with_backend", return_value=initial) as first,
                      patch.object(audit.independent, "audit_reading", return_value=initial) as independent,
                      patch.object(audit, "audit_reading", return_value=initial) as denial):
                    result = audit.read_combined(self.path, "Q3.0", self.backend)
                    self.assertEqual(first.call_count, 1)
                    self.assertEqual(independent.call_count, int(label == "REVIEW"))
                    self.assertEqual(denial.call_count, int(label != "REVIEW"))
                    self.assertEqual(result["method"]["reading_protocol"], "checked-scope-review-v1")


if __name__ == "__main__":
    unittest.main()
