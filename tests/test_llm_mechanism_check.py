import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as local
from scripts import laif_llm_mechanism_check as mechanism
from scripts import laif_llm_review as review
from tests.test_llm_session import LocalRuntime


FOUND = {"result": "FOUND", "subject": "the panel", "mechanism": "reopen an outcome",
         "conditions": "ordinary cases", "reason": "An operative provision.", "source_ids": [1]}
OPEN = {"result": "OPEN", "subject": "panel", "mechanism": "reopen decisions",
        "conditions": "unspecified", "reason": "The source leaves the power open.", "source_ids": []}


class MechanismCheck(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.document = self.root / "規則.txt"
        # The bracketed label is part of the original, never a citation ID.
        self.text = "[9] 委員会は決定を取り消すことができる。\n[2] تحفظ السجلات في غرفة أُخرى؟\n"
        self.document.write_text(self.text, encoding="utf-8")
        self.seen = []
        self.formats = []

    def review(self, *answers, method=mechanism.METHOD):
        runtime = LocalRuntime()
        queue = iter(answers)

        def request(port, endpoint, payload=None):
            if endpoint != "generate":
                return runtime(port, endpoint, payload)
            self.seen.append(json.loads(payload["prompt"]))
            self.formats.append(payload["format"])
            return {**runtime.response, "response": json.dumps(next(queue))}

        with patch.object(local, "request", side_effect=request):
            return review.review(self.document, self.root / "review", runtime.model, 11434, 0, ["Q3.0"],
                                 passage_bytes=2048, method=method)

    def test_source_marker_and_rtl_text_stay_separate_from_real_ids(self):
        result = self.review(FOUND, OPEN)
        self.assertEqual(self.seen[0]["source_passages"][0]["units"],
                         [{"source_id": 1, "text": self.text.splitlines()[0]},
                          {"source_id": 2, "text": self.text.splitlines()[1]}])
        self.assertNotIn("proposed_control", self.seen[1])
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        result_text = review.display(result)
        self.assertIn("\n" + self.text.splitlines()[0] + "\n", result_text)
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            self.assertEqual(review.review(self.document, self.root / "review", offline=True), result)

    def test_unrelated_limit_leaves_positive_finding_intact(self):
        negative = {**FOUND, "source_ids": [2], "mechanism": "archive records"}
        row, = self.review(FOUND, negative, {"result": "OTHER_CONTROL", "reason": "Different activity.",
                                            "source_ids": [2]})["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(len(row["evidence"]), 1)

    def test_confirmed_exception_preserves_both_directions(self):
        negative = {**FOUND, "source_ids": [2], "conditions": "trial period"}
        row, = self.review(FOUND, negative, {"result": "SAME_CONTROL", "reason": "Exception during the trial.",
                                            "source_ids": [2]})["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual([w["quote"] for w in row["evidence"]], self.text.splitlines())

    def test_unsettled_restriction_cannot_become_a_firm_finding(self):
        row, = self.review(OPEN, {**FOUND, "source_ids": [2]}, {"result": "UNCLEAR", "reason": "Actor unclear.",
                                                              "source_ids": [2]})["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)

    def test_bounded_model_request_allows_only_supplied_ids(self):
        self.review(FOUND, OPEN, method=mechanism.BOUNDED_METHOD)
        for shape in self.formats:
            self.assertEqual(shape["properties"]["source_ids"]["items"]["enum"], [1, 2])
        self.assertEqual(mechanism.bounded_ids(mechanism.FINDING, 0)["properties"]["source_ids"]["maxItems"], 0)
        self.assertNotIn("enum", mechanism.FINDING["properties"]["source_ids"]["items"])

    def test_terms_of_permission_cannot_supply_a_denial_in_the_bounded_method(self):
        restriction = {**FOUND, "source_ids": [2]}
        finding = {"result": "SAME_CONTROL", "operative_effect": "SETS_TERMS",
                   "reason": "This clause sets the terms of an available procedure.", "source_ids": [2]}
        row, = self.review(FOUND, restriction, finding, method=mechanism.BOUNDED_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(len(row["evidence"]), 1)

    def test_confirmed_denial_must_link_to_at_least_one_actual_restriction_unit(self):
        result = self.review(FOUND, {**FOUND, "source_ids": [2]},
                             {"result": "SAME_CONTROL", "reason": "Unlinked.", "source_ids": [1]})
        self.assertEqual(result["components"][0]["status"], "INCOMPLETE_READING")
