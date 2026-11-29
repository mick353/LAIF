import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import laif_local_read as reader


class LocalDocumentaryReadingTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.path = Path(self.scratch.name) / "notice.txt"
        self.path.write_bytes("Intro 🪶\r\nWe give reasons.\r\nSealed cases receive no reasons.".encode())
        self.text, self.passage, self.source = reader.read_passage(self.path, 2, 3)

    def test_unicode_offsets_and_mixed_directions(self):
        answer = {"label": "MIXED", "reason": "A narrower exception applies.", "evidence": [
            {"direction": "EXPLICIT", "quote": "We give reasons."},
            {"direction": "CONTRARY", "quote": "Sealed cases receive no reasons."}]}
        result = reader.ground(answer, self.passage, self.source)
        self.assertEqual([w["extracted_line"] for w in result["witnesses"]], [2, 3])
        for w in result["witnesses"]:
            self.assertEqual(self.text[w["start_offset"]:w["end_offset"]], w["exact_quote"])

    def test_fabricated_ambiguous_and_incompatible_witnesses_fail(self):
        for label, quote, passage in (("EXPLICIT", "explains", "reasons"), ("EXPLICIT", "aaaa", "aaaaa"),
                                      ("MIXED", "firm duty", "firm duty"), ("UNRESOLVED", "firm duty", "firm duty")):
            with self.subTest(label=label, quote=quote), self.assertRaises(ValueError):
                reader.ground({"label": label, "evidence": [{"direction": "EXPLICIT", "quote": quote}],
                               "reason": "Some reason."}, passage, self.source)
        self.assertEqual(reader.ground({"label": "UNRESOLVED", "reason": "Scope unclear.", "evidence": []},
                                      self.passage, self.source)["witnesses"], [])

    def test_nested_fragment_does_not_make_an_express_denial_mixed(self):
        passage = "The officer cannot reverse the previous decision."
        answer = {"label": "MIXED", "reason": "This attempts to reuse a denial as a positive.",
                  "evidence": [{"direction": "CONTRARY", "quote": passage},
                               {"direction": "EXPLICIT", "quote": "reverse the previous decision"}]}
        with self.assertRaises(ValueError):
            reader.ground(answer, passage, self.source)

    def test_selected_passage_and_source_integrity(self):
        with self.assertRaises(ValueError):
            reader.read_passage(self.path, 0, 3)
        self.path.write_bytes(b"before\n" + b"x" * 5000)
        self.assertEqual(reader.read_passage(self.path, 1, 1)[1], "before\n")
        with self.assertRaises(ValueError):
            reader.read_passage(self.path)
        self.path.write_bytes(b"some document before\x00some text after")
        with self.assertRaises(ValueError):
            reader.read_passage(self.path)
        self.path.write_bytes(b"corrupt\xff")
        with self.assertRaises(reader.ExtractionError):
            reader.read_passage(self.path)

    def test_canonical_document_edge_trim_preserves_original_bytes_and_line_numbers(self):
        raw = "\r\n  First line.\r\nWe publish reasons to applicants.\r\n ".encode()
        self.path.write_bytes(raw)
        text, passage, source = reader.read_passage(self.path, 2, 2)
        self.assertEqual(text, "First line.\nWe publish reasons to applicants.")
        self.assertEqual(passage, "We publish reasons to applicants.")
        self.assertEqual(source["source_sha256"], reader.sha(raw))
        self.assertEqual(source["start_offset"], len("First line.\n"))
        self.assertEqual(reader.source_lines("a\u2028b\nc"), ["a\u2028b\n", "c"])

    def test_publication_collision_preserves_original_receipt(self):
        output = self.path.parent / "reading.json"
        reader.write_new(output, "original\n")
        with self.assertRaises(FileExistsError):
            reader.write_new(output, "replacement\n")
        self.assertEqual(output.read_bytes(), b"original\n")
        self.assertFalse(list(output.parent.glob(".laif-reading-*")))

    def test_local_assessment_rechecks_model_identity(self):
        output = {"model": "local:v1", "done": True, "done_reason": "stop",
                  "response": json.dumps({"label": "UNRESOLVED", "reason": "No relevant procedure.", "evidence": []})}
        tags = {"models": [{"name": "local:v1", "digest": "a" * 64}]}
        show = {"details": {"parameter_size": "test"}}
        with patch.object(reader, "request", side_effect=[tags, show, {"version": "1"}, output, tags]):
            self.assertEqual(reader.assess(self.path, "Q3.0", "local:v1", 11434)["reading"]["label"], "UNRESOLVED")
        with patch.object(reader, "request", side_effect=[tags, show, {"version": "1"}, output, {"models": []}]):
            with self.assertRaises(ValueError):
                reader.assess(self.path, "Q3.0", "local:v1", 11434)

    def test_prior_readings_reconstruct_their_original_question(self):
        args = ("Q3.0", self.passage, "test:local", reader.OPTIONS)
        legacy = json.loads(reader.make_payload(*args, protocol=reader.ORIGINAL_PROTOCOL)["prompt"])
        scoped = json.loads(reader.make_payload(*args, protocol=reader.PROTOCOL)["prompt"])
        self.assertNotIn("component_scope", legacy)
        self.assertIn("who can change", scoped.pop("component_scope"))
        self.assertEqual(scoped, legacy)
        with self.assertRaises(ValueError):
            reader.make_payload(*args, protocol="unknown")

    def test_remote_models_and_incomplete_outputs_fail_closed(self):
        tags = {"models": [{"name": "local:v1", "digest": "a" * 64}]}
        with patch.object(reader, "request", side_effect=[tags, {"remote_host": "remote"}]) as transport:
            with self.assertRaises(ValueError):
                reader.assess(self.path, "Q3.0", "local:v1", 11434)
            self.assertEqual(transport.call_count, 2)
        with patch.object(reader, "request", side_effect=[tags, {"details": {"parameter_size": "x"}},
                          {"version": "1"}, {"model": "local:v1", "done": True, "done_reason": "length"}]):
            with self.assertRaises(ValueError):
                reader.assess(self.path, "Q3.0", "local:v1", 11434)
        with self.assertRaises(ValueError):
            reader.request("example.org", "tags")
