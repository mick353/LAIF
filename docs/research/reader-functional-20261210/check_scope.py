"""Compare the registered source-proof cases using one model and independently replay each method."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts import laif_local_read as base
from scripts import laif_inventory_read as inventory
from scripts import laif_claim_object as claim_object
from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from scripts import laif_scope_proof as proof


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--cases", type=Path, default=Path(__file__).with_name("scope-proof-transfer.jsonl"))
    variants = ap.add_mutually_exclusive_group()
    variants.add_argument("--apply-condition", action="store_true")
    variants.add_argument("--inventory", action="store_true")
    variants.add_argument("--claim-object", action="store_true")
    variants.add_argument("--checked", action="store_true")
    ap.add_argument("--reuse", type=Path, help="Directory of sealed live controls and proof requests for these cases")
    args = ap.parse_args()
    args.directory.mkdir(exist_ok=False, parents=True)
    model = mb.OllamaBackend("qwen3.8:27b-q8_0", options={k: v for k, v in base.OPTIONS.items() if k != "num_predict"})
    rows = []
    for line in args.cases.read_bytes().splitlines():
        case = json.loads(line)
        path = args.directory / (case["id"] + ".txt")
        path.write_bytes(case["source"].encode())
        row = {"id": case["id"], "expected": case["expected"]}
        control = args.directory / (case["id"] + "-base.jsonl")
        comparison = (("inventory", inventory.read_with_backend) if args.inventory else
                      ("checked", claim_object.read_with_backend) if args.checked else
                      ("object", claim_object.read_with_backend) if args.claim_object else ("proof", proof.read_with_backend))
        for name, method in (("base", operative.read_grounded), comparison):
            records = args.directory / (case["id"] + "-" + name + ".jsonl")
            cache = [] if name == "base" else [control]
            if args.reuse:
                prior_name = (case["id"] + "-proof.jsonl" if name == "object" else
                              case["id"] + "-object.jsonl" if name == "checked" else records.name)
                cache.append(args.reuse / prior_name)
            backend = mb.ReuseLocalAnswers(model, cache) if cache else model
            kw = {"apply_condition": args.apply_condition} if name == "proof" else {"bind_evidence": True} if name == "checked" else {}
            live = method(path, case["component"], mb.RecordingBackend(backend, records), **kw)
            replay = method(path, case["component"], mb.ReplayBackend(records), **kw)
            if (any(live.get(k) != replay.get(k) for k in ("source", "reading", "scope_proof", "proof_anchors",
                                                          "application", "application_anchors", "inventory", "object_check", "object_anchor"))
                    or live["method"]["request_sha256"] != replay["method"]["request_sha256"]):
                raise ValueError(f"Replay mismatch in {case['id']}/{name}")
            records.with_suffix(".json").write_bytes(base.encoded(live))
            row[name] = live["reading"]["label"]
        rows.append(row)
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
