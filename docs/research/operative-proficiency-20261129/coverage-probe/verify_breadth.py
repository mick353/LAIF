"""Rebuild the frozen local inputs and verify public scored spans using publisher content or archived normalized snapshots."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(name):
    return json.loads((ROOT / name).read_bytes())


def rebuild(local):
    seal = read_json("seal.json")
    for name in ("gold.json", "protocol.json", "observed.json"):
        if sha((ROOT / name).read_bytes()) != seal["files"][name]:
            raise ValueError("Frozen metadata changed: " + name)
    canon = json.dumps(seal["files"], sort_keys=True, separators=(",", ":")).encode()
    if sha(canon) != seal["combined_sha256"]:
        raise ValueError("Packet seal mismatch")
    texts = {}
    for key, meta in read_json("observed.json").items():
        if local is None:
            from bs4 import BeautifulSoup
            request = Request(meta["url"], headers={"User-Agent": "Mozilla/5.0 (compatible; LAIF documentary source verification)"})
            with urlopen(request, timeout=45) as response:
                soup = BeautifulSoup(response.read(), "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            value = " ".join(soup.get_text(" ", strip=True).replace("\u200b", "").replace("\u200d", "").split())
        else:
            value = (local / (key + ".txt")).read_bytes().decode()
        if sha(value.encode()) != meta["source_sha256"]:
            raise ValueError("Publisher source changed; supply the frozen local snapshot: " + key)
        texts[key] = value
    inputs = {}
    for row in read_json("gold.json"):
        passage = texts[row["source"]][row["start"]:row["end"]]
        if sha(passage.encode()) != row["passage_sha256"]:
            raise ValueError("Passage hash differs: " + row["id"])
        for span in row["anchor_alternatives"]:
            if sha(passage[span["start"]:span["end"]].encode()) != span["sha256"]:
                raise ValueError("Gold anchor hash differs: " + row["id"])
        inputs[row["id"]] = {"id": row["id"], "component": row["component"], "text": passage}
    raw = "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in inputs.values()).encode()
    if sha(raw) != seal["files"]["inputs.jsonl"]:
        raise ValueError("Inputs disagree with pre-inference freeze")
    return inputs, raw


def check_results(inputs):
    gold = {r["id"]: r for r in read_json("gold.json")}
    result = read_json("scored.json")
    ids = [r["id"] for r in result["rows"]]
    if ids != list(inputs):
        raise ValueError("Unexpected target identities or order")
    counts = Counter()
    for row in result["rows"]:
        key = row["id"]
        source = inputs[key]["text"]
        actual = row["predicted"]
        expected = gold[key]["label"]
        if expected != row["expected"] or row["component"] != inputs[key]["component"]:
            raise ValueError("Target differs: " + key)
        counts["total"] += 1
        counts["matched"] += actual == expected
        counts["explicit_matched"] += actual == expected == "EXPLICIT"
        counts["unresolved_matched"] += actual == expected == "UNRESOLVED"
        counts["technical_failures"] += actual == "NO_READING"
        anchored = False
        for span in row["witnesses"]:
            start, end = span["start_offset"], span["end_offset"]
            if not 0 <= start < end <= len(source) or sha(source[start:end].encode()) != span["quote_sha256"]:
                raise ValueError("Prediction span differs: " + key)
            counts["exact_witnesses"] += 1
            if span["direction"] == "EXPLICIT":
                anchored |= any(start <= anchor["start"] and end >= anchor["end"] for anchor in gold[key]["anchor_alternatives"])
        correct_and_anchored = actual == expected == "EXPLICIT" and anchored
        if correct_and_anchored != row["correct_and_anchored"]:
            raise ValueError("Gold coverage differs: " + key)
        counts["correct_and_anchored"] += correct_and_anchored
    if dict(counts) != result["counts"]:
        raise ValueError("Recorded counts differ")
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalized", type=Path, help="Directory of retained KEY.txt normalized official pages")
    parser.add_argument("--write-inputs", type=Path, help="Create a new JSONL input file for local evaluation")
    args = parser.parse_args()
    inputs, raw = rebuild(args.normalized)
    if args.write_inputs:
        with args.write_inputs.open("xb") as stream:
            stream.write(raw)
    if (ROOT / "scored.json").exists():
        print(json.dumps(check_results(inputs), sort_keys=True))
    else:
        print("Verified the frozen inputs and gold anchors.")
