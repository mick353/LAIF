"""Score locked rankings offline. Never invoke the encoder or infer a decision."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts import laif_document_reasoning as review
from scripts import laif_semantic_candidates as ranking


def index(rows):
    result = {}
    for row in rows:
        key = row["id"], row["component"]
        if key in result:
            raise ValueError("Duplicate record.")
        result[key] = row
    return result


def read(path):
    return index(map(json.loads, path.read_bytes().splitlines()))


def targets(text, reference):
    if review.digest(text) != reference["input_sha256"]:
        raise ValueError("Input changed.")
    required = []
    for span in reference["mandatory"]:
        a, b = span["start"], span["end"]
        if not 0 <= a < b <= len(text) or review.digest(text[a:b]) != span["sha256"]:
            raise ValueError("Reference changed.")
        chars = {i for i in range(a, b) if not text[i].isspace()}
        if not chars:
            raise ValueError("Empty reference span.")
        required.append(chars)
    if not required:
        raise ValueError("No mandatory spans.")
    return required


def views(ctx, order, limit):
    units = ctx.units
    def letters(i):
        return range(units[i]["start"], units[i]["end"])
    raw, linked, paired = set(), set(), set()
    for i in order[:3]:
        raw.update(letters(i))
        u = units[i]
        for part in ctx.inspect(u["start"], u["end"])["parts"]:
            linked.update(letters(part["unit"]))
    ranked = set(order)
    for i in order + [j for j in range(len(units)) if j not in ranked]:
        paired.update(letters(i)[:limit-len(paired)])
        if len(paired) == limit:
            break
    if len(paired) != limit:
        raise ValueError("Volume control failed.")
    return {"first": raw, "linked": linked, "half": paired}


def measure(directory, output):
    items = index(ranking.records(directory/"inputs.jsonl"))
    refs = read(directory/"private/references.jsonl")
    sources = json.loads((directory/"private/sources.json").read_bytes())
    predictions = read(output)
    if items.keys() != refs.keys() or items.keys() != predictions.keys():
        raise ValueError("Input, reference and prediction IDs differ.")
    for key, row in items.items():
        pred, ref = predictions[key], refs[key]
        packet = ranking.bind(row, pred)
        ctx = review.Context(packet)
        text = row["text"]
        limit = min((len(text)+1)//2, sum(u["end"]-u["start"] for u in ctx.units))
        expected = targets(text, ref)
        mandatory = set.union(*expected)
        methods = {"source": list(range(len(ctx.units))), **pred["rankings"]}
        for method, ids in methods.items():
            for view, shown in views(ctx, ids, limit).items():
                yield dict(id=key[0], component=key[1], publisher=sources[ref["source"]]["publisher"],
                           method=method, view=view, required=len(expected),
                           covered=sum(s <= shown for s in expected), all_required=int(mandatory <= shown),
                           shown=len(shown), required_chars=len(mandatory), overlap=len(shown & mandatory),
                           length=len(text), units=len(ctx.units), ranked=len(ids))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("rankings", type=Path)
    parser.add_argument("--expected", required=True, help="SHA-256 of the frozen rankings.")
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args()
    if sha256(args.rankings.read_bytes()).hexdigest() != args.expected.lower():
        raise ValueError("Different ranking file.")
    rows = list(measure(args.directory, args.rankings))
    with args.csv.open("x", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("order view spans all_rows shown_chars overlap_chars")
    for method, view in dict.fromkeys((r["method"], r["view"]) for r in rows):
        group = [r for r in rows if (r["method"], r["view"]) == (method, view)]
        print(method, view, *(sum(r[k] for r in group) for k in ("covered", "all_required", "shown", "overlap")))


if __name__ == "__main__":
    main()
