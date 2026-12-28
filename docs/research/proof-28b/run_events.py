"""Live Swift or sealed replay. Reads no references. Invoke with ROOT and new output directory."""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from scripts import laif_model_backend as models
from scripts import laif_local_read as reader
from scripts import laif_swift_backend as swift
import events


def stream(root, group):
    if group == "changes":
        for name in ("r3", "r4", "r5", "r9"):
            for path in sorted((root/"takeover28/traces"/name).glob("*.json")):
                receipt = json.loads(path.read_bytes())
                parts = receipt.get("individual_readings", [receipt])
                if len(parts) != 1:
                    continue
                w = parts[0]
                prior = w["linked_operations"]["prior_reading"]["label"]
                final = w["reading"]["label"]
                if prior != final or final == "MIXED":
                    text = (root/"paired28"/name/path.stem/(path.stem+".txt")).read_bytes().decode()
                    if reader.sha(text.encode()) != w["source"]["extracted_text_sha256"]:
                        raise ValueError("Trace source mismatch")
                    yield path.stem, w["component_id"], text
    else:
        folder = root/("reasoning-28b" if group == "fresh" else "analysis28")/group
        for raw in (folder/"inputs.jsonl").read_bytes().splitlines():
            row = json.loads(raw)
            yield row["id"], row["component"], row["text"]


def run(args):
    cases = [(g, *entry) for g in args.groups for entry in stream(args.root, g)]
    if not cases or len(set((g, i) for g, i, _, _ in cases)) != len(cases):
        raise ValueError("Empty or duplicate requests")
    if not args.replay:
        args.output.mkdir(parents=True, exist_ok=False)
    opts = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
    worker = None
    try:
        if not args.replay:
            worker = swift.SwiftBackend(models.DEFAULT_BASE_URL, models.DEFAULT_MODEL, options=opts,
                                        weights_sha256=models.SWIFT_PIN)
        for index, (g, uid, component, text) in enumerate(cases, 1):
            if not uid.replace("-", "").isalnum():
                raise ValueError("Bad id")
            path = args.output/(g+"-"+uid+".jsonl")
            output = path.with_suffix(".json")
            backend = models.ReplayBackend(path) if args.replay else models.RecordingBackend(worker, path)
            try:
                result = events.read(text, component, backend)
            except (ValueError, models.BackendError) as exc:
                result = dict(label="UNAVAILABLE", error=str(exc)[:240], component=component,
                              input_sha256=reader.sha(text.encode()), witnesses=[])
            encoded = models.canonical(dict(result, id=uid))
            if args.replay:
                if len(backend.records) != 1 or encoded != output.read_bytes():
                    raise ValueError(f"Different result on replay at {uid}")
            else:
                with output.open("xb") as f:
                    f.write(encoded)
            print(index, len(cases), uid, result["label"], result.get("error", "")[:105], flush=True)
            if index == 2 and all(json.loads(f.read_bytes())["label"] == "UNAVAILABLE"
                                  for f in args.output.glob("*.json")):
                raise ValueError("No usable output during startup")
    finally:
        if worker:
            worker.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("groups", nargs="+", choices=("transfer", "transfer2", "fresh", "changes"))
    p.add_argument("--replay", action="store_true")
    run(p.parse_args())
