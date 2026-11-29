"""Recompute the within-passage changes for the eleven prespecified E questions."""
import argparse
from collections import Counter
import json
from pathlib import Path

from evaluate import E_SEAL, VERSIONS


def paired(old, new):
    for version, study in (("old", old), ("new", new)):
        if study.get("gold_reference") != E_SEAL or study.get("code_revision") != VERSIONS[version][0]:
            raise ValueError("The scores do not belong to the requested packet or revision.")
    rows = []
    for a, b in zip(old["rows"], new["rows"], strict=True):
        if (a["id"], a["component"], a["expected"]) != (b["id"], b["component"], b["expected"]):
            raise ValueError("Unpaired case or gold label")
        outcome = ("both_correct" if a["label_match"] and b["label_match"] else
                   "gain" if b["label_match"] else "loss" if a["label_match"] else "both_incorrect")
        rows.append({"id": a["id"], "component": a["component"], "expected": a["expected"],
                     "old": a["actual"], "new": b["actual"], "outcome": outcome,
                     "old_anchor_correct": a["grounded_exact"], "new_anchor_correct": b["grounded_exact"]})
    if len(rows) != 11 or len({r["id"] for r in rows}) != 11:
        raise ValueError("The pair must include all prespecified questions.")
    return {"paired": dict(Counter(r["outcome"] for r in rows)), "cases": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    args = p.parse_args()
    print(json.dumps(paired(json.loads(args.old.read_bytes()), json.loads(args.new.read_bytes())), indent=2))
