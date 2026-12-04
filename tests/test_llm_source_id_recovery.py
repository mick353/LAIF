import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_llm_review as llm
from tests.test_llm_session import LocalRuntime


class SourceIdRecovery(unittest.TestCase):
    def test_a_rejected_quote_requires_a_new_model_decision_and_replays_offline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "source.txt"
            path.write_text("First unit.\nEqual wording.\nOther material.\nEqual wording.", encoding="utf-8")
            runtime, prompts = LocalRuntime(), []

            def respond(port, endpoint, payload=None):
                if endpoint != "generate":
                    return runtime(port, endpoint, payload)
                prompts.append(json.loads(payload["prompt"]))
                if len(prompts) == 1:
                    evidence = {"quote": "Equal wording.", "direction": "EXPLICIT", "passage": 1}
                elif len(prompts) == 2:
                    self.assertIn("[4] Equal wording.", prompts[-1]["source_passages"][0]["text"])
                    evidence = {"id": 4, "direction": "EXPLICIT"}
                else:
                    evidence = {"quote": "Other material.", "direction": "EXPLICIT", "passage": 1}
                answer = {"label": "EXPLICIT", "reason": "Synthetic protocol test.", "evidence": [evidence]}
                if len(prompts) == 3:
                    answer["verdict"] = "AGREES"
                return {**runtime.response, "response": json.dumps(answer)}

            with patch.object(reader, "request", side_effect=respond):
                report = llm.review(path, root / "records", runtime.model, 11434, 0, ["Q3.0"], passage_bytes=1024)
                resumed = llm.review(path, root / "records", runtime.model, 11434, 0, ["Q3.0"], passage_bytes=1024)
            self.assertEqual(len(prompts), 3)
            self.assertEqual(report, resumed)
            row, = report["components"]
            witness, = row["proposal"]["evidence"]
            self.assertEqual((witness["line"], witness["quote"]), (4, "Equal wording."))
            self.assertEqual(row["status"], "PROVISIONAL_SOURCE_READING")
            self.assertTrue((root / "records/session-rejections/Q3.0-read").is_dir())
            with patch.object(reader, "request", side_effect=AssertionError("Offline called runtime")):
                self.assertEqual(llm.review(path, root / "records", offline=True), report)

    def test_distant_numbered_anchors_and_repeated_wording_keep_distinct_offsets(self):
        text = "Equal wording.\nSome excluded text.\nEqual wording."
        start = text.rindex("Equal")
        spans = [(0, len("Equal wording.")), (start, len(text))]
        indexed = llm.citation_ids.units(text, spans)
        chosen = {"ids": [1, 2], "overflow": False}
        self.assertEqual(llm.select_ids(chosen, text, spans, indexed), (spans, False))
        with self.assertRaises(ValueError):
            llm.select_ids({**chosen, "ids": [1, 1]}, text, spans, indexed)
        with self.assertRaises(ValueError):
            llm.select_ids({**chosen, "ids": [0]}, text, spans, indexed)
        value = {"label": "CONTRARY", "evidence": [{"id": 2, "direction": "CONTRARY"}], "reason": "Test"}
        verified = llm.ground(value, text, spans, {"units": []}, source_units=indexed)
        self.assertEqual(verified["evidence"][0]["start"], start)
        self.assertEqual(verified["evidence"][0]["passage"], 2)
