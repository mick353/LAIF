"""Exploratory paired publisher resampling. Reuse the same draws for all variants."""
import csv
from pathlib import Path
from random import Random
from statistics import quantiles


def intervals(data, size, draws=5000):
    publishers = sorted({r["source"] for r in data})
    rng = Random(42)
    weights = [rng.choices(publishers, k=len(publishers)) for _ in range(draws)]
    for group in ("a", "b"):
        by_id = {}
        for r in data:
            if r["group"] == group:
                bucket = by_id.setdefault(r["id"], {})
                if r["method"] in bucket:
                    raise ValueError("Repeated reading")
                bucket[r["method"]] = r
        if len(by_id) != size:
            raise ValueError("Incomplete transfer")
        for method in ("decision", "roles", "frames", "named", "shared", "union"):
            for measure in ("exact", "complete"):
                cells = {p: [0, 0] for p in publishers}
                for pair in by_id.values():
                    a, b = pair["default"], pair[method]
                    if (a["source"], a["expected"], a["input_sha256"]) != (
                            b["source"], b["expected"], b["input_sha256"]):
                        raise ValueError("Unpaired reading")
                    if measure == "complete" and a["target"] == "0":
                        continue
                    cell = cells[a["source"]]
                    cell[0] += int(b[measure])-int(a[measure])
                    cell[1] += 1

                def delta(sample):
                    denominator = sum(cells[p][1] for p in sample)
                    if denominator:
                        return 100*sum(cells[p][0] for p in sample)/denominator

                values = [v for sample in weights if (v := delta(sample)) is not None]
                cuts = quantiles(values, n=40, method="inclusive")
                yield dict(group=group, method=method, outcome=measure, publishers=len(publishers),
                           usable=len(values), change_pp=round(delta(publishers), 2),
                           low_pp=round(cuts[0], 2), high_pp=round(cuts[-1], 2))


if __name__ == "__main__":
    import sys
    root = Path(sys.argv[1])
    with (root/"rows.csv").open(encoding="utf8", newline="") as handle:
        rows = list(intervals(list(csv.DictReader(handle)), int(sys.argv[2])))
    with (root/"intervals.csv").open("x", encoding="utf8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
