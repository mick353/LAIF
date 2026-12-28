"""Check the disclosed failure identities without private text, a model or network."""
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def load(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


class FrozenStudy(unittest.TestCase):
    def test_matches_published_default_and_failure_sets(self):
        published = load(HERE.parent / "swift-paired-20261228/scores.csv")
        rows = load(HERE / "rows.csv")
        self.assertEqual(len(rows), 248)
        self.assertEqual(len({r["id"] for r in rows}), 248)
        index = {r["id"]: r for r in published}
        self.assertEqual(set(index), {r["id"] for r in rows})
        for r in rows:
            p = index[r["id"]]
            self.assertEqual((r["text_sha256"], r["component"], r["gold"], r["predicted"]),
                             (p["input_sha256"], p["component"], p["expected"], p["default_predicted"]))
            self.assertEqual(r["outcome"] == "complete", p["default_grounded"] == "True")
            self.assertEqual(r["outcome"] == "wrong_firm", p["default_wrong_firm"] == "True")
        frozen = {
            "wrong_firm": (15, "6bc2e4fb66706d4e54d4209b4ab63a5b10a0e188d212b4bfd0b940ca83cbd132"),
            "wrong_other": (6, "c032e87a9b9e286536776cfe42f6430a60a650f8d0722837c2d147431e7d9ced"),
            "incomplete": (92, "d75c96b8f1a6d3faeb4c9913582dd43d084487d6bfcbf14c6a53c2f3fa17a97a"),
        }
        for kind, expected in frozen.items():
            ids = sorted(r["id"] for r in rows if r["outcome"] == kind)
            self.assertEqual((len(ids), sha256("\n".join(ids).encode()).hexdigest()), expected)

    def test_obstacles_and_clusters(self):
        rows = load(HERE / "rows.csv")
        missing = {r["id"]: r for r in rows if r["outcome"] == "incomplete"}
        self.assertEqual(Counter(r["obstacle"] for r in missing.values()),
                         dict(touched=57, missing=30, either=3, provisional=1, pool=1))
        atoms = load(HERE / "atoms.csv")
        self.assertEqual(len(atoms), 445)
        self.assertEqual(Counter(a["outcome"] for a in atoms if a["id"] in missing),
                         dict(retained=62, partial=95, absent=60, opposite=6, screened=5, reconciliation=4))
        docs = load(HERE / "documents.csv")
        self.assertEqual(len(docs), 72)
        self.assertEqual(Counter(r["document"] for r in rows), {d["document"]: int(d["rows"]) for d in docs})
        for key, total in (("false_mixed", 6), ("lost_mixed", 3), ("complete", 78), ("firm", 185)):
            self.assertEqual(sum(int(d[key]) for d in docs), total)


if __name__ == "__main__":
    unittest.main()
