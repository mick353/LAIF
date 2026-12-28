"""Visibility of all mandatory characters, ignoring whitespace only."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def load(path, expected=None):
    data = path.read_bytes()
    if expected and sha256(data).hexdigest() != expected:
        raise ValueError("Changed input")
    rows = [json.loads(line) for line in data.splitlines()]
    if len(rows) != 12 or len({r["id"] for r in rows}) != 12:
        raise ValueError("Expected twelve distinct records")
    return {r["id"]: r for r in rows}


def run(directory, results):
    second = directory.name == "transfer2"
    inputs = load(directory/"inputs.jsonl", "fbc9c2b820080d4cd1be3ad5ec4ccff64a4488be8d8da032fdbc1d946c964670" if second else "b99026f6511ef7a81b754839c3dcc170926bb0d5ba50e6da947e569b1de8557d")
    refs = load(directory/"private/references.jsonl", "4b45ba8cf382f99a2ac8642f7b4356d7f25e88bc94d659c31ada9e67739f91c2" if second else "713511b79fcb54e2210030babd4c6a41f6bcddd354fa22b3f459985e516b868c")
    predictions = load(results)
    print("id,component,label,required,first,linked,first_chars,linked_chars,length")
    for key, ref in refs.items():
        item, pred = inputs[key], predictions[key]
        text = item["text"]
        if not (sha256(text.encode()).hexdigest() == ref["input_sha256"] == pred["text_sha256"]
                and item["component"] == ref["component"] == pred["component"] and not pred["truncated"]):
            raise ValueError("Identity mismatch or truncated")
        targets = []
        for span in ref["mandatory"]:
            a, b = span["start"], span["end"]
            if not (0 <= a < b <= len(text) and sha256(text[a:b].encode()).hexdigest() == span["sha256"]):
                raise ValueError("Changed reference")
            targets.append({i for i in range(a, b) if not text[i].isspace()})
        counts, sizes = [], []
        for arm in ("first", "linked"):
            if any(not 0 <= a < b <= len(text) for a, b in pred[arm]):
                raise ValueError("Invalid location")
            seen = {i for a, b in pred[arm] for i in range(a, b)}
            counts.append(sum(t <= seen for t in targets))
            sizes.append(len(seen))
        print(key, ref["component"], ref["label"], len(targets), *counts, *sizes, len(text), sep=",")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
