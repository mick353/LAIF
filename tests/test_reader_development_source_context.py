import runpy
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "docs/research/reader-functional-20261210/source_context.py"
materialize = runpy.run_path(str(SCRIPT))["materialize"]


class DevelopmentSourceContextTests(unittest.TestCase):
    def test_target_coordinates_and_context_are_exact_unicode_slices(self):
        sources = {"source": ("å🌱 漢字 clause", "same", "same")}
        row = {"id": "sample", "component": "Q2.1", "text": "漢字", "label": "ignored"}
        result = materialize(row, sources, 2, False)
        self.assertEqual((result["target_start"], result["target_end"]), (3, 5))
        self.assertEqual((result["preceding"], result["target"], result["following"]), ("🌱 ", "漢字", " c"))
        self.assertNotIn("label", result)

    def test_withholds_ambiguous_positions_including_overlapping_matches(self):
        sources = {"one": ("aaa", "same", "same"), "two": ("baa", "same", "same")}
        result = materialize({"id": "x", "component": "Q2.1", "text": "aa"}, sources, 5, False)
        self.assertEqual((result["status"], result["match_count"]), ("ambiguous", 3))
        self.assertNotIn("target_start", result)
        self.assertNotIn("following", result)

    def test_missing_and_drifted_surroundings_are_not_original_context(self):
        sources = {"one": ("old passage in newer context", "archived", "observed")}
        row = {"id": "x", "component": "Q2.1", "text": "passage"}
        self.assertEqual(materialize({**row, "text": "absent"}, sources, 5, False)["status"], "missing")
        withheld = materialize(row, sources, 5, False)
        self.assertEqual(withheld["status"], "drifted_context_withheld")
        self.assertNotIn("preceding", withheld)
        retained = materialize(row, sources, 5, True)
        self.assertEqual(retained["status"], "observed_drift")
        self.assertEqual(retained["target"], "passage")
        self.assertEqual(retained["observed_source_sha256"], "observed")
