"""Checked scope scans replay every accepted window from embedded records."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_read_document as document
from scripts import laif_review_local_scan as review
from scripts import laif_scan_local_readings as scanner
from scripts import laif_scope_windows as scope
from scripts.laif_scan_checkpoint import open_checkpoint
from tests.test_located_reading_source import docx, paragraph


class PinnedModel:
    kind = "local-server"

    def __init__(self):
        self.calls = 0
        self.fail = False
        self.model = {
            "runtime": "llama.cpp", "backend": self.kind, "location": "local", "model": "unit-test",
            "version": "fixture-runtime", "model_digest": "5" * 64, "identity_basis": "test pin",
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192},
        }

    def identity(self):
        return self.model

    def generate(self, system, prompt, schema, max_tokens):
        self.calls += 1
        data = json.loads(prompt)
        text = data["segments"][0]["text"]
        if self.fail and "committee" in text:
            raise ValueError("The test backend was interrupted.")
        if "candidate_denials" in data:
            answer = {"checks": [{"candidate": 1, "finding": "DIFFERENT_FUNCTION", "evidence": [],
                                  "reason": "Scheduling is a different function."}]}
        elif "board" in text:
            answer = {"provides": [1], "rules_out": [], "reason": "The board revises decisions."}
        else:
            answer = {"provides": [], "rules_out": [1], "reason": "Committee may not schedule hearings."}
        return {"text": json.dumps(answer), "finish": "stop", "usage": {"input_tokens": 10, "output_tokens": 7}}


class ScopeDocumentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "example.txt"
        self.path.write_bytes(b"The board can change its decision.\nThe committee cannot schedule hearings.\n")
        self.backend = PinnedModel()

    def scan(self, **kwargs):
        return scanner.scan(self.path, "Q3.0", "unit-test", window_bytes=44,
                            protocol=scope.PROTOCOL, backend=self.backend, **kwargs)

    def test_source_and_archive_are_replayed_and_tampering_is_rejected(self):
        report = self.scan()
        self.assertEqual(report["coverage"]["accepted_window_opinion_counts"], {"EXPLICIT": 1, "UNRESOLVED": 1})
        self.assertEqual(self.backend.calls, 3)
        self.assertEqual(report["witness_index"][0]["exact_quote"], "The board can change its decision.")
        review.verify(report, self.path)
        self.assertEqual(self.backend.calls, 3)
        changed = copy.deepcopy(report)
        calls = changed["windows"][1]["receipt"]["sealed_model_calls"]
        calls[0]["response"]["text"] = "{}"
        with self.assertRaisesRegex(ValueError, "does not match its seal"):
            review.verify(changed, self.path)
        changed = copy.deepcopy(report)
        changed["windows"][1]["receipt"]["reading"]["label"] = "CONTRARY"
        with self.assertRaisesRegex(ValueError, "differs from its sealed offline replay"):
            review.verify(changed, self.path)

    def test_checkpoints_reuse_verified_windows_and_retry_an_interruption(self):
        file = self.root / "checkpoint.sqlite"
        self.backend.fail = True
        with open_checkpoint(file) as checkpoint:
            partial = self.scan(checkpoint=checkpoint)
        self.assertFalse(partial["coverage"]["all_windows_read"])
        self.backend.fail = False
        with open_checkpoint(file) as checkpoint:
            completed = self.scan(checkpoint=checkpoint)
        self.assertEqual(completed["processing_history"]["checkpoint_windows"], [1])
        self.assertEqual(self.backend.calls, 4)
        review.verify(completed, self.path)
        self.backend.model["version"] = "another-runtime"
        with open_checkpoint(file) as checkpoint, self.assertRaisesRegex(ValueError, "Checkpoint source"):
            self.scan(checkpoint=checkpoint)

    def test_native_document_replay_and_repeated_identical_windows(self):
        original = self.root / "source.docx"
        text = "The board can change its decision."
        docx(original, paragraph(text) + paragraph(text))
        folder = self.root / "run"
        plan = document.discover(original, ["Q3.0"], 44, protocol=scope.PROTOCOL)[2]
        self.assertTrue(plan["calls_per_window_may_vary"])
        self.assertEqual(plan["planned_window_readings"], 2)
        result = document.run(original, folder, ["Q3.0"], "unit-test", None, 44, None,
                              scope.PROTOCOL, backend=self.backend)
        self.assertEqual(result["status"], "REQUESTED_SCOPE_READ")
        target = next(row for row in result["components"] if row["component_id"] == "Q3.0")
        self.assertEqual([a["original_locations"] for a in target["passages"]],
                         [["Paragraph 1"], ["Paragraph 2"]])
        with patch.object(self.backend, "generate", side_effect=AssertionError("replay attempted generation")):
            self.assertEqual(document.render(document.replay(original, folder)), document.render(result))

    def test_weights_pin_is_required_before_any_model_call(self):
        self.backend.model["model_digest"] = None
        with self.assertRaisesRegex(ValueError, "pinned weights"):
            self.scan()
        self.assertEqual(self.backend.calls, 0)


if __name__ == "__main__":
    unittest.main()
