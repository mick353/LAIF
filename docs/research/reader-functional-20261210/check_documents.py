"""Exercise the PC reader and offline replay on paired, authored full document files."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("governing-cases.jsonl"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    reader = here.parents[2] / "scripts/laif_local_read.py"
    results = []
    for line in args.cases.read_bytes().splitlines():
        case = json.loads(line)
        source = args.output / (case["id"] + ".md")
        source.write_bytes(case["source"].replace("\n", "\r\n").encode())
        result = {"id": case["id"], "expected": case["expected"]}
        for variant in ("selection", "context"):
            prefix = f"{case['id']}-{variant}"
            command = [sys.executable, "-B", "-X", "utf8", str(reader), str(source),
                       "--component", case["component"], "--model", "qwen3.8:27b-q8_0",
                       "--reading-profile", "operative-evidence", "--start-line", str(case["first"]),
                       "--end-line", str(case["last"]), "--records", str(args.output / (prefix + ".jsonl"))]
            if variant == "selection":
                command.append("--selection-only")
            receipts = []
            for backend in ("ollama", "replay"):
                path = args.output / f"{prefix}-{backend}.json"
                subprocess.run(command + ["--backend", backend, "--output", str(path)], check=True)
                receipts.append(json.loads(path.read_bytes()))
            live, replay = receipts
            if (live["reading"] != replay["reading"] or live["source"] != replay["source"] or
                    live["method"]["request_sha256"] != replay["method"]["request_sha256"]):
                raise ValueError(f"Offline reading differs for {prefix}")
            for witness in live["reading"]["witnesses"]:
                if case["source"][witness["start_offset"]:witness["end_offset"]] != witness["exact_quote"]:
                    raise ValueError(f"Incorrect source span in {prefix}")
            result[variant] = live["reading"]["label"]
        results.append(result)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
