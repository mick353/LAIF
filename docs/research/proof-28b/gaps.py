"""Post-hoc visibility only. Compare adjacent gaps against an equal number of nearby characters."""
import csv
import json
from pathlib import Path
import sys
from measure import chain, study, ev, reference
import transfer_score


def visible(text, pred, gold, groups):
    spans = pred["witnesses"]
    idx = chain.Index(text)
    gaps = [g for g in idx.between(spans) if not g["omitted"]]
    raw = {i for s in spans for i in range(s["start"], s["end"])}
    space = raw | {i for g in gaps if g["spacing"] for i in range(g["start"], g["end"])}
    expanded = space | {i for g in gaps for i in range(g["start"], g["end"])}
    control = raw.copy()
    ends = sorted([(a-1, -1) for a, b in ev.merged((w["start"], w["end"]) for w in spans)] +
                  [(b, 1) for a, b in ev.merged((w["start"], w["end"]) for w in spans)])
    while len(control) < len(expanded):
        for a, step in ends:
            if len(control) < len(expanded) and 0 <= a < len(text):
                control.add(a)
        ends = [(a+step, step) for a, step in ends if 0 <= a+step < len(text)]
        if not ends and len(control) < len(expanded):
            raise ValueError("Failed to balance budget")

    def covers(display):
        return int(gold == pred["label"] and gold in ev.DECISIVE and bool(raw)
                   and all(any(s <= display for s in sides) for sides in groups))
    return dict(raw=covers(raw), spacing=covers(space), gap=covers(expanded), control=covers(control),
                original_chars=len(raw), displayed_chars=len(expanded))


def run(root):
    for row, text, pred in study.records(root):
        gold = ev.gold_label(row)
        sides = [reference(row, k) for k in ev.POLARITIES.get(gold, [])]
        if any(not s for s in sides):
            raise ValueError("No reference group")
        yield dict(id=row["id"], group="disclosed", **visible(text, pred, gold, sides))
    folder = root/"reasoning-28b"
    refs = {i["id"]: i for i in map(json.loads, (folder/"fresh/private/references.jsonl").read_bytes().splitlines())}
    for key, _, text in study_inputs(root):
        pred = json.loads((folder/"baseline"/key/"prediction.json").read_bytes())
        ref = refs[key]
        transfer_score.coverage(text, ref, pred)
        sides = [[set(range(a["start"], a["end"]))] for a in ref["mandatory"] if a["polarity"] != "context"]
        yield dict(id=key, group="fresh", **visible(text, pred, ref["label"], sides))


def study_inputs(root):
    from run_events import stream
    return stream(root, "fresh")


if __name__ == "__main__":
    rows = list(run(Path(sys.argv[1])))
    for g in ("disclosed", "fresh"):
        print(g, {k:sum(r[k] for r in rows if r["group"] == g) for k in list(rows[0])[2:]})
    with Path(sys.argv[2]).open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
