import json
from pathlib import Path
import tempfile
import unittest

from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from tests.test_model_backend import StubServer


class GoverningReaderTests(unittest.TestCase):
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
