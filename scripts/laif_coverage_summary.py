"""Combine verified per-component scans of one document into a 24-component coverage table.

Each scan is re-verified offline against the original (via laif_coverage_record).
Components without a scan are listed as NOT_SCANNED, so the table never implies
that an unread question was answered.

python3 scripts/laif_coverage_summary.py ORIGINAL SCAN.json [SCAN.json ...] [--out SUMMARY.json] [--markdown]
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
from scripts.laif_coverage_record import BOUNDARY, build

SCHEMA = "laif.document-coverage-summary.v1"


def summarize(original: Path, scans: list) -> dict:
    records = [build(Path(p), original) for p in scans]
    sources = {json.dumps(r["source"], sort_keys=True) for r in records}
    if len(sources) > 1:
        raise ValueError("The scans describe different source files or extractions.")
    seen = Counter(r["component_id"] for r in records)
    duplicate = sorted(c for c, n in seen.items() if n > 1)
    if duplicate:
        raise ValueError(f"More than one scan for component(s): {', '.join(duplicate)}.")
    by_id = {r["component_id"]: r for r in records}
    rows = []
    for cid in sorted(reader.COMPONENTS):
        r = by_id.get(cid)
        if r is None:
            rows.append({"component_id": cid, "component": reader.COMPONENTS[cid][1], "outcome": "NOT_SCANNED"})
            continue
        rows.append({"component_id": cid, "component": r["component"], "outcome": r["outcome"],
                     "fraction_read": r["examined"]["fraction_read"], "evidence_count": len(r["evidence"]),
                     "scan_sha256": r["scan_sha256"], "reader": r["reader"]})
    return {"schema": SCHEMA, "boundary": BOUNDARY,
            "source": records[0]["source"] if records else None,
            "outcome_counts": dict(sorted(Counter(r["outcome"] for r in rows).items())),
            "components": rows}


def render(summary: dict) -> str:
    lines = ["| Component | Question | Outcome | Read | Quotes |", "|---|---|---|---:|---:|"]
    for r in summary["components"]:
        read = f"{r['fraction_read']:.0%}" if "fraction_read" in r else "–"
        lines.append(f"| {r['component_id']} | {r['component']} | {r['outcome']} | {read} | {r.get('evidence_count', '–')} |")
    return "\n".join(lines + ["", summary["boundary"]]) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("original", type=Path)
    ap.add_argument("scans", type=Path, nargs="+")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args(argv)
    try:
        summary = summarize(args.original, args.scans)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        ap.exit(2, f"Coverage summary unavailable: {exc}\n")
    data = json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        reader.write_new(args.out, data)
    sys.stdout.write(render(summary) if args.markdown else data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
