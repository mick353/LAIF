"""Session integrity, generation boundaries and offline replay without a model."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import laif_llm_session as session
from scripts import laif_llm_mechanism_check as mechanism
from scripts.laif_llm_citation_ids import units
from scripts.laif_llm_review import display, prompt, review
from scripts.laif_reading_structure import source
from scripts import laif_local_read as reader
from tests.test_located_reading_source import docx, paragraph, pdf


class LocalRuntime:
    def __init__(self):
        self.model = "test:local"
        self.digest = "1" * 64
        self.version = "test-version"
        self.response = {"model": self.model, "response": '{"answer":"yes"}', "done": True,
                         "done_reason": "stop", "eval_count": 7, "prompt_eval_count": 32}
        self.context = 16384
        self.info = {"details": {"parameter_size": "1 B"}}
        self.calls = []

    def __call__(self, port, endpoint, payload=None):
        self.calls.append(endpoint)
        if endpoint == "tags":
            return {"models": [{"name": self.model, "digest": self.digest}]}
        if endpoint == "version":
            return {"version": self.version}
        if endpoint == "show":
            return self.info
        if endpoint == "ps":
            return {"models": [{"name": self.model, "digest": self.digest, "context_length": self.context}]}
        if endpoint == "generate":
            return self.response
        raise AssertionError(endpoint)


class SessionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "session"
        self.manifest = {"source_sha256": "2" * 64, "extracted_text_sha256": "3" * 64,
                         "backend": "builtin", "units": [], "limitations": []}
        self.runtime = LocalRuntime()
        self.network = patch.object(reader, "request", side_effect=self.runtime).start()
        self.addCleanup(patch.stopall)

    def live(self, **changes):
        inputs = dict(model=self.runtime.model, port=11434, gpu_layers=0, components=["Q3.0"])
        return session.Session(self.folder, self.manifest, **{**inputs, **changes})

    def offline(self):
        return session.Session(self.folder, self.manifest, None, None, None, None, offline=True, passage_bytes=None)

    @staticmethod
    def payload(s):
        return {"model": s.model, "options": s.options, "system": "Read the source.",
                "prompt": "The panel may withdraw a decision.", "format": {"type": "object"}}

    @staticmethod
    def validate(data):
        if data["answer"] != "yes":
            raise ValueError("Unrecognised reading")
        return ["accepted", data["answer"]]

    @unittest.skipUnless(importlib.util.find_spec("pypdf") or importlib.util.find_spec("PyPDF2"),
                         "PDF backend unavailable")
    def test_pdf_coverage_preserves_local_evidence_and_historical_replay(self):
        quote = "The reviewer must explain the decision to the applicant."

        def transport(port, endpoint, payload=None):
            if endpoint == "generate":
                request = json.loads(payload["prompt"])
                answer = {"label": "EXPLICIT", "reason": "The supplied text states a duty.",
                          "evidence": [{"passage": 1, "quote": quote, "direction": "EXPLICIT"}]}
                if "first_reading" in request:
                    answer["verdict"] = "AGREES"
                self.runtime.response["response"] = json.dumps(answer)
            return self.runtime(port, endpoint, payload)

        self.network.side_effect = transport
        root = self.folder.parent
        archive = []
        for drawn in (False, True):
            original = root / f"case-{drawn}.pdf"
            folder = root / f"reading-{drawn}"
            pdf(original, unread_second_page=drawn)
            result = review(original, folder, self.runtime.model, 11434, 0, ["Q3.0"], passage_bytes=1024)
            self.assertEqual(result["source_units_without_text"], ["Page 2"])
            self.assertEqual(result["unread_pdf_pages"], ["Page 2"] if drawn else [])
            row, = result["components"]
            proof, = row["proposal"]["evidence"]
            self.assertEqual((proof["quote"], proof["locations"]), (quote, ["Page 1"]))
            if drawn:
                self.assertEqual(result["status"], "INCOMPLETE_READING")
                self.assertEqual(row["status"], "SOURCE_INCOMPLETE")
                self.assertNotIn("provisional_label", row)
                self.assertIn("First reading of extracted pages", display(result))
            else:
                self.assertEqual(result["status"], "REQUESTED_REVIEW_COMPLETED")
                self.assertEqual(row["provisional_label"], "EXPLICIT")
            archive.append((original, folder, result))

        self.folder = root / "legacy-reader"
        original = root / "case-True.pdf"
        _, self.manifest = source(original)
        self.live(passage_bytes=1024)  # An archived plan without the PDF coverage key.
        legacy = review(original, self.folder, self.runtime.model, 11434, 0, ["Q3.0"], passage_bytes=1024)
        self.assertEqual(legacy["status"], "REQUESTED_REVIEW_COMPLETED")
        self.assertNotIn("unread_pdf_pages", legacy)
        archive.append((original, self.folder, legacy))

        self.network.side_effect = AssertionError("Network used during replay")
        for original, folder, expected in archive:
            self.assertEqual(review(original, folder, offline=True), expected)

    def ask(self, s, **changes):
        return s.ask("Q3.0-read", {**self.payload(s), **changes}, self.validate)

    def object_path(self, pointer):
        digest = (self.folder / pointer).read_text().strip()
        return self.folder / "session-objects" / (digest + ".json")

    def test_online_resume_and_offline_replay(self):
        live = self.live(passage_bytes=7901)
        self.assertEqual(self.ask(live), ["accepted", "yes"])
        self.assertEqual(self.ask(self.live(passage_bytes=7901)), ["accepted", "yes"])
        self.assertEqual(self.runtime.calls.count("generate"), 1)
        self.network.side_effect = AssertionError("Network used during replay")
        saved = self.offline()
        self.assertEqual(saved.plan["components"], ["Q3.0"])
        self.assertEqual(saved.plan["passage_bytes"], 7901)
        self.assertEqual(saved.options, {"num_ctx": 16384, "num_predict": 900, "temperature": 0,
                                        "seed": 42, "num_gpu": 0})
        self.assertEqual(self.ask(saved), ["accepted", "yes"])
        with self.assertRaises(session.ReadingFailure):
            saved.ask("Q3.0-review", self.payload(saved), self.validate)
        with self.assertRaisesRegex(ValueError, "identity"):
            self.ask(saved, prompt="A different source passage")
        self.manifest["limitations"].append("Changed source mapping")
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.offline()

    def test_immutable_receipt_rejects_changed_output_or_plan_bytes(self):
        live = self.live()
        self.ask(live)
        path = self.object_path("session-calls/Q3.0-read.sha256")
        data = json.loads(path.read_bytes())
        data["response"]["response"] = '{"answer":"wrong"}'
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.ask(self.offline())
        plan = self.object_path("session-plan.sha256")
        plan.write_bytes(plan.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.offline()

    def test_missing_object_and_invalid_cached_answer_are_integrity_errors(self):
        live = self.live()
        self.ask(live)
        def invalid(_):
            raise ValueError("No longer accepted")
        with self.assertRaisesRegex(ValueError, "no longer validates"):
            self.offline().ask("Q3.0-read", self.payload(live), invalid)
        self.object_path("session-calls/Q3.0-read.sha256").unlink()
        with self.assertRaisesRegex(ValueError, "could not be verified"):
            self.ask(self.offline())

    def test_model_reply_must_be_complete_valid_and_grounded_before_caching(self):
        live = self.live()
        original = self.runtime.response.copy()
        for change in ({"model": "other"}, {"done": False}, {"done_reason": "length"},
                       {"eval_count": True}, {"prompt_eval_count": None}, {"eval_count": 900},
                       {"prompt_eval_count": 16000}, {"response": "broken"},
                       {"response": '{"answer":"no"}'}, {"response": "{}"},
                       {"response": '{"answer":"no","answer":"yes"}'}, {"response": '{"answer":"yes","n":NaN}'}):
            with self.subTest(change=change):
                self.runtime.response = {**original, **change}
                with self.assertRaises(session.ReadingFailure):
                    self.ask(live)
                self.assertFalse((self.folder / "session-calls/Q3.0-read.sha256").exists())
        self.runtime.response = original
        self.assertEqual(self.ask(live), ["accepted", "yes"])

    def test_rejections_bind_request_and_response_and_remain_after_retry(self):
        live = self.live()
        self.runtime.response["response"] = '{"answer":"no"}'
        with self.assertRaisesRegex(session.ReadingFailure, "Unrecognised reading"):
            self.ask(live)
        directory = self.folder / "session-rejections" / "Q3.0-read"
        pointer, = directory.glob("*.sha256")
        path = self.object_path(pointer)
        record = json.loads(path.read_bytes())
        self.assertEqual(record["schema"], session.REJECTION_SCHEMA)
        self.assertEqual(record["response"], self.runtime.response)
        self.assertEqual(record["request"]["prompt"], self.payload(live)["prompt"])
        self.assertEqual(pointer.stem, reader.sha(path.read_bytes()))
        with self.assertRaisesRegex(session.ReadingFailure, "Unrecognised reading"):
            self.ask(self.offline())
        with self.assertRaisesRegex(ValueError, "identity"):
            self.ask(live, prompt="changed prompt")
        self.runtime.response["response"] = '{"answer":"yes"}'
        self.assertEqual(self.ask(live), ["accepted", "yes"])
        self.assertEqual(self.ask(self.offline()), ["accepted", "yes"])
        self.assertEqual(json.loads(path.read_bytes()), record)

    def test_replay_and_live_failures_match_after_each_rejected_generation(self):
        live = self.live()
        responses = [({'response': '{"answer":"no"}'}, "Unrecognised reading"),
                     ({"done_reason": "length"}, "did not finish")]
        received = []
        for response, reason in responses:
            self.runtime.response.update(response)
            with self.assertRaises(session.ReadingFailure) as online:
                self.ask(live)
            with self.assertRaises(session.ReadingFailure) as replay:
                self.ask(self.offline())
            received.append(reason)
            self.assertEqual(str(online.exception), str(replay.exception))
            for text in received:
                self.assertIn(text, str(replay.exception))
            if len(received) == 1:
                self.assertEqual(str(replay.exception), "No accepted reading for Q3.0-read: Unrecognised reading")

    def test_runtime_outage_and_oversize_replay_without_inventing_a_response(self):
        live = self.live()
        for stage in ("preflight", "generation"):
            with self.subTest(stage=stage):
                payload = self.payload(live)
                if stage == "preflight":
                    payload["prompt"] = "😀" * 4000
                    reason = "budget"
                else:
                    def unavailable(port, endpoint, data=None):
                        if endpoint == "generate":
                            raise OSError("Runtime connection lost")
                        return self.runtime(port, endpoint, data)
                    self.network.side_effect = unavailable
                    reason = "Runtime connection lost"
                key = f"Q3.0-{stage}"
                with self.assertRaisesRegex(session.ReadingFailure, reason) as online:
                    live.ask(key, payload, self.validate)
                with self.assertRaisesRegex(session.ReadingFailure, reason) as replay:
                    self.offline().ask(key, payload, self.validate)
                self.assertEqual(str(online.exception), str(replay.exception))
                pointer, = (self.folder / "session-rejections" / key).glob("*.sha256")
                receipt = json.loads(self.object_path(pointer).read_bytes())
                self.assertIsNone(receipt.get("response"))
                self.assertIsNone(receipt.get("response_sha256"))
                self.assertEqual(receipt["request"]["prompt"], payload["prompt"])
                self.assertIn(reason, receipt["reason"])

    def test_incomplete_document_report_replays_byte_for_byte(self):
        original = self.folder.parent / "session-demo.txt"
        original.write_text("The panel may reopen a decision on written request.", encoding="utf-8")
        live = review(original, self.folder, self.runtime.model, 11434, 0, ["Q3.0"], passage_bytes=10500)
        self.assertEqual(live["status"], "INCOMPLETE_READING")
        self.network.side_effect = AssertionError("Unexpected online request during replay")
        replay = review(original, self.folder, offline=True)
        self.assertEqual(reader.encoded(live), reader.encoded(replay))

    def test_old_plan_preserves_digest_across_online_resume_and_offline_replay(self):
        live = self.live()
        self.assertIs(live.plan["citation_recovery"], True)
        old_plan = {k: v for k, v in live.plan.items() if k != "citation_recovery"}
        pointer = self.folder / "session-plan.sha256"
        pointer.unlink()
        live._publish(pointer, old_plan)
        reference = pointer.read_bytes()
        old = self.live()
        self.assertEqual(old.plan, old_plan)
        self.assertEqual(self.ask(old), self.ask(self.offline()))
        self.assertEqual(self.offline().plan, old_plan)
        self.assertEqual(pointer.read_bytes(), reference)

    def test_word_tables_keep_cell_locations_in_new_requests_and_legacy_replay(self):
        def row(*values):
            return "<w:tr>" + "".join("<w:tc>" + paragraph(value) + "</w:tc>" for value in values) + "</w:tr>"

        inputs = []
        for column, values in enumerate((("Permitted", ""), ("", "Permitted")), 2):
            original = self.folder.parent / f"matrix-{column}.docx"
            header = row("Authority", "Suspend account", "Release funds")
            docx(original, "<w:tbl>" + header + row("Registrar", *values) + "</w:tbl>")
            text, manifest = source(original)
            inputs.append((text, manifest, original))

        def request(s, text):
            spans = [(0, len(text))]
            payload, data = mechanism.numbered_request(
                s, "Q3.2", text, spans, "Find the approval authority.", mechanism.FINDING,
                "Entire extracted text", prompt, units(text, spans, multilingual=True),
            )
            payload["prompt"] = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            return payload, data["source_passages"][0]["units"]

        self.assertEqual(inputs[0][0], inputs[1][0])
        self.assertNotEqual(inputs[0][1]["source_sha256"], inputs[1][1]["source_sha256"])
        current_payloads, legacy_payloads = [], []
        for column, (text, manifest, original) in enumerate(inputs, 2):
            with self.subTest(column=column):
                self.manifest = manifest
                self.folder = self.folder.parent / f"reading-{column}"
                method = mechanism.RECOVERY_LINKED_METHOD
                live = self.live(method=method, original=original)
                payload, entries = request(live, text)
                current_payloads.append(payload)
                permitted = entries[-1]
                self.assertEqual(permitted["text"], "Permitted")
                self.assertEqual(permitted["word_table_locations"], [{
                    "location": f"Table 1, row 2, cell {column}, Paragraph 1", "start": 0, "end": 9,
                }])
                group, = json.loads(payload["prompt"])["word_table_grid"]
                self.assertEqual(group["first_cell_in_row"], [{"source_id": 4, "text": "Registrar"}])
                self.assertEqual(group["first_row_same_cell"], [{"source_id": column,
                                  "text": ("Suspend account", "Release funds")[column - 2]}])
                self.assertEqual(request(self.offline(), text), (payload, entries))
                self.assertEqual(live.ask("Q3.2-new", payload, self.validate), ["accepted", "yes"])
                self.assertEqual(self.offline().ask("Q3.2-new", payload, self.validate), ["accepted", "yes"])

                # Simulate a pre-existing session for this Word source. Old plans
                # lack the version key and must still rebuild their old requests.
                self.folder = self.folder.parent / f"legacy-{column}"
                legacy = self.live(method=method)
                self.assertNotIn("word_table_grid", json.loads(request(legacy, text)[0]["prompt"]))
                old_plan = {key: value for key, value in legacy.plan.items() if key != "word_table_locations"}
                pointer = self.folder / "session-plan.sha256"
                pointer.unlink()
                legacy._publish(pointer, old_plan)
                legacy = self.live(method=method)
                old_payload, old_entries = request(legacy, text)
                legacy_payloads.append(old_payload)
                self.assertEqual(old_entries[-1], {"source_id": 5, "text": "Permitted"})
                self.assertNotIn("word_table_guidance", old_payload["prompt"])
                self.assertNotEqual(old_payload, payload)
                self.assertEqual(legacy.ask("Q3.2-old", old_payload, self.validate), ["accepted", "yes"])
                self.assertEqual(request(self.offline(), text), (old_payload, old_entries))
                self.assertEqual(self.offline().ask("Q3.2-old", old_payload, self.validate), ["accepted", "yes"])
        self.assertNotEqual(current_payloads[0], current_payloads[1])
        self.assertEqual(legacy_payloads[0], legacy_payloads[1])

    def test_merged_word_cells_keep_locations_without_assuming_column_alignment(self):
        original = self.folder.parent / "merged.docx"
        docx(original, "<w:tbl><w:tr><w:tc><w:tcPr><w:gridSpan w:val='2'/></w:tcPr>" + paragraph("Authority") +
             "</w:tc><w:tc>" + paragraph("Review") + "</w:tc></w:tr></w:tbl>")
        text, self.manifest = source(original)
        s = self.live(original=original)
        request = prompt(s, "Q3.0", text, [(0, len(text))], "Find review powers.", {}, scope="Entire extracted text")
        data = json.loads(request["prompt"])
        self.assertIn("word_table_locations", data["source_passages"][0])
        self.assertNotIn("word_table_grid", data)

    def test_citation_validation_is_recoverable_and_only_reused_on_request(self):
        live = self.live()
        payload = self.payload(live)
        def missing_quote(_):
            raise session.SourceCitationError("Passage number or quoted text is invalid")
        with self.assertRaises(session.CitationFailure) as original:
            live.ask("cite", payload, missing_quote)
        pointer, = (self.folder / "session-rejections/cite").glob("*.sha256")
        record = json.loads(self.object_path(pointer).read_bytes())
        self.assertEqual(record["failure_kind"], "citation")
        with self.assertRaises(session.CitationFailure) as replay:
            self.offline().ask("cite", payload, self.validate)
        with self.assertRaises(session.CitationFailure) as reused:
            live.ask("cite", payload, self.validate, reuse_citation_failure=True)
        self.assertEqual(str(original.exception), str(replay.exception))
        self.assertEqual(str(original.exception), str(reused.exception))
        self.assertEqual(self.runtime.calls.count("generate"), 1)
        with self.assertRaisesRegex(ValueError, "identity"):
            live.ask("cite", {**payload, "prompt": "changed"}, self.validate, reuse_citation_failure=True)
        self.assertEqual(live.ask("cite", payload, self.validate), ["accepted", "yes"])
        self.assertEqual(self.runtime.calls.count("generate"), 2)

    def test_latest_failure_type_controls_recovery_with_multiple_attempts(self):
        live = self.live()
        payload = self.payload(live)
        for issue in (session.SourceCitationError, ValueError):
            def reject(_):
                raise issue("same reason")
            with self.assertRaises(session.ReadingFailure) as fail:
                live.ask("mixed", payload, reject)
            with self.assertRaises(type(fail.exception)) as replay:
                self.offline().ask("mixed", payload, self.validate)
            self.assertIs(type(fail.exception), session.CitationFailure if issue == session.SourceCitationError else session.ReadingFailure)
            self.assertEqual(str(fail.exception), str(replay.exception))
        self.assertEqual(live.ask("mixed", payload, self.validate, reuse_citation_failure=True), ["accepted", "yes"])
        self.assertEqual(self.runtime.calls.count("generate"), 3)

    def test_context_budget_counts_utf8_and_actual_loaded_capacity(self):
        live = self.live()
        with self.assertRaises(session.ReadingFailure):
            live.ask("large-prompt", {**self.payload(live), "prompt": "😀" * 4000}, self.validate)
        with self.assertRaises(session.ReadingFailure):
            live.ask("large-format", {**self.payload(live), "format": {"description": "a" * 66000}}, self.validate)
        self.assertNotIn("generate", self.runtime.calls)
        for capacity in (1024, None):
            with self.subTest(capacity=capacity):
                self.runtime.context = capacity
                with self.assertRaises(session.ReadingFailure):
                    self.ask(live)
        self.assertFalse((self.folder / "session-calls").exists())

    def test_retargeted_model_changed_runtime_and_remote_weights_are_rejected(self):
        for value in (-1, True, 1000):
            with self.assertRaises(ValueError):
                self.live(gpu_layers=value)
        with self.assertRaises(ValueError):
            self.live(model="test:cloud")
        self.runtime.info["remote_host"] = "remote-host"
        with self.assertRaisesRegex(ValueError, "local weights"):
            self.live()
        del self.runtime.info["remote_host"]
        live = self.live()
        self.runtime.digest = "4" * 64
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.runtime.digest = live.plan["model_digest"]
        self.runtime.version = "replaced"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.assertNotIn("generate", self.runtime.calls)

    def test_session_identity_checked_after_generation(self):
        live = self.live()
        def change_runtime(port, endpoint, payload=None):
            result = self.runtime(port, endpoint, payload)
            if endpoint == "generate":
                self.runtime.version = "updated"
            return result
        self.network.side_effect = change_runtime
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.assertFalse((self.folder / "session-calls").exists())


if __name__ == "__main__":
    unittest.main()
