import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_read_document as document
from scripts import laif_local_read as reader
from tests.test_located_reading_source import docx, paragraph, pdf
from tests.test_scan_local_readings import GRANT, DENIAL, MODEL, LocalTransport


class WholeDocumentReading(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.original = self.root / "unfamiliar.docx"
        self.folder = self.root / "scan"
        docx(self.original, paragraph("# Decision review") + paragraph(GRANT) + paragraph(DENIAL))
        self.transport = LocalTransport()
        self.patch = patch.object(reader, "request", side_effect=self.transport)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def run_reading(self, components=None, window_bytes=reader.MAX_SOURCE_BYTES):
        return document.run(self.original, self.folder, document.select(components), MODEL, 11434,
                            window_bytes, 0, reader.ORIGINAL_PROTOCOL)

    def test_every_component_is_planned_and_runs_without_a_keyword_filter(self):
        chosen = document.select(None)
        _, _, inventory = document.discover(self.original, chosen, reader.MAX_SOURCE_BYTES)
        first = self.run_reading()
        self.assertEqual(len(chosen), 24)
        self.assertEqual(inventory["model_calls_if_all_readable_windows_attempted"], 24)
        self.assertEqual(len(self.transport.passages), 24)
        self.assertEqual(first["requested_components_completed"], 24)
        self.assertEqual(len(first["components"]), 24)
        witness = first["components"][0]["passages"][0]
        self.assertEqual(witness["original_locations"], ["Paragraph 2"])
        self.assertEqual(witness["enclosing_source"][0]["text"], "# Decision review")
        self.assertEqual(self.run_reading(), first)
        self.assertEqual(len(self.transport.passages), 24)
        with patch.object(reader, "request", side_effect=AssertionError("Network called during replay")):
            self.assertEqual(document.render(document.replay(self.original, self.folder)), document.render(first))
        summary, = self.folder.glob("reading-*.json")
        self.assertEqual(summary.read_bytes(), document.render(first))

    def test_partial_run_resumes_without_losing_the_original_attempt(self):
        original_transport = self.transport.answer
        self.transport.answer = lambda _: {"label": "EXPLICIT", "reason": "Malformed fixture",
                                           "evidence": [{"quote": "not in source", "direction": "EXPLICIT"}]}
        first = self.run_reading(["A.1.0"])
        self.assertEqual(first["status"], "INCOMPLETE_READING")
        self.assertEqual(first["components"][0]["status"], "INCOMPLETE_REVIEW_REQUIRED")
        self.assertEqual(first["components"][1]["status"], "NOT_REQUESTED")
        self.transport.answer = original_transport
        second = self.run_reading(["A.1.0"])
        self.assertEqual(second["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(second["requested_components_completed"], 1)
        self.assertEqual(len(list((self.folder / "A.1.0").glob("attempt-*.json"))), 2)

    def test_document_plan_run_and_offline_replay_accept_a_long_native_paragraph(self):
        text = ("Background information. " * 7) + GRANT
        docx(self.original, paragraph(text))
        _, _, plan = document.discover(self.original, ["A.1.0"], 80, split_long_lines=True)
        self.assertGreater(plan["readable_windows"], 1)
        data = document.run(self.original, self.folder, ["A.1.0"], MODEL, 11434, 80, 0,
                            reader.ORIGINAL_PROTOCOL, split_long_lines=True)
        self.assertEqual(data["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(document.replay(self.original, self.folder), data)
        self.assertEqual(data["components"][0]["windows"]["window_status_counts"]["read"], plan["readable_windows"])
        self.assertIn(GRANT, str(data["components"][0]))

    def test_invalid_evidence_refines_only_failed_range_and_replays_both_attempts(self):
        self.original = self.root / "source.txt"
        self.original.write_text("First section. " + GRANT + " Archive the decision. " * 6 + DENIAL, encoding="utf-8")
        ordinary = self.transport.answer
        def answer(passage):
            if "First section." in passage and len(passage) > 65:
                return {"label": "MIXED", "reason": "Both directions claimed.", "evidence": [
                    {"direction": "EXPLICIT", "quote": GRANT}]}
            return ordinary(passage)
        self.transport.answer = answer
        def run():
            return document.run(self.original, self.folder, ["A.1.0"], MODEL, 11434, 100, 0,
                                reader.ORIGINAL_PROTOCOL, split_long_lines=True, recover_invalid=True)
        result = run()
        row = result["components"][0]
        self.assertEqual(result["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(row["evidence_recovery"]["refined_windows"], [1])
        self.assertTrue(row["evidence_recovery"]["reused_windows"])
        source = self.folder / row["evidence_recovery"]["original_receipt"]
        initial = json.loads(source.read_bytes())
        corrected = json.loads((self.folder / row["receipt"]).read_bytes())
        self.assertEqual(len(self.transport.passages),
                         len(initial["windows"]) + sum("original_window" in w for w in corrected["windows"]))
        count = len(self.transport.passages)
        self.assertEqual(run(), result)
        self.assertEqual(count, len(self.transport.passages))
        source.write_bytes(source.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "original attempt changed"):
            document.replay(self.original, self.folder)

    def test_withheld_line_is_not_counted_as_read(self):
        self.original = self.root / "long.txt"
        self.original.write_text(GRANT + "\n" + "x" * 150 + "\n" + DENIAL, encoding="utf-8")
        report = self.run_reading(["A.1.0"], window_bytes=80)
        row = report["components"][0]
        self.assertEqual(report["status"], "INCOMPLETE_READING")
        self.assertEqual(row["windows"]["window_status_counts"], {"read": 2, "withheld": 1})
        self.assertEqual(row["windows"]["ranges_without_completed_reading"][0]["start_line"], 2)

    def test_new_plan_reports_a_pdf_with_a_page_without_text_as_incomplete(self):
        self.original = self.root / "pages.pdf"
        pdf(self.original, unread_second_page=True)
        result = document.run(self.original, self.folder, ["A.1.0"], MODEL, 11434, 80, 0,
                              reader.ORIGINAL_PROTOCOL, long_line_policy=document.scanner.BOUNDARY_CONTEXT)
        self.assertEqual(result["status"], "INCOMPLETE_READING")
        self.assertEqual(result["requested_components_completed"], 0)
        row = result["components"][0]
        self.assertTrue(row["windows"]["all_windows_read"])
        self.assertEqual(row["unavailable_original_pages"], ["Page 2"])
        self.assertEqual(document.replay(self.original, self.folder), result)

    def test_new_plan_distinguishes_an_empty_pdf_page_from_an_unread_page(self):
        self.original = self.root / "pages.pdf"
        pdf(self.original)
        result = document.run(self.original, self.folder, ["A.1.0"], MODEL, 11434, 80, 0,
                              reader.ORIGINAL_PROTOCOL, long_line_policy=document.scanner.BOUNDARY_CONTEXT)
        self.assertEqual(result["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(result["inventory"]["original_units_without_text"], ["Page 2"])
        self.assertNotIn("unavailable_original_pages", result["inventory"])

    def test_interrupted_refinement_retries_only_the_missing_child(self):
        self.original = self.root / "source.txt"
        self.original.write_text("First section. " + GRANT + " Next clause. " * 14 + DENIAL, encoding="utf-8")
        ordinary = self.transport.answer
        self.transport.answer = lambda passage: (
            {"label": "EXPLICIT", "reason": "Invalid evidence.", "evidence": [
                {"direction": "EXPLICIT", "quote": "An invented phrase."}]}
            if "First section." in passage else ordinary(passage))
        def run():
            return document.run(self.original, self.folder, ["A.1.0"], MODEL, 11434, 100, 0,
                                reader.ORIGINAL_PROTOCOL, split_long_lines=True, recover_invalid=True)
        incomplete = run()["components"][0]
        self.assertEqual(incomplete["windows"]["window_status_counts"]["failed"], 1)
        initial_calls = len(self.transport.passages)
        self.transport.answer = ordinary
        complete = run()
        self.assertEqual(complete["status"], "REQUESTED_SCOPE_READ")
        self.assertEqual(len(self.transport.passages), initial_calls + 1)
        row = complete["components"][0]
        self.assertEqual(row["evidence_recovery"]["initial_receipt"], "A.1.0/attempt-000001.json")
        self.assertEqual(row["evidence_recovery"]["original_receipt"], "A.1.0/attempt-000002.json")
        self.assertEqual(row["receipt"], "A.1.0/attempt-000004.json")
        self.assertEqual(document.replay(self.original, self.folder), complete)
        saved = self.folder / row["receipt"]
        raw = json.loads(saved.read_bytes())
        raw["processing_history"]["new_model_windows"].clear()
        saved.write_bytes(document.render(raw))
        with self.assertRaisesRegex(ValueError, "recovery history"):
            document.replay(self.original, self.folder)

    def test_changed_input_receipt_and_model_cannot_be_reused(self):
        report = self.run_reading(["A.1.0", "Q3.0"])
        with self.assertRaisesRegex(ValueError, "settings"):
            self.run_reading(["A.1.0"])
        self.transport.digest = "b" * 64
        with self.assertRaisesRegex(ValueError, "settings"):
            self.run_reading(["A.1.0", "Q3.0"])
        row = report["components"][0]
        receipt = self.folder / row["receipt"]
        old = receipt.read_bytes()
        other = next(r for r in report["components"] if r["component_id"] == "Q3.0")
        receipt.write_bytes((self.folder / other["receipt"]).read_bytes())
        with self.assertRaisesRegex(ValueError, "different component"):
            document.replay(self.original, self.folder)
        receipt.write_bytes(old)
        docx(self.original, paragraph("A longer but now modified source."))
        with self.assertRaisesRegex(ValueError, "differs"):
            document.replay(self.original, self.folder)
