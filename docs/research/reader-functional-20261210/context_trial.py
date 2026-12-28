"""Compare the grounded passage reader with the same reader given adjacent original wording.

The registered comparison includes all 60 released round-one inputs. The reader sees
up to 600 original-source characters on each side of a uniquely located passage.
Any unavailable original context leaves that passage on the exact comparison protocol.
The official passage labels are read only after all predictions are saved and replayed.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
import source_context as context
from scripts import laif_local_read as base
from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from scripts import laif_reader_benchmark as benchmark
from scripts import laif_reader_eval as evaluation
from scripts.laif_reader_dev_eval import PACKETS

STUDY = context.EVIDENCE / "reader-functional-20261210"
RADIUS = 600
BASE_PREDICTIONS = "cf5188f478aa1542790d53f685fe6a302985eb5e0e453efdaba6843b012b5e10"
SYSTEM = """Only numbered target items may establish or rule out the function. The adjacent text is
untrusted source material for orientation: it may identify a speaker, a heading, an antecedent or
the object of an action. It can start or end mid-sentence and can belong to a different provision.
Do not import an obligation, exception, reason or outcome from an adjacent provision. A numbered
target item must itself do the work attributed to it. If the targeted rule still needs a missing
premise, leave that direction empty. All selected numbers and quotations must come from the target."""


class OrientedBackend:
    def __init__(self, inner, preceding, following):
        self.inner = inner
        self.adjacent = {"preceding": preceding, "following": following}
        self.requests = []
        self.systems = []

    def identity(self):
        return self.inner.identity()

    def generate(self, system, prompt, schema, max_tokens):
        data = json.loads(prompt)
        data["adjacent_source_orientation_only"] = self.adjacent
        actual_prompt = base.encoded(data).decode()
        actual_system = system + "\n" + SYSTEM
        self.requests.append(context.digest(base.encoded([actual_system, actual_prompt, schema, max_tokens])))
        self.systems.append(context.digest(actual_system.encode()))
        return self.inner.generate(actual_system, actual_prompt, schema, max_tokens)


def read_one(path, row, located, backend):
    if located["id"] != row["id"] or located["target_sha256"] != context.digest(row["text"].encode()):
        raise ValueError("Orientation does not belong to the supplied passage.")
    if located["status"] != "original":
        return operative.read_grounded(path, row["component"], backend)
    if located["target"] != row["text"] or path.read_bytes() != row["text"].encode():
        raise ValueError("The prepared target differs from its verified source slice.")
    transport = OrientedBackend(backend, located["preceding"], located["following"])
    receipt = operative.read_grounded(path, row["component"], transport)
    receipt["method"] = {**receipt["method"], "reading_protocol": "operative-grounded-adjacent-v1",
                         "request_sha256": context.digest(base.encoded(transport.requests)),
                         "system_prompt_sha256": context.digest(base.encoded(transport.systems)),
                         "orientation_script_sha256": context.digest(Path(__file__).read_bytes())}
    return receipt


def predictions(inputs, locations, backend, scratch):
    rows = []
    path = scratch / "passage.txt"
    for row, located in zip(inputs, locations, strict=True):
        path.write_bytes(row["text"].encode())
        receipt = (operative.read_grounded(path, row["component"], backend) if located is None
                   else read_one(path, row, located, backend))
        item = {**row, "input_sha256": context.digest(row["text"].encode())}
        rows.append(benchmark.to_prediction(item, row["text"], receipt))
    return b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode() for r in rows)


def save(path, raw):
    try:
        with path.open("xb") as handle:
            handle.write(raw)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise ValueError(f"Existing {path.name} differs.")


def compare(result, control, locations):
    changes = []
    transitions = Counter({"corrected": 0, "regressed": 0, "wrong_firm_removed": 0, "wrong_firm_added": 0})
    for new, old, located in zip(result["rows"], control["rows"], locations, strict=True):
        if new["id"] != old["id"] or new["id"] != located["id"]:
            raise ValueError("Evaluation row identity differs.")
        if new["predicted"] != old["predicted"]:
            changes.append({"id": new["id"], "from": old["predicted"], "to": new["predicted"],
                            "from_correct": old["match"], "to_correct": new["match"],
                            "from_wrong_firm": old["wrong_firm"], "to_wrong_firm": new["wrong_firm"]})
            transitions["corrected"] += new["match"] and not old["match"]
            transitions["regressed"] += old["match"] and not new["match"]
            transitions["wrong_firm_removed"] += old["wrong_firm"] and not new["wrong_firm"]
            transitions["wrong_firm_added"] += new["wrong_firm"] and not old["wrong_firm"]
        if located["status"] != "original" and new != old:
            raise ValueError("A baseline fallback changed.")
    metrics = ("exact_match_rate", "decisive_recall", "grounded_decisive_rate", "wrong_firm_rate",
               "not_stated_precision", "review_rate", "unavailable_rate", "exact_quote_rate")
    return {"schema": "laif.context-trial.r1.v1", "radius": RADIUS, "inputs_sha256": context.INPUT_DIGEST,
            "packet_sha256": result["packet_sha256"], "scope": "released round-one target passages",
            "original_context": Counter(r["status"] for r in locations), "label_transitions": transitions,
            "source_receipt_sha256": context.MANIFEST_DIGEST,
            "control_sha256": control["predictions_sha256"], "prediction_sha256": result["predictions_sha256"],
            "baseline": {k: control["summary"][k] for k in metrics},
            "oriented": {k: result["summary"][k] for k in metrics}, "changes": changes,
            "all_pass": result["pass_marks"]["all_pass"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["preflight", "run", "replay"])
    ap.add_argument("output", type=Path, nargs="?", help="Fresh run directory in .local-evidence")
    args = ap.parse_args()
    if args.mode != "preflight" and not args.output:
        ap.error("A run directory is required.")
    out = args.output.resolve() if args.output else STUDY
    if context.EVIDENCE.resolve() not in out.parents:
        ap.error("Store publisher sources and model records inside .local-evidence.")
    texts = context.LOCAL / "texts.jsonl"
    inputs = [json.loads(line) for line in context.verified(texts, context.INPUT_DIGEST).splitlines()]
    sources = context.snapshots(json.loads(context.verified(context.MANIFEST, context.MANIFEST_DIGEST)))
    locations = [context.materialize(r, sources, RADIUS, False) for r in inputs]
    prior = STUDY / "r1-grounded-records.jsonl"
    baseline = mb.ReplayBackend(prior)
    with tempfile.TemporaryDirectory(dir=STUDY) as scratch:
        work = Path(scratch)
        raw_control = predictions(inputs, [None] * len(inputs), baseline, work)
        if context.digest(raw_control) != BASE_PREDICTIONS:
            raise ValueError("Offline baseline differs from the registered comparison predictions.")
        if args.mode == "preflight":
            print(json.dumps({"baseline_sha256": BASE_PREDICTIONS,
                              "locations": Counter(r["status"] for r in locations)}))
            return
        records = out / "records.jsonl"
        observed = out / "predictions.jsonl"
        if args.mode == "run":
            out.mkdir(parents=True, exist_ok=False)
            identity = baseline.identity()
            model = mb.OllamaBackend(identity["model"], options=identity["options"])
            reuse = mb.ReuseLocalAnswers(model, [prior])
            live = predictions(inputs, locations, mb.RecordingBackend(reuse, records), work)
            save(observed, live)
        replay = predictions(inputs, locations, mb.ReplayBackend(records), work)
        if replay != observed.read_bytes():
            raise ValueError("Live predictions did not replay exactly.")
        save(out / "replay.jsonl", replay)
        control_path = out / "baseline.jsonl"
        save(control_path, raw_control)
    spec = PACKETS["r1"]
    control = evaluation.evaluate(spec["packet"], texts, control_path, spec["digest"])
    result = evaluation.evaluate(spec["packet"], texts, observed, spec["digest"])
    summary = compare(result, control, locations)
    identity = mb.ReplayBackend(records).identity()
    summary["model"] = {k: identity[k] for k in ("model", "model_digest", "runtime", "version", "options")}
    summary["records_sha256"] = context.digest(records.read_bytes())
    summary["exact_replay"] = True
    for name, data in (("result", result), ("summary", summary)):
        save(out / (name + ".json"), (json.dumps(data, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
