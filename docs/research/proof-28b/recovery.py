"""Ablate evidence recovery. Earlier proposals are diagnostic only, never accepted as facts."""
from pathlib import Path
import csv
import sys
import measure
from measure import chain, ev, proof, study

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"attrition-28b"))
import audit


def additions(text, packet, base, stages):
    for kind, keys in (("unit", ()), ("checked", ("checked",)),
                       ("prior", ("prior", "earlier")), ("pool", ("pool", "earlier"))):
        selected = list(base["witnesses"])
        for k in keys:
            for w in stages[k]:
                if (w["polarity"] in ev.POLARITIES.get(base["label"], ())
                        and not any(other["polarity"] != w["polarity"] and
                                    max(w["start"], other["start"]) < min(w["end"], other["end"])
                                    for other in base["witnesses"])):
                    selected.append(w)
        if kind != "unit":
            yield kind, proof.group(selected, text)
        extended = selected.copy()
        for w in selected:
            for j in packet.ctx.overlaps(w["start"], w["end"]):
                unit = packet.units[j]
                a, b = unit["start"], unit["end"]
                extended.append(dict(start=a, end=b, quote=text[a:b], polarity=w["polarity"]))
        yield kind+"_full", proof.group(extended, text)


def run(root, path):
    groups = audit.clusters(root)
    results = []
    for row, text, base in study.records(root):
        key = row["id"]
        name, group, _, _ = groups[key]
        pair = root/"paired28"/name/key
        stages, _, _ = audit.replay(pair/(key+".txt"), pair/"checked-linked-operations.jsonl", row, text, base)
        entry = {"id": key, "group": group}
        for tag, spans in additions(text, chain.Index(text), base, stages):
            prediction = dict(base, witnesses=spans)
            result = ev.score_row(row, text, prediction)
            if result["issues"] or not all(w["exact"] for w in result["witnesses"]):
                raise ValueError(key)
            size, hits = measure.overlap(row, prediction)
            entry.update({tag: int(result["grounded"]), tag+"_size": size, tag+"_hits": hits})
        results.append(entry)
    with path.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print({k:sum(r[k] for r in results) for k in list(results[0])[2:]})


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
