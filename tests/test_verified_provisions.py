from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from scripts import laif_verified_provisions as provisions


class VerifiedProvisionTests(unittest.TestCase):
    def test_introductory_and_final_exceptions_are_separate_candidates(self):
        text = ("2.Unless a court orders confidentiality, the office must grant access on request, "
                "except when a certificate replaces the record.")
        spans = provisions.provision_spans(text)
        self.assertEqual([text[start:end].strip() for start, end in spans],
                         ["2.Unless a court orders confidentiality,", "the office must grant access on request,",
                          "except when a certificate replaces the record."])
        source = {"start_offset": 0, "start_line": 1}
        a, b = spans[1]
        chosen = provisions.cases.source_witness(2, text[a:b], "EXPLICIT", text, source, spans)
        unique = {(chosen["start_offset"], chosen["end_offset"]): chosen}
        provisions.nominate_qualifiers(unique, text, source, spans)
        self.assertEqual({w["segment"] for w in unique.values()}, {1, 2, 3})

    def test_list_connectives_do_not_bridge_uncited_substantive_text(self):
        items = [{"n": i, "text": value} for i, value in enumerate(
            ["The agency may", "or", "seek an extension", "subject to written reasons", "or", "withdraw"], 1)]
        checked = {"relation": "GRANTS", "scope": "Each cited item supplies an alternative.",
                   "context_items": [3, 6]}
        result = provisions.retain_list_connectives(checked, 1, items)
        self.assertEqual(result["context_items"], [1, 2, 3, 5, 6])

    def test_independent_check_retains_two_scopes_and_rejects_unrelated_words(self):
        standard = "The agency must provide written reasons to applicants whose requests it refuses."
        exception = "For sealed cases, the agency must not provide those reasons."
        administrative = "The agency logs the date of each refusal."
        text = "\n".join((standard, exception, administrative))
        positive = {"operations": [
            {"item": 1, "words": standard, "actor_operation_scope": "The general duty.", "linked_items": []},
            {"item": 3, "words": administrative, "actor_operation_scope": "A refusal is logged.", "linked_items": []},
        ]}
        negative = {"operations": [
            {"item": 2, "words": exception, "actor_operation_scope": "Sealed cases are excluded.", "linked_items": [1]},
        ]}
        verified = {
            "evidence_1": {"relation": "GRANTS", "scope": "Requires reasons on refusal.", "context_items": [1]},
            "evidence_2": {"relation": "REMOVES", "scope": "Excludes the same duty for sealed cases.", "context_items": [1, 2]},
            "evidence_3": {"relation": "OTHER", "scope": "Logs a date rather than explaining a refusal.", "context_items": [3]},
        }
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scope.txt"
            source.write_bytes(text.encode("utf-8"))
            backend = Mock()
            backend.identity.return_value = {}
            with patch.object(provisions.operative, "read_answer", side_effect=[(positive, {}), (negative, {}),
                                                                                 (verified, {})]) as checker:
                receipt = provisions.read_with_backend(source, "A.1.0", backend)
        reading = receipt["reading"]
        self.assertEqual(reading["label"], "MIXED")
        self.assertEqual(checker.call_count, 3)
        self.assertEqual({w["direction"]: w["exact_quote"] for w in reading["witnesses"]},
                         {"EXPLICIT": standard, "CONTRARY": exception})
        for witness in reading["witnesses"]:
            self.assertEqual(text[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])

    def test_identical_search_quotes_are_verified_once(self):
        text = "The committee must provide its determination to the reviewer."
        proposed = {"operations": [
            {"item": 1, "words": text, "actor_operation_scope": "Provides a determination.", "linked_items": []},
        ]}
        checked = {"evidence_1": {"relation": "OTHER", "scope": "Discloses a decision without its reasons.",
                                  "context_items": [1]}}
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scope.txt"
            source.write_bytes(text.encode("utf-8"))
            backend = Mock()
            backend.identity.return_value = {}
            with patch.object(provisions.operative, "read_answer", side_effect=[(proposed, {}), (proposed, {}),
                                                                                 (checked, {})]):
                receipt = provisions.read_with_backend(source, "A.1.0", backend)
        self.assertEqual(receipt["reading"]["label"], "UNRESOLVED")
        self.assertEqual(receipt["reading"]["witnesses"], [])
        self.assertEqual(len(receipt["verified_provisions"]["proposed"]), 1)
