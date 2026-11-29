"""Score the frozen Coherence provision challenge on a selected LAIF checkout."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LOCKED = {
    "packet.json": "da9fe9c990df003a6ac7517891ce52c2895db014811ba4bae2b7e355064e417b",
    "protocol.json": "74142403bbe8115b454f476718290fc2bbf00b97906f0d3eddfa9d1657573bcd",
    "sealed-A1.json": "66c58c1a95d560170ca0758fb40cbf1ed525d2c2f56654f1857b327d259bd75e",
    "sealed-Q3.json": "4ddf1b726096c50753550b90314ff81ad9a1f7cc6469bcd9ae0843921f237619",
}
CLASSES = ("ENTAILS", "DENIES", "UNRESOLVED", "MIXED", "UNAVAILABLE")


def read_locked(name):
    raw = (HERE / name).read_bytes()
    if sha256(raw).hexdigest() != LOCKED[name]:
        raise ValueError(f"Changed frozen input: {name}")
    return json.loads(raw)


def read_target(judgment, case):
    if not isinstance(judgment, dict) or not isinstance(judgment.get("criteria"), list):
        return "UNAVAILABLE", [], "missing automatic criterion output"
    row = next((r for r in judgment["criteria"] if r.get("criterion_id") == case["criterion"]), None)
    if not row or not judgment.get("evidence_eligible") or row["determination"] == "REVIEW_REQUIRED":
        return "UNAVAILABLE", [], "missing criterion or abstention"
    feature = next((f for f in row.get("components", []) if f.get("component") == case["component"]), None)
    if not feature or not isinstance(feature.get("witnesses"), list):
        return "UNAVAILABLE", [], "missing component"
    witnesses = feature["witnesses"]
    polarities = {w["polarity"] for w in witnesses}
    known = {"EXPLICIT_REQUIREMENT", "CONTRARY_REQUIREMENT", "QUALIFIED_MENTION", "CONTEXT_REVIEW_REQUIRED"}
    if polarities - known:
        return "UNAVAILABLE", witnesses, "unrecognised witness polarity"
    for w in witnesses:
        start, end = w["start_char"], w["end_char"]
        quote = case["text"][start:end]
        if not (0 <= start < end <= len(case["text"]) and quote == w["exact_quote"]
                and sha256(quote.encode()).hexdigest() == w["quote_sha256"]):
            raise ValueError(f"Invalid witness in {case['id']}")
    support = "EXPLICIT_REQUIREMENT" in polarities
    contrary = "CONTRARY_REQUIREMENT" in polarities
    if support and contrary:
        return "MIXED", witnesses, ""
    if support:
        return "ENTAILS", witnesses, ""
    if contrary:
        return "DENIES", witnesses, ""
    return "UNRESOLVED", witnesses, "qualified/context only" if witnesses else "no witness"


def evaluate(judge, cases):
    rows = []
    counts = defaultdict(Counter)
    confusion = {expected: dict.fromkeys(CLASSES, 0) for expected in CLASSES[:3]}
    for case in cases:
        try:
            judgment = judge(case["text"])
        except Exception as error:
            # Execution failures stay in the fixed denominator. Never score them as silence.
            actual, witnesses, detail = "UNAVAILABLE", [], type(error).__name__
        else:
            actual, witnesses, detail = read_target(judgment, case)
        expected = case["expected"]
        hit = actual == expected
        rows.append({"id": case["id"], "expected": expected, "actual": actual, "detail": detail,
                     "witnesses": [{"start": w["start_char"], "end": w["end_char"], "polarity": w["polarity"],
                                    "sha256": w["quote_sha256"]} for w in witnesses]})
        confusion[expected][actual] += 1
        for key in ("criterion", "component", "family", "expected"):
            counts[key][(case[key], "hits")] += hit
            counts[key][(case[key], "total")] += 1
    by_group = {key: {name: {field: values[(name, field)] for field in ("hits", "total")}
                      for name in sorted({name for name, _ in values})} for key, values in counts.items()}
    return {"cases": len(rows), "matches": sum(row["actual"] == row["expected"] for row in rows),
            "confusion": confusion, "by_group": by_group, "rows": rows}


def focused(judge, name):
    packet = read_locked("sealed-" + name + ".json")
    findings = []
    for values in packet["cases"]:
        if name == "A1":
            identifier, index, expected, text = values
            criterion, component = "A.1", packet["components"][index]
        else:
            identifier, expected, text = values
            criterion, component = "Q3", "revision or withdrawal of decisions"
        case = {"id": identifier, "criterion": criterion, "component": component, "text": text}
        prediction, _, _ = read_target(judge(text, evidence_eligible=True, source_scope="single synthetic clause or related sentences"), case)
        if name == "A1" and prediction != "UNAVAILABLE":
            actual = prediction in {"ENTAILS", "MIXED"}
        else:
            actual = {"ENTAILS": "support", "DENIES": "denial", "UNRESOLVED": "unresolved",
                      "MIXED": "conflict", "UNAVAILABLE": "unavailable"}[prediction]
        findings.append({"id": identifier, "expected": expected, "actual": actual})
    return {"matches": sum(r["expected"] == r["actual"] for r in findings), "cases": len(findings), "rows": findings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-root", required=True, type=Path, help="LAIF checkout to evaluate")
    parser.add_argument("--focused", choices=("A1", "Q3"), help="Replay a separate prelabelled narrow challenge")
    args = parser.parse_args()
    root = args.engine_root.resolve()
    git = ["git", "-C", str(root)]
    revision = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    inputs = ["scripts/laif_auto_criteria.py", "laif_spec.py"]
    subprocess.run([*git, "diff", "--exit-code", "HEAD", "--", *inputs], check=True)
    sys.path.insert(0, str(root))
    from scripts import laif_auto_criteria
    import laif_spec
    if [Path(m.__file__).resolve() for m in (laif_auto_criteria, laif_spec)] != [root / p for p in inputs]:
        raise ValueError("Imported detector or specification from a different checkout")
    packet = read_locked("packet.json")
    protocol = read_locked("protocol.json")
    if packet["packet_id"] != protocol["packet_id"] or len(packet["cases"]) != protocol["balance"]["instances"]:
        raise ValueError("Protocol and packet disagree")
    evaluated = focused(laif_auto_criteria.judge, args.focused) if args.focused else evaluate(laif_auto_criteria.judge, packet["cases"])
    used = ["sealed-" + args.focused + ".json"] if args.focused else ["packet.json", "protocol.json"]
    print(json.dumps({"evaluated_commit": revision, "input_hashes": {key: LOCKED[key] for key in used},
                      "engine_sha256": sha256(Path(laif_auto_criteria.__file__).read_bytes()).hexdigest(),
                      **evaluated}, indent=2))


if __name__ == "__main__":
    main()
