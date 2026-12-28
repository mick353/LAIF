"""Materialize the twelve previously unmeasured component families for frozen-reader checks."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    args = ap.parse_args()
    here = Path(__file__).resolve().parent
    cases = [json.loads(line) for line in (here / "additional-components.jsonl").read_bytes().splitlines()]
    components = [r["component"] for r in cases]
    if len(set(components)) != 12 or len(cases) != 12:
        raise ValueError("Expected 12 unique component families.")
    rows, inputs = [], []
    for case in cases:
        for label, source, support, contrary in (
                ("EXPLICIT", case["explicit"], case["explicit"], ""),
                ("CONTRARY", case["contrary"], "", case["contrary"]),
                ("UNRESOLVED", case["unresolved"], "", ""),
                ("MIXED", case["mixed_support"] + " " + case["mixed_contrary"], case["mixed_support"], case["mixed_contrary"])):
            key = f"U{len(rows) + 1:03}"
            evidence = {}
            for direction, quote in (("support", support), ("contrary", contrary)):
                if quote:
                    if source.count(quote) != 1:
                        raise ValueError("A registered reference must have one exact position.")
                    start = source.index(quote)
                    evidence[direction] = [[{"start": start, "end": start + len(quote), "sha256": sha(quote)}]]
            rows.append({"id": key, "component": case["component"], "input_sha256": sha(source),
                         "strata": {"family": case["component"], "source": "authored component checks"},
                         "labels": [{"annotator": "development-author", "label": label, "evidence": evidence}]})
            inputs.append({"id": key, "text": source})
    marks = json.loads((here.parents[1] / "reader-programme/pass-marks.json").read_bytes())
    args.directory.mkdir(parents=True, exist_ok=False)
    packet = {"schema": "laif.reader-eval-packet.v1", "rows": rows, "pass_marks": marks}
    (args.directory / "packet.json").write_bytes((json.dumps(packet, sort_keys=True) + "\n").encode())
    (args.directory / "texts.jsonl").write_bytes(("".join(json.dumps(row) + "\n" for row in inputs)).encode())


if __name__ == "__main__":
    main()
