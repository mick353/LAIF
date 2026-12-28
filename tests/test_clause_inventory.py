import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_inventory_read as inventory
from scripts import laif_model_backend as mb
from tests.test_model_backend import StubServer


class InventoryTests(unittest.TestCase):
    def test_every_item_checked_and_only_exact_opposing_quotes_count(self):
        def answer(body):
            data = json.loads(body["messages"][1]["content"])
            self.assertEqual(len(data["segments"]), 5)
            return json.dumps({key: {"operation": "Scoped source reading.",
                                     "supplies": "must give reasons" if key == "1" else "",
                                     "withholds": "has no duty to explain" if key == "5" else ""}
                               for key in data["assigned_items"]})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "appeal.md"
            path.write_bytes(b"A panel must give reasons. Rule one. Rule two. Rule three. A mediator has no duty to explain.")
            records = path.with_suffix(".jsonl")
            server = StubServer(content=answer)
            self.addCleanup(server.close)
            result = inventory.read_with_backend(path, "A.1.0", mb.RecordingBackend(
                mb.LocalServerBackend(server.url, "stub-model"), records))
            self.assertEqual(result["reading"]["label"], "MIXED")
            self.assertEqual(list(result["inventory"]), list("12345"))
            for witness in result["reading"]["witnesses"]:
                self.assertEqual(path.read_text()[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
            self.assertEqual(result["reading"], inventory.read_with_backend(path, "A.1.0", mb.ReplayBackend(records))["reading"])
