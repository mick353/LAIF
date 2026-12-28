"""Both directions must be elicited, including the option that neither applies."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader


def load(name):
    here = Path(__file__).resolve().parents[1] / "docs/research/swift-paired-20261228"
    spec = importlib.util.spec_from_file_location(name, here/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


with patch.dict(sys.modules, {"reconstruct": load("reconstruct")}):
    dual = load("dual")


class Directions(unittest.TestCase):
    def setUp(self):
        self.text = "The board must:\n(a) publish reasons.\n(b) Sealed reasons must be withheld."
        self.source = dict(start_offset=17, start_line=6, passage_sha256=reader.sha(self.text.encode()))
        self.spans = dual.core.parts(self.text)

    def result(self, grant, denial, missing=False):
        answer = dict(a_actor_and_object=[1], b_provided=dict(anchor=grant, dependencies=[]),
                      c_withheld=dict(anchor=denial, dependencies=[]), d_missing=missing)
        return dual.assemble(answer, self.text, self.source, self.spans)

    def test_require_both_fields_and_no_silence_inference(self):
        schema = dual.request_for(self.text, self.spans, "G.1.2", {}, {})["schema"]
        self.assertEqual(sorted(schema["required"]),
                         ["a_actor_and_object", "b_provided", "c_withheld", "d_missing"])
        for x, y, label in [(0,0,"UNRESOLVED"), (2,0,"EXPLICIT"), (0,3,"CONTRARY"),
                            (2,3,"MIXED"), (2,2,"REVIEW")]:
            self.assertEqual(self.result(x, y)["label"], label)
        self.assertEqual(self.result(2,3,True)["label"], "REVIEW")

    def test_directions_share_foundation_without_sharing_anchor(self):
        witnesses = self.result(2,3)["witnesses"]
        for w in witnesses:
            a, b = w["start_offset"] - 17, w["end_offset"] - 17
            self.assertEqual(self.text[a:b], w["exact_quote"])
        for direction in ("EXPLICIT", "CONTRARY"):
            self.assertTrue(any(w["direction"] == direction and w["start_offset"] == 17
                                for w in witnesses))

    def test_invalid_indices(self):
        for bad in (False, 1.0, -1, 4, None, "2"):
            with self.assertRaises(ValueError):
                self.result(bad, 0)
