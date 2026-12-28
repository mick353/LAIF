"""Regression checks for the optional operative evidence reader."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from scripts import laif_reader_benchmark as bench
from scripts import laif_sentence_read as sentences
from tests.test_model_backend import StubServer
from tests.test_reader_eval import TEXTS, packet


class OperativeEvidenceTests(unittest.TestCase):
    def test_receipt_preserves_the_selected_occurrence_of_repeated_text(self):
        text = "The panel grants access. The panel grants access."
        start = text.rindex("The panel")
        source = {"start_offset": 0, "start_line": 1, "extracted_text_sha256": sentences.sha(text.encode())}
        reading = operative.derive({"provides": [2], "rules_out": [], "reason": "Access is express."}, text, source)
        receipt = {"schema": operative.RECEIPT_SCHEMA, "source": source, "reading": reading, "method": {}}
        row = {"id": "T1", "component": "A.1.2", "input_sha256": source["extracted_text_sha256"]}
        witness = bench.to_prediction(row, text, receipt)["witnesses"][0]
        self.assertEqual((witness["start"], witness["end"]), (start, len(text)))
        reading["witnesses"][0]["end_offset"] -= 1
        with self.assertRaisesRegex(ValueError, "offsets"):
            bench.to_prediction(row, text, receipt)

    def test_invalid_choices_and_cross_direction_conflict(self):
        text = "A benefit is available to some applicants."
        source = {"start_offset": 0, "start_line": 1}
        for ids in ([False], [0], [2], [1, 1]):
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "Invalid segment IDs"):
                operative.derive({"provides": ids, "rules_out": [], "reason": ""}, text, source)
        reading = operative.derive({"provides": [1], "rules_out": [1], "reason": ""}, text, source)
        self.assertEqual(reading["label"], "REVIEW")
        self.assertEqual(reading["witnesses"], [])

    def test_repeat_tolerance_validates_the_raw_lists_before_deduplicating(self):
        passage = "The board must publish the decision."
        source = {"start_offset": 0, "start_line": 1}
        for ids in ([1, 2, 1], [1, False, 1], [1] * (sentences.MAX_CHOICES + 1)):
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "Invalid segment IDs"):
                operative.derive({"provides": [], "rules_out": ids, "reason": ""}, passage, source,
                                 allow_repeated_ids=True)
        reading = operative.derive({"provides": [1, 1], "rules_out": [1, 1], "reason": ""}, passage, source,
                                   allow_repeated_ids=True)
        self.assertEqual(reading["label"], "REVIEW")

    def test_recheck_can_withdraw_one_direction_and_recover_the_other(self):
        def stub(body):
            prompt = json.loads(body["messages"][1]["content"])
            if prompt["question"] == "operative_evidence":
                return json.dumps({"provides": [1], "rules_out": [], "reason": "Proposed finding."})
            self.assertEqual(prompt["proposed_ids"], {"provides": [1], "rules_out": []})
            self.assertEqual([entry["n"] for entry in prompt["segments"]], [1, 2])
            return json.dumps({"provides": [], "rules_out": [2], "reason": "No binding review power."})

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.txt"
            records = Path(tmp) / "review.jsonl"
            path.write_bytes(b"Applicants may request advice. The panel has no power to alter the decision.")
            server = StubServer(content=stub)
            self.addCleanup(server.close)
            live = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), records)
            receipt = operative.read_with_backend(path, "Q3.0", live, reviewed=True)
            self.assertEqual(receipt["initial_reading"]["label"], "EXPLICIT")
            self.assertEqual(receipt["reading"]["label"], "CONTRARY")
            self.assertEqual(receipt["reading"]["witnesses"][0]["segment"], 2)
            self.assertEqual(len(server.requests), 2)
            server.close()
            replay = operative.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), reviewed=True)
            self.assertEqual(replay["reading"], receipt["reading"])
            self.assertEqual(replay["method"]["request_sha256"], receipt["method"]["request_sha256"])

    def test_benchmark_records_one_call_per_row_and_replays_bytes(self):
        def stub(body):
            prompt = json.loads(body["messages"][1]["content"])
            self.assertEqual(prompt["question"], "operative_evidence")
            self.assertIn("component_guide", prompt)
            first = prompt["segments"][0]["text"]
            result = next((answer for prefix, answer in {
                "The panel shall": {"provides": [1], "rules_out": []},
                "No appeal lies": {"provides": [], "rules_out": [1]},
                "The officer must": {"provides": [1], "rules_out": []},
            }.items() if first.startswith(prefix)), {"provides": [], "rules_out": []})
            return json.dumps({**result, "reason": "Exact evidence."})

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            packet_file, texts_file = directory / "packet.json", directory / "texts.jsonl"
            packet_file.write_bytes(json.dumps(packet()).encode())
            texts_file.write_bytes("".join(json.dumps({"id": key, "text": text}) + "\n"
                                           for key, text in TEXTS.items()).encode())
            server = StubServer(content=stub)
            self.addCleanup(server.close)
            live, replay = directory / "live.jsonl", directory / "replay.jsonl"
            args = [str(packet_file), str(texts_file), "--expect-packet-sha256",
                    sentences.sha(packet_file.read_bytes()), "--model", "stub-model",
                    "--reading-profile", operative.PROFILE, "--records", str(directory / "records.jsonl"),
                    "--no-score"]
            self.assertEqual(bench.main([*args, "--backend", "server", "--base-url", server.url,
                                         "--predictions", str(live)]), 0)
            self.assertEqual(len(server.requests), len(TEXTS))
            self.assertFalse(any("error" in json.loads(line) for line in live.read_bytes().splitlines()))
            server.close()
            self.assertEqual(bench.main([*args, "--backend", "replay", "--predictions", str(replay)]), 0)
            self.assertEqual(live.read_bytes(), replay.read_bytes())
