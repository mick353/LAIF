import json
import runpy
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "docs/research/reader-functional-20261210/source_context.py"
materialize = runpy.run_path(str(SCRIPT))["materialize"]
trial = runpy.run_path(str(SCRIPT.with_name("context_trial.py")))


class DevelopmentSourceContextTests(unittest.TestCase):
    def test_target_coordinates_and_context_are_exact_unicode_slices(self):
        sources = {"source": ("å🌱 漢字 clause", "same", "same")}
        row = {"id": "sample", "component": "Q2.1", "text": "漢字", "label": "ignored"}
        result = materialize(row, sources, 2, False)
        self.assertEqual((result["target_start"], result["target_end"]), (3, 5))
        self.assertEqual((result["preceding"], result["target"], result["following"]), ("🌱 ", "漢字", " c"))
        self.assertNotIn("label", result)

    def test_withholds_ambiguous_positions_including_overlapping_matches(self):
        sources = {"one": ("aaa", "same", "same"), "two": ("baa", "same", "same")}
        result = materialize({"id": "x", "component": "Q2.1", "text": "aa"}, sources, 5, False)
        self.assertEqual((result["status"], result["match_count"]), ("ambiguous", 3))
        self.assertNotIn("target_start", result)
        self.assertNotIn("following", result)

    def test_missing_and_drifted_surroundings_are_not_original_context(self):
        sources = {"one": ("old passage in newer context", "archived", "observed")}
        row = {"id": "x", "component": "Q2.1", "text": "passage"}
        self.assertEqual(materialize({**row, "text": "absent"}, sources, 5, False)["status"], "missing")
        withheld = materialize(row, sources, 5, False)
        self.assertEqual(withheld["status"], "drifted_context_withheld")
        self.assertNotIn("preceding", withheld)
        retained = materialize(row, sources, 5, True)
        self.assertEqual(retained["status"], "observed_drift")
        self.assertEqual(retained["target"], "passage")
        self.assertEqual(retained["observed_source_sha256"], "observed")

    def test_reader_only_numbers_target_and_replays_the_actual_oriented_request(self):
        example = self
        target = "Every applicant receives reasons."
        row = {"id": "sample", "text": target, "component": "A.1.0", "expected": "hidden reference"}
        source = "Previous provision. " + target + " Separate entitlement."
        located = materialize(row, {"s": (source, "same", "same")}, 600, False)

        class Stub:
            kind = "ollama"

            def identity(self):
                return {"runtime": "stub", "model": "test", "model_digest": "fixture",
                        "backend": self.kind, "location": "local", "identity_basis": "fixture"}

            def generate(self, system, prompt, schema, max_tokens):
                data = json.loads(prompt)
                example.assertNotIn("hidden reference", prompt)
                example.assertEqual(data["segments"], [{"n": 1, "text": target}])
                example.assertEqual(data["adjacent_source_orientation_only"]["following"], " Separate entitlement.")
                return {"text": json.dumps({"provides": [1], "rules_out": [], "reason": "States the entitlement."}),
                        "finish": "stop", "usage": {}}

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            records = work / "records.jsonl"
            transport = trial["mb"]
            live = trial["predictions"]([row], [located], transport.RecordingBackend(Stub(), records), work)
            replay = trial["predictions"]([row], [located], transport.ReplayBackend(records), work)
            self.assertEqual(live, replay)
            witness = json.loads(replay)["witnesses"][0]
            self.assertEqual(witness["quote"], target[witness["start"]:witness["end"]])
            with self.assertRaises(transport.BackendError):
                trial["predictions"]([row], [{**located, "following": " A changed provision."}],
                                     transport.ReplayBackend(records), work)
