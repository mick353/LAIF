"""Model-free tests for the opt-in CPU retrieval adapter."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_semantic_candidates as ranker


class Fixed:
    def __init__(self, scores):
        self.values = scores

    def scores(self, packet, query):
        return iter(self.values)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="x", component="A.3.1", text="🚤 Skiffs.\n\nA crew may stop a vessel.\n\nSkiffs.")

    def test_window_covers_every_piece_without_truncation(self):
        for n in (1, 254, 255, 446, 447, 2048):
            parts = list(ranker._windows(list(range(n))))
            self.assertEqual(set(range(n)), {i for p in parts for i in p[1:-1]})
            self.assertTrue(all(p[0] == 101 and p[-1] == 102 and len(p) <= 256 for p in parts))
            self.assertEqual(parts[-1][-2], n-1)
            self.assertEqual(len(parts), 1+max(0, (n-254+191)//192))

    def test_every_unit_and_stable_tie(self):
        result = ranker.rank(self.row, Fixed([0.6, 0.6, 1.0]))
        self.assertEqual(result["rankings"]["semantic"], [2, 0, 1])
        self.assertEqual(set(result["rankings"]["fusion"]), {0, 1, 2})
        self.assertEqual(len(ranker.bind(self.row, result)["units"]), 3)
        self.assertNotIn("label", result)
        self.assertNotIn("Skiffs", json.dumps(result))

    def test_sparse_fusion_uses_missing_as_zero(self):
        self.assertEqual(ranker._fusion([1, 2, 0], [0, 2]), [0, 2, 1])
        self.assertEqual(ranker._fusion([2, 1, 0], []), [2, 1, 0])

    def test_missing_tokens_fall_to_tail_and_invalid_inference_aborts(self):
        result = ranker.rank(self.row, Fixed([None, -0.9, 0.2]))
        self.assertEqual(result["unencoded"], [0])
        self.assertEqual(result["rankings"]["semantic"], [2, 1, 0])
        for values in ([.5], [None]*3, [0, float("nan"), 0], [1, 2, float("inf")]):
            with self.assertRaises(ValueError):
                ranker.rank(self.row, Fixed(values))

    def test_input_binding_and_incomplete_map(self):
        for changed in ({"text": " "}, {"component": "Z.7"}, {"input_sha256": "0"*64}, {"id": 1}):
            with self.assertRaises(ValueError):
                ranker.rank(dict(self.row, **changed), Fixed([0]*3))
        with patch.object(ranker.review, "MAX_UNITS", 1):
            with self.assertRaisesRegex(ValueError, "Incomplete provision map"):
                ranker.rank(self.row, Fixed([0]))

    def test_rebinding_detects_source_order_and_method_drift(self):
        original = ranker.rank(self.row, Fixed([0.3, 0.1, 0.9]))
        for change in (dict(text=self.row["text"]+" "), dict(id="changed"), dict(component="A.3.2")):
            with self.assertRaises(ValueError):
                ranker.bind(dict(self.row, **change), original)
        for order in ([0, 1, 1], [1, 2], [1, 2, 3], [-1, 1, 2], [False, 1, 2]):
            item = copy.deepcopy(original)
            item["rankings"]["semantic"] = order
            with self.assertRaises(ValueError):
                ranker.bind(self.row, item)
        for field in ("packet_sha256", "assets", "schema", "question_sha256"):
            with self.assertRaises(ValueError):
                ranker.bind(self.row, dict(original, **{field: "changed"}))

    def test_asset_pin_checked_before_loading_dependencies(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder/"model.onnx").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "digest"):
                ranker.MiniLM(folder)

    def test_no_partial_or_overwritten_output(self):
        with tempfile.TemporaryDirectory() as d, patch.object(ranker, "MiniLM", return_value=Fixed([0]*3)):
            folder = Path(d)
            source, dest = folder/"batch.jsonl", folder/"results.jsonl"
            args = [str(source), "--assets", d, "--output", str(dest)]
            line = json.dumps(self.row)+"\n"
            for contents in ("", line*2, line+"{}", line.replace('{"id"', '{"id":"old","id"')):
                source.write_text(contents, encoding="utf8")
                with self.assertRaises(ValueError):
                    ranker.main(args)
                self.assertFalse(dest.exists())
            source.write_text(line, encoding="utf8")
            ranker.main(args)
            self.assertEqual(ranker.bind(self.row, json.loads(dest.read_bytes()))["text_sha256"],
                             ranker.review.digest(self.row["text"]))
            with self.assertRaises(FileExistsError):
                ranker.main(args)

    def test_consecutive_components_reuse_only_the_same_text(self):
        # Dot product independent of NumPy to exercise caching on a bare install.
        class Vector:
            def __matmul__(self, other):
                return 0.0
        seen = []

        def vectors(text):
            seen.append(text)
            yield Vector()

        encoder = ranker.MiniLM.__new__(ranker.MiniLM)
        encoder._vectors = vectors
        encoder._cache = {}
        ranker.rank(self.row, encoder)
        ranker.rank(dict(self.row, component="G.1.1"), encoder)
        self.assertEqual(len(seen), 5)  # two questions and three units
        ranker.rank(dict(self.row, text=self.row["text"].replace("Skiffs", "Trains")), encoder)
        self.assertEqual(len(seen), 9)
