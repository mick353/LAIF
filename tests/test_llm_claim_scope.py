import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as local
from scripts import laif_llm_claim_scope as scope
from scripts import laif_llm_review as review
from tests.test_llm_session import LocalRuntime


def proposition(action, force, ids, *, condition="all requests"):
    return {"actor": "panel", "action": action, "object": "applications",
            "condition": condition, "force": force, "sources": ids}


def relation(index, kind, reason="Test assessment."):
    return {"index": index, "relation": kind, "reason": reason}


class ClaimScope(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.original = self.root / "source.txt"
        self.original.write_text("The panel may replace refused applications.\n"
                                 "The panel cannot reveal sealed records.\n"
                                 "For awards drawn by lot, the panel must leave the refusal intact.\n",
                                 encoding="utf-8")
        self.requests = []

    def exercise(self, claims, decisions, leads=(), *, method=scope.METHOD):
        runtime = LocalRuntime()
        replies = iter(({"propositions": claims}, {"assessments": decisions, "overlooked_sources": list(leads)}))

        def run(port, endpoint, payload=None):
            if endpoint != "generate":
                return runtime(port, endpoint, payload)
            self.requests.append(json.loads(payload["prompt"]))
            return {**runtime.response, "response": json.dumps(next(replies))}

        with patch.object(local, "request", side_effect=run):
            return review.review(self.original, self.root / "review", runtime.model, 11434, 0,
                                 ["Q3.0"], passage_bytes=1024, method=method)

    def test_other_restriction_does_not_negate_supported_control(self):
        out = self.exercise([proposition("replace refusals", "POWER", [1]),
                             proposition("reveal records", "PROHIBITION", [2])],
                            [relation(1, "ESTABLISHES"), relation(2, "DIFFERENT_CONTROL")])
        row, = out["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual([x["line"] for x in row["evidence"]], [1])
        self.assertEqual(row["relation_checks"][1]["evidence"][0]["line"], 2)
        self.assertIn("For awards drawn", self.requests[1]["source_passages"][0]["text"])
        self.assertEqual(self.requests[1]["candidate_propositions"][0]["sources"], [1])
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            self.assertEqual(review.review(self.original, self.root / "review", offline=True), out)

    def test_exception_on_same_action_and_object_counts_in_both_directions(self):
        out = self.exercise([proposition("replace refusals", "POWER", [1]),
                             proposition("leave refusals intact", "DUTY", [3], condition="awards drawn by lot")],
                            [relation(1, "ESTABLISHES"), relation(2, "WITHHOLDS")])
        row, = out["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual([(w["line"], w["direction"]) for w in row["evidence"]], [(1, "EXPLICIT"), (3, "CONTRARY")])
        self.assertIn("awards drawn by lot", review.display(out))

    def test_overlooked_material_provision_withholds_a_firm_finding(self):
        out = self.exercise([proposition("replace refusals", "POWER", [1])], [relation(1, "ESTABLISHES")], [3])
        row, = out["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["overlooked"][0]["line"], 3)

    def test_review_runs_even_when_no_proposition_was_extracted(self):
        row, = self.exercise([], [], [1])["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")

    def test_missing_text_in_a_pdf_withholds_even_a_source_supported_reading(self):
        text = self.original.read_text(encoding="utf-8")
        _, manifest = review.source(self.original)
        manifest["units"] = [{"start": None, "end": None, "location": "Page 2"}]
        self.original = self.original.with_suffix(".pdf")
        with (patch.object(review, "source", return_value=(text, manifest)),
              patch("scripts.laif_llm_session.unread_pages", return_value=["Page 2"])):
            out = self.exercise([proposition("replace refusals", "POWER", [1])], [relation(1, "ESTABLISHES")])
        row, = out["components"]
        self.assertEqual(row["status"], "SOURCE_INCOMPLETE")
        self.assertEqual(out["status"], "INCOMPLETE_READING")
        self.assertNotIn("provisional_label", row)
        self.assertNotIn("evidence", row)

    def test_source_force_correction_preserves_claim_and_recovered_evidence(self):
        claim = proposition("replace refusals", "PROHIBITION", [1])
        verdict = {**relation(1, "ESTABLISHES"), "source_force": "POWER"}
        row, = self.exercise([claim], [verdict], method=scope.FORCE_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(row["propositions"][0]["force"], "PROHIBITION")
        self.assertEqual(row["relation_checks"][0]["source_force"], "POWER")
        self.assertTrue(row["relation_checks"][0]["force_corrected"])
        with self.assertRaises(ValueError):
            scope.classify({"assessments": [relation(1, "ESTABLISHES")], "overlooked_sources": []},
                           [claim], 1, correct_force=True)

    def test_source_only_check_hides_proposed_force_action_and_actor(self):
        initial = proposition("misread demolition", "PROHIBITION", [1, 3])
        verdict = {**relation(1, "BOTH_DIRECTIONS"), "support_sources": [1], "withholding_sources": [3]}
        row, = self.exercise([initial], [verdict], method=scope.SOURCE_ONLY_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertNotIn("candidate_propositions", self.requests[-1])
        self.assertEqual(self.requests[-1]["source_groups"], [{"index": 1, "sources": [1, 3]}])
        self.assertNotIn("misread demolition", json.dumps(self.requests[-1]))
        self.assertEqual([(e["source_id"], e["direction"]) for e in row["evidence"]],
                         [(1, "EXPLICIT"), (3, "CONTRARY")])
        with self.assertRaises(ValueError):
            scope.classify({"assessments": [{**verdict, "withholding_sources": [2]}], "overlooked_sources": []},
                           [initial], 3, source_only=True)

    def test_review_must_cover_each_candidate_and_resolve_each_source_id(self):
        claim = proposition("revise", "POWER", [1, 3])
        for bad in ([1, 1], [True], [4]):
            with self.assertRaises(ValueError):
                scope.proposals({"propositions": [{**claim, "sources": bad}]}, 3)
        with self.assertRaises(ValueError):
            scope.classify({"assessments": [], "overlooked_sources": []}, [claim], 3)
        with self.assertRaises(ValueError):
            scope.classify({"assessments": [relation(1, "CONTEXT"), relation(1, "ESTABLISHES")],
                            "overlooked_sources": []}, [claim, claim], 3)
