"""Score previously saved retrieval runs against separate, offsets-only development labels."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def evaluate(folder, outputs):
    keys = json.loads((folder/"key.json").read_bytes())
    totals = Counter()
    versions = set()
    for name, info in keys.items():
        if not name.endswith(".txt") or Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("Expected a local text file name")
        raw = (folder/name).read_bytes()
        text = raw.decode()
        data = json.loads((outputs/(name+".json")).read_bytes())
        if not data["text_sha256"] == info["sha256"] == hashlib.sha256(raw).hexdigest():
            raise ValueError("Source identity mismatch")
        versions.add(data["script_sha256"])
        if __package__:
            from .laif_cpu_retrieval import windows
        else:
            from laif_cpu_retrieval import windows
        spans = list(windows(text))
        if data["windows"] != len(spans):
            raise ValueError("Window count changed")
        for target in info["expected"]:
            if target["label"] == "review":
                continue
            left, right = target["start"], target["end"]
            if not 0 <= left < right <= len(text):
                raise ValueError("Invalid target")
            required = {i for i in range(left, right) if not text[i].isspace()}
            if not required:
                raise ValueError("Empty target")
            row, = [r for r in data["results"] if
                    (r["criterion"], r["component"]) == (target["criterion"], target["component"])]
            totals["targets"] += 1
            choices = {"dense": [(m["start"], m["end"]) for m in row["matches"]]}
            for method in ["hybrid", "lexical"]:
                if any(not 0 <= i < len(spans) for i in row[method]):
                    raise ValueError("Invalid passage index")
                choices[method] = [spans[i][:2] for i in row[method]]
            for method, hits in choices.items():
                first = {i for a, b in hits[:1] for i in range(a, b)}
                three = {i for a, b in hits[:3] for i in range(a, b)}
                found = len(first & required)*2 >= len(required)
                totals[method+"_half_first"] += found
                totals[method+"_complete_three"] += required <= three
                if method == "dense" and "experimental_entailment" in row:
                    values = row["experimental_entailment"]
                    correct = max(values, key=values.get) == target["label"]
                    totals["direction_cases"] += 1
                    totals["direction_and_half_first"] += correct and found
    if len(versions) != 1 or not totals["targets"]:
        raise ValueError("Missing targets or mixed reader versions")
    return dict(script=versions.pop(), **totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("outputs", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.folder, args.outputs), sort_keys=True))
