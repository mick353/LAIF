"""Paired descriptive counts from the publisher-text-free development tables."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys


def report(files):
    groups = defaultdict(dict)
    for source in files:
        with source.open(encoding="utf8", newline="") as handle:
            for row in csv.DictReader(handle):
                group = groups[row["method"], row["view"]]
                identity = (source, row["id"], row["component"])
                if identity in group:
                    raise ValueError("Duplicate result")
                group[identity] = row
    base = groups["source", "half"]
    if not base:
        raise ValueError("No source control.")

    def total(rows, key):
        return sum(int(r[key]) for r in rows.values())

    print(len(base), "rows,", len({r["publisher"] for r in base.values()}), "publishers,",
          total(base, "required"), "spans,", total(base, "length"), "characters.")
    print("Rows with mandatory wording exceeding half budget:",
          sum(int(r["required_chars"]) > int(r["shown"]) for r in base.values()))
    print("method view spans complete volume overlap | span gains losses vs structural | publisher + 0 -")
    for method in ("source", "terms", "structural", "semantic", "fusion"):
        for view in ("first", "linked", "half"):
            rows = groups[method, view]
            if rows.keys() != base.keys():
                raise ValueError("Different evaluation samples.")
            delta = Counter()
            wins = losses = 0
            for k, r in rows.items():
                fields = ("required", "length", "required_chars", "publisher", "units")
                if any(r[key] != base[k][key] for key in fields):
                    raise ValueError("Mismatched metadata.")
                if view == "half" and r["shown"] != base[k]["shown"]:
                    raise ValueError("Different budgets.")
                change = int(r["covered"])-int(groups["structural", view][k]["covered"])
                wins += max(0, change)
                losses += max(0, -change)
                delta[r["publisher"]] += change
            signs = Counter((v > 0)-(v < 0) for v in delta.values())
            print(method, view, *(total(rows, key) for key in ("covered", "all_required", "shown", "overlap")),
                  "|", wins, losses, "|", signs[1], signs[0], signs[-1])


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    report([Path(p) for p in sys.argv[1:]] or [root/"transfer.csv", root/"transfer2.csv"])
