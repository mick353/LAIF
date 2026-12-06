"""End-to-end benchmark: stub local server -> predictions -> sealed scoring -> offline replay."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_reader_benchmark as bench
from tests.test_model_backend import StubServer
from tests.test_reader_eval import TEXTS, packet


def answer(body):
    prompt = body["messages"][1]["content"]
    if "shall give written reasons" in prompt:
        return json.dumps({"label": "EXPLICIT", "reason": "Duty to give reasons.",
                           "evidence": [{"direction": "EXPLICIT", "quote": "The panel shall give written reasons for every refusal."}]})
    if "No appeal lies" in prompt:  # deliberately wrong direction
        return json.dumps({"label": "EXPLICIT", "reason": "Mentions appeal.",
                           "evidence": [{"direction": "EXPLICIT", "quote": "No appeal lies against a decision of the registrar."}]})
    return json.dumps({"label": "UNRESOLVED", "reason": "Not stated.", "evidence": []})


class ReaderBenchmarkTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.packet = self.dir / "packet.json"
        self.packet.write_bytes(json.dumps(packet()).encode())
        self.digest = hashlib.sha256(self.packet.read_bytes()).hexdigest()
        self.texts = self.dir / "texts.jsonl"
        self.texts.write_text("".join(json.dumps({"id": k, "text": v}) + "\n" for k, v in TEXTS.items()))

    def run_bench(self, *extra, name):
        args = [str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest, "--model", "stub-model",
                "--predictions", str(self.dir / f"{name}.jsonl"), "--result", str(self.dir / f"{name}.json"), *extra]
        self.assertEqual(bench.main(args), 0)
        return json.loads((self.dir / f"{name}.json").read_text())

    def test_live_run_is_scored_and_replays_without_a_model(self):
        server = StubServer(content=answer)
        self.addCleanup(server.close)
        records = self.dir / "records.jsonl"
        live = self.run_bench("--backend", "server", "--base-url", server.url, "--records", str(records), name="live")
        s = live["summary"]
        self.assertEqual(s["n"], 4)
        self.assertEqual(s["exact_match_rate"]["k"], 2)          # R1 explicit, R3 unresolved
        self.assertEqual(s["wrong_firm_rate"]["k"], 1)           # R2 read the wrong way
        self.assertEqual(s["exact_quote_rate"]["value"], 1.0)
        self.assertFalse(live["pass_marks"]["all_pass"])
        server.close()
        replay = self.run_bench("--backend", "replay", "--records", str(records), name="replay")
        self.assertEqual(replay["summary"], live["summary"])
        self.assertEqual((self.dir / "live.jsonl").read_bytes(), (self.dir / "replay.jsonl").read_bytes())

    def test_existing_outputs_and_wrong_seal_are_refused(self):
        (self.dir / "taken.jsonl").write_text("")
        with self.assertRaises(SystemExit):
            bench.main([str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest, "--model", "m",
                        "--predictions", str(self.dir / "taken.jsonl")])
        with self.assertRaises(SystemExit):
            bench.main([str(self.packet), str(self.texts), "--expect-packet-sha256", "0" * 64, "--model", "m",
                        "--predictions", str(self.dir / "new.jsonl")])

    def test_no_score_writes_the_same_predictions_and_no_result(self):
        server = StubServer(content=answer)
        self.addCleanup(server.close)
        records = self.dir / "records.jsonl"
        args = [str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest, "--model", "stub-model",
                "--backend", "server", "--base-url", server.url, "--records", str(records)]
        self.assertEqual(bench.main(args + ["--predictions", str(self.dir / "only.jsonl"), "--no-score"]), 0)
        self.assertEqual(len((self.dir / "only.jsonl").read_text().splitlines()), 4)
        self.assertEqual(list(self.dir.glob("*.json")), [self.dir / "packet.json"])
        server.close()
        replay = [str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest, "--model", "stub-model",
                  "--backend", "replay", "--records", str(records), "--predictions", str(self.dir / "again.jsonl")]
        self.assertEqual(bench.main(replay + ["--no-score"]), 0)
        self.assertEqual((self.dir / "only.jsonl").read_bytes(), (self.dir / "again.jsonl").read_bytes())
        with self.assertRaises(SystemExit):
            bench.main(replay[:-1] + [str(self.dir / "x.jsonl"), "--no-score", "--result", str(self.dir / "x.json")])


if __name__ == "__main__":
    unittest.main()
