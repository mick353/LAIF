import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as local
from scripts import laif_llm_linked_evidence as linked
from scripts import laif_llm_review as review
from scripts.laif_llm_session import RequestCapacityFailure
from scripts.laif_prepare_reading_source import render
from tests.test_llm_session import LocalRuntime


POSITIVE = {"status": "LINKED", "reason": "Unauthorized disclosure activates removal.",
            "protection": [1], "failure": [2], "operation": [2], "link": [2]}
NEGATIVE = {"status": "LINKED", "reason": "This group has no removal route after the same disclosure.",
            "protection": [1], "failure": [3], "operation": [3], "link": [3]}
OPEN = {"status": "MISSING", "reason": "No remedy in the supplied scope.",
        "protection": [1], "failure": [], "operation": [], "link": []}
ACTION = {"effect": "SPECIFIC_REDRESS", "source_ids": [2]}


class LinkedEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.doc = self.folder / "reglas.txt"
        self.text = ("El operador guarda en reserva la lista de nombres.\n"
                     "Si se revela un nombre, el titular puede exigir su retiro.\n"
                     "Tras esa divulgación, el visitante no tiene derecho a exigir el retiro.\n")
        self.doc.write_text(self.text, encoding="utf-8")
        self.requests = []

    def run_local(self, *answers, component="Q1.2", method=linked.METHOD):
        runtime = LocalRuntime()
        replies = iter(answers)

        def respond(port, endpoint, payload=None):
            if endpoint != "generate":
                return runtime(port, endpoint, payload)
            self.requests.append(payload)
            return {**runtime.response, "response": json.dumps(next(replies))}

        with patch.object(local, "request", side_effect=respond):
            return review.review(self.doc, self.folder / "records", runtime.model, 11434, 0, [component],
                                 passage_bytes=1024, method=method)

    def test_recovery_and_denial_cite_their_separate_linked_provisions(self):
        result = self.run_local(POSITIVE, NEGATIVE)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual([q["line"] for q in row["support"]["source_roles"]["operation"]], [2])
        self.assertEqual([q["line"] for q in row["restriction"]["source_roles"]["operation"]], [3])
        for q in row["evidence"]:
            self.assertEqual(self.text[q["start"]:q["end"]], q["quote"])
        data = json.loads(self.requests[1]["prompt"])
        self.assertNotIn("proposed_control", data)
        self.assertEqual(self.requests[1]["format"]["properties"]["operation"]["items"]["enum"], [1, 2, 3])
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_unlinked_protection_and_separate_correction_stay_open(self):
        proposed = {**POSITIVE, "status": "SEPARATE", "link": []}
        result = self.run_local(proposed, OPEN)
        row, = result["components"]
        self.assertEqual(row["status"], "UNRESOLVED")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["support"]["source_roles"]["operation"][0]["direction"], "REVIEW")
        output = review.display(result)
        self.assertIn("Support proposal", output)
        self.assertIn("no cited passage", output)

    def test_a_valid_quote_cannot_replace_a_missing_part_or_link(self):
        shape = linked.answer_shape(["protection", "failure", "operation"], 3)
        for field in ("protection", "failure", "operation", "link"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "every part"):
                linked.validate({**POSITIVE, field: []}, shape, ["protection", "failure", "operation"], 3)
        with self.assertRaisesRegex(ValueError, "does not identify"):
            linked.validate({**POSITIVE, "link": [200]}, shape, ["protection", "failure", "operation"], 3)

    def test_independent_check_withholds_a_wrong_connection(self):
        rejected = {"object": "SAME", "connection": "NO_MATCH", "force": "OPERATIVE",
                    "reason": "The provisions concern two unrelated failures.", "source_ids": [3]}
        row, = self.run_local(POSITIVE, OPEN, {"support": rejected}, method=linked.VERIFY_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["proof_verification"]["support"]["evidence"][0]["line"], 3)
        data = json.loads(self.requests[-1]["prompt"])
        self.assertNotIn(POSITIVE["reason"], self.requests[-1]["prompt"])
        self.assertIn("required_parts", data["candidate_chains"]["support"])

    def test_rejected_unrelated_denial_does_not_erase_confirmed_positive(self):
        accepted = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "The same failure activates removal.", "source_ids": [2]}
        unrelated = {**accepted, "object": "DIFFERENT", "source_ids": [3]}
        result = self.run_local(POSITIVE, NEGATIVE, {"support": accepted, "restriction": unrelated},
                                method=linked.VERIFY_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")

    def test_calibration_threshold_requires_distinct_original_fragments(self):
        self.text = "The score records calibration error.\nWhen the error exceeds tolerance, remove the score and recalibrate.\n"
        self.doc.write_text(self.text, encoding="utf-8")
        proposed = {"status": "LINKED", "reason": "The condition activates the response.",
                    "calibration": [1], "trigger": [2], "operation": [2], "link": [2]}
        open_case = {**proposed, "status": "MISSING", "operation": [], "link": []}
        reviewed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "Review is linked to tolerance.", "source_ids": [2]}
        final = {"status": "APPLIES", "reason": "The stated response occurs above tolerance.",
                 "trigger": {"source_id": 2, "text": "When the error exceeds tolerance"},
                 "response": {"source_id": 2, "text": "remove the score and recalibrate"}}
        result = self.run_local(proposed, open_case, {"support": reviewed}, {"support": final},
                                component="A.4.2", method=linked.TRIGGER_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        trigger = row["calibration_gate"]["support"]["trigger"]
        self.assertEqual(self.text[trigger["start"]:trigger["end"]], trigger["quote"])
        with patch.object(local, "request", side_effect=AssertionError("Replay should remain offline")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_calibration_gate_withholds_a_chain_without_an_activated_response(self):
        proposed = {"status": "LINKED", "reason": "Candidate noticed a comparison.",
                    "calibration": [1], "trigger": [1], "operation": [2], "link": [2]}
        open_case = {**proposed, "status": "MISSING", "operation": [], "link": []}
        reviewed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "Proposed link stands.", "source_ids": [2]}
        missing = {"status": "MISSING", "reason": "There is no stated response to this trigger.",
                   "trigger": {"source_id": 0, "text": ""}, "response": {"source_id": 0, "text": ""}}
        row, = self.run_local(proposed, open_case, {"support": reviewed}, {"support": missing},
                              component="A.4.2", method=linked.TRIGGER_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)

    def test_indexed_trigger_quotes_source_without_asking_model_to_copy_it(self):
        proposed = {"status": "LINKED", "reason": "A trigger activates recalibration.",
                    "calibration": [1], "trigger": [2], "operation": [2], "link": [2]}
        open_case = {**proposed, "status": "MISSING", "operation": [], "link": []}
        reviewed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "Review is linked to tolerance.", "source_ids": [2]}
        selected = {"status": "APPLIES", "reason": "The second clause supplies both parts.",
                    "trigger_id": 2, "response_id": 2, "relationship": "ONE_CLAUSE"}
        row, = self.run_local(proposed, open_case, {"support": reviewed}, {"support": selected},
                              component="A.4.2", method=linked.INDEXED_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        check = row["calibration_gate"]["support"]
        self.assertEqual(check["response"]["quote"], self.text.splitlines()[1])
        self.assertEqual(check["trigger"]["quote"], self.text.splitlines()[1])
        invalid = {**selected, "relationship": "LINKED_CLAUSES"}
        with self.assertRaisesRegex(ValueError, "linkage"):
            linked.bind_indexed_trigger(invalid, self.text, [], [], None)

    def test_completion_rechecks_an_unsupported_waiver_then_leaves_question_open(self):
        positive = {"status": "MISSING", "reason": "Procedure and permanent effect are specified.",
                    "irreversible_action": [1], "justification": [], "operation": [2], "link": []}
        partial = {"status": "LINKED", "reason": "The model has proposed a waiver.",
                   "irreversible_action": [1], "operation": [], "link": []}
        rechecked = {**partial, "status": "MISSING", "reason": "The source leaves a waiver open."}
        result = self.run_local(positive, partial, rechecked, component="Q3.2", method=linked.COMPLETE_METHOD)
        row, = result["components"]
        self.assertEqual(row["status"], "UNRESOLVED")
        self.assertEqual(row["restriction"]["recheck"]["first_attempt_missing_roles"], ["operation", "link"])
        self.assertNotIn("provisional_label", row)
        with patch.object(local, "request", side_effect=AssertionError("Unexpected network during replay")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_express_waiver_does_not_require_separate_positive_justification(self):
        positive = {"status": "MISSING", "reason": "No required reasons.", "irreversible_action": [1],
                    "justification": [], "operation": [2], "link": []}
        negative = {"status": "LINKED", "reason": "The same irreversible act expressly needs no approval.",
                    "irreversible_action": [1], "operation": [3], "link": [3]}
        checked = {"restriction": {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                                   "reason": "This is an express approval waiver.", "source_ids": [3]}}
        row, = self.run_local(positive, negative, checked, component="Q3.2",
                              method=linked.COMPLETE_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "CONTRARY")
        self.assertNotIn("justification", row["restriction"]["source_roles"])

    def test_repeated_partial_opposition_does_not_silently_publish_support(self):
        partial = {**NEGATIVE, "operation": [], "link": []}
        checked = {"support": {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                               "reason": "The positive part is linked.", "source_ids": [2]}}
        row, = self.run_local(POSITIVE, partial, partial, checked,
                              method=linked.COMPLETE_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertEqual(row["support"]["result"], "LINKED")
        self.assertIn("operation", row["restriction"]["missing_roles"])
        self.assertNotIn("provisional_label", row)

    def test_remedy_route_keeps_eligibility_and_verifies_the_requested_outcome(self):
        support = {**POSITIVE, "reason": "Eligible people may apply for removal; award depends on review."}
        checked = {"support": {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                               "reason": "The same failure permits requesting removal.", "source_ids": [2]}}
        row, = self.run_local(support, OPEN, checked, method=linked.ROUTES_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        payload = json.loads(self.requests[0]["prompt"])
        self.assertIn("without guaranteeing success", payload["required_source_parts"]["operation"])
        self.assertIn("eligibility", payload["scope_check"])
        negative_request = json.loads(self.requests[1]["prompt"])
        self.assertIn("through an authorized party", negative_request["required_source_parts"]["operation"])

    def test_remedy_scope_shows_exact_deadline_and_rechecks_the_excluded_group(self):
        confirmed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                     "reason": "The source ties the same failure to the remedy.", "source_ids": [2]}
        exclusions = {"eligible_people": [1], "claim_conditions": [], "deadlines": [], "excluded_cases": [3],
                      "more_for_review": False}
        verified_restriction = {**confirmed, "source_ids": [3]}
        result = self.run_local(POSITIVE, OPEN, {"support": confirmed}, exclusions,
                                NEGATIVE, {"restriction": verified_restriction}, method=linked.QUALIFIED_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual(row["remedy_qualifications"]["source_roles"]["excluded_cases"][0]["line"], 3)
        focus = json.loads(self.requests[4]["prompt"])
        self.assertEqual(focus["possible_exclusion_source_ids"], [3])
        self.assertIn("Exclusion evidence check", review.display(result))
        with patch.object(local, "request", side_effect=AssertionError("Network used during replay")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_remedy_scope_retains_deadline_words_without_converting_them(self):
        self.text += "El plazo es de 30 días hábiles.\n"
        self.doc.write_text(self.text, encoding="utf-8")
        confirmed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                     "reason": "The relevant remedy is available.", "source_ids": [2]}
        selected = {"eligible_people": [], "claim_conditions": [], "deadlines": [4], "excluded_cases": [],
                    "more_for_review": False}
        row, = self.run_local(POSITIVE, OPEN, {"support": confirmed}, selected,
                              method=linked.QUALIFIED_METHOD)["components"]
        deadline, = row["remedy_qualifications"]["source_roles"]["deadlines"]
        self.assertEqual(deadline["quote"], "El plazo es de 30 días hábiles.")

    def test_unresolved_operating_exclusion_withholds_a_one_sided_remedy_in_scoped_mode(self):
        verified = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "The remedy is available for the eligible class.", "source_ids": [2]}
        scope = {"eligible_people": [1], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        partial = {**OPEN, "operation": [3], "reason": "A possible exclusion lacks a complete opposing chain."}
        result = self.run_local(POSITIVE, OPEN, {"support": verified}, scope, partial, method=linked.SCOPED_METHOD)
        row, = result["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["unresolved_exclusion_source_ids"], [3])
        self.assertIn("Candidate exclusion", review.display(result))

    def test_unrelated_exclusion_does_not_withhold_a_supported_remedy(self):
        verified = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "The remedy is available for the eligible class.", "source_ids": [2]}
        scope = {"eligible_people": [1], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        row, = self.run_local(POSITIVE, OPEN, {"support": verified}, scope, OPEN,
                              method=linked.SCOPED_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertNotIn("unresolved_exclusion_source_ids", row)

    def test_scoped_remedy_display_uses_original_terms_when_model_prose_disagrees(self):
        original_deadline = "El plazo es de 30 días hábiles."
        self.doc.write_text(self.text + original_deadline + "\n", encoding="utf-8")
        misleading = "Every visitor must claim within 30 calendar days."
        verified = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": misleading, "source_ids": [2]}
        scope = {"eligible_people": [1], "claim_conditions": [], "deadlines": [4],
                 "excluded_cases": [3], "more_for_review": False}
        partial = {**OPEN, "operation": [3], "reason": misleading}
        result = self.run_local({**POSITIVE, "reason": misleading}, {**OPEN, "reason": misleading},
                                {"support": verified}, scope, partial, method=linked.SCOPED_METHOD)
        display = review.display(result)
        self.assertIn(original_deadline, display)
        self.assertIn("A possible restriction remains for source review.", display)
        self.assertNotIn(misleading, display)
        self.assertEqual(result["components"][0]["support"]["reason"], misleading)

    def test_other_components_use_the_existing_bounded_check(self):
        opened = {"result": "OPEN", "subject": "panel", "mechanism": "decision reversal", "conditions": "unspecified",
                  "reason": "No reversal authority.", "source_ids": []}
        row, = self.run_local(opened, opened, component="Q3.0")["components"]
        self.assertEqual(row["status"], "UNRESOLVED")
        self.assertNotIn("linked_evidence_parts", row)
        self.assertEqual(self.requests[0]["format"]["properties"]["source_ids"]["items"]["enum"], [1, 2, 3])

    def test_reconciled_exclusion_inherits_failure_from_the_original_rule(self):
        self.text = ("El operador garantiza la privacidad de los nombres.\n"
                     "Si hay una divulgación, los afectados pueden exigir la retirada.\n"
                     "La retirada no está disponible para los titulares de visados de tránsito.\n")
        self.doc.write_text(self.text, encoding="utf-8")
        support = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Remedy follows the failure.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        comparison = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [2]}
        effect = {"effect": "REDRESS_WITHHELD", "source_ids": [3]}
        result = self.run_local(POSITIVE, OPEN, {"support": support}, scope, comparison, comparison, effect, ACTION,
                                method=linked.RECONCILED_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual([item["source_id"] for item in row["evidence"] if item["direction"] == "CONTRARY"], [3])
        self.assertIn("express exclusion removes redress", review.display(result))
        self.assertNotIn("Remedy follows the failure.", self.requests[-1]["prompt"])
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_reconciled_exclusion_disagreement_is_retained_for_review(self):
        support = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Remedy follows the failure.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        first = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [2]}
        second = {**first, "relation": "TERMS_ONLY"}
        row, = self.run_local(POSITIVE, OPEN, {"support": support}, scope, first, second,
                              method=linked.RECONCILED_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["remedy_exclusion_comparison"]["verification"]["relation"], "TERMS_ONLY")

    def test_explicit_remedy_survives_an_exclusion_outside_its_scope(self):
        support = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Remedy follows the failure.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        outside = {"relation": "OUTSIDE_SCOPE", "restriction_ids": [3], "relationship_ids": [1]}
        row, = self.run_local(POSITIVE, OPEN, {"support": support}, scope, outside, outside, ACTION,
                              method=linked.RECONCILED_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(row["remedy_exclusion_comparison"]["verification"]["relation"], "OUTSIDE_SCOPE")

    def test_remedy_exclusion_cannot_be_dismissed_without_a_citation_to_the_original_rule(self):
        support = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Remedy follows the failure.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        ungrounded = {"relation": "OUTSIDE_SCOPE", "restriction_ids": [3], "relationship_ids": [3]}
        row, = self.run_local(POSITIVE, OPEN, {"support": support}, scope, ungrounded, ungrounded,
                              method=linked.RECONCILED_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertEqual(row["remedy_exclusion_comparison"]["recovery"], ungrounded)

    def test_remedy_denial_requires_a_direct_effect_on_redress(self):
        self.doc.write_text(self.text.replace("Tras esa divulgación, el visitante no tiene derecho a exigir el retiro.",
                                               "El operador no es responsable de una divulgación en el extranjero."),
                            encoding="utf-8")
        support = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Remedy follows the failure.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [3], "more_for_review": False}
        comparison = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [2]}
        effect = {"effect": "OTHER_EFFECT", "source_ids": [3]}
        result = self.run_local(POSITIVE, OPEN, {"support": support}, scope, comparison, comparison, effect, ACTION,
                                method=linked.RECONCILED_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(row["remedy_exclusion_comparison"]["relation"], "OTHER_EFFECT")
        asked = json.loads(self.requests[-2]["prompt"])
        self.assertEqual([item["source_id"] for item in asked["source_passages"][0]["units"]], [3])
        self.assertNotIn("remedy_chain", asked)

    def test_a_reconciled_remedy_cannot_sign_a_bare_complaint_procedure(self):
        self.doc.write_text(self.text.replace("el titular puede exigir su retiro", "se puede presentar una queja"),
                            encoding="utf-8")
        confirmed = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                     "reason": "The complaint is available.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        action = {"effect": "OTHER_EFFECT", "source_ids": [2]}
        result = self.run_local(POSITIVE, OPEN, {"support": confirmed}, scope, action,
                                method=linked.RECONCILED_METHOD)
        row, = result["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertIn("Check what corrective outcome", review.display(result))

    def test_indexed_remedy_keeps_an_exclusion_missed_by_qualification(self):
        self.doc.write_text(self.text.replace("El operador guarda en reserva la lista de nombres.",
                                               "El operador guarda los nombres y debe retirarlos si se divulgan."),
                            encoding="utf-8")
        mapped = {"outcomes": [2], "exclusions": [3], "scope": [1], "overflow": False}
        checked = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Same protection and corrective route.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        comparison = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [1]}
        effect = {"effect": "REDRESS_WITHHELD", "source_ids": [3]}
        result = self.run_local(OPEN, OPEN, mapped, {**POSITIVE, "link": [1]}, OPEN, {"support": checked}, scope,
                                comparison, comparison, effect, ACTION, method=linked.RECOVERY_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual([q["source_id"] for q in row["evidence"] if q["direction"] == "CONTRARY"], [3])
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            self.assertEqual(review.review(self.doc, self.folder / "records", offline=True), result)

    def test_indexed_remedy_resolves_disputed_negative_lane_without_discarding_verified_support(self):
        for actual_effect in ("ENTITLEMENT_EXCLUDED", "OTHER_EFFECT"):
            with self.subTest(actual_effect=actual_effect):
                self.setUp()
                indexed = {"outcomes": [2], "exclusions": [], "scope": [1], "overflow": False}
                verified = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                            "reason": "The source allows removal.", "source_ids": [2]}
                disputed = {"object": "SAME", "connection": "NO_MATCH", "force": "UNKNOWN",
                            "reason": "The negative proposal has no independently stated trigger.", "source_ids": [3]}
                scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                         "excluded_cases": [], "more_for_review": False}
                comparison = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [2]}
                effect = {"effect": actual_effect, "source_ids": [3]}
                support_check = (ACTION,) if actual_effect == "ENTITLEMENT_EXCLUDED" else (effect, {"source_ids": [3]})
                row, = self.run_local(OPEN, OPEN, indexed, POSITIVE, NEGATIVE,
                                      {"support": verified, "restriction": disputed}, scope,
                                      comparison, comparison, effect, *support_check,
                                      method=linked.RECOVERY_METHOD)["components"]
                self.assertEqual(row["proof_verification"]["restriction"]["force"], "UNKNOWN")
                self.assertEqual(row.get("provisional_label"),
                                 "MIXED" if actual_effect == "ENTITLEMENT_EXCLUDED" else None)
                if actual_effect == "ENTITLEMENT_EXCLUDED":
                    self.assertEqual([q["source_id"] for q in row["evidence"] if q["direction"] == "CONTRARY"], [3])
                else:
                    self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")

    def test_targeted_source_pass_rechecks_a_previously_missed_exclusion(self):
        self.doc.write_text("El operador protege los nombres.\n"
                            "Si se divulga un nombre, el titular puede exigir su retiro.\n"
                            "El operador no causó toda divulgación.\n"
                            "El operador está exento de retirarlo si la publicación fue autorizada.\n",
                            encoding="utf-8")
        mapped = {"outcomes": [2], "exclusions": [3], "scope": [1], "overflow": False}
        verified = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                    "reason": "Removal follows the event.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        unclear = {"relation": "UNCLEAR", "restriction_ids": [3], "relationship_ids": [2]}
        denial = {"relation": "DENIAL", "restriction_ids": [4], "relationship_ids": [2]}
        effect = {"effect": "ENTITLEMENT_EXCLUDED", "source_ids": [4]}
        row, = self.run_local(OPEN, OPEN, mapped, POSITIVE, OPEN, {"support": verified}, scope, unclear, unclear,
                              {"source_ids": [4]}, POSITIVE, OPEN, {"support": verified}, scope,
                              denial, denial, effect, ACTION, method=linked.RECOVERY_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual(row["initial_indexed_remedy_reading"]["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertEqual([item["line"] for item in row["evidence"] if item["direction"] == "CONTRARY"], [4])

    def test_indexed_remedy_looks_past_an_unsupported_complaint(self):
        self.doc.write_text("Los datos se mantienen bajo reserva.\n"
                            "Si se divulgan, la persona puede presentar una queja.\n"
                            "Tras la divulgación, la persona puede exigir la retirada.\n",
                            encoding="utf-8")
        mapped = {"outcomes": [3], "exclusions": [], "scope": [1], "overflow": False}
        complaint = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                     "reason": "The complaint procedure addresses the disclosure.", "source_ids": [2]}
        checked = {**complaint, "reason": "The source provides a corrective outcome.", "source_ids": [3]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        substitute = {**POSITIVE, "failure": [3], "operation": [3], "link": [3]}
        result = self.run_local(OPEN, OPEN, mapped, POSITIVE, OPEN, {"support": complaint}, scope,
                                {"effect": "OTHER_EFFECT", "source_ids": [2]}, substitute, OPEN,
                                {"support": checked}, scope, {"effect": "SPECIFIC_REDRESS", "source_ids": [3]},
                                method=linked.RECOVERY_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertEqual(row["remedy_alternative"]["status"], "RECOVERED")
        self.assertEqual([q["source_id"] for q in row["remedy_action_check"]["evidence"]], [3])

    def test_essential_index_overflow_withholds_a_firm_remedy(self):
        mapped = {"outcomes": [2], "exclusions": [], "scope": [1], "overflow": True}
        checked = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "The outcome is explicit.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        row, = self.run_local(OPEN, OPEN, mapped, POSITIVE, OPEN, {"support": checked}, scope, ACTION,
                              method=linked.RECOVERY_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)

    def test_index_pass_preserves_a_completed_short_reading(self):
        checked = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "The original clause allows removal.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        row, = self.run_local(POSITIVE, OPEN, {"support": checked}, scope, ACTION,
                              method=linked.RECOVERY_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "EXPLICIT")
        self.assertNotIn("remedy_index", row)

    def test_recovered_exclusion_can_remove_the_entitlement_without_forbidding_relief(self):
        self.doc.write_text(self.text.replace("Tras esa divulgación, el visitante no tiene derecho a exigir el retiro.",
                                               "Si el visitante pidió divulgar el nombre, el operador no está "
                                               "obligado a retirarlo."), encoding="utf-8")
        mapped = {"outcomes": [2], "exclusions": [3], "scope": [1], "overflow": False}
        checked = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "The original rule requires removal on request.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        comparison = {"relation": "DENIAL", "restriction_ids": [3], "relationship_ids": [2]}
        effect = {"effect": "ENTITLEMENT_EXCLUDED", "source_ids": [3]}
        result = self.run_local(OPEN, OPEN, mapped, POSITIVE, OPEN, {"support": checked}, scope,
                                comparison, comparison, effect, ACTION, method=linked.RECOVERY_METHOD)
        row, = result["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertIn("removes the entitlement to this remedy", review.display(result))

    def test_recovered_denial_keeps_the_list_introduction_for_its_exact_item(self):
        self.doc.write_text("El operador protege los nombres.\n"
                            "Si se divulga un nombre, el titular puede exigir su retiro.\n"
                            "El retiro no se ofrece en estos casos:\n"
                            "El titular autorizó la publicación oficial.\n", encoding="utf-8")
        checked = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "The protected name was disclosed.", "source_ids": [2]}
        scope = {"eligible_people": [], "claim_conditions": [], "deadlines": [],
                 "excluded_cases": [], "more_for_review": False}
        mapped = {"outcomes": [2], "exclusions": [3, 4], "scope": [1], "overflow": False}
        proposal = {"relation": "DENIAL", "restriction_ids": [3, 4], "relationship_ids": [2]}
        verification = {**proposal, "restriction_ids": [4]}
        ambiguous = {"effect": "OTHER_EFFECT", "source_ids": [3, 4]}
        effect = {"effect": "REDRESS_WITHHELD", "source_ids": [3, 4]}
        match = {"relation": "SAME", "positive_ids": [2], "negative_ids": [3, 4]}
        row, = self.run_local(OPEN, OPEN, mapped, POSITIVE, OPEN, {"support": checked}, scope,
                              proposal, verification, ambiguous, effect, match, ACTION,
                              method=linked.RECOVERY_METHOD)["components"]
        self.assertEqual(row["provisional_label"], "MIXED")
        comparison = row["remedy_exclusion_comparison"]
        self.assertEqual(comparison["other_effect_check"], ambiguous)
        self.assertEqual(comparison["direct_effect"], effect)
        prompted = json.loads(self.requests[-3]["prompt"])
        self.assertEqual([unit["source_id"] for unit in prompted["source_passages"][0]["units"]], [3, 4])
        self.assertEqual(len(prompted["original_remedy_clauses"]), 1)
        self.assertEqual(comparison["benefit_match"], match)

    def test_empty_general_index_can_still_give_an_exact_channel_limit_for_review(self):
        mapped = {"outcomes": [], "exclusions": [], "scope": [], "overflow": False}
        result = self.run_local(OPEN, OPEN, mapped, {"source_ids": [3]}, method=linked.RECOVERY_METHOD)
        row, = result["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        witness, = row["remedy_channel_leads"]
        self.assertEqual(witness["quote"], self.text.splitlines()[2])
        self.assertIn("Check this channel's power to provide relief", review.display(result))

    def test_unbound_check_is_preserved_without_stopping_the_remaining_review(self):
        unbound = {"object": "SAME", "connection": "MATCH", "force": "OPERATIVE",
                   "reason": "Removal is available.", "source_ids": [3]}
        mapped = {"outcomes": [], "exclusions": [], "scope": [], "overflow": False}
        row, = self.run_local(POSITIVE, OPEN, {"support": unbound}, mapped, {"source_ids": []},
                              method=linked.RECOVERY_METHOD)["components"]
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertEqual(row["proof_verification"]["support"]["connection"], "UNKNOWN")
        self.assertNotIn("provisional_label", row)

    def test_disputed_early_mixed_reading_does_not_keep_a_firm_headline(self):
        class RecoverySession:
            plan = {"method": linked.RECOVERY_METHOD}

        def early(*args):
            args[-1].update(status="PROVISIONAL_SCOPE_READING", provisional_label="MIXED", evidence=[{}])

        def recovered(*args):
            args[-1].update(status="EVIDENCE_NEEDS_REVIEW")

        row = {"component": "Q1.2", "question": "Is there a remedy?", "blocks_examined_for_evidence": 0}
        with patch.object(review, "initial_component_reading", side_effect=early), \
                patch.object(review, "read_indexed_remedy", side_effect=recovered):
            review.read_component(RecoverySession(), "Q1.2", self.text, {}, [(0, 3)], 1024, row)
        self.assertEqual(row["status"], "EVIDENCE_NEEDS_REVIEW")
        self.assertNotIn("provisional_label", row)
        self.assertNotIn("evidence", row)

    def test_effect_check_keeps_other_statements_on_the_same_original_line(self):
        text = "General policy.\nPayment may be withheld. The opt-out depends on a written request.\nOther rule."
        numbered = linked.units(text, [(0, len(text))], multilingual=True)
        self.assertEqual(linked.complete_cited_lines(text, numbered, [2]), [2, 3])
        self.assertEqual(linked.complete_cited_lines(text, numbered, [4]), [4])

    def test_oversized_indexed_view_retries_with_the_same_anchors_in_compact_context(self):
        row = {"remedy_index": {"overflow": False}}
        indexed = {"outcomes": [2], "exclusions": [3], "scope": [1]}
        narrower = {"outcomes": [1], "exclusions": [2], "scope": []}

        def adjudicate(*args, **kwargs):
            if kwargs["stage_suffix"] == "-indexed-v2":
                raise RequestCapacityFailure("numbered units exceed the input budget")
            self.assertEqual(kwargs["index"], narrower)
            args[-1].update(status="PROVISIONAL_SCOPE_READING", provisional_label="MIXED",
                            support={"result": "LINKED", "source_roles": {"operation": []}})

        with patch.object(review.remedy_index, "index", return_value=([(0, 6)], indexed)), \
                patch.object(review.remedy_index, "tighter_view", return_value=([(2, 6)], narrower)), \
                patch.object(linked, "adjudicate", side_effect=adjudicate):
            review.read_indexed_remedy(None, "Q1.2", self.text, {}, 1024, row)
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual(row["decision_spans"], [(2, 6)])
        self.assertEqual(row["oversized_remedy_view"]["spans"], [(0, 6)])

    def test_dense_initial_request_can_fall_back_to_the_smaller_source_index(self):
        class RecoverySession:
            plan = {"method": linked.RECOVERY_METHOD}

        def recovered(*args):
            args[-1].update(status="PROVISIONAL_SCOPE_READING", provisional_label="MIXED")

        row = {"component": "Q1.2", "question": "Is there a remedy?", "blocks_examined_for_evidence": 0}
        with patch.object(review, "initial_component_reading", side_effect=RequestCapacityFailure("input budget")), \
                patch.object(review, "read_indexed_remedy", side_effect=recovered):
            review.read_component(RecoverySession(), "Q1.2", self.text, {}, [(0, 3)], 1024, row)
        self.assertEqual(row["provisional_label"], "MIXED")
        self.assertEqual(row["initial_remedy_reading"]["error"], "input budget")

    def test_offline_report_export_binds_the_exact_review_and_extraction(self):
        original = self.run_local(POSITIVE, NEGATIVE)
        folder = self.folder / "records"
        destination = self.folder / "output"
        with patch.object(local, "request", side_effect=AssertionError("Network used in replay")):
            saved = review.review(self.doc, folder, offline=True, report_dir=destination)
            with self.assertRaisesRegex(ValueError, "new report directory"):
                review.review(self.doc, folder, offline=True, report_dir=destination)
            with self.assertRaisesRegex(ValueError, "separate from the saved model records"):
                review.review(self.doc, folder, offline=True, report_dir=folder / "unsafe")
        self.assertEqual(original, saved)
        self.assertEqual((destination / "reading.json").read_bytes(), render(saved))
        self.assertEqual((destination / "reading.txt").read_bytes(), review.display(saved).encode("utf-8"))
        self.assertEqual((destination / "source.txt").read_bytes(), review.source(self.doc)[0].encode("utf-8"))
        receipt = json.loads((destination / "export.json").read_bytes())
        for name, digest in receipt["files"].items():
            self.assertEqual(hashlib.sha256((destination / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(receipt["files"]["source.txt"], saved["extracted_sha256"])
