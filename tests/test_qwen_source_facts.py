"""Validate evidence identity and shape for the source-fact reader."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from scripts import laif_fact_scope as facts
from scripts import laif_local_read as reader
from scripts import laif_model_backend as backend
from scripts import laif_operative_evidence as operative


class SourceFactTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "source.txt"
        self.path.write_text(
            "The board can retract the notice. The review panel cannot amend the notice. "
            "The mediator cannot impose a settlement.", encoding="utf-8"
        )
        _, passage, source = reader.read_passage(self.path)
        initial = operative.derive(
            {"provides": [1], "rules_out": [2, 3], "reason": "A proposed grant and two proposed denials."},
            passage,
            source,
        )
        self.receipt = {"source": source, "reading": initial,
                        "method": {"request_sha256": "initial"}, "usage": {}}
        self.backend = Mock()

    def exercise(self, checks):
        with (patch.object(facts.checked, "read_with_backend", return_value=self.receipt),
              patch.object(facts.operative, "read_answer", return_value=(checks, {})) as model):
            result = facts.read_with_backend(self.path, "Q3.0", self.backend)
        return result, model.call_args.args[1]["schema"]

    def test_requires_distinct_nonempty_source_items_and_keeps_true_denials(self):
        reading, schema = self.exercise({
            "claim_1": {"relation": "MATCHES", "items": [2], "reason": "The panel cannot amend it."},
            "claim_2": {"relation": "OTHER_FUNCTION", "items": [3], "reason": "The clause is about settling."},
        })
        self.assertEqual(schema["required"], ["claim_1", "claim_2"])
        self.assertEqual(schema["properties"]["claim_1"]["properties"]["items"]["minItems"], 1)
        self.assertEqual(reading["reading"]["label"], "MIXED")
        self.assertEqual([witness["segment"] for witness in reading["reading"]["witnesses"]], [1, 2])

    def test_another_clause_cannot_establish_the_original_claim(self):
        reading, _ = self.exercise({
            "claim_1": {"relation": "MATCHES", "items": [3], "reason": "I cited somebody else."},
            "claim_2": {"relation": "OTHER_FUNCTION", "items": [3], "reason": "The clause is about settling."},
        })
        self.assertEqual(reading["reading"]["label"], "REVIEW")
        self.assertEqual(reading["reading"]["witnesses"], [])

    def test_omitted_candidate_fails(self):
        with self.assertRaisesRegex(ValueError, "exactly one finding per candidate"):
            self.exercise({"claim_1": {"relation": "MATCHES", "items": [2], "reason": "Evidence."}})



    def test_failed_generation_replays_and_a_new_live_run_can_retry(self):
        identity = {"backend": "local-server", "model": "example", "model_digest": "a" * 64, "options": {}}
        live = Mock(kind="local-server")
        live.identity.return_value = identity
        live.generate.side_effect = backend.BackendError("The model did not finish the requested generation normally.")
        archive = self.path.parent / "records.jsonl"
        request = ("Read the policy.", "Text", {"type": "object"}, 400)
        with self.assertRaisesRegex(backend.BackendError, "did not finish"):
            backend.RecordingBackend(live, archive).generate(*request)
        with self.assertRaisesRegex(backend.BackendError, "did not finish"):
            backend.ReplayBackend(archive).generate(*request)
        live.generate.side_effect = None
        live.generate.return_value = {"finish": "stop", "text": "{}"}
        retry = backend.ReuseLocalAnswers(live, [archive])
        self.assertEqual(retry.generate(*request), live.generate.return_value)
        self.assertEqual((retry.reused, retry.generated), (0, 1))
