"""The paired benchmark must accept only blind inputs and preserve long source coverage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import laif_frozen_pair as pair
from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative


class FrozenPairTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_input_inventory_has_no_label_fields(self):
        passages, rows = self.folder / "contexts.jsonl", self.folder / "rows.jsonl"
        text = "The registrar must give reasons."
        passage = {"id": "item", "component": "A.1.0", "text": text}
        metadata = {"id": "item", "component": "A.1.0", "input_sha256": reader.sha(text.encode())}
        passages.write_bytes(reader.encoded(passage) + b"\n")
        rows.write_bytes(reader.encoded(metadata) + b"\n")
        self.assertEqual(pair.blind_rows(passages, rows), [(metadata, text)])
        rows.write_bytes(reader.encoded({**metadata, "label": "EXPLICIT"}) + b"\n")
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            pair.blind_rows(passages, rows)

    def test_long_source_uses_complete_bounded_windows(self):
        original = self.folder / "document.txt"
        text = "\n".join(f"Item {n} contains ordinary documentary source words." for n in range(100))
        original.write_bytes(text.encode())
        spans = []

        def read_window(path, component, backend, *, span):
            spans.append(span)
            _, _, metadata = reader.read_passage(path, span=span)
            return {"source": metadata, "schema": operative.RECEIPT_SCHEMA,
                    "reading": {"label": "UNRESOLVED", "witnesses": []}}

        with patch.dict(pair.bench.PROFILES, {"window-check": read_window}):
            output = pair.make_reading(original, "A.1.0", None, "window-check")
        self.assertGreaterEqual(len(spans), 2)
        self.assertTrue(all(len(text[a:b].encode()) <= reader.MAX_SOURCE_BYTES for a, b in spans))
        self.assertTrue(all(any(a <= offset < b for a, b in spans) for offset in range(len(text))))
        self.assertEqual(output["reading"]["label"], "UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
