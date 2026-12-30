"""Recompute the paired tables using just the public, text-free CSVs."""
from collections import Counter
import csv
from pathlib import Path
import sys


def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def index(rows, group, method):
    matches = [r for r in rows if r["group"] == group and r["method"] == method]
    result = {r["id"]: r for r in matches}
    if not result or len(result) != len(matches):
        raise ValueError("Empty or duplicate data")
    return result


def agreement(rows):
    a, b = (index(rows, g, "default") for g in ("a", "b"))
    if a.keys() != b.keys():
        raise ValueError("Unpaired")
    counts = [Counter(r["expected"] for r in d.values()) for d in (a, b)]
    ids = {k for k in a if a[k]["expected"] == b[k]["expected"]}
    n = len(a)
    chance = sum(v*counts[1][key] for key, v in counts[0].items())/n**2
    print("agreement", len(ids), n, "kappa", round((len(ids)/n-chance)/(1-chance), 4)
          if chance < 1 else "undefined", "disputed", *sorted(set(a)-ids))
    return ids


def measures(base, data, ids):
    rows = [data[k] for k in ids]
    def total(k):
        return sum(int(r[k]) for r in rows)

    predicted = Counter(r["predicted"] for r in rows)
    delta = Counter(int(data[k]["exact"])-int(base[k]["exact"]) for k in ids)
    return dict(n=len(rows), exact=total("exact"), gains=delta[1], losses=delta[-1],
                wrong=total("wrong"), firm=total("firm"), decisive_correct=total("firm")-total("wrong"),
                target=total("target"), complete=total("complete"),
                unresolved_right=sum(r["expected"] == r["predicted"] == "UNRESOLVED" for r in rows),
                unresolved=predicted["UNRESOLVED"], review=predicted["REVIEW"],
                unavailable=predicted["UNAVAILABLE"], chars=total("chars"))


def summaries(folder):
    name = folder.name
    for sample in ("development", "previous", "fresh", "transfer"):
        if name != "decision" and sample == "transfer":
            continue
        rows = read(folder/(sample+".csv"))
        paired = sample in {"fresh", "transfer"}
        if paired:
            print(name, sample)
            agreed = agreement(rows)
        for group in (["a", "b"] if paired else [sample]):
            base = index(rows, group, "default")
            groups = {"all": set(base)}
            if paired:
                groups["agreed"] = agreed
                for level in ("component", "source"):
                    for val in sorted({r[level] for r in base.values()}):
                        groups[val] = {k for k in base if base[k][level] == val}
            for method in ("default", name, "spacing", "add", "hold"):
                data = index(rows, group, method)
                if base.keys() != data.keys() or any(base[k]["expected"] != data[k]["expected"]
                                                    or base[k]["input_sha256"] != data[k]["input_sha256"]
                                                    for k in base):
                    raise ValueError("Unpaired methods")
                for subset, ids in groups.items():
                    if subset not in ("all", "agreed") and method not in ("default", name):
                        continue
                    yield dict(profile=name, sample=sample, reference=group, subset=subset,
                               method=method, **measures(base, data, ids))
    cases = read(folder/"contrasts.csv")
    pairs = {r["pair"] for r in cases}
    if len(pairs) != 6 or any(sum(r["pair"] == k for r in cases) != 6 for k in pairs):
        raise ValueError("Contrast incomplete")
    print(name, "contrast", sum(int(r["exact"]) for r in cases), "of 36, pairs",
          sum(all(int(r["exact"]) for r in cases if r["pair"] == k) for k in pairs), "of 6")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    output = [row for name in ("joint", "compact", "decision") for row in summaries(root/name)]
    with (root/"summary.csv").open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
