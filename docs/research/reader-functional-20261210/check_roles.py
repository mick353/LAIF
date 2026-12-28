"""Compare two local reader methods on registered authored cases, including source context."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts import laif_local_read as base
from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as reader


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("cases", nargs="+", type=Path)
    ap.add_argument("--show-contract", action="store_true")
    ap.add_argument("--prior-operative", type=Path,
                    help="Reuse the exact sealed comparison readings in this directory")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    model = mb.OllamaBackend("qwen3.8:27b-q8_0", options={k: v for k, v in base.OPTIONS.items() if k != "num_predict"})
    rows = []
    for cases in args.cases:
        for line in cases.read_bytes().splitlines():
            case = json.loads(line)
            source = args.output / (case["id"] + ".md")
            source.write_bytes(case["source"].replace("\n", "\r\n").encode())
            row = {"set": cases.stem, "id": case["id"], "expected": case["expected"]}
            for method in ("operative", "relations"):
                prefix = args.output / (case["id"] + "-" + method)
                records = prefix.with_suffix(".jsonl")
                options = {"context": True, "typed": method == "relations", "resolve_mixed": True,
                           "show_contract": args.show_contract}
                def run(backend):
                    return reader.read_with_backend(source, case["component"], backend, case["first"], case["last"], **options)
                from_prior = method == "operative" and args.prior_operative is not None
                selected = (mb.ReuseLocalAnswers(model, [args.prior_operative / records.name]) if from_prior else model)
                live = run(mb.RecordingBackend(selected, records))
                if from_prior and selected.generated:
                    raise ValueError(f"The prior comparison requests did not match {prefix.name}")
                replay = run(mb.ReplayBackend(records))
                for key in ("reading", "source"):
                    if live[key] != replay[key]:
                        raise ValueError(f"Replay mismatch for {prefix.name} at {key}")
                if live["method"]["request_sha256"] != replay["method"]["request_sha256"]:
                    raise ValueError(f"Request mismatch for {prefix.name}")
                for w in live["reading"]["witnesses"]:
                    if case["source"][w["start_offset"]:w["end_offset"]] != w["exact_quote"]:
                        raise ValueError(f"Source mismatch for {prefix.name}")
                prefix.with_suffix(".json").write_bytes(base.encoded(live))
                row[method] = live["reading"]["label"]
            rows.append(row)
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
