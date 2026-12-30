"""Post-hoc evidence test. Hold the decision fixed and compare additions at identical per-side cost."""
from pathlib import Path
import sys
from measure import verified, assess, score, load, check_lock, write, ev


def indices(prediction, side):
    return {i for w in prediction["witnesses"] if w["polarity"] == side for i in range(w["start"], w["end"])}


def around(length, anchors, budget):
    """Nearest available characters, resolving distance ties by source order."""
    if not anchors or not len(anchors) <= budget <= length:
        raise ValueError("Invalid anchor budget")
    points = set(anchors)
    frontier = set(points)
    while len(points) < budget:
        layer = {j for i in frontier for j in (i-1, i+1) if 0 <= j < length} - points
        if not layer:
            raise ValueError("Exhausted source")
        points.update(sorted(layer)[:budget-len(points)])
        frontier = layer
    return points


def match(text, base, supplement):
    merged, control = [], []
    for side in ("support", "contrary"):
        initial = indices(base, side)
        if not initial:
            continue
        extended = initial | indices(supplement, side)
        for output, positions in ((merged, extended), (control, around(len(text), initial, len(extended)))):
            for a, b in ev.merged((i, i+1) for i in positions):
                output.append(dict(start=a, end=b, quote=text[a:b], polarity=side))
    return dict(base, witnesses=merged), dict(base, witnesses=control)


def compare(root, group):
    work = root/"scope-follow"
    check_lock(work, group)
    folder = work/{"prior": "ordered/prior", "blind": "blind/blind", "followup": "check/followup"}[group]
    for ref, source, row, text, base, _ in verified(root, group):
        uid = row["id"]
        other = load(folder/uid/"named/prediction.json")
        assess(row, text, other)
        # Only ask whether a second reader citing the same direction
        # can fill missing wording. Never turn context into a new verdict.
        union, nearby = match(text, base, other)
        scores = [assess(row, text, v) for v in (base, union, nearby)]
        if scores[1]["chars"] != scores[2]["chars"]:
            raise ValueError("Unequal budgets")
        yield dict(group=ref, id=uid, component=row["component"], correct=scores[0]["exact"],
                   target=scores[0]["target"], original=scores[0]["complete"],
                   extended=scores[1]["complete"], nearby=scores[2]["complete"],
                   cost=scores[0]["chars"], extended_cost=scores[1]["chars"])


def main(root, group, path):
    rows = list(compare(root, group))
    write(path, rows)
    for key in dict.fromkeys(r["group"] for r in rows):
        data = [r for r in rows if r["group"] == key]
        print(key, {k: sum(r[k] for r in data) for k in list(data[0])[3:]})


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
