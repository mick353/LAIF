"""Regression controls for source discovery, scope and sealed passage replay."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from scripts import laif_local_read as reader
from scripts import laif_read_document as document
from scripts import laif_operative_evidence as operative
from scripts import laif_review_local_reading as reviewer
from scripts import laif_scope_windows as scope
from scripts import laif_source_effects as effects
from tests.test_located_reading_source import docx, paragraph


class SourceEffectsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "new-policy.txt"
        self.path.write_text("Background.\nA clerk can forward a request. The panel must refund an erroneous charge.",
                             encoding="utf-8")
        self.backend = Mock(kind="local-server")
        self.backend.identity.return_value = {
            "backend": "local-server", "runtime": "llama.cpp", "model": "fixture", "location": "local",
            "version": "test", "identity_basis": "test", "model_digest": "a" * 64, "options": {},
        }
        self.empty = {"provides": [], "rules_out": [], "reason": "No initial candidate."}

    def responses(self, *answers):
        self.backend.generate.side_effect = [{"finish": "stop", "text": json.dumps(answer)} for answer in answers]

    def test_reading_and_character_selection_are_rebuilt_from_the_sealed_calls(self):
        self.responses(self.empty, {"provides": [2, 1, 2], "rules_out": [], "reason": "Check both acts."},
                       {"claim_1": {"relation": "NOT_DIRECT", "explanation": "Forwarding does not repair the error."},
                        "claim_2": {"relation": "DIRECT", "explanation": "The panel returns the erroneous charge."}})
        text, _ = reader.read_source(self.path)
        span = (text.index("A clerk"), len(text))
        record = scope.capture(self.path, "Q1.2", self.backend, effects.PROTOCOL, None, None, span=span)
        record["method"]["source_selection_sha256"] = reader.selection_digest(record["source"])
        self.assertEqual(len(record["sealed_model_calls"]), 3)
        self.assertEqual(record["reading"]["label"], "EXPLICIT")
        witness, = record["reading"]["witnesses"]
        self.assertEqual(witness["exact_quote"], "The panel must refund an erroneous charge.")
        self.assertEqual(text[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
        self.assertIn(witness["exact_quote"], reviewer.review(record, self.path))
        self.assertEqual(self.backend.generate.call_count, 3)
        edited = deepcopy(record)
        edited["reading"]["witnesses"][0]["start_offset"] -= 1
        with self.assertRaisesRegex(ValueError, "sealed offline replay"):
            reviewer.review(edited, self.path)

    def test_missing_scope_changes_status_with_no_directional_witness(self):
        self.path.write_text("The officer must comply with this section after closing the applicant's case.",
                             encoding="utf-8")
        self.responses(self.empty, self.empty,
                       {"claim_1": {"relation": "SOURCE_REQUIRED", "explanation": "The required action is elsewhere."}})
        result = effects.read_with_backend(self.path, "A.1.0", self.backend)
        self.assertEqual(result["reading"]["label"], "REVIEW")
        self.assertEqual(result["reading"]["witnesses"], [])
        self.assertEqual(result["effect_discovery"]["unresolved_references"][0]["text"], "this section")

    def test_a_candidate_citing_no_missing_source_cannot_create_a_review_hold(self):
        self.responses(self.empty, {"provides": [], "rules_out": [2], "reason": "Check the charge."},
                       {"claim_1": {"relation": "SOURCE_REQUIRED", "explanation": "The supposed link is absent."}})
        result = effects.read_with_backend(self.path, "Q1.2", self.backend)
        self.assertEqual(result["reading"]["label"], "UNRESOLVED")
        self.assertEqual(result["effect_discovery"]["unresolved_references"], [])

    def test_existing_witness_is_retained_and_only_disputed_direction_is_checked(self):
        _, passage, source = reader.read_passage(self.path, 2, 2)
        primary = operative.derive({"provides": [2], "rules_out": [], "reason": "Duty to refund."}, passage, source)
        draft = operative.derive({"provides": [2], "rules_out": [1], "reason": "Two possible directions."}, passage, source)
        base = {"reading": primary, "source": source, "usage": {}, "method": {"request_sha256": "original",
                "system_prompt_sha256": "original"}, "source_fact_checks": {"initial_reading": draft}}
        self.responses({"provides": [2, 1], "rules_out": [1], "reason": "Check the alternative."},
                       {"claim_1": {"relation": "NOT_DIRECT", "explanation": "A route to request is not a denial."}},
                       {"claim_1": False})
        with patch.object(effects.facts, "read_anchored_cases", return_value=base):
            result = effects.read_with_backend(self.path, "Q1.2", self.backend, 2, 2)
        self.assertEqual(result["reading"], primary)
        claims = json.loads(self.backend.generate.call_args_list[1].args[1])["claims"]
        self.assertEqual([(claim["items"], claim["proposed_direction"]) for claim in claims.values()], [([1], "CONTRARY")])

    def test_list_lead_in_and_object_share_one_verified_span(self):
        source = "The claimant may see the file. The claimant cannot see: the protected address."
        self.path.write_text(source, encoding="utf-8")
        self.responses(self.empty, {"provides": [], "rules_out": [2, 3], "reason": "The address is withheld."},
                       {"claim_1": {"relation": "DIRECT", "explanation": "The restriction applies to the address."}})
        result = effects.read_with_backend(self.path, "A.1.2", self.backend)
        self.assertEqual(result["reading"]["label"], "CONTRARY")
        witness, = result["reading"]["witnesses"]
        self.assertEqual(witness["exact_quote"], "The claimant cannot see: the protected address.")
        self.assertEqual(result["effect_discovery"]["candidates"]["claim_1"]["items"], [2, 3])

    def test_verified_enclosing_section_is_supplied_exactly_without_moving_the_quote(self):
        text = ("# Decision policy\n## Section 4 — Reasons\n"
                "Every rejection of a renewal must give the applicant the reasons in writing.\n"
                "The delegate must comply with this section when acting for the registrar.\n"
                "## Section 5 — Correspondence\nThe office posts timetables.")
        self.path.write_bytes(text.encode())
        self.responses(self.empty, {"provides": [1], "rules_out": [], "reason": "The duty follows the delegate."},
                       {"claim_1": {"relation": "DIRECT", "explanation": "The section requires reasons for rejection."}})
        result = effects.read_with_backend(self.path, "A.1.0", self.backend, 4, 4)
        self.assertEqual(result["reading"]["label"], "EXPLICIT")
        witness, = result["reading"]["witnesses"]
        self.assertEqual(witness["extracted_line"], 4)
        context = result["effect_discovery"]["source_context"]
        self.assertTrue(any("reasons in writing" in row["text"] for row in context))
        self.assertTrue(all(text[row["start"]:row["end"]] == row["text"] for row in context))
        self.assertFalse(any("posts timetables" in row["text"] for row in context))

    def test_word_report_keeps_verified_location_for_missing_governing_text(self):
        original = self.path.with_suffix(".docx")
        docx(original, paragraph("An officer must comply with this section when closing an application."))
        self.responses(self.empty, self.empty,
                       {"claim_1": {"relation": "SOURCE_REQUIRED", "explanation": "The duty is defined there."}})
        output = self.path.parent / "reading"
        ran = document.run(original, output, ["A.1.0"], "fixture", None, 4600, None, effects.PROTOCOL,
                           backend=self.backend, long_line_policy=document.scanner.BOUNDARY_CONTEXT)
        gap, = ran["components"][0]["unresolved_source_references"]
        self.assertEqual(gap["text"], "this section")
        self.assertEqual(gap["original_locations"], ["Paragraph 1"])
        self.assertEqual(document.replay(original, output), ran)
        self.assertEqual(self.backend.generate.call_count, 3)

    def test_ordinary_rule_is_distinguished_from_a_separate_bar_to_departure(self):
        self.path.write_text("Late submissions are rejected. The panel may accept late submissions during an evacuation. "
                             "A late submission cannot be accepted solely because the applicant forgot.", encoding="utf-8")
        _, passage, source = reader.read_passage(self.path)
        primary = operative.derive({"provides": [2], "rules_out": [1, 3], "reason": "Possible departures."}, passage, source)
        base = {"reading": primary, "source": source, "usage": {}, "method": {"request_sha256": "original",
                "system_prompt_sha256": "original"}}
        self.responses({"claim_2": "GENERAL_RULE", "claim_3": "SEPARATE_BAR"})
        with patch.object(effects.facts, "read_anchored_cases", return_value=base):
            result = effects.read_with_backend(self.path, "Q2.2", self.backend)
        self.assertEqual(result["reading"]["label"], "MIXED")
        self.assertEqual([w["segment"] for w in result["reading"]["witnesses"]], [2, 3])
