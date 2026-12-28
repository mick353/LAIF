import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_document_reasoning as review
from scripts import laif_provision_review as cli


class ProvisionReviewTests(unittest.TestCase):
    def test_anchors_and_unicode(self):
        text = "🗺️\r\n\r\nAfter review, the agency must give the decision to the person unless exempt."
        p = review.analyse(text)
        unit = p["units"][-1]
        self.assertEqual(unit["line"], 3)
        self.assertEqual({k: text[slice(*v)] for k, v in unit["roles"].items()},
                         dict(trigger="After review", subject="the agency", modal="must", action="give",
                              object="the decision", recipient="the person", exception="unless exempt"))
        self.assertTrue(review.verify(text, json.loads(json.dumps(p))))
        self.assertEqual(text[unit["start"]:unit["end"]], unit["quote"])

    def test_detect_tampering_even_when_quotation_exists_twice(self):
        text = "They must disclose errors. They must disclose errors."
        for key, val in (("start", 27), ("start", False), ("roles", {}), ("flags", ["inherited wording"])):
            p = review.analyse(text)
            p["units"][0][key] = val
            with self.assertRaises(ValueError):
                review.verify(text, p)
        with self.assertRaises(ValueError):
            review.verify(text + " ", review.analyse(text))

    def test_minimal_pairs(self):
        left = "A trustee acting as assessor must send reasons to the board."
        right = "A trustee acting as assessor need not send reasons to the board if withdrawn."
        for before, after in (("trustee", "board"), ("assessor", "auditor"), ("send", "receive"),
                              ("reasons", "files"), ("board", "trustee"), ("trustee", "trustee")):
            text = left+" "+right.replace(before, after)
            self.assertEqual(review.same_operation(text, *review.analyse(text)["units"]), before == after)

    def test_passive_is_ambiguous(self):
        text = "The tribunal must review the panel. The panel must be reviewed by the tribunal."
        first, second = review.analyse(text)["units"]
        self.assertEqual(text[slice(*second["roles"]["agent"])], "the tribunal")
        self.assertFalse(review.same_operation(text, first, second))

    def test_wrap_invariance_and_late_exception(self):
        for join in (" ", "\n", "\r\n"):
            text = f"The court{join}must:\n(a) accept claims,\n(b) publish reasons.\nThis does not apply to renewals."
            p = review.analyse(text)
            a = next(i for i, u in enumerate(p["units"]) if "claims" in u["quote"])
            parts = review.inspect_unit(p, a)["parts"]
            self.assertEqual({r["relation"] for r in parts}, {"anchor", "after list", "list member", "parent"})
            self.assertEqual(text[slice(*p["units"][a]["roles"]["modal"])], "must")

    def test_budget_and_missing_target(self):
        text = "See section 59. This does not apply to applications."
        p = review.analyse(text)
        view = review.Context(p).inspect(0, 15, budget=0)
        self.assertIn("context limit", view["gaps"])
        self.assertIn("missing_reference", view["gaps"])
        self.assertEqual(len(view["parts"]), 1)

    def test_empty_and_unrelated(self):
        with self.assertRaises(ValueError):
            review.analyse("  ")
        p = review.analyse("An artist must label the jars.")
        self.assertFalse(review.leads(p, "G.1.0"))
        self.assertEqual(review.review_queue(p, "G.1.0"), [dict(unit=0, basis="grammar only")])
        self.assertNotIn("label", p)
        with self.assertRaises(ValueError):
            review.inspect_unit(p, -1)
        with self.assertRaises(ValueError):
            review.leads(p, "G.1.-1")

    def test_long_document_tail_search(self):
        text = "The printers must keep copies.\n\n"*800+"Tribunals must publish reasons."
        p = review.analyse(text)
        self.assertEqual(review.leads(p, "G.1.2")[0], len(p["units"])-1)

    def test_format_specific_readers_and_omissions(self):
        from scripts.laif_process_document import ExtractionResult, PreparedDocument
        for suffix, backend, warnings in [
            (".docx", "word-body", ["Body paragraphs and table cells in stored order. Layout excluded."]),
            (".pdf", "pypdf", []),
        ]:
            path = Path("sample"+suffix)
            data = ExtractionResult("The panel must give reasons.", backend, "medium", warnings)
            with patch("scripts.laif_process_document.prepare_document",
                       return_value=PreparedDocument(path, backend, "0"*64, data)) as reader:
                text, packet = cli.prepare(path)
                reader.assert_called_once_with(path, backend)
                if warnings:
                    self.assertEqual(packet["extraction_limits"], warnings)
                    self.assertIn("Layout excluded.", cli.render(text, packet))
                data.warnings.append("Unread content.")
                with self.assertRaisesRegex(ValueError, "Unread content"):
                    cli.prepare(path)

    def test_html_and_export_reconstruction(self):
        with tempfile.TemporaryDirectory() as temp:
            source, export, report = [Path(temp)/name for name in ("case.txt", "review.json", "review.html")]
            source.write_text("A clerk must publish reasons.\n\n<script>alert(1)</script>", encoding="utf8")
            cli.main([str(source), "--write", str(export)])
            cli.main([str(source), "--html", str(report)])
            self.assertNotIn("<script>", report.read_text(encoding="utf8"))
            cli.main([str(source), "--verify", str(export)])
            with self.assertRaises(FileExistsError):
                cli.main([str(source), "--write", str(export)])
            export.write_text("{}", encoding="utf8")
            with self.assertRaises(ValueError):
                cli.main([str(source), "--verify", str(export)])
