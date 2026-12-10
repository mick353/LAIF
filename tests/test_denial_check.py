import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_denial_check as reader
from scripts import laif_model_backend as mb
from tests.test_model_backend import StubServer


class DenialCheckTests(unittest.TestCase):
    def test_distinct_source_clauses_restore_scoped_denial_without_double_counting(self):
        def respond(body):
            prompt = json.loads(body["messages"][1]["content"])
            if prompt["question"] == "operative_evidence":
                return json.dumps({"provides": [1], "rules_out": [], "reason": "The professional panel can amend it."})
            return json.dumps({"loss": {"party_and_operation": "The observer cannot amend the ruling.",
                                         "item": 1, "quote": "the observer cannot"},
                               "retained": {"party_and_operation": "The panel can amend its ruling.",
                                            "item": 1, "quote": "panel may amend a ruling"}})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rule.txt"
            path.write_bytes(b"The panel may amend a ruling, although the observer cannot.")
            records = path.with_suffix(".jsonl")
            server = StubServer(content=respond)
            self.addCleanup(server.close)
            backend = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), records)
            first = reader.read_with_backend(path, "Q3.0", backend, discover=True)
            self.assertEqual(first["reading"]["label"], "REVIEW")
            restored = reader.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), discover=True, resolve_overlap=True)
            self.assertEqual(restored["reading"]["label"], "MIXED")
            spans = [(w["start_offset"], w["end_offset"]) for w in restored["reading"]["witnesses"]]
            self.assertLessEqual(spans[0][1], spans[1][0])
