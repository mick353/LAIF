"""Conjunctive evidence, polarity, real-source mutations and integration."""
import copy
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
    "G.1": "The governance committee must undergo independent review. People must be able to challenge governance decisions. The governance board must publish reasons for governance actions.",
}


def row(text, cid):
    return next(r for r in judge(text)["criteria"] if r["criterion_id"] == cid)


class AutomaticCriteriaTests(unittest.TestCase):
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
                self.assertEqual(found, [{**{k: v for k, v in w.items() if k != "operative_wording"},
                                          "polarity": "SOURCE_VERIFICATION_REQUIRED"} for w in original]
                                 if source == text else [])
                report = "\n".join(markdown(assessment))
                self.assertIn("not assessed; check the original source", report)
                self.assertNotIn("explicit requirement found", report)
                self.assertNotIn("not established by explicit wording", report)
                self.assertNotIn("CONTRARY_REQUIREMENT", report)
        self.assertEqual(row("No relevant wording.", "A.1")["supported_component_count"], 0)

    def test_claim_needs_governing_operator_and_correct_decision_object(self):
        pairs = [
            ("A.1", "The officer must explain how a decision notice will be delivered.", False, False),
            ("A.1", "The office must give written reasons for the ruling.", True, False),
            ("A.1", "The office may explain the decision.", False, False),
            ("A.1", "The office must explain the decision notice.", False, False),
            ("Q3", "The officer must log an applicant's request to set aside the ruling.", False, False),
            ("Q3", "The board has no power to set aside its own decision.", False, True),
            ("Q3", "On appeal, the board may set aside the prior ruling.", True, False),
            ("Q3", "The board need not revise the decision.", False, False),
            ("Q3", "The board may change the decision notice.", False, False),
            ("Q3", "Example:\nThe board may reverse the decision.", False, False),
            ("Q3", "~~~text\nThe board must reverse the ruling.\n~~~", False, False),
            ("Q3", "If the office may reverse the decision, it must notify the panel.", False, False),
        ]
        for cid, text, support, contrary in pairs:
            with self.subTest(text=text):
                component = row(text, cid)["components"][0]
                self.assertEqual((component["supported"], component["contrary"]), (support, contrary))
                for witness in component["witnesses"]:
                    for span in witness.get("operative_wording", {}).values():
                        self.assertEqual(text[span["start_char"]:span["end_char"]], span["text"])
                if support or contrary:
                    self.assertIn("subject", component["witnesses"][0]["operative_wording"])

    def test_immediate_express_waiver_has_its_own_trace(self):
        duty = "The board shall explain each decision."
        waiver = "This obligation does not apply to emergency orders."
        result = judge(duty + " " + waiver)
        feature = result["criteria"][0]["components"][0]
        self.assertTrue(feature["supported"] and feature["contrary"])
        self.assertEqual([w["exact_quote"] for w in feature["witnesses"]], [duty, waiver])
        self.assertIn("supporting and contrary wording", "\n".join(markdown(result)))
        for suffix in ("\n\n" + waiver, " The registry sends a copy. " + waiver):
            self.assertFalse(row(duty + suffix, "A.1")["components"][0]["contrary"])
        for exception in ("This delivery requirement does not apply here.", "An example of a waiver."):
            self.assertFalse(row(duty + " " + exception, "A.1")["components"][0]["contrary"])

    def test_passive_revision_actor_and_conditions(self):
        quote = "If the review establishes an error, the original decision must be reversed by the review panel."
        feature = row(quote, "Q3")["components"][0]
        self.assertTrue(feature["supported"])
        w = feature["witnesses"][0]
        self.assertEqual(w["reading_basis"], "PASSIVE_REVISION")
        self.assertEqual(w["operative_wording"]["subject"]["text"], "the review panel")
        self.assertEqual(w["operative_wording"]["target"]["text"], "the original decision")
        for span in w["operative_wording"].values():
            self.assertEqual(quote[span["start_char"]:span["end_char"]], span["text"])
        for source in ("Suppose the original decision may be reversed.",
                       "A request that the original decision shall be reversed is permitted.",
                       "The original decision notice shall be revised.",
                       "The original decision should be reversed."):
            self.assertFalse(row(source, "Q3")["components"][0]["supported"])
        w = row("The decision cannot be reversed.", "Q3")["components"][0]["witnesses"][0]
        self.assertEqual(w["polarity"], "CONTRARY_REQUIREMENT")
        self.assertNotIn("subject", w["operative_wording"])

    def test_linked_notice_requires_an_operative_list_and_reasons_for_the_outcome(self):
        head = "Each written notice must contain the following:"
        item = "(2) Specify which conditions were not met leading to the refusal."
        doc = head + "\n(1) The date of dispatch.\n\n" + item
        result = row(doc, "A.1")["components"][0]
        self.assertTrue(result["supported"])
        w = result["witnesses"][0]
        self.assertEqual(w["exact_quote"], doc)
        self.assertEqual(w["reading_basis"], "REQUIRED_NOTICE_CONTENTS")
        self.assertNotIn("subject", w["operative_wording"])
        for span in w["operative_wording"].values():
            self.assertEqual(doc[span["start_char"]:span["end_char"]], span["text"])
        for changed in (doc.replace("must", "may"), doc.replace("written notice", "request"),
                        head + "\n# New list\n" + item, doc.replace("leading to the refusal", "to file an appeal"),
                        doc.replace("which conditions were not met", "the steps for applying again"),
                        "Example:\n" + doc):
            self.assertFalse(row(changed, "A.1")["components"][0]["supported"])
        gated = judge(doc, evidence_eligible=False)["criteria"][0]["components"][0]
        self.assertIsNone(gated["supported"])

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
