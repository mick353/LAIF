"""Compare original anchors, obligation-linked expansions, control windows and event challenges."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"provision-study-20261228"))
import compare as study
from scripts import laif_evidence_chain as chain
from scripts import laif_reader_eval as ev
import proof
import run_events


def recover(text, base):
    index = chain.Index(text)
    recovered, control = [], []
    for w in base["witnesses"]:
        a, b = w["start"], w["end"]
        ids = list(index.ctx.overlaps(a, b))
        spans = [(a, b)]
        for i in ids:
            unit = index.units[i]
            spans.append((unit["start"], unit["end"]))
        links, _ = index.dependencies(ids)
        for link in links:
            if any(r["kind"] in ("governing wording", "list member", "after list") for r in link["reasons"]):
                spans.append((link["start"], link["end"]))
        expanded = ev.merged(spans)
        for x, y in expanded:
            recovered.append(dict(start=x, end=y, quote=text[x:y], polarity=w["polarity"]))
        n = sum(y-x for x, y in expanded)
        x = max(0, min(len(text)-n, a-(n-(b-a))//2))
        control.append(dict(start=x, end=x+n, quote=text[x:x+n], polarity=w["polarity"]))
    return [dict(base, witnesses=proof.group(spans, text)) for spans in [recovered, control]]


def reference(row, key):
    evs = next((a["evidence"] for a in row["labels"] if a["label"] == ev.gold_label(row)
                and a.get("evidence")), {})
    return [{i for w in group for i in range(w["start"], w["end"])} for group in evs.get(key, [])]


def overlap(row, pred):
    # Best single reference alternative per side, consistent with the scorer.
    total = good = 0
    for key in ["support", "contrary"]:
        hits = {i for w in pred["witnesses"] if w["polarity"] == key for i in range(w["start"], w["end"])}
        good += max((len(s & hits) for s in reference(row, key)), default=0)
        total += len(hits)
    return total, good


def arms(text, base, event):
    linked, control = recover(text, base)
    yield "base", base
    yield "connected", linked
    yield "control", control
    if event is not None:
        disagree = event["label"] != base["label"]
        hold = dict(base, label="REVIEW", witnesses=[]) if disagree else base
        if event["label"] == "UNAVAILABLE":
            hold = event
        combined = base if disagree else dict(base, witnesses=proof.group(base["witnesses"]+event["witnesses"], text))
    else:
        event = hold = combined = base
    yield "replace", event
    yield "hold", hold
    yield "agree_evidence", combined


def measure(root, directory, output):
    triggered = {uid for uid, _, _ in run_events.stream(root, "changes")}
    if len(triggered) != 49:
        raise ValueError("Changed trigger population.")
    records = []
    for row, text, base in study.records(root):
        key = row["id"]
        event = None
        if key in triggered:
            event = json.loads((directory/f"changes-{key}.json").read_bytes())
            if event["id"] != key or event["component"] != row["component"] or event["input_sha256"] != row["input_sha256"]:
                raise ValueError("Wrong result.")
            triggered.remove(key)
        rec = dict(id=key, component=row["component"], source=row["input_sha256"], expected=ev.gold_label(row),
                   challenged=int(event is not None))
        for tag, pred in arms(text, base, event):
            metrics = ev.score_row(row, text, pred)
            if metrics["issues"] and pred["label"] != "UNAVAILABLE":
                raise ValueError(metrics["issues"])
            if not all(s["exact"] for s in metrics["witnesses"]):
                raise ValueError("Inexact selection.")
            size, hits = overlap(row, pred)
            rec.update({tag: metrics["predicted"], tag+"_complete": int(metrics["grounded"]),
                        tag+"_chars": size, tag+"_overlap": hits})
        records.append(rec)
    if len(records) != 248 or triggered:
        raise ValueError("Incomplete replay.")
    with output.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    for tag in ("base", "connected", "control", "replace", "hold", "agree_evidence"):
        firms = [r for r in records if r[tag] in ev.DECISIVE]
        print(tag, "right", sum(r["expected"] == r[tag] for r in records), "bad firm",
              sum(r[tag] != r["expected"] for r in firms), len(firms), "review",
              sum(r[tag] == "REVIEW" for r in records), "complete, chars, overlap",
              *(sum(r[tag+"_"+k] for r in records) for k in ("complete", "chars", "overlap")))


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
