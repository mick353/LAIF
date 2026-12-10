import copy
import tempfile
import unittest
from pathlib import Path

from scripts import laif_local_read as reader
from scripts.laif_governing_context import relative_reference_uses
from scripts.laif_review_local_reading import DOSSIER_SCHEMA, display, outside_passage, review


class ReviewLocalReadingTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.source = Path(scratch.name, "review.txt")
        self.source.write_bytes(b"Your case officer will give you the reasons for our decision.")
        _, passage, source = reader.read_passage(self.source)
        answer = {"label": "EXPLICIT", "evidence": [{"direction": "EXPLICIT", "quote": passage}],
                  "reason": "The case officer commits to giving reasons."}
        self.record = {"schema": "laif.local-documentary-reading.v1", "status": "PROVISIONAL_REVIEW_REQUIRED",
                       "source": source, "component_id": "A.1.0", "component": reader.COMPONENTS["A.1.0"][1],
                       "reading": reader.ground(answer, passage, source),
                       "method": {"model": "test:local", "model_digest": "f" * 64}}
        self.record["method"].update({
            "options": reader.OPTIONS, "reading_protocol": reader.PROTOCOL,
            "system_prompt_sha256": reader.sha(reader.INSTRUCTION.encode()),
            "request_sha256": reader.sha(reader.encoded(reader.make_payload("A.1.0", passage, "test:local", reader.OPTIONS, reader.PROTOCOL)))})
        self.dossier = {"schema": DOSSIER_SCHEMA, "source": source, "primary_quote_grade": True,
                        "automatic_criteria": {"evidence_eligible": True,
                                              "extracted_text_sha256": source["extracted_text_sha256"],
                                              "criteria": [{"criterion_id": "A.1", "determination": "PARTIAL_SUPPORT",
                                                            "components": [{"component": r[0]} for r in reader.RULES["A.1"]]}]}}

    def test_eligible_dossier_shows_different_scopes(self):
        result = review(self.record, self.source, self.dossier)
        self.assertIn("entire A.1 criterion: PARTIAL_SUPPORT", result)
        self.assertIn("Provisional local reading — EXPLICIT", result)
        self.assertIn("case officer will give you the reasons", result)

    def test_closed_gates_withhold_opinion_and_quote(self):
        for gate in ("primary_quote_grade", "evidence_eligible"):
            dossier = copy.deepcopy(self.dossier)
            (dossier if gate == "primary_quote_grade" else dossier["automatic_criteria"])[gate] = False
            result = review(self.record, self.source, dossier)
            self.assertIn("withholds automatic findings", result)
            self.assertNotIn("giving reasons", result)
            self.assertNotIn("EXPLICIT", result)

    def test_backend_reading_reopens_only_with_its_own_request_hash(self):
        _, passage, _ = reader.read_passage(self.source)
        method = self.record["method"]
        method["backend"] = "local-server"
        with self.assertRaisesRegex(ValueError, "recorded request"):
            review(self.record, self.source)
        method["request_sha256"] = reader.backend_request_sha256("A.1.0", passage, reader.PROTOCOL)
        self.assertIn("Provisional local reading — EXPLICIT", review(self.record, self.source))
        method["request_sha256"] = reader.backend_request_sha256("A.1.0", passage + ".", reader.PROTOCOL)
        with self.assertRaisesRegex(ValueError, "recorded request"):
            review(self.record, self.source)

    def test_mismatched_source_and_moved_quotation_are_rejected(self):
        dossier = copy.deepcopy(self.dossier)
        dossier["source"]["source_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            review(self.record, self.source, dossier)
        self.record["reading"]["witnesses"][0]["end_offset"] -= 2
        with self.assertRaises(ValueError):
            review(self.record, self.source)
        self.source.write_bytes(b"This is now an entirely different source.")
        with self.assertRaises(ValueError):
            review(self.record, self.source)

    def test_recategorised_opinion_and_unrelated_embedded_result_are_rejected(self):
        changed = copy.deepcopy(self.record)
        changed["component_id"] = "Q3.0"
        changed["component"] = reader.COMPONENTS["Q3.0"][1]
        with self.assertRaises(ValueError):
            review(changed, self.source)
        self.dossier["automatic_criteria"]["extracted_text_sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            review(self.record, self.source, self.dossier)

    def test_verified_confidentiality_citation_displays_specific_prompt(self):
        self.source.write_text("The panel shall withhold the names of competing bidders.", encoding="utf-8")
        _, passage, source = reader.read_passage(self.source)
        answer = {"label": "CONTRARY", "evidence": [{"direction": "CONTRARY", "quote": passage}],
                  "reason": "The local reader interpreted withheld names as withholding reasons."}
        self.record["reading"] = reader.ground(answer, passage, source)
        self.record["source"] = source
        method = self.record["method"]
        payload = reader.make_payload("A.1.0", passage, method["model"], method["options"],
                                      method.get("reading_protocol", reader.ORIGINAL_PROTOCOL))
        method["request_sha256"] = reader.sha(reader.encoded(payload))
        result = review(self.record, self.source)
        self.assertIn("Check what the exception limits", result)
        self.assertIn("Provisional local reading — CONTRARY", result)
        self.assertIn(passage, result)

    def test_saved_selection_displays_actual_introduction_and_referenced_subsection(self):
        self.source.write_bytes(("# Claim\nThe clerk shall give the affected resident:\n"
                                "(a) the grounds described in section 4(2) of this act.\n"
                                "# Section 4\n(1) Write the postal code.\n(2) Explain why the claim was refused.\n"
                                "# Section 5\nDo not disclose the archive.").replace("\n", "\r\n").encode())
        _, passage, source = reader.read_passage(self.source, 3, 3)
        self.record["source"] = source
        self.record["reading"] = reader.ground({"label": "EXPLICIT", "reason": "Gives grounds.",
            "evidence": [{"direction": "EXPLICIT", "quote": passage.strip()}]}, passage, source)
        method = self.record["method"]
        method["request_sha256"] = reader.sha(reader.encoded(reader.make_payload("A.1.0", passage, method["model"],
                                               method["options"], method["reading_protocol"])))
        result = review(self.record, self.source)
        self.assertIn("Line 2  The clerk shall give the affected resident:", result)
        self.assertIn("Line 6  (2) Explain why the claim was refused.", result)
        self.assertNotIn("postal code", result)
        self.assertNotIn("archive", result)
        self.assertIn("EXPLICIT", result)

    def test_partial_line_cannot_incorporate_a_reference_outside_the_selected_characters(self):
        text = "The decision stands. Apply section 2 of this act.\n# Section 2\nThe board can overturn a verdict."
        self.assertEqual(outside_passage(text, 1, 1, (0, 19)), [])
        self.assertIn("  Line 3  The board can overturn a verdict.", outside_passage(text, 1, 1, (21, 49)))

    def test_current_section_shows_verified_source_after_a_saved_reading(self):
        text = ("# Bursary rules\n## Section 2 — Grounds\nEligibility is tested annually.\n"
                "Officers must comply with this section.\nProvide the applicant with the grounds.\n"
                "See section 3 of this policy.\n## Section 3 — Review\nA tribunal can overturn the decision.")
        self.source.write_bytes(text.replace("\n", "\r\n").encode())
        original, passage, source = reader.read_passage(self.source, 4, 4)
        use, = relative_reference_uses(original, 4, 4)
        self.assertEqual(original[use["start"]:use["end"]], "this section")
        section = use["section"]
        self.assertEqual((section["first_line"], section["last_line"]), (2, 6))
        self.assertEqual(original[section["start"]:section["end"]], "\n".join(text.splitlines()[1:6]))
        self.record["source"] = source
        self.record["reading"] = reader.ground({"label": "UNRESOLVED", "reason": "Only a reference.", "evidence": []},
                                               passage, source)
        method = self.record["method"]
        method["request_sha256"] = reader.sha(reader.encoded(reader.make_payload(
            "A.1.0", passage, method["model"], method["options"], method["reading_protocol"])))
        result = review(self.record, self.source)
        self.assertIn("Provisional local reading — UNRESOLVED", result)
        self.assertIn("covers extracted lines 2–6", result)
        self.assertIn("Line 5  Provide the applicant", result)
        self.assertNotIn("A tribunal can overturn", result)
        self.assertEqual(result.count("Line 5  "), 1)
        self.assertEqual(relative_reference_uses(original, 4, 4, span=(source["start_offset"], use["start"])), [])

    def test_relative_reference_requires_a_clear_enclosing_section(self):
        examples = [
            ("# Building code\nComply with this section.", 2),
            ("Section 2\nArticle 8\nDuties defined in this section apply.", 3),
            ("# Section 2\n## Section 3\nFees under this section are due.", 3),
            ("Section 2 — Licences\nCheck the applicant.\nSection 3 Complaints\nPay the fee under this section.", 4),
            ("Section 2\nThe duty under this section of the other charter applies.", 2),
            ("Section 2\nThe notice quotes “comply with this section”.", 2),
            ("Section 2\nApply the preceding subsection.", 2),
            ("Section 2\nThe rules in that paragraph govern.", 2),
        ]
        for text, line in examples:
            with self.subTest(text=text):
                use, = relative_reference_uses(text, line, line)
                self.assertIn("reason", use)
                self.assertNotIn("section", use)
                self.assertIn("Open the original to check", "\n".join(outside_passage(text, line, line)))
        self.assertFalse(relative_reference_uses("Section 2\nThis section introduces astronomy.", 2, 2))
        self.assertFalse(relative_reference_uses("Section 2\n~~~\nComply with this section.\n~~~", 3, 3))

    def test_large_numbered_markdown_section_reopens_by_range_and_keeps_neighbours_out(self):
        text = ("# Swim rules\n## A. Admission\nFees apply.\n## B. Appeals\nA decision under this section "
                "can be reviewed.\n" + "Résumé. " * reader.MAX_SOURCE_BYTES + "\n## C. Parking\nPermit rules.")
        result = "\n".join(outside_passage(text, 5, 5))
        self.assertIn("covers extracted lines 4–6", result)
        self.assertIn("Open lines 4–6", result)
        self.assertNotIn("Résumé", result)
        self.assertNotIn("Fees apply", result)
        self.assertNotIn("Permit rules", result)

    def test_terminal_control_characters_are_escaped(self):
        self.assertNotIn("\x1b", display("source\x1b[31mred"))
        self.assertNotIn("\u202e", display("a\u202eb"))

    def test_printed_citation_reopens_only_as_a_heading_location(self):
        text = ("# Charter\nÉvaluer §\u200912.8(a)(1) of the external code.\n"
                "§ 12.8 — Local checks\n" + "unused " * reader.MAX_SOURCE_BYTES + "\n")
        citation = "§\u200912.8(a)(1)"
        start = text.index(citation)
        end = start + len(citation)
        output = "\n".join(outside_passage(text, 2, 2, (start, end)))
        self.assertIn(f"Line 2, characters [{start}, {end}): {citation}.", output)
        self.assertIn("section number is on line 3", output)
        self.assertIn("Check the instrument, edition and any cited subsection", output)
        self.assertNotIn("unused", output)
        self.assertNotIn("characters [", "\n".join(outside_passage(text, 2, 2, (start, end - 1))))

    def test_printed_citation_handles_ambiguous_and_missing_headings(self):
        text = ("Read §8.12, §81 and §8, not the mere repetition of §81.\n"
                "# Section 8.12\n# Second instrument\n§ 8.12\n"
                "Section 8 — Board\n```\n§ 81\n```")
        output = "\n".join(outside_passage(text, 1, 1))
        self.assertIn("2 headings share that number (lines 2, 4)", output)
        self.assertEqual(output.count("No matching section heading identified"), 2)
        self.assertIn("section number is on line 5", output)
        self.assertNotIn("line 7", output)
        self.assertNotIn("characters [", "\n".join(outside_passage(text, 7, 7)))

    def test_printed_citation_does_not_treat_ranges_or_headings_as_single_targets(self):
        for text in ("Consult §§ 8–12.", "See § 5–8.", "See § 5 – 8.", "See § 5(a)–(c).",
                     "Read § 12.8 through 12.10.", "§ 5 — Conditions", "# § 12.4"):
            with self.subTest(text=text):
                self.assertFalse(outside_passage(text, 1, 1))

    def test_flattened_page_reports_missing_outline_before_earlier_unrelated_quote(self):
        text = 'A sample says "ice". A later provision states: comply with this section.'
        start = text.index("comply")
        use, = relative_reference_uses(text, 1, 1, span=(start, len(text)))
        self.assertIn("does not establish a single enclosing section", use["reason"])
