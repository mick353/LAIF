"""The evidence sensitivity check cannot change a decision or its source."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
from pathlib import Path
import unittest

from scripts import laif_reader_eval as ev

ROOT = Path(__file__).resolve().parents[1] / "docs/research/swift-paired-20261228"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


audit = load("evidence_view")


class EvidenceView(unittest.TestCase):
    text = "Αβ. Later wording."

    def setUp(self):
        def span(a, b):
            return dict(start=a, end=b, sha256=sha256(self.text[a:b].encode()).hexdigest())
        self.row = dict(id="one", component="A.1.0", input_sha256=sha256(self.text.encode()).hexdigest(),
                        labels=[dict(label="EXPLICIT", evidence=dict(support=[[span(0,3)]]))],
                        adjudicated="EXPLICIT", adjudicated_evidence=dict(support=[[span(4,18)]]))

    def test_sensitivity_does_not_write_over_original(self):
        saved = deepcopy(self.row)
        pred = dict(component="A.1.0", label="EXPLICIT", input_sha256=self.row["input_sha256"],
                    witnesses=[dict(start=4, end=18, quote=self.text[4:], polarity="support")])
        official = ev.score_row(self.row, self.text, pred)
        self.assertFalse(official["grounded"])
        self.assertTrue(audit.complete(audit.evidence_view(self.row, self.text), official, self.text))
        self.assertEqual(self.row, saved)
        self.assertFalse(audit.complete(self.row, official, self.text))
        self.assertFalse(audit.complete(self.row, dict(official, match=False), self.text))

    def test_invalid_alternatives(self):
        for bad in (None, {}, {"contrary": []}, {"support": [[]]}, {"support": [[{}]]}):
            with self.assertRaises(ValueError):
                audit.evidence_view(dict(self.row, adjudicated_evidence=bad), self.text)
        for a, b, h in ((True, 2, ""), (4, 18, "invalid"), (0, 99, "")):
            bad = {"support": [[dict(start=a, end=b, sha256=h)]]}
            with self.assertRaises(ValueError):
                audit.evidence_view(dict(self.row, adjudicated_evidence=bad), self.text)

    def test_summary_is_regenerable_and_fails_on_dropped_row(self):
        summary = load("summary")
        with (ROOT/"scores.csv").open(encoding="utf8", newline="") as stream:
            rows = list(summary.csv.DictReader(stream))
        self.assertEqual(summary.report(rows), (ROOT/"RESULTS.md").read_text(encoding="utf8"))
        with self.assertRaises(ValueError):
            summary.report(rows[:-1])
        rows[1]["default_match"] = "unknown"
        with self.assertRaises(ValueError):
            summary.report(rows)
