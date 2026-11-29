"""Regression tests for document reading, source roles and both report channels."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import laif_auto_criteria as automatic
from scripts import laif_process_document as processor
from scripts import laif_research_report as research


class OperativeReadingTests(unittest.TestCase):
    def test_real_service_duty_and_related_activity(self):
        cases = [
            (0, True, "The licensing office must explain the determination to the resident."),
            (0, False, "The licensing office must explain the timetable for issuing a determination."),
            (0, False, "The licensing office must inform trainees about the importance of explaining decisions."),
            (1, False, "The assessor must disclose how often staff omitted uncertainty and limitations."),
            (1, True, "The assessor is obliged to identify the uncertainty and limitations of this estimate."),
            (2, False, "The office shall give a report about applicants' requests for reasons to its auditor."),
            (2, True, "The grounds for the denial must be sent to the affected person."),
            (2, False, "An applicant has the right to ask for reasons."),
            (2, True, "Each applicant has the right to receive written reasons."),
            (0, False, "The office must explain the decision?"),
        ]
        for index, expected, text in cases:
            with self.subTest(text=text):
                feature = automatic.judge(text)["criteria"][0]["components"][index]
                self.assertIs(feature["supported"], expected)

    def test_source_parts_and_report_preserve_role_and_qualifier(self):
        text = "Review record 🔍.\nThe committee may reopen the decision when new evidence emerges."
        result = automatic.judge(text)
        row = next(r for r in result["criteria"] if r["criterion_id"] == "Q3")
        witness = row["components"][0]["witnesses"][0]
        parts = witness["operative_wording"]
        self.assertEqual({k: v["text"] for k, v in parts.items()},
                         {"subject": "The committee", "force": "may", "act": "reopen the decision",
                          "condition": "when new evidence emerges"})
        for v in parts.values():
            self.assertEqual(text[v["start_char"]:v["end_char"]], v["text"])
        report = "\n".join(automatic.markdown(result))
        self.assertIn("when new evidence emerges", report)
        self.assertIn("Named subject: The committee", report)
        denied = automatic.judge("The committee has no authority to reopen an earlier decision.")
        self.assertIn("express contrary wording found", "\n".join(automatic.markdown(denied)))
        withheld = automatic.judge(text, evidence_eligible=False)
        self.assertNotIn("operative_wording", str(withheld))
        self.assertNotIn("Named subject:", "\n".join(automatic.markdown(withheld)))

    def test_clean_authority_statement_survives_the_normal_quotation_gate(self):
        with TemporaryDirectory() as td:
            source = Path(td) / "orders.txt"
            clause = "The tribunal has no authority to reopen the original order."
            source.write_text("Office information for members of the district.\n\n" + clause, encoding="utf-8")
            dossier = research.build_dossier(source, extractor="builtin")
            self.assertTrue(dossier["automatic_criteria"]["evidence_eligible"])
            self.assertIn(clause, [q["exact_quote"] for q in dossier["evidence"]])
            for bad in (clause[:-1] + " ...", clause[:-1] + " before the",
                        "The tribunal has no authority | to reopen the original order."):
                self.assertLess(processor.quote_quality(bad, {"extraction_confidence": "high"})[0],
                                processor.PRIMARY_QUOTE_QUALITY_THRESHOLD)
