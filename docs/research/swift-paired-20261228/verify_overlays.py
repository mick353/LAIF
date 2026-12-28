"""Verify the research overlays using only retained private inputs and sealed model calls."""
import argparse
import csv
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "swift-honesty-20261228"))
import reader_run as run
from scripts import laif_scope_windows as windows
import challenge
import dual
import evidence_view
import proof
import reconstruct
import relationship
import summary


def read(path):
    return json.loads(path.read_bytes())


def check(valid, message):
    if not valid:
        raise ValueError(message)


def prediction(row, text, path, model, archive, runtime):
    replay = windows.WindowReplay(archive)
    check(replay._identity == runtime, "Different model or runtime configuration.")
    try:
        receipt = run.whole(model, path, row["component"], replay)
        result = run.bench.to_prediction(row, text, receipt)
    except (ValueError, run.mb.BackendError) as exc:
        result = {k: row[k] for k in ("component", "id", "input_sha256")}
        result["error"] = type(exc).__name__ + ": " + str(exc)
    check(replay.used == replay.records.keys(), "Unused recorded responses.")
    return result


def replay(directory):
    info = read(HERE/"metrics.json")
    with (HERE/"scores.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    check(summary.report(rows) == (HERE/"RESULTS.md").read_text(encoding="utf8"), "Results changed.")
    indexed = {(r["round"], r["id"]): r for r in rows}
    for name, (folder, packet) in run.R.items():
        # Repoint the historical folder names to the selected evidence directory.
        source = directory / folder.name
        paths = [source/packet, source/"blind/inputs.jsonl"]
        frozen = info["packets"][name]
        check([sha256(p.read_bytes()).hexdigest() for p in paths] == frozen[:2], "Packet or texts changed.")
        texts = {a["id"]: a["text"] for a in run.ev.read_jsonl(paths[1])}
        original = read(paths[0])
        run.ev.validate_packet(original, texts)
        for row in original["rows"]:
            uid = row["id"]
            published = indexed.pop((name, uid))
            text = texts[uid]
            view = evidence_view.evidence_view(row, text)
            check(published["expected"] == run.ev.gold_label(row) and published["component"] == row["component"]
                  and published["input_sha256"] == row["input_sha256"], "Input changed.")
            pair = directory / "paired28" / name / uid
            path = pair / (uid+".txt")
            check(path.read_bytes() == text.encode(), "Source changed.")
            default = read(pair/"checked-linked-operations.json")["pred"]
            candidate = read(pair/"checked-rule-branches.json")["pred"]
            for pred in (default, candidate):
                proof.verify(pred, text)
            methods = [
                ("reconstruction", reconstruct.read_with_backend, "independent", "defer", "supplement"),
                ("crosscheck", challenge.read_with_backend, "challenge", "challenged", "expanded"),
                ("relationships", partial(relationship.check_claims, predictions=[default, candidate]),
                 "relationship", "verified_only", "linked"),
                ("dualproof", dual.read_with_backend, "dual", "dual_agreement", "dual_evidence")]
            results = {"default": default, "candidate": candidate}
            for stage, model, tag, strict, extra in methods:
                location = directory / "takeover28" / stage / name / uid
                pred = prediction(row, text, path, model, location/"new.jsonl", info["runtime"])
                check(pred == read(location/"output.json"), "Replay differs for "+uid+" "+stage)
                results[tag] = pred
                for arm in (strict, extra):
                    results[arm] = pred if pred.get("error") else proof.overlay(
                        default, pred, text, defer_disputes=arm == strict)
            for tag, pred in results.items():
                score = run.ev.score_row(row, text, pred)
                score["alternative_complete"] = evidence_view.complete(view, score, text)
                for k in ("match", "predicted", "grounded", "wrong_firm", "alternative_complete"):
                    check(str(score[k]) == published[tag+"_"+k], f"Mismatch in {name} {uid} {tag} {k}")
        print(name, len(original["rows"]), "rows verified")
    check(not indexed, "Unexpected records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    replay(parser.parse_args().evidence)
