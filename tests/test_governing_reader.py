import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from scripts.laif_governing_context import trace
from tests.test_model_backend import StubServer


class GoverningReaderTests(unittest.TestCase):
    def test_internal_reference_uses_one_complete_section_and_stops_at_next_heading(self):
        text = ("# Section 1\nApply section 2 of this policy.\n# Section 2\nThe council may revise a decision.\n"
                "# Section 3\nThe auditor cannot act.")
        _, _, refs, links, gaps = trace(text, 2, 2)
        self.assertEqual([refs[start]["line"] for start in links[2]], [3, 4])
        self.assertEqual(gaps, {})
        self.assertFalse(trace(text.replace("this policy", "the other policy"), 2, 2)[2])
        ambiguous = trace(text + "\n# Section 2\nUnrelated copy.", 2, 2)
        self.assertFalse(ambiguous[2])
        self.assertEqual(ambiguous[4][2], [{"label": "section 2", "matches": 2}])

    def test_local_reasoning_identity_and_record_exclude_private_trace(self):
        payloads = []

        def api(endpoint, data=None):
            if endpoint == "show":
                return {"details": {"parameter_size": "27B"}, "thinking": {"values": [False, "medium"]}}
            if endpoint == "tags":
                return {"models": [{"name": "test", "digest": "a" * 64}]}
            if endpoint == "version":
                return {"version": "local-test"}
            payloads.append(data)
            return {"model": "test", "done": True, "done_reason": "stop", "thinking": "private-test-marker",
                    "response": "{}", "eval_count": 12}

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.jsonl"
            model = mb.OllamaBackend("test", effort="medium")
            with patch.object(model, "_api", side_effect=api):
                result = mb.RecordingBackend(model, path).generate("system", "input", {}, 1200)
            self.assertEqual(payloads[0]["think"], "medium")
            self.assertEqual(payloads[0]["options"]["num_predict"], 4096)
            self.assertNotIn("private-test-marker", path.read_text(encoding="utf-8"))
            replay = mb.ReplayBackend(path)
            self.assertEqual(replay.identity()["options"]["local_thinking"], "medium")
            self.assertEqual(replay.generate("system", "input", {}, 1200), result)
            bad = mb.OllamaBackend("test", effort="xhigh")
            with patch.object(bad, "_api", side_effect=api), self.assertRaisesRegex(ValueError, "advertise"):
                bad.identity()

    def test_only_governing_text_enters_the_selected_item_and_replays(self):
        text = ("# Admissions\nThe panel lacks authority to:\n(a) postpone a vote;\n"
                "(b) reverse the vote.\n# Budget\nThe treasurer can reverse a payment.")

        def respond(body):
            data = json.loads(body["messages"][1]["content"])
            linked = data["segments"][0]["governed_by_offsets"]
            parents = [row for row in data["governing_lines"] if row["start"] in linked]
            self.assertEqual([row["text"] for row in parents], ["# Admissions", "The panel lacks authority to:"])
            self.assertEqual(data["segments"][0]["text"], "(b) reverse the vote.")
            self.assertNotIn("postpone", body["messages"][1]["content"])
            return json.dumps({"provides": [], "rules_out": [1], "reason": "Panel lacks authority."})

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.md"
            path.write_bytes(text.replace("\n", "\r\n").encode())
            records = Path(tmp) / "calls.jsonl"
            server = StubServer(content=respond)
            self.addCleanup(server.close)
            live = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), records)
            receipt = operative.read_with_backend(path, "Q3.0", live, 4, 4, context=True)
            self.assertEqual(receipt["reading"]["label"], "CONTRARY")
            witness = receipt["reading"]["witnesses"][0]
            self.assertEqual(text[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
            for row in receipt["governing_context"]:
                self.assertEqual(text[row["start"]:row["end"]], row["text"])
                self.assertIn(row["start"], witness["governed_by_offsets"])
            replay = operative.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), 4, 4, context=True)
            self.assertEqual(receipt["reading"], replay["reading"])
            with self.assertRaisesRegex(ValueError, "No sealed"):
                operative.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), 4, 4)
