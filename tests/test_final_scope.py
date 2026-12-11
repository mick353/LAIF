"""Check the last semantic gate's linkage to source coordinates."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from scripts import laif_final_scope as final
from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative


class FinalScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "notice.txt"
        self.path.write_text("The clerk will forward complaints. The panel must refund charges it entered in error.",
                             encoding="utf-8")
        self.backend = Mock()

    def exercise(self, provides, rules_out, checked, *, alter=False):
        _, passage, source = reader.read_passage(self.path)
        original = operative.derive({"provides": provides, "rules_out": rules_out, "reason": "Initial claim."},
                                    passage, source)
        result = {"source": source, "reading": original, "usage": {},
                  "method": {"request_sha256": "first", "system_prompt_sha256": "first"}}
        if alter:
            original["witnesses"][0]["exact_quote"] = "must refund charges"
        with patch.object(operative, "read_answer", return_value=(checked, {})) as model:
            result = final.verify_final(result, self.path, "Q1.2", self.backend)
        if checked:
            prompt = model.call_args.args[1]["prompt"]
            self.assertNotIn("claimed_direction", prompt)
        return result

    def test_verifies_each_direction_and_drops_a_neighboring_effect(self):
        result = self.exercise([2], [1], {
            "clause_1": {"classification": "GRANTS", "observable_effect": "The panel must return erroneous charges."},
            "clause_2": {"classification": "OTHER", "observable_effect": "The clerk forwards complaints."},
        })
        self.assertEqual(result["reading"]["label"], "EXPLICIT")
        self.assertEqual([x["segment"] for x in result["reading"]["witnesses"]], [2])
        self.assertEqual(result["final_scope"]["initial_reading"]["label"], "MIXED")

    def test_material_words_must_come_from_the_exact_candidate(self):
        with self.assertRaisesRegex(ValueError, "differs from its quoted source"):
            self.exercise([1], [], {}, alter=True)

    def test_only_unsupported_claim_leaves_the_question_unresolved(self):
        result = self.exercise([1], [], {
            "clause_1": {"classification": "OTHER", "observable_effect": "Only forwards a complaint."},
        })
        self.assertEqual(result["reading"]["label"], "UNRESOLVED")
        self.assertFalse(result["reading"]["witnesses"])

    def test_missing_operation_stays_visible_as_a_review(self):
        result = self.exercise([1], [], {
            "clause_1": {"classification": "MISSING", "observable_effect": "The outcome is defined elsewhere."},
        })
        self.assertEqual(result["reading"]["label"], "REVIEW")
