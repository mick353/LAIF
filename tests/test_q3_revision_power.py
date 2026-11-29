"""Documentary authority to change decisions is distinct from editing their paperwork."""
import unittest

from scripts.laif_auto_criteria import judge


def target(text):
    row = next(row for row in judge(text)["criteria"] if row["criterion_id"] == "Q3")
    return row["components"][0]


class RevisionPowerTests(unittest.TestCase):
    def test_recognizes_the_power_and_its_denial(self):
        for text, expected in (
            ("On appeal, the licensing panel may set aside its earlier ruling.", "EXPLICIT_REQUIREMENT"),
            ("An independent tribunal has the authority to overturn the original determination.", "EXPLICIT_REQUIREMENT"),
            ("The earlier access decision may be varied by the appeals board.", "EXPLICIT_REQUIREMENT"),
            ("The policy must enable withdrawal or revision of a deployment decision.", "EXPLICIT_REQUIREMENT"),
            ("No review officer may rescind the eligibility decision.", "CONTRARY_REQUIREMENT"),
            ("The original determination cannot be overturned.", "CONTRARY_REQUIREMENT"),
            ("The original ruling is final and cannot be altered.", "CONTRARY_REQUIREMENT"),
            ("The licensing panel must not reverse the prior decision.", "CONTRARY_REQUIREMENT"),
            ("The panel may not withdraw its earlier decision before it hears the applicant.", "CONTEXT_REVIEW_REQUIRED"),
        ):
            with self.subTest(text=text):
                result = target(text)
                self.assertEqual([w["polarity"] for w in result["witnesses"]], [expected])
                w = result["witnesses"][0]
                self.assertEqual(text[w["start_char"]:w["end_char"]], text)

    def test_related_acts_do_not_establish_control(self):
        for text in (
            "The appeals board must revise the decision notice.",
            "The officer must record a request to revise the initial decision.",
            "The authority shall teach trainees to vary a determination.",
            "The initial decision may be overturned.",
            "No panel must reverse a prior decision.",
            "The panel must reverse its decision unless exempted.",
            "The appeal panel may reverse its decision but may never change the remedy.",
            "For example, the panel may reverse its prior ruling.",
            "The appeals officer must review the decision and report to the supervisor.",
            "A citizen may write to the authority asking it to reverse the decision.",
        ):
            with self.subTest(text=text):
                feature = target(text)
                self.assertFalse(feature["supported"])
                self.assertFalse(feature["contrary"])

    def test_conflict_preserves_both_passages(self):
        text = "The board may reverse its decision. The board may not reverse its decision."
        row = next(r for r in judge(text)["criteria"] if r["criterion_id"] == "Q3")
        self.assertEqual(row["determination"], "SOURCE_CONFLICT")
        self.assertEqual([w["polarity"] for w in row["components"][0]["witnesses"]],
                         ["EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT"])
