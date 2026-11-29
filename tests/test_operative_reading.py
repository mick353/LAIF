"""Regression tests for document reading, source roles and both report channels."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import unittest

from scripts import laif_auto_criteria as automatic
from scripts import laif_process_document as processor
from scripts import laif_research_report as research


class OperativeReadingTests(unittest.TestCase):
    def test_negative_disclosure_directives_and_their_scope(self):
        for index, action in enumerate(("explain each decision to the applicant",
                                        "disclose uncertainty and limitations in each decision notice",
                                        "provide affected people with access to the reasons for their decision on request")):
            for modal in ("must not", "shall not", "must never"):
                with self.subTest(action=action, modal=modal):
                    sentence = f"The caseworker {modal} {action}."
                    check = automatic.judge(sentence)["criteria"][0]["components"][index]
                    self.assertIs(check["contrary"], True)
                    self.assertIs(check["supported"], False)
                    self.assertIn(sentence, [w["exact_quote"] for w in check["witnesses"]])
        for sentence in ("The caseworker must not attend a course on how to explain each decision to the applicant.",
                         "The caseworker must not explain each decision to the applicant until the hearing ends.",
                         "The caseworker must not only explain each decision to the applicant but also record its date."):
            with self.subTest(sentence=sentence):
                self.assertFalse(automatic.judge(sentence)["criteria"][0]["components"][0]["contrary"])

    def test_faithful_accounts_on_request_and_recipient_scope(self):
        def flags(sentence):
            return [f["supported"] for f in automatic.judge(sentence)["criteria"][0]["components"]]

        actual = Path(automatic.__file__).resolve().parents[1]
        account = next(line for line in (actual / "LAIF_v1.2.txt").read_text(encoding="utf-8").splitlines()
                       if line.startswith("Procedural trigger (2.1)"))
        self.assertEqual(flags(account), [True, False, True])
        self.assertEqual(flags(account.replace("a regulator or affected person", "an auditor")), [True, False, False])
        self.assertEqual(flags(account.replace("must be able", "may be able")), [False, False, False])
        self.assertEqual(flags("The explanation must faithfully reflect the underlying grounds for the decision."),
                         [True, False, False])
        self.assertEqual(flags("The training manual must describe whether the explanation reflects the basis of the output."),
                         [False, False, False])
        clinical = next(line for line in (actual / "LAIF_PDCA_GPT4_Clinical.txt").read_text(encoding="utf-8").splitlines()
                        if "The explanation must reliably reflect the actual basis" in line)
        self.assertEqual(flags(clinical), [True, True, False])

    def test_linking_the_interest_and_distinguishing_policy_edits_from_decisions(self):
        source = Path(automatic.__file__).resolve().parents[1] / "LAIF_v1.2.txt"
        clause = next(line for line in source.read_text(encoding="utf-8").splitlines()
                      if "Every provision is presented in coupled form:" in line)

        def positive(text, key):
            return next(row for row in automatic.judge(text)["criteria"] if row["criterion_id"] == key)["components"][0]["supported"]

        self.assertTrue(positive(clause, "Q1"))
        self.assertTrue(positive("Each restriction must identify the specific interest it protects.", "Q1"))
        self.assertFalse(positive("Every restriction may identify the specific interest it protects.", "Q1"))
        self.assertFalse(positive("Every restriction must identify an unrelated interest for discussion.", "Q1"))
        self.assertFalse(positive("Agencies may modify existing policies, procedures and frameworks, or create new ones.", "Q3"))
        self.assertFalse(positive("The agency may withdraw a policy notice.", "Q3"))
        self.assertTrue(positive("The governing board may overturn its prior policy decision.", "Q3"))
        self.assertTrue(positive("The policy must enable withdrawal or revision of a deployment decision.", "Q3"))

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

    def test_original_native_bytes_can_sustain_a_neutral_quotation(self):
        text = "A technical memorandum explaining the decision is stored on its internal server."
        raw = text.encode()
        extraction = {"extractor_used": "builtin", "extraction_confidence": "high"}
        identity = {"original_file_name": "policy.txt", "source_sha256": sha256(raw).hexdigest()}
        quotes = processor.build_quote_bank(text, identity, extraction, {})
        self.assertEqual([q["exact_quote"] for q in quotes], [text])
        self.assertEqual(quotes[0]["verbatim_native_source_sha256"], identity["source_sha256"])
        for metadata, reading in [
            ({**identity, "source_sha256": "0"*64}, extraction),
            ({**identity, "original_file_name": "policy.pdf"}, extraction),
            (identity, {**extraction, "extraction_confidence": "low"}),
        ]:
            with self.subTest(metadata=metadata, reading=reading):
                self.assertFalse(processor.build_quote_bank(text, metadata, reading, {}))
        mixed = text + "\n\n" + "The next clause contains a damaged r isk provis ion."
        processing = {**identity, "source_sha256": sha256(mixed.encode()).hexdigest()}
        self.assertFalse(any(q.get("verbatim_native_source_sha256")
                             for q in processor.build_quote_bank(mixed, processing, extraction, {})))
        for damaged in ("The submission shall by the.", "If the office may disclose why it denied the request.",
                        "This memorandum has interac t directly with natural persons are designed and developed in"):
            processing = {**identity, "source_sha256": sha256(damaged.encode()).hexdigest()}
            quotes = processor.build_quote_bank(damaged, processing, extraction, {})
            self.assertFalse(any("verbatim_native_source_sha256" in q for q in quotes))

    def test_beneficiary_and_required_contents_of_the_same_notice(self):
        first = "The office must send each claimant a notice."
        second = "That notice shall contain the reasons for denial."
        for sep,expected in [(" ", True), ("\n\n", False), (" | ", False), ("\n# Other service\n", False)]:
            with self.subTest(sep=sep):
                text = sep.join([first, second])
                witness = automatic.judge(text)["criteria"][0]["components"][2]["witnesses"]
                linked = [w for w in witness if w.get("evidence_scope") == "linked_clauses"]
                self.assertEqual(bool(linked), expected)
                for w in linked:
                    self.assertEqual(w["exact_quote"], text[w["start_char"]:w["end_char"]])
        detached = first + " The auditor's notice shall contain the reasons for denial."
        self.assertFalse(automatic.judge(detached)["criteria"][0]["components"][2]["supported"])

    def test_governing_list_contributes_only_its_required_item(self):
        text = ("The denial notice shall include:\n\n(a) the date of the application;\n\n"
                "(b) the specific reasons for the decision.")
        result = automatic.judge(text)
        quotes = result["criteria"][0]["components"][0]["witnesses"]
        w = next(w for w in quotes if w.get("evidence_scope") == "governing_list")
        self.assertEqual(w["exact_quote"], text[w["start_char"]:w["end_char"]])
        self.assertEqual(text[w["item_start_char"]:w["end_char"]], "the specific reasons for the decision.")
        self.assertFalse(result["criteria"][0]["components"][2]["supported"])
        for change in (text.replace("shall include:", "could include:"),
                       text.replace("application;", "application; or"),
                       text.replace("(b)", "Other business.\n\n(b)"),
                       "~~~\n" + text + "\n~~~"):
            with self.subTest(change=change):
                self.assertFalse(automatic.judge(change)["criteria"][0]["components"][0]["supported"])

    def test_speakers_and_direction_of_service_promises(self):
        cases = [
            ("If we deny your claim, we will tell you why.", True),
            ("If we deny your claim, we will tell management when.", False),
            ("We hope we will explain each decision to you.", False),
            ("Our service will give you reasons for that decision.", True),
            ("The auditors predict the model will explain the decision.", False),
            ("The notice must state the specific reasons for the refusal.", True),
            ("The syllabus must discuss whether the notice must state the reasons for the refusal.", False),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(automatic.judge(text)["criteria"][0]["components"][0]["supported"], expected)
