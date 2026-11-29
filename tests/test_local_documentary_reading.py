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

    def test_fact_selection_uses_exact_occurrence_and_unicode_positions(self):
        body = "Notice 🪶. Same wording.\nSame wording.\nWe withhold the grounds."
        source = {"start_line": 5, "start_offset": 90}
        support, denial, *context = reader.FACT_TYPES["A.1.0"]
        selected = {"facts": [{"kind": support, "units": [3]}, {"kind": denial, "units": [4]}],
                    "reason": "An exception applies."}
        result = reader.project_selections(selected, body, source, "A.1.0")
        self.assertEqual(result["label"], "MIXED")
        a, b = result["witnesses"]
        self.assertEqual((a["start_offset"], a["extracted_line"]), (90 + body.rindex("Same"), 6))
        self.assertEqual((b["end_offset"], b["extracted_line"]), (90 + len(body), 7))
        for row in result["witnesses"]:
            exact = body[row["start_offset"] - 90:row["end_offset"] - 90]
            self.assertEqual(row["exact_quote"], exact)
            self.assertEqual(row["quote_sha256"], reader.sha(exact.encode()))

    def test_source_bound_facts_distinguish_context_from_judgement(self):
        grant, denial, request, *_ = reader.FACT_TYPES["Q3.0"]
        passage = "Applicants may ask for review. The board can reverse a completed decision."
        def project(facts):
            return reader.project_selections({"facts": facts, "reason": "Scope reviewed."},
                                             passage, self.source, "Q3.0")
        self.assertEqual(project([{"kind": request, "units": [1]}])["witnesses"], [])
        self.assertEqual(project([])["label"], "UNRESOLVED")
        facts = [{"kind": grant, "units": [2]}, {"kind": request, "units": [1]}]
        self.assertEqual(len(project(facts + facts[:1])["witnesses"]), 1)
        invalid = [[{"kind": grant, "units": units}] for units in ([True], [0], [3], [2, 2], [], [2.0])]
        invalid.extend(([{"kind": "foreign", "units": [1]}],
                        [{"kind": grant, "units": [2]}, {"kind": denial, "units": [2]}]))
        for case in invalid:
            with self.subTest(case=case), self.assertRaises(ValueError):
                project(case)

    def test_fact_request_asks_for_the_selected_component_only(self):
        payload = reader.make_payload("A.2.2", self.passage, "local:test", reader.OPTIONS,
                                      reader.EVIDENCE_PROTOCOL)
        fields = json.loads(payload["prompt"])
        self.assertNotIn("broader_question", fields)
        self.assertIn("misleading behaviour", fields["question"])
        self.assertEqual(fields["propositions"][0], {"id": 1, "text": "We give reasons."})
        self.assertEqual(payload["format"]["properties"]["facts"]["items"]["properties"]["kind"]["enum"],
                         list(reader.FACT_TYPES["A.2.2"]))

    def test_released_profile_payload_fingerprints_remain_reproducible(self):
        # Reference requests from 6ddcba8, before the documentary-facts option.
        for profile, digest in (
            ("standard", "90cccceaee85245055772c992cae6df42927992fb79b06ef37baf27e158b6333"),
            ("scope-focused", "71155962dfd03500fcad9aa713dc8200407e385d119ee013a156cef75cd724f3"),
        ):
            payload = reader.make_payload("Q3.0", "A decision.", "local:test", reader.OPTIONS,
                                          reader.READING_PROFILES[profile])
            self.assertEqual(reader.sha(reader.encoded(payload)), digest)

    def test_all_component_requests_expose_their_own_target_and_source(self):
        for component, (_, title) in reader.COMPONENTS.items():
            with self.subTest(component=component):
                payload = reader.make_payload(component, self.passage, "local:test", reader.OPTIONS,
                                              reader.EVIDENCE_PROTOCOL)
                question = json.loads(payload["prompt"])
                self.assertEqual(question["component"], title)
                self.assertEqual(question["question"], reader.TARGET_QUESTIONS.get(component, title))
                self.assertEqual([u["text"] for u in question["propositions"]],
                                 ["We give reasons.", "Sealed cases receive no reasons."])
                self.assertNotIn("broader_question", question)

    def test_new_generation_uses_only_the_four_purpose_tested_components(self):
        supported = {"A.1.0", "A.1.2", "Q3.0", "A.2.2"}
        self.assertEqual(set(reader.TARGET_QUESTIONS), supported)
        with patch.object(reader, "request", side_effect=AssertionError("Unexpected local model call")):
            for component in reader.COMPONENTS:
                with self.subTest(component=component):
                    reader.check_generation_support(reader.ORIGINAL_PROTOCOL, component)
                    if component in supported:
                        reader.check_generation_support(reader.EVIDENCE_PROTOCOL, component)
                    else:
                        with self.assertRaisesRegex(ValueError, "--reading-profile standard"):
                            reader.assess(self.path, component, "local:test", 11434,
                                          protocol=reader.EVIDENCE_PROTOCOL)
