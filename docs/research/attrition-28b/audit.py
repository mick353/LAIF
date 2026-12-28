"""Trace the archived default through verified replay, without new model calls.

Run: python audit.py EVIDENCE_ROOT [--write NEW_OUTPUT_DIRECTORY]
Without --write, compare regenerated outputs with the committed tables.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import csv
import io
import random
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "provision-study-20261228"))
import compare as earlier
from scripts import laif_linked_operations as linked
from scripts import laif_reader_eval as ev
from scripts import laif_scope_windows as windows

run = earlier.study.run
check = earlier.study.check
PINS = {
    "r3": "ecce48a2f8b4ee9345a4ce036ba64af643c6182aa45c49ebd138545ca1bde7e1",
    "r4": "87d1b32f13af3c62343ec401b139bc3f5d7545fb6c735536b5f6d263d1015752",
    "r5": "d6928fed58399c3af3cd9901677a2605aabdfdfdb8b5eabec924427d4bb8a7bf",
    "r9": "6b82abfa0e30cd446182e652f9de4cd9b33695dab76c61a5e137ae624101067f",
}
STAGES = ("earlier", "prior", "pool", "checked", "provisional", "window", "final")
SIDES = ("support", "contrary")


def clusters(root):
    out = {}
    for name, (directory, packet) in run.R.items():
        locators = root / directory.name / Path(packet).parent / (
            "labels.jsonl" if name == "r9" else "locators.jsonl")
        payload = locators.read_bytes()
        check(sha256(payload).hexdigest() == PINS[name], "Locator identity changed")
        for line in payload.splitlines():
            item = json.loads(line)
            key = item["id"]
            check(key not in out, "Duplicate row ID")
            document = item["source_document"] if name == "r9" else item["source_id"]
            # Follow the original round 3 source sensitivity grouping.
            if name == "r3" and document in {"ie_foi_s13", "ie_foi_s24"}:
                document = "ie_foi_2014"
            group = name + "-" + sha256(document.encode()).hexdigest()[:16]
            out[key] = (name, group, item["input_sha256"], item["component"])
    return out


def replay(path, archive, row, text, base):
    """Observe original select_checked arguments and verify the aggregate too."""
    snapshots = []
    select = linked.select_checked

    def observe(previous, proposed, decisions, *args, audit):
        result = select(previous, proposed, decisions, *args, audit=audit)
        accepted = [] if audit else list(previous["witnesses"])
        for key, decision in decisions.items():
            witness = proposed[key]
            if (linked.EFFECTS.get(decision["relation"]) == witness["direction"]
                    and decision["scope"].strip()):
                accepted.append(witness)
        snapshots.append((list(proposed.values()), accepted, result))
        return result

    tape = windows.WindowReplay(archive)
    with patch.object(linked, "select_checked", observe):
        receipt = run.whole(linked.read_with_backend, path, row["component"], tape)
    check(tape.used == tape.records.keys(), "Unused recorded response")
    check(run.bench.to_prediction(row, text, receipt) == base, "Replay changed a prediction")
    parts = receipt.get("individual_readings", [receipt])
    stages = defaultdict(list)
    labels = defaultdict(list)
    reconciliations = 0
    for part in parts:
        trace = part["linked_operations"]
        proposed, accepted, provisional = snapshots.pop(0)
        reconciled = trace.get("final_reconciliation")
        if reconciled:
            reconciliations += 1
            check(provisional == reconciled["provisional_reading"], "Wrong provisional result")
            _, _, resolved = snapshots.pop(0)
        else:
            resolved = provisional
        check(resolved == part["reading"], "Wrong resolved window")
        prior = trace["prior_reading"]
        # The pool includes earlier witnesses and both versions of direction
        # rechecks. Include scoped candidates even when they failed admission.
        pool = [*prior["witnesses"], *trace["candidates"].values(), *proposed,
                *trace.get("scoped_exception_rechecks", {}).get("candidates", {}).values()]
        for stage, reading in (("prior", prior), ("provisional", provisional), ("window", resolved)):
            stages[stage].extend(reading["witnesses"])
            labels[stage].append(reading["label"])
        # Only prior structured quote objects, never unbound model prose,
        # contextual items or interpretations produced downstream.
        stages["earlier"].extend(part.get("prior_reading", {}).get("witnesses", []))
        for step in ("matched_provisions", "provision_cases", "source_fact_checks", "final_scope",
                     "effect_discovery", "scope_audit", "exception_scope"):
            record = part.get(step, {})
            for field in ("initial_reading", "prior_reading", "independent_reading"):
                stages["earlier"].extend(record.get(field, {}).get("witnesses", []))
        stages["earlier"].extend(part.get("matched_provisions", {}).get("candidates", {}).values())
        stages["pool"].extend(pool)
        stages["checked"].extend(accepted)
    check(not snapshots, "Unexpected selection call")
    mapped = {}
    for stage in STAGES[:-1]:
        # Map the reader's normalized coordinates back to packet offsets.
        pseudo = {**receipt, "reading": {"label": "REVIEW", "witnesses": stages[stage]}}
        mapped[stage] = run.bench.to_prediction(row, text, pseudo)["witnesses"]
    mapped["final"] = base["witnesses"]
    for witnesses in mapped.values():
        check(all(0 <= w["start"] < w["end"] <= len(text)
                  and text[w["start"]:w["end"]] == w["quote"] for w in witnesses),
              "Stage quotation failed exact replay")
    return mapped, labels, reconciliations


def intervals(witnesses):
    return {p: ev.merged((w["start"], w["end"]) for w in witnesses if w["polarity"] == p)
            for p in SIDES}


def contains(ranges, a, b):
    return any(x <= a and b <= y for x, y in ranges)


def atom_status(mapped, side, a, b):
    other = "contrary" if side == "support" else "support"
    coverage = {k: int(contains(mapped[k][side], a, b)) for k in STAGES}
    pool = mapped["pool"][side]
    opposite = int(contains(mapped["pool"][other], a, b))
    shared = sum(max(0, min(y, b) - max(x, a)) for x, y in pool)
    if coverage["final"]:
        result = "retained"
    elif coverage["window"]:
        result = "window_merge"
    elif coverage["provisional"]:
        result = "reconciliation"
    elif coverage["checked"]:
        result = "selection"
    elif coverage["pool"]:
        result = "screened"
    elif opposite:
        result = "opposite"
    elif shared:
        result = "partial"
    else:
        result = "absent"
    touches = any(x < b and y > a for x, y in mapped["pool"][other])
    return dict(**coverage, pool_opposite=opposite, pool_overlap_chars=shared,
                touched=int(shared > 0), either=int(shared > 0 or touches), outcome=result)


def diagnose(row, text, base, stage_data, name, group):
    mapped, labels, rechecks = stage_data
    official = ev.score_row(row, text, base)
    check(not official["issues"], "Scoring failed")
    gold = official["expected"]
    # Use the unchanged official first matching annotation, all its alternatives.
    evidence = next((ann["evidence"] for ann in row["labels"]
                     if ann["label"] == gold and ann.get("evidence")), {})
    required = ev.POLARITIES[gold]
    check(all(evidence.get(side) for side in required), "Unannotated direction")
    spans = {key: intervals(ws) for key, ws in mapped.items()}
    atoms = []
    stage_sides = {key: set() for key in (*STAGES, "touched", "either")}
    for side in sorted(required):
        for j, alternative in enumerate(evidence[side], 1):
            check(bool(alternative), "Empty evidence alternative")
            results = []
            for k, target in enumerate(alternative, 1):
                a, b = target["start"], target["end"]
                check(0 <= a < b <= len(text), "Bad evidence offset")
                result = atom_status(spans, side, a, b)
                atoms.append(dict(id=row["id"], side=side, alternative=j, atom=k,
                                  start=a, end=b, **result))
                results.append(result)
            for key in stage_sides:
                if all(r[key] for r in results):
                    stage_sides[key].add(side)
    match = official["match"]
    covered = {key: int(bool(required) and required == stage_sides[key]) for key in stage_sides}
    check(bool(match and covered["final"]) == official["grounded"], "Coverage diverges from scorer")
    status = ("wrong_firm" if official["wrong_firm"] else "wrong_other" if not match else
              "unresolved" if not required else "complete" if covered["final"] else "incomplete")
    obstacle = ""
    if status == "incomplete":
        obstacle = next((k for k in ("window", "provisional", "checked", "pool", "touched", "either")
                         if covered[k]), "missing")
    def label(k):
        return labels[k][0] if len(labels[k]) == 1 else "MULTIPLE_WINDOWS"
    def directions(k):
        return "+".join(s for s in SIDES if spans[k][s]) or "none"
    info = dict(id=row["id"], round=name, document=group, text_sha256=row["input_sha256"],
                component=row["component"], gold=gold, windows=len(labels["window"]),
                prior_label=label("prior"), provisional_label=label("provisional"),
                reconciliations=rechecks, predicted=base["label"], outcome=status, obstacle=obstacle,
                pool_directions=directions("pool"), checked_directions=directions("checked"),
                final_directions=directions("final"), **covered)
    return info, atoms


def collect(root):
    groups = clusters(root)
    rows, atoms = [], []
    for row, text, base in earlier.records(root):
        identifier = row["id"]
        name, group, digest, component = groups.pop(identifier)
        check((digest, component) == (row["input_sha256"], row["component"]), "Locator mismatch")
        pair = root / "paired28" / name / identifier
        data = replay(pair / (identifier + ".txt"), pair / "checked-linked-operations.jsonl", row, text, base)
        info, results = diagnose(row, text, base, data, name, group)
        rows.append(info)
        atoms.extend(results)
    check(len(rows) == 248 and not groups, "Missing record")
    return rows, atoms


def cluster_rows(rows):
    result = []
    for document in sorted({r["document"] for r in rows}):
        group = [r for r in rows if r["document"] == document]
        outcomes = Counter(r["outcome"] for r in group)
        result.append(dict(document=document, rows=len(group),
                           distinct_texts=len({r["text_sha256"] for r in group}),
                           wrong_firm=outcomes["wrong_firm"],
                           firm=sum(r["predicted"] in ev.DECISIVE for r in group),
                           wrong_other=outcomes["wrong_other"],
                           exact_labels=sum(r["predicted"] == r["gold"] for r in group),
                           complete=outcomes["complete"], incomplete=outcomes["incomplete"],
                           decisive=sum(r["gold"] in ev.DECISIVE for r in group),
                           false_mixed=sum(r["predicted"] == "MIXED" != r["gold"] for r in group),
                           lost_mixed=sum(r["gold"] == "MIXED" != r["predicted"] for r in group)))
    return result


def cluster_interval(groups, numerator, denominator):
    """Percentiles conditional on the disclosed round mix, not a qualification test."""
    strata = [[r for r in groups if r["document"].startswith(key + "-")] for key in PINS]
    rng = random.Random(42)
    ratios = []
    for _ in range(10000):
        sample = [r for stratum in strata for r in rng.choices(stratum, k=len(stratum))]
        ratios.append(sum(r[numerator] for r in sample) / sum(r[denominator] for r in sample))
    ratios.sort()
    return [round(100*ratios[i], 2) for i in (249, 9749)]


def render(records):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    rows, atoms = collect(args.root)
    tables = {"rows.csv": rows, "atoms.csv": atoms, "documents.csv": cluster_rows(rows)}
    if args.write:
        args.write.mkdir(parents=True, exist_ok=False)
    for name, records in tables.items():
        data = render(records)
        if args.write:
            with (args.write / name).open("xb") as handle:
                handle.write(data)
        else:
            # Git can check the same tables out with CRLF on Windows.
            check((HERE / name).read_text(encoding="utf8").encode() == data, name + " mismatch")
        print(name, len(records), sha256(data).hexdigest())
    for outcome, total in (("wrong_firm", "firm"), ("complete", "decisive")):
        print(outcome, "nominal cluster interval (%)", cluster_interval(tables["documents.csv"], outcome, total))


if __name__ == "__main__":
    main()
