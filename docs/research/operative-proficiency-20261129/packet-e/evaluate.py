"""Score E using the shared D scorer, or verify published counts from source hashes and offsets.

For local scoring, the predictions file contains the original CLI responses. The report
contains labels, evidence offsets, digests and generation settings. It excludes quoted
material and model explanations. The contextual audit is a separate examiner judgment.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
E_SEAL = "b4b88ddfffa40d32f1f8db9bfc7ca9b75dc219248d70ca17118b79ee5dccc599"
MODEL = "8f5fb6b71ea00052cbe8545738c55ce61112c4e571cb60ca4dad00b131766039"
VERSIONS = {
    "old": ("11c3ebb319d88b54badc494dd252cb0faeede1f8",
            "3bab9541af5fde26766dc349005cbc06f48ba21cd5bdf91d1f5289501e832f8e"),
    "new": ("21566f1a19ac0b646a70e97fe360b56c6e1230dc",
            "cff2a21852892e3ec248c909dd532ebdd9d5fddf96a2756eb794975c48043d0a")}
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 450, "num_gpu": 55}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def jsonlines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def read_frozen(inputs):
    seal = json.loads((HERE / "seal.json").read_bytes())
    assert seal["digest_sha256"] == E_SEAL
    assert digest(json.dumps(seal["files"], sort_keys=True, separators=(",", ":")).encode()) == E_SEAL
    for name, expected in seal["files"].items():
        f = inputs if name == "inputs.jsonl" else HERE / name
        assert digest(f.read_bytes()) == expected, name
    cases = json.loads((HERE / "packet.json").read_bytes())["rows"]
    passages = jsonlines(inputs)
    assert len(cases) == len(passages) == 11
    for case, item in zip(cases, passages, strict=True):
        text = item["text"]
        assert item["id"] == case["id"] and item["component"] == case["component"]
        assert digest(text.encode()) == case["input_sha256"]
        anchors = [a for choices in case["gold"].values() for alt in choices for a in alt]
        for anchor in anchors + case["context"]:
            assert digest(text[anchor["start"]:anchor["end"]].encode()) == anchor["sha256"]
    return cases, passages


def read_and_check(path, version, cases, passages):
    rows = jsonlines(path)
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == len(ids) and set(ids) <= {c["id"] for c in cases}
    source = {i["id"]: i for i in passages}
    for row in rows:
        if not row.get("result"):
            assert row.get("error"), row["id"]
            continue
        item = source[row["id"]]
        r = row["result"]
        assert r["status"] == "PROVISIONAL_REVIEW_REQUIRED" and r["component_id"] == item["component"]
        method = r["method"]
        assert method["model_digest"] == MODEL and method["script_sha256"] == VERSIONS[version][1]
        assert method["options"] == OPTIONS and method["version"] == "0.40.16"
        assert len(method["request_sha256"]) == len(method["system_prompt_sha256"]) == 64
        for name in ["source_sha256", "extracted_text_sha256", "passage_sha256"]:
            assert r["source"][name] == digest(item["text"].encode()), row["id"]
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scoring-library", type=Path, required=True, help="Published packet-d directory")
    cli.add_argument("--inputs", type=Path, required=True, help="Reconstructed input JSONL")
    cli.add_argument("--method", choices=VERSIONS, required=True)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--predictions", type=Path)
    group.add_argument("--verify", type=Path)
    cli.add_argument("--out", type=Path, help="Write redacted scores to this file")
    args = cli.parse_args()
    sys.path.insert(0, str(args.scoring_library.resolve()))
    from score_cli import score
    from verify_release import verify
    cases, passages = read_frozen(args.inputs)
    if args.verify:
        if args.out:
            cli.error("--out is only used with --predictions")
        saved = json.loads(args.verify.read_bytes())
        assert saved["code_revision"] == VERSIONS[args.method][0] and saved["gold_reference"] == E_SEAL
        verify(args.verify, cases, passages)
        return
    if not args.out:
        cli.error("--predictions requires --out")
    read_and_check(args.predictions, args.method, cases, passages)
    result = score(cases, passages, args.predictions)
    result.update(gold_reference=E_SEAL, code_revision=VERSIONS[args.method][0])
    serialized = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode()
    if args.out.exists() and args.out.read_bytes() != serialized:
        raise ValueError("Existing output differs. Select a new file.")
    args.out.write_bytes(serialized)
    verify(args.out, cases, passages)
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main()
