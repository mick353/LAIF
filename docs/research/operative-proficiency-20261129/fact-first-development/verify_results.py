"""Check published development outcomes against earlier reference labels and recompute their summary."""
import json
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


if __name__ == "__main__":
    verify()
