"""Validate evidence identity and shape for the source-fact reader."""
from copy import deepcopy
import json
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
                        "method": {"request_sha256": "initial", "system_prompt_sha256": "initial"}, "usage": {}}
        self.backend = Mock()

    def exercise(self, checks):
        with (patch.object(facts.checked, "read_with_backend", return_value=self.receipt),
              patch.object(facts.operative, "read_answer", return_value=(checks, {})) as model):
            result = facts.read_with_backend(self.path, "Q3.0", self.backend)
        return result, model.call_args.args[1]["schema"]

    def anchored(self, checks):
        with (patch.object(facts.checked, "read_with_backend", return_value=self.receipt),
              patch.object(facts.operative, "read_answer", return_value=(checks, {})) as model):
            result = facts.read_anchored_cases(self.path, "Q3.0", self.backend)
        return result, model.call_args.args[1]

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

    def test_anchored_candidates_allow_governing_context_without_replacing_evidence(self):
        checks = {
            "claim_1": {"operative_item": 2, "context_items": [1], "reason": "The panel cannot amend it.",
                        "relation": "MATCHES"},
            "claim_2": {"operative_item": 3, "context_items": [], "reason": "The clause only concerns settlement.",
                        "relation": "OTHER_FUNCTION"},
        }
        reading, request = self.anchored(checks)
        schema = request["schema"]["properties"]
        self.assertEqual(schema["claim_1"]["properties"]["operative_item"]["enum"], [2])
        self.assertEqual(schema["claim_2"]["properties"]["operative_item"]["enum"], [3])
        self.assertIn("source_items derived from its exact quotation offsets", request["system"])
        self.assertEqual(json.loads(request["prompt"])["candidate_findings"]["claim_1"]["source_items"], [2])
        self.assertEqual(reading["source_fact_checks"]["candidate_items"], {"claim_1": [2], "claim_2": [3]})
        self.assertEqual(reading["method"]["reading_protocol"], facts.ANCHORED_CASE_PROTOCOL)
        self.assertEqual(reading["reading"]["label"], "MIXED")
        self.assertEqual([witness["segment"] for witness in reading["reading"]["witnesses"]], [1, 2])

    def test_anchored_operative_item_cannot_be_substituted_by_context(self):
        reading, _ = self.anchored({
            "claim_1": {"operative_item": 3, "context_items": [2], "reason": "An adjacent passage gave the answer.",
                        "relation": "MATCHES"},
            "claim_2": {"operative_item": 3, "context_items": [], "reason": "The clause only concerns settlement.",
                        "relation": "OTHER_FUNCTION"},
        })
        self.assertEqual(reading["reading"]["label"], "REVIEW")
        self.assertEqual(reading["reading"]["witnesses"], [])

    def test_conflicting_verdict_is_rechecked_only_for_the_affected_candidate(self):
        initial = {
            "claim_1": {"operative_item": 2, "context_items": [], "reason": "MATCHES", "relation": "CONDITION_ONLY"},
            "claim_2": {"operative_item": 3, "context_items": [], "reason": "The clause concerns settlement.",
                        "relation": "OTHER_FUNCTION"},
        }
        for reason, label in (("It removes the panel's power to amend the notice.", "MIXED"), ("MATCHES", "REVIEW")):
            revised = {"claim_1": {**initial["claim_1"], "relation": "MATCHES", "reason": reason}}
            with (patch.object(facts.checked, "read_with_backend", return_value=deepcopy(self.receipt)),
                  patch.object(facts.operative, "read_answer", side_effect=[(initial, {}), (revised, {})]) as model):
                result = facts.read_anchored_cases(self.path, "Q3.0", self.backend)
            self.assertEqual(model.call_count, 2)
            recheck = model.call_args.args[1]
            self.assertEqual(recheck["schema"]["required"], ["claim_1"])
            self.assertEqual(result["source_fact_checks"]["initial_findings"], initial)
            self.assertEqual(result["reading"]["label"], label)

    def test_anchored_source_numbers_use_offsets_when_quotes_repeat(self):
        self.path.write_text("Header.\nThe board can act. The board can act.", encoding="utf-8")
        _, passage, source = reader.read_passage(self.path, 2, 2)
        self.assertGreater(source["start_offset"], 0)
        initial = operative.derive(
            {"provides": [], "rules_out": [2], "reason": "A proposed denial in the second item."}, passage, source,
        )
        self.receipt.update(source=source, reading=initial)
        with (patch.object(facts.checked, "read_with_backend", return_value=self.receipt),
              patch.object(facts.operative, "read_answer", return_value=({
                  "claim_1": {"operative_item": 2, "context_items": [], "reason": "It supplies the power.",
                              "relation": "OTHER_FUNCTION"},
              }, {})) as model):
            result = facts.read_anchored_cases(self.path, "Q3.0", self.backend, 2, 2)
        self.assertEqual(result["reading"]["label"], "UNRESOLVED")
        fields = model.call_args.args[1]["schema"]["properties"]["claim_1"]["properties"]
        self.assertEqual(fields["operative_item"]["enum"], [2])

    def test_duplicate_source_ids_still_pass_through_scope_checks(self):
        self.path.write_text("The board can amend a grade. The clerk cannot reschedule a hearing.", encoding="utf-8")
        self.backend.identity.return_value = {
            "model": "test", "model_digest": "a" * 64, "runtime": "llama.cpp", "version": "test",
            "backend": "local-server", "identity_basis": "test pin", "location": "local",
        }
        raw = {"provides": [1, 1], "rules_out": [2, 2], "reason": "Proposed grant and denial."}
        checks = {
            "claim_1": {"operative_item": 2, "context_items": [], "reason": "Scheduling is a different function.",
                        "relation": "OTHER_FUNCTION"},
        }
        with patch.object(facts.operative, "read_answer", side_effect=[(raw, {}), (checks, {})]) as model:
            result = facts.read_anchored_cases(self.path, "Q3.0", self.backend)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(result["selection_answer"], raw)
        self.assertEqual(raw["rules_out"], [2, 2])
        self.assertEqual(result["source_fact_checks"]["initial_reading"]["label"], "MIXED")
        self.assertEqual(len(result["source_fact_checks"]["initial_reading"]["witnesses"]), 2)
        self.assertEqual(result["reading"]["label"], "EXPLICIT")
        with (patch.object(facts.operative, "read_answer", return_value=(raw, {})),
              self.assertRaisesRegex(ValueError, "Invalid segment IDs")):
            facts.read_cases(self.path, "Q3.0", self.backend)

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
