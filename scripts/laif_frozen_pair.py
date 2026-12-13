"""Checkpointed paired inference on labels-free rows and inputs."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_reader_benchmark as bench
from scripts import laif_scan_local_readings as scanner


BASELINE_PROFILE = "checked-evidence"
MODELS = {"candidate": ("qwen4-35b-a3b-laif-isolated", "low"),
          "baseline": ("qwen3.8-27b-q8_0-plain", "off")}
WEIGHTS = {
    "candidate": "daea797ee6a0390bb39e5326cc8655400d2adaff038a9ef663991723546af1f5",
    "baseline": "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf",
}


def digest(path):
    return reader.sha(path.read_bytes())


def open_model(side):
    model, effort = MODELS[side]
    return models.LocalServerBackend(models.DEFAULT_BASE_URL, model,
                                     options=models.generation_options(reader.OPTIONS),
                                     weights_sha256=WEIGHTS[side], effort=effort)


def code_revision():
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], check=True)
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"])
    if any(Path(name).suffix in {".py", ".pyi", ".pyd"} for name in untracked.decode().split("\0") if name):
        raise ValueError("Track the imported reader modules before creating or using a code freeze.")
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def checked_document(path, recorded):
    payload = reader.encoded(recorded).decode() + "\n"
    if not path.exists():
        reader.write_new(path, payload)
    if path.read_bytes() != payload.encode():
        raise RuntimeError("An existing record differs from the required identity or configuration.")


class PersistentBackend:
    def __init__(self, backend, identity, directory, offline):
        self.backend = backend
        self.pinned = identity
        self.directory = directory
        self.offline = offline
        directory.mkdir(exist_ok=True)

    def identity(self):
        return self.pinned

    def generate(self, system, prompt, schema, max_tokens):
        fields = system, prompt, schema, max_tokens
        key = models.request_digest(models._request(self.pinned, *fields))
        record_path = self.directory / (key + ".json")
        if record_path.exists():
            recorder = models.ReplayBackend.from_records([json.loads(record_path.read_bytes())])
            return recorder.generate(*fields)
        if self.offline:
            raise RuntimeError("A sealed model call is missing from the offline archive.")
        try:
            answer = self.backend.generate(*fields)
        except models.BackendError as error:
            if re.search(r"returned HTTP (429|500|502|503|504)\.", str(error)):
                raise ConnectionError("The pinned router temporarily could not complete the request.") from error
            if "identity or settings changed" in str(error) or "model id that answered differs" in str(error):
                raise RuntimeError("The active model no longer matches the freeze.") from error
            checked_document(record_path, models.seal_response(self.pinned, *fields, {"backend_error": str(error)}))
            raise
        checked_document(record_path, models.seal_response(self.pinned, *fields, answer))
        return answer


def jsonl(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def blind_rows(inputs, rows_file):
    rows = jsonl(rows_file)
    passages = jsonl(inputs)
    if len(rows) != len(passages) or len({x["id"] for x in rows}) != len(rows):
        raise ValueError("Blind packet rows differ from the passage inventory.")
    for row, item in zip(rows, passages, strict=True):
        if not row.keys() <= {"id", "component", "input_sha256", "strata"} or set(item) != {"id", "component", "text"}:
            raise ValueError("A blind input contains unsupported fields.")
        if ((row["id"], row["component"]) != (item["id"], item["component"])
                or row["component"] not in reader.COMPONENTS
                or row["input_sha256"] != reader.sha(item["text"].encode("utf-8"))):
            raise ValueError("An input does not match its blinded inventory.")
    return [({key: row[key] for key in ("id", "component", "input_sha256")}, item["text"])
            for row, item in zip(rows, passages, strict=True)]


def make_reading(source, component, backend, profile_name):
    profile = bench.PROFILES[profile_name]
    text, _ = reader.read_source(source)
    if len(text.encode("utf-8")) <= reader.MAX_SOURCE_BYTES:
        return profile(source, component, backend)
    windows, _ = scanner.plan_windows(text, reader.MAX_SOURCE_BYTES, long_line_policy=scanner.BOUNDARY_CONTEXT)
    if profile_name == BASELINE_PROFILE:
        def read_window(path, question, server, span):
            return bench.claim_object.read_with_backend(path, question, server, bind_evidence=True, span=span)
    else:
        read_window = profile
    completed = []
    for window in windows:
        if window["status"] != "pending":
            raise ValueError("The standard planner withheld part of a blind source.")
        span = window["start_offset"], window["end_offset"]
        completed.append(read_window(source, component, backend, span=span))
    branches = profile_name == bench.rule_branches.PROFILE
    findings = {}
    for result in completed:
        for w in result["reading"]["witnesses"]:
            key = w["start_offset"], w["end_offset"], w["direction"]
            if branches:
                # Two operations can use the same surrounding quotation.
                key += tuple(w.get("operative_offsets", key[:2]))
            findings[key] = w
    directions = {key[2] for key in findings}
    # The citation may include nearby governing words. Compare the narrower operative coordinates.
    operative = {}
    for witness in findings.values():
        start, end = witness.get("operative_offsets", (witness["start_offset"], witness["end_offset"]))
        operative[start, end, witness["direction"]] = {**witness, "start_offset": start, "end_offset": end}
    contested = any((*key[:2], "EXPLICIT") in operative and (*key[:2], "CONTRARY") in operative for key in operative)
    if branches and len(directions) == 2:
        # Match the single-window review rule, even for a partial intersection.
        ends = {"EXPLICIT": -1, "CONTRARY": -1}
        for a, b, direction in sorted(operative):
            other = "EXPLICIT" if direction == "CONTRARY" else "CONTRARY"
            if a < ends[other]:
                contested = True
                break
            ends[direction] = max(ends[direction], b)
    if profile_name in (bench.matched_provisions.PROFILE, bench.linked_operations.PROFILE) and len(directions) == 2:
        contested |= not bench.matched_provisions.has_separate_directions(operative.values())
    label = ("REVIEW" if contested or any(r["reading"]["label"] == "REVIEW" for r in completed)
             else "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED"))
    reading = {"label": label, "witnesses": [] if label == "REVIEW" else list(findings.values())}
    if branches and label != "REVIEW":
        # Bind context only to operations that survived window aggregation.
        retained = {(w["direction"], *w.get("operative_offsets", (w["start_offset"], w["end_offset"])))
                    for w in reading["witnesses"]}
        links = {(w["direction"], *w["supports_operation"], w["start_offset"], w["end_offset"]): w
                 for result in completed for w in result["reading"].get("supporting_context", [])
                 if (w["direction"], *w["supports_operation"]) in retained}
        reading["supporting_context"] = list(links.values())
    return {**completed[0], "windows": windows, "individual_readings": completed, "reading": reading}


def recorded_reading(source, component, backend, profile_name):
    try:
        return make_reading(source, component, backend, profile_name)
    except (ValueError, KeyError, TypeError) as error:
        return {"error": f"{type(error).__name__}: {error}"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "infer", "seal"))
    cli.add_argument("root", type=Path)
    cli.add_argument("--candidate-profile", choices=tuple(bench.PROFILES))
    cli.add_argument("--inputs-sha256")
    cli.add_argument("--rows-sha256")
    cli.add_argument("--blind-freeze-sha256")
    cli.add_argument("--round-number", type=int, default=3)
    cli.add_argument("--side", choices=tuple(MODELS))
    args = cli.parse_args()
    root = args.root.resolve()
    root.mkdir(exist_ok=True)
    freeze_path = root / "paired-reader-freeze.json"
    blind_freeze = root / "blind" / "freeze.json"
    if args.mode == "freeze":
        if freeze_path.exists() or not args.candidate_profile or not args.inputs_sha256 or not args.rows_sha256:
            raise ValueError("Supply the blind digests and a profile when creating the only freeze.")
        blind_digest = digest(blind_freeze)
        if not args.blind_freeze_sha256 or blind_digest != args.blind_freeze_sha256:
            raise ValueError("The blind intake freeze differs from the supplied receipt.")
        if args.round_number < 1 or not all(re.fullmatch(r"[0-9a-f]{64}", value)
                                            for value in (args.inputs_sha256, args.rows_sha256)):
            raise ValueError("The blinded files require exact SHA-256 digests.")
        revision = code_revision()
        identities = {side: open_model(side).identity() for side in MODELS}
        profiles = {"candidate": args.candidate_profile, "baseline": BASELINE_PROFILE}
        plan = {"schema": f"laif.round{args.round_number}-reader-freeze.v1", "round": args.round_number,
                "blind_freeze_sha256": blind_digest, "code_commit": revision,
                "driver_sha256": digest(Path(__file__)), "inputs_sha256": args.inputs_sha256,
                "rows_sha256": args.rows_sha256, "identity": identities, "profile": profiles,
                "frozen_utc": datetime.now(timezone.utc).isoformat()}
        checked_document(freeze_path, plan)
        print("Freeze SHA-256", digest(freeze_path))
        return
    plan = json.loads(freeze_path.read_bytes())
    if plan["code_commit"] != code_revision() or plan["driver_sha256"] != digest(Path(__file__)):
        raise ValueError("Code or runner has changed since the freeze.")
    if digest(blind_freeze) != plan["blind_freeze_sha256"]:
        raise ValueError("The blind intake receipt changed after freezing the readers.")
    inputs, rows_file = root / "blind" / "inputs.jsonl", root / "blind" / "rows.jsonl"
    if digest(inputs) != plan["inputs_sha256"] or digest(rows_file) != plan["rows_sha256"]:
        raise ValueError("Blind inputs differ from the freeze.")
    source_pairs = blind_rows(inputs, rows_file)
    if args.mode == "seal":
        readers = {}
        for side in MODELS:
            path = root / f"run-{side}" / "predictions.jsonl"
            proof = json.loads((path.parent / "reader-seal.json").read_bytes())
            if proof["predictions_sha256"] != digest(path) or proof["freeze_sha256"] != digest(freeze_path):
                raise ValueError("The predictions differ from their replay proof.")
            predictions = jsonl(path)
            if (proof["replayed_rows"] != len(source_pairs) or len(predictions) != len(source_pairs)
                    or any(any(prediction.get(key) != value for key, value in row.items())
                           for prediction, (row, _) in zip(predictions, source_pairs, strict=True))):
                raise ValueError("The replayed predictions do not cover the frozen source inventory.")
            readers[side] = {"path": str(path), "sha256": digest(path),
                             "identity": {**plan["identity"][side], "code_commit": plan["code_commit"],
                                          "reading_profile": plan["profile"][side],
                                          "replayed_rows": proof["replayed_rows"]}}
        path = root / "prediction-seals.json"
        checked_document(path, {"schema": f"laif.round{plan['round']}-prediction-seals.v1",
                               "inputs_sha256": plan["inputs_sha256"], "rows_sha256": plan["rows_sha256"],
                               "freeze_sha256": plan["blind_freeze_sha256"],
                               "reader_freeze_sha256": digest(freeze_path), "readers": readers})
        print("Paired prediction seal SHA-256", digest(path))
        return
    side = args.side
    if side is None:
        raise ValueError("Specify one reader side for inference.")
    folder = root / f"run-{side}"
    folder.mkdir(exist_ok=True)
    prediction_file = folder / "predictions.jsonl"
    if prediction_file.exists():
        raise ValueError("Predictions are sealed. Rerunning would consume a completed holdout.")
    model = open_model(side)
    identity = plan["identity"][side]
    if model.identity() != identity:
        raise ValueError("The active model differs from its frozen identity.")
    checked_document(folder / "run-plan.json", {"freeze_sha256": digest(freeze_path), "side": side})
    backend = PersistentBackend(model, identity, folder / "calls", offline=False)
    replay = PersistentBackend(None, identity, folder / "calls", offline=True)
    profile_name = plan["profile"][side]
    output = []
    for i, (row, passage) in enumerate(source_pairs, 1):
        source = folder / f"source-{i:03}.txt"
        if not source.exists():
            reader.write_new(source, passage)
        if source.read_bytes() != passage.encode("utf-8"):
            raise ValueError("A checkpoint source differs from its blind input.")
        receipt = folder / f"receipt-{i:03}.json"
        if receipt.exists():
            live = json.loads(receipt.read_bytes())
        else:
            live = recorded_reading(source, row["component"], backend, profile_name)
            checked_document(receipt, live)
        offline = recorded_reading(source, row["component"], replay, profile_name)
        if reader.encoded(live) != reader.encoded(offline):
            raise ValueError("The reading did not replay from its sealed requests.")
        if "error" in live:
            output.append({**row, "label": "UNAVAILABLE", "witnesses": [], "error": live["error"]})
        else:
            output.append(bench.to_prediction(row, passage, live))
        print(i, "replayed", flush=True)
    with prediction_file.open("xb") as handle:
        handle.write(b"".join(reader.encoded(p) + b"\n" for p in output))
    checked_document(folder / "reader-seal.json", {"predictions_sha256": digest(prediction_file),
                                                  "freeze_sha256": digest(freeze_path), "replayed_rows": len(output)})
    print(side, len(output), digest(prediction_file))


if __name__ == "__main__":
    main()
