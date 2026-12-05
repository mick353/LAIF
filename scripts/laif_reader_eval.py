"""Score any documentary reader against a sealed evaluation packet.

One scorer for every reader version (rules, local model, hosted model, replay),
so results are comparable and pass marks cannot move after a run.

Standard library only; it never runs a reader. Inputs:

* packet JSON (schema ``laif.reader-eval-packet.v1``): rows with component,
  input hash, one or more annotator labels with evidence spans, an optional
  adjudicated label, optional strata, and the sealed ``pass_marks``.
* texts JSONL ``{id, text}``: exact passage texts, materialized locally and
  checked against each row's ``input_sha256`` (publisher text is not committed).
* predictions JSONL ``{id, component, input_sha256, label, witnesses}`` where
  label is EXPLICIT, CONTRARY, MIXED, UNRESOLVED or REVIEW, and each witness
  is ``{polarity: support|contrary, start, end, quote}``.

python3 scripts/laif_reader_eval.py PACKET TEXTS PREDICTIONS --expect-packet-sha256 HEX [--out FILE]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

SCHEMA = "laif.reader-eval-packet.v1"
RESULT_SCHEMA = "laif.reader-eval-result.v1"
LABELS = ("EXPLICIT", "CONTRARY", "MIXED", "UNRESOLVED")
DECISIVE = ("EXPLICIT", "CONTRARY", "MIXED")
PREDICTED = LABELS + ("REVIEW",)
POLARITIES = {"EXPLICIT": {"support"}, "CONTRARY": {"contrary"}, "MIXED": {"support", "contrary"},
              "UNRESOLVED": set(), "REVIEW": set()}
# Metrics a packet may set pass marks on, and whether a higher value is better.
MARKABLE = {"decisive_recall": True, "exact_match_rate": True, "not_stated_precision": True,
            "exact_quote_rate": True, "grounded_decisive_rate": True,
            "wrong_firm_rate": False, "review_rate": False, "unavailable_rate": False}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def wilson(k: int, n: int, z: float = 1.959964) -> list | None:
    """95% Wilson score interval; None when there is no denominator."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def rate(k: int, n: int) -> dict:
    return {"k": k, "n": n, "value": round(k / n, 4) if n else None, "ci95": wilson(k, n)}


def gold_label(row: dict) -> str:
    if row.get("adjudicated") is not None:
        return row["adjudicated"]
    labels = {a["label"] for a in row["labels"]}
    if len(labels) != 1:
        raise ValueError(f"{row['id']}: annotators disagree and no adjudicated label is recorded")
    return labels.pop()


def validate_packet(packet: dict, texts: dict) -> None:
    if packet.get("schema") != SCHEMA:
        raise ValueError("Unsupported packet schema")
    for metric, mark in (packet.get("pass_marks") or {}).items():
        if metric not in MARKABLE or not isinstance(mark, (int, float)) or not 0 <= mark <= 1:
            raise ValueError(f"Invalid pass mark {metric}={mark!r}")
    seen = set()
    for row in packet["rows"]:
        if row["id"] in seen:
            raise ValueError(f"Duplicate row id {row['id']}")
        seen.add(row["id"])
        if not row.get("labels"):
            raise ValueError(f"{row['id']}: no annotator labels")
        for ann in row["labels"]:
            if ann.get("label") not in LABELS:
                raise ValueError(f"{row['id']}: invalid label {ann.get('label')!r}")
        if row.get("adjudicated") not in (None,) + LABELS:
            raise ValueError(f"{row['id']}: invalid adjudicated label")
        text = texts.get(row["id"])
        if text is None or sha(text.encode("utf-8")) != row["input_sha256"]:
            raise ValueError(f"{row['id']}: passage text missing or hash mismatch")
        for ann in row["labels"]:
            for alternatives in (ann.get("evidence") or {}).values():
                for alternative in alternatives:
                    for span in alternative:
                        if sha(text[span["start"]:span["end"]].encode("utf-8")) != span["sha256"]:
                            raise ValueError(f"{row['id']}: evidence span hash mismatch")


def merged(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return out


def score_row(row: dict, text: str, pred: dict | None) -> dict:
    gold = gold_label(row)
    issues = []
    if pred is None:
        issues.append("missing or duplicate prediction")
        pred = {}
    else:
        if pred.get("component") != row["component"]:
            issues.append("wrong component")
        if pred.get("input_sha256") != row["input_sha256"]:
            issues.append("wrong input hash")
        if pred.get("label") not in PREDICTED:
            issues.append("unrecognised label")
        if pred.get("error"):
            issues.append("reader error")
    label = "UNAVAILABLE" if issues else pred["label"]
    witnesses, spans = [], {"support": [], "contrary": []}
    raw = [] if issues or pred.get("witnesses") is None else pred["witnesses"]
    if not isinstance(raw, list):
        issues.append("witness list malformed")
        label, raw = "UNAVAILABLE", []
    for w in raw:
        w = w if isinstance(w, dict) else {}
        p, a, b, q = w.get("polarity"), w.get("start"), w.get("end"), w.get("quote")
        exact = (p in spans and type(a) is int and type(b) is int and isinstance(q, str)
                 and 0 <= a < b <= len(text) and text[a:b] == q)
        if exact:
            spans[p].append((a, b))
        witnesses.append({"polarity": p, "start": a, "end": b, "exact": exact})
    evidence = next((a.get("evidence") for a in row["labels"] if a["label"] == gold and a.get("evidence")), None) or {}
    covered = {}
    for polarity, alternatives in evidence.items():
        intervals = merged(spans.get(polarity, []))
        covered[polarity] = any(all(any(x <= s["start"] and s["end"] <= y for x, y in intervals) for s in alt)
                                for alt in alternatives) if alternatives else True
    match = label == gold
    grounded = (match and gold in DECISIVE and bool(witnesses) and all(w["exact"] for w in witnesses)
                # Reference spans must be covered where annotated; otherwise an exact witness of that direction is required.
                and all(covered[p] if p in covered else bool(spans[p]) for p in POLARITIES[gold]))
    firm_wrong = label in DECISIVE and label != gold
    return {"id": row["id"], "component": row["component"], "strata": row.get("strata", {}),
            "expected": gold, "predicted": label, "match": match, "grounded": grounded,
            "wrong_firm": firm_wrong, "evidence_covered": covered, "witnesses": witnesses, "issues": issues}


def summarize(rows: list) -> dict:
    n = len(rows)
    decisive_gold = [r for r in rows if r["expected"] in DECISIVE]
    decisive_pred = [r for r in rows if r["predicted"] in DECISIVE]
    unresolved_pred = [r for r in rows if r["predicted"] == "UNRESOLVED"]
    wits = [w for r in rows for w in r["witnesses"]]
    return {
        "n": n,
        "exact_match_rate": rate(sum(r["match"] for r in rows), n),
        "decisive_recall": rate(sum(r["match"] for r in decisive_gold), len(decisive_gold)),
        "grounded_decisive_rate": rate(sum(r["grounded"] for r in decisive_gold), len(decisive_gold)),
        "wrong_firm_rate": rate(sum(r["wrong_firm"] for r in decisive_pred), len(decisive_pred)),
        "not_stated_precision": rate(sum(r["expected"] == "UNRESOLVED" for r in unresolved_pred), len(unresolved_pred)),
        "review_rate": rate(sum(r["predicted"] == "REVIEW" for r in rows), n),
        "unavailable_rate": rate(sum(r["predicted"] == "UNAVAILABLE" for r in rows), n),
        "exact_quote_rate": rate(sum(w["exact"] for w in wits), len(wits)),
        "class_recall": {k: [sum(r["match"] for r in rows if r["expected"] == k), sum(r["expected"] == k for r in rows)]
                         for k in LABELS},
        "confusion": dict(sorted(collections.Counter(f"{r['expected']}/{r['predicted']}" for r in rows).items())),
    }


def annotator_agreement(packet: dict) -> dict | None:
    """Raw agreement and Cohen's kappa for the first two annotators, before adjudication."""
    names = sorted({a["annotator"] for row in packet["rows"] for a in row["labels"]})
    if len(names) < 2:
        return None
    first, second = names[:2]
    pairs = []
    for row in packet["rows"]:
        by = {a["annotator"]: a["label"] for a in row["labels"]}
        if first in by and second in by:
            pairs.append((by[first], by[second]))
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in LABELS) / (n * n)
    kappa = None if expected == 1 else round((observed - expected) / (1 - expected), 4)
    return {"annotators": [first, second], "n": n, "raw_agreement": round(observed, 4), "cohen_kappa": kappa}


def apply_pass_marks(summary: dict, marks: dict) -> dict:
    checks = {}
    for metric, mark in sorted(marks.items()):
        value = summary[metric]["value"]
        higher = MARKABLE[metric]
        passed = value is not None and (value >= mark if higher else value <= mark)
        checks[metric] = {"mark": mark, "direction": ">=" if higher else "<=", "value": value, "pass": passed}
    return {"checks": checks, "all_pass": bool(checks) and all(c["pass"] for c in checks.values())}


def evaluate(packet_path: Path, texts_path: Path, predictions_path: Path, expect_sha256: str) -> dict:
    raw_packet = packet_path.read_bytes()
    if sha(raw_packet) != expect_sha256:
        raise ValueError("Packet bytes differ from the sealed digest")
    packet = json.loads(raw_packet)
    texts = {}
    for rec in read_jsonl(texts_path):
        if rec["id"] in texts:
            raise ValueError(f"Duplicate text id {rec['id']}")
        texts[rec["id"]] = rec["text"]
    validate_packet(packet, texts)
    preds = collections.defaultdict(list)
    for rec in read_jsonl(predictions_path):
        preds[rec.get("id")].append(rec)
    rows = [score_row(r, texts[r["id"]], preds[r["id"]][0] if len(preds[r["id"]]) == 1 else None)
            for r in packet["rows"]]
    summary = summarize(rows)
    strata = collections.defaultdict(list)
    for r in rows:
        for key, value in sorted(r["strata"].items()):
            strata[f"{key}={value}"].append(r)
    return {
        "schema": RESULT_SCHEMA,
        "packet_sha256": expect_sha256,
        "predictions_sha256": sha(predictions_path.read_bytes()),
        "reader": packet.get("reader_under_test"),
        "summary": summary,
        "by_stratum": {k: summarize(v) for k, v in sorted(strata.items())},
        "annotator_agreement": annotator_agreement(packet),
        "pass_marks": apply_pass_marks(summary, packet.get("pass_marks") or {}),
        "unexpected_prediction_ids": sorted(str(k) for k in set(preds) - {r["id"] for r in packet["rows"]}),
        "rows": rows,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packet", type=Path)
    ap.add_argument("texts", type=Path)
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--expect-packet-sha256", required=True)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    result = evaluate(args.packet, args.texts, args.predictions, args.expect_packet_sha256)
    data = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.out:
        args.out.write_bytes(data)
    s = result["summary"]
    print(json.dumps({k: s[k]["value"] if isinstance(s[k], dict) and "value" in s[k] else s[k]
                      for k in ("n", "exact_match_rate", "decisive_recall", "wrong_firm_rate",
                                "not_stated_precision", "review_rate", "exact_quote_rate")}))
    print("pass marks:", "ALL PASS" if result["pass_marks"]["all_pass"] else
          ("NONE SET" if not result["pass_marks"]["checks"] else "FAIL"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
