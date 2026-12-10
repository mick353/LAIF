"""Reproduce the application reader's reference-agreement cross-tab on released round one."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import laif_reader_eval as ev
from scripts.laif_reader_dev_eval import PACKETS

SCORED = ROOT / ".local-evidence/reader-functional-20261210"
PREDICTIONS = "e0c2c6955fc38ac6f6cd8458857fe82a633a546c669cd040292505ffb2e145b0"


def checked(path, digest):
    raw = path.read_bytes()
    if ev.sha(raw) != digest:
        raise ValueError(f"{path.name} differs from the registered file.")
    return raw


def stats(rows):
    scores = ev.summarize(rows)
    return {"n": len(rows), **{k: [scores[k]["k"], scores[k]["n"]] for k in
            ("exact_match_rate", "wrong_firm_rate", "decisive_recall", "not_stated_precision")}}


def audit():
    spec = PACKETS["r1"]
    folder = spec["dir"]
    seals = json.loads((folder / "seal-adjudicated.json").read_bytes())
    first = json.loads(checked(folder / "packet-source.json",
                               "62a27c537b03c26b49d4fa1147624b368657e314cf64d9f4a58412ce12528c06"))
    second = [json.loads(l) for l in checked(folder / "annotator-2.jsonl", seals["annotator_2_sha256"]).splitlines()]
    rulings = json.loads(checked(folder / "adjudication.json", seals["adjudication_sha256"]))
    packet = json.loads(checked(spec["packet"], spec["digest"]))
    text_path = ROOT / ".local-evidence/reader-dev/r1/texts.jsonl"
    texts = {r["id"]: r["text"] for r in (json.loads(l) for l in checked(text_path, spec["texts_sha256"]).splitlines())}
    prediction_path = SCORED / "r1-application-replay.jsonl"
    checked(prediction_path, PREDICTIONS)
    result = ev.evaluate(spec["packet"], text_path, prediction_path, spec["digest"])
    if result != json.loads((SCORED / "r1-application-replay.json").read_bytes()):
        raise ValueError("Saved study score differs from independent re-scoring.")
    agreements, errors, atom_counts = {}, [], Counter()
    for a, b, r, scored in zip(first["rows"], second, packet["rows"], result["rows"], strict=True):
        item = r["id"]
        marks = r["labels"]
        if not (a["id"] == b["id"] == scored["id"] == item
                and (a["expected"], a["gold"]) == (marks[0]["label"], marks[0]["evidence"])
                and (b["label"], b["evidence"]) == (marks[1]["label"], marks[1]["evidence"])):
            raise ValueError(f"{item}: original marks differ from the adjudicated packet.")
        for annotation in marks:
            for alternatives in annotation["evidence"].values():
                for alternative in alternatives:
                    for atom in alternative:
                        start, end = atom["start"], atom["end"]
                        text = texts[item]
                        if not 0 <= start < end <= len(text) or ev.sha(text[start:end].encode()) != atom["sha256"]:
                            raise ValueError(f"{item}: an annotated quotation does not match its source.")
                        atom_counts[annotation["annotator"]] += 1
        agreed = a["expected"] == b["label"]
        if (not agreed) != (item in rulings) or (not agreed and rulings[item]["label"] != scored["expected"]):
            raise ValueError(f"{item}: disagreement or ruling differs from its recorded disposition.")
        agreements[item] = agreed
        if not scored["match"]:
            errors.append({"id": item, "component": r["component"], "annotator_1": a["expected"],
                           "annotator_2": b["label"], "final": scored["expected"], "reader": scored["predicted"]})
    rows = result["rows"]
    affected = {r["component"] for r in errors}
    same_component_correct = [r for r in rows if r["component"] in affected and r["match"]]
    return {"packet_sha256": spec["digest"], "prediction_sha256": PREDICTIONS,
            "verified_marked_atoms": dict(atom_counts), "all": stats(rows),
            "agreed": stats([r for r in rows if agreements[r["id"]]]),
            "disagreed": stats([r for r in rows if not agreements[r["id"]]]),
            "same_component_correct_controls": [r["id"] for r in same_component_correct],
            "errors": errors}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
