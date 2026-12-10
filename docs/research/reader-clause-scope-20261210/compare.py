"""Compare saved scorer outputs for identical rows and verify the new offline replays."""
import argparse
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_bytes())


def check_replay(directory, run):
    live = (directory / f"{run}-ollama.jsonl").read_bytes()
    if live != (directory / f"{run}-replay.jsonl").read_bytes():
        raise ValueError(f"Replay mismatch in {run}")
    result = load(directory / f"{run}-ollama.json")
    if result["predictions_sha256"] != hashlib.sha256(live).hexdigest():
        raise ValueError(f"Scored predictions differ in {run}")
    records = [json.loads(line) for line in (directory / f"{run}-records.jsonl").read_bytes().splitlines()]
    if not records or any(r["identity"] != records[0]["identity"] for r in records):
        raise ValueError(f"Missing or inconsistent runtime identity in {run}")
    result["runtime_identity"] = records[0]["identity"]
    result["recorded_calls"] = len(records)
    result["output_tokens"] = sum(r["response"]["usage"]["output_tokens"] for r in records)
    return result


def compare(before, after, pairs):
    if before["packet_sha256"] != after["packet_sha256"]:
        raise ValueError("Packets differ.")
    changes, jointly_wrong = [], []
    identical_firm = 0
    pair_matches = {}
    for a, b in zip(before["rows"], after["rows"], strict=True):
        if (a["id"], a["expected"], a["component"]) != (b["id"], b["expected"], b["component"]):
            raise ValueError("Row identity or reference differs.")
        if a["predicted"] != b["predicted"]:
            changes.append({"id": a["id"], "reference": a["expected"],
                            "before": a["predicted"], "after": b["predicted"]})
        elif b["predicted"] in ("EXPLICIT", "CONTRARY", "MIXED"):
            identical_firm += 1
            if b["wrong_firm"]:
                jointly_wrong.append(b["id"])
        if pairs:
            name = a["strata"]["pair"]
            pair_matches.setdefault(name, []).append((a["match"], b["match"]))
    metrics = ("exact_match_rate", "wrong_firm_rate", "decisive_recall", "grounded_decisive_rate",
               "not_stated_precision", "exact_quote_rate", "review_rate", "unavailable_rate")
    output = {"packet_sha256": after["packet_sha256"], "changed_labels": changes,
              "agreeing_firm": identical_firm, "agreeing_wrong_firm_ids": jointly_wrong}
    for key, result in (("operative-evidence", before), ("clause-scope", after)):
        output[key] = {m: result["summary"][m] for m in metrics}
        output[key].update(all_pass=result["pass_marks"]["all_pass"], predictions_sha256=result["predictions_sha256"])
    if pairs:
        if any(len(items) != 2 for items in pair_matches.values()):
            raise ValueError("Incomplete synthetic pair.")
        output["complete_pairs"] = {
            name: sum(all(item[i] for item in group) for group in pair_matches.values())
            for i, name in enumerate(("operative-evidence", "clause-scope"))}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    result = {}
    for key in ("pairs", "d", "e", "r1"):
        before = check_replay(args.runs, f"{key}-operative-evidence")
        after = check_replay(args.runs, f"{key}-clause-scope")
        if before["runtime_identity"] != after["runtime_identity"]:
            raise ValueError(f"Reader runtime identities differ for {key}.")
        result[key] = compare(before, after, key == "pairs")
        result[key]["runtime_identity"] = before["runtime_identity"]
        for name, scored in (("operative-evidence", before), ("clause-scope", after)):
            result[key][name].update(recorded_calls=scored["recorded_calls"], output_tokens=scored["output_tokens"])
        if key != "pairs":
            prior = load(args.previous / f"{key}-result.json")
            result[key]["baseline_repeat"] = compare(prior, before, False)["changed_labels"]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
