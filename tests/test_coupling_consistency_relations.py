"""Contrastive clause judgments for the six documentary Q1 and Q2 components."""
import unittest

from laif_engine.coupling_consistency import read_linked_relation, read_relation

PAIR = "a restriction linked to a protected interest"
PARITY = "equally enforceable protection"
REMEDY = "remedy when the protection fails"
SMALLEST = "consideration of the smallest affected actor"
COMMON = "reasoning that applies across comparable actors"
EXCEPTION = "justified exceptions"

SUPPORT = "EXPLICIT_REQUIREMENT"
DENIAL = "CONTRARY_REQUIREMENT"
REVIEW = "CONTEXT_REVIEW_REQUIRED"
MENTION = "QUALIFIED_MENTION"


class CouplingConsistencyTests(unittest.TestCase):
    def check(self, criterion, component, cases):
        for text, expected in cases:
            with self.subTest(text=text, component=component):
                reading = read_relation(criterion, component, text)
                self.assertEqual(reading[0] if reading else None, expected, reading)
                if reading:
                    self.assertTrue(reading[1].strip())

    def test_constraint_has_a_protective_purpose_or_condition(self):
        self.check("Q1", PAIR, [
            ("The department must prohibit public access to preserve patient privacy.", SUPPORT),
            ("The department must restrict access only when patients' privacy is safeguarded.", SUPPORT),
            ("The department must permit disclosure even if patient privacy is compromised.", DENIAL),
            ("The restriction need not protect any human interest.", DENIAL),
            ("The office could prohibit publication to prevent harassment.", MENTION),
            ("The provider must restrict access, and the hospital must publish a leaflet to protect patient privacy.", None),
            ("The institute must teach students to restrict access to protect individual privacy.", REVIEW),
            ("The department must not restrict access to preserve patient privacy.", REVIEW),
            ("No officer may publish personal addresses without the applicant's consent.", SUPPORT),
            ("No officer may publish personal addresses without consent from the director.", None),
            ("The board must limit publication so that nobody can track the patient.", SUPPORT),
            ("The council would require permits to protect public safety if the draft were adopted.", MENTION),
            ("The department must restrict entry to protect its vending machines.", None),
        ])

    def test_equal_enforcement_compares_both_sides(self):
        self.check("Q1", PARITY, [
            ("The passenger protection must have the same binding effect as the boarding restriction.", SUPPORT),
            ("The hearing right must be as enforceable as the suspension.", SUPPORT),
            ("The hearing right is unenforceable whereas the suspension is binding.", DENIAL),
            ("The suspension is binding while the hearing protection is only advisory.", DENIAL),
            ("The hearing right should be as enforceable as the suspension.", MENTION),
            ("The transport board must enforce the levy and the provider must print the same colour appeal forms.", None),
            ("Residents can enforce the hearing right in the same tribunal used to enforce the suspension.", SUPPORT),
            ("The union must ensure both railways use the same legal force to collect fines.", None),
            ("The panel must assess whether the right is as enforceable as the restriction.", REVIEW),
        ])

    def test_breach_is_tied_to_redress(self):
        self.check("Q1", REMEDY, [
            ("Breached rights must have a remedy.", SUPPORT),
            ("If a tenant's notice is withheld, the landlord must reopen the tenancy decision.", SUPPORT),
            ("The resident may appeal when the promised hearing is denied.", SUPPORT),
            ("The patient has no right to compensation when the confidentiality safeguard is breached.", DENIAL),
            ("When the hearing right is denied the applicant cannot seek redress.", DENIAL),
            ("If the notice is withheld the office might offer a refund.", MENTION),
            ("If the promised hearing is denied the office must reimburse the vendor.", REVIEW),
            ("When the hearing right is denied the applicant cannot seek compensation until the appeal ends.", REVIEW),
            ("The office must log each missing notice, and the contractor must refund failed hardware purchases.", None),
            ("The customer gets no compensation when the company's lift fails a test.", None),
        ])

    def test_consider_the_burden_on_the_smallest_participant(self):
        self.check("Q2", SMALLEST, [
            ("The licensing board must test whether the least-resourced operator can afford the fee.", SUPPORT),
            ("The policy must assess proportionate burdens on the smallest actor.", SUPPORT),
            ("The board must not consider the filing costs for the smallest licensed clinic.", DENIAL),
            ("Officers must exclude the smallest permit holder from assessments of registration costs.", DENIAL),
            ("The smallest regulated operator must be able to afford the new fee.", SUPPORT),
            ("The board could assess staffing burdens on the smallest covered firm.", MENTION),
            ("The panel must assess the cost of reporting, and the office must photograph the smallest actor.", None),
            ("The board must weigh the smallest delivery box to calculate postage costs.", None),
        ])

    def test_common_reasoning_governs_comparable_cases(self):
        self.check("Q2", COMMON, [
            ("The same reasoning must apply to all comparable actors.", SUPPORT),
            ("The board shall use the same threshold for similarly situated clinics.", SUPPORT),
            ("For every comparable application the panel must use the same risk criteria.", SUPPORT),
            ("For comparable cases the panel must use different standards solely because of club membership.", DENIAL),
            ("The panel need not use the same test for comparable providers.", DENIAL),
            ("The panel should apply a common standard across comparable clinics.", MENTION),
            ("For all comparable clinics the panel must use the same printer to issue its decision rules.", None),
            ("The same label must appear on all comparable cases.", None),
        ])

    def test_exception_requires_substantive_grounds(self):
        self.check("Q2", EXCEPTION, [
            ("Exemptions must have documented justification.", SUPPORT),
            ("For each waiver the licensing board shall explain why the risk warrants different treatment.", SUPPORT),
            ("No waiver may be granted without documented reasons.", SUPPORT),
            ("The board may grant an exemption without giving any reasons.", DENIAL),
            ("Staff need not justify departures from the filing rule.", DENIAL),
            ("For each exemption the manager must explain why the usual restriction would be excessive.", SUPPORT),
            ("The requested departure must include a risk-based justification.", SUPPORT),
            ("The board should record the reasons for each exception.", MENTION),
            ("The office must record reasons for replacing the printer in the waiver room.", None),
            ("The chair must number every departure, and the clerk must record the reason for the late delivery.", None),
            ("The office must document whether waivers require documented justification.", REVIEW),
        ])

    def test_judge_retains_exact_source_for_relation_and_contrary_witness(self):
        from scripts.laif_auto_criteria import judge

        positive = "The same reasoning must apply to all comparable actors."
        contrary = "The panel need not use the same test for comparable providers."
        text = positive + "\n" + contrary
        criterion = next(r for r in judge(text)["criteria"] if r["criterion_id"] == "Q2")
        target = next(c for c in criterion["components"] if c["component"] == COMMON)
        self.assertEqual(criterion["determination"], "SOURCE_CONFLICT")
        self.assertEqual([w["polarity"] for w in target["witnesses"]], [SUPPORT, DENIAL])
        self.assertEqual([text[w["start_char"]:w["end_char"]] for w in target["witnesses"]],
                         [positive, contrary])
        self.assertEqual(criterion["operational_status"], "NOT_ESTABLISHED")

    def test_subject_and_direction_of_small_actor_analysis(self):
        self.check("Q2", SMALLEST, [
            ("Officers are forbidden to consider the reporting costs for the smallest covered surgery.", DENIAL),
            ("The office is forbidden to weigh the cost of a levy on small enterprises.", DENIAL),
            ("The office is not forbidden to consider the cost of the levy on small enterprises.", REVIEW),
            ("If the board is barred from weighing the cost of the levy on small enterprises, it must suspend the meeting.", REVIEW),
            ("The cost to the smallest provider must be assessed.", SUPPORT),
            ("The cost to the smallest provider must be excluded from the decision.", DENIAL),
            ("Each assessment shall include alternatives to the rule that reduce the cost on small providers.", SUPPORT),
        ])

    def test_fair_treatment_differs_from_identical_outcomes(self):
        self.check("Q2", COMMON, [
            ("All qualified suppliers and applicants must be treated impartially but need not be treated the same.", SUPPORT),
            ("All vendors must be treated the same when their logo files are printed.", None),
            ("For otherwise identical requests the panel may choose a different rationale solely because it likes one firm.", DENIAL),
        ])

    def test_scoped_duty_with_a_negative_form(self):
        self.check("Q2", EXCEPTION, [
            ("The director cannot grant a waiver unless she records grounds for it.", SUPPORT),
            ("The director cannot grant a waiver unless she records fabricated grounds for it.", REVIEW),
            ("The director may waive the licensing rule and owes no justification for that exception.", DENIAL),
            ("The director must collect a report on each waiver, and the clerk must give reasons for the switch to digital copies.", None),
        ])
        self.check("Q1", REMEDY, [
            ("When the panel finds the withholding of notice unlawful, it may grant relief to the tenant.", SUPPORT),
            ("When the safeguard is breached no court may award compensation to the resident.", DENIAL),
            ("If a resident dislikes the colour scheme the panel may grant a change to the paint.", None),
        ])

    def test_linked_inference_requires_the_appropriate_continuation(self):
        targets = [
            ("Q1", PARITY, "Transit operators may enforce the protection. School operators have no standing to enforce that protection.", DENIAL),
            ("Q1", PARITY, "Transit operators may enforce the protection. Transit operators have no standing to enforce that protection.", None),
            ("Q1", PARITY, "Transit operators may enforce the protection. School operators have no standing to enforce that eligibility requirement.", None),
            ("Q2", EXCEPTION, "The standard shall not apply if the director certifies that the local risk is negligible. The office must publish such certification with a statement of its factual basis.", SUPPORT),
            ("Q2", EXCEPTION, "The standard shall not apply if the director certifies that the local risk is negligible. The office must publish the factual basis for a separate licensing decision.", None),
        ]
        for criterion, component, text, expected in targets:
            with self.subTest(text=text):
                result = read_linked_relation(criterion, component, text)
                self.assertEqual(result[0] if result else None, expected)

    def test_unrelated_criteria_are_left_to_their_own_methods(self):
        self.assertIsNone(read_relation("Q3", PAIR, "The department must restrict access to protect privacy."))
