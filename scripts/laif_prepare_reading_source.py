#!/usr/bin/env python3
"""Prepare and independently reopen a located text copy of a Word or PDF original."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from laif_engine.document_units import project
from scripts.laif_process_document import sha256_file


def render(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def material(original, *, include_outline=False):
    digest = sha256_file(original)
    text, manifest = project(original, include_outline=include_outline)
    if sha256_file(original) != digest:
        raise ValueError("The original changed during extraction. Retry with a stable file.")
    manifest.update(schema="laif.located-text.v1", source_sha256=digest,
                    source_format=original.suffix.lower(), offsets="Unicode code points, start inclusive and end exclusive")
    return text, manifest


def prepare(original, folder):
    text, manifest = material(original)
    # Reserve a new destination. Write the completion record last. A partial directory
    # can be inspected after interruption and can never replace a completed packet.
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "source.txt").open("xb") as handle:
        handle.write(text.encode("utf-8"))
    with (folder / "locations.json").open("xb") as handle:
        handle.write(render(manifest))
    return manifest


def verify(original, folder):
    text, manifest = material(original)
    if (folder / "locations.json").read_bytes() != render(manifest):
        raise ValueError("Original, extraction method, or saved locations differ. Prepare a new packet.")
    if (folder / "source.txt").read_bytes() != text.encode("utf-8"):
        raise ValueError("Saved reading text differs from the original extraction.")
    return text, manifest


def locations(manifest, start, end):
    return [unit["location"] for unit in manifest["units"] if unit["start"] is not None
            and start < unit["end"] and end > unit["start"]]


def summary(manifest):
    units = manifest["units"]
    empty = [u["location"] for u in units if u["start"] is None]
    print(f"Source SHA-256: {manifest['source_sha256']}")
    print(f"Reading text SHA-256: {manifest['extracted_text_sha256']}")
    print(f"Extractor: {manifest['backend']}. Units with extractable text: {len(units)-len(empty)} of {len(units)}.")
    if empty:
        more = f" | and {len(empty)-12} more (see locations.json)" if len(empty) > 12 else ""
        print("Units without extractable text: " + " | ".join(empty[:12]) + more)
    for limitation in manifest["limitations"]:
        print(limitation)


def review(original, folder, scan, window):
    from scripts import laif_review_local_scan as reviewer

    text, manifest = verify(original, folder)
    record = json.loads(scan.read_bytes())
    # Verify every saved window, label, quotation and request against source.txt.
    result = reviewer.review(record, folder / "source.txt", window)
    if record["source"]["source_sha256"] != hashlib.sha256(text.encode("utf-8")).hexdigest():
        raise ValueError("The scan belongs to different reading text.")
    summary(manifest)
    print(result)
    print("\nLocations in the supplied original")
    for witness in record["witness_index"]:
        if window is not None and window not in witness["window_ids"]:
            continue
        start, end = witness["start_offset"], witness["end_offset"]
        labels = locations(manifest, start, end)
        print(f"Characters {start}–{end} | {' / '.join(labels)}")
    for gap in record["coverage"].get("ranges_without_completed_reading", []):
        labels = locations(manifest, gap["start_offset"], gap["end_offset"])
        print(f"Outside completed readings, lines {gap['start_line']}–{gap['end_line']} | {' / '.join(labels)}")
    if not record["witness_index"]:
        print("This scan has no verified quotation locations.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "verify", "review"):
        p = commands.add_parser(name)
        p.add_argument("original", type=Path, help="Original .docx or .pdf")
        p.add_argument("packet", type=Path, help="Packet folder (new folder required for prepare)")
        if name == "review":
            p.add_argument("scan", type=Path, help="Whole-document PC scan JSON for this packet's source.txt")
            p.add_argument("--window", type=int)
    args = parser.parse_args(argv)
    try:
        if args.action == "review":
            review(args.original, args.packet, args.scan, args.window)
        elif args.action == "prepare":
            summary(prepare(args.original, args.packet))
            print(f"Reading input: {args.packet / 'source.txt'}")
        else:
            summary(verify(args.original, args.packet)[1])
            print("Verified original bytes, extracted text and every location.")
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, IndexError, AttributeError) as exc:
        print(f"Could not {args.action} reading source: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
