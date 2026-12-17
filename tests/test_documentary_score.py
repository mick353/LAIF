"""Source-locked trial score. These are regressions, not qualification data."""
import hashlib
import unittest

from scripts.laif_auto_criteria import judge
from scripts.laif_documentary_score import score
from tests.test_auto_criteria import COMPLETE


def run(text, eligible=True):
    return score(text, automatic=judge(text, evidence_eligible=eligible),
                 source_sha256=hashlib.sha256(text.encode()).hexdigest())


def read(text, cid="A.1", n=1):
    return next(p for p in run(text)["parts"] if p["criterion"] == cid and p["component"] == n)


class DocumentaryScoreTests(unittest.TestCase):
    def test_each_part_independently_and_by_direction(self):
        for code, text in COMPLETE.items():
            for modal, count in (("must", 3), ("should", 0), ("need not", 0)):
                with self.subTest(code=code, modal=modal):
                    data = run(text.replace("must", modal))
                    self.assertEqual(sum(data["counts"].values()), 24)
                    duties = [p for p in data["parts"] if p["criterion"] == code and p["status"] in ("conditional", "duty")]
                    self.assertEqual(len(duties), count)

    def test_scope_and_context_are_separately_anchored(self):
        t = "🛑\r\n\r\nIf a fault occurs, technicians must:\r\n\r\n(i) halt the\r\nAI system;\r\n(ii) explain each output."
        for c, n in (("A.1", 1), ("A.3", 2)):
            p = read(t, c, n)
            self.assertEqual(p["status"], "conditional")
            e = p["evidence"][0]
            self.assertEqual(e["context"]["exact_quote"], "If a fault occurs, technicians must:")
            for part in (e, e["context"]):
                q = t[part["start_char"]:part["end_char"]]
                self.assertEqual(q, part["exact_quote"])
                self.assertEqual(part["quote_sha256"], hashlib.sha256(q.encode()).hexdigest())

    def test_local_modality(self):
        t = "The team must log errors but may explain each decision."
        self.assertEqual(read(t)["status"], "power")
        self.assertEqual(read("Staff must log errors; a supervisor should explain decisions.")["status"], "guidance")
        self.assertEqual(read("Staff must log errors; explain decisions.")["status"], "review")
        self.assertEqual(read("The team must be able to explain each output.")["status"], "power")

    def test_negative_cannot_disappear_behind_repeated_support(self):
        t = "The operator must explain the output. " * 7 + "The operator need not explain the output."
        p = read(t)
        self.assertEqual((p["status"], p["omitted"]), ("mixed", 4))
        self.assertEqual(run(t)["duty_credit"], 0)
        self.assertIn("negative", [e["kind"] for e in p["evidence"]])

    def test_caution(self):
        for t in ("Examples:\n1. An inspector must explain decisions.",
                  "The provider must consider whether to explain decisions.",
                  "The team must train staff to explain decisions.",
                  "The auditor must act when staff explain outputs.",
                  "The officer must record the result. Another group can explain it.",
                  "The board must publish reasons for its decisions.",
                  'The old text said "operators must explain the output."'):
            self.assertNotIn(read(t)["status"], ("duty", "conditional"), t)

    def test_no_credit_for_referrals_or_word_fragments(self):
        for t in ("All staff must comply with the limits on operations policy.",
                  "Action reports must address operational limitations.",
                  "The system must limit access requests.",
                  "The operator should not restrict access."):
            self.assertIn(run(t)["duty_credit"], (None, 0), t)
            self.assertEqual(run(t)["counts"]["duty"], 0)

    def test_verification_and_long_inputs(self):
        t = "The owner must explain decisions."
        self.assertIsNone(run(t, False)["duty_credit"])
        self.assertEqual(run(t, False)["parts"], [])
        self.assertIsNone(run("x" * 2050 + "\n" + t)["duty_credit"])
        with self.assertRaises(ValueError):
            score(t+"!", automatic=judge(t), source_sha256="x")
        original = run(t)
        replay = run(t)
        self.assertEqual(original, replay)
        self.assertNotEqual(original["extracted_text_sha256"], run(t+"!")["extracted_text_sha256"])

    def test_no_inheritance_across_heading(self):
        t = "The provider must:\n• keep records.\n\n## Recommendations\n• explain each decision."
        self.assertIsNone(run(t)["duty_credit"])
        self.assertEqual(read(t)["status"], "review")

    def test_numbered_scope_and_conditional_cross_reference(self):
        t = ("8.2.1 Inspectors shall explain decisions.3 “Definitions” follow.\n\n"
             "The complaints board may reconsider each decision.\n\n"
             "The only ground for doing so is fraud.")
        self.assertEqual(read(t)["evidence"][0]["exact_quote"], "8.2.1 Inspectors shall explain decisions.")
        self.assertTrue(read(t, "Q3", 1)["evidence"][0]["exact_quote"].endswith("fraud."))

    def test_protected_transfer_and_opposite_instruction(self):
        t = "Employees must not upload sensitive data to external applications."
        self.assertEqual(read(t, "Q1")["status"], "duty")
        self.assertEqual(read(t, "A.3")["status"], "duty")
        self.assertEqual(read("Personnel must not deactivate the system.", "A.3", 2)["status"], "negative")

    def test_unscored_is_distinct_from_zero(self):
        self.assertIsNone(run("Данные недоступны.")["duty_credit"])
        self.assertIsNone(run("A chair has four legs.")["duty_credit"])
        self.assertEqual(run("Administrators should explain the decision.")["duty_credit"], 0)

    def test_approval_and_actor_survive_parenthetical(self):
        p = read("Applicants must obtain oversight committee (OC) approval before deployment.", "A.3", 3)
        self.assertEqual(p["status"], "conditional")

    def test_entitlement_and_condition_are_not_mandatory_action(self):
        self.assertEqual(read("Applicants have the right to request reasons for a decision.", "A.1", 3)["status"], "power")
        self.assertEqual(read("A clerk may refuse to provide reasons for a decision.")["status"], "review")
        self.assertEqual(read("Our aim is to explain every decision.")["status"], "review")

    def test_powers_and_names_are_not_commands(self):
        t = ("The Court of Appeals shall have exclusive jurisdiction to review decisions of the board. "
             "The registrar may not contest that decision. "
             "The tribunal shall have power to reverse that decision.")
        self.assertEqual(read(t, "G.1", 2)["status"], "negative")
        self.assertEqual(read(t, "Q3", 1)["status"], "power")
        self.assertEqual(run(t)["duty_credit"], 0)
        self.assertEqual(read(t.replace(". The registrar", ".\n\nThe registrar"), "G.1", 2)["status"], "unresolved")

    def test_scope_phrase_preserves_actor(self):
        t = "Users should be notified and in such cases should have an opportunity to request an explanation."
        self.assertEqual(read(t, "A.1", 3)["status"], "guidance")

    def test_requirement_to_publish_is_not_a_duty_to_explain(self):
        t = "The panel shall publish its decisions online."
        self.assertIsNone(run(t)["duty_credit"])
