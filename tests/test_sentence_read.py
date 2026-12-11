"""Reader v2 sentence-choice profile for small local models (no real model)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_local_read as reader
from scripts import laif_model_backend as mb
from scripts import laif_reader_benchmark as bench
from scripts import laif_sentence_read as sr
from tests.test_model_backend import StubServer
from tests.test_reader_eval import TEXTS, packet

PASSAGE = "Applicants receive written reasons. Sealed cases receive no reasons; requests must arrive within 30 days.\nEnd"
SOURCE = {"start_offset": 10, "start_line": 3}


def pick(*segs, concerns="this_function", force="operative"):
    return {"choices": [{"segment": n, "concerns": concerns, "force": force} for n in segs], "reason": "Read."}


class SegmentTests(unittest.TestCase):
    def test_segments_are_exact_and_ordered(self):
        spans = sr.segments(PASSAGE)
        self.assertEqual([PASSAGE[a:b] for a, b in spans],
                         ["Applicants receive written reasons.", "Sealed cases receive no reasons;",
                          "requests must arrive within 30 days.", "End"])

    def test_labels_and_witness_offsets(self):
        r = sr.derive({"provides": pick(1), "rules_out": pick(2)}, PASSAGE, SOURCE)
        self.assertEqual(r["label"], "MIXED")
        for w in r["witnesses"]:
            a = w["start_offset"] - SOURCE["start_offset"]
            self.assertEqual(PASSAGE[a:a + len(w["exact_quote"])], w["exact_quote"])
        self.assertEqual(sr.derive({"provides": pick(1), "rules_out": pick(3, force="condition_on_grant")},
                                   PASSAGE, SOURCE)["label"], "EXPLICIT")
        self.assertEqual(sr.derive({"provides": pick(1, concerns="neighbouring_object"), "rules_out": pick()},
                                   PASSAGE, SOURCE)["label"], "UNRESOLVED")

    def test_missing_segments_and_double_choices_are_held_for_review(self):
        self.assertEqual(sr.derive({"provides": pick(9), "rules_out": pick()}, PASSAGE, SOURCE)["label"], "REVIEW")
        self.assertEqual(sr.derive({"provides": pick(9, 1), "rules_out": pick()}, PASSAGE, SOURCE)["label"], "EXPLICIT")
        self.assertEqual(sr.derive({"provides": pick(2), "rules_out": pick(2)}, PASSAGE, SOURCE)["label"], "REVIEW")
        with self.assertRaises(ValueError):
            sr.derive({"provides": {"choices": [{"segment": True, "concerns": "this_function", "force": "operative"}],
                                    "reason": ""}, "rules_out": pick()}, PASSAGE, SOURCE)


def stub(body):
    system, prompt = body["messages"][0]["content"], json.loads(body["messages"][1]["content"])
    question = "provides" if system == sr.QUESTIONS["provides"] else "rules_out"
    assert prompt["question"] == question and "component_guide" in prompt
    first = prompt["segments"][0]["text"]
    plan = {("The panel shall", "provides"): [1], ("No appeal lies", "rules_out"): [1],
            ("The officer must", "provides"): [1], ("The officer must", "rules_out"): []}
    segs = next((v for (k, q), v in plan.items() if first.startswith(k) and q == question), [])
    return json.dumps(pick(*segs))


class SentenceBenchmarkTests(unittest.TestCase):
    def test_bound_and_historical_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.txt"
            source.write_text(PASSAGE, encoding="utf-8")
            archive = Path(tmp) / "records.jsonl"
            server = StubServer(content=stub)
            self.addCleanup(server.close)
            backend = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), archive)
            component = "A.1.0"
            for question in sr.QUESTIONS:
                backend.generate(sr.QUESTIONS[question], sr.make_prompt(component, PASSAGE, question),
                                 sr.LEGACY_SCHEMA, sr.MAX_ANSWER_TOKENS)
            older = sr.read_with_backend(source, component, mb.ReplayBackend(archive))
            self.assertEqual(older["method"]["reading_protocol"], "sentence-choice-v5")
            self.assertEqual(older["method"]["request_sha256"], sr.request_sha256(component, PASSAGE, sr.LEGACY_SCHEMA))
            current = sr.read_with_backend(source, component, backend)
            self.assertEqual(current["method"]["reading_protocol"], "sentence-choice-v6")
            self.assertNotEqual(current["method"]["request_sha256"], older["method"]["request_sha256"])
            self.assertEqual(current["reading"], older["reading"])
            for _, body, _ in server.requests[-2:]:
                schema = body["response_format"]["json_schema"]["schema"]
                self.assertEqual(schema["properties"]["choices"]["maxItems"], sr.MAX_CHOICES)
            with self.assertRaisesRegex(mb.BackendError, "two complete"):
                sr.read_with_backend(source, component, mb.ReplayBackend(archive))
            with self.assertRaises(ValueError):
                sr.derive({"provides": pick(*range(1, 10)), "rules_out": pick()}, PASSAGE, SOURCE)

    def test_passage_cli_preserves_selected_lines_through_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "policy.txt"
            line = "The panel shall reverse an incorrect decision."
            source.write_bytes(("Introduction.\n" + line + "\nEnd.").encode("utf-8"))
            archive = folder / "answers.jsonl"
            live, replay = folder / "live.json", folder / "replay.json"
            server = StubServer(content=stub)
            self.addCleanup(server.close)
            shared = [str(source), "--component", "Q3.0", "--start-line", "2", "--end-line", "2",
                      "--reading-profile", "sentences", "--records", str(archive)]
            reader.main(shared + ["--model", "stub-model", "--base-url", server.url, "--output", str(live)])
            self.assertEqual(len(server.requests), 2)
            result = json.loads(live.read_bytes())
            self.assertEqual(result["schema"], sr.RECEIPT_SCHEMA)
            self.assertEqual(result["method"]["reading_protocol"], sr.PROTOCOL)
            self.assertEqual(result["reading"]["label"], "EXPLICIT")
            witness, = result["reading"]["witnesses"]
            self.assertEqual((witness["extracted_line"], witness["start_offset"], witness["exact_quote"]),
                             (2, len("Introduction.\n"), line))
            reader.main(shared + ["--backend", "replay", "--output", str(replay)])
            saved = json.loads(replay.read_bytes())
            self.assertEqual(result["reading"], saved["reading"])
            self.assertEqual(result["source"], saved["source"])
            self.assertTrue(saved["method"]["replayed"])
            self.assertEqual(len(server.requests), 2)

    def test_two_calls_per_row_scored_and_replayed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "packet.json").write_bytes(json.dumps(packet()).encode())
            digest = hashlib.sha256((d / "packet.json").read_bytes()).hexdigest()
            (d / "texts.jsonl").write_text("".join(json.dumps({"id": k, "text": v}) + "\n" for k, v in TEXTS.items()))
            server = StubServer(content=stub)
            self.addCleanup(server.close)
            common = [str(d / "packet.json"), str(d / "texts.jsonl"), "--expect-packet-sha256", digest, "--model",
                      "stub-model", "--reading-profile", "sentences", "--records", str(d / "rec.jsonl")]
            self.assertEqual(bench.main(common + ["--backend", "server", "--base-url", server.url,
                                                  "--predictions", str(d / "live.jsonl"), "--result", str(d / "r.json")]), 0)
            self.assertEqual(len(server.requests), 8)
            result = json.loads((d / "r.json").read_text())
            self.assertEqual(result["summary"]["exact_quote_rate"]["value"], 1.0)
            self.assertEqual(result["summary"]["exact_match_rate"]["k"], 3)  # R4 MIXED read as EXPLICIT by the stub
            server.close()
            self.assertEqual(bench.main(common + ["--backend", "replay", "--predictions", str(d / "replay.jsonl"),
                                                  "--no-score"]), 0)
            self.assertEqual((d / "live.jsonl").read_bytes(), (d / "replay.jsonl").read_bytes())


if __name__ == "__main__":
    unittest.main()
