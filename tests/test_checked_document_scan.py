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
from scripts.laif_scan_checkpoint import open_checkpoint


class Stub:
    def __init__(self):
        self.requests = []
        self.interrupt = False

    def identity(self):
        return {"backend": "ollama", "model": "test", "model_digest": "1" * 64, "runtime": "Ollama",
                "version": "fixture", "options": {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"},
                "identity_basis": "fixture", "location": "local"}

    def generate(self, system, prompt, schema, limit):
        data = json.loads(prompt)
        self.requests.append(data)
        if self.interrupt and len(self.requests) == 2:
            raise OSError("Interrupted fixture.")
        fields = schema["properties"]
        if "counterexample" in fields:
            answer = {"first": {"item": 1, "quote": "missing quotation"},
                      "second": {"item": 1, "quote": "equally"}, "counterexample": "EXCLUDED",
                      "reason": "A claim was made without source support."}
        else:
            text = data["segments"][0]["text"]
            answer = {"provides": [] if "withheld" in text else [1],
                      "rules_out": [1] if "withheld" in text else [], "reason": "The passage sets a rule."}
        return {"text": json.dumps(answer), "finish": "stop", "usage": {}}


class CheckedDocumentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "results"
        self.source = Path(temp.name) / "original.txt"
        self.model = Stub()
        for target, value in ((scanner, {"runtime_identity": lambda *a: {"version": "fixture", "model_digest": "1" * 64}}),
                              (scanner.mb, {"OllamaBackend": lambda *a, **kw: self.model})):
            patcher = patch.multiple(target, **value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_read(self, component, budget):
        return document.run(self.source, self.folder, [component], "test", 11434, budget, None,
                            scanner.CHECKED, split_long_lines=True, recover_invalid=True)

    def test_interrupted_flattened_windows_resume_and_conflicting_passages_remain_distinct(self):
        self.source.write_bytes("Reasons are given for refusals. Reasons are withheld for renewals.".encode())
        self.model.interrupt = True
        first = self.run_read("A.1.0", 36)
        self.assertEqual(first["status"], "INCOMPLETE_READING")
        self.assertEqual(first["requested_components_completed"], 0)
        self.model.interrupt = False
        final = self.run_read("A.1.0", 36)
        row = next(r for r in final["components"] if r["component_id"] == "A.1.0")
        self.assertEqual(row["window_opinion_counts"], {"EXPLICIT": 1, "CONTRARY": 1})
        self.assertEqual(final["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(len(self.model.requests), 3)
        self.assertEqual(self.run_read("A.1.0", 36), document.replay(self.source, self.folder))
        self.assertEqual(len(self.model.requests), 3)
        receipt = json.loads((self.folder / row["receipt"]).read_bytes())
        self.assertEqual(receipt["processing_history"]["checkpoint_windows"], [1])
        original = self.source.read_text(encoding="utf-8")
        for witness in row["passages"]:
            self.assertEqual(original[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
        damaged = copy.deepcopy(receipt)
        damaged["windows"][0]["receipt"]["selection_answer"]["provides"] = []
        with self.assertRaises(ValueError):
            review.verify(damaged, self.folder / "source.txt")

    def test_completed_analytic_review_is_visible_without_a_firm_finding(self):
        self.source.write_bytes(b"Applications must be treated equally.")
        final = self.run_read("Q2.1", 200)
        row = next(r for r in final["components"] if r["component_id"] == "Q2.1")
        self.assertEqual(row["window_opinion_counts"], {"REVIEW": 1})
        self.assertEqual(row["witness_count"], 0)
        self.assertEqual(len(row["windows_requiring_source_review"]), 1)
        self.assertEqual(final["requested_components_completed"], 1)
        record = json.loads((self.folder / row["receipt"]).read_bytes())
        self.assertIn("source review required", review.review(record, self.folder / "source.txt"))
        self.assertEqual(final, document.replay(self.source, self.folder))

    def test_legacy_checkpoint_compatibility_still_requires_an_exact_reader_and_model(self):
        path = self.folder.parent / "legacy.sqlite"
        original = {"scanner_sha256": scanner.PRE_CHECKED_WRAPPERS[0], "reading_protocol": reader.ORIGINAL_PROTOCOL,
                    "model_digest": "a" * 64, "options": reader.OPTIONS}
        source = {"source_sha256": "b" * 64}
        current = {**original, "scanner_sha256": "c" * 64}
        with open_checkpoint(path) as checkpoint:
            checkpoint.bind(source, original)
            checkpoint.bind(source, current, compatible_wrappers=scanner.PRE_CHECKED_WRAPPERS)
            checkpoint.bind(source, original)
            with self.assertRaises(ValueError):
                checkpoint.bind(source, {**current, "model_digest": "d" * 64}, compatible_wrappers=scanner.PRE_CHECKED_WRAPPERS)
            with self.assertRaises(ValueError):
                checkpoint.bind(source, {**current, "reading_protocol": scanner.CHECKED})
