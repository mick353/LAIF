"""How often are complete reference spans visible for a correct label? No decision or citation changes."""
import sys
from pathlib import Path
from score import cases, compare, ev, load, records, reference, verify_locks, write
from scripts import laif_citation_review as cr


def measure(row, text, pred):
    score = ev.score_row(row, text, pred)
    if score["issues"] or any(not w["exact"] for w in score["witnesses"]):
        raise ValueError("Not a valid reading")
    idx = cr.chain.Index(text)
    selected = [dict(w, direction="EXPLICIT" if w["polarity"] == "support" else "CONTRARY")
                for w in pred["witnesses"]]
    result = cr.audit(idx, selected)
    flags = {w["role"] for side in result["sides"] for w in side["outside"]}
    report = dict(id=row["id"], component=row["component"], label=int(score["match"]),
                  required=int(score["expected"] in ev.DECISIVE), original=int(score["grounded"]),
                  roles=" ".join(sorted(flags)), shared=int(any(s["shared"] for s in result["sides"])))
    shown, nearby, linked = [], [], []
    for side in result["sides"]:
        key = "support" if side["direction"] == "EXPLICIT" else "contrary"

        def add(target, spans):
            target.extend(dict(start=a, end=b, polarity=key, quote=text[a:b]) for a, b in spans)

        add(shown, side["display"])
        # Add as many unique characters per side, expanding symmetrically from the citations.
        budget = sum(b-a for a, b in side["display"])
        positions = {i for a, b in side["cited"] for i in range(a, b)}
        ends = sorted([(a-1, -1) for a, b in side["cited"]]+[(b, 1) for a, b in side["cited"]])
        while len(positions) < budget:
            if not ends:
                raise ValueError("Control budget")
            for i, _ in ends:
                if 0 <= i < len(text) and len(positions) < budget:
                    positions.add(i)
            ends = [(i+s, s) for i, s in ends if 0 <= i+s < len(text)]
        add(nearby, ev.merged((i, i+1) for i in positions))
        parts = list(side["cited"])
        for a, b in side["cited"]:
            for p in idx.ctx.inspect(a, b)["parts"]:
                unit = idx.units[p["unit"]]
                parts.append((unit["start"], unit["end"]))
        add(linked, cr.merge(parts, text))
    for name, spans in (("linked", linked), ("visible", shown), ("control", nearby)):
        view = ev.score_row(row, text, dict(pred, witnesses=spans))
        report[name] = int(view["grounded"])
        report[name+"_size"] = sum(w["end"]-w["start"] for w in spans)
    if report["visible_size"] != report["control_size"]:
        raise ValueError("Different budgets")
    return report


def run(root, out):
    verify_locks(root/"authority-30")
    rows = [dict(sample="development", **measure(*r)) for r in compare.records(root)]
    work = root/"authority-30"
    for group, folder in (("fresh", "blind"), ("transfer", "sector")):
        for name in ("a", "b"):
            refs = records(work/group/f"private/{name}.jsonl")
            for uid, component, text in cases(root, group):
                pred = load(work/folder/group/uid/"default/prediction.json")
                row = reference(uid, component, text, refs[uid])
                rows.append(dict(sample=group+"-"+name, **measure(row, text, pred)))
    for sample in dict.fromkeys(r["sample"] for r in rows):
        data = [r for r in rows if r["sample"] == sample]
        print(sample, {k:sum(int(bool(r[k])) if k == "roles" else r[k] for r in data)
                       for k in list(data[0])[3:]})
    write(out, rows)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
