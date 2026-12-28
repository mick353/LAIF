"""Paired changes in percentage points over all rows. Resample complete clusters."""
import csv
from pathlib import Path
import random
from collections import defaultdict


def paired(rows, group, a, b):
    sums = defaultdict(list)
    diffs = []
    for r in rows:
        diff = int(a(r))-int(b(r))
        diffs.append(diff)
        sums[group(r)].append(diff)
    rng = random.Random(42)
    pop = [(sum(values), len(values)) for values in sums.values()]
    draws = []
    for _ in range(5000):
        draw = rng.choices(pop, k=len(pop))
        draws.append(100*sum(x for x, n in draw)/sum(n for x, n in draw))
    draws.sort()
    return len(pop), diffs.count(1), diffs.count(-1), *(round(v, 2) for v in (
        100*sum(diffs)/len(diffs), draws[125], draws[4874]))


def table(name):
    with (Path(__file__).resolve().parent/name).open(encoding="utf8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


if __name__ == "__main__":
    parsed = table("result.csv")
    ids = table("../attrition-28b/rows.csv")
    gaps = table("gaps.csv")
    extra = table("recover.csv")
    assert len(parsed) == 248 and parsed.keys() == ids.keys() == extra.keys() and parsed.keys() <= gaps.keys()
    for r in parsed.values():
        assert ids[r["id"]]["text_sha256"] == r["source"]
        for column in ("gap", "control"):
            r["view_"+column] = gaps[r["id"]][column]
        r["prior_full"] = extra[r["id"]]["prior_full"]
    for arm, control in [("replace", "base"), ("hold", "base"), ("connected_complete", "control_complete"),
                         ("view_gap", "view_control"), ("prior_full", "base_complete")]:
        def read(key):
            return lambda r: r[key] == r["expected"] if key in ("replace", "base", "hold") else int(r[key])
        for cluster in ("document", "text_sha256"):
            print(arm, control, cluster, paired(parsed.values(), lambda r: ids[r["id"]][cluster],
                                                read(arm), read(control)))
