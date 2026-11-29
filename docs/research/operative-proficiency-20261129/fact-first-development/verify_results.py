"""Check published development outcomes against earlier reference labels and recompute their summary."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRECTIONS = {
    "EXPLICIT": {"support"},
    "CONTRARY": {"contrary"},
    "MIXED": {"support", "contrary"},
    "UNRESOLVED": set(),
    "UNAVAILABLE": set(),
}


def load(path):
    return json.loads(path.read_bytes())


def expected_cases():
    cases = {}
    files = ("second-reader-c/c-anchors.json", "packet-d/packet.json",
             "packet-e/packet.json", "coverage-probe/gold.json")
    for name in files:
        data = load(HERE.parent / name)
        for item in data if isinstance(data, list) else data["rows"]:
            case_id = item["id"]
            assert case_id not in cases, case_id
            cases[case_id] = (item["component"], item.get("expected", item.get("label")),
                              item.get("input_sha256", item.get("passage_sha256")))
    return cases


def counts(cases, method):
    total = dict.fromkeys(("questions", "labels_correct", "unavailable", "unsupported_directions",
                          "missed_directions", "decisive_labels_and_all_anchors", "unresolved_correct",
                          "exact_emitted_spans"), 0)
    for case in cases:
        if method not in case:
            continue
        row = case[method]
        expected, actual = case["expected"], row["label"]
        matched = actual == expected
        required, found = DIRECTIONS[expected], DIRECTIONS[actual]
        assert set(row["anchor_coverage_by_direction"]) == required
        total["questions"] += 1
        total["labels_correct"] += matched
        total["unavailable"] += actual == "UNAVAILABLE"
        total["unsupported_directions"] += len(found - required)
        total["missed_directions"] += len(required - found)
        total["decisive_labels_and_all_anchors"] += bool(required and matched and
                                                        all(row["anchor_coverage_by_direction"].values()))
        total["unresolved_correct"] += matched and expected == "UNRESOLVED"
        total["exact_emitted_spans"] += row["exact_spans"]
    return total


def verify():
    if not __debug__:
        raise SystemExit("Run this verifier with Python assertions enabled.")
    data = load(HERE / "results.json")
    cases = data["cases"]
    prior = expected_cases()
    assert len(cases) == len(prior) == len({c["id"] for c in cases}) == 59
    for case in cases:
        assert (case["component"], case["expected"], case["input_sha256"]) == prior[case["id"]]
        choice = data["component_selection"].get(case["component"], {}).get("round_chosen", 2)
        assert case["selected"] == case[f"round{choice}"]
    for method, packets in data["metrics"].items():
        for packet, metrics in packets.items():
            subset = [case for case in cases if case["id"].startswith(packet)]
            assert counts(subset, method) == metrics, (packet, method)
    for component, decision in data["component_selection"].items():
        subset = [c for c in cases if c["component"] == component]
        for method in ("round2", "round3"):
            assert counts(subset, method) == decision[method]
        a, b = decision["round2"], decision["round3"]
        e = [c for c in subset if c["id"].startswith("E")]
        e_change = counts(e, "round3")["labels_correct"] - counts(e, "round2")["labels_correct"]
        assert e_change == decision["E_matching_label_change"]
        improved = b["labels_correct"] > a["labels_correct"] or (
            b["labels_correct"] == a["labels_correct"] and b["unsupported_directions"] < a["unsupported_directions"])
        no_more_wrong = b["unsupported_directions"] <= a["unsupported_directions"]
        old_anchored = a["decisive_labels_and_all_anchors"] + a["unresolved_correct"]
        new_anchored = b["decisive_labels_and_all_anchors"] + b["unresolved_correct"]
        chosen = 3 if improved and no_more_wrong and e_change >= 0 and new_anchored >= old_anchored else 2
        assert chosen == decision["round_chosen"]
    print("Verified all 59 question identities, source hashes, reference labels, published totals and selections.")


def verify_generic_stream(predictions, inputs):
    # The unpublished protocol name covered several prototypes. Authenticate this exact stream
    # before interpreting its fact selections using the equivalent generic question contract.
    sys.path.insert(0, str(HERE.parents[3]))
    from scripts import laif_local_read as reader

    data = load(HERE / "results.json")
    digest = data["prediction_files"]["development-2.jsonl"]["prediction_file_sha256"]
    raw = predictions.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest, "This is not the recorded second-round stream."
    original = {case["id"]: case for case in data["cases"]}
    supplied = {}
    for path in inputs:
        for line in path.read_text("utf-8-sig").splitlines():
            item = json.loads(line)
            assert item["id"] not in supplied, item["id"]
            supplied[item["id"]] = item
    verified = set()
    for line in raw.splitlines():
        row = json.loads(line)
        cid = row["component"]
        if cid in reader.TARGET_QUESTIONS:
            continue
        case = original[row["id"]]
        source = supplied[row["id"]]
        text = source["text"]
        assert source["component"] == case["component"] == cid
        assert reader.sha(text.encode()) == case["input_sha256"]
        receipt = row["result"]
        assert receipt["source"]["passage_sha256"] == case["input_sha256"]
        method = receipt["method"]
        assert method["script_sha256"] == data["experiment_script_sha256"]["2"]
        payload = reader.make_payload(cid, text, method["model"], method["options"], reader.EVIDENCE_PROTOCOL)
        assert reader.sha(reader.encoded(payload)) == method["request_sha256"]
        assert reader.sha(payload["system"].encode()) == method["system_prompt_sha256"]
        projected = reader.project_selections(receipt["proposition_selection"], text, receipt["source"], cid)
        assert projected == receipt["reading"]
        assert projected["label"] == case["round2"]["label"]
        assert row["id"] not in verified
        verified.add(row["id"])
    assert verified == {k for k, c in original.items() if c["component"] not in reader.TARGET_QUESTIONS}
    print(f"Reconstructed {len(verified)} archived generic requests, classifications and exact source witnesses.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generic-predictions", type=Path, help="Original, hash-pinned round-two prediction stream")
    parser.add_argument("--inputs", nargs="+", type=Path, help="Materialised C, D, E and F input JSONL files")
    args = parser.parse_args()
    if bool(args.generic_predictions) != bool(args.inputs):
        parser.error("Use --generic-predictions and --inputs together.")
    verify()
    if args.generic_predictions:
        verify_generic_stream(args.generic_predictions, args.inputs)
