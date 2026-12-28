"""Offline comparison. Reuse the checks from the preceding visibility study."""
from hashlib import sha256
from collections import Counter
import csv
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"swift-paired-20261228"))
import verify_overlays as study
from scripts import laif_document_reasoning as review
from scripts import laif_reader_eval as ev
from scripts import laif_reading_context as view
import proof


def records(directory):
    for n, (folder, name) in study.run.R.items():
        source = directory / folder.name
        paths = [source/name, source/"blind/inputs.jsonl"]
        frozen = study.read(study.HERE/"metrics.json")["packets"][n]
        study.check([sha256(p.read_bytes()).hexdigest() for p in paths] == frozen[:2], "Inputs changed.")
        packet = study.read(paths[0])
        texts = {row["id"]: row["text"] for row in ev.read_jsonl(paths[1])}
        ev.validate_packet(packet, texts)
        for row in packet["rows"]:
            uid = row["id"]
            text = texts[uid]
            pair = directory / "paired28" / n / uid
            path = pair/(uid+".txt")
            study.check(path.read_bytes() == text.encode(), "Source changed.")
            receipt = study.read(directory/"takeover28"/"traces"/n/(uid+".json"))
            view.verified_parts(path, receipt, pair/"checked-linked-operations.jsonl")
            base = study.read(pair/"checked-linked-operations.json")["pred"]
            study.check(study.run.bench.to_prediction(row, text, receipt)==base, "Prediction changed.")
            yield row, text, base


def measure(row, text, base):
    packet = review.analyse(text)
    review.verify(text, packet)
    ctx = review.Context(packet)
    units = packet["units"]
    pairs = {"support": [], "contrary": []}
    linked, adjacent = list(base["witnesses"]), []
    limited = False
    for w in base["witnesses"]:
        a, b, side = w["start"], w["end"], w["polarity"]
        pairs[side].extend(ctx.overlaps(a, b))
        result = ctx.inspect(a, b)
        limited |= bool(result["gaps"])
        extra = 0
        for part in result["parts"]:
            u = units[part["unit"]]
            x, y = u["start"], u["end"]
            extra += y-x-max(0, min(b, y)-max(a, x))
            linked.append(dict(start=x, end=y, quote=text[x:y], polarity=side))
        x = max(0, a-extra//2)
        y = min(len(text), b+extra-(a-x))
        x = max(0, y-(b-a+extra))
        adjacent.append(dict(start=x, end=y, quote=text[x:y], polarity=side))
    hold = base["label"] == "MIXED" and not any(
        i != j and review.same_operation(text, units[i], units[j])
        for i in pairs["support"] for j in pairs["contrary"])
    simulated = dict(base, label="REVIEW", witnesses=[]) if hold else base
    metrics = dict(id=row["id"], component=row["component"], source=review.digest(text),
                   expected=ev.gold_label(row), default=base["label"], simulated=simulated["label"],
                   gaps=int(limited))
    for tag, spans in (("selected", base["witnesses"]), ("linked", linked), ("adjacent", adjacent)):
        # Only selected spans are evidence. Other arms measure visibility.
        merged = proof.group(spans, text) if tag != "selected" else spans
        score = ev.score_row(row, text, dict(base, witnesses=merged))
        study.check(not score["issues"] and all(w["exact"] for w in score["witnesses"]), "Invalid spans")
        metrics[tag] = int(score["grounded"])
        metrics[tag+"_chars"] = len({i for w in merged for i in range(w["start"], w["end"])})
    return metrics, ev.score_row(row, text, base), ev.score_row(row, text, simulated)


def interval(rows, key):
    counts = Counter()
    totals = Counter()
    for row in rows:
        if row["expected"] in ev.DECISIVE:
            counts[row["source"]] += row["linked"]-row[key]
            totals[row["source"]] += 1
    rng = random.Random(42)
    scores = []
    for _ in range(5000):
        sample = rng.choices(list(counts), k=len(counts))
        scores.append(sum(counts[k] for k in sample)/sum(totals[k] for k in sample))
    return [round(sorted(scores)[i], 4) for i in (125, 4874)]


def main(root, output):
    rows, base, simulated = zip(*(measure(*r) for r in records(root)))
    study.check(len(rows) == 248, "Incomplete comparison")
    with output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(set(r["source"] for r in rows)), "distinct inputs")
    for arm in (base, simulated):
        print(json.dumps(ev.summarize(arm)))
    for key in ("selected", "linked", "adjacent"):
        print(key, sum(r[key] for r in rows), sum(r[key+"_chars"] for r in rows),
              "linked delta interval", interval(rows, key))
    print("Gaps", sum(r["gaps"] for r in rows))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
