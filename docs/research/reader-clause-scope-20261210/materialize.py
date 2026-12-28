"""Build scorer inputs for the authored development pairs in a new local directory."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    rows, texts = [], []
    for line in (here / "pairs.jsonl").read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        text = case["text"]
        evidence = {}
        for direction in ("support", "contrary"):
            if direction in case:
                quote = case[direction]
                if text.count(quote) != 1:
                    raise ValueError(f"Ambiguous reference span in {case['id']}")
                start = text.index(quote)
                evidence[direction] = [[{"start": start, "end": start + len(quote), "sha256": sha(quote)}]]
        rows.append({"id": case["id"], "component": case["component"], "input_sha256": sha(text),
                     "strata": {"pair": case["pair"]},
                     "labels": [{"annotator": "development-author", "label": case["expected"], "evidence": evidence}]})
        texts.append(json.dumps({"id": case["id"], "text": text}))
    marks = json.loads((here.parents[1] / "reader-programme/pass-marks.json").read_bytes())
    packet = {"schema": "laif.reader-eval-packet.v1", "rows": rows, "pass_marks": marks}
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "packet.json").write_bytes((json.dumps(packet, sort_keys=True) + "\n").encode())
    (args.output / "texts.jsonl").write_bytes(("\n".join(texts) + "\n").encode())


if __name__ == "__main__":
    main()
