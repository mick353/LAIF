"""Run only after saving and replaying predictions. Keep the two references separate."""
import argparse
from pathlib import Path
import trial
import score
import stats
from run import cases, mb, matrix
from score import ev, load, reference, records, write

HERE = Path(__file__).resolve().parent


def verified(root, group):
    previous = root/"authority-30"
    if group == "prior":
        score.verify_locks(previous)
        sources = score.records_csv(HERE.parent/"attrition-28b/rows.csv")
        for row, text, default in score.compare.records(root):
            if row["component"] in matrix.COLUMNS.values():
                uid = row["id"]
                decision = score.new_prediction(previous/"decision/development", uid, row["component"], text)
                yield "historical", sources[uid]["document"], row, text, default, decision
        for uid, c, text in cases(root, "previous"):
            folder = root/"reasoning-28b/fresh"
            ref = records(folder/"private/references.jsonl")[uid]
            source = load(folder/"private/sources.json")[ref["source"]]["publisher"]
            base = load(folder.parent/"baseline"/uid/"prediction.json")
            decision = score.new_prediction(previous/"decision/previous", uid, c, text)
            yield "historical", source, reference(uid, c, text, ref), text, base, decision
        packs = [(previous/"fresh", previous/"blind/fresh"), (previous/"transfer", previous/"sector/transfer")]
    else:
        packs = [(root/"scope-follow/fresh", root/"scope-follow/blind/blind")]
    for folder, output in packs:
        sources = load(folder/"private/sources.json")
        inputs = records(folder/"inputs.jsonl")
        for key in ("a", "b"):
            refs = records(folder/f"private/{key}.jsonl")
            if inputs.keys() != refs.keys() or inputs.keys() != sources.keys():
                raise ValueError("Missing reference")
            for uid, item in inputs.items():
                c, text = item["component"], item["text"]
                info = sources[uid]
                page = (folder/info["page"]).resolve()
                if not page.is_relative_to((folder/"private").resolve()):
                    raise ValueError("Out-of-scope source")
                raw = page.read_bytes()
                if (mb.sha(raw) != info["page_sha256"] or mb.sha(text.encode()) != info["passage_sha256"]
                        or raw.decode()[info["start"]:info["end"]] != text):
                    raise ValueError("Source page mismatch")
                default = load(output/uid/"default/prediction.json")
                if folder.parent == previous and folder.name == "fresh":
                    decision = score.new_prediction(previous/"decision/fresh", uid, c, text)
                else:
                    decision = load(output/uid/"decision/prediction.json")
                yield key, info["publisher"], reference(uid, c, text, refs[uid]), text, default, decision


def assess(row, text, pred):
    uid, component = row["id"], row["component"]
    if (pred.get("id", uid) != uid or pred["component"] != component
            or pred["input_sha256"] != row["input_sha256"]):
        raise ValueError("Wrong answer")
    result = ev.score_row(row, text, pred)
    label = result["predicted"]
    if ((result["issues"] and pred["label"] != "UNAVAILABLE")
            or any(not w["exact"] for w in result["witnesses"])
            or (label in ev.DECISIVE and {w["polarity"] for w in pred["witnesses"]} != ev.POLARITIES[label])):
        raise ValueError("Invalid answer")
    chars = sum(w["end"]-w["start"] for w in score.joined(text, pred["witnesses"], False))
    return dict(id=uid, component=component, expected=result["expected"], predicted=label,
                exact=int(result["match"]), wrong=int(result["wrong_firm"]), firm=int(label in ev.DECISIVE),
                target=int(result["expected"] in ev.DECISIVE), complete=int(result["grounded"]),
                chars=chars, input_sha256=row["input_sha256"])


def rows(root, group):
    path = root/"scope-follow"/("development" if group == "prior" else "blind")/group
    for ref, source, row, text, default, decision in verified(root, group):
        uid = row["id"]
        roles = load(path/uid/"roles/prediction.json")
        other = root/"scope-follow/typed/prior" if group == "prior" else path
        frames = load(other/uid/"frames/prediction.json")
        methods = dict(default=default, decision=decision, roles=roles, frames=frames)
        for method, pred in methods.items():
            yield dict(group=ref, source=source, method=method, **assess(row, text, pred))


def summary(data):
    for ref in dict.fromkeys(r["group"] for r in data):
        base = stats.index(data, ref, "default")
        groups = {"all": set(base)}
        if ref != "historical":
            other = stats.index(data, "a" if ref == "b" else "b", "default")
            groups["agreed"] = {k for k in base if base[k]["expected"] == other[k]["expected"]}
        for key in ("component", "source"):
            for val in sorted({r[key] for r in base.values()}):
                groups[val] = {k for k in base if base[k][key] == val}
        for method in dict.fromkeys(r["method"] for r in data):
            subset = stats.index(data, ref, method)
            if base.keys() != subset.keys():
                raise ValueError("Unpaired answers")
            for name, ids in groups.items():
                yield dict(reference=ref, subset=name, method=method, **stats.measures(base, subset, ids))


def main(root, group, out):
    result = list(rows(root, group))
    if len({r["id"] for r in result}) != (63 if group == "prior" else 24):
        raise ValueError("Wrong denominator")
    totals = list(summary(result))
    stats.agreement(result)
    out.mkdir(exist_ok=False)
    write(out/"rows.csv", result)
    write(out/"summary.csv", totals)
    for r in totals:
        if r["subset"] in ("all", "G.1.0"):
            print(*(r[k] for k in ("reference", "subset", "method", "n", "exact", "wrong", "firm",
                                    "complete", "target", "gains", "losses", "chars")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("group", choices=["prior", "blind"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.root, args.group, args.out)
