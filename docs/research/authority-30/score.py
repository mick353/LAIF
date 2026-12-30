"""Replay recorded calls first. Compare the frozen samples with LAIF's unchanged scorer."""
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import sys

from run import cases, matrix, mb, HERE
from scripts import laif_reader_eval as ev
sys.path.insert(0, str(HERE.parent/"provision-study-20261228"))
import compare


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=matrix.unique)


def records(path):
    rows = {}
    for line in path.read_bytes().splitlines():
        r = json.loads(line, object_pairs_hook=matrix.unique)
        if r["id"] in rows:
            raise ValueError("Duplicate row")
        rows[r["id"]] = r
    return rows


def joined(text, spans, whitespace):
    """Merge overlap within each side. Optionally close only Unicode whitespace."""
    result = []
    for side in ("support", "contrary"):
        ordered = sorted((x["start"], x["end"]) for x in spans if x["polarity"] == side)
        merged = []
        for a, b in ordered:
            if merged and (a <= merged[-1][1] or whitespace and text[merged[-1][1]:a].isspace()):
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        result.extend(dict(start=a, end=b, polarity=side, quote=text[a:b]) for a, b in merged)
    return result


def arms(text, default, alternative):
    yield "default", default
    yield "joint", alternative
    yield "spacing", dict(default, witnesses=joined(text, default["witnesses"], True))
    agree = default["label"] == alternative["label"]
    extra = alternative["witnesses"] if agree else []
    yield "add", dict(default, witnesses=joined(text, default["witnesses"]+extra, False))
    yield "hold", (default if agree else alternative if "error" in alternative else
                   dict(default, label="REVIEW", witnesses=[]))


def reference(uid, component, text, ann):
    digest = mb.sha(text.encode())
    if (ann.get("id") != uid or ann.get("component", component) != component
            or ann.get("input_sha256", digest) != digest or ann["label"] not in ev.LABELS):
        raise ValueError("Reference identity changed")
    required = defaultdict(list)
    for w in ann["mandatory"]:
        side, a, b = w["polarity"], w["start"], w["end"]
        if side == "context" and ann["label"] == "UNRESOLVED":
            continue
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text)
                or not text[a:b].strip() or ("sha256" in w and w["sha256"] != mb.sha(text[a:b].encode()))):
            raise ValueError("Invalid evidence coordinates")
        required[side].append(dict(start=a, end=b))
    if set(required) != ev.POLARITIES[ann["label"]]:
        raise ValueError("Missing or wrong direction")
    return dict(id=uid, component=component, input_sha256=digest,
                labels=[dict(label=ann["label"], evidence={k: [v] for k, v in required.items()})])


def new_prediction(out, uid, component, text):
    raw = load(out/uid/"matrix/prediction.json")
    if (raw["id"], raw["input_sha256"]) != (uid, mb.sha(text.encode())):
        raise ValueError("Wrong prediction")
    return raw["answers"][component] if "answers" in raw else dict(raw, component=component)


def evaluate(group, row, text, old, new, publisher):
    for name, pred in arms(text, old, new):
        result = ev.score_row(row, text, pred)
        if ((result["issues"] and pred["label"] != "UNAVAILABLE") or
                any(not w["exact"] for w in result["witnesses"])):
            raise ValueError("Bad prediction")
        expected = result["expected"]
        label = result["predicted"]
        if (label in ev.DECISIVE and {w["polarity"] for w in pred["witnesses"]} != ev.POLARITIES[label]):
            raise ValueError("Incomplete direction")
        chars = sum(w["end"]-w["start"] for w in joined(text, pred["witnesses"], False))
        yield dict(group=group, id=row["id"], source=publisher, component=row["component"], method=name,
                   expected=expected, predicted=label, exact=int(result["match"]), wrong=int(result["wrong_firm"]),
                   firm=int(label in ev.DECISIVE), target=int(expected in ev.DECISIVE),
                   complete=int(result["grounded"]), chars=chars, input_sha256=row["input_sha256"])


def development(root):
    directory = root/"authority-30/first/development"
    sources = records_csv(HERE.parent/"attrition-28b/rows.csv")
    for row, text, pred in compare.records(root):
        uid, component = row["id"], row["component"]
        active = component in matrix.COLUMNS.values()
        new = new_prediction(directory, uid, component, text) if active else pred
        yield from evaluate("development" if active else "unchanged", row, text, pred, new, sources[uid]["document"])


def records_csv(path):
    with path.open(encoding="utf8") as file:
        return {r["id"]: r for r in csv.DictReader(file)}


def transfer(root, group):
    previous = group == "previous"
    work = root/"authority-30"
    directory = root/"reasoning-28b/fresh" if previous else work/group
    out = work/("first" if previous else "blind")/group
    keys = (["references"] if previous else ["a", "b"])
    sources = load(directory/"private/sources.json")
    labels = {key: records(directory/f"private/{key}.jsonl") for key in keys}
    if not previous and any(len(r) != 16 for r in labels.values()):
        raise ValueError("Incomplete annotation")
    for uid, component, text in cases(root, group):
        base = (directory.parent/"baseline"/uid if previous else out/uid/"default")
        default = load(base/"prediction.json")
        new = new_prediction(out, uid, component, text)
        for key, values in labels.items():
            ann = values[uid]
            row = reference(uid, component, text, ann)
            source = sources[ann["source"] if previous else uid]["publisher"]
            yield from evaluate(group if previous else key, row, text, default, new, source)


def contrasts(root):
    work = root/"authority-30"
    refs = records(work/"pairs/private/key.jsonl")
    for uid, _, text in cases(root, "pairs"):
        for component in matrix.COLUMNS.values():
            target = refs[uid]["labels"][component]
            pred = new_prediction(work/"first/pairs", uid, component, text)
            if target not in ev.LABELS:
                raise ValueError("Bad contrast label")
            yield dict(id=uid, pair=refs[uid]["pair"], component=component, expected=target,
                       predicted=pred["label"], exact=int(pred["label"] == target))


def write(path, data):
    with path.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def report(rows):
    for method in dict.fromkeys(r["method"] for r in rows):
        data = [r for r in rows if r["method"] == method]
        stats = [sum(r[k] for r in data) for k in ("exact", "wrong", "firm", "complete", "target", "chars")]
        print(method, len(data), *stats, Counter(r["predicted"] for r in data))


if __name__ == "__main__":
    root, output = map(Path, sys.argv[1:3])
    output.mkdir(exist_ok=False)
    rows = list(development(root))
    if len(rows) != 248*5:
        raise ValueError("Missing development case")
    report([r for r in rows if r["group"] == "development"])
    report(rows)
    write(output/"development.csv", [r for r in rows if r["group"] == "development"])
    for group in ("previous", "fresh"):
        rows = list(transfer(root, group))
        write(output/(group+".csv"), rows)
        for key in sorted({r["group"] for r in rows}):
            print(key)
            report([r for r in rows if r["group"] == key])
    write(output/"contrasts.csv", list(contrasts(root)))
