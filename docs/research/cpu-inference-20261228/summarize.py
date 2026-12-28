"""Score the compact CPU probe using the disclosed development labels only."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from benchmark import PAIRS

LABELS = ("UNRESOLVED", "EXPLICIT", "CONTRARY", "MIXED")


def direction(label, side):
    return bool(LABELS.index(label) & (1 << side))


def rank_metrics(scores, yes):
    # Half credit for ties in AUC. AP uses one precision value per distinct score.
    positive, negative = scores[yes], scores[~yes]
    pairs = positive[:, None] - negative[None, :]
    auc = (np.sum(pairs > 0) + 0.5 * np.sum(pairs == 0)) / pairs.size
    included = scores[None, :] >= positive[:, None]
    ap = np.mean((included & yes).sum(axis=1) / included.sum(axis=1))
    return {"positive": len(positive), "negative": len(negative),
            "auc": round(float(auc), 4), "average_precision": round(float(ap), 4)}


def matched(scores, yes, groups):
    # Compare like with like. Weight each eligible pair equally.
    equal = groups[:, None] == groups[None, :]
    left, right = np.where(equal & yes[:, None] & ~yes[None, :])
    diffs = scores[left] - scores[right]
    return {"groups": len(set(groups[left])), "pairs": len(diffs),
            "auc": round(float((np.sum(diffs > 0) + np.sum(diffs == 0) / 2) / len(diffs)), 4)}


def paired_deltas(entries, rows):
    # Resample distinct texts with all their component rows. Correlated texts from
    # the same document can still make the intervals too narrow.
    texts, groups = np.unique([r["input_sha256"] for r in rows], return_inverse=True)
    rng = np.random.default_rng(20261228)
    counts = rng.multinomial(len(texts), np.full(len(texts), 1 / len(texts)), size=2000)
    results = {}
    for side, name in enumerate(("provision", "exclusion")):
        yes = np.array([direction(row["expected"], side) for row in rows])
        weight = np.zeros((len(texts), len(texts)))
        delta = np.zeros_like(weight)
        a, b = np.where(yes[:, None] & ~yes[None, :])
        ix = groups[a], groups[b]
        np.add.at(weight, ix, 1)
        for method, sign in (("nli", 1), ("retrieval", -1)):
            scores = np.array([r[1 + side] for r in entries[method]["rows"][:len(rows)]])
            diffs = scores[a] - scores[b]
            np.add.at(delta, ix, sign * ((diffs > 0) + 0.5 * (diffs == 0)))
        sample = ((counts @ delta) * counts).sum(axis=1) / ((counts @ weight) * counts).sum(axis=1)
        results[name] = [round(float(n), 4) for n in np.quantile(sample, [0.025, 0.975])]
    return results


def metrics(entries, expected, rows):
    output = {"calls": entries["calls"], "seconds": entries["seconds"]}
    values = np.array([scores for _, *scores in entries["rows"]])
    if values.shape != (len(expected) + 2 * len(PAIRS), 2) or not np.isfinite(values).all():
        raise ValueError("Malformed score matrix")
    disclosed = values[:len(expected)]
    for side, name in enumerate(("provision", "exclusion")):
        yes = np.array([direction(label, side) for label in expected])
        output[name] = rank_metrics(disclosed[:, side], yes)
        for group in ("component", "input_sha256"):
            output[name][group] = matched(disclosed[:, side], yes, np.array([r[group] for r in rows]))
    output["single_direction_wins"] = {
        label: sum(int(a[side] > a[1 - side]) for a, y in zip(disclosed, expected) if y == label)
        for side, label in enumerate(("EXPLICIT", "CONTRARY"))}
    results = []
    for i, (component, a, _, b, _) in enumerate(PAIRS):
        first, second = values[len(expected) + i * 2:len(expected) + i * 2 + 2]
        wins = [bool(first[s] > second[s] if direction(a, s) else second[s] > first[s])
                for s in (0, 1) if direction(a, s) != direction(b, s)]
        results.append({"component": component, "wins": wins})
    output["contrasts"] = results
    output["all_changed_directions_correct"] = sum(all(r["wins"]) for r in results)
    return output


def decisions(labels, expected):
    counts = Counter(zip(expected, labels))
    return {
        "correct": sum(a == b for a, b in zip(expected, labels)),
        "wrong_firm": sum(a != b and b in LABELS[1:] for a, b in zip(expected, labels)),
        "firm": sum(b in LABELS[1:] for b in labels),
        "by_expected": {a: {b: counts[a, b] for b in (*LABELS, "REVIEW")} for a in LABELS},
    }


def summarize(raw):
    source = Path(__file__).resolve().parents[1] / "swift-paired-20261228" / "scores.csv"
    with source.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    ordered = [r["round"] + "/" + r["id"] for r in rows]
    ordered += [f"pair-{n}{member}" for n in range(len(PAIRS)) for member in "ab"]
    if len(rows) != 248 or len(set(ordered)) != len(ordered):
        raise ValueError("Unexpected score record set")
    expected = [r["expected"] for r in rows]
    report = {"disclosed": len(rows), "distinct_texts": len({r["input_sha256"] for r in rows}),
              "sentences": raw.get("sentences", False), "windows": raw["windows"], "expected": Counter(expected)}
    for name in ("retrieval", "nli"):
        if [r[0] for r in raw[name]["rows"]] != ordered:
            raise ValueError("Scores missing or out of order")
        report[name] = metrics(raw[name], expected, rows)
    report["auc_delta_interval"] = paired_deltas(raw, rows)
    # Diagnostic only. A majority of softmax mass per side is not a calibrated likelihood.
    labels = [LABELS[int(a > 0.5) + 2 * int(b > 0.5)] for _, a, b in raw["nli"]["rows"]]
    report["nli_above_half"] = decisions(labels[:len(rows)], expected)
    report["nli_contrast_decisions"] = labels[len(rows):]
    archived = [r["default_predicted"] for r in rows]
    report["default_archived"] = decisions(archived, expected)
    report["nli_above_half"]["rescued"] = sum(
        a != y and b == y for a, b, y in zip(archived, labels, expected))
    report["nli_above_half"]["lost"] = sum(
        a == y and b != y for a, b, y in zip(archived, labels, expected))
    report["nli_contrast_pairs_both_correct"] = sum(
        labels[len(rows) + 2 * i:len(rows) + 2 * i + 2] == [first, second]
        for i, (_, first, _, second, _) in enumerate(PAIRS))
    return report


def check_replay(stem):
    # Read elapsed times and window counts as metadata, recompute all scoring fields.
    root = Path(__file__).resolve().parent
    report = json.loads((root / f"{stem}.metrics.json").read_text(encoding="utf-8"))
    data = {"sentences": stem == "sentence", "windows": report["windows"]}
    for name in ("retrieval", "nli"):
        data[name] = {"rows": [], "calls": report[name]["calls"], "seconds": report[name]["seconds"]}
    with (root / f"{stem}.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            for method, key in (("retrieval", "search"), ("nli", "nli")):
                scores = [float(row[f"{key}_{side}"]) for side in ("provision", "exclusion")]
                data[method]["rows"].append([row["id"], *scores])
    if summarize(data) != report:
        raise ValueError(f"Replay mismatch for {stem}")
    print(f"Replayed {stem}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        for stem in ("raw", "sentence"):
            check_replay(stem)
        sys.exit(0)
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = summarize(data)
    if len(sys.argv) == 3:
        with Path(sys.argv[2]).open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["id", "search_provision", "search_exclusion", "nli_provision", "nli_exclusion"])
            for search, nli in zip(data["retrieval"]["rows"], data["nli"]["rows"]):
                writer.writerow([search[0], *search[1:], *nli[1:]])
    print(json.dumps(result, indent=2))