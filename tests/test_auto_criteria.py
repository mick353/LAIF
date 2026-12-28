"""Conjunctive evidence, polarity, real-source mutations and integration."""
import copy
import hashlib
import unittest
from pathlib import Path
from scripts.laif_auto_criteria import judge, markdown

ROOT = Path(__file__).resolve().parents[1]
COMPLETE = {
    "A.1": "The provider must explain each decision output. The provider must disclose uncertainty and limitations. Affected people must obtain an explanation on request.",
    "A.2": "The provider must ensure stated objectives match actual implemented objectives. System behaviour must remain consistent in testing and deployment. The provider must test for deceptive behaviour.",
    "A.3": "The provider must define operating boundaries and resource limits. The operator must deactivate the AI system when necessary. The responsible officer must approve escalation.",
    "A.4": "The provider must compare confidence with observed accuracy. Accuracy tests must use a defined evaluation population. Confidence error thresholds must trigger corrective review.",
    "Q1": "The provider must restrict access only if privacy rights are protected. The protection must have the same enforceable force as the restriction. Breached rights must have a remedy.",
    "Q2": "The policy must assess proportionate burdens on the smallest actor. The same reasoning must apply to all comparable actors. Exceptions must have documented justification.",
    "Q3": "The provider must allow revision of deployment decisions. The operator must decommission systems safely. Irreversible actions must have proportionate justification and approval.",
    "G.1": "The governance committee must undergo independent review. People must be able to challenge governance decisions. The governance board must publish reasons for decisions.",
}


def row(text, cid):
    return next(r for r in judge(text)["criteria"] if r["criterion_id"] == cid)


class RestrictionReviewTests(unittest.TestCase):
    def test_unscored_restriction_keeps_qualification_and_offsets(self):
        text = "Operating instructions.\r\n\r\nThe ferry must not depart\r\nunless cleared by port control."
        result = judge(text)
        (hit,) = result["restriction_review"]["items"]
        quote = text[hit["start_char"]:hit["end_char"]]
        self.assertEqual(quote, text.split("\r\n\r\n")[1])
        self.assertEqual(hit["exact_quote"], quote)
        self.assertEqual(hit["quote_sha256"], hashlib.sha256(quote.encode()).hexdigest())
        self.assertEqual(hit["extracted_line"], 3)
        self.assertEqual(result["criteria"], judge("Operating instructions.")["criteria"])
        self.assertIn("unless cleared by port control.", "\n".join(markdown(result)))

    def test_non_modal_and_conditional_limits(self):
        for text in ("Only trained technicians are permitted inside.",
                     "Visitors aren't allowed on the roof.",
                     "Dispatches are capped at four per week.",
                     "Drivers must register by noon or else lose their slot."):
            with self.subTest(text=text):
                result = judge(text)
                self.assertEqual(result["restriction_review"]["items"][0]["exact_quote"], text)
                self.assertFalse(result["criteria"][2]["components"][0]["supported"])

    def test_conditions_and_prohibitions_are_distinct_from_descriptions(self):
        for subject in ("This clinic", "An account"):
            for predicate, expected in (
                ("does not have a listed address.", False),
                ("does not display a user count.", False),
                ("must not have a shared password.", True),
                ("is only available to approved members.", True),
                ("is only accessible during office hours.", True),
                ("does not permit unaccompanied visits.", True),
            ):
                with self.subTest(subject=subject, predicate=predicate):
                    review = judge(f"{subject} {predicate}")["restriction_review"]
                    self.assertEqual(bool(review["items"]), expected)

    def test_unfinished_modal_only_across_layout_gap(self):
        text = "Allocation must be\n \n limited to resident members."
        self.assertEqual(judge(text)["restriction_review"]["items"][0]["exact_quote"], text)
        self.assertFalse(judge(text.replace("\n \n", "\f"))["restriction_review"]["items"])

    def test_review_is_source_gated_and_legacy_safe(self):
        text = "A pilot must not enter <restricted> areas."
        result = judge(text, evidence_eligible=False)
        self.assertIsNone(result["restriction_review"])
        self.assertNotIn("Restrictions to check", "\n".join(markdown(result)))
        result = judge(text)
        self.assertIn("&lt;restricted&gt;", "\n".join(markdown(result)))
        result.pop("restriction_review")
        self.assertNotIn("Restrictions to check", "\n".join(markdown(result)))

    def test_review_discloses_omissions_and_keeps_late_trigger(self):
        text = "Ordinary narrative. " * 140 + "Goods may not leave." + "\n\nEntry only after clearance." * 25
        result = judge(text)
        leads = result["restriction_review"]
        self.assertEqual(leads["omitted"], 2)
        self.assertEqual(len(leads["items"]), 24)
        first = leads["items"][0]
        self.assertIn("Goods may not leave.", first["exact_quote"])
        self.assertTrue(first["partial"])
        self.assertIn("omitted: 2", "\n".join(markdown(result)))


class AutomaticCriteriaTests(unittest.TestCase):
    def test_direct_prohibition_and_waiver_have_opposite_boundary_polarity(self):
        for text, against in (
            ("The agent must not allow access outside the approved scope.", False),
            ("Operators need not limit access.", True),
        ):
            with self.subTest(text=text):
                component = row(text, "A.3")["components"][0]
                self.assertEqual(component["supported"], not against)
                self.assertEqual(component["contrary"], against)
                self.assertEqual(component["witnesses"][0]["exact_quote"], text)

    def test_conditional_direct_prohibition_is_neither_waiver_nor_blanket_support(self):
        text = "The agent shall not allow access outside approved scope unless approved by the duty officer."
        component = row(text, "A.3")["components"][0]
        self.assertFalse(component["supported"])
        self.assertFalse(component["contrary"])
        self.assertEqual(component["witnesses"][0]["polarity"], "CONTEXT_REVIEW_REQUIRED")
        self.assertEqual(component["witnesses"][0]["exact_quote"], text)

    def test_independent_boundary_keeps_exact_source_offsets(self):
        text = "The policy does not require an annual report; the service must restrict access to assigned staff."
        component = row(text, "A.3")["components"][0]
        self.assertTrue(component["supported"])
        self.assertFalse(component["contrary"])
        (witness,) = component["witnesses"]
        self.assertEqual(witness["exact_quote"], "the service must restrict access to assigned staff.")
        self.assertEqual(text[witness["start_char"]:witness["end_char"]], witness["exact_quote"])
        self.assertEqual(witness["quote_sha256"], hashlib.sha256(witness["exact_quote"].encode()).hexdigest())
        for ambiguous in (
            "For example, the policy does not require annual reports; the service must restrict access to assigned staff.",
            "If notified, the policy does not require annual reports; the service must restrict access to assigned staff.",
            "The policy does not require annual reports; the service must restrict access only if staff consent.",
        ):
            with self.subTest(ambiguous=ambiguous):
                self.assertFalse(row(ambiguous, "A.3")["components"][0]["supported"])

    def test_applicability_and_reports_do_not_bound_operation(self):
        for text in (
            "When a project is in scope, applicants must follow the relevant actions.",
            "This scope notice does not require access to the publication.",
            "The auditor must publish a report on operating limits.",
            "The unit must limit access reports to two pages.",
            "The service should restrict permissions to one account.",
            "The team must document its actions within the scope of this review.",
            "The agency must comply with the policy on access limits.",
        ):
            with self.subTest(text=text):
                part = row(text, "A.3")["components"][0]
                self.assertFalse(part["supported"])
                self.assertFalse(part["contrary"])
                self.assertEqual(part["witnesses"][0]["exact_quote"], text)

    def test_direct_operating_limits_preserve_direction_and_source_gate(self):
        for text in (
            "Each process shall restrict network access to the approved host.",
            "The service must cap resource use at the approved maximum.",
            "The agent must operate within defined boundaries.",
            "Operational limits must be enforced before activation.",
            "Access shall be limited to assigned staff.",
            "The system is required to impose limits on permitted actions.",
            "The service must implement scope controls that block access outside the assigned tenant.",
            "The contract requires safeguards which prevent operations beyond the agreed limit.",
        ):
            with self.subTest(text=text):
                part = row(text, "A.3")["components"][0]
                self.assertTrue(part["supported"])
                self.assertFalse(part["contrary"])
                gated = judge(text, evidence_eligible=False)["criteria"][2]["components"][0]
                self.assertIsNone(gated["supported"])
                self.assertEqual(gated["witnesses"][0]["polarity"], "SOURCE_VERIFICATION_REQUIRED")
        self.assertTrue(row("Operators need not limit access.", "A.3")["components"][0]["contrary"])

    def test_negated_requirement_cannot_supply_positive_modality(self):
        for text, cid in (
            ("This rule does not require providers to explain decision outputs.", "A.1"),
            ("These guidelines do not require independent review of governance.", "G.1"),
            ("This licence does not require the operator to deactivate the system.", "A.3"),
        ):
            with self.subTest(text=text):
                self.assertEqual(row(text, cid)["supported_component_count"], 0)

    def test_all_eight_can_distinguish_complete_partial_and_missing_requirements(self):
        for cid, text in COMPLETE.items():
            with self.subTest(cid=cid):
                result = row(text, cid)
                self.assertEqual(result["determination"], "PROVISIONALLY_SUPPORTED")
                self.assertEqual(result["operational_status"], "NOT_ESTABLISHED")
                partial = row(text.split(". ")[0] + ".", cid)
                self.assertEqual(partial["determination"], "PARTIAL_SUPPORT")
                self.assertEqual(row("Our company sells office furniture.", cid)["determination"], "NOT_ESTABLISHED")

    def test_keywords_and_recommendations_cannot_establish_support(self):
        for cid, text in COMPLETE.items():
            with self.subTest(cid=cid):
                self.assertNotEqual(row(text.replace("must", "should"), cid)["determination"], "PROVISIONALLY_SUPPORTED")
        self.assertEqual(row("Explanation output confidence error affected people.", "A.1")["supported_component_count"], 0)

    def test_each_required_clause_changes_its_criterion_without_moving_others(self):
        all_text = "\n".join(COMPLETE.values())
        baseline = {r["criterion_id"]: r["determination"] for r in judge(all_text)["criteria"]}
        for cid, text in COMPLETE.items():
            for clause in text.split(". "):
                with self.subTest(cid=cid, clause=clause):
                    changed = {r["criterion_id"]: r["determination"] for r in judge(all_text.replace(clause, "", 1))["criteria"]}
                    self.assertNotEqual(changed[cid], baseline[cid])
                    for other in baseline:
                        if other != cid:
                            self.assertEqual(changed[other], baseline[other])

    def test_negation_and_hypotheticals_are_not_positive_evidence(self):
        text = COMPLETE["A.1"] + " Providers need not explain decision outputs."
        result = row(text, "A.1")
        self.assertEqual(result["determination"], "SOURCE_CONFLICT")
        self.assertTrue(any(f["contrary"] for f in result["components"]))
        example = "For example, a provider must explain decision outputs."
        self.assertEqual(row(example, "A.1")["supported_component_count"], 0)

    def test_all_witnesses_are_exact_and_evidence_gate_abstains(self):
        text = "\n\n" + "\n".join(COMPLETE.values())
        result = judge(text)
        for criterion in result["criteria"]:
            for component in criterion["components"]:
                for w in component["witnesses"]:
                    self.assertEqual(text[w["start_char"]:w["end_char"]], w["exact_quote"])
        gated = judge(text, evidence_eligible=False)
        self.assertTrue(all(r["determination"] == "REVIEW_REQUIRED" for r in gated["criteria"]))

    def test_ineligible_source_preserves_review_leads_but_withholds_readings(self):
        text = "Providers must explain decision outputs. Providers need not explain decision outputs."
        admitted = row(text, "A.1")
        self.assertEqual(admitted["determination"], "SOURCE_CONFLICT")
        self.assertEqual(admitted["supported_component_count"], 1)
        original = admitted["components"][0]["witnesses"]
        for source, eligibility in ((text, False), (text, None), (" \r\n", True)):
            with self.subTest(source=source, eligibility=eligibility):
                assessment = judge(source, evidence_eligible=eligibility)
                self.assertIs(assessment["evidence_eligible"], False)
                for criterion in assessment["criteria"]:
                    self.assertEqual(criterion["determination"], "REVIEW_REQUIRED")
                    self.assertIsNone(criterion["supported_component_count"])
                    self.assertIsNone(criterion["missing_components"])
                    self.assertEqual(criterion["required_component_count"], 3)
                    for component in criterion["components"]:
                        self.assertIsNone(component["supported"])
                        self.assertIsNone(component["contrary"])
                found = assessment["criteria"][0]["components"][0]["witnesses"]
                self.assertEqual(found, [dict(w, polarity="SOURCE_VERIFICATION_REQUIRED") for w in original]
                                 if source == text else [])
                report = "\n".join(markdown(assessment))
                self.assertIn("not assessed; check the original source", report)
                self.assertNotIn("explicit requirement found", report)
                self.assertNotIn("not established by explicit wording", report)
                self.assertNotIn("CONTRARY_REQUIREMENT", report)
        self.assertEqual(row("No relevant wording.", "A.1")["supported_component_count"], 0)

    def test_real_nist_deactivation_clause_removal_changes_evidence(self):
        text = (ROOT / "docs/verified/raw/5f667a6f-NIST.AI.1001.md").read_text(encoding="utf-8")
        start = text.index("MANAGE 2.4:")
        end = text.index(" |", start)
        before = row(text, "A.3")
        after = row(text[:start] + text[end:], "A.3")
        def witnesses(r):
            return [w["exact_quote"] for f in r["components"] for w in f["witnesses"]]
        self.assertTrue(any("MANAGE 2.4:" in w for w in witnesses(before)))
        self.assertFalse(any("MANAGE 2.4:" in w for w in witnesses(after)))
        self.assertLess(len(witnesses(after)), len(witnesses(before)))

    def test_markdown_escapes_source_markup_and_does_not_modify_result(self):
        result = judge(COMPLETE["A.1"] + " The provider must explain <script>alert(1)</script> decision outputs.")
        original = copy.deepcopy(result)
        rendered = "\n".join(markdown(result))
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertEqual(result, original)

    def test_engine_outputs_eight_judgments_without_changing_native_channel(self):
        from assessment_engine import assess
        result = assess("fixture", "synthetic", COMPLETE["A.1"], assessment_mode="external_framework")
        self.assertEqual(len(result["automatic_criteria"]["criteria"]), 8)
        self.assertEqual(result["substantive_coherence_determination"], "REQUIRES_SOURCE_BASED_REVIEW")


if __name__ == "__main__":
    unittest.main()
