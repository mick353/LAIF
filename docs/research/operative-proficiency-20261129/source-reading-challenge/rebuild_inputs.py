"""Rebuild the sealed reader inputs from the retained normalized source snapshots."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED = "46594528fd21b722fd3140c58c3b56f06f7168baaef5145fe536777c6701fe71"


def verified_bytes(data, digest, label):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Different bytes for {label}; exact replay unavailable.")
    return data


def rebuild(directory):
    sources = json.loads((HERE / "provenance.json").read_bytes())
    gold = json.loads((HERE / "gold.json").read_bytes())
    texts = {}
    for key, source in sources.items():
        data = (directory / (key + ".txt")).read_bytes()
        texts[key] = verified_bytes(data, source["normalized_sha256"], key).decode("utf8")
    lines = []
    for case in gold:
        passage = texts[case["source"]][case["start"]:case["end"]]
        verified_bytes(passage.encode(), case["passage_sha256"], case["id"])
        for span in case["anchor_spans"]:
            verified_bytes(passage[span["start"]:span["end"]].encode(), span["sha256"], case["id"])
        row = {"component": case["component"], "id": case["id"], "text": passage}
        lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
    return verified_bytes(b"\n".join(lines) + b"\n", EXPECTED, "combined inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("normalized_snapshots", type=Path, help="Directory with the six hash-matched <source-id>.txt files")
    parser.add_argument("output", type=Path, help="New JSONL destination")
    args = parser.parse_args()
    data = rebuild(args.normalized_snapshots)
    with args.output.open("xb") as stream:
        stream.write(data)
    print(f"Verified and rebuilt twelve inputs. SHA-256 {EXPECTED}")
