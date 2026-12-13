"""Turn a verified whole-document scan into a per-component coverage record.

The record says what the reader examined, what it did not, what each window
concluded and why, and gives one provisional documentary outcome:

* STATED: at least one verified quotation supplies the component, and none
  withholds it.
* EXPRESSLY_WITHHELD: at least one verified quotation withholds it, and none
  supplies it.
* QUALIFIED_NEEDS_REVIEW: a window was held for review or verified
  quotations point both ways. A person must reconcile the scope.
* NOT_STATED_IN_DOCUMENT: every part of the extracted text was read and no
  window found the component stated or withheld. This is a documentary finding
  about this text only. It does not show that the protection is absent in
  practice, and it is not a breach.
* INCOMPLETE: part of the text was not read, or integrity checks failed, so
  NOT_STATED_IN_DOCUMENT cannot be concluded. The unread ranges are listed.

The outcome is a provisional rule over verified model readings. It is not
authored reasoning and is not used by LAIF scoring. The scan is re-verified
offline against the original file before anything is derived.

python3 scripts/laif_coverage_record.py SCAN.json ORIGINAL.txt [--out RECORD.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts.laif_review_local_scan import verify
from scripts.laif_review_local_reading import display, governing_lines

SCHEMA = "laif.component-coverage-record.v1"
OUTCOMES = ("STATED", "EXPRESSLY_WITHHELD", "QUALIFIED_NEEDS_REVIEW", "NOT_STATED_IN_DOCUMENT", "INCOMPLETE")
BOUNDARY = ("Provisional documentary outcome from verified model readings of this text only. "
            "NOT_STATED_IN_DOCUMENT means the extracted text was read in full and does not state the component; "
            "it does not establish that a protection is absent in practice or that any rule was breached.")


def outcome(scan: dict) -> str:
    coverage = scan["coverage"]
    if scan["integrity_errors"] or not coverage.get("all_windows_read"):
        return "INCOMPLETE"
    labels = Counter(w["receipt"]["reading"]["label"] for w in scan["windows"])
    supplies = labels["EXPLICIT"] > 0
    withholds = labels["CONTRARY"] > 0
    opposed = any(w.get("opposing_reading_at_same_span") or w.get("opposing_operation_overlap")
                  for w in scan["witness_index"])
    if labels["REVIEW"] or labels["MIXED"] or (supplies and withholds) or opposed:
        return "QUALIFIED_NEEDS_REVIEW"
    if supplies:
        return "STATED"
    if withholds:
        return "EXPRESSLY_WITHHELD"
    if any(w["receipt"].get("effect_discovery", {}).get("unresolved_references") for w in scan["windows"]):
        return "QUALIFIED_NEEDS_REVIEW"
    return "NOT_STATED_IN_DOCUMENT"


def build(scan_path: Path, original: Path) -> dict:
    raw = scan_path.read_bytes()
    scan = json.loads(raw)
    verify(scan, original)  # raises if the scan, its receipts or the source do not reproduce
    source = scan["source"]
    total = source.get("extracted_code_points") or 0
    windows = []
    linked_context, gaps = {}, {}
    read_chars = 0
    for w in scan["windows"]:
        entry = {"window_id": w["window_id"], "lines": [w["start_line"], w["end_line"]],
                 "offsets": [w["start_offset"], w["end_offset"]], "status": w["status"]}
        if w["status"] == "read":
            reading = w["receipt"]["reading"]
            for gap in w["receipt"].get("effect_discovery", {}).get("unresolved_references", []):
                gaps[gap["start"], gap["end"], gap["reason"]] = gap
            for clause in reading.get("supporting_context", []):
                a, b = clause["supports_operation"]
                links = tuple(sorted(map(tuple, clause.get("linked_operations", []))))
                key = (clause["start_offset"], clause["end_offset"], clause["direction"], a, b, links)
                ids = linked_context.setdefault(key, {**clause, "window_ids": []})["window_ids"]
                if w["window_id"] not in ids:
                    ids.append(w["window_id"])
            entry.update(label=reading["label"], reader_reason=reading["reader_reason"],
                         witnesses=[{**{k: x[k] for k in ("direction", "start_offset", "end_offset", "quote_sha256")},
                                     **({"operative_offsets": x["operative_offsets"]} if "operative_offsets" in x else {})}
                                    for x in reading["witnesses"]])
        else:
            entry["reason"] = w.get("reason")
        windows.append(entry)
    # Windows may overlap by one line; count each read code point once.
    spans = sorted((w["start_offset"], w["end_offset"]) for w in scan["windows"] if w["status"] == "read")
    covered_end = 0
    for start, end in spans:
        start = max(start, covered_end)
        if end > start:
            read_chars += end - start
            covered_end = end
    result = outcome(scan)
    return {
        "schema": SCHEMA,
        "component_id": scan["component_id"], "component": scan["component"],
        "outcome": result, "boundary": BOUNDARY,
        "source": {k: source[k] for k in ("source_file", "source_sha256", "extracted_text_sha256", "extracted_code_points")},
        "scan_sha256": reader.sha(raw), "scan_status": scan["status"],
        "reader": {k: scan["method"].get(k) for k in ("runtime", "model", "model_digest", "backend", "identity_basis",
                                                     "reading_protocol")},
        "examined": {"code_points_read": read_chars, "code_points_total": total,
                     "fraction_read": round(read_chars / total, 6) if total else 0.0,
                     "windows_planned": scan["coverage"]["windows_planned"],
                     "window_status_counts": scan["coverage"]["window_status_counts"],
                     "ranges_not_read": scan["coverage"]["ranges_without_completed_reading"]},
        "evidence": [{k: w[k] for k in ("direction", "start_offset", "end_offset", "extracted_line", "exact_quote",
                                        "window_ids", "opposing_reading_at_same_span", "operative_offsets",
                                        "opposing_operation_overlap") if k in w}
                     for w in scan["witness_index"]],
        "windows": windows,
        "unresolved_source_references": [] if scan["integrity_errors"] else list(gaps.values()),
        "governing_evidence": [] if scan["integrity_errors"] else [linked_context[k] for k in sorted(linked_context)],
        "integrity_errors": scan["integrity_errors"],
    }


def render(record: dict) -> str:
    ex = record["examined"]
    lines = [f"# {record['component_id']} {record['component']}", "",
             f"**Outcome:** {record['outcome']}", "", record["boundary"], "",
             f"Read {ex['code_points_read']} of {ex['code_points_total']} characters "
             f"({ex['fraction_read']:.1%}) in {ex['windows_planned']} windows.", ""]
    if ex["ranges_not_read"]:
        lines += ["Not read: " + ", ".join(f"lines {r['start_line']}-{r['end_line']}" for r in ex["ranges_not_read"]), ""]
    if record["evidence"]:
        lines.append("## Verified quotations")
        for e in record["evidence"]:
            lines.append(f"- {e['direction']} (line {e.get('extracted_line')}): \"{e['exact_quote']}\"")
        lines.append("")
    if record.get("unresolved_source_references"):
        lines.append("## Further source material needed")
        for gap in record["unresolved_source_references"]:
            lines.append(f"- Line {gap['line']}  {gap['text']}  {gap['reason']}")
        lines.append("")
    if record.get("governing_evidence"):
        lines.append("## Conditions and scope")
        lines.extend(governing_lines({"supporting_context": record["governing_evidence"]}))
        lines.append("")
    lines.append("## What each window concluded")
    for w in record["windows"]:
        detail = f"{w['label']}: {w['reader_reason']}" if w["status"] == "read" else f"{w['status']}: {w.get('reason')}"
        lines.append(f"- Lines {w['lines'][0]}-{w['lines'][1]}: {detail}")
    return display("\n".join(lines) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scan", type=Path)
    ap.add_argument("original", type=Path)
    ap.add_argument("--out", type=Path, help="Write the JSON record here (a new file)")
    ap.add_argument("--markdown", action="store_true", help="Print a readable summary instead of JSON")
    args = ap.parse_args(argv)
    try:
        record = build(args.scan, args.original)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        ap.exit(2, f"Coverage record unavailable: {exc}\n")
    data = json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        reader.write_new(args.out, data)
    sys.stdout.write(render(record) if args.markdown else data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
