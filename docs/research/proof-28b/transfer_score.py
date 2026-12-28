"""Score saved event and default readings on AI-labelled transfer passages. No model imports."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys


def digest(text):
    return sha256(text.encode()).hexdigest()


def coverage(text, ref, pred):
    """Strict union of exact Unicode locations per polarity. Keep all punctuation and spaces."""
    for key in ("component", "id", "input_sha256"):
        if ref[key] != pred[key] or digest(text) != ref["input_sha256"]:
            raise ValueError("Mismatched prediction")
    sides = {"support": set(), "contrary": set()}
    for w in pred["witnesses"]:
        a, b = w["start"], w["end"]
        if not (0 <= a < b <= len(text) and text[a:b] == w["quote"]):
            raise ValueError("Inexact quote")
        sides[w["polarity"]].update(range(a, b))
    required = hits = 0
    for atom in ref["mandatory"]:
        a, b = atom["start"], atom["end"]
        if not (0 <= a < b <= len(text) and digest(text[a:b]) == atom["sha256"]):
            raise ValueError("Inexact reference")
        if atom["polarity"] == "context":
            continue
        required += 1
        hits += sides[atom["polarity"]].issuperset(range(a, b))
    return required, hits


def score(root):
    work = root/"reasoning-28b"
    for group, expected in [("transfer", 12), ("transfer2", 12), ("fresh", 16)]:
        fresh = group == "fresh"
        folder = (work if fresh else root/"analysis28")/group
        inputs = list(map(json.loads, (folder/"inputs.jsonl").read_bytes().splitlines()))
        refs = {r["id"]: r for r in map(json.loads, (folder/"private/references.jsonl").read_bytes().splitlines())}
        sources = json.loads((folder/"private/sources.json").read_bytes())
        if len(inputs) != len(refs) or len(inputs) != expected:
            raise ValueError("Incomplete group")
        for row in inputs:
            uid = row["id"]
            ref = refs.pop(uid)
            src = sources[ref["source"]]
            paths = {"event": work/("blind" if fresh else "live")/f"{group}-{uid}.json"}
            if fresh:
                paths["default"] = work/"baseline"/uid/"prediction.json"
            for method, path in paths.items():
                pred = json.loads(path.read_bytes())
                if row["component"] != pred["component"]:
                    raise ValueError("Component changed")
                n, hits = coverage(row["text"], ref, pred)
                correct = pred["label"] == ref["label"]
                yield dict(group=group, id=uid, method=method, component=row["component"],
                           expected=ref["label"], predicted=pred["label"], correct=int(correct),
                           required=n, hit=hits, complete=int(bool(n) and correct and hits == n),
                           input_sha256=ref["input_sha256"], page_sha256=src["normalized"], page=src["final"])


if __name__ == "__main__":
    rows = list(score(Path(sys.argv[1])))
    with Path(sys.argv[2]).open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for group, method in dict.fromkeys((r["group"], r["method"]) for r in rows):
        sub = [r for r in rows if (r["group"], r["method"]) == (group, method)]
        firm = [r for r in sub if r["predicted"] in ("EXPLICIT", "MIXED", "CONTRARY")]
        print(group, method, "firm mistakes", sum(1-r["correct"] for r in firm), "/", len(firm),
              "decisive targets", sum(bool(r["required"]) for r in sub),
              {k: sum(r[k] for r in sub) for k in ("correct", "required", "hit", "complete")})
