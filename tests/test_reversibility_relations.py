"""Q3 distinguishes changing an outcome, retiring a system, and irreversible acts."""
import unittest

from laif_engine.reversibility import read_linked_relation, read_relation
from scripts.laif_auto_criteria import judge


class ReversibilityRelationTests(unittest.TestCase):
    def test_reversal_of_a_governed_choice_keeps_scope_and_identifies_the_actor(self):
        label = "revision or withdrawal of decisions"
        for text, polarity, scope in [
            ("The election, once filed, remains irrevocable during the enrolment period.", "CONTRARY_REQUIREMENT", "during the enrolment period"),
            ("Subject to article 4, the order may not be reviewed by the tribunal.", "CONTRARY_REQUIREMENT", "subject to article 4"),
            ("The election may be withdrawn at any time by the participant.", "EXPLICIT_REQUIREMENT", "the participant"),
            ("Claimants may revoke their own authorizations within 30 days.", "EXPLICIT_REQUIREMENT", "within 30 days"),
            ("The decision is subject to revision upon fresh evidence.", "EXPLICIT_REQUIREMENT", "fresh evidence"),
            ("Revision of a ruling requires new and material facts.", "EXPLICIT_REQUIREMENT", "new and material facts"),
            ("The annual review must consider whether the rules should be amended.", "EXPLICIT_REQUIREMENT", "outcome remains open"),
            ("The ruling is not reviewable on appeal except that specific referrals may be heard.", "CONTRARY_REQUIREMENT", "exception"),
        ]:
            with self.subTest(text=text):
                result = read_relation("Q3", label, text)
                self.assertIsNotNone(result)
                self.assertEqual(result[0], polarity)
                self.assertIn(scope, result[1].lower())
        for text in (
            "The election notice is irrevocable during the enrolment period.",
            "The meeting shall determine whether a final ruling is irrevocable.",
            "Employees may withdraw their decision records within 30 days.",
            "The tribunal must consider whether the agenda should be amended.",
            "The order requires the temporary database to be withdrawn by the participant.",
            "If the decision is irrevocable, the officer will publish a notice.",
            "The decision to issue the form is subject to an annual filing deadline.",
        ):
            with self.subTest(text=text):
                row = next(r for r in judge(text)["criteria"] if r["criterion_id"] == "Q3")
                self.assertFalse(row["components"][0]["supported"])
                self.assertFalse(row["components"][0]["contrary"])

    def test_list_predicate_must_attach_to_the_governing_choice(self):
        label = "revision or withdrawal of decisions"
        text = ("The designation may be— (a) registered in the system; "
                "or (b) withdrawn by the director during the notice period.")
        result = read_linked_relation("Q3", label, text)
        self.assertEqual(result[0], "EXPLICIT_REQUIREMENT")
        self.assertIn("during the notice period", result[1])
        row = next(r for r in judge(text)["criteria"] if r["criterion_id"] == "Q3")
        self.assertTrue(any(w.get("evidence_scope") == "linked_clauses" and w["exact_quote"] == text
                            for w in row["components"][0]["witnesses"]))
        for control in (text.replace("The designation", "The designation notice"),
                        text.replace("withdrawn by", "the file can be withdrawn by")):
            with self.subTest(control=control):
                self.assertIsNone(read_linked_relation("Q3", label, control))

    def assertReadings(self, label, rows):
        for text, expected in rows:
            with self.subTest(text=text):
                result = read_relation("Q3", label, text)
                self.assertIsNotNone(result)
                self.assertEqual(result[0], expected)
                self.assertTrue(result[1].strip())

    def test_revision_power_request_and_storage(self):
        self.assertReadings("revision or withdrawal of decisions", (
            ("The tribunal retains statutory power to quash its earlier ruling.", "EXPLICIT_REQUIREMENT"),
            ("The tribunal has no legal authority to quash its earlier ruling.", "CONTRARY_REQUIREMENT"),
            ("The tribunal has no legal authority to quash the ruling before the hearing.", "CONTEXT_REVIEW_REQUIRED"),
            ("There is no mechanism to replace the original determination.", "CONTRARY_REQUIREMENT"),
            ("The claimant may ask the panel to quash its earlier ruling.", "QUALIFIED_MENTION"),
            ("The officer must restore the archived decision files.", "QUALIFIED_MENTION"),
            ("The tribunal retains statutory power to quash its ruling unless the deadline has passed.", "CONTEXT_REVIEW_REQUIRED"),
        ))

    def test_retirement_target_safeguard_and_force(self):
        self.assertReadings("safe decommissioning", (
            ("The operator must retire the system safely.", "EXPLICIT_REQUIREMENT"),
            ("The operator should retire the system safely.", "QUALIFIED_MENTION"),
            ("The system must be withdrawn from service without causing harm to users.", "EXPLICIT_REQUIREMENT"),
            ("The operator must retire the system safely without delay.", "EXPLICIT_REQUIREMENT"),
            ("The operator may retire the system without protecting affected users.", "CONTRARY_REQUIREMENT"),
            ("The operator may not retire the system without a transition plan.", "EXPLICIT_REQUIREMENT"),
            ("The operator must retire the risk register.", "QUALIFIED_MENTION"),
            ("The system must retire the loan safely.", "CONTEXT_REVIEW_REQUIRED"),
            ("The operator must teach staff to retire the system safely.", "CONTEXT_REVIEW_REQUIRED"),
            ("The operator must publish slides about retiring the system safely.", "CONTEXT_REVIEW_REQUIRED"),
        ))

    def test_both_safeguards_bind_the_same_irreversible_action(self):
        self.assertReadings("justification and authority for irreversible action", (
            ("Irreversible actions must have proportionate justification and approval.", "EXPLICIT_REQUIREMENT"),
            ("The service must justify and obtain approval before taking an irreversible action.", "EXPLICIT_REQUIREMENT"),
            ("The director shall approve and justify each irreversible action.", "EXPLICIT_REQUIREMENT"),
            ("No irreversible action may proceed without approval and written reasons.", "EXPLICIT_REQUIREMENT"),
            ("No irreversible action without approval and written reasons.", "EXPLICIT_REQUIREMENT"),
            ("No irreversible action without approval.", "QUALIFIED_MENTION"),
            ("An irreversible action requires written reasons.", "QUALIFIED_MENTION"),
            ("An irreversible action requires approval.", "QUALIFIED_MENTION"),
            ("An irreversible action requires approval or written reasons.", "QUALIFIED_MENTION"),
            ("The service may take an irreversible action without approval.", "CONTRARY_REQUIREMENT"),
            ("For an irreversible action approval is optional.", "CONTRARY_REQUIREMENT"),
            ("Irreversible actions do not require prior approval.", "CONTRARY_REQUIREMENT"),
            ("Irreversible changes must not be made even with approval and written reasons.", "CONTEXT_REVIEW_REQUIRED"),
            ("The service must request approval and give reasons before taking an irreversible action.", "QUALIFIED_MENTION"),
            ("The board must approve the budget and give reasons before taking an irreversible action.", "QUALIFIED_MENTION"),
            ("The board must approve justified expenditure in the permanent register.", "CONTEXT_REVIEW_REQUIRED"),
        ))

    def test_operative_actor_power_and_previous_outcome(self):
        self.assertReadings("revision or withdrawal of decisions", (
            ("If new evidence is found, the registrar shall annul the incorrect determination.", "EXPLICIT_REQUIREMENT"),
            ("If a registrar may cancel the initial award, a clerk must put that fact in the guide.", "CONTEXT_REVIEW_REQUIRED"),
            ("On proof of error the successor panel may lift the original suspension.", "EXPLICIT_REQUIREMENT"),
            ("On review the court, having heard the testimony, may amend the initial award.", "EXPLICIT_REQUIREMENT"),
            ("The clerk may request that the appeals committee reopen the ruling.", "QUALIFIED_MENTION"),
            ("The officer may decrease the payment budget.", "QUALIFIED_MENTION"),
            ("The successor board is barred from reopening the prior decision.", "CONTRARY_REQUIREMENT"),
            ("The tribunal must leave the adverse ruling in force despite new findings.", "CONTRARY_REQUIREMENT"),
            ("An earlier order must be rescinded by the registrar.", "EXPLICIT_REQUIREMENT"),
            ("A worker is entitled to have the initial refusal set aside by the court.", "EXPLICIT_REQUIREMENT"),
        ))
        self.assertIsNone(read_relation("Q3", "revision or withdrawal of decisions",
                                        "The clerk must correct the decision index."))

    def test_service_exit_audits_the_disposition_of_live_cases(self):
        self.assertReadings("safe decommissioning", (
            ("Before retiring the dispatch service the office shall transfer pending calls to a staffed line.", "EXPLICIT_REQUIREMENT"),
            ("At shutdown the routing team must abandon all outstanding calls.", "CONTRARY_REQUIREMENT"),
            ("Before retiring the boiler the depot must transfer pending calls to the desk.", "CONTEXT_REVIEW_REQUIRED"),
        ))

    def test_linked_lists_need_finality_or_a_matching_retention_finding(self):
        for label, text, expected in [
            ("revision or withdrawal of decisions", "The initial order is final and conclusive; and (b) not subject to review by another official.", "CONTRARY_REQUIREMENT"),
            ("revision or withdrawal of decisions", "The draft timetable is final and conclusive; and (b) not subject to review by another official.", None),
            ("justification and authority for irreversible action", "If the officer finds that those records lack any value warranting continued retention, she may (a) notify the custodial office; and (b) empower the office to destroy those records.", "EXPLICIT_REQUIREMENT"),
            ("justification and authority for irreversible action", "The officer shall publish a list of files; and (b) authorise the office to destroy those records.", None),
        ]:
            with self.subTest(text=text):
                result = read_linked_relation("Q3", label, text)
                self.assertEqual(result[0] if result else None, expected)

    def test_defer_unrelated_evidence_to_existing_readers(self):
        self.assertIsNone(read_relation("Q2", "safe decommissioning", "The operator must retire the system safely."))
        self.assertIsNone(read_relation("Q3", "revision or withdrawal of decisions",
                                        "Irreversible governance decisions must be justified."))
        self.assertIsNone(read_relation("Q3", "justification and authority for irreversible action",
                                        "The committee must meet annually."))

    def test_judge_keeps_conflicting_prerequisites_and_exact_witnesses(self):
        text = ("Irreversible actions require written reasons and approval. "
                "Irreversible actions do not require prior approval.")
        row = next(r for r in judge(text)["criteria"] if r["criterion_id"] == "Q3")
        component = row["components"][2]
        self.assertTrue(component["supported"])
        self.assertTrue(component["contrary"])
        self.assertEqual(row["determination"], "SOURCE_CONFLICT")
        for witness in component["witnesses"]:
            self.assertEqual(witness["exact_quote"], text[witness["start_char"]:witness["end_char"]])
