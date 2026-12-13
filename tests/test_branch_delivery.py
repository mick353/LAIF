"""Keep review status, operative coordinates and linked terms across the PC reading routes."""
import unittest
from itertools import product

from scripts import laif_coverage_record as coverage
from scripts import laif_rule_branches as branches
from scripts import laif_scan_local_readings as scanner
from scripts import laif_review_local_reading as review


class BranchDeliveryTests(unittest.TestCase):
    def window(self, number, *anchors, label="EXPLICIT"):
        witnesses = [{"start_offset": 0, "end_offset": 24, "operative_offsets": [a, b],
                      "direction": side, "exact_quote": "The office reviews fees."} for side, a, b in anchors]
        return {"window_id": number, "status": "read", "boundary_context": number > 1,
                "receipt": {"method": {"reading_protocol": branches.PROTOCOL},
                            "reading": {"label": label, "witnesses": witnesses}}}

    def test_profile_is_opt_in_and_registered_for_replay(self):
        self.assertEqual(scanner.READING_PROFILES["standard"], scanner.reader.ORIGINAL_PROTOCOL)
        self.assertEqual(scanner.READING_PROFILES[branches.PROFILE], branches.PROTOCOL)
        self.assertIs(scanner.scope.READERS[branches.PROTOCOL], branches.read_with_backend)
        self.assertEqual(scanner.default_long_line_policy(branches.PROTOCOL), scanner.BOUNDARY_CONTEXT)
        scanner.scope.verify_fingerprint(scanner.scope.verified.PROTOCOL,
                                         "5bf0b6ed85a65a9e4db70f2f2ce9247e133942f2e8dcde79c04200806edcff1c")
        with self.assertRaises(ValueError):
            scanner.scope.verify_fingerprint(branches.PROTOCOL, scanner.scope.fingerprint(scanner.scope.PROTOCOL))

    def test_shared_quotation_does_not_erase_separate_acts(self):
        first = ("EXPLICIT", 4, 10)
        second = ("EXPLICIT", 11, 18)
        index = scanner.witness_index([self.window(1, first), self.window(2, first, second)])
        self.assertEqual([x["window_ids"] for x in index], [[1, 2], [2]])
        with self.assertRaises(ValueError):
            scanner.witness_index([self.window(1, ("EXPLICIT", 4, 26))])

    def test_overlaps_belong_to_the_operations_even_with_identical_display_text(self):
        spans = [(0, 8), (2, 8), (3, 5), (8, 16), (11, 19)]
        for (a, b), (x, y) in product(spans, repeat=2):
            windows = [self.window(1, ("EXPLICIT", a, b)), self.window(2, ("CONTRARY", x, y))]
            for row in scanner.witness_index(windows):
                self.assertEqual(row["opposing_operation_overlap"], a < y and x < b)

    def test_review_never_becomes_silence_or_a_firm_claim(self):
        for label in ("UNRESOLVED", "EXPLICIT", "CONTRARY", "REVIEW"):
            scan = {"windows": [self.window(1, label="REVIEW"), self.window(2, label=label)],
                    "coverage": {"all_windows_read": True}, "integrity_errors": [], "witness_index": []}
            self.assertEqual(coverage.outcome(scan), "QUALIFIED_NEEDS_REVIEW")
            scan["coverage"]["all_windows_read"] = False
            self.assertEqual(coverage.outcome(scan), "INCOMPLETE")

    def test_display_retains_context_per_operation_and_escapes_terminal_controls(self):
        text = "Only during a delay.\nNo fee.\x1b"
        term = {"exact_quote": text, "direction": "EXPLICIT", "extracted_line": 5,
                "start_offset": 100, "end_offset": 100 + len(text), "supports_operation": [78, 89]}
        smaller = dict(term, exact_quote=text[:4], end_offset=104)
        other = dict(term, direction="CONTRARY", supports_operation=[91, 98])
        output = review.display("\n".join(review.governing_lines({"supporting_context": [smaller, term, other]})))
        self.assertEqual(output.count("Only"), 2)
        self.assertIn("[78, 89)", output)
        self.assertIn("[91, 98)", output)
        self.assertNotIn("\x1b", output)
