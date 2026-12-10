import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_model_backend as mb
from scripts import laif_claim_object as checked
from scripts.laif_review_local_reading import review


class OffsetSourceTests(unittest.TestCase):
    def test_derived_unicode_lines_and_slice_limited_governing_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "policy.md")
            path.write_bytes(("# Procedure\r\nThe panel shall:\r\n(a) See section 9 of this policy. "
                              "Explain the award to Zoë.\r\nRetain the decision.").encode())
            text, _ = reader.read_source(path)
            lo = text.index("Explain")
            hi = text.index("Retain") + len("Retain")
            _, passage, identity = reader.read_passage(path, span=(lo, hi))
            self.assertEqual((identity["start_line"], identity["end_line"]), (3, 4))
            self.assertEqual(passage, "Explain the award to Zoë.\nRetain")
            with self.assertRaisesRegex(ValueError, "requested original lines"):
                reader.read_passage(path, 2, 4, span=(lo, hi))
            with self.assertRaisesRegex(ValueError, "within the LF-normalised extraction"):
                reader.read_passage(path, span=(lo, len(text) + 1))

            class GoverningStub:
                def identity(self):
                    return {"location": "local", "backend": "stub", "runtime": "stub", "model": "stub",
                            "identity_basis": "fixture"}

                def generate(self, system, prompt, schema, limit):
                    answer = {"provides": [1], "rules_out": [], "reason": "The award must be explained."}
                    if "binding" in schema["properties"]:
                        answer["binding"] = "The panel explains the award."
                    return {"text": json.dumps(answer), "finish": "stop"}

            receipt = checked.read_with_backend(path, "A.1.0", GoverningStub(), span=(lo, hi))
            self.assertFalse(receipt["unresolved_internal_references"])
            self.assertEqual(receipt["reading"]["witnesses"][0]["start_offset"], lo)
            self.assertIn("Selected characters", review(receipt, path))
            modified = copy.deepcopy(receipt)
            del modified["method"]["source_selection_sha256"]
            with self.assertRaisesRegex(ValueError, "lacks its character-selection digest"):
                review(modified, path)

    def test_standard_cli_replays_selected_characters_and_rejects_a_move_to_an_identical_occurrence(self):
        quote = "Applicants may request their reasons."
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "source.txt")
            path.write_bytes(("Préface.\r\n" + quote + " " + quote).encode())
            source_text, _ = reader.read_source(path)
            lo, hi = source_text.index(quote), source_text.index(quote) + len(quote)
            records, output = Path(tmp, "records.jsonl"), Path(tmp, "reading.json")

            class StandardStub:
                kind = "ollama"

                def identity(self):
                    return {"location": "local", "backend": self.kind, "runtime": "fixture", "model": "test",
                            "model_digest": "fixture", "identity_basis": "fixture", "version": "1",
                            "options": {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}}

                def generate(self, system, prompt, schema, limit):
                    answer = {"label": "EXPLICIT", "reason": "Applicants can obtain their own reasons.",
                              "evidence": [{"quote": quote, "direction": "EXPLICIT"}]}
                    return {"text": json.dumps(answer), "finish": "stop"}

            reader.assess_with_backend(path, "A.1.2", mb.RecordingBackend(StandardStub(), records), span=(lo, hi))
            argv = ["reader", str(path), "--component", "A.1.2", "--model", "test", "--backend", "replay",
                    "--records", str(records), "--start-offset", str(lo), "--end-offset", str(hi), "--output", str(output)]
            with patch.object(sys, "argv", argv):
                reader.main()
            receipt = json.loads(output.read_bytes())
            self.assertIn("EXPLICIT", review(receipt, path))
            moved = copy.deepcopy(receipt)
            shift = len(quote) + 1
            moved["source"]["start_offset"] += shift
            moved["source"]["end_offset"] += shift
            with self.assertRaisesRegex(ValueError, "saved character selection"):
                review(moved, path)
