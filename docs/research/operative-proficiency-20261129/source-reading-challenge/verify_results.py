"""Check the published counts and optionally recheck quoted spans against the exact source snapshots."""
import argparse
import json
from pathlib import Path

from rebuild_inputs import HERE, rebuild


def check(snapshots=None):
    gold = {r["id"]: r for r in json.loads((HERE / "gold.json").read_bytes())}
    sources = {r["id"]: r["text"] for r in map(json.loads, rebuild(snapshots).splitlines())} if snapshots else {}
    for method in json.loads((HERE / "results.json").read_bytes()):
        rows = method["rows"]
        assert len(rows) == len(gold) == method["questions"] and {r["id"] for r in rows} == gold.keys()
        assert method["matches"] == sum(r["prediction"] == gold[r["id"]]["expected"] for r in rows)
        assert method["unsupported_firm_labels"] == sum(
            r["prediction"] in {"EXPLICIT", "CONTRARY", "MIXED"} and r["prediction"] != gold[r["id"]]["expected"] for r in rows)
        assert method["decisive_correct"] == sum(r["prediction"] == r["expected"] != "UNRESOLVED" for r in rows)
        assert method["unresolved_correct"] == sum(r["prediction"] == r["expected"] == "UNRESOLVED" for r in rows)
        assert method["quoted_spans"] == sum(len(r["positions"]) for r in rows)
        assert method["reference_anchors_covered"] == sum(r["reference_anchors_fully_covered"] for r in rows)
        for row in rows:
            ref = gold[row["id"]]
            assert (row["component"], row["source"], row["expected"]) == (ref["component"], ref["source"], ref["expected"])
            assert row["match"] == (row["expected"] == row["prediction"])
            spans = row["positions"]
            for pos in spans:
                assert 0 <= pos["start"] < pos["end"] <= ref["end"] - ref["start"]
                if sources:
                    import hashlib
                    quote = sources[row["id"]][pos["start"]:pos["end"]]
                    assert hashlib.sha256(quote.encode()).hexdigest() == pos["sha256"]
            assert sum(any(p["start"] <= a["start"] and p["end"] >= a["end"] for p in spans)
                       for a in ref["anchor_spans"]) == row["reference_anchors_fully_covered"]
        print(f"{method['method']}: {method['matches']}/{method['questions']}; checked case identities and totals.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", type=Path)
    check(parser.parse_args().snapshots)
