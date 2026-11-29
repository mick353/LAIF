"""Source-review guidance and original-file replay on withheld research dossiers."""
import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_research_report as research
from scripts import laif_research_review as replay
from tests.test_located_reading_source import docx, paragraph


class DossierSourceReviewTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.source = self.folder / "source.md"
        self.saved = self.folder / "dossier.json"

    def build(self, text):
        self.source.write_bytes(text.encode("utf-8"))
        return research.build_dossier(self.source, date="2026-11-29", source_scope="excerpt")

    def test_readable_text_with_no_candidate_keeps_the_question_open(self):
        dossier = self.build("Everyone will get a letter in the mail.\nThe office opens on Monday.")
        guide = dossier["source_review"]
        self.assertEqual(guide["reason"], "NO_RETRIEVED_PASSAGES")
        self.assertEqual([guide[key] for key in ("primary_quote_records", "low_confidence_records",
                                                "verification_required_records", "admitted_passages")], [0, 0, 0, 0])
        self.assertEqual(guide["suggested_lines"], [1, 2])
        self.assertEqual(guide["criterion_checks_held"], len(dossier["automatic_criteria"]["criteria"]))
        self.assertEqual(guide["criterion_checks_total"], 8)
        self.assertFalse(dossier["primary_quote_grade"])
        self.assertEqual(dossier["status"], "EVIDENCE_REVIEW_REQUIRED")
        before = deepcopy(dossier["automatic_criteria"])
        report = research.render_markdown(dossier)
        self.assertEqual(dossier["automatic_criteria"], before)
        self.assertIn("quotation search returned no candidate", report)
        self.assertNotIn("Inspect or replace the source", report)
        self.assertNotIn("Obtain and inspect a better source", report)
        self.assertIn("--lines 1 2", report)

    def test_retained_verification_locations_replay_without_admitting_quotes(self):
        text = ("Providers shall ensure that AI systems intended to interact directly with natural persons "
                "are designed and developed in")
        dossier = self.build(text)
        guide = dossier["source_review"]
        self.assertEqual(guide["reason"], "PASSAGES_REQUIRE_VERIFICATION")
        self.assertEqual(guide["primary_quote_records"], 0)
        self.assertEqual(guide["low_confidence_records"], 1)
        self.assertEqual(guide["verification_required_records"], 1)
        self.assertEqual(len(guide["candidate_locations"]), 1)
        self.assertEqual(dossier["evidence"], [])
        receipt = replay.verify_source(dossier, "a" * 64, self.source, line_range=(1, 1))
        self.assertEqual(receipt["candidate_locations_verified"], 1)
        self.assertEqual(receipt["inspected_lines"], [{"line": 1, "text": text}])
        for name, value in (("end_char", 20), ("start_line", True), ("span_sha256", "f" * 64)):
            mutated = deepcopy(dossier)
            mutated["source_review"]["candidate_locations"][0][name] = value
            with self.subTest(name=name), self.assertRaisesRegex(replay.ResearchInputError, "candidate location"):
                replay.verify_source(mutated, "a" * 64, self.source, line_range=(1, 1))

    def test_damaged_extraction_and_incomplete_candidates_get_different_next_steps(self):
        damaged = self.build("A replacement \ufffd appears near the printed words in this paragraph.")
        incomplete = self.build("The operator has to complete the written review of the consequences "
                                "of the automated decision and the")
        self.assertEqual(damaged["source_review"]["reason"], "EXTRACTION_NEEDS_INSPECTION")
        self.assertIn("checked transcription", damaged["source_review"]["next_step"])
        self.assertEqual(incomplete["source_review"]["reason"], "CANDIDATES_NOT_ADMITTED")
        self.assertEqual(incomplete["source_review"]["verification_required_records"], 0)
        self.assertEqual(incomplete["source_review"]["low_confidence_records"], 1)

    def test_unreadable_source_and_require_evidence_exit_with_different_guidance(self):
        output = self.folder / "published"
        for raw, expected in ((b"short", "Open the original"), (b"\xff" * 50, "Open the original"),
                              (b"Everyone will get a letter in the mail.", "quotation search returned no candidate")):
            self.source.write_bytes(raw)
            errors = io.StringIO()
            with self.subTest(raw=raw), contextlib.redirect_stderr(errors):
                result = research.main([str(self.source), "--require-evidence", "--output-dir", str(output)])
                self.assertEqual(result, 2)
                self.assertIn(expected, errors.getvalue())
                self.assertFalse(output.exists())

    def test_inspect_lines_rejects_outside_range_and_wrong_original_before_showing_text(self):
        text = "Everyone will get a letter in the mail.\nThe office opens on Monday."
        dossier = self.build(text)
        self.saved.write_text(json.dumps(dossier), encoding="utf-8")
        for flags in (["--lines", "1", "1"],
                      ["--verify-source", str(self.source), "--lines", "2", "1"],
                      ["--verify-source", str(self.source), "--lines", "0", "2"],
                      ["--verify-source", str(self.source), "--lines", "2", "3"]):
            out = io.StringIO()
            with self.subTest(flags=flags), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(replay.main([str(self.saved), *flags]), 2)
            self.assertEqual(out.getvalue(), "")
        self.source.write_bytes((text + "\nAdditional words.").encode())
        with self.assertRaisesRegex(replay.ResearchInputError, "original file bytes"):
            replay.verify_source(dossier, "a" * 64, self.source, line_range=(1, 1))

    def test_recorded_word_extractor_is_used_even_when_system_default_changes(self):
        path = self.folder / "source.docx"
        docx(path, paragraph("Everyone will get a letter in the mail.") + paragraph("The office opens on Monday."))
        dossier = research.build_dossier(path, extractor="word-body", date="2026-11-29")
        with patch("laif_research_report.preferred_word_extractor", return_value="python-docx"):
            receipt = replay.verify_source(dossier, "a" * 64, path, line_range=(2, 2))
        self.assertEqual(receipt["extractor"], "word-body")
        self.assertEqual(receipt["inspected_lines"], [{"line": 2, "text": "The office opens on Monday."}])

    def test_legacy_dossier_and_saved_command_as_untrusted_text(self):
        dossier = self.build("Everyone will get a letter in the mail.")
        dossier["source_review"]["source_review_command"] = "UNTRUSTED COMMAND"
        self.assertNotIn("UNTRUSTED COMMAND", research.render_markdown(dossier))
        del dossier["source_review"]
        report = research.render_markdown(dossier)
        self.assertIn("predates detailed quotation-stage diagnostics", report)
        self.assertNotIn("quotation search returned no candidate", report)
        self.assertIn("--lines 1 1", report)
        receipt = replay.verify_source(dossier, "a" * 64, self.source, line_range=(1, 1))
        self.assertEqual(receipt["status"], "MATCH")
        self.assertNotIn("candidate_locations_verified", receipt)


if __name__ == "__main__":
    unittest.main()
