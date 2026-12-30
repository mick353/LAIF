"""Compare choices on fixed synthetic controls. No model or publisher text outputs."""
from collections import Counter
from pathlib import Path
import sys
from measure import check_lock, trial, load, records, write, score

TREATMENTS = {"roles": "development", "frames": "typed", "reverse": "ordered",
              "named": "ordered", "named_reverse": "ordered"}


def cases(root):
    work = root/"scope-follow"
    check_lock(work, "prior")
    score.verify_locks(root/"authority-30")
    key = records(root/"authority-30/pairs/private/key.jsonl")
    for uid, component, text in trial.cases(root, "pairs"):
        name = uid.split("-")[0]
        target = key[name]["labels"][component]
        for method, folder in TREATMENTS.items():
            record = load(work/folder/"pairs"/uid/method/"prediction.json")
            if (record["input_sha256"] != trial.mb.sha(text.encode())
                    or record["component"] != component or record["id"] != uid):
                raise ValueError("Mismatched record")
            coded = record.get("raw", {}).get("cases", [])
            yield dict(id=uid, pair=key[name]["pair"], component=component, method=method, expected=target,
                       predicted=record["label"], exact=int(target == record["label"]),
                       powers=" ".join(c["b_power"] for c in coded),
                       operations=" ".join(c["c_operation"] for c in coded),
                       effects=" ".join(c["d_effect"] for c in coded))


def compare(root, path):
    rows = list(cases(root))
    write(path, rows)
    for method in TREATMENTS:
        group = {r["id"]: r for r in rows if r["method"] == method}
        failed = {r["pair"] for r in group.values() if not r["exact"]}
        print(method, sum(r["exact"] for r in group.values()), "complete pairs", 6-len(failed))
        if method in ("frames", "named"):
            reverse = "reverse" if method == "frames" else "named_reverse"
            other = {r["id"]: r for r in rows if r["method"] == reverse}
            print("order differences", {k: sum(group[i][k] != other[i][k] for i in group)
                                        for k in ("predicted", "powers", "operations", "effects")})
    for method, folder in (("frames", "typed"), ("named", "ordered")):
        records = [load(root/"scope-follow"/folder/"prior"/uid/method/"prediction.json")
                   for uid, _, _ in trial.cases(root, "prior")]
        print(method, Counter(c["b_power"] for r in records for c in r.get("raw", {}).get("cases", [])))


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
