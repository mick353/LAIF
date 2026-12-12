import unittest
from unittest.mock import patch

from scripts import laif_frozen_pair as pair


class WindowProofTests(unittest.TestCase):
    def combine(self, claims):
        text = ("One.\n" * 1200).strip()
        profile = pair.bench.rule_branches.PROFILE
        windows, _ = pair.scanner.plan_windows(text, pair.reader.MAX_SOURCE_BYTES,
                                               long_line_policy=pair.scanner.BOUNDARY_CONTEXT)
        self.assertGreaterEqual(len(windows), 2)
        start = windows[1]["start_offset"]
        self.assertGreaterEqual(windows[0]["end_offset"] - start, 4)
        sequence = iter(claims)

        def read(path, question, backend, span):
            if not span[0] <= start < start + 4 <= span[1]:
                return {'reading': {'label': 'UNRESOLVED', 'witnesses': []}}
            direction, a, b = next(sequence, claims[-1])
            offsets = [start + a, start + b]
            item = dict(start_offset=start, end_offset=start + 4, direction=direction,
                        exact_quote="One.", operative_offsets=offsets)
            link = dict(start_offset=start, end_offset=start + 3, exact_quote="One",
                        direction=direction, supports_operation=offsets)
            return {"reading": {"label": direction, "witnesses": [item], "supporting_context": [link]}}

        with patch.object(pair.reader, "read_source", return_value=(text, "")), patch.dict(
                pair.bench.PROFILES, {profile: read}):
            return pair.make_reading("doc", "G.1.0", None, profile)["reading"]

    def test_same_display_quote_keeps_different_anchors_and_context(self):
        reading = self.combine([("EXPLICIT", 0, 1), ("EXPLICIT", 2, 3)])
        self.assertEqual(len(reading["witnesses"]), 2)
        self.assertEqual(len(reading["supporting_context"]), 2)

    def test_duplicate_anchor_collapses(self):
        reading = self.combine([("EXPLICIT", 0, 1)] * 2)
        self.assertEqual(len(reading["witnesses"]), 1)
        self.assertEqual(len(reading["supporting_context"]), 1)

    def test_partly_overlapping_opposite_effects_require_review(self):
        reading = self.combine([("EXPLICIT", 0, 2), ("CONTRARY", 1, 3)])
        self.assertEqual(reading["label"], "REVIEW")
        self.assertFalse(reading["witnesses"])

    def test_distinct_operations_inside_one_display_quote(self):
        reading = self.combine([("EXPLICIT", 0, 2), ("CONTRARY", 2, 3)])
        self.assertEqual(reading["label"], "MIXED")
        self.assertEqual(len(reading["supporting_context"]), 2)
