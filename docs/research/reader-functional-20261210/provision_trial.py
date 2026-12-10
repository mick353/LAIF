"""Run or replay per-provision selection on nine disclosed datasets. Output contains no source passages."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import abc_transfer as abc
from scripts import laif_model_backend as mb
from scripts import laif_reader_benchmark as bench
from scripts import laif_reader_eval as ev
from scripts import laif_sentence_read as numbered

HERE = Path(__file__).resolve().parent
METHODS = ("operative-evidence", "checked-evidence", "per-provision-evidence", "per-provision-choices")


def load_group(key, evidence):
    dev = evidence / "reader-dev"
    prev = evidence / "reader-functional-20261210"
    older = evidence / "reader-clause-scope-20261210"
    if key in ("fresh", "prospective"):
        cases = "provision-transfer.jsonl" if key == "fresh" else "provision-choice-transfer.jsonl"
        inputs = [json.loads(line) for line in (HERE / cases).read_bytes().splitlines()]
        rows = [{"id": r["id"], "component": r["component"], "input_sha256": ev.sha(r["source"].encode()),
                 "labels": [{"label": r["expected"]}], "supporting_sentences": r["supporting_sentences"]}
                for r in inputs]
        return rows, {r["id"]: r["source"] for r in inputs}, {}
    if key in ("a", "b", "c"):
        rows, texts, _ = abc.enroll(key, evidence)
        base = evidence / "reader-abc-transfer-20261210" / key
        return rows, texts, {p: base / (p + ".records.jsonl") for p in METHODS[:2]}
    if key == "pairs":
        packet = older / "pairs" / "packet.json"
        inputs = packet.parent / "texts.jsonl"
    else:
        packet = (abc.ROOT / "docs/research/heldout-round-1/eval-packet-adjudicated.json" if key == "r1"
                  else dev / key / "eval-packet.json")
        inputs = dev / key / "texts.jsonl"
    checked = abc.read(prev / (key + "-checked-ollama.json"))
    raw = abc.bound(packet, checked["packet_sha256"])
    corpus = json.loads(raw)
    texts = {r["id"]: r["text"] for r in map(json.loads, inputs.read_bytes().splitlines())}
    ev.validate_packet(corpus, texts)
    return corpus["rows"], texts, {METHODS[0]: older / (key + "-operative-evidence-records.jsonl"),
                                   METHODS[1]: prev / (key + "-checked-records.jsonl")}


def execute(mode, folder, profile, rows, texts, prior):
    own = folder / (profile + ".records.jsonl")
    records = prior.get(profile, own)
    saved = folder / (profile + ".predictions.json")
    needs_model = mode == "run" and records == own and not records.exists()
    if records == own and records.exists() and not saved.exists():
        raise ValueError("A partial recording exists. Preserve it and choose a new run directory.")
    if needs_model:
        settings = {k: v for k, v in bench.reader.OPTIONS.items() if k != "num_predict"}
        model = mb.OllamaBackend(abc.MODEL, options=settings)
        cache = [prior["checked-evidence"]] if "checked-evidence" in prior else list(prior.values())
        reuse = mb.ReuseLocalAnswers(model, cache)
        backend = mb.RecordingBackend(reuse, records)
    else:
        backend = mb.ReplayBackend(records)
    if profile in METHODS[2:]:
        backend = bench.DistinctRequests(backend)
    identity = backend.identity()
    if (identity["model_digest"], identity["version"]) != (abc.WEIGHTS, "0.40.21"):
        raise ValueError("Original model or runtime identity differs")
    def predict(transport):
        return bench.run({"rows": rows}, texts, lambda path, cid: bench.PROFILES[profile](path, cid, transport))
    predictions = predict(backend)
    if needs_model and predictions != predict(mb.ReplayBackend(records)):
        raise ValueError("New live predictions differ from offline replay")
    data = bench.reader.encoded(predictions)
    if mode == "replay" or saved.exists():
        if data != saved.read_bytes():
            raise ValueError("Predictions differ from the archived run")
    else:
        saved.write_bytes(data)
    prior[profile] = records
    return predictions, ev.sha(data)


def verify_control(key, profile, predictions, evidence):
    if key in ("fresh", "prospective") or profile in METHODS[2:]:
        return
    if key in ("a", "b", "c"):
        source = evidence / "reader-abc-transfer-20261210" / key / (profile + ".predictions.json")
        earlier = abc.read(source)
    else:
        source = (evidence / "reader-clause-scope-20261210" / f"{key}-operative-evidence-replay.jsonl"
                  if profile == METHODS[0] else evidence / "reader-functional-20261210" / f"{key}-checked-replay.jsonl")
        earlier = [json.loads(line) for line in source.read_bytes().splitlines()]
    if predictions != earlier:
        raise ValueError(f"The {key} comparison differs from the original {profile} predictions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    subprocess.run(["git", "diff", "--quiet", "017f96dfb4fb5edadd504b12ec11c2ede4e882b0", "--",
                    "scripts", "laif_spec.py", "docs/research/reader-functional-20261210/provision-transfer.jsonl",
                    "docs/research/reader-functional-20261210/provision-choice-transfer.jsonl"],
                   cwd=abc.ROOT, check=True)
    args.output.mkdir(exist_ok=True, parents=True)
    tempfile.tempdir = str(args.output.resolve())
    report = {}
    for key in ("fresh", "r1", "d", "e", "pairs", "a", "b", "c", "prospective"):
        rows, texts, previous = load_group(key, args.evidence)
        folder = args.output / key
        folder.mkdir(exist_ok=True)
        roster = [[r["id"], r["component"], r["input_sha256"], ev.gold_label(r)] for r in rows]
        group = {"n": len(rows), "enrollment_sha256": ev.sha(bench.reader.encoded(roster)), "profiles": {}}
        report[key] = group
        for method in METHODS:
            predictions, digest = execute(args.action, folder, method, rows, texts, previous)
            verify_control(key, method, predictions, args.evidence)
            scores = abc.classified([{**r, "anchors": r.get("anchors", [])} for r in rows], texts, predictions)
            summary = abc.performance(scores)
            summary["prediction_sha256"] = digest
            records = previous[method].read_bytes()
            summary["record_sha256"] = ev.sha(records)
            summary["distinct_sealed_requests"] = len(records.splitlines())
            summary["confusion"] = dict(Counter(r["expected"] + "/" + r["predicted"] for r in scores))
            if key in ("r1", "d", "e"):
                official = ev.summarize([ev.score_row(r, texts[r["id"]], p) for r, p in zip(rows, predictions)])
                marks = abc.read(abc.ROOT / "docs/reader-programme/pass-marks.json")
                summary["D1"] = ev.apply_pass_marks(official, marks)
                grounded = official["grounded_decisive_rate"]
                summary["grounded_decisive"] = [grounded["k"], grounded["n"]]
            if key in ("fresh", "prospective"):
                per_item = []
                for row, pred in zip(rows, predictions):
                    expected = set(row["supporting_sentences"])
                    spans = numbered.segments(texts[row["id"]])
                    used = {i for i, (a, b) in enumerate(spans, 1) for w in pred.get("witnesses", [])
                            if w["polarity"] == "support" and a <= w["start"] < w["end"] <= b}
                    per_item.append({"id": row["id"], "expected": sorted(expected), "cited": sorted(used)})
                summary["positive_items"] = per_item
            group["profiles"][method] = summary
            labels = {s["id"]: s["predicted"] for s in scores}
            if method == METHODS[0]:
                group["judgments"] = [[s["id"], s["expected"], s["predicted"]] for s in scores]
            else:
                for row in group["judgments"]:
                    row.append(labels[row[0]])
        print(f"{key}: verified {len(rows)} judgments for {len(METHODS)} profiles", file=sys.stderr, flush=True)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
