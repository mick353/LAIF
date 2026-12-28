"""Exercise the optional PC scope check on the original complete-source transfer cases."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from scripts import laif_model_backend as mb
from scripts import laif_scope_proof as proof
from scripts import laif_claim_object as object_reader


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("study", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--claim-object", action="store_true")
    ap.add_argument("--prior-proof", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for group, fixture in (("document", "governing-cases"), ("transfer", "transfer-cases")):
        prior = args.study / (group + "-cases-v2")
        for raw in (HERE / (fixture + ".jsonl")).read_bytes().splitlines():
            case = json.loads(raw)
            name = case["id"]
            path = prior / (name + ".md")
            if path.read_text(encoding="utf-8") != case["source"]:
                raise ValueError("Original source differs from its preregistration.")
            prefix = prior / (name + "-context.jsonl")
            identity = mb.ReplayBackend(prefix).identity()
            model = mb.OllamaBackend(identity["model"], options=identity["options"])
            reuse = [prefix] + ([args.prior_proof / (name + ".jsonl")] if args.prior_proof else [])
            backend = mb.ReuseLocalAnswers(model, reuse)
            records = args.out / (name + ".jsonl")
            inputs = (path, case["component"], mb.RecordingBackend(backend, records), case["first"], case["last"])
            if args.claim_object:
                live = object_reader.read_with_backend(*inputs, context=True, bind_evidence=True)
            else:
                live = proof.read_with_backend(*inputs, apply_condition=True, context=True, recover_citation=True, bind_evidence=True)
            saved = records.with_suffix(".json")
            cmd = [sys.executable, "-B", "-X", "utf8"]
            subprocess.run(cmd + [str(ROOT / "scripts/laif_local_read.py"), str(path), "--component", case["component"],
                           "--start-line", str(case["first"]), "--end-line", str(case["last"]),
                           "--reading-profile", "checked-evidence" if args.claim_object else "source-scope-application", "--model", identity["model"],
                           "--backend", "replay", "--records", str(records), "--output", str(saved)], check=True)
            replay = json.loads(saved.read_bytes())
            if (replay["reading"] != live["reading"] or replay["method"]["request_sha256"] != live["method"]["request_sha256"]
                    or replay.get("proof_anchors") != live.get("proof_anchors")):
                raise ValueError("The normal PC command did not reproduce the model reading.")
            view = subprocess.check_output(cmd + [str(ROOT / "scripts/laif_review_local_reading.py"), str(saved), str(path)])
            records.with_suffix(".review.txt").write_bytes(view)
            baseline = json.loads((prior / (name + "-context-ollama.json")).read_bytes())
            rows.append({"id": name, "group": group, "expected": case["expected"], "base": baseline["reading"]["label"],
                         "proof": live["reading"]["label"], "new_calls": backend.generated,
                         "verified_calls_reused": backend.reused, "source_sha256": live["source"]["source_sha256"]})
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
